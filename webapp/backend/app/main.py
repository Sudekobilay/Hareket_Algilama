from __future__ import annotations

import asyncio
import base64
import csv
import json
import math
import shutil
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field, field_validator
from starlette.concurrency import run_in_threadpool

PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.cdnet_evaluator import EvaluationCancelled, evaluate_sequence, macro_average, read_sequence
from src.frame_differencing import FrameDifferencer

APP_ROOT = Path(__file__).resolve().parents[1]
STORAGE_DIR = APP_ROOT / "storage"
UPLOAD_DIR = STORAGE_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
WEB_CDNET_CSV = STORAGE_DIR / "cdnet_web_results.csv"
CDNET_ROOT = PROJECT_ROOT.parent / "CDnet2014" / "Sudenaz"
FINAL_RESULTS_CSV = PROJECT_ROOT / "experiments" / "cdnet_final_results.csv"
SUPPLEMENT_RESULTS_CSV = PROJECT_ROOT / "experiments" / "cdnet_highway_results.csv"
LIVE_RESULTS_CSV = PROJECT_ROOT / "experiments" / "deney_kayitlari.csv"
FINAL_SEQUENCES = (
    "office",
    "winterStreet",
    "streetCornerAtNight",
    "fountain02",
    "turnpike_0_5fps",
    "backdoor",
    "highway",
)
METHODS = ("Sabit Threshold", "Otsu Threshold")
MAX_UPLOAD_BYTES = 512 * 1024 * 1024
ALLOWED_VIDEO_SUFFIXES = {".mp4", ".avi", ".mov", ".mkv", ".webm"}
CSV_FIELDS = [
    "experiment_id", "started_at_utc", "project", "sequence", "algorithm", "parameters_json",
    "temporal_roi_start", "temporal_roi_end", "input_frames", "gt_frames", "processed_frames",
    "scored_frames", "ignored_frames", "missing_gt_frames_in_temporal_roi",
    "missing_input_frames_in_temporal_roi", "detections_total", "valid_pixels",
    "foreground_pixels", "background_pixels", "tp", "fp", "fn", "tn", "precision",
    "recall", "f1", "iou", "fpr", "fnr", "pwc_percent", "shadow_pixels", "shadow_fp",
    "fpr_s", "input_decode_ms_total", "gt_decode_ms_total", "decode_ms_total",
    "decode_ms_per_input", "processing_ms_total", "processing_ms_per_frame",
    "algorithm_fps", "pipeline_fps", "max_processing_ms", "elapsed_seconds",
]

app = FastAPI(title="Hareket Algılayan Güvenlik Kamerası API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173", "http://127.0.0.1:5173",
        "http://localhost:5174", "http://127.0.0.1:5174",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)


class DetectionConfig(BaseModel):
    threshold_method: str = Field("Sabit Threshold")
    threshold: int = Field(25, ge=0, le=255)
    blur_kernel: int = Field(21, ge=1, le=51)
    min_area: float = Field(600, ge=0, le=10000)

    @field_validator("threshold_method")
    @classmethod
    def valid_method(cls, value: str) -> str:
        if value not in METHODS:
            raise ValueError("threshold_method Sabit Threshold veya Otsu Threshold olmalidir.")
        return value

    @field_validator("blur_kernel")
    @classmethod
    def odd_kernel(cls, value: int) -> int:
        if value % 2 == 0:
            raise ValueError("Gaussian Blur kernel tek sayi olmalidir.")
        return value


class ExperimentRequest(BaseModel):
    sequences: list[str] = Field(min_length=1, max_length=6)
    methods: list[str] = Field(default_factory=lambda: list(METHODS), min_length=1, max_length=2)
    config: DetectionConfig = DetectionConfig()


def _jpeg_b64(image: np.ndarray, quality: int = 78) -> str:
    if image.ndim == 2:
        image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    ok, encoded = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise ValueError("Goruntu JPEG'e donusturulemedi.")
    return base64.b64encode(encoded).decode("ascii")


def _is_near_black_frame(frame: np.ndarray) -> bool:
    """Identify empty end cards so they do not replace a useful video preview."""
    return frame.size > 0 and float(frame.mean()) <= 2.0


def _should_update_video_preview(is_near_black: bool, has_non_black_preview: bool) -> bool:
    return not is_near_black or not has_non_black_preview


def _read_csv(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        return []
    with path.open("r", newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def _write_web_results(rows: list[dict[str, Any]]) -> None:
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    new_file = not WEB_CDNET_CSV.exists() or WEB_CDNET_CSV.stat().st_size == 0
    with WEB_CDNET_CSV.open("a", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=CSV_FIELDS, extrasaction="ignore")
        if new_file:
            writer.writeheader()
        writer.writerows(rows)


state_lock = threading.RLock()
live_sessions: dict[str, dict[str, Any]] = {}
jobs: dict[str, dict[str, Any]] = {}


def _new_job(kind: str, **values: Any) -> dict[str, Any]:
    job_id = str(uuid.uuid4())
    job = {
        "id": job_id, "kind": kind, "status": "queued", "progress": 0.0,
        "processed_frames": 0, "total_frames": 0, "detections": 0,
        "current_frame": None, "current_sequence": None, "message": "Is kuyruga alindi.",
        "error": None, "preview_id": 0, "preview": None, "result": None,
        "cancel_event": threading.Event(), "created_at": datetime.now(timezone.utc).isoformat(),
        **values,
    }
    with state_lock:
        jobs[job_id] = job
    return job


def _job_snapshot(job_id: str, after_preview_id: int | None = None) -> dict[str, Any]:
    with state_lock:
        job = jobs.get(job_id)
        if job is None:
            raise HTTPException(404, "Is bulunamadi.")
        result = {
            key: value for key, value in job.items()
            if key not in {"cancel_event", "task", "thread", "upload_path", "config"}
        }
        if after_preview_id is not None and after_preview_id == job["preview_id"]:
            result["preview"] = None
        return result


def _set_job(job_id: str, **changes: Any) -> None:
    with state_lock:
        if job_id in jobs:
            jobs[job_id].update(changes)


def _process_frame(detector: FrameDifferencer, frame: np.ndarray, config: dict[str, Any]):
    started = time.perf_counter()
    _, mask, annotated, count = detector.process(
        frame,
        threshold=config["threshold"],
        blur_kernel=config["blur_kernel"],
        min_area=config["min_area"],
        threshold_method=config["threshold_method"],
    )
    elapsed_ms = (time.perf_counter() - started) * 1000
    return mask, annotated, count, detector.last_threshold_value, elapsed_ms


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "service": "Hareket Algılayan Güvenlik Kamerası", "timestamp": datetime.now(timezone.utc).isoformat()}


@app.get("/api/config")
def config() -> dict[str, Any]:
    return {
        "algorithm": "Frame Differencing",
        "methods": list(METHODS),
        "defaults": DetectionConfig().model_dump(),
        "limits": {
            "threshold": [0, 255],
            "blur_kernel": [1, 51],
            "min_area": [0, 10000],
            "blur_kernel_must_be_odd": True,
        },
        "camera_mode": "browser_getUserMedia",
    }


@app.post("/api/live-sessions")
def create_live_session(body: DetectionConfig) -> dict[str, Any]:
    session_id = str(uuid.uuid4())
    detector = FrameDifferencer()
    with state_lock:
        live_sessions[session_id] = {
            "id": session_id, "config": body.model_dump(), "detector": detector, "cancelled": False,
        }
    return {"id": session_id, "status": "ready", "config": body.model_dump(), "stream_url": f"/api/live-sessions/{session_id}/stream"}


@app.put("/api/live-sessions/{session_id}/config")
def update_live_config(session_id: str, body: DetectionConfig) -> dict[str, Any]:
    with state_lock:
        session = live_sessions.get(session_id)
        if session is None or session["cancelled"]:
            raise HTTPException(404, "Canli oturum bulunamadi.")
        session["config"] = body.model_dump()
    return {"id": session_id, "config": body.model_dump(), "message": "Ayarlar sonraki karelere uygulandi."}


@app.delete("/api/live-sessions/{session_id}")
def stop_live_session(session_id: str) -> dict[str, str]:
    with state_lock:
        session = live_sessions.pop(session_id, None)
        if session is not None:
            session["cancelled"] = True
    if session is None:
        raise HTTPException(404, "Canli oturum bulunamadi.")
    return {"id": session_id, "status": "stopped"}


@app.websocket("/api/live-sessions/{session_id}/stream")
async def live_stream(websocket: WebSocket, session_id: str) -> None:
    with state_lock:
        session = live_sessions.get(session_id)
    if session is None:
        await websocket.close(code=4404, reason="Canli oturum bulunamadi")
        return
    await websocket.accept()
    frame_index = 0
    last_received = time.perf_counter()
    try:
        while True:
            message = await websocket.receive_json()
            payload = message.get("frame", "")
            if "," in payload:
                payload = payload.split(",", 1)[1]
            try:
                image_bytes = base64.b64decode(payload, validate=True)
                frame = cv2.imdecode(np.frombuffer(image_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
            except Exception as exc:
                await websocket.send_json({"type": "error", "message": f"Kamera karesi cozulemedi: {exc}"})
                continue
            if frame is None or frame.size == 0:
                await websocket.send_json({"type": "error", "message": "Kamera karesi bos veya gecersiz."})
                continue
            config_now = dict(session["config"])
            output = await run_in_threadpool(_process_frame, session["detector"], frame, config_now)
            mask, annotated, count, threshold_used, elapsed_ms = output
            now = time.perf_counter()
            fps = 1 / (now - last_received) if now > last_received else 0.0
            last_received = now
            frame_index += 1
            await websocket.send_json({
                "type": "frame", "frame_index": frame_index, "algorithm": "Frame Differencing",
                "method": config_now["threshold_method"], "detections": count,
                "threshold_used": threshold_used, "fps": round(fps, 2),
                "processing_ms": round(elapsed_ms, 3),
                "gray": _jpeg_b64(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)),
                "mask": _jpeg_b64(mask), "annotated": _jpeg_b64(annotated),
            })
            if session["cancelled"]:
                break
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        try:
            await websocket.send_json({"type": "error", "message": f"Canli akis hatasi: {exc}"})
        except Exception:
            pass


def _run_video(job_id: str) -> None:
    with state_lock:
        job = jobs[job_id]
        video_path = Path(job["upload_path"])
        config_now = dict(job["config"])
        cancel_event: threading.Event = job["cancel_event"]
    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        _set_job(job_id, status="failed", error="Video acilamadi.", message="Video acilamadi.")
        video_path.unlink(missing_ok=True)
        return
    total = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    fps_source = float(capture.get(cv2.CAP_PROP_FPS) or 0)
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    detector = FrameDifferencer()
    _set_job(job_id, status="running", total_frames=total, source_fps=fps_source,
             width=width, height=height, message="Kareler sirayla isleniyor.")
    frame_number = 0
    detections_total = 0
    processing_total_ms = 0.0
    has_non_black_preview = False
    preview_step = max(1, math.ceil(max(total, 1) / 240))
    try:
        while not cancel_event.is_set():
            ok, frame = capture.read()
            if not ok:
                break
            frame_number += 1
            mask, annotated, count, threshold_used, elapsed_ms = _process_frame(detector, frame, config_now)
            detections_total += count
            processing_total_ms += elapsed_ms
            now = time.perf_counter()
            changes: dict[str, Any] = {
                "processed_frames": frame_number, "total_frames": total or frame_number,
                "progress": min(1.0, frame_number / total) if total else 0.0,
                "detections": detections_total, "processing_ms": elapsed_ms,
                "average_processing_ms": processing_total_ms / frame_number,
                "fps": frame_number / max(now - job["started_tick"], 1e-9),
                "current_frame": frame_number, "threshold_used": threshold_used,
                "message": "Video analiz ediliyor.",
            }
            if frame_number % preview_step == 0 or frame_number == total:
                is_near_black = _is_near_black_frame(frame)
                update_preview = _should_update_video_preview(is_near_black, has_non_black_preview)
                if not is_near_black:
                    has_non_black_preview = True
                if update_preview:
                    changes["preview_id"] = job["preview_id"] + 1
                    changes["preview"] = {
                        "original": _jpeg_b64(frame), "mask": _jpeg_b64(mask),
                        "annotated": _jpeg_b64(annotated),
                    }
            _set_job(job_id, **changes)
        capture.release()
        with state_lock:
            cancelled = jobs[job_id]["cancel_event"].is_set()
        status = "cancelled" if cancelled else "completed"
        result = {
            "processed_frames": frame_number, "total_frames": total,
            "detections": detections_total,
            "average_processing_ms": processing_total_ms / frame_number if frame_number else None,
            "processing_fps": frame_number / (processing_total_ms / 1000) if processing_total_ms else None,
            "source_fps": fps_source, "width": width, "height": height,
        }
        _set_job(job_id, status=status, progress=1.0 if status == "completed" else (frame_number / total if total else 0),
                 result=result, message="Video analizi tamamlandi." if status == "completed" else "Video analizi iptal edildi.")
    except Exception as exc:
        capture.release()
        _set_job(job_id, status="failed", error=str(exc), message="Video islenirken hata olustu.")
    finally:
        video_path.unlink(missing_ok=True)


@app.post("/api/video-jobs")
async def create_video_job(
    file: UploadFile = File(...),
    threshold_method: str = Form("Sabit Threshold"),
    threshold: int = Form(25),
    blur_kernel: int = Form(21),
    min_area: float = Form(600),
) -> dict[str, Any]:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_VIDEO_SUFFIXES:
        raise HTTPException(415, "Desteklenen video formatlari: MP4, AVI, MOV, MKV ve WebM.")
    try:
        cfg = DetectionConfig(
            threshold_method=threshold_method, threshold=threshold,
            blur_kernel=blur_kernel, min_area=min_area,
        )
    except Exception as exc:
        raise HTTPException(422, str(exc)) from exc
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    path = UPLOAD_DIR / f"{uuid.uuid4().hex}{suffix}"
    size = 0
    try:
        with path.open("wb") as destination:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise HTTPException(413, "Video boyutu en fazla 512 MB olabilir.")
                destination.write(chunk)
    except Exception:
        path.unlink(missing_ok=True)
        raise
    finally:
        await file.close()
    if size == 0:
        path.unlink(missing_ok=True)
        raise HTTPException(400, "Yuklenen dosya bos.")
    job = _new_job("video", filename=Path(file.filename or "video").name, file_size=size,
                   upload_path=str(path), config=cfg.model_dump(), started_tick=time.perf_counter())
    job["task"] = asyncio.create_task(asyncio.to_thread(_run_video, job["id"]))
    return _job_snapshot(job["id"])


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str, after_preview_id: int | None = None) -> dict[str, Any]:
    return _job_snapshot(job_id, after_preview_id)


@app.post("/api/jobs/{job_id}/cancel")
def cancel_job(job_id: str) -> dict[str, str]:
    with state_lock:
        job = jobs.get(job_id)
        if job is None:
            raise HTTPException(404, "Is bulunamadi.")
        if job["status"] in {"completed", "failed", "cancelled"}:
            return {"id": job_id, "status": job["status"]}
        job["cancel_event"].set()
        job["message"] = "Iptal istegi alindi."
        job["status"] = "cancelling"
    return {"id": job_id, "status": "cancelling"}


def _cdnet_worker(job_id: str, sequences: list[str], methods: list[str], config_now: dict[str, Any]) -> None:
    with state_lock:
        job = jobs[job_id]
        cancel_event: threading.Event = job["cancel_event"]
    run_id = str(uuid.uuid4())
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    sequence_metadata = {}
    total_frames = 0
    for sequence in sequences:
        inputs, _, _, roi = read_sequence(CDNET_ROOT / sequence)
        sequence_metadata[sequence] = len(inputs)
        total_frames += len(inputs) * len(methods)
    _set_job(job_id, status="running", total_frames=total_frames, message="CDnet sekanslari isleniyor.")
    rows: list[dict[str, Any]] = []
    completed_frames = 0
    for sequence in sequences:
        for method in methods:
            if cancel_event.is_set():
                break
            sequence_total = sequence_metadata[sequence]
            detector = FrameDifferencer()
            params = {
                "reset": {},
                "record": {
                    **config_now, "threshold_method": method,
                    "background_update": "not_applicable",
                },
            }
            preview_step = max(1, math.ceil(max(sequence_total, 1) / 180))

            def process(det: FrameDifferencer, frame: np.ndarray):
                _, mask, _, count = det.process(
                    frame,
                    threshold=config_now["threshold"],
                    blur_kernel=config_now["blur_kernel"],
                    min_area=config_now["min_area"],
                    threshold_method=method,
                )
                return mask, count

            def on_frame(event: dict[str, Any]) -> None:
                global_done = completed_frames + int(event["processed_frames"])
                sample = event["processed_frames"] % preview_step == 0 or event["processed_frames"] == sequence_total
                changes: dict[str, Any] = {
                    "processed_frames": global_done, "progress": global_done / max(total_frames, 1),
                    "current_sequence": sequence, "current_method": method,
                    "current_frame": event["frame_id"], "gt_status": event["ground_truth_status"],
                    "message": f"{sequence} / {method}: kare {event['frame_id']} isleniyor.",
                }
                if sample:
                    changes["preview_id"] = jobs[job_id]["preview_id"] + 1
                    changes["preview"] = {
                        "original": _jpeg_b64(event["original_frame"]),
                        "ground_truth": _jpeg_b64(event["ground_truth"]) if event["ground_truth"] is not None else None,
                        "prediction": _jpeg_b64(event["prediction"]),
                        "frame_id": event["frame_id"], "gt_status": event["ground_truth_status"],
                    }
                _set_job(job_id, **changes)

            try:
                result = evaluate_sequence(
                    CDNET_ROOT / sequence, detector, process, method,
                    params, run_id, "Sudenaz", on_frame=on_frame,
                    cancel_event=cancel_event,
                )
            except EvaluationCancelled:
                break
            result["started_at_utc"] = started
            result["parameters_json"] = json.dumps(params["record"], ensure_ascii=False, sort_keys=True)
            rows.append(result)
            completed_frames += sequence_total
            _set_job(job_id, results=list(rows), processed_frames=completed_frames)
        if cancel_event.is_set():
            break
    cancelled = cancel_event.is_set()
    if rows:
        output_rows = list(rows)
        for method in methods:
            method_rows = [row for row in rows if row["algorithm"] == method]
            if method_rows:
                macro = macro_average(method_rows)
                macro.update({
                    "experiment_id": run_id, "started_at_utc": started, "project": "Sudenaz",
                    "sequence": "MACRO_AVERAGE", "algorithm": method,
                    "parameters_json": "sequence-level unweighted mean",
                })
                output_rows.append(macro)
        _write_web_results(output_rows)
    try:
        csv_path = str(WEB_CDNET_CSV.relative_to(PROJECT_ROOT))
    except ValueError:
        csv_path = str(WEB_CDNET_CSV)
    result_payload = {
        "experiment_id": run_id, "sequences_completed": len({row["sequence"] for row in rows}),
        "results": rows, "csv_path": csv_path if rows else None,
    }
    _set_job(job_id, status="cancelled" if cancelled else "completed",
             progress=completed_frames / max(total_frames, 1), results=rows,
             result=result_payload, message="Deney iptal edildi." if cancelled else "CDnet deneyi tamamlandi.")


def _cdnet_worker_guarded(job_id: str, sequences: list[str], methods: list[str], config_now: dict[str, Any]) -> None:
    try:
        _cdnet_worker(job_id, sequences, methods, config_now)
    except Exception as exc:
        _set_job(job_id, status="failed", error=str(exc), message="CDnet deneyi sirasinda hata olustu.")


@app.get("/api/sequences")
def list_sequences() -> dict[str, Any]:
    sequences = []
    for name in FINAL_SEQUENCES:
        path = CDNET_ROOT / name
        if not path.is_dir():
            sequences.append({"name": name, "available": False})
            continue
        inputs, gts, _, temporal_roi = read_sequence(path)
        sequences.append({
            "name": name, "available": True, "input_frames": len(inputs),
            "ground_truth_frames": len(gts), "temporal_roi": list(temporal_roi),
        })
    return {"root_available": CDNET_ROOT.is_dir(), "sequences": sequences}


@app.post("/api/experiments")
def create_experiment(body: ExperimentRequest) -> dict[str, Any]:
    unknown = set(body.sequences) - set(FINAL_SEQUENCES)
    if unknown:
        raise HTTPException(422, f"Final sekans listesinde olmayan secim: {', '.join(sorted(unknown))}")
    unknown_methods = set(body.methods) - set(METHODS)
    if unknown_methods:
        raise HTTPException(422, f"Desteklenmeyen yontem: {', '.join(sorted(unknown_methods))}")
    if not CDNET_ROOT.is_dir():
        raise HTTPException(503, "CDnet2014/Sudenaz veri klasoru bulunamadi.")
    try:
        for sequence in body.sequences:
            read_sequence(CDNET_ROOT / sequence)
    except (OSError, ValueError) as exc:
        raise HTTPException(422, f"Sekans dogrulanamadi: {exc}") from exc
    job = _new_job("experiment", sequences=body.sequences, methods=body.methods,
                   config=body.config.model_dump(), results=[])
    worker = threading.Thread(
        target=_cdnet_worker_guarded,
        args=(job["id"], body.sequences, body.methods, body.config.model_dump()),
        name=f"sudenaz-cdnet-{job['id'][:8]}",
        daemon=True,
    )
    job["thread"] = worker
    worker.start()
    return _job_snapshot(job["id"])


@app.get("/api/experiments/{job_id}")
def get_experiment(job_id: str, after_preview_id: int | None = None) -> dict[str, Any]:
    result = _job_snapshot(job_id, after_preview_id)
    if result["kind"] != "experiment":
        raise HTTPException(404, "CDnet deneyi bulunamadi.")
    return result


@app.get("/api/results")
def get_results(include_legacy: bool = False) -> dict[str, Any]:
    original_final = _read_csv(FINAL_RESULTS_CSV)
    highway_rows = _read_csv(SUPPLEMENT_RESULTS_CSV)
    final = [row for row in original_final if row.get("sequence") != "MACRO_AVERAGE"]
    final.extend(row for row in highway_rows if row.get("sequence") != "MACRO_AVERAGE")
    previous_macros = {row.get("algorithm"): row for row in original_final if row.get("sequence") == "MACRO_AVERAGE"}
    for method in METHODS:
        numeric_rows = []
        for row in final:
            if row.get("algorithm") != method:
                continue
            numeric = dict(row)
            for key in ("precision", "recall", "f1", "iou", "fpr", "fnr", "pwc_percent", "fpr_s"):
                value = row.get(key)
                numeric[key] = float(value) if value not in (None, "") else None
            numeric_rows.append(numeric)
        averaged = macro_average(numeric_rows)
        macro = dict(previous_macros.get(method, {}))
        macro.update({key: "" if value is None else str(value) for key, value in averaged.items()})
        final.append(macro)
    web_results = _read_csv(WEB_CDNET_CSV)
    live = _read_csv(LIVE_RESULTS_CSV)
    response: dict[str, Any] = {
        "final_results": final,
        "web_experiments": web_results,
        "live_measurements": live,
        "sources": {
            "final_results": FINAL_RESULTS_CSV.name,
            "supplemental_results": SUPPLEMENT_RESULTS_CSV.name,
            "web_experiments": WEB_CDNET_CSV.name,
            "live_measurements": LIVE_RESULTS_CSV.name,
        },
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    if include_legacy:
        response["legacy_included"] = True
    return response


@app.get("/api/report")
def get_report() -> dict[str, Any]:
    report_path = PROJECT_ROOT / "report" / "rapor.md"
    readme_path = PROJECT_ROOT / "README.md"
    return {
        "title": "Hareket Algılayan Güvenlik Kamerası",
        "methodology": report_path.read_text(encoding="utf-8") if report_path.exists() else "Rapor dosyasi bulunamadi.",
        "readme": readme_path.read_text(encoding="utf-8") if readme_path.exists() else "README bulunamadi.",
        "sources": [
            "CDnet 2014 benchmark",
            "OpenCV image thresholding",
            "OpenCV smoothing images",
            "OpenCV contour features",
            "OpenCV morphological transformations",
            "Otsu, 1979",
        ],
    }


@app.get("/api/report/pdf")
def download_report_pdf() -> Response:
    from app.report_pdf import build_report_pdf
    pdf = build_report_pdf(PROJECT_ROOT, FINAL_RESULTS_CSV, CDNET_ROOT, SUPPLEMENT_RESULTS_CSV)
    return Response(content=pdf, media_type="application/pdf", headers={
        "Content-Disposition": 'attachment; filename="sudenaz_ieee_rapor.pdf"',
    })
