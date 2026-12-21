"""CDnet 2014 offline evaluation helpers (independent Sudenaz project copy)."""
from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Callable, Iterable

import cv2
import numpy as np

INPUT_RE = re.compile(r"^in(\d+)\.jpg$", re.IGNORECASE)
GT_RE = re.compile(r"^gt(\d+)\.(?:png|bmp)$", re.IGNORECASE)
GT_LABELS = {0, 50, 85, 170, 255}


class EvaluationCancelled(Exception):
    """Raised when an optional cancellation event stops an offline sequence run."""


def indexed_files(folder: Path, pattern: re.Pattern[str]) -> dict[int, Path]:
    result: dict[int, Path] = {}
    for path in folder.iterdir():
        match = pattern.match(path.name)
        if path.is_file() and match:
            index = int(match.group(1))
            if index in result:
                raise ValueError(f"Yinelenen kare numarası {index}: {folder}")
            result[index] = path
    return result


def read_temporal_roi(path: Path) -> tuple[int, int]:
    values = [int(x) for x in re.findall(r"\d+", path.read_text(encoding="ascii"))]
    if len(values) != 2 or values[0] > values[1]:
        raise ValueError(f"Geçersiz temporalROI.txt: {path}")
    return values[0], values[1]


def matched_frame_ids(input_ids: Iterable[int], gt_ids: Iterable[int], start: int, end: int):
    """Return exact ID matches and input IDs missing GT; never positional-zip frames."""
    input_ids = sorted(i for i in input_ids if start <= i <= end)
    gt_ids = set(gt_ids)
    return [i for i in input_ids if i in gt_ids], [i for i in input_ids if i not in gt_ids]


def read_sequence(sequence_dir: Path):
    inputs = indexed_files(sequence_dir / "input", INPUT_RE)
    gts = indexed_files(sequence_dir / "groundtruth", GT_RE)
    if not inputs:
        raise ValueError(f"Input karesi bulunamadı: {sequence_dir}")
    roi_path = sequence_dir / "ROI.bmp"
    roi = cv2.imread(str(roi_path), cv2.IMREAD_GRAYSCALE)
    if roi is None:
        raise ValueError(f"ROI.bmp okunamadı: {roi_path}")
    if not set(np.unique(roi).tolist()).issubset({0, 255}):
        raise ValueError(f"ROI.bmp yalnızca 0/255 içermeli: {roi_path}")
    start, end = read_temporal_roi(sequence_dir / "temporalROI.txt")
    if start < min(inputs) or end > max(inputs):
        raise ValueError(f"temporalROI input kare sınırları dışında: {sequence_dir}")
    return inputs, gts, roi > 0, (start, end)


def score_frame(prediction: np.ndarray, gt: np.ndarray, roi: np.ndarray) -> dict:
    if prediction.shape != gt.shape or gt.shape != roi.shape:
        raise ValueError(f"Prediction/GT/ROI boyutları eşleşmiyor: {prediction.shape}, {gt.shape}, {roi.shape}")
    labels = set(np.unique(gt).tolist())
    unexpected = labels - GT_LABELS
    if unexpected:
        raise ValueError(f"Bilinmeyen CDnet GT etiketleri: {sorted(unexpected)}")
    valid = roi & np.isin(gt, (0, 50, 255))
    pred_fg = prediction > 0
    gt_fg = gt == 255
    gt_bg = (gt == 0) | (gt == 50)
    tp = int(np.count_nonzero(valid & pred_fg & gt_fg))
    fp = int(np.count_nonzero(valid & pred_fg & gt_bg))
    fn = int(np.count_nonzero(valid & ~pred_fg & gt_fg))
    tn = int(np.count_nonzero(valid & ~pred_fg & gt_bg))
    shadow = valid & (gt == 50)
    return {
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "valid_pixels": int(np.count_nonzero(valid)),
        "foreground_pixels": int(np.count_nonzero(valid & gt_fg)),
        "background_pixels": int(np.count_nonzero(valid & gt_bg)),
        "shadow_pixels": int(np.count_nonzero(shadow)),
        "shadow_fp": int(np.count_nonzero(shadow & pred_fg)),
    }


def metrics(counts: dict) -> dict:
    tp, fp, fn, tn = (counts[k] for k in ("tp", "fp", "fn", "tn"))
    precision = tp / (tp + fp) if tp + fp else (0.0 if fn else None)
    recall = tp / (tp + fn) if tp + fn else None
    f1 = (2 * precision * recall / (precision + recall)
          if precision is not None and recall is not None and precision + recall else
          (0.0 if precision == 0 or recall == 0 else None))
    return {
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "iou": tp / (tp + fp + fn) if tp + fp + fn else None,
        "fpr": fp / (fp + tn) if fp + tn else None,
        "fnr": fn / (fn + tp) if fn + tp else None,
        "pwc_percent": 100.0 * (fp + fn) / (tp + fp + fn + tn)
        if tp + fp + fn + tn else None,
        "fpr_s": counts["shadow_fp"] / counts["shadow_pixels"]
        if counts["shadow_pixels"] else None,
    }


def evaluate_sequence(
    sequence_dir: Path,
    detector: object,
    process: Callable[[object, np.ndarray], np.ndarray],
    algorithm: str,
    parameters: dict,
    experiment_id: str,
    project: str,
    on_frame: Callable[[dict], None] | None = None,
    cancel_event=None,
) -> dict:
    """Process frames in numeric order and optionally notify a synchronous preview callback.

    Callback events contain detached per-frame image copies; consumers should
    process them immediately and avoid retaining an unbounded sequence of previews.
    Callback exceptions are reported to stderr, disable further notifications, and
    do not interrupt evaluation. An optional cancellation event is checked between
    frames; cancellation raises EvaluationCancelled and returns no partial result.
    """
    inputs, gts, roi, (roi_start, roi_end) = read_sequence(sequence_dir)
    _, missing_ids = matched_frame_ids(inputs, gts, roi_start, roi_end)
    missing_input_frames = sum(1 for i in range(roi_start, roi_end + 1) if i not in inputs)
    # Her sekans için algoritmanın zamansal durumunu kesin olarak sıfırla.
    if hasattr(detector, "reset"):
        detector.reset(**parameters.get("reset", {}))
    counts = {key: 0 for key in (
        "tp", "fp", "fn", "tn", "valid_pixels", "foreground_pixels",
        "background_pixels", "shadow_pixels", "shadow_fp")}
    scored_frames = ignored_frames = processed_frames = detections = 0
    missing_gt_frames = len(missing_ids)
    input_decode_s = gt_decode_s = processing_s = 0.0
    max_processing_s = 0.0
    frame_ids = sorted(inputs)
    callback_active = on_frame is not None
    for frame_index, frame_id in enumerate(frame_ids, start=1):
        if cancel_event is not None and cancel_event.is_set():
            raise EvaluationCancelled(f"Evaluation cancelled before frame {frame_id}")
        tic = __import__("time").perf_counter()
        frame = cv2.imread(str(inputs[frame_id]), cv2.IMREAD_COLOR)
        input_decode_s += __import__("time").perf_counter() - tic
        if frame is None or frame.shape[:2] != roi.shape:
            raise ValueError(f"Bozuk veya boyutu farklı input: {inputs[frame_id]}")
        tic = __import__("time").perf_counter()
        prediction = process(detector, frame)
        frame_process_s = __import__("time").perf_counter() - tic
        processing_s += frame_process_s
        max_processing_s = max(max_processing_s, frame_process_s)
        processed_frames += 1
        if isinstance(prediction, tuple):
            detections += next((int(value) for value in prediction[1:] if isinstance(value, (int, np.integer))), 0)
            prediction = prediction[0]
        if prediction is None or prediction.shape[:2] != roi.shape:
            raise ValueError(f"Algoritma maskesi boyutu hatalı, kare {frame_id}")
        prediction = np.where(prediction > 0, 255, 0).astype(np.uint8)
        gt_path = gts.get(frame_id)
        gt = None
        if not (roi_start <= frame_id <= roi_end):
            gt_status = "outside_temporal_roi"
        elif gt_path is None:
            gt_status = "missing_ground_truth"
        else:
            tic = __import__("time").perf_counter()
            gt = cv2.imread(str(gt_path), cv2.IMREAD_GRAYSCALE)
            gt_decode_s += __import__("time").perf_counter() - tic
            if gt is None or gt.shape != roi.shape:
                raise ValueError(f"Bozuk veya boyutu farklı GT: {gt_path}")
            labels = set(np.unique(gt).tolist())
            if labels - GT_LABELS:
                raise ValueError(f"Beklenmeyen CDnet GT etiketleri {labels - GT_LABELS}: {gt_path}")
            frame_counts = score_frame(prediction, gt, roi)
            if frame_counts["valid_pixels"] == 0:
                ignored_frames += 1
                gt_status = "no_valid_pixels"
            else:
                scored_frames += 1
                for key in counts:
                    counts[key] += frame_counts[key]
                gt_status = "scored"

        if callback_active:
            event = {
                "frame_id": frame_id,
                "processed_frames": frame_index,
                "total_frames": len(frame_ids),
                "progress": frame_index / len(frame_ids),
                "original_frame": frame.copy(),
                "ground_truth": gt.copy() if gt is not None else None,
                "prediction": prediction.copy(),
                "ground_truth_status": gt_status,
                "scored": gt_status == "scored",
            }
            try:
                on_frame(event)
            except Exception as exc:
                callback_active = False
                try:
                    print(f"CDnet on_frame callback disabled at frame {frame_id}: {exc}", file=sys.stderr)
                except Exception:
                    pass
    total_s = input_decode_s + gt_decode_s + processing_s
    result = {
        "experiment_id": experiment_id, "project": project,
        "sequence": sequence_dir.name, "algorithm": algorithm,
        "parameters": parameters.get("record", {}),
        "temporal_roi_start": roi_start, "temporal_roi_end": roi_end,
        "input_frames": len(inputs), "gt_frames": len(gts),
        "processed_frames": processed_frames, "scored_frames": scored_frames,
        "ignored_frames": ignored_frames, "detections_total": detections,
        "missing_gt_frames_in_temporal_roi": missing_gt_frames,
        "missing_input_frames_in_temporal_roi": missing_input_frames,
        "valid_pixels": counts["valid_pixels"],
        "foreground_pixels": counts["foreground_pixels"],
        "background_pixels": counts["background_pixels"],
        **counts, **metrics(counts),
        "input_decode_ms_total": input_decode_s * 1000,
        "gt_decode_ms_total": gt_decode_s * 1000,
        "decode_ms_total": (input_decode_s + gt_decode_s) * 1000,
        "decode_ms_per_input": input_decode_s * 1000 / processed_frames if processed_frames else None,
        "processing_ms_total": processing_s * 1000,
        "processing_ms_per_frame": processing_s * 1000 / processed_frames if processed_frames else None,
        "algorithm_fps": processed_frames / processing_s if processing_s else None,
        "pipeline_fps": processed_frames / (processing_s + input_decode_s)
        if processing_s + input_decode_s else None,
        "max_processing_ms": max_processing_s * 1000,
        "elapsed_seconds": total_s,
    }
    return result


def macro_average(rows: Iterable[dict]) -> dict:
    rows = list(rows)
    output = {"sequence": "MACRO_AVERAGE", "algorithm": rows[0]["algorithm"] if rows else ""}
    for key in ("precision", "recall", "f1", "iou", "fpr", "fnr", "pwc_percent", "fpr_s"):
        vals = [row[key] for row in rows if row.get(key) is not None]
        output[key] = float(np.mean(vals)) if vals else None
    return output
