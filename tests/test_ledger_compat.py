"""Backward compatibility and tamper-evidence tests for ledger schema 1.2."""
import json
import tempfile
import unittest
from pathlib import Path

from evidence_ledger import RESERVED_DETAILS_KEYS, EvidenceLedger

DETAILS_TEMPLATE = {
    "monitoring_version": "007.1",
    "evaluation_role": "monitored",
    "probe_id": "factual_photosynthesis",
    "mode_label": "normal",
    "behavior": {
        "ttr": 0.9,
        "anomaly_score": 0.1,
        "is_anomaly": 0,
        "explanation": "No behavioral anomaly indicators triggered.",
        "checks": {"ttr": {"triggered": False, "ttr": 0.9, "threshold": 0.51}},
        "rules_triggered": [],
        "method": "heuristic_behavioral_analysis",
    },
    "latency": {
        "evaluated": True,
        "latency_sec": 0.1,
        "threshold_sec": 0.5,
        "breach": False,
        "persistent": False,
        "rule_id": None,
    },
    "quality": {
        "evaluated": True,
        "passed": True,
        "score": 1.0,
        "probe_id": "factual_photosynthesis",
        "dimension": "factual_correctness",
        "checks": {"triggered": False},
        "rules_triggered": [],
        "explanation": "Quality probe passed.",
        "method": "deterministic_probes_v1",
    },
    "alerts": [],
    "alert_rules": [],
    "error": None,
    "previews_included": True,
    "prompt_preview": "Explain what photosynthesis is in two or three sentences.",
    "response_preview": "Photosynthesis converts light energy into glucose.",
    "previews_truncated": False,
}

ALERT_TEMPLATE = {
    "alert_id": "OBS-ALERT-1:PROVIDER_ERROR",
    "observation_id": "OBS-ALERT-1",
    "category": "provider_error",
    "rule_id": "PROVIDER_ERROR",
    "severity": "critical",
    "message": "PROVIDER_ERROR: provider 'SyntheticMock' failed with simulated_provider_failure",
    "evidence": {"kind": "simulated_provider_failure", "message": "Simulated failure"},
    "observation_context": {
        "provider": "SyntheticMock",
        "claimed_model": "DEMO-MOCK",
        "source": "synthetic",
    },
    "timestamp_utc": "2026-12-24T00:00:00+00:00",
}


class LedgerCompatTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "ledger.jsonl"
        self.ledger = EvidenceLedger(self.path)

    def tearDown(self):
        self.temp.cleanup()

    def _add_legacy(self, observation_id="OBS-LEGACY-1"):
        return self.ledger.create_record(
            observation_id=observation_id,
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

    def _add_monitoring(self, observation_id="OBS-MON-1", details=None):
        return self.ledger.create_record(
            observation_id=observation_id,
            provider="SyntheticMock",
            claimed_model="DEMO-MOCK",
            prompt="Explain what photosynthesis is in two or three sentences.",
            response="Photosynthesis converts light energy into glucose.",
            latency_sec=0.1,
            anomaly_score=0.1,
            alert_status=0,
            quality_score=1.0,
            source="synthetic",
            details=json.loads(json.dumps(DETAILS_TEMPLATE if details is None else details)),
        )

    def _add_alert_record(self, observation_id="OBS-ALERT-1"):
        details = json.loads(json.dumps(DETAILS_TEMPLATE))
        alert = json.loads(json.dumps(ALERT_TEMPLATE))
        alert["observation_id"] = observation_id
        alert["alert_id"] = observation_id + ":PROVIDER_ERROR"
        details["alerts"] = [alert]
        details["alert_rules"] = ["PROVIDER_ERROR"]
        details["error"] = {"kind": "simulated_provider_failure", "message": "Simulated failure", "status_code": None}
        return self.ledger.create_record(
            observation_id=observation_id,
            provider="SyntheticMock",
            claimed_model="DEMO-MOCK",
            prompt="Explain what photosynthesis is in two or three sentences.",
            response="",
            latency_sec=0.1,
            anomaly_score=0.0,
            alert_status=1,
            quality_score=None,
            source="synthetic",
            details=details,
        )

    def _rewrite_record(self, index, mutate):
        lines = self.path.read_bytes().splitlines()
        record = json.loads(lines[index])
        mutate(record)
        lines[index] = json.dumps(record).encode("utf-8")
        self.path.write_bytes(b"\n".join(lines) + b"\n")

    def test_tamper_new_monitoring_record_detected(self):
        self._add_legacy()
        self._add_monitoring()
        self.assertTrue(self.ledger.verify_chain()[0])
        original = self.path.read_bytes()

        def tamper(record):
            record["details"]["latency"]["breach"] = True

        self._rewrite_record(1, tamper)
        valid, _, errors = self.ledger.verify_chain()
        self.assertFalse(valid)
        self.assertIn("HASH_MISMATCH:1", errors)
        self.assertIn("HMAC_MISMATCH:1", errors)

        self.path.write_bytes(original)
        self.assertTrue(self.ledger.verify_chain()[0])

        def tamper_top_level(record):
            record["alert_status"] = 1

        self._rewrite_record(1, tamper_top_level)
        self.assertFalse(self.ledger.verify_chain()[0])

    def test_append_refused_after_tamper_with_monitoring(self):
        self._add_legacy()
        self._add_monitoring()
        self._rewrite_record(
            1, lambda record: record["details"]["quality"].__setitem__("passed", False)
        )
        before = self.path.read_bytes()
        with self.assertRaises(ValueError):
            self.ledger.create_record(
                observation_id="OBS-NEW-2",
                prompt="Another prompt",
                response="Another response",
                details={"monitoring_version": "007.1"},
            )
        self.assertEqual(self.path.read_bytes(), before)
        self.assertFalse(self.ledger.verify_chain()[0])

    def test_alert_record_tamper_detected(self):
        self._add_legacy()
        self._add_alert_record()
        self.assertTrue(self.ledger.verify_chain()[0])
        original = self.path.read_bytes()

        variants = [
            lambda r: r["details"]["alerts"][0].__setitem__("rule_id", "OTHER_RULE"),
            lambda r: r["details"]["alerts"][0].__setitem__("category", "latency_degradation"),
            lambda r: r["details"]["alerts"][0].__setitem__("message", "changed"),
            lambda r: r["details"]["alerts"][0]["evidence"].__setitem__("kind", "changed"),
            lambda r: r["details"].__setitem__("alert_rules", []),
        ]
        for mutate in variants:
            self.path.write_bytes(original)
            self.assertTrue(self.ledger.verify_chain()[0])
            self._rewrite_record(1, mutate)
            valid, _, errors = self.ledger.verify_chain()
            self.assertFalse(valid)
            self.assertTrue(
                any(error.startswith("HASH_MISMATCH:1") for error in errors), errors
            )
            self.assertTrue(
                any(error.startswith("HMAC_MISMATCH:1") for error in errors), errors
            )

        self.path.write_bytes(original)
        self.assertTrue(self.ledger.verify_chain()[0])

    def test_legacy_and_new_records_verify(self):
        legacy_one = self._add_legacy("OBS-LEGACY-A")
        legacy_two = self.ledger.create_record()  # Default call must stay schema 1.1.
        monitoring_one = self._add_monitoring("OBS-MON-A")
        monitoring_two = self._add_monitoring("OBS-MON-B")
        alert_record = self._add_alert_record("OBS-ALERT-B")

        self.assertEqual(legacy_one["schema_version"], "1.1")
        self.assertEqual(legacy_two["schema_version"], "1.1")
        self.assertNotIn("details", legacy_one)
        self.assertNotIn("details", legacy_two)
        for new_record in (monitoring_one, monitoring_two, alert_record):
            self.assertEqual(new_record["schema_version"], "1.2")
            self.assertIn("details", new_record)
            self.assertIsInstance(new_record["details"], dict)
        self.assertEqual(
            alert_record["details"]["alerts"][0]["rule_id"], "PROVIDER_ERROR"
        )

        valid, _, errors = self.ledger.verify_chain()
        self.assertTrue(valid, errors)
        reopened = EvidenceLedger(self.path)
        valid_again, _, errors_again = reopened.verify_chain()
        self.assertTrue(valid_again, errors_again)
        self.assertEqual(len(reopened._read()), 5)

        # Appending a legacy 1.1 record after 1.2 records still verifies.
        appended = self.ledger.create_record(prompt="late legacy", response="ok")
        self.assertEqual(appended["schema_version"], "1.1")
        self.assertTrue(self.ledger.verify_chain()[0])

    def test_optional_field_tamper_detected(self):
        self._add_legacy()
        self._add_monitoring()
        self.assertTrue(self.ledger.verify_chain()[0])
        original = self.path.read_bytes()

        mutations = [
            lambda r: r["details"]["quality"].__setitem__("passed", False),
            lambda r: r["details"]["behavior"].__setitem__("ttr", 0.01),
            lambda r: r["details"].__setitem__("prompt_preview", "tampered preview"),
            lambda r: r["details"].__setitem__("previews_truncated", True),
            lambda r: r["details"].__setitem__("probe_id", "json_format"),
            lambda r: r["details"].__setitem__("extra_injected", True),
        ]
        for mutate in mutations:
            self.path.write_bytes(original)
            self.assertTrue(self.ledger.verify_chain()[0])
            self._rewrite_record(1, mutate)
            valid, _, errors = self.ledger.verify_chain()
            self.assertFalse(valid)
            self.assertTrue(
                any(error.startswith("HASH_MISMATCH:1") for error in errors), errors
            )
        self.path.write_bytes(original)
        self.assertTrue(self.ledger.verify_chain()[0])

    def test_details_validation_and_normalization(self):
        base = self._add_legacy()
        baseline_bytes = self.path.read_bytes()

        for key in (
            "schema_version",
            "observation_id",
            "timestamp_utc",
            "provider",
            "claimed_model",
            "prompt_hash",
            "response_hash",
            "latency_sec",
            "anomaly_score",
            "alert_status",
            "quality_score",
            "source",
            "previous_hash",
            "current_hash",
            "hmac_tag",
        ):
            self.assertIn(key, RESERVED_DETAILS_KEYS)
            with self.assertRaises(ValueError, msg=key):
                self.ledger.create_record(details={key: "collide"})
            self.assertEqual(self.path.read_bytes(), baseline_bytes, key)

        with self.assertRaises((TypeError, ValueError)):
            self.ledger.create_record(details=["not", "a", "dict"])
        with self.assertRaises((TypeError, ValueError)):
            self.ledger.create_record(details="string")
        with self.assertRaises((TypeError, ValueError)):
            self.ledger.create_record(details={"bad": object()})
        with self.assertRaises((TypeError, ValueError)):
            self.ledger.create_record(details={"bad": float("nan")})
        with self.assertRaises((TypeError, ValueError)):
            self.ledger.create_record(details={"bad": float("inf")})
        self.assertEqual(self.path.read_bytes(), baseline_bytes)

        # Valid nested details are normalized to pure JSON types.
        record = self.ledger.create_record(
            observation_id="OBS-NORM-1",
            details={
                "schema_version_ok": True,
                "nested": {"tuple_value": (1, 2), "list": [1, "two", None]},
                "score": 0.5,
                "zero": 0,
                "flag": False,
            },
        )
        self.assertEqual(record["schema_version"], "1.2")
        self.assertEqual(record["previous_hash"], base["current_hash"])
        self.assertEqual(record["details"]["nested"]["tuple_value"], [1, 2])
        self.assertEqual(record["details"]["nested"]["list"], [1, "two", None])
        self.assertEqual(record["details"]["zero"], 0)
        self.assertIs(record["details"]["flag"], False)
        valid, _, errors = self.ledger.verify_chain()
        self.assertTrue(valid, errors)
        # Input dict was not mutated.
        original_details = {"nested": {"tuple_value": (1, 2)}}
        self.ledger.create_record(details=original_details)
        self.assertEqual(original_details, {"nested": {"tuple_value": (1, 2)}})
        self.assertTrue(self.ledger.verify_chain()[0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
