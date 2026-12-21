import sys
import threading
import unittest
from pathlib import Path
from contextlib import redirect_stderr
from io import StringIO
from unittest.mock import patch

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.cdnet_evaluator import EvaluationCancelled, evaluate_sequence, matched_frame_ids, metrics, score_frame


class CdnetScoringTests(unittest.TestCase):
    @staticmethod
    def _evaluate(on_frame=None, cancel_event=None):
        prediction = np.array([[255, 0], [255, 0]], dtype=np.uint8)
        inputs = {index: Path(f"in{index}") for index in range(1, 5)}
        gts = {index: Path(f"gt{index}") for index in (1, 3, 4)}
        roi = np.ones((2, 2), dtype=bool)
        ground_truth = {
            "gt1": np.array([[255, 0], [0, 255]], dtype=np.uint8),
            "gt3": np.full((2, 2), 170, dtype=np.uint8),
            "gt4": np.full((2, 2), 255, dtype=np.uint8),
        }

        def fake_imread(path, _flags):
            name = Path(path).name
            if name.startswith("in"):
                return np.full((2, 2, 3), int(name[2:]) * 20, dtype=np.uint8)
            return ground_truth.get(name)

        with patch("src.cdnet_evaluator.read_sequence", return_value=(inputs, gts, roi, (1, 3))), \
             patch("src.cdnet_evaluator.cv2.imread", side_effect=fake_imread):
            return evaluate_sequence(
                Path("synthetic"),
                detector=object(),
                process=lambda _detector, _frame: prediction.copy(),
                algorithm="test",
                parameters={},
                experiment_id="test-id",
                project="test-project",
                on_frame=on_frame,
                cancel_event=cancel_event,
            )

    def test_optional_callback_reports_preview_progress_and_gt_status(self):
        baseline = self._evaluate()
        events = []
        with_callback = self._evaluate(events.append)

        self.assertEqual([event["frame_id"] for event in events], [1, 2, 3, 4])
        self.assertEqual([event["processed_frames"] for event in events], [1, 2, 3, 4])
        self.assertEqual([event["total_frames"] for event in events], [4] * 4)
        self.assertEqual([event["progress"] for event in events], [0.25, 0.5, 0.75, 1.0])
        self.assertEqual(
            [event["ground_truth_status"] for event in events],
            ["scored", "missing_ground_truth", "no_valid_pixels", "outside_temporal_roi"],
        )
        self.assertEqual(events[0]["original_frame"].shape, (2, 2, 3))
        self.assertEqual(events[0]["ground_truth"].shape, (2, 2))
        self.assertEqual(events[0]["prediction"].shape, (2, 2))
        self.assertIsNone(events[1]["ground_truth"])
        self.assertIsNone(events[3]["ground_truth"])
        self.assertTrue(events[0]["scored"])
        self.assertFalse(events[1]["scored"])
        self.assertEqual(baseline["processed_frames"], with_callback["processed_frames"])
        self.assertEqual(baseline["scored_frames"], with_callback["scored_frames"])
        self.assertEqual(baseline["ignored_frames"], with_callback["ignored_frames"])
        for key in ("tp", "fp", "fn", "tn", "precision", "recall", "f1", "iou", "fpr", "fnr", "pwc_percent"):
            self.assertEqual(baseline[key], with_callback[key], key)

    def test_callback_exception_is_reported_and_does_not_change_metrics(self):
        baseline = self._evaluate()
        stderr = StringIO()
        with redirect_stderr(stderr):
            actual = self._evaluate(lambda _event: (_ for _ in ()).throw(RuntimeError("preview failed")))

        self.assertIn("callback disabled at frame 1", stderr.getvalue())
        for key in ("tp", "fp", "fn", "tn", "precision", "recall", "f1", "iou", "fpr", "fnr", "pwc_percent"):
            self.assertEqual(baseline[key], actual[key], key)
        self.assertEqual(actual["processed_frames"], 4)

    def test_cancel_event_stops_before_next_frame_without_partial_result(self):
        cancel_event = threading.Event()
        events = []

        def cancel_after_first_frame(event):
            events.append(event)
            cancel_event.set()

        with self.assertRaises(EvaluationCancelled):
            self._evaluate(cancel_after_first_frame, cancel_event)
        self.assertEqual([event["frame_id"] for event in events], [1])

    def test_roi_and_unknown_labels_are_ignored_shadow_is_background(self):
        gt = np.array([[255, 0, 50, 170], [0, 255, 85, 0]], dtype=np.uint8)
        roi = np.array([[255, 255, 255, 255], [255, 255, 0, 255]], dtype=np.uint8) > 0
        pred = np.array([[255, 255, 255, 255], [0, 255, 255, 0]], dtype=np.uint8)
        counts = score_frame(pred, gt, roi)
        self.assertEqual((counts["tp"], counts["fp"], counts["fn"], counts["tn"]), (2, 2, 0, 2))
        self.assertEqual(counts["shadow_pixels"], 1)
        self.assertEqual(counts["shadow_fp"], 1)
        self.assertAlmostEqual(metrics(counts)["fpr_s"], 1.0)

    def test_metrics_and_pwc_percent(self):
        result = metrics({"tp": 6, "fp": 2, "fn": 2, "tn": 10,
                          "shadow_pixels": 0, "shadow_fp": 0})
        self.assertAlmostEqual(result["precision"], 0.75)
        self.assertAlmostEqual(result["recall"], 0.75)
        self.assertAlmostEqual(result["f1"], 0.75)
        self.assertAlmostEqual(result["iou"], 0.6)
        self.assertAlmostEqual(result["fpr"], 1 / 6)
        self.assertAlmostEqual(result["fnr"], 0.25)
        self.assertAlmostEqual(result["pwc_percent"], 20.0)
        self.assertIsNone(result["fpr_s"])

    def test_invalid_gt_label_fails_closed(self):
        with self.assertRaises(ValueError):
            score_frame(np.zeros((1, 1), np.uint8), np.array([[42]], np.uint8), np.ones((1, 1), bool))

    def test_missing_gt_id_is_not_shifted_to_neighbor_frame(self):
        matched, missing = matched_frame_ids([1, 2, 3], [1, 3], 1, 3)
        self.assertEqual(matched, [1, 3])
        self.assertEqual(missing, [2])


if __name__ == "__main__":
    unittest.main()
