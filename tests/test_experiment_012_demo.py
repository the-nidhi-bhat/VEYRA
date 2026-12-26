import json
import subprocess
import sys
import unittest
from pathlib import Path

from experiment_012.demo import run_demo


class Experiment012EndToEndDemoTests(unittest.TestCase):
    def test_monitor_export_standalone_verify_and_tamper_rejection(self):
        result = run_demo()
        self.assertEqual(result["export"]["record_count"], 48)
        self.assertTrue(result["valid_verification"]["verified"])
        self.assertEqual(result["valid_verification"]["freshness"], "matched-independent-checkpoint")
        self.assertEqual(result["tampered_exit_code"], 2)
        self.assertFalse(result["tampered_verification"]["verified"])
        self.assertEqual(result["tampered_verification"]["code"], "CHAIN_INVALID")
        self.assertFalse(result["private_key_in_bundle"])
        self.assertFalse(result["dashboard_started"])

    def test_standalone_verifier_help_does_not_import_dashboard(self):
        root = Path(__file__).resolve().parents[1]
        result = subprocess.run([sys.executable, str(root / "verify_evidence.py"), "--help"],
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0)
        self.assertIn("--trusted-key", result.stdout)
        self.assertNotIn("experiment_011.dashboard", result.stdout)


if __name__ == "__main__":
    unittest.main()
