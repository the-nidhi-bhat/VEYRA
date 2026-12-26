import tempfile
import unittest
from pathlib import Path

from evidence_ledger import EvidenceLedger
from experiment_012.crypto_signing import generate_keypair, load_private_key, load_public_key
from experiment_012.exporter import ExportFailure, export_ledger
from experiment_012.verifier import verify_bundle


def sample_details():
    return {"experiment_011": {
        "monitoring_version": "011.1",
        "detector_versions": {"behavior": "frozen-1", "quality": "local-reference-v1"},
        "event": {"event_id": "event-e012-1", "timestamp_utc": "2026-12-25T12:00:00+00:00",
                  "provider": "local-provider", "declared_model": "model-a", "declared_version": "1",
                  "observed_model": "model-a", "observed_version": "1", "config_id": "test-config",
                  "task_id": "probe-1", "total_latency_sec": .24, "first_token_latency_sec": .1,
                  "output_tokens": 12, "throughput_tps": 50.0, "status_code": 200, "concurrency": 1},
        "alerts": [{"category": "latency_degradation", "rule_id": "011_LATENCY",
                    "severity": "warning", "message": "Latency above calibrated limit."}],
        "session_summary": {"model_change_evidence": {"status": "no change evidence detected"}},
    }}


class Experiment012ExporterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.ledger_path = self.root / "source.jsonl"
        self.ledger = EvidenceLedger(self.ledger_path)
        self.ledger.create_record(
            observation_id="event-e012-1", provider="local-provider", claimed_model="model-a",
            prompt="PRIVATE-PROMPT-CONTENT", response="PRIVATE-RESPONSE-CONTENT", latency_sec=.24,
            details=sample_details(),
        )
        self.private_path, self.public_path = self.root / "signing.pem", self.root / "verify.pem"
        generate_keypair(self.private_path, self.public_path, "long export key passphrase")
        self.private, self.public = (load_private_key(self.private_path, "long export key passphrase"),
                                     load_public_key(self.public_path))

    def tearDown(self):
        self.temp.cleanup()

    def test_export_is_sanitized_portable_and_independently_verifiable(self):
        before = self.ledger_path.read_bytes()
        bundle, external = self.root / "bundle", self.root / "independent" / "checkpoint.json"
        result = export_ledger(self.ledger_path, self.private, bundle, checkpoint_copy_path=external)
        self.assertEqual(result["record_count"], 1)
        report = verify_bundle(bundle, self.public_path, external)
        self.assertTrue(report["verified"])
        self.assertEqual(report["freshness"], "matched-independent-checkpoint")
        self.assertEqual(self.ledger_path.read_bytes(), before)
        self.assertEqual({p.name for p in bundle.iterdir()},
                         {"README.md", "checkpoint.json", "manifest.json", "public_key.pem", "records.jsonl"})
        content = b"".join(path.read_bytes() for path in bundle.iterdir())
        self.assertNotIn(b"PRIVATE-PROMPT-CONTENT", content)
        self.assertNotIn(b"PRIVATE-RESPONSE-CONTENT", content)
        self.assertFalse((bundle / "signing.pem").exists())
        with self.assertRaises(ExportFailure):
            export_ledger(self.ledger_path, self.private, bundle)

    def test_legacy_ledger_exports_only_after_local_hmac_verifies(self):
        legacy = self.root / "legacy.jsonl"
        ledger = EvidenceLedger(legacy)
        ledger.create_record(observation_id="legacy-event", provider="legacy-provider", claimed_model="legacy-model",
                             prompt="do not export", response="do not export")
        bundle = self.root / "legacy-bundle"
        export_ledger(legacy, self.private, bundle)
        report = verify_bundle(bundle, self.public_path)
        self.assertTrue(report["verified"])
        self.assertEqual(report["record_count"], 1)
        self.assertFalse(report["freshness"] == "matched-independent-checkpoint")

    def test_corrupt_source_ledger_is_rejected_without_repair(self):
        original = self.ledger_path.read_bytes()
        self.ledger_path.write_bytes(original.replace(b"local-provider", b"attacker-provider", 1))
        tampered = self.ledger_path.read_bytes()
        with self.assertRaises(ExportFailure):
            export_ledger(self.ledger_path, self.private, self.root / "should-not-exist")
        self.assertEqual(self.ledger_path.read_bytes(), tampered)
        self.assertFalse((self.root / "should-not-exist").exists())


if __name__ == "__main__":
    unittest.main()
