"""Sudenaz: canlı Frame Differencing arayüzü."""
import time
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import cv2
from PIL import Image, ImageTk
from camera import CameraStream
from src.experiment_log import PerformanceWindow, append_measurement
from src.frame_differencing import FrameDifferencer
from src.cdnet_experiment_ui import CdnetExperimentPanel


class SecurityCameraApp:
    def __init__(self, root):
        self.root = root
        root.title("Hareket Algılayan Güvenlik Kamerası | Sudenaz")
        root.geometry("1180x850")
        root.minsize(920, 700)
        self.camera = CameraStream()
        self.detector = FrameDifferencer()
        self.after_id = None
        self.closing = False
        self.photos = [None] * 4
        self.latest_metrics = (0.0, 0.0, 0)
        self.has_processed_frame = False
        self.performance = PerformanceWindow()
        self.source_type = "webcam"
        self.source_filename = "Webcam 0"
        self.source_path = ""
        self.latest_threshold_method = "Sabit Threshold"
        self.latest_threshold_value = None
        self.source_name = "Webcam 0"
        self._build()
        root.protocol("WM_DELETE_WINDOW", self.close)

    def _build(self):
        notebook = ttk.Notebook(self.root)
        notebook.pack(fill="both", expand=True)

        live_tab = ttk.Frame(notebook)
        cdnet_tab = ttk.Frame(notebook, padding=24)
        notebook.add(live_tab, text="Canlı Kamera")
        notebook.add(cdnet_tab, text="CDnet Deneyleri")

        outer = ttk.Frame(live_tab, padding=14)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="Hareket Algılayan Güvenlik Kamerası", font=("Segoe UI", 17, "bold")).pack(anchor="w")
        ttk.Label(outer, text="Frame Differencing ile gerçek zamanlı hareket algılama").pack(anchor="w", pady=(2, 0))
        ttk.Label(outer, text="Gri ton → Gaussian Blur → absdiff → threshold → morfoloji → contours").pack(anchor="w", pady=(2, 10))
        grid = ttk.Frame(outer)
        grid.pack(fill="both", expand=True)
        for col in range(2): grid.columnconfigure(col, weight=1, uniform="view")
        for row in range(2): grid.rowconfigure(row, weight=1, uniform="view")
        self.views = []
        for i, title in enumerate(("Orijinal görüntü", "Gri tonlu / bulanık", "Kare farkı / threshold maskesi", "Hareket tespit sonucu")):
            box = ttk.LabelFrame(grid, text=title, padding=5)
            box.grid(row=i // 2, column=i % 2, sticky="nsew", padx=4, pady=4)
            label = tk.Label(box, text="Kaynağı başlatın", bg="#17212b", fg="white")
            label.pack(fill="both", expand=True)
            self.views.append(label)
        controls = ttk.LabelFrame(outer, text="Canlı parametreler ve deney", padding=8)
        controls.pack(fill="x", pady=(8, 0))
        self.threshold, self.blur, self.min_area = tk.IntVar(value=25), tk.IntVar(value=21), tk.IntVar(value=600)
        self.threshold_scale = self._scale(controls, "Threshold", self.threshold, 0, 100, 0)
        self._scale(controls, "Blur kernel (tek sayıya yuvarlanır)", self.blur, 1, 51, 1)
        self._scale(controls, "Minimum contour alanı", self.min_area, 50, 10000, 2)
        self.threshold_method = tk.StringVar(value="Sabit Threshold")
        self.threshold_info = tk.StringVar(value="Eşik: —")
        ttk.Label(controls, text="Eşikleme yöntemi").grid(row=3, column=0, sticky="w", padx=4)
        self.method_select = ttk.Combobox(controls, textvariable=self.threshold_method, state="readonly", values=("Sabit Threshold", "Otsu Threshold"), width=22)
        self.method_select.grid(row=3, column=1, sticky="w", padx=6)
        self.method_select.bind("<<ComboboxSelected>>", self._threshold_method_changed)
        ttk.Label(controls, textvariable=self.threshold_info).grid(row=3, column=2, sticky="w", padx=4)
        bar = ttk.Frame(controls)
        bar.grid(row=0, column=3, rowspan=4, padx=12, sticky="ns")
        ttk.Button(bar, text="Webcam başlat", command=lambda: self.start(0, "Webcam 0")).pack(fill="x", pady=2)
        ttk.Button(bar, text="Video dosyası seç", command=self.choose_video).pack(fill="x", pady=2)
        ttk.Button(bar, text="Durdur", command=self.stop).pack(fill="x", pady=2)
        self.light = tk.StringVar()
        self.motion = tk.StringVar()
        self.notes = tk.StringVar()
        self.scenario = tk.StringVar(value="D1: Normal ışıkta hareket")
        ttk.Label(bar, text="Deney senaryosu").pack(anchor="w", pady=(6, 0))
        ttk.Combobox(bar, textvariable=self.scenario, width=31, state="readonly", values=(
            "D1: Normal ışıkta hareket", "D2: Düşük ışıkta hareket", "D3: Hızlı hareket",
            "D4: Yavaş hareket", "D5: Uzun süre hareketsizlik", "D6: Ani ışık değişimi",
        )).pack(fill="x")
        ttk.Label(bar, text="Işık koşulu").pack(anchor="w", pady=(6, 0))
        ttk.Combobox(bar, textvariable=self.light, width=25, state="readonly", values=("Aydınlık", "Loş", "Arkadan ışık", "Diğer")).pack(fill="x")
        ttk.Label(bar, text="Hareket türü").pack(anchor="w", pady=(4, 0))
        ttk.Combobox(bar, textvariable=self.motion, width=25, state="readonly", values=("Yavaş", "Yatay", "Hızlı", "Diğer")).pack(fill="x")
        ttk.Entry(bar, textvariable=self.notes, width=28).pack(fill="x", pady=(8, 2))
        ttk.Label(bar, text="Ek not").pack(anchor="w")
        self.save_button = ttk.Button(bar, text="Ölçümü CSV'ye kaydet", command=self.save_measurement)
        self.save_button.pack(fill="x", pady=5)
        footer = ttk.Frame(outer); footer.pack(fill="x", pady=(8, 0))
        self.status = tk.StringVar(value="Durum: Kapalı")
        self.metrics = tk.StringVar(value="Yakalama FPS: — | İşlem: — ms | Tespit: 0")
        ttk.Label(footer, textvariable=self.status).pack(side="left")
        ttk.Label(footer, textvariable=self.threshold_info).pack(side="left", padx=16)
        ttk.Label(footer, textvariable=self.metrics).pack(side="right")
        self._threshold_method_changed()

        self.cdnet_panel = CdnetExperimentPanel(
            cdnet_tab,
            get_parameters=lambda: {
                "threshold": self.threshold.get(),
                "blur_kernel": self.blur.get(),
                "min_area": self.min_area.get(),
            },
            on_experiment_start=self.stop,
        )
        self.cdnet_panel.pack(fill="both", expand=True)

    @staticmethod
    def _scale(parent, text, variable, low, high, row):
        ttk.Label(parent, text=text).grid(row=row, column=0, sticky="w", padx=4)
        scale = ttk.Scale(parent, from_=low, to=high, variable=variable, orient="horizontal", length=260)
        scale.grid(row=row, column=1, sticky="ew", padx=6)
        ttk.Label(parent, textvariable=variable, width=6).grid(row=row, column=2)
        return scale

    def _threshold_method_changed(self, _event=None):
        if self.threshold_method.get() == "Otsu Threshold":
            self.threshold_scale.state(["disabled"])
        else:
            self.threshold_scale.state(["!disabled"])
        self.threshold_info.set(f"Yöntem: {self.threshold_method.get()} | Kullanılan eşik: —")

    def choose_video(self):
        path = filedialog.askopenfilename(title="Video dosyası seç", filetypes=[("Video", "*.mp4 *.avi *.mov *.mkv *.webm"), ("Tüm dosyalar", "*.*")])
        if path: self.start(path, path)

    def start(self, source, label):
        if hasattr(self, "cdnet_panel") and self.cdnet_panel.is_running:
            messagebox.showwarning(
                "CDnet deneyi çalışıyor",
                "Canlı kamerayı başlatmadan önce CDnet deneyinin tamamlanmasını veya iptal edilmesini bekleyin.",
                parent=self.root,
            )
            return
        self.stop()
        if not self.camera.start(source):
            self.status.set("Durum: Kaynak açılamadı")
            messagebox.showerror("Kaynak açılamadı", self.camera.error or "Kaynak başlatılamadı.", parent=self.root)
            return
        self.source_name = label; self.detector.reset()
        self.source_type = "video" if isinstance(source, (str, Path)) else "webcam"
        self.source_filename = Path(source).name if self.source_type == "video" else label
        self.source_path = str(Path(source).resolve()) if self.source_type == "video" else ""
        self.performance.reset()
        self.has_processed_frame = False
        self.status.set(f"Durum: Akış açık — {label}"); self._tick()

    def _tick(self):
        if self.closing: return
        if self.camera.error:
            self.status.set("Durum: Akış hatası")
            messagebox.showerror("Görüntü akışı", self.camera.error, parent=self.root); self.stop(); return
        frame, capture_fps = self.camera.get_frame()
        if frame is not None:
            # Büyük webcam karelerini sınırlamak UI yenilemesini akıcı tutar.
            if frame.shape[1] > 960:
                scale = 960 / frame.shape[1]
                frame = cv2.resize(frame, (960, int(frame.shape[0] * scale)), interpolation=cv2.INTER_AREA)
            started = time.perf_counter()
            gray, mask, result, count = self.detector.process(
                frame,
                self.threshold.get(),
                self.blur.get(),
                self.min_area.get(),
                threshold_method=self.threshold_method.get(),
            )
            elapsed = (time.perf_counter() - started) * 1000
            self.latest_metrics = (capture_fps, elapsed, count)
            self.performance.add(capture_fps, elapsed, count)
            self.has_processed_frame = True
            self.latest_threshold_method = self.detector.last_threshold_method
            self.latest_threshold_value = self.detector.last_threshold_value
            shown_threshold = "—" if self.latest_threshold_value is None else f"{self.latest_threshold_value:.1f}"
            self.threshold_info.set(f"Yöntem: {self.latest_threshold_method} | Kullanılan eşik: {shown_threshold}")
            self.metrics.set(f"Yakalama FPS: {capture_fps:.1f} | İşlem: {elapsed:.1f} ms | Tespit: {count}")
            self._show([frame, gray, mask, result])
        if self.camera.running: self.after_id = self.root.after(15, self._tick)
        elif not self.camera.error: self.status.set("Durum: Akış sona erdi")

    def _show(self, arrays):
        for i, (label, array) in enumerate(zip(self.views, arrays)):
            rgb = cv2.cvtColor(array, cv2.COLOR_GRAY2RGB) if array.ndim == 2 else cv2.cvtColor(array, cv2.COLOR_BGR2RGB)
            image = Image.fromarray(rgb); image.thumbnail((max(label.winfo_width(), 300), max(label.winfo_height(), 180)), Image.Resampling.LANCZOS)
            self.photos[i] = ImageTk.PhotoImage(image); label.configure(image=self.photos[i], text="")

    def save_measurement(self):
        if not self.camera.running or not self.has_processed_frame:
            messagebox.showwarning(
                "Ölçüm kaydedilemedi",
                "Önce bir webcam veya video kaynağı başlatın ve en az bir karenin işlenmesini bekleyin.",
                parent=self.root,
            )
            return
        if not self.camera.running or not self.has_processed_frame:
            messagebox.showwarning("Ölçüm kaydedilemedi", "Önce bir webcam veya video kaynağı başlatın ve en az bir karenin işlenmesini bekleyin.", parent=self.root)
            return
        measurement = self.performance.snapshot()
        scenario_code, scenario_name = self.scenario.get().split(": ", 1)
        try:
            path = append_measurement(
                project_name="Sudenaz_Projesi", scenario_code=scenario_code, scenario_name=scenario_name,
                source_type=self.source_type, source_filename=self.source_filename, source_path=self.source_path,
                **measurement, isik_kosulu=self.light.get(), hareket_turu=self.motion.get(), notlar=self.notes.get(),
                threshold_method=self.latest_threshold_method, threshold_used=self.latest_threshold_value,
                threshold=self.threshold.get(), blur_kernel=FrameDifferencer._odd(self.blur.get()),
                min_contour_area=self.min_area.get(),
                # Eski alan adları korunur; FPS/işlem değerleri artık pencere ortalamalarıdır.
                fps=f"{measurement['avg_capture_fps']:.3f}", islem_ms=f"{measurement['avg_processing_ms']:.3f}",
                tespit_sayisi=measurement["detection_count"], kaynak=self.source_name,
            )
            self.status.set(f"CSV kaydedildi: {path.name}")
            self.performance.reset()
            self.has_processed_frame = False
        except OSError as exc: messagebox.showerror("CSV kaydedilemedi", str(exc), parent=self.root)

    def stop(self):
        if self.after_id:
            try: self.root.after_cancel(self.after_id)
            except tk.TclError: pass
            self.after_id = None
        self.camera.stop(); self.detector.reset()
        if not self.closing:
            self.status.set("Durum: Kapalı"); self.metrics.set("Yakalama FPS: — | İşlem: — ms | Tespit: 0")
            self.threshold_info.set(f"Yöntem: {self.threshold_method.get()} | Kullanılan eşik: —")
            self.latest_metrics = (0.0, 0.0, 0)
            self.has_processed_frame = False
            self.performance.reset()
            self.latest_threshold_method = self.threshold_method.get()
            self.latest_threshold_value = None
            for label in self.views: label.configure(image="", text="Kaynağı başlatın")
            self.photos = [None] * 4

    def close(self):
        self.closing = True
        if hasattr(self, "cdnet_panel"):
            self.cdnet_panel.shutdown()
        self.stop()
        self.root.destroy()

