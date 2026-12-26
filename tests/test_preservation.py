"""Preservation regression tests (AC-10, AC-38, AC-41).

These tests are read-only against the live project files. They verify that the
pre-Experiment-007 evidence records, anchor history, and Experiment 005B
research files have not been modified. Automated tests must never append to
the live ledger.
"""
import hashlib
import json
import unittest
from pathlib import Path

from evidence_ledger import EvidenceLedger

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = json.loads((Path(__file__).resolve().parent / "legacy_baseline.json").read_text("utf-8"))


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class PreservationTests(unittest.TestCase):
    def _require_local_evidence(self):
        paths = (
            ROOT / "evidence_ledger.jsonl",
            ROOT / "evidence_ledger.key",
            ROOT / "evidence_ledger.anchor.json",
        )
        present = [path.exists() for path in paths]
        if not any(present):
            self.skipTest("private local evidence is not included in a clean source checkout")
        if not all(present):
            self.fail("local evidence ledger, key, and anchor must be present together")

    def test_baseline_evidence_byte_identical(self):
        self._require_local_evidence()
        ledger_path = ROOT / "evidence_ledger.jsonl"
        data = ledger_path.read_bytes()
        lines = data.splitlines(keepends=True)
        count = FIXTURE["legacy_record_count"]
        self.assertGreaterEqual(len(lines), count, "legacy records were removed")
        legacy_bytes = b"".join(lines[:count])
        self.assertEqual(_sha256(legacy_bytes), FIXTURE["legacy_ledger_first_n_lines_sha256"])
        for index, line in enumerate(lines[:count]):
            self.assertEqual(_sha256(line), FIXTURE["legacy_line_sha256"][index], f"legacy line {index} changed")
        last_legacy = json.loads(lines[count - 1])
        self.assertEqual(last_legacy["current_hash"], FIXTURE["legacy_head"])

    def test_005b_files_unchanged(self):
        csv_path = ROOT / "experiment_005b_full_results.csv"
        metrics_path = ROOT / "experiment_005b_full_metrics.json"
        self.assertEqual(_sha256(csv_path.read_bytes()), FIXTURE["experiment_005b_full_results_csv_sha256"])
        self.assertEqual(_sha256(metrics_path.read_bytes()), FIXTURE["experiment_005b_full_metrics_json_sha256"])
        metrics = json.loads(metrics_path.read_text("utf-8"))
        self.assertEqual(metrics["performance"]["compression_ratio_detector"]["swap_detection_rate"], 0.0)

    def test_live_ledger_still_verifies_and_key_intact(self):
        self._require_local_evidence()
        key_path = ROOT / "evidence_ledger.key"
        self.assertEqual(len(key_path.read_bytes()), 32, "ledger key length changed")
        ledger = EvidenceLedger(ROOT / "evidence_ledger.jsonl", create=False)
        valid, _, errors = ledger.verify_chain()
        self.assertTrue(valid, f"live ledger failed verification: {errors}")
        records = ledger._read()
        anchor = json.loads((ROOT / "evidence_ledger.anchor.json").read_text("utf-8"))
        self.assertEqual(anchor["count"], len(records))
        self.assertEqual(anchor["head"], records[-1]["current_hash"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
