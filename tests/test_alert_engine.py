import json
import tempfile
import unittest
from pathlib import Path

from alert_engine import ALERT_CATEGORIES, AlertEngine
from evidence_ledger import EvidenceLedger
from fingerprinting import BehavioralFingerprinter
from latency_monitor import LatencyMonitor, build_baseline
from quality_monitor import ResponseQualityMonitor

NORMAL_RESPONSE = (
    "This is a high quality response to your query: 'Photosynthesis' "
    "containing diverse vocabulary structures."
)
FACTUAL_PROMPT = "Explain what photosynthesis is in two or three sentences."
FACTUAL_PASS = (
    "Photosynthesis is the process by which plants convert light energy from "
    "sunlight into chemical energy stored as glucose."
)
INSTRUCTION_PROMPT = (
    "What is 6 multiplied by 7? Start your response with 'RESULT:' and include the answer."
)
OBSERVATION = {
    "observation_id": "OBS-ALL-1",
    "provider": "SyntheticMock",
    "claimed_model": "DEMO-MOCK",
    "source": "synthetic",
    "timestamp_utc": "2026-12-24T00:00:00+00:00",
}


class AlertEngineTests(unittest.TestCase):
    def test_alerts_explain_rule_and_observation(self):
        engine = AlertEngine()
        observation = dict(OBSERVATION)
        behavior = BehavioralFingerprinter().evaluate_behavior(
            "degraded degraded degraded", prompt=FACTUAL_PROMPT
        )
        latency = LatencyMonitor(build_baseline([0.1, 0.1, 0.1])).evaluate(2.5)
        quality = ResponseQualityMonitor().evaluate(
            INSTRUCTION_PROMPT, "The answer is 42."
        )
        provider_error = {
            "kind": "timeout",
            "message": "Request timed out after 10.0s",
        }
        expected_rules = [
            "BEHAVIOR_TTR_LOW",
            "BEHAVIOR_RESPONSE_TOO_SHORT",
            "BEHAVIOR_REPETITIVE_OUTPUT",
            "BEHAVIOR_PROMPT_INCONSISTENT",
            "LATENCY_DEGRADATION",
            "QUALITY_INSTRUCTION_NOT_FOLLOWED",
            "PROVIDER_ERROR",
        ]
        alerts = engine.evaluate_observation(
            observation,
            behavior_result=behavior,
            latency_result=latency,
            quality_result=quality,
            provider_error=provider_error,
        )
        self.assertEqual([alert["rule_id"] for alert in alerts], expected_rules)
        self.assertEqual(len(alerts), 7)
        self.assertEqual(
            len({alert["alert_id"] for alert in alerts}), len(alerts)
        )
        self.assertEqual(
            ALERT_CATEGORIES,
            (
                "behavioral_anomaly",
                "latency_degradation",
                "quality_degradation",
                "provider_error",
                "evidence_integrity_failure",
            ),
        )
        for alert in alerts:
            self.assertEqual(alert["alert_id"], "OBS-ALL-1:" + alert["rule_id"])
            self.assertEqual(alert["observation_id"], "OBS-ALL-1")
            self.assertIn(alert["category"], ALERT_CATEGORIES)
            self.assertIn(alert["severity"], ("warning", "critical"))
            self.assertIn(alert["rule_id"], alert["message"])
            self.assertIsInstance(alert["evidence"], dict)
            self.assertTrue(alert["evidence"])
            self.assertEqual(
                alert["observation_context"],
                {
                    "provider": "SyntheticMock",
                    "claimed_model": "DEMO-MOCK",
                    "source": "synthetic",
                },
            )
            self.assertEqual(alert["timestamp_utc"], observation["timestamp_utc"])
            json.dumps(alert)

        by_rule = {alert["rule_id"]: alert for alert in alerts}
        self.assertEqual(by_rule["BEHAVIOR_TTR_LOW"]["category"], "behavioral_anomaly")
        self.assertEqual(by_rule["BEHAVIOR_TTR_LOW"]["severity"], "warning")
        self.assertEqual(
            by_rule["BEHAVIOR_TTR_LOW"]["evidence"]["ttr"],
            behavior["checks"]["ttr"]["ttr"],
        )
        self.assertEqual(by_rule["BEHAVIOR_TTR_LOW"]["evidence"]["threshold"], 0.51)
        self.assertIn("0.3333", by_rule["BEHAVIOR_TTR_LOW"]["message"])
        self.assertIn("0.5100", by_rule["BEHAVIOR_TTR_LOW"]["message"])
        self.assertEqual(
            by_rule["BEHAVIOR_RESPONSE_TOO_SHORT"]["evidence"]["word_count"], 3
        )
        self.assertEqual(
            by_rule["BEHAVIOR_RESPONSE_TOO_SHORT"]["evidence"]["min_words"], 8
        )
        self.assertEqual(
            by_rule["BEHAVIOR_REPETITIVE_OUTPUT"]["evidence"]["repetition_ratio"],
            1.0,
        )
        self.assertEqual(
            by_rule["BEHAVIOR_REPETITIVE_OUTPUT"]["evidence"]["max_repetition_ratio"],
            0.5,
        )
        self.assertIn(
            "photosynthesis",
            by_rule["BEHAVIOR_PROMPT_INCONSISTENT"]["evidence"]["keywords"],
        )

        latency_alert = by_rule["LATENCY_DEGRADATION"]
        self.assertEqual(latency_alert["category"], "latency_degradation")
        self.assertEqual(latency_alert["severity"], "warning")
        self.assertEqual(latency_alert["evidence"]["latency_sec"], 2.5)
        self.assertEqual(latency_alert["evidence"]["threshold_sec"], 0.5)
        self.assertIs(latency_alert["evidence"]["breach"], True)
        self.assertIs(latency_alert["evidence"]["persistent"], False)
        self.assertIn("2.5000s", latency_alert["message"])
        self.assertIn("0.5000s", latency_alert["message"])

        quality_alert = by_rule["QUALITY_INSTRUCTION_NOT_FOLLOWED"]
        self.assertEqual(quality_alert["category"], "quality_degradation")
        self.assertEqual(quality_alert["evidence"]["probe_id"], "instruction_format")
        self.assertEqual(
            quality_alert["evidence"]["dimension"], "instruction_following"
        )
        self.assertEqual(quality_alert["evidence"]["score"], 0.5)
        self.assertEqual(quality_alert["evidence"]["checks"], quality["checks"])
        self.assertEqual(
            quality_alert["evidence"]["explanation"], quality["explanation"]
        )
        self.assertIn("QUALITY_INSTRUCTION_NOT_FOLLOWED", quality_alert["message"])
        self.assertIn("instruction_format", quality_alert["message"])
        self.assertIn("RESULT:", quality_alert["message"])
        self.assertIn("42", quality_alert["message"])

        error_alert = by_rule["PROVIDER_ERROR"]
        self.assertEqual(error_alert["category"], "provider_error")
        self.assertEqual(error_alert["severity"], "critical")
        self.assertEqual(error_alert["evidence"]["kind"], "timeout")
        self.assertEqual(
            error_alert["evidence"]["message"], "Request timed out after 10.0s"
        )
        self.assertEqual(error_alert["evidence"]["provider"], "SyntheticMock")
        self.assertEqual(error_alert["evidence"]["claimed_model"], "DEMO-MOCK")
        self.assertEqual(error_alert["evidence"]["source"], "synthetic")
        self.assertIn("PROVIDER_ERROR", error_alert["message"])
        self.assertIn("timeout", error_alert["message"])
        self.assertIn("Request timed out after 10.0s", error_alert["message"])

        repeated = engine.evaluate_observation(
            observation,
            behavior_result=behavior,
            latency_result=latency,
            quality_result=quality,
            provider_error=provider_error,
        )
        self.assertEqual(alerts, repeated)

        # Minimal observation dict without optional timestamp or extra keys.
        minimal_observation = {
            "observation_id": "OBS-MIN-1",
            "provider": "CustomHTTP",
            "claimed_model": "model-x",
            "source": "real",
        }
        minimal = engine.evaluate_observation(
            minimal_observation,
            provider_error={"kind": "http_error", "message": "HTTP 500"},
        )
        self.assertEqual(len(minimal), 1)
        self.assertEqual(minimal[0]["category"], "provider_error")
        self.assertEqual(minimal[0]["severity"], "critical")
        self.assertIsNone(minimal[0]["timestamp_utc"])
        self.assertEqual(
            minimal[0]["observation_context"],
            {"provider": "CustomHTTP", "claimed_model": "model-x", "source": "real"},
        )
        self.assertEqual(
            minimal,
            engine.evaluate_observation(
                minimal_observation,
                provider_error={"kind": "http_error", "message": "HTTP 500"},
            ),
        )
        json.dumps(minimal)

        # Normal results produce zero alerts.
        normal_behavior = BehavioralFingerprinter().evaluate_behavior(
            NORMAL_RESPONSE, prompt="Photosynthesis"
        )
        normal_latency = LatencyMonitor(
            build_baseline([0.1, 0.1, 0.1])
        ).evaluate(0.1)
        normal_quality = ResponseQualityMonitor().evaluate(
            FACTUAL_PROMPT, FACTUAL_PASS
        )
        self.assertEqual(
            engine.evaluate_observation(
                observation,
                behavior_result=normal_behavior,
                latency_result=normal_latency,
                quality_result=normal_quality,
            ),
            [],
        )

        # Unevaluated quality and uncalibrated latency produce no alerts.
        unevaluated_quality = ResponseQualityMonitor().evaluate(
            "Unknown prompt", "some text"
        )
        self.assertIs(unevaluated_quality["evaluated"], False)
        self.assertEqual(
            engine.evaluate_observation(
                observation, quality_result=unevaluated_quality
            ),
            [],
        )
        self.assertEqual(
            engine.evaluate_observation(
                observation, latency_result=LatencyMonitor(None).evaluate(2.5)
            ),
            [],
        )

    def test_integrity_failure_alert_without_append(self):
        engine = AlertEngine()
        self.assertEqual(engine.evaluate_integrity(True, []), [])
        self.assertEqual(engine.evaluate_integrity(True, ["ignored"]), [])

        errors = ["HASH_MISMATCH:1", "ANCHOR_MISMATCH"]
        alerts = engine.evaluate_integrity(False, errors)
        self.assertEqual(len(alerts), 1)
        alert = alerts[0]
        self.assertEqual(alert["category"], "evidence_integrity_failure")
        self.assertEqual(alert["rule_id"], "EVIDENCE_INTEGRITY_FAILURE")
        self.assertEqual(alert["severity"], "critical")
        self.assertIsNone(alert["observation_id"])
        self.assertEqual(alert["evidence"], {"verified": False, "errors": errors})
        self.assertIn("EVIDENCE_INTEGRITY_FAILURE", alert["message"])
        self.assertIn("HASH_MISMATCH:1", alert["message"])
        self.assertIn("ANCHOR_MISMATCH", alert["message"])
        self.assertIn("not appended", alert["message"].lower())
        self.assertEqual(engine.evaluate_integrity(False, errors), alerts)
        json.dumps(alert)

        named = engine.evaluate_integrity(
            False, ["INVALID_LEDGER: partial"], observation_id="OBS-INTEGRITY-9"
        )
        self.assertEqual(len(named), 1)
        self.assertEqual(named[0]["observation_id"], "OBS-INTEGRITY-9")
        self.assertIn("INVALID_LEDGER", named[0]["message"])
        self.assertEqual(named[0]["evidence"]["verified"], False)

        with tempfile.TemporaryDirectory() as tmp:
            ledger_path = Path(tmp) / "ledger.jsonl"
            ledger = EvidenceLedger(ledger_path)
            ledger.create_record(
                observation_id="OBS-TMP-1",
                provider="SyntheticMock",
                claimed_model="DEMO-MOCK",
                prompt="Photosynthesis",
                response="Plants use light energy.",
                latency_sec=0.1,
                anomaly_score=0.0,
                alert_status=0,
                quality_score=1.0,
                source="synthetic",
            )
            valid, _, verify_errors = ledger.verify_chain()
            self.assertTrue(valid, verify_errors)
            self.assertEqual(engine.evaluate_integrity(valid, verify_errors), [])

            lines = ledger_path.read_text("utf-8").splitlines()
            record = json.loads(lines[0])
            record["latency_sec"] = 999.0
            ledger_path.write_text(json.dumps(record) + "\n", encoding="utf-8")

            valid_after, _, errors_after = ledger.verify_chain()
            self.assertFalse(valid_after)
            self.assertTrue(errors_after)
            integrity_alerts = engine.evaluate_integrity(valid_after, errors_after)
            self.assertEqual(len(integrity_alerts), 1)
            integrity_alert = integrity_alerts[0]
            self.assertEqual(
                integrity_alert["category"], "evidence_integrity_failure"
            )
            self.assertEqual(integrity_alert["severity"], "critical")
            self.assertIs(integrity_alert["evidence"]["verified"], False)
            self.assertEqual(integrity_alert["evidence"]["errors"], errors_after)
            for code in errors_after:
                self.assertIn(code, integrity_alert["message"])

            # Alert surfaced live only: ledger file holds just the tampered record.
            before = ledger_path.read_bytes()
            self.assertEqual(len(before.splitlines()), 1)
            with self.assertRaises(ValueError):
                ledger.create_record(
                    observation_id="OBS-TMP-2",
                    provider="SyntheticMock",
                    claimed_model="DEMO-MOCK",
                    prompt="Another prompt",
                    response="Another response",
                    latency_sec=0.1,
                    anomaly_score=0.0,
                    alert_status=0,
                    quality_score=None,
                    source="synthetic",
                )
            self.assertEqual(ledger_path.read_bytes(), before)


if __name__ == "__main__":
    unittest.main(verbosity=2)
