import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization

from evidence_ledger import EvidenceLedger
from experiment_012.exporter import export_ledger
from experiment_012.verifier import VerificationFailure, verify_bundle
from experiment_013.detectors import MatchedTelemetryDetector
from experiment_013.evidence_integration import append_session_evidence
from experiment_013.simulator import AdversarialProvider


class Experiment013EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.calibration = [AdversarialProvider("honest_provider", 13000 + i).run_session().observations
                           for i in range(240)]
        cls.detector = MatchedTelemetryDetector.calibrate(cls.calibration)

    def test_concurrent_sessions_use_immutable_detector_and_no_label_inputs(self):
        sessions = [AdversarialProvider("latency_inflation", 51000 + i).run_session() for i in range(24)]
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(lambda session: self.detector.evaluate(session.observations), sessions))
        self.assertEqual(len(results), len(sessions))
        self.assertTrue(all(result["predictions"]["latency_shift"] for result in results))
        self.assertTrue(all("ground_truth" not in result and "scenario" not in result for result in results))

    def test_experiment_013_evidence_exports_and_verifies_without_private_key(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            ledger_path = root / "private-ledger.jsonl"
            ledger = EvidenceLedger(ledger_path)
            session = AdversarialProvider("latency_inflation", 52001).run_session()
            analysis = self.detector.evaluate(session.observations)
            persisted = append_session_evidence(ledger, session.observations, analysis)
            self.assertTrue(persisted["verified"])
            self.assertTrue(persisted["alerts"])
            self.assertNotIn("ground_truth", analysis)
            self.assertNotIn("scenario", analysis)

            private_key = Ed25519PrivateKey.generate()
            public_path = root / "trusted-public.pem"
            public_path.write_bytes(private_key.public_key().public_bytes(
                serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo))
            bundle = root / "bundle"
            checkpoint = root / "independent-checkpoint.json"
            result = export_ledger(ledger_path, private_key, bundle, checkpoint_copy_path=checkpoint)
            report = verify_bundle(bundle, public_path, checkpoint)
            self.assertTrue(report["verified"])
            self.assertEqual(report["record_count"], 8)
            self.assertFalse((bundle / "private-key.pem").exists())
            self.assertEqual(result["record_count"], 8)
            blob = b"".join(path.read_bytes() for path in bundle.iterdir())
            for item in session.observations:
                if item.response_text and len(item.response_text) >= 12:
                    self.assertNotIn(item.response_text.encode("utf-8"), blob)
            records_path = bundle / "records.jsonl"
            records_path.write_bytes(records_path.read_bytes().replace(b'"record_hash":"', b'"record_hash":"0', 1))
            with self.assertRaises(VerificationFailure):
                verify_bundle(bundle, public_path, checkpoint)

    def test_ledger_write_failure_preserves_existing_verified_prefix(self):
        with tempfile.TemporaryDirectory() as temp:
            ledger_path = Path(temp) / "ledger.jsonl"
            ledger = EvidenceLedger(ledger_path)
            ledger.create_record(observation_id="before-e013", provider="synthetic-provider",
                                 claimed_model="model", prompt="p", response="r")
            before = ledger_path.read_bytes()
            session = AdversarialProvider("honest_provider", 52002).run_session()
            analysis = self.detector.evaluate(session.observations)
            with patch.object(ledger, "create_record", side_effect=OSError("simulated disk write failure")):
                with self.assertRaises(OSError):
                    append_session_evidence(ledger, session.observations, analysis)
            self.assertEqual(ledger_path.read_bytes(), before)
            self.assertTrue(ledger.verify_chain()[0])

    def test_process_interruption_before_atomic_replace_keeps_old_file(self):
        import subprocess
        import sys

        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "atomic.dat"
            target.write_bytes(b"old verified bytes")
            script = (
                "import os, sys\n"
                "from evidence_ledger import EvidenceLedger\n"
                "def interrupt(*args): os._exit(17)\n"
                "os.replace = interrupt\n"
                "EvidenceLedger._atomic_write(sys.argv[1], b'partial new bytes')\n"
            )
            run = subprocess.run([sys.executable, "-c", script, str(target)], cwd=Path.cwd(), check=False)
            self.assertEqual(run.returncode, 17)
            self.assertEqual(target.read_bytes(), b"old verified bytes")


if __name__ == "__main__":
    unittest.main()
