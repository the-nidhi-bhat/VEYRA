import tempfile
import unittest
from pathlib import Path

from experiment_013.benchmark_runner import (
    CALIBRATION_COUNT, CALIBRATION_SEED_BASE, EVALUATION_PER_SCENARIO,
    EVALUATION_SEED_BASE, SCENARIO_SEED_STRIDE, _metrics, run_benchmark, _session_row,
)
from experiment_013.simulator import SCENARIOS
from experiment_013.detectors import MatchedTelemetryDetector
from experiment_013.simulator import AdversarialProvider
from experiment_011.monitoring import SessionTelemetryMonitor
from experiment_013.detectors import fixed_threshold_predictions


class Experiment013BenchmarkTests(unittest.TestCase):
    def test_calibration_and_evaluation_seed_ranges_are_disjoint_and_balanced(self):
        calibration = set(range(CALIBRATION_SEED_BASE, CALIBRATION_SEED_BASE + CALIBRATION_COUNT))
        evaluation = {EVALUATION_SEED_BASE + SCENARIO_SEED_STRIDE * scenario + index
                      for scenario in range(len(SCENARIOS)) for index in range(EVALUATION_PER_SCENARIO)}
        self.assertEqual(len(calibration), CALIBRATION_COUNT)
        self.assertEqual(len(evaluation), len(SCENARIOS) * EVALUATION_PER_SCENARIO)
        self.assertFalse(calibration & evaluation)
        self.assertEqual(len({seed % 4 for seed in evaluation}), 4)
        self.assertEqual(len({(seed // 4) % 3 for seed in evaluation}), 3)

    def test_metrics_are_computed_from_ground_truth_and_predictions(self):
        rows = [
            {"scenario": "attack", "ground_truth": {"latency_shift": True},
             "predictions": {"method": {"latency_shift": True}}, "delays": {"method": {"latency_shift": 3}}},
            {"scenario": "attack", "ground_truth": {"latency_shift": True},
             "predictions": {"method": {"latency_shift": False}}, "delays": {"method": {"latency_shift": None}}},
            {"scenario": "honest_provider", "ground_truth": {"latency_shift": False},
             "predictions": {"method": {"latency_shift": True}}, "delays": {"method": {"latency_shift": 8}}},
            {"scenario": "other", "ground_truth": {"latency_shift": False},
             "predictions": {"method": {"latency_shift": False}}, "delays": {"method": {"latency_shift": None}}},
        ]
        result = _metrics(rows, "method", "latency_shift")
        self.assertEqual((result["TP"], result["FP"], result["TN"], result["FN"]), (1, 1, 1, 1))
        self.assertEqual(result["precision"], 0.5)
        self.assertEqual(result["recall"], 0.5)
        self.assertEqual(result["specificity"], 0.5)
        self.assertEqual(result["false_positive_rate"], 0.5)
        self.assertEqual(result["no_change_false_positives"], 1)
        self.assertEqual(result["median_detection_delay_requests"], 3)

    def test_zero_metric_denominators_are_undefined(self):
        rows = [{"scenario": "honest_provider", "ground_truth": {"latency_shift": False},
                 "predictions": {"method": {"latency_shift": False}}, "delays": {"method": {}}}]
        result = _metrics(rows, "method", "latency_shift")
        self.assertIsNone(result["precision"])
        self.assertIsNone(result["recall"])
        self.assertEqual(result["specificity"], 1.0)
        self.assertEqual(result["false_positive_rate"], 0.0)
        self.assertEqual(result["wilson95_session_level"]["false_positive_rate"][0], 0.0)
        self.assertIsNone(result["wilson95_session_level"]["precision"])
        self.assertIsNone(result["wilson95_session_level"]["recall"])

    def test_runner_refuses_to_overwrite_existing_outputs(self):
        with tempfile.TemporaryDirectory() as temp:
            json_path = Path(temp) / "results.json"
            csv_path = Path(temp) / "results.csv"
            json_path.write_text("preserve", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                run_benchmark(json_path, csv_path)
            self.assertEqual(json_path.read_text(encoding="utf-8"), "preserve")

    def test_simple_baseline_metrics_have_truth_and_prediction_fields(self):
        rows = [
            {"scenario": "latency_inflation", "ground_truth": {"latency_shift": True},
             "predictions": {"method": {"latency_shift": True}}, "delays": {"method": {"latency_shift": 8}}},
            {"scenario": "honest_provider", "ground_truth": {"latency_shift": False},
             "predictions": {"method": {"latency_shift": False}}, "delays": {"method": {"latency_shift": None}}},
        ]
        result = _metrics(rows, "method", "latency_shift")
        self.assertEqual((result["TP"], result["FP"], result["TN"], result["FN"]), (1, 0, 1, 0))

    def test_probe_coverage_public_signal_matches_ground_truth_metric(self):
        calibration = [AdversarialProvider("honest_provider", 13000 + i).run_session().observations for i in range(240)]
        new_detector = MatchedTelemetryDetector.calibrate(calibration)
        old_detector = SessionTelemetryMonitor.calibrate(calibration)
        provider = AdversarialProvider("probe_evasion", 48001)
        session = provider.run_session()
        observations = list(session.observations)
        row = _session_row(session, old_detector.evaluate_session(observations),
                           new_detector.evaluate(observations), fixed_threshold_predictions(observations))
        metric = _metrics([row], "experiment013_matched", "probe_coverage_incomplete")
        self.assertEqual((metric["TP"], metric["FN"]), (1, 0))


if __name__ == "__main__":
    unittest.main()
