"""Deney ölçümlerini gerçek çalıştırma anında CSV'ye ekler."""
import csv
import os
import time
import uuid
from datetime import datetime
from pathlib import Path

CSV_PATH = Path(__file__).resolve().parents[1] / "experiments" / "deney_kayitlari.csv"
COMMON_FIELDS = [
    "experiment_id", "experiment_datetime", "project_name", "scenario_code", "scenario_name",
    "source_type", "source_filename", "source_path", "duration_s", "processed_frames",
    "avg_capture_fps", "avg_processing_ms", "max_processing_ms", "detection_count",
    "ground_truth_path", "ground_truth_status", "pixel_tp", "pixel_fp", "pixel_fn",
    "pixel_precision", "pixel_recall", "pixel_f1", "pixel_iou",
    "object_tp", "object_fp", "object_fn", "object_precision", "object_recall", "object_f1", "object_iou",
    # Eski sürümlerin sütunları; yeni kayıtlarda geriye dönük uyumluluk için doldurulur.
    "zaman", "kaynak", "isik_kosulu", "hareket_turu", "fps", "islem_ms", "tespit_sayisi", "notlar",
]
ALGORITHM_FIELDS = [
    "threshold_method", "threshold_used", "threshold", "blur_kernel", "min_contour_area",
    "algorithm", "history", "var_threshold", "dist2_threshold", "shadow_detection",
    "temporal_learning_frames", "temporal_alpha", "temporal_threshold",
]
FIELDS = COMMON_FIELDS + ALGORITHM_FIELDS


class PerformanceWindow:
    """Tek deney aralığında işlenen karelerin performans ölçümlerini biriktirir."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.started_at = time.perf_counter()
        self.capture_fps_total = 0.0
        self.processing_total = 0.0
        self.processing_max = 0.0
        self.detection_total = 0
        self.frames = 0

    def add(self, capture_fps, processing_ms, detection_count):
        self.capture_fps_total += float(capture_fps)
        self.processing_total += float(processing_ms)
        self.processing_max = max(self.processing_max, float(processing_ms))
        self.detection_total += int(detection_count)
        self.frames += 1

    def snapshot(self):
        count = self.frames
        return {
            "duration_s": max(0.0, time.perf_counter() - self.started_at),
            "processed_frames": count,
            "avg_capture_fps": self.capture_fps_total / count if count else "",
            "avg_processing_ms": self.processing_total / count if count else "",
            "max_processing_ms": self.processing_max if count else "",
            "detection_count": self.detection_total,
        }


def _upgrade_header() -> list[str]:
    """CSV başlığını günceller ve bilinen/bilinmeyen tüm eski sütunları korur."""
    if not CSV_PATH.exists() or CSV_PATH.stat().st_size == 0:
        return FIELDS.copy()
    with CSV_PATH.open("r", newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        old_fields = reader.fieldnames or []
        rows = list(reader)
    # Güncel alanlar başta tutulur; eski CSV'deki özel alanlar da sona eklenir.
    # Başlık zaten güncelse bile alan listesini döndürmek, yeni satırlara ek
    # sütunların boş değerle yazılmasını sağlar.
    fields = FIELDS + [field for field in old_fields if field not in FIELDS]
    if old_fields == fields:
        return fields
    temporary = CSV_PATH.with_suffix(CSV_PATH.suffix + ".tmp")
    try:
        with temporary.open("w", newline="", encoding="utf-8-sig") as file:
            writer = csv.DictWriter(file, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
        os.replace(temporary, CSV_PATH)
    finally:
        if temporary.exists():
            temporary.unlink()
    return fields


def append_measurement(**values):
    CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    fields = _upgrade_header()
    new_file = not CSV_PATH.exists() or CSV_PATH.stat().st_size == 0
    with CSV_PATH.open("a", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        if new_file:
            writer.writeheader()
        now = datetime.now().astimezone().isoformat(timespec="seconds")
        row = {field: "" for field in fields}
        row.update(values)
        row["experiment_id"] = row["experiment_id"] or str(uuid.uuid4())
        row["experiment_datetime"] = row["experiment_datetime"] or now
        row["zaman"] = row["zaman"] or row["experiment_datetime"]
        row["ground_truth_status"] = row["ground_truth_status"] or "not_annotated"
        row["kaynak"] = row["kaynak"] or row.get("source_filename", "")
        row["fps"] = row["fps"] or row.get("avg_capture_fps", "")
        row["islem_ms"] = row["islem_ms"] or row.get("avg_processing_ms", "")
        row["tespit_sayisi"] = row["tespit_sayisi"] or row.get("detection_count", "")
        writer.writerow(row)
    return CSV_PATH
