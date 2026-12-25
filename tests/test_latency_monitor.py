import statistics
import tempfile
import unittest
from pathlib import Path

from alert_engine import AlertEngine
from latency_monitor import (
    DEFAULT_LATENCY_CONFIG,
    LatencyMonitor,
    build_baseline,
    load_baseline,
    save_baseline,
)

OBSERVATION = {
    "observation_id": "OBS-LATENCY-1",
    "provider": "SyntheticMock",
    "claimed_model": "DEMO-MOCK",
    "source": "synthetic",
    "timestamp_utc": "2026-12-24T00:00:00+00:00",
}


def demo_baseline():
    return build_baseline([0.1, 0.1, 0.1])


class LatencyMonitorTests(unittest.TestCase):
    def test_normal_latency_no_alert(self):
        baseline = demo_baseline()
        self.assertEqual(baseline["threshold_sec"], 0.5)
        monitor = LatencyMonitor(baseline)
        result = monitor.evaluate(0.1)
        self.assertIs(result["evaluated"], True)
        self.assertEqual(result["latency_sec"], 0.1)
        self.assertEqual(result["threshold_sec"], 0.5)
        self.assertEqual(result["baseline_median_sec"], 0.1)
        self.assertEqual(result["baseline_mad_sec"], 0.0)
        self.assertIs(result["breach"], False)
        self.assertIs(result["persistent"], False)
        self.assertEqual(result["recent_breach_count"], 0)
        self.assertIsNone(result["rule_id"])
        self.assertIn("0.1000s", result["explanation"])
        self.assertIn("0.5000s", result["explanation"])
        self.assertNotIn("LATENCY_DEGRADATION", result["explanation"])

        alerts = AlertEngine().evaluate_observation(OBSERVATION, latency_result=result)
        self.assertEqual(alerts, [])

        boundary = monitor.evaluate(0.5)
        self.assertIs(boundary["breach"], False)
        self.assertIsNone(boundary["rule_id"])
        self.assertEqual(
            AlertEngine().evaluate_observation(OBSERVATION, latency_result=boundary), []
        )

        uncalibrated = LatencyMonitor(None).evaluate(2.5)
        self.assertIs(uncalibrated["evaluated"], False)
        self.assertIs(uncalibrated["breach"], False)
        self.assertIs(uncalibrated["persistent"], False)
        self.assertIsNone(uncalibrated["rule_id"])
        self.assertEqual(
            uncalibrated["explanation"],
            "Latency baseline not calibrated; latency not evaluated.",
        )
        self.assertEqual(
            AlertEngine().evaluate_observation(
                OBSERVATION, latency_result=uncalibrated
            ),
            [],
        )

    def test_throttled_latency_alert_explains_rule(self):
        monitor = LatencyMonitor(demo_baseline())
        result = monitor.evaluate(2.5)
        self.assertIs(result["evaluated"], True)
        self.assertEqual(result["latency_sec"], 2.5)
        self.assertEqual(result["threshold_sec"], 0.5)
        self.assertEqual(result["baseline_median_sec"], 0.1)
        self.assertEqual(result["baseline_mad_sec"], 0.0)
        self.assertIs(result["breach"], True)
        self.assertIs(result["persistent"], False)
        self.assertEqual(result["recent_breach_count"], 1)
        self.assertEqual(result["persistence_window"], 3)
        self.assertEqual(result["persistence_min_breaches"], 2)
        self.assertEqual(result["rule_id"], "LATENCY_DEGRADATION")
        self.assertIn("LATENCY_DEGRADATION", result["explanation"])
        self.assertIn("2.5000s", result["explanation"])
        self.assertIn("0.5000s", result["explanation"])
        self.assertIn("not persistent", result["explanation"])

        alerts = AlertEngine().evaluate_observation(OBSERVATION, latency_result=result)
        self.assertEqual(len(alerts), 1)
        alert = alerts[0]
        self.assertEqual(alert["alert_id"], "OBS-LATENCY-1:LATENCY_DEGRADATION")
        self.assertEqual(alert["observation_id"], "OBS-LATENCY-1")
        self.assertEqual(alert["category"], "latency_degradation")
        self.assertEqual(alert["rule_id"], "LATENCY_DEGRADATION")
        self.assertEqual(alert["severity"], "warning")
        self.assertIn("LATENCY_DEGRADATION", alert["message"])
        self.assertIn("2.5000s", alert["message"])
        self.assertIn("0.5000s", alert["message"])
        evidence = alert["evidence"]
        self.assertEqual(evidence["latency_sec"], 2.5)
        self.assertEqual(evidence["threshold_sec"], 0.5)
        self.assertEqual(evidence["baseline_median_sec"], 0.1)
        self.assertEqual(evidence["baseline_mad_sec"], 0.0)
        self.assertIs(evidence["breach"], True)
        self.assertIs(evidence["persistent"], False)
        self.assertEqual(evidence["recent_breach_count"], 1)
        self.assertEqual(evidence["persistence_window"], 3)
        self.assertEqual(evidence["persistence_min_breaches"], 2)

    def test_thresholds_configurable(self):
        normal = [0.1, 0.1, 0.1]
        self.assertEqual(
            DEFAULT_LATENCY_CONFIG,
            {
                "min_baseline_samples": 3,
                "min_threshold_sec": 0.5,
                "median_multiplier": 3.0,
                "mad_multiplier": 6.0,
                "persistence_window": 3,
                "persistence_min_breaches": 2,
            },
        )
        strict = build_baseline(normal)
        lenient = build_baseline(normal, {"min_threshold_sec": 3.0})
        self.assertEqual(strict["threshold_sec"], 0.5)
        self.assertEqual(lenient["threshold_sec"], 3.0)
        self.assertEqual(lenient["config"]["min_threshold_sec"], 3.0)
        self.assertIs(LatencyMonitor(strict).evaluate(2.5)["breach"], True)
        lenient_result = LatencyMonitor(lenient).evaluate(2.5)
        self.assertIs(lenient_result["breach"], False)
        self.assertIsNone(lenient_result["rule_id"])
        self.assertEqual(lenient_result["threshold_sec"], 3.0)

        absolute = build_baseline(normal, {"absolute_threshold_sec": 0.2})
        self.assertEqual(absolute["threshold_sec"], 0.2)
        self.assertIs(LatencyMonitor(absolute).evaluate(0.25)["breach"], True)
        self.assertIs(LatencyMonitor(absolute).evaluate(0.2)["breach"], False)

        monitor_strict = LatencyMonitor(strict, {"absolute_threshold_sec": 1.0})
        self.assertEqual(monitor_strict.evaluate(2.5)["threshold_sec"], 1.0)
        self.assertIs(monitor_strict.evaluate(2.5)["breach"], True)
        monitor_lenient = LatencyMonitor(strict, {"absolute_threshold_sec": 5.0})
        result_lenient = monitor_lenient.evaluate(2.5)
        self.assertEqual(result_lenient["threshold_sec"], 5.0)
        self.assertIs(result_lenient["breach"], False)
        self.assertIsNone(result_lenient["rule_id"])

        high = build_baseline([1.0, 1.0, 1.0])
        self.assertEqual(high["threshold_sec"], 3.0)
        fivex = build_baseline([1.0, 1.0, 1.0], {"median_multiplier": 5.0})
        self.assertEqual(fivex["threshold_sec"], 5.0)
        self.assertIs(LatencyMonitor(high).evaluate(4.0)["breach"], True)
        self.assertIs(LatencyMonitor(fivex).evaluate(4.0)["breach"], False)

    def test_baseline_derived_from_normal_observations(self):
        samples = [0.09, 0.1, 0.11]
        baseline = build_baseline(samples)
        self.assertEqual(baseline["sample_count"], 3)
        self.assertEqual(baseline["samples_sec"], samples)
        self.assertAlmostEqual(baseline["median_sec"], statistics.median(samples))
        expected_mad = statistics.median(
            [abs(sample - statistics.median(samples)) for sample in samples]
        )
        self.assertAlmostEqual(baseline["mad_sec"], expected_mad)
        expected_threshold = max(
            0.5,
            baseline["median_sec"] * 3.0,
            baseline["median_sec"] + 6.0 * baseline["mad_sec"],
        )
        self.assertAlmostEqual(baseline["threshold_sec"], expected_threshold)
        self.assertEqual(
            baseline["note"],
            "Demo-calibrated threshold from synthetic normal observations; "
            "NOT validated for or generalizable to real APIs.",
        )
        self.assertEqual(baseline["config"]["min_baseline_samples"], 3)
        self.assertEqual(baseline["config"]["median_multiplier"], 3.0)
        self.assertEqual(baseline["config"]["mad_multiplier"], 6.0)
        self.assertEqual(baseline["config"]["persistence_window"], 3)
        self.assertEqual(baseline["config"]["persistence_min_breaches"], 2)

        high = build_baseline([1.0, 1.0, 1.0])
        self.assertEqual(high["median_sec"], 1.0)
        self.assertEqual(high["mad_sec"], 0.0)
        self.assertEqual(high["threshold_sec"], 3.0)
        spread = build_baseline([1.0, 1.0, 1.0, 5.0, 5.0, 5.0])
        self.assertEqual(spread["median_sec"], 3.0)
        self.assertEqual(spread["mad_sec"], 2.0)
        self.assertEqual(spread["threshold_sec"], 15.0)
        slower = build_baseline([0.2, 0.2, 0.2])
        self.assertAlmostEqual(slower["threshold_sec"], 0.6)
        self.assertNotEqual(slower["median_sec"], baseline["median_sec"])
        self.assertNotEqual(slower["threshold_sec"], baseline["threshold_sec"])
        self.assertNotEqual(high["threshold_sec"], baseline["threshold_sec"])

        with self.assertRaises(ValueError):
            build_baseline([0.1, 0.2])
        with self.assertRaises(ValueError):
            build_baseline([0.1, 0.1, -0.1])
        with self.assertRaises(ValueError):
            build_baseline([0.1, "bad", 0.1])
        with self.assertRaises(ValueError):
            build_baseline([0.1, 0.1, 0.1], {"min_baseline_samples": 5})
        with self.assertRaises(ValueError):
            build_baseline([0.1, 0.1, 0.1], {"absolute_threshold_sec": -1})

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "monitoring_baseline.json"
            save_baseline(baseline, path)
            self.assertTrue(path.exists())
            loaded = load_baseline(path)
            self.assertEqual(loaded, baseline)

    def test_single_slow_not_persistent(self):
        monitor = LatencyMonitor(demo_baseline())
        result = monitor.evaluate(2.5)
        self.assertIs(result["breach"], True)
        self.assertIs(result["persistent"], False)
        self.assertEqual(result["recent_breach_count"], 1)
        self.assertEqual(result["persistence_window"], 3)
        self.assertEqual(result["persistence_min_breaches"], 2)
        alerts = AlertEngine().evaluate_observation(OBSERVATION, latency_result=result)
        self.assertEqual(len(alerts), 1)
        self.assertIn("not persistent", alerts[0]["message"])
        self.assertIs(alerts[0]["evidence"]["persistent"], False)
        self.assertEqual(alerts[0]["severity"], "warning")

        no_prior = monitor.evaluate(2.5, prior_breaches=None)
        self.assertIs(no_prior["persistent"], False)
        self.assertEqual(no_prior["recent_breach_count"], 1)

        false_prior = monitor.evaluate(2.5, prior_breaches=[False, False])
        self.assertIs(false_prior["persistent"], False)
        self.assertEqual(false_prior["recent_breach_count"], 1)

        old_prior = monitor.evaluate(2.5, prior_breaches=[True, True, False, False])
        self.assertIs(old_prior["persistent"], False)
        self.assertEqual(old_prior["recent_breach_count"], 1)

    def test_persistent_degradation_detected(self):
        monitor = LatencyMonitor(demo_baseline())
        result = monitor.evaluate(2.5, prior_breaches=[True])
        self.assertIs(result["breach"], True)
        self.assertIs(result["persistent"], True)
        self.assertEqual(result["recent_breach_count"], 2)
        self.assertEqual(result["persistence_window"], 3)
        self.assertEqual(result["persistence_min_breaches"], 2)
        self.assertEqual(result["rule_id"], "LATENCY_DEGRADATION")
        self.assertIn("persistent", result["explanation"])
        self.assertIn("LATENCY_DEGRADATION", result["explanation"])

        alerts = AlertEngine().evaluate_observation(OBSERVATION, latency_result=result)
        self.assertEqual(len(alerts), 1)
        alert = alerts[0]
        self.assertEqual(alert["category"], "latency_degradation")
        self.assertEqual(alert["rule_id"], "LATENCY_DEGRADATION")
        self.assertEqual(alert["severity"], "critical")
        self.assertIn("persistent", alert["message"].lower())
        self.assertIn("LATENCY_DEGRADATION", alert["message"])
        self.assertIn("2.5000s", alert["message"])
        self.assertIn("0.5000s", alert["message"])
        self.assertIs(alert["evidence"]["persistent"], True)
        self.assertEqual(alert["evidence"]["recent_breach_count"], 2)
        self.assertEqual(alert["evidence"]["persistence_window"], 3)
        self.assertEqual(alert["evidence"]["persistence_min_breaches"], 2)

        non_consecutive = monitor.evaluate(2.5, prior_breaches=[True, False])
        self.assertIs(non_consecutive["persistent"], True)
        self.assertEqual(non_consecutive["recent_breach_count"], 2)

        custom = LatencyMonitor(
            demo_baseline(), {"persistence_window": 4, "persistence_min_breaches": 3}
        )
        below = custom.evaluate(2.5, prior_breaches=[True, False, False])
        self.assertIs(below["breach"], True)
        self.assertIs(below["persistent"], False)
        self.assertEqual(below["recent_breach_count"], 2)
        self.assertEqual(below["persistence_window"], 4)
        self.assertEqual(below["persistence_min_breaches"], 3)
        reached = custom.evaluate(2.5, prior_breaches=[True, True, False])
        self.assertIs(reached["persistent"], True)
        self.assertEqual(reached["recent_breach_count"], 3)

        normal_after = monitor.evaluate(0.1, prior_breaches=[True, True, True])
        self.assertIs(normal_after["breach"], False)
        self.assertIs(normal_after["persistent"], False)
        self.assertIsNone(normal_after["rule_id"])
        self.assertEqual(
            AlertEngine().evaluate_observation(OBSERVATION, latency_result=normal_after),
            [],
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
