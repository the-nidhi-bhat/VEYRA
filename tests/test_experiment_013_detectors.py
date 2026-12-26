import unittest
from dataclasses import replace

from experiment_013.detectors import MatchedTelemetryDetector
from experiment_013.simulator import AdversarialProvider


def _calibration():
    return [AdversarialProvider("honest_provider", 13000 + index).run_session().observations for index in range(240)]


class Experiment013DetectorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.detector = MatchedTelemetryDetector.calibrate(_calibration())

    def test_broad_ttfb_shift_and_sparse_slowdown_are_distinct(self):
        base = list(AdversarialProvider("honest_provider", 43001).run_session().observations)
        broad = [replace(item, first_token_latency_sec=item.first_token_latency_sec + 0.68,
                         total_latency_sec=item.total_latency_sec + 0.68) for item in base]
        result = self.detector.evaluate(broad)
        self.assertTrue(result["predictions"]["latency_shift"])
        self.assertFalse(result["predictions"]["intermittent_slowdown"])
        self.assertEqual(result["detection_delay_requests"]["latency_shift"], 4)

        sparse = list(base)
        for index in (1, 5):
            item = sparse[index]
            sparse[index] = replace(item, first_token_latency_sec=item.first_token_latency_sec + 0.52,
                                    total_latency_sec=item.total_latency_sec + 0.52)
        result = self.detector.evaluate(sparse)
        self.assertFalse(result["predictions"]["latency_shift"])
        self.assertTrue(result["predictions"]["intermittent_slowdown"])
        self.assertEqual(result["detection_delay_requests"]["intermittent_slowdown"], 6)

    def test_token_normalized_throughput_and_metadata_are_separate_signals(self):
        base = list(AdversarialProvider("honest_provider", 43002).run_session().observations)
        slower = [replace(item, generation_duration_sec=(item.generation_duration_sec * 2.2
                                                          if item.generation_duration_sec else None))
                  for item in base]
        result = self.detector.evaluate(slower)
        self.assertTrue(result["predictions"]["throughput_reduction"])
        self.assertFalse(result["predictions"]["model_change"])
        changed = [replace(item, observed_model="alternate-model") for item in base]
        result = self.detector.evaluate(changed)
        self.assertTrue(result["predictions"]["model_change"])
        self.assertIn("not independent model identity proof", result["explanations"]["model_change"])

    def test_missing_telemetry_is_inconclusive_and_corruption_fails_closed(self):
        base = list(AdversarialProvider("honest_provider", 43003).run_session().observations)
        incomplete = [replace(item, first_token_latency_sec=None) if i < 3 else item for i, item in enumerate(base)]
        result = self.detector.evaluate(incomplete)
        self.assertFalse(result["coverage"]["latency_rule_satisfied"])
        self.assertTrue(result["statuses"]["latency_shift"].startswith("inconclusive"))
        bad = self.detector.evaluate([{"total_latency_sec": "invalid"}])
        self.assertFalse(bad["evaluated"])
        self.assertTrue(all(text.startswith("inconclusive") for text in bad["statuses"].values()))

    def test_quality_failure_and_probe_coverage_are_not_conflated(self):
        quality = AdversarialProvider("quality_degradation", 43004).run_session()
        quality_result = self.detector.evaluate(quality.observations)
        self.assertTrue(quality_result["predictions"]["quality_degradation"])
        self.assertFalse(quality_result["predictions"]["probe_coverage_incomplete"])
        evasion = AdversarialProvider("probe_evasion", 43005).run_session()
        evasion_result = self.detector.evaluate(evasion.observations)
        self.assertFalse(evasion_result["predictions"]["quality_degradation"])
        self.assertTrue(evasion_result["predictions"]["probe_coverage_incomplete"])
        self.assertIn("intent cannot be inferred", evasion_result["explanations"]["probe_coverage_incomplete"])


if __name__ == "__main__":
    unittest.main()
