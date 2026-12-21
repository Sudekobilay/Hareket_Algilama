"""Frame Differencing adımlarını uygulayan saf görüntü işleme modülü."""
from __future__ import annotations

import cv2
import numpy as np


class FrameDifferencer:
    def __init__(self) -> None:
        self.previous_gray = None
        self.last_threshold_method = "Sabit Threshold"
        self.last_threshold_value = None

    @staticmethod
    def _odd(value: int) -> int:
        value = max(1, int(value))
        return value if value % 2 else value + 1

    def reset(self) -> None:
        self.previous_gray = None
        self.last_threshold_value = None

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
        count = 0
        for contour in contours:
            if cv2.contourArea(contour) < float(min_area):
                continue
            x, y, w, h = cv2.boundingRect(contour)
            cv2.rectangle(annotated, (x, y), (x + w, y + h), (40, 220, 80), 2)
            cv2.putText(annotated, f"Hareket: {cv2.contourArea(contour):.0f}px", (x, max(18, y - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (40, 220, 80), 1, cv2.LINE_AA)
            count += 1
        return gray, mask, annotated, count
