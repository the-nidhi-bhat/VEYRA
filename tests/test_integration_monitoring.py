"""Integration tests for MonitoringPipeline across all degradation scenarios."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from evidence_ledger import EvidenceLedger
from latency_monitor import build_baseline, load_baseline
from monitoring_pipeline import MonitoringPipeline
from provider_adapters import MockProvider
from quality_monitor import QUALITY_PROBES

FACTUAL_PROMPT = QUALITY_PROBES["factual_photosynthesis"]["prompt"]
INSTRUCTION_PROMPT = QUALITY_PROBES["instruction_format"]["prompt"]
JSON_PROMPT = QUALITY_PROBES["json_format"]["prompt"]
NON_PROBE_PROMPT = "Describe the water cycle briefly and mention evaporation."


def fixed_baseline():
    return build_baseline([0.1, 0.101, 0.099])


class FastThrottle(MockProvider):
    """Normal synthetic content with an injected slow latency (no long sleep)."""

    provider_name = "FakeSlow"

    def __init__(self):
        super().__init__("normal")
        self.provider_name = "FakeSlow"

    def generate(self, prompt, model_name):
        result = super().generate(prompt, model_name)
        result["latency_sec"] = 2.5
        return result


class MonitoringIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self.temp.name)
        self.ledger_path = self.tmp_path / "ledger.jsonl"
        self.baseline_path = self.tmp_path / "monitoring_baseline.json"
        self.ledger = EvidenceLedger(self.ledger_path)

    def tearDown(self):
        self.temp.cleanup()

    def _pipeline(self, baseline=None, **kwargs):
        return MonitoringPipeline(self.ledger, baseline=baseline, **kwargs)

    def _records(self):
        return self.ledger._read()

    def test_normal_run_zero_alerts(self):
        pipeline = self._pipeline()
        provider = MockProvider("normal")
        baseline = pipeline.calibrate_baseline(
            provider, count=3, persist_path=str(self.baseline_path)
        )
        self.assertEqual(baseline["sample_count"], 3)
        self.assertEqual(len(baseline["samples_sec"]), 3)
        self.assertGreaterEqual(baseline["threshold_sec"], 0.5)
        self.assertAlmostEqual(baseline["threshold_sec"], 0.5, delta=0.15)
        self.assertEqual(baseline["source"], "synthetic")
        self.assertEqual(baseline["probe_id"], "factual_photosynthesis")
        self.assertIn("generated_at_utc", baseline)
        self.assertEqual(len(baseline["calibration_observation_ids"]), 3)
        self.assertTrue(self.baseline_path.exists())
        self.assertEqual(load_baseline(self.baseline_path), baseline)
        self.assertEqual(pipeline.baseline, baseline)
        self.assertEqual(pipeline.latency.baseline, baseline)

        # Reuses persisted baseline without appending new records.
        reused = pipeline.calibrate_baseline(
            provider, count=3, persist_path=str(self.baseline_path)
        )
        self.assertEqual(reused, baseline)
        records = self._records()
        self.assertEqual(len(records), 3)
        calibration_ids = [record["observation_id"] for record in records]
        self.assertEqual(
            sorted(calibration_ids),
            sorted(baseline["calibration_observation_ids"]),
        )
        for record in records:
            self.assertEqual(record["schema_version"], "1.2")
            self.assertEqual(record["details"]["evaluation_role"], "baseline")
            self.assertEqual(record["provider"], "SyntheticMock")
            self.assertEqual(record["claimed_model"], "DEMO-MOCK")
            self.assertIs(record["details"]["latency"]["evaluated"], False)
            self.assertIsNone(record["details"]["latency"]["rule_id"])
            self.assertEqual(record["alert_status"], 0)
            self.assertEqual(record["details"]["alerts"], [])

        # All three deterministic probes pass with zero alerts after calibration.
        expected_probes = [
            (FACTUAL_PROMPT, "factual_photosynthesis"),
            (INSTRUCTION_PROMPT, "instruction_format"),
            (JSON_PROMPT, "json_format"),
        ]
        for prompt, probe_id in expected_probes:
            outcome = pipeline.run_observation(
                provider, prompt, model_name="DEMO-MOCK", mode="normal"
            )
            self.assertEqual(outcome["alerts"], [], probe_id)
            self.assertEqual(outcome["error"], None, probe_id)
            self.assertIs(outcome["quality"]["evaluated"], True, probe_id)
            self.assertIs(outcome["quality"]["passed"], True, probe_id)
            self.assertEqual(outcome["quality"]["score"], 1.0, probe_id)
            self.assertEqual(outcome["quality"]["probe_id"], probe_id)
            self.assertEqual(outcome["behavior"]["is_anomaly"], 0, probe_id)
            self.assertEqual(outcome["behavior"]["rules_triggered"], [], probe_id)
            self.assertIs(outcome["latency"]["evaluated"], True, probe_id)
            self.assertIs(outcome["latency"]["breach"], False, probe_id)
            self.assertIs(outcome["latency"]["persistent"], False, probe_id)
            self.assertLess(
                outcome["latency"]["latency_sec"], baseline["threshold_sec"], probe_id
            )
            record = outcome["record"]
            self.assertEqual(record["alert_status"], 0, probe_id)
            self.assertEqual(record["quality_score"], 1.0, probe_id)
            self.assertEqual(record["source"], "synthetic")
            self.assertEqual(record["details"]["evaluation_role"], "monitored")
            self.assertEqual(record["details"]["alerts"], [], probe_id)
            self.assertEqual(record["details"]["alert_rules"], [], probe_id)

        valid, _, errors = self.ledger.verify_chain()
        self.assertTrue(valid, errors)
        self.assertEqual(len(self._records()), 6)
        self.assertEqual(pipeline._breach_history, [False, False, False])

    def test_behavioral_degradation_alert(self):
        pipeline = self._pipeline(baseline=fixed_baseline())
        outcome = pipeline.run_observation(
            MockProvider("degraded_behavior"),
            FACTUAL_PROMPT,
            model_name="DEMO-MOCK",
            mode="degraded_behavior",
        )
        self.assertEqual(outcome["error"], None)
        self.assertEqual(outcome["behavior"]["is_anomaly"], 1)
        behavior_alerts = [
            alert for alert in outcome["alerts"]
            if alert["category"] == "behavioral_anomaly"
        ]
        behavior_rules = {alert["rule_id"] for alert in behavior_alerts}
        self.assertEqual(
            behavior_rules,
            {
                "BEHAVIOR_TTR_LOW",
                "BEHAVIOR_REPETITIVE_OUTPUT",
                "BEHAVIOR_PROMPT_INCONSISTENT",
            },
        )
        self.assertNotIn("BEHAVIOR_RESPONSE_TOO_SHORT", behavior_rules)
        by_rule = {alert["rule_id"]: alert for alert in behavior_alerts}
        self.assertLess(
            by_rule["BEHAVIOR_TTR_LOW"]["evidence"]["ttr"],
            by_rule["BEHAVIOR_TTR_LOW"]["evidence"]["threshold"],
        )
        self.assertEqual(
            by_rule["BEHAVIOR_REPETITIVE_OUTPUT"]["evidence"]["repetition_ratio"],
            1.0,
        )
        self.assertEqual(outcome["record"]["anomaly_score"], outcome["behavior"]["anomaly_score"])
        self.assertEqual(outcome["record"]["alert_status"], 1)
        self.assertEqual(outcome["record"]["details"]["alerts"], outcome["alerts"])
        self.assertIn("BEHAVIOR_TTR_LOW", outcome["record"]["details"]["alert_rules"])
        self.assertTrue(self.ledger.verify_chain()[0])
        records = self._records()
        self.assertEqual(records[-1]["details"]["alerts"], outcome["alerts"])

    def test_latency_degradation_alert(self):
        pipeline = self._pipeline(baseline=fixed_baseline())
        outcome = pipeline.run_observation(
            MockProvider("throttled"),
            FACTUAL_PROMPT,
            model_name="DEMO-MOCK",
            mode="throttled",
        )
        self.assertEqual(
            [alert["category"] for alert in outcome["alerts"]],
            ["latency_degradation"],
        )
        alert = outcome["alerts"][0]
        self.assertEqual(alert["rule_id"], "LATENCY_DEGRADATION")
        self.assertEqual(alert["severity"], "warning")
        self.assertGreater(alert["evidence"]["latency_sec"], 2.0)
        self.assertGreaterEqual(alert["evidence"]["latency_sec"], 2.4)
        self.assertAlmostEqual(alert["evidence"]["threshold_sec"], 0.5)
        self.assertIs(alert["evidence"]["breach"], True)
        self.assertIs(alert["evidence"]["persistent"], False)
        self.assertGreater(
            outcome["latency"]["latency_sec"], outcome["latency"]["threshold_sec"]
        )
        self.assertIs(outcome["latency"]["evaluated"], True)
        self.assertIs(outcome["latency"]["breach"], True)
        self.assertIs(outcome["behavior"]["is_anomaly"], 0)
        self.assertIs(outcome["quality"]["evaluated"], True)
        self.assertIs(outcome["quality"]["passed"], True)
        record = outcome["record"]
        self.assertEqual(record["alert_status"], 1)
        self.assertEqual(record["details"]["alert_rules"], ["LATENCY_DEGRADATION"])
        self.assertEqual(record["details"]["alerts"], outcome["alerts"])
        self.assertTrue(self.ledger.verify_chain()[0])
        self.assertEqual(self._records()[-1]["details"]["alerts"], outcome["alerts"])

    def test_quality_degradation_alerts(self):
        pipeline = self._pipeline(baseline=fixed_baseline())
        cases = [
            (FACTUAL_PROMPT, "factual_photosynthesis", "QUALITY_FACTUAL_INCORRECT"),
            (INSTRUCTION_PROMPT, "instruction_format", "QUALITY_INSTRUCTION_NOT_FOLLOWED"),
            (JSON_PROMPT, "json_format", "QUALITY_JSON_INVALID"),
        ]
        provider = MockProvider("degraded_quality")
        for prompt, probe_id, rule_id in cases:
            outcome = pipeline.run_observation(
                provider, prompt, model_name="DEMO-MOCK", mode="degraded_quality"
            )
            self.assertEqual(
                [alert["category"] for alert in outcome["alerts"]],
                ["quality_degradation"],
                probe_id,
            )
            alert = outcome["alerts"][0]
            self.assertEqual(alert["rule_id"], rule_id, probe_id)
            self.assertEqual(alert["evidence"]["probe_id"], probe_id)
            self.assertIs(alert["evidence"]["passed"], False)
            self.assertTrue(alert["evidence"]["checks"], probe_id)
            self.assertEqual(alert["evidence"]["checks"]["rule_id"], rule_id, probe_id)
            self.assertIn(rule_id, alert["evidence"]["explanation"], probe_id)
            self.assertEqual(outcome["quality"]["probe_id"], probe_id)
            self.assertIs(outcome["quality"]["evaluated"], True, probe_id)
            self.assertIs(outcome["quality"]["passed"], False, probe_id)
            self.assertLess(outcome["quality"]["score"], 1.0, probe_id)
            self.assertIs(outcome["behavior"]["is_anomaly"], 0, probe_id)
            self.assertEqual(outcome["behavior"]["rules_triggered"], [], probe_id)
            self.assertIs(outcome["latency"]["breach"], False, probe_id)
            self.assertEqual(
                outcome["record"]["alert_status"], 1, probe_id
            )
            self.assertEqual(
                outcome["record"]["quality_score"], outcome["quality"]["score"], probe_id
            )
            self.assertEqual(
                outcome["record"]["details"]["alert_rules"], [rule_id], probe_id
            )
            self.assertEqual(outcome["record"]["details"]["alerts"], outcome["alerts"])
        valid, _, errors = self.ledger.verify_chain()
        self.assertTrue(valid, errors)
        self.assertEqual(len(self._records()), 3)
        for record in self._records():
            self.assertEqual(record["alert_status"], 1)
            self.assertEqual(
                [alert["category"] for alert in record["details"]["alerts"]],
                ["quality_degradation"],
            )

    def test_combined_degradation_alert(self):
        pipeline = self._pipeline(baseline=fixed_baseline())
        outcome = pipeline.run_observation(
            MockProvider("combined_degradation"),
            JSON_PROMPT,
            model_name="DEMO-MOCK",
            mode="combined_degradation",
        )
        categories = {alert["category"] for alert in outcome["alerts"]}
        self.assertEqual(
            categories,
            {"behavioral_anomaly", "latency_degradation", "quality_degradation"},
        )
        rules = {alert["rule_id"] for alert in outcome["alerts"]}
        self.assertIn("BEHAVIOR_TTR_LOW", rules)
        self.assertIn("BEHAVIOR_REPETITIVE_OUTPUT", rules)
        self.assertIn("BEHAVIOR_PROMPT_INCONSISTENT", rules)
        self.assertIn("LATENCY_DEGRADATION", rules)
        self.assertIn("QUALITY_JSON_INVALID", rules)
        self.assertEqual(outcome["record"]["alert_status"], 1)
        self.assertEqual(outcome["record"]["details"]["alerts"], outcome["alerts"])
        self.assertEqual(
            set(outcome["record"]["details"]["alert_rules"]),
            rules,
        )
        self.assertTrue(self.ledger.verify_chain()[0])
        self.assertEqual(self._records()[-1]["details"]["alerts"], outcome["alerts"])

    def test_provider_failure_alert(self):
        pipeline = self._pipeline(baseline=fixed_baseline())
        outcome = pipeline.run_observation(
            MockProvider("provider_error"),
            FACTUAL_PROMPT,
            model_name="DEMO-MOCK",
            mode="provider_error",
        )
        self.assertEqual(outcome["quality"]["probe_id"], None)
        self.assertEqual(outcome["error"]["kind"], "simulated_provider_failure")
        self.assertEqual(
            outcome["error"]["message"],
            "Simulated provider failure before returning a response",
        )
        self.assertIsNone(outcome["error"]["status_code"])
        self.assertEqual(len(outcome["alerts"]), 1)
        alert = outcome["alerts"][0]
        self.assertEqual(alert["category"], "provider_error")
        self.assertEqual(alert["rule_id"], "PROVIDER_ERROR")
        self.assertEqual(alert["severity"], "critical")
        self.assertEqual(alert["observation_id"], outcome["observation_id"])
        self.assertIsNone(outcome["behavior"])
        self.assertIsNone(outcome["latency"])
        self.assertIs(outcome["quality"]["evaluated"], False)
        self.assertIsNone(outcome["quality"]["score"])
        self.assertEqual(
            outcome["quality"]["explanation"], "Not evaluated: provider error."
        )
        self.assertEqual(outcome["quality"]["method"], "deterministic_probes_v1")

        record = outcome["record"]
        self.assertEqual(record["alert_status"], 1)
        self.assertIsNone(record["quality_score"])
        self.assertEqual(record["anomaly_score"], 0.0)
        self.assertEqual(record["response_hash"], hashlib.sha256(b"").hexdigest())
        self.assertTrue(record["response_hash"])
        self.assertEqual(record["details"]["error"], outcome["error"])
        self.assertEqual(record["details"]["alerts"], outcome["alerts"])
        self.assertEqual(record["details"]["alert_rules"], ["PROVIDER_ERROR"])
        self.assertIsNone(record["details"]["behavior"])
        self.assertIsNone(record["details"]["latency"])
        valid, _, errors = self.ledger.verify_chain()
        self.assertTrue(valid, errors)
        persisted = self._records()[-1]
        self.assertEqual(persisted["details"]["error"]["kind"], "simulated_provider_failure")
        self.assertEqual(persisted["details"]["alerts"], outcome["alerts"])

    def test_all_valid_ledger_alerts_persisted(self):
        pipeline = self._pipeline(baseline=fixed_baseline())
        outcomes = [
            pipeline.run_observation(
                MockProvider("normal"), FACTUAL_PROMPT, mode="normal"
            ),
            pipeline.run_observation(
                MockProvider("degraded_behavior"),
                FACTUAL_PROMPT,
                mode="degraded_behavior",
            ),
            pipeline.run_observation(
                MockProvider("throttled"), FACTUAL_PROMPT, mode="throttled"
            ),
            pipeline.run_observation(
                MockProvider("degraded_quality"), JSON_PROMPT, mode="degraded_quality"
            ),
            pipeline.run_observation(
                MockProvider("provider_error"), FACTUAL_PROMPT, mode="provider_error"
            ),
        ]
        self.assertEqual(outcomes[0]["alerts"], [])
        self.assertTrue(outcomes[1]["alerts"])
        self.assertTrue(outcomes[2]["alerts"])
        self.assertTrue(outcomes[3]["alerts"])
        self.assertTrue(outcomes[4]["alerts"])

        records = self._records()
        self.assertEqual(len(records), len(outcomes))
        required_alert_keys = {
            "alert_id",
            "observation_id",
            "category",
            "rule_id",
            "message",
            "evidence",
            "observation_context",
        }
        total_alerts = 0
        for record, outcome in zip(records, outcomes):
            self.assertEqual(record["observation_id"], outcome["observation_id"])
            persisted_alerts = record["details"]["alerts"]
            self.assertEqual(persisted_alerts, outcome["alerts"])
            self.assertEqual(
                record["alert_status"], 1 if record["details"]["alerts"] else 0
            )
            self.assertEqual(
                record["details"]["alert_rules"],
                [alert["rule_id"] for alert in persisted_alerts],
            )
            for alert in persisted_alerts:
                total_alerts += 1
                self.assertTrue(required_alert_keys.issubset(alert.keys()))
                self.assertEqual(alert["observation_id"], record["observation_id"])
                self.assertEqual(
                    alert["alert_id"], record["observation_id"] + ":" + alert["rule_id"]
                )
                self.assertTrue(alert["message"])
                self.assertIsInstance(alert["evidence"], dict)
                self.assertIsInstance(alert["observation_context"], dict)
                json.dumps(alert)
        self.assertEqual(total_alerts, sum(len(o["alerts"]) for o in outcomes))
        self.assertGreater(total_alerts, 0)
        valid, _, errors = self.ledger.verify_chain()
        self.assertTrue(valid, errors)

        # Appending after alert records still verifies.
        appended = pipeline.run_observation(
            MockProvider("normal"), INSTRUCTION_PROMPT, mode="normal"
        )
        self.assertEqual(appended["alerts"], [])
        self.assertEqual(len(self._records()), len(outcomes) + 1)
        valid_after, _, errors_after = self.ledger.verify_chain()
        self.assertTrue(valid_after, errors_after)

    def test_unevaluated_quality_not_alerted(self):
        pipeline = self._pipeline(baseline=fixed_baseline())
        outcome = pipeline.run_observation(
            MockProvider("normal"), NON_PROBE_PROMPT, model_name="DEMO-MOCK"
        )
        self.assertEqual(outcome["alerts"], [])
        self.assertIs(outcome["quality"]["evaluated"], False)
        self.assertIsNone(outcome["quality"]["passed"])
        self.assertIsNone(outcome["quality"]["score"])
        self.assertIsNone(outcome["quality"]["probe_id"])
        self.assertEqual(outcome["quality"]["rules_triggered"], [])
        self.assertIn("not evaluated", outcome["quality"]["explanation"].lower())

        self.assertEqual(outcome["behavior"]["is_anomaly"], 0)
        self.assertEqual(outcome["behavior"]["rules_triggered"], [])
        self.assertIs(outcome["latency"]["evaluated"], True)
        self.assertIs(outcome["latency"]["breach"], False)

        record = outcome["record"]
        self.assertIsNone(record["quality_score"])
        self.assertEqual(record["alert_status"], 0)
        self.assertEqual(record["details"]["alerts"], [])
        self.assertEqual(
            [a for a in record["details"]["alerts"] if a["category"] == "quality_degradation"],
            [],
        )
        self.assertIs(record["details"]["quality"]["evaluated"], False)
        self.assertIsNone(record["details"]["probe_id"])
        self.assertEqual(record["details"]["alert_rules"], [])
        self.assertTrue(self.ledger.verify_chain()[0])

    def test_persistent_latency_in_pipeline(self):
        pipeline = self._pipeline(baseline=fixed_baseline())
        provider = FastThrottle()
        first = pipeline.run_observation(provider, FACTUAL_PROMPT, mode="normal")
        self.assertEqual(
            [alert["category"] for alert in first["alerts"]],
            ["latency_degradation"],
        )
        first_alert = first["alerts"][0]
        self.assertIs(first["latency"]["breach"], True)
        self.assertIs(first["latency"]["persistent"], False)
        self.assertEqual(first_alert["severity"], "warning")
        self.assertIs(first_alert["evidence"]["persistent"], False)
        self.assertEqual(first["record"]["provider"], "FakeSlow")
        self.assertEqual(first["record"]["details"]["alerts"], first["alerts"])

        second = pipeline.run_observation(provider, FACTUAL_PROMPT, mode="normal")
        self.assertEqual(
            [alert["category"] for alert in second["alerts"]],
            ["latency_degradation"],
        )
        second_alert = second["alerts"][0]
        self.assertIs(second["latency"]["breach"], True)
        self.assertIs(second["latency"]["persistent"], True)
        self.assertEqual(second["latency"]["recent_breach_count"], 2)
        self.assertEqual(second_alert["severity"], "critical")
        self.assertIs(second_alert["evidence"]["persistent"], True)
        self.assertIn("persistent", second_alert["message"].lower())
        self.assertEqual(second["record"]["alert_status"], 1)
        self.assertEqual(second["record"]["details"]["alerts"], second["alerts"])

        valid, _, errors = self.ledger.verify_chain()
        self.assertTrue(valid, errors)
        records = self._records()
        self.assertEqual(len(records), 2)
        self.assertIs(records[0]["details"]["latency"]["persistent"], False)
        self.assertIs(records[1]["details"]["latency"]["persistent"], True)
        self.assertEqual(pipeline._breach_history, [True, True])

    def test_preview_policy_and_breach_history_from_ledger(self):
        pipeline = self._pipeline(baseline=fixed_baseline())
        long_prompt = NON_PROBE_PROMPT + " " + ("extra detail " * 20)
        # Synthetic source defaults to truncated previews.
        synthetic = pipeline.run_observation(
            MockProvider("normal"), long_prompt, store_previews=True
        )
        details = synthetic["record"]["details"]
        self.assertIs(details["previews_included"], True)
        self.assertEqual(details["prompt_preview"], long_prompt[:160])
        self.assertEqual(len(details["response_preview"]), 160)
        self.assertTrue(details["previews_truncated"])

        # store_previews=False keeps the record hash-only.
        no_preview = pipeline.run_observation(
            MockProvider("normal"), FACTUAL_PROMPT, store_previews=False
        )
        for key in ("prompt_preview", "response_preview", "previews_truncated"):
            self.assertNotIn(key, no_preview["record"]["details"])
        self.assertIs(no_preview["record"]["details"]["previews_included"], False)

        # Real source defaults to hash-only previews.
        real = pipeline.run_observation(
            MockProvider("normal"), FACTUAL_PROMPT, source="real", mode="normal"
        )
        for key in ("prompt_preview", "response_preview", "previews_truncated"):
            self.assertNotIn(key, real["record"]["details"])
        self.assertIs(real["record"]["details"]["previews_included"], False)
        self.assertEqual(real["record"]["source"], "real")

        # Explicit slow observations restore breach history on a new pipeline.
        slow_pipeline = self._pipeline(baseline=fixed_baseline())
        slow = FastThrottle()
        slow_pipeline.run_observation(slow, FACTUAL_PROMPT)
        slow_pipeline.run_observation(slow, FACTUAL_PROMPT)
        self.assertTrue(self.ledger.verify_chain()[0])
        rehydrated = self._pipeline(baseline=fixed_baseline())
        self.assertEqual(
            rehydrated._breach_history, [False, False, False, True, True]
        )
        third = rehydrated.run_observation(slow, FACTUAL_PROMPT)
        self.assertIs(third["latency"]["persistent"], True)
        self.assertEqual(third["latency"]["recent_breach_count"], 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
