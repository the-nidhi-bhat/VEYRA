import json
import unittest
from pathlib import Path

from experiment_011 import benchmark_runner
from experiment_011.simulator import SCENARIOS


class Experiment011BenchmarkTests(unittest.TestCase):
    def test_calibration_and_evaluation_seed_ranges_do_not_overlap(self):
        calibration = {benchmark_runner.MASTER_SEED + i for i in range(benchmark_runner.CALIBRATION_SESSIONS)}
        evaluation = {benchmark_runner.EVALUATION_SEED_BASE + scenario * 1000 + session
                      for scenario in range(len(SCENARIOS))
                      for session in range(benchmark_runner.EVALUATION_SESSIONS_PER_SCENARIO)}
        self.assertFalse(calibration & evaluation)
        self.assertEqual((len(calibration), len(evaluation)), (50, 1100))

    def test_confusion_metrics_use_labels_and_predictions_and_mark_zero_denominators(self):
        positives = [
            {"ground_truth": {"x": True}, "predictions": {"x": True}, "detection_delay_requests": {"x": 2}},
            {"ground_truth": {"x": True}, "predictions": {"x": False}, "detection_delay_requests": {"x": None}},
        ]
        negatives = [
            {"ground_truth": {"x": False}, "predictions": {"x": True}, "detection_delay_requests": {"x": None}},
            {"ground_truth": {"x": False}, "predictions": {"x": False}, "detection_delay_requests": {"x": None}},
        ]
        metrics = benchmark_runner._metrics(positives, negatives, "x")
        self.assertEqual((metrics["TP"], metrics["FP"], metrics["TN"], metrics["FN"]), (1, 1, 1, 1))
        self.assertEqual((metrics["precision"], metrics["recall"], metrics["false_positive_rate"]), (.5, .5, .5))
        undefined = benchmark_runner._metrics([], [], "x")
        self.assertIsNone(undefined["precision"])
        self.assertIsNone(undefined["recall"])
        self.assertIsNone(undefined["false_positive_rate"])
        self.assertAlmostEqual(benchmark_runner._wilson(0, 100)[1], 0.03699349820698568)

    def test_final_benchmark_has_clean_controls_for_each_signal(self):
        path = Path(__file__).resolve().parents[1] / "experiment_011" / "benchmark_results.json"
        result = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(result["protocol"]["calibration_sessions"], 50)
        self.assertEqual(result["protocol"]["evaluation_sessions"], 1100)
        for dimensions in result["scenario_results"].values():
            for metrics in dimensions.values():
                self.assertEqual(metrics["no_change_control_sessions"], 100)
                self.assertEqual(metrics["false_alarms_on_no_change_controls"], 0)


if __name__ == "__main__":
    unittest.main()
