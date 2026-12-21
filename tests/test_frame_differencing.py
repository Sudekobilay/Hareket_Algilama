import unittest

import numpy as np

from src.frame_differencing import FrameDifferencer


class FrameDifferencerTests(unittest.TestCase):
    def test_first_frame_is_reference_and_produces_no_motion(self):
        detector = FrameDifferencer()
        frame = np.zeros((96, 128, 3), dtype=np.uint8)
        _gray, mask, _annotated, count = detector.process(frame, blur_kernel=3, min_area=10)
        self.assertEqual(int(mask.max()), 0)
        self.assertEqual(count, 0)

    def test_fixed_and_otsu_both_detect_a_synthetic_change(self):
        for method in ("Sabit Threshold", "Otsu Threshold"):
            detector = FrameDifferencer()
            background = np.zeros((96, 128, 3), dtype=np.uint8)
            changed = background.copy()
            changed[30:62, 40:74] = 255
            detector.process(background, blur_kernel=3, min_area=10, threshold_method=method)
            _gray, mask, _annotated, count = detector.process(
                changed, blur_kernel=3, min_area=10, threshold_method=method,
            )
            self.assertGreater(int(mask.max()), 0, method)
            self.assertGreater(count, 0, method)

    def test_nearby_motion_region_keeps_short_lived_track_id(self):
        detector = FrameDifferencer()
        first = detector._track_boxes([(40, 30, 34, 32)], (96, 128, 3))
        second = detector._track_boxes([(44, 30, 34, 32)], (96, 128, 3))
        self.assertEqual(second[0]["id"], first[0]["id"])


if __name__ == "__main__":
    unittest.main()
