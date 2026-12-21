"""Frame Differencing adımlarını uygulayan saf görüntü işleme modülü."""
from __future__ import annotations

import cv2
import numpy as np


class FrameDifferencer:
    def __init__(self) -> None:
        self.previous_gray = None
        self.last_threshold_method = "Sabit Threshold"
        self.last_threshold_value = None
        self._tracks: dict[int, tuple[float, float, int]] = {}
        self._next_track_id = 1
        self.last_tracks: list[dict[str, int]] = []

    @staticmethod
    def _odd(value: int) -> int:
        value = max(1, int(value))
        return value if value % 2 else value + 1

    def reset(self) -> None:
        self.previous_gray = None
        self.last_threshold_value = None
        self._tracks.clear()
        self._next_track_id = 1
        self.last_tracks = []

    def _track_boxes(self, boxes, frame_shape):
        """Assign short-lived IDs to nearby moving regions (not semantic identities)."""
        height, width = frame_shape[:2]
        max_distance = max(32.0, min(width, height) * 0.12)
        centers = [(x + box_w / 2, y + box_h / 2) for x, y, box_w, box_h in boxes]
        candidates = []
        for index, (cx, cy) in enumerate(centers):
            for track_id, (old_x, old_y, _missed) in self._tracks.items():
                distance = ((cx - old_x) ** 2 + (cy - old_y) ** 2) ** 0.5
                if distance <= max_distance:
                    candidates.append((distance, track_id, index))
        assignments: dict[int, int] = {}
        used_tracks: set[int] = set()
        for _distance, track_id, index in sorted(candidates):
            if track_id not in used_tracks and index not in assignments:
                assignments[index] = track_id
                used_tracks.add(track_id)

        next_tracks = {}
        output = []
        for index, (x, y, box_w, box_h) in enumerate(boxes):
            track_id = assignments.get(index)
            if track_id is None:
                track_id = self._next_track_id
                self._next_track_id += 1
            cx, cy = centers[index]
            next_tracks[track_id] = (cx, cy, 0)
            output.append({"id": track_id, "x": x, "y": y, "width": box_w, "height": box_h})
        for track_id, (cx, cy, missed) in self._tracks.items():
            if track_id not in used_tracks and missed < 3:
                next_tracks[track_id] = (cx, cy, missed + 1)
        self._tracks = next_tracks
        self.last_tracks = output
        return output

    def process(
        self,
        frame,
        threshold: int = 25,
        blur_kernel: int = 21,
        min_area: float = 600.0,
        threshold_method: str = "Sabit Threshold",
    ):
        """gray, threshold-mask, annotated-frame, detected-contour-count döndürür."""
        if threshold_method not in ("Sabit Threshold", "Otsu Threshold"):
            raise ValueError(f"Bilinmeyen eşikleme yöntemi: {threshold_method}")
        self.last_threshold_method = threshold_method
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (self._odd(blur_kernel),) * 2, 0)
        annotated = frame.copy()
        if self.previous_gray is None or self.previous_gray.shape != gray.shape:
            self.previous_gray = gray
            self.last_threshold_value = None
            self._tracks.clear()
            self.last_tracks = []
            return gray, np.zeros_like(gray), annotated, 0

        # absdiff, ardışık iki bulanık gri kare arasındaki değişimi ölçer.
        difference = cv2.absdiff(self.previous_gray, gray)
        self.previous_gray = gray
        if threshold_method == "Otsu Threshold":
            # Otsu eşiği mevcut kare farkı histogramından otomatik seçilir.
            used_threshold, mask = cv2.threshold(
                difference, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU
            )
        else:
            # Sabit eşik, önceki uygulamadaki varsayılan ve davranışı korur.
            used_threshold = int(threshold)
            _, mask = cv2.threshold(difference, used_threshold, 255, cv2.THRESH_BINARY)
        self.last_threshold_value = float(used_threshold)
        # Küçük boşlukları kapatıp hareket bölgelerini birleştir.
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        mask = cv2.dilate(mask, kernel, iterations=2)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=1)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        boxes = []
        for contour in contours:
            if cv2.contourArea(contour) < float(min_area):
                continue
            x, y, w, h = cv2.boundingRect(contour)
            boxes.append((x, y, w, h))
        tracks = self._track_boxes(boxes, frame.shape)
        for track, contour in zip(tracks, [c for c in contours if cv2.contourArea(c) >= float(min_area)]):
            x, y, w, h = track["x"], track["y"], track["width"], track["height"]
            cv2.rectangle(annotated, (x, y), (x + w, y + h), (40, 220, 80), 2)
            cv2.putText(annotated, f"Bolge #{track['id']} {cv2.contourArea(contour):.0f}px", (x, max(18, y - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (40, 220, 80), 1, cv2.LINE_AA)
        return gray, mask, annotated, len(tracks)
