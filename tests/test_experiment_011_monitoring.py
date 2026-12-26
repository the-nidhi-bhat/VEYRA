import unittest
from dataclasses import replace

from experiment_011.monitoring import ModelChangeEvidenceMonitor, Observation, SessionTelemetryMonitor, build_behavior_reference


def make_observation(seed, index=0, *, task_id="freeform", response="A checklist helps people remember each step during repeated work.",
                    observed_model="model-a", error_kind=None, status_code=200):
    timeout = error_kind == "timeout"
    return Observation(
        event_id=f"event-{seed}-{index}", session_id=f"session-{seed}", timestamp_utc="2026-01-01T00:00:00+00:00",
        provider="local-test", declared_model="model-a", declared_version="1", config_id="test-config",
        task_id=task_id, prompt="Explain one practical use of a checklist.", response_text=None if timeout else response,
        observed_model=observed_model, observed_version="1", first_token_latency_sec=None if timeout else .05,
        total_latency_sec=5.0 if timeout else .1, generation_duration_sec=None if timeout else .05,
        output_tokens=None if timeout else 7, token_count_source=None if timeout else "test",
        status_code=None if timeout else status_code, error_kind=error_kind, source="unit-test",
    )


def calibrated_sessions():
    return [[make_observation(1000 + i)] for i in range(25)]


class Experiment011MonitoringTests(unittest.TestCase):
    def setUp(self):
        self.sessions = calibrated_sessions()
        self.telemetry = SessionTelemetryMonitor.calibrate(self.sessions)
        self.behavior = build_behavior_reference(self.sessions)
        self.identity = ModelChangeEvidenceMonitor()

    def test_metadata_and_behavior_categories_do_not_claim_identity_proof(self):
        normal = [make_observation(2000)]
        result = self.identity.evaluate_session(normal, self.behavior)
        self.assertEqual(result["status"], "no change evidence detected")
        changed = [replace(make_observation(2001), observed_model="model-b")]
        result = self.identity.evaluate_session(changed, self.behavior)
        self.assertEqual(result["status"], "change evidence detected")
        self.assertFalse(result["identity_proof"])
        behavior_only = [make_observation(2002, response="42 42 42 42 42 42 42")]
        result = self.identity.evaluate_session(behavior_only, self.behavior)
        self.assertEqual(result["status"], "insufficient evidence")
        self.assertFalse(result["identity_proof"])

    def test_timeout_event_is_separate_from_latency_measurement(self):
        observations = [make_observation(3000, i) for i in range(8)]
        observations[1] = make_observation(3000, 1, error_kind="timeout", status_code=None)
        observations[5] = make_observation(3000, 5, error_kind="timeout", status_code=None)
        result = self.telemetry.evaluate_session(observations)
        self.assertEqual(result["timeout_count"], 2)
        self.assertTrue(result["alerts"]["timeout"])
        self.assertEqual(result["missing_total_latency_count"], 0)

    def test_observation_rejects_non_integer_token_count(self):
        with self.assertRaises(ValueError):
            replace(make_observation(4000), output_tokens=1.5)


if __name__ == "__main__":
    unittest.main()
