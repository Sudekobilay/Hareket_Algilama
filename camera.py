"""Webcam veya video dosyasını GUI'den bağımsız okuyup son kareyi sunar."""
from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Optional, Union

import cv2
import numpy as np

Source = Union[int, str]


class CameraStream:
    """OpenCV kaynak okuyucusu. Tk ana iş parçacığı yalnızca kareyi tüketir."""

    def __init__(self) -> None:
        self._capture: Optional[cv2.VideoCapture] = None
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._frame: Optional[np.ndarray] = None
        self._error: Optional[str] = None
        self._running = False
        self._fps = 0.0
        self._source: Optional[Source] = None
        self._video = False

    def start(self, source: Source = 0) -> bool:
        if self._capture is not None:
            self.stop()
        self._error = None
        self._source = source
        self._video = isinstance(source, str)
        # Windows'ta DirectShow webcam açılışını daha tutarlı yapar.
        backend = cv2.CAP_DSHOW if isinstance(source, int) and hasattr(cv2, "CAP_DSHOW") else cv2.CAP_ANY
        self._capture = cv2.VideoCapture(source, backend) if backend != cv2.CAP_ANY else cv2.VideoCapture(source)
        if not self._capture.isOpened():
            self._capture.release()
            self._capture = None
            label = f"video dosyası ({Path(source).name})" if isinstance(source, str) else "varsayılan kamera"
            self._error = f"{label} açılamadı. Kaynağın bağlı/erişilebilir olduğunu ve izinleri kontrol edin."
            return False
        self._stop.clear()
        self._running = True
        self._thread = threading.Thread(target=self._read_loop, name="video-reader", daemon=True)
        self._thread.start()
        return True

    def _read_loop(self) -> None:
        last = time.perf_counter()
        while not self._stop.is_set():
            capture = self._capture
            if capture is None:
                break
            ok, frame = capture.read()
            now = time.perf_counter()
            if not ok:
                if self._video and not self._stop.is_set():
                    capture.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    ok, frame = capture.read()
                    if not ok:
                        self._error = "Video dosyasından kare okunamadı veya dosya boş."
                        break
                else:
                    self._error = "Kameradan görüntü alınamadı. Bağlantıyı ve kamera izinlerini kontrol edin."
                    break
            dt = now - last
            last = now
            with self._lock:
                self._frame = frame
                self._fps = 1.0 / dt if dt > 0 else 0.0
            if self._video:
                source_fps = self._capture.get(cv2.CAP_PROP_FPS) or 25.0
                self._stop.wait(max(0.001, 1.0 / min(source_fps, 60.0)))
        self._running = False

    def get_frame(self) -> tuple[Optional[np.ndarray], float]:
        with self._lock:
            return (self._frame.copy() if self._frame is not None else None, self._fps)

    @property
    def error(self) -> Optional[str]:
        return self._error

    @property
    def running(self) -> bool:
        return self._running

    def stop(self) -> None:
        self._stop.set()
        thread = self._thread
        if thread and thread.is_alive():
            thread.join(timeout=2.0)
        if self._capture is not None:
            self._capture.release()
        self._capture = None
        self._thread = None
        self._running = False
        with self._lock:
            self._frame = None
            self._fps = 0.0
