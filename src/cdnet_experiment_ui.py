"""Tkinter panel for read-only CDnet experiments in Sudenaz's project."""
from __future__ import annotations

import csv
import json
import queue
import threading
import uuid
from pathlib import Path

import cv2
import tkinter as tk
from tkinter import messagebox, ttk
from PIL import Image, ImageTk

from src.cdnet_evaluator import EvaluationCancelled, evaluate_sequence
from src.frame_differencing import FrameDifferencer


PROJECT_DIR = Path(__file__).resolve().parents[1]
DATA_ROOT = PROJECT_DIR.parent / "CDnet2014" / "Sudenaz"
FINAL_RESULTS_CSV = PROJECT_DIR / "experiments" / "cdnet_final_results.csv"
FINAL_SEQUENCES = (
    "office",
    "winterStreet",
    "streetCornerAtNight",
    "fountain02",
    "turnpike_0_5fps",
    "backdoor",
)
METHODS = ("Sabit Threshold", "Otsu Threshold")
METRICS = (
    ("Precision", "precision"),
    ("Recall", "recall"),
    ("F1", "f1"),
    ("IoU", "iou"),
    ("FPR", "fpr"),
    ("FNR", "fnr"),
    ("PWC (%)", "pwc_percent"),
)


class CdnetExperimentPanel(ttk.Frame):
    """CDnet experiment controls; worker threads communicate through bounded slots."""

    def __init__(self, parent, get_parameters, on_experiment_start):
        super().__init__(parent, padding=10)
        self.get_parameters = get_parameters
        self.on_experiment_start = on_experiment_start
        self.is_running = False
        self._closed = False
        self._worker = None
        self._cancel_event = None
        self._latest_lock = threading.Lock()
        self._latest_frame_event = None
        self._completion_queue = queue.Queue(maxsize=1)
        self._poll_after_id = None
        self._photos = [None, None, None]
        self._build()
        self._load_existing_results()

    def _build(self):
        controls = ttk.LabelFrame(self, text="Deney ayarları", padding=8)
        controls.pack(fill="x", pady=(0, 8))

        self.sequence_var = tk.StringVar(value=FINAL_SEQUENCES[0])
        self.method_var = tk.StringVar(value=METHODS[0])
        ttk.Label(controls, text="Final sekansı").grid(row=0, column=0, sticky="w", padx=4)
        self.sequence_select = ttk.Combobox(
            controls, textvariable=self.sequence_var, values=FINAL_SEQUENCES,
            state="readonly", width=24,
        )
        self.sequence_select.grid(row=0, column=1, padx=4)
        ttk.Label(controls, text="Yöntem").grid(row=0, column=2, sticky="w", padx=(12, 4))
        self.method_select = ttk.Combobox(
            controls, textvariable=self.method_var, values=METHODS,
            state="readonly", width=22,
        )
        self.method_select.grid(row=0, column=3, padx=4)

        self.start_button = ttk.Button(controls, text="Deneyi başlat", command=self.start_experiment)
        self.start_button.grid(row=0, column=4, padx=(12, 4))
        self.cancel_button = ttk.Button(
            controls, text="İptal et", command=self.cancel_experiment, state="disabled"
        )
        self.cancel_button.grid(row=0, column=5, padx=4)

        self.progress_var = tk.DoubleVar(value=0.0)
        self.progress = ttk.Progressbar(controls, variable=self.progress_var, maximum=100)
        self.progress.grid(row=1, column=0, columnspan=4, sticky="ew", padx=4, pady=(8, 2))
        self.status_var = tk.StringVar(value="Hazır. Sekans ve yöntem seçip deneyi başlatın.")
        ttk.Label(controls, textvariable=self.status_var).grid(
            row=1, column=4, columnspan=2, sticky="w", padx=8, pady=(8, 2)
        )
        controls.columnconfigure(3, weight=1)

        preview_box = ttk.LabelFrame(self, text="Kare önizlemesi", padding=6)
        preview_box.pack(fill="both", expand=True, pady=(0, 8))
        for column in range(3):
            preview_box.columnconfigure(column, weight=1, uniform="cdnet_preview")
        preview_box.rowconfigure(0, weight=1)
        self.preview_labels = []
        for column, title in enumerate(("Orijinal görüntü", "Ground Truth", "Tahmin maskesi")):
            frame = ttk.LabelFrame(preview_box, text=title, padding=4)
            frame.grid(row=0, column=column, sticky="nsew", padx=3)
            label = tk.Label(frame, text="Deney başlatılmadı", bg="#17212b", fg="white")
            label.pack(fill="both", expand=True)
            self.preview_labels.append(label)
        self.frame_status_var = tk.StringVar(value="Kare: —")
        ttk.Label(preview_box, textvariable=self.frame_status_var).grid(
            row=1, column=0, columnspan=3, sticky="w", padx=4, pady=(5, 0)
        )

        result_box = ttk.LabelFrame(self, text="Seçili deney sonucu", padding=8)
        result_box.pack(fill="x", pady=(0, 8))
        self.scored_frames_var = tk.StringVar(value="Skorlanan kare: —")
        ttk.Label(result_box, textvariable=self.scored_frames_var).grid(
            row=0, column=0, columnspan=2, sticky="w", padx=4
        )
        self.metric_vars = {}
        for index, (label, key) in enumerate(METRICS):
            variable = tk.StringVar(value=f"{label}: —")
            self.metric_vars[key] = variable
            ttk.Label(result_box, textvariable=variable).grid(
                row=0, column=index + 2, sticky="w", padx=6
            )
        self.parameters_var = tk.StringVar(value="Kullanılan parametreler: —")
        ttk.Label(result_box, textvariable=self.parameters_var).grid(
            row=1, column=0, columnspan=9, sticky="w", padx=4, pady=(5, 0)
        )

        records_box = ttk.LabelFrame(self, text="Mevcut final CSV kayıtları (salt okunur) ve bu oturumdaki sonuç", padding=6)
        records_box.pack(fill="both", expand=True)
        columns = ("sequence", "algorithm", "precision", "recall", "f1", "iou", "fpr", "fnr", "pwc")
        self.results_tree = ttk.Treeview(records_box, columns=columns, show="headings", height=6)
        headings = {
            "sequence": "Sekans", "algorithm": "Yöntem", "precision": "Precision",
            "recall": "Recall", "f1": "F1", "iou": "IoU", "fpr": "FPR",
            "fnr": "FNR", "pwc": "PWC (%)",
        }
        widths = {"sequence": 165, "algorithm": 150, "precision": 90, "recall": 90,
                  "f1": 80, "iou": 80, "fpr": 80, "fnr": 80, "pwc": 90}
        for column in columns:
            self.results_tree.heading(column, text=headings[column])
            self.results_tree.column(column, width=widths[column], anchor="center")
        vertical = ttk.Scrollbar(records_box, orient="vertical", command=self.results_tree.yview)
        horizontal = ttk.Scrollbar(records_box, orient="horizontal", command=self.results_tree.xview)
        self.results_tree.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        self.results_tree.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        records_box.rowconfigure(0, weight=1)
        records_box.columnconfigure(0, weight=1)
        self.results_tree.tag_configure("unsaved", foreground="#8a4b08")
        self.csv_status_var = tk.StringVar(value="")
        ttk.Label(records_box, textvariable=self.csv_status_var).grid(
            row=2, column=0, columnspan=2, sticky="w", padx=2, pady=(4, 0)
        )

    def _load_existing_results(self):
        if not FINAL_RESULTS_CSV.is_file():
            self.csv_status_var.set(f"Final sonuç CSV dosyası bulunamadı: {FINAL_RESULTS_CSV}")
            return
        try:
            with FINAL_RESULTS_CSV.open("r", newline="", encoding="utf-8-sig") as file:
                rows = list(csv.DictReader(file))
        except (OSError, csv.Error) as exc:
            self.csv_status_var.set(f"Final CSV okunamadı: {exc}")
            return
        for row in rows:
            self._insert_result(row)
        self.csv_status_var.set(f"Salt okunur yüklendi: {FINAL_RESULTS_CSV.name} ({len(rows)} kayıt)")

    @staticmethod
    def _display_value(value):
        if value in (None, ""):
            return "—"
        try:
            return f"{float(value):.4f}"
        except (TypeError, ValueError):
            return str(value)

    def _insert_result(self, row, unsaved=False):
        values = (
            row.get("sequence", ""), row.get("algorithm", ""),
            self._display_value(row.get("precision")), self._display_value(row.get("recall")),
            self._display_value(row.get("f1")), self._display_value(row.get("iou")),
            self._display_value(row.get("fpr")), self._display_value(row.get("fnr")),
            self._display_value(row.get("pwc_percent")),
        )
        self.results_tree.insert("", "end", values=values, tags=("unsaved",) if unsaved else ())

    def start_experiment(self):
        if self.is_running:
            return
        sequence = self.sequence_var.get()
        method = self.method_var.get()
        if sequence not in FINAL_SEQUENCES or method not in METHODS:
            messagebox.showerror("Geçersiz seçim", "Final sekans ve yöntem seçin.", parent=self.winfo_toplevel())
            return
        sequence_dir = DATA_ROOT / sequence
        if not sequence_dir.is_dir():
            messagebox.showerror("Sekans bulunamadı", str(sequence_dir), parent=self.winfo_toplevel())
            return

        if self.on_experiment_start:
            self.on_experiment_start()
        params = dict(self.get_parameters())
        params["blur_kernel"] = FrameDifferencer._odd(params.get("blur_kernel", 21))
        params.setdefault("threshold", 25)
        params.setdefault("min_area", 600.0)
        params["threshold_method"] = method

        self.is_running = True
        self._cancel_event = threading.Event()
        self._latest_frame_event = None
        while not self._completion_queue.empty():
            try:
                self._completion_queue.get_nowait()
            except queue.Empty:
                break
        self.start_button.configure(state="disabled")
        self.cancel_button.configure(state="normal")
        self.sequence_select.configure(state="disabled")
        self.method_select.configure(state="disabled")
        self.progress_var.set(0.0)
        self.status_var.set(f"Başlatılıyor: {sequence} / {method}")
        self.frame_status_var.set("Kare: bekleniyor")
        self.scored_frames_var.set("Skorlanan kare: —")
        for _label, key in METRICS:
            self.metric_vars[key].set(f"{key}: —")
        self.parameters_var.set(f"Kullanılan parametreler: {json.dumps(params, ensure_ascii=False)}")

        self._worker = threading.Thread(
            target=self._run_worker,
            args=(sequence_dir, sequence, method, params, self._cancel_event),
            name="sudenaz-cdnet-evaluator",
            daemon=True,
        )
        self._worker.start()
        self._schedule_poll()

    def _run_worker(self, sequence_dir, sequence, method, params, cancel_event):
        detector = FrameDifferencer()

        def process(instance, frame):
            _gray, mask, _annotated, detections = instance.process(
                frame,
                threshold=params["threshold"],
                blur_kernel=params["blur_kernel"],
                min_area=params["min_area"],
                threshold_method=method,
            )
            return mask, detections

        try:
            result = evaluate_sequence(
                sequence_dir=sequence_dir,
                detector=detector,
                process=process,
                algorithm=method,
                parameters={"reset": {}, "record": params},
                experiment_id=str(uuid.uuid4()),
                project="Sudenaz",
                on_frame=self._receive_frame_event,
                cancel_event=cancel_event,
            )
            completion = ("completed", result)
        except EvaluationCancelled:
            completion = ("cancelled", None)
        except Exception as exc:
            completion = ("error", f"{type(exc).__name__}: {exc}")
        try:
            self._completion_queue.put_nowait(completion)
        except queue.Full:
            pass

    def _receive_frame_event(self, event):
        if self._closed:
            return
        with self._latest_lock:
            # A single replaceable slot prevents an unbounded preview backlog.
            self._latest_frame_event = event

    def _schedule_poll(self):
        if not self._closed and self._poll_after_id is None:
            self._poll_after_id = self.after(30, self._poll_worker)

    def _poll_worker(self):
        self._poll_after_id = None
        if self._closed:
            return
        with self._latest_lock:
            event = self._latest_frame_event
            self._latest_frame_event = None
        if event is not None:
            self._render_event(event)
        try:
            state, payload = self._completion_queue.get_nowait()
        except queue.Empty:
            state = None
            payload = None
        if state is not None:
            self._finish_experiment(state, payload)
        if self.is_running:
            self._schedule_poll()

    def _render_event(self, event):
        self.progress_var.set(100.0 * event["progress"])
        self.status_var.set(
            f"İşleniyor: {self.sequence_var.get()} / {self.method_var.get()} — "
            f"{event['processed_frames']}/{event['total_frames']} kare"
        )
        status_text = {
            "scored": "skorlandı",
            "missing_ground_truth": "GT yok; skorlanmadı",
            "outside_temporal_roi": "temporalROI dışında; skorlanmadı",
            "no_valid_pixels": "geçerli ROI pikseli yok; skorlanmadı",
        }.get(event["ground_truth_status"], "skorlanmadı")
        self.frame_status_var.set(
            f"Kare {event['frame_id']} — {event['processed_frames']}/{event['total_frames']} "
            f"({status_text})"
        )
        arrays = (event["original_frame"], event["ground_truth"], event["prediction"])
        for index, array in enumerate(arrays):
            label = self.preview_labels[index]
            if array is None:
                label.configure(image="", text=status_text)
                self._photos[index] = None
                continue
            if array.ndim == 2:
                rgb = cv2.cvtColor(array, cv2.COLOR_GRAY2RGB)
            else:
                rgb = cv2.cvtColor(array, cv2.COLOR_BGR2RGB)
            image = Image.fromarray(rgb)
            image.thumbnail(
                (max(label.winfo_width(), 240), max(label.winfo_height(), 150)),
                Image.Resampling.LANCZOS,
            )
            photo = ImageTk.PhotoImage(image)
            self._photos[index] = photo
            label.configure(image=photo, text="")

    def _finish_experiment(self, state, result):
        self.is_running = False
        self.start_button.configure(state="normal")
        self.cancel_button.configure(state="disabled")
        self.sequence_select.configure(state="readonly")
        self.method_select.configure(state="readonly")
        if state == "completed":
            self.progress_var.set(100.0)
            self.status_var.set("Deney tamamlandı. Sonuç yalnızca bu oturumda tutuluyor; CSV'ye yazılmadı.")
            self.scored_frames_var.set(
                f"Skorlanan kare: {result['scored_frames']} / {result['processed_frames']} işlenen"
            )
            for label, key in METRICS:
                value = result.get(key)
                shown = "—" if value is None else f"{value:.4f}"
                self.metric_vars[key].set(f"{label}: {shown}")
            self.parameters_var.set(
                "Kullanılan parametreler: "
                + json.dumps(result.get("parameters", {}), ensure_ascii=False, sort_keys=True)
            )
            row = dict(result)
            row["sequence"] = self.sequence_var.get()
            self._insert_result(row, unsaved=True)
        elif state == "cancelled":
            self.status_var.set("Deney iptal edildi; kısmi sonuç kaydedilmedi.")
        else:
            self.status_var.set(f"Deney hatası: {result}")
        self._cancel_event = None
        self._worker = None

    def cancel_experiment(self):
        if self.is_running and self._cancel_event is not None:
            self._cancel_event.set()
            self.cancel_button.configure(state="disabled")
            self.status_var.set("İptal istendi; mevcut kare tamamlanınca durdurulacak.")

    def shutdown(self):
        self._closed = True
        if self._cancel_event is not None:
            self._cancel_event.set()
        if self._poll_after_id is not None:
            try:
                self.after_cancel(self._poll_after_id)
            except tk.TclError:
                pass
            self._poll_after_id = None
