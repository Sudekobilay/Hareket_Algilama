"""Run Sudenaz's Frame Differencing offline against CDnet 2014."""
from __future__ import annotations

import argparse
import csv
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np

from src.cdnet_evaluator import evaluate_sequence, indexed_files, read_sequence, score_frame, macro_average
from src.frame_differencing import FrameDifferencer

PROJECT_DIR = Path(__file__).resolve().parent
DEFAULT_DATA = PROJECT_DIR.parent / "CDnet2014" / "Sudenaz"
DEFAULT_OUTPUT = PROJECT_DIR / "experiments" / "cdnet_offline_results.csv"
FIELDS = ["experiment_id", "started_at_utc", "project", "sequence", "algorithm", "parameters_json",
          "temporal_roi_start", "temporal_roi_end", "input_frames", "gt_frames", "processed_frames",
          "scored_frames", "ignored_frames", "missing_gt_frames_in_temporal_roi", "missing_input_frames_in_temporal_roi", "detections_total", "valid_pixels", "foreground_pixels",
          "background_pixels", "tp", "fp", "fn", "tn", "precision", "recall", "f1", "iou", "fpr",
          "fnr", "pwc_percent", "shadow_pixels", "shadow_fp", "fpr_s", "input_decode_ms_total",
          "gt_decode_ms_total", "decode_ms_total", "decode_ms_per_input", "processing_ms_total",
          "processing_ms_per_frame", "algorithm_fps", "pipeline_fps", "max_processing_ms", "elapsed_seconds"]


def validate(root: Path) -> None:
    for seq in sorted(p for p in root.iterdir() if p.is_dir()):
        inputs, gts, roi, (start, end) = read_sequence(seq)
        missing_gt = [i for i in inputs if start <= i <= end and i not in gts]
        missing_input = [i for i in range(start, end + 1) if i not in inputs]
        valid_frames = valid_px = fg_px = bg_px = ignored = 0
        labels_seen = set()
        for i in range(start, end + 1):
            path = gts.get(i)
            if path is None:
                continue
            gt = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
            if gt is None or gt.shape != roi.shape:
                raise ValueError(f"GT okunamıyor veya ROI boyutundan farklı: {path}")
            labels = set(map(int, np.unique(gt)))
            labels_seen |= labels
            valid = roi & np.isin(gt, (0, 50, 255))
            count = int(np.count_nonzero(valid))
            if count:
                valid_frames += 1
                valid_px += count
                fg_px += int(np.count_nonzero(valid & (gt == 255)))
                bg_px += int(np.count_nonzero(valid & np.isin(gt, (0, 50))))
            else:
                ignored += 1
        print(f"{seq.name}: temporalROI={start}-{end}; input={len(inputs)} GT={len(gts)} "
              f"missing_input_in_ROI={len(missing_input)} missing_GT_for_input_in_ROI={len(missing_gt)} scored_frames={valid_frames} "
              f"ignored_frames={ignored} valid_px={valid_px} fg={fg_px} bg={bg_px} "
              f"GT_labels={sorted(labels_seen)} ROI_valid_px={int(np.count_nonzero(roi))}")


def run(root: Path, sequences: list[str], algorithms: list[str], output: Path,
        threshold: int, blur: int, min_area: float) -> None:
    run_id = str(uuid.uuid4())
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    rows = []
    for name in sequences:
        seq_dir = root / name
        if not seq_dir.is_dir():
            raise FileNotFoundError(f"Sekans bulunamadı: {seq_dir}")
        for method in algorithms:
            detector = FrameDifferencer()
            params = {"threshold": threshold, "blur_kernel": blur, "min_area": min_area,
                      "threshold_method": method,
                      "reset": {},
                      "record": {"threshold": threshold, "blur_kernel": blur,
                                 "min_contour_area": min_area, "threshold_method": method}}

            def process(det, frame):
                _, mask, _, count = det.process(frame, threshold=threshold, blur_kernel=blur,
                                                min_area=min_area, threshold_method=method)
                return mask, count

            print(f"Çalışıyor: {name} / {method}", flush=True)
            result = evaluate_sequence(seq_dir, detector, process, method, params, run_id, "Sudenaz")
            result["started_at_utc"] = started
            result["parameters_json"] = json.dumps(params["record"], ensure_ascii=False, sort_keys=True)
            rows.append(result)
            print(f"  skorlanan kare={result['scored_frames']} F1={result['f1']} "
                  f"işlem ms/kare={result['processing_ms_per_frame']:.3f}", flush=True)
    macro_by_method = {method: macro_average([r for r in rows if r["algorithm"] == method]) for method in algorithms}
    with output.open("a", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        if f.tell() == 0:
            writer.writeheader()
        for row in rows:
            writer.writerow(row)
        for method, macro in macro_by_method.items():
            writer.writerow({"experiment_id": run_id, "started_at_utc": started, "project": "Sudenaz",
                             "sequence": "MACRO_AVERAGE", "algorithm": method,
                             "parameters_json": "sequence-level unweighted mean",
                             **macro})
    print(f"CSV eklendi: {output}")


def main() -> int:
    # Windows terminalinin cp1252 kodlamasında Türkçe durum metinleri hata vermesin.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--sequence", action="append", help="Sekans adı; tekrarlanabilir. Varsayılan: tüm sekanslar")
    parser.add_argument("--algorithm", choices=["Sabit Threshold", "Otsu Threshold"], action="append",
                        help="Tekrarlanabilir; varsayılan: her ikisi")
    parser.add_argument("--threshold", type=int, default=25)
    parser.add_argument("--blur-kernel", type=int, default=21)
    parser.add_argument("--min-area", type=float, default=600.0)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--validate-only", action="store_true", help="GT/ROI/temporalROI ön kontrolü; algoritma çalıştırmaz")
    args = parser.parse_args()
    root = args.data_root.resolve()
    if not root.is_dir():
        parser.error(f"Veri klasörü bulunamadı: {root}")
    if args.validate_only:
        validate(root)
        return 0
    sequences = args.sequence or sorted(p.name for p in root.iterdir() if p.is_dir())
    algorithms = args.algorithm or ["Sabit Threshold", "Otsu Threshold"]
    run(root, sequences, algorithms, args.output, args.threshold, args.blur_kernel, args.min_area)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
