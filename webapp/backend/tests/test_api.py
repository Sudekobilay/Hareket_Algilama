from __future__ import annotations

import base64
import csv
import time
from pathlib import Path

import cv2
import numpy as np
from fastapi.testclient import TestClient

from app import main


def _make_sequence(root: Path, name: str = "office") -> Path:
    folder = root / name
    (folder / "input").mkdir(parents=True)
    (folder / "groundtruth").mkdir()
    height, width = 40, 48
    roi = np.full((height, width), 255, np.uint8)
    assert cv2.imwrite(str(folder / "ROI.bmp"), roi)
    (folder / "temporalROI.txt").write_text("1 4\n", encoding="ascii")
    for index in range(1, 5):
        frame = np.full((height, width, 3), 30, np.uint8)
        gt = np.zeros((height, width), np.uint8)
        if index >= 3:
            frame[12:25, 16:29] = 220
            gt[12:25, 16:29] = 255
        assert cv2.imwrite(str(folder / "input" / f"in{index:06d}.jpg"), frame)
        assert cv2.imwrite(str(folder / "groundtruth" / f"gt{index:06d}.png"), gt)
    return folder


def _wait_for_job(client: TestClient, job_id: str, path: str = "/api/jobs", timeout: float = 10):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        response = client.get(f"{path}/{job_id}")
        assert response.status_code == 200, response.text
        job = response.json()
        if job["status"] in {"completed", "failed", "cancelled"}:
            return job
        time.sleep(0.025)
    raise AssertionError(f"Job did not finish: {job_id}")


def test_health_config_and_validation():
    with TestClient(main.app) as client:
        assert client.get("/api/health").json()["status"] == "ok"
        config = client.get("/api/config").json()
        assert config["algorithm"] == "Frame Differencing"
        assert client.post("/api/experiments", json={"sequences": ["highway"]}).status_code == 422
        assert client.post("/api/experiments", json={
            "sequences": ["office"], "config": {"blur_kernel": 4},
        }).status_code == 422


def test_live_websocket_processes_frames_and_reports_threshold():
    frame = np.full((40, 48, 3), 35, np.uint8)
    ok, encoded = cv2.imencode(".jpg", frame)
    assert ok
    payload = base64.b64encode(encoded).decode("ascii")
    with TestClient(main.app) as client:
        session = client.post("/api/live-sessions", json={
            "threshold_method": "Sabit Threshold",
            "threshold": 20, "blur_kernel": 3, "min_area": 0,
        }).json()
        with client.websocket_connect(session["stream_url"]) as websocket:
            outputs = []
            for _ in range(3):
                websocket.send_json({"frame": payload})
                outputs.append(websocket.receive_json())
        assert [item["frame_index"] for item in outputs] == [1, 2, 3]
        assert outputs[0]["threshold_used"] is None
        assert outputs[-1]["mask"] and outputs[-1]["annotated"]
        assert client.delete(f"/api/live-sessions/{session['id']}").status_code == 200


def test_video_upload_runs_and_cleans_temporary_file(tmp_path: Path, monkeypatch):
    video = tmp_path / "synthetic.avi"
    writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"MJPG"), 8, (48, 40))
    assert writer.isOpened()
    for i in range(5):
        frame = np.full((40, 48, 3), 30, np.uint8)
        if i >= 3:
            frame[12:25, 16:29] = 220
        writer.write(frame)
    writer.release()
    monkeypatch.setattr(main, "UPLOAD_DIR", tmp_path / "uploads")
    with TestClient(main.app) as client:
        response = client.post(
            "/api/video-jobs",
            files={"file": ("synthetic.avi", video.read_bytes(), "video/x-msvideo")},
            data={
                "threshold_method": "Sabit Threshold",
                "threshold": "20", "blur_kernel": "3", "min_area": "0",
            },
        )
        assert response.status_code == 200, response.text
        job = _wait_for_job(client, response.json()["id"])
        assert job["status"] == "completed", job
        assert job["processed_frames"] == 5
        assert job["preview"] and job["result"]["average_processing_ms"] is not None
    assert not list((tmp_path / "uploads").glob("*"))


def test_cdnet_experiment_previews_and_writes_only_web_csv(tmp_path: Path, monkeypatch):
    data_root = tmp_path / "cdnet"
    _make_sequence(data_root)
    output_csv = tmp_path / "web-results.csv"
    monkeypatch.setattr(main, "CDNET_ROOT", data_root)
    monkeypatch.setattr(main, "WEB_CDNET_CSV", output_csv)
    with TestClient(main.app) as client:
        listing = client.get("/api/sequences").json()
        assert listing["sequences"][0]["available"] is True
        response = client.post("/api/experiments", json={
            "sequences": ["office"],
            "methods": ["Sabit Threshold", "Otsu Threshold"],
            "config": {
                "threshold_method": "Sabit Threshold",
                "threshold": 20, "blur_kernel": 3, "min_area": 0,
            },
        })
        assert response.status_code == 200, response.text
        job = _wait_for_job(client, response.json()["id"], "/api/experiments")
        assert job["status"] == "completed", job.get("error")
        assert job["processed_frames"] == 8
        assert job["preview"]["frame_id"] == 4
        assert job["preview"]["gt_status"] == "scored"
        assert job["result"]["sequences_completed"] == 1
    with output_csv.open(newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    assert [row["sequence"] for row in rows] == [
        "office", "office", "MACRO_AVERAGE", "MACRO_AVERAGE",
    ]
