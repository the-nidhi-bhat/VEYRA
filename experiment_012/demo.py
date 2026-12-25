"""Run Experiment 011 monitoring, signed export, standalone verification, and tamper rejection."""

from __future__ import annotations

import json
import secrets
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from experiment_012.crypto_signing import generate_keypair, load_private_key
from experiment_012.exporter import export_ledger


ROOT = Path(__file__).resolve().parents[1]


def run_demo():
    from experiment_011.demo import run_demo as run_monitor_demo

    with tempfile.TemporaryDirectory(prefix="veyra-experiment-012-demo-") as temp:
        workspace = Path(temp)
        source_ledger = workspace / "experiment-011-ledger.jsonl"
        demo_rows = run_monitor_demo(source_ledger)
        if not demo_rows or any(not item["ledger"]["verified"] for item in demo_rows):
            raise RuntimeError("Experiment 011 demo ledger did not verify; signed export stopped")
        private_path = workspace / "signing-private.pem"
        trusted_public = workspace / "trusted-public.pem"
        checkpoint_copy = workspace / "independent-checkpoint.json"
        bundle = workspace / "valid-bundle"
        passphrase = secrets.token_urlsafe(32)
        generate_keypair(private_path, trusted_public, passphrase)
        private_key = load_private_key(private_path, passphrase)
        export_result = export_ledger(source_ledger, private_key, bundle, checkpoint_copy_path=checkpoint_copy)
        verify_command = [sys.executable, str(ROOT / "verify_evidence.py"), "--bundle", str(bundle),
                          "--trusted-key", str(trusted_public), "--checkpoint", str(checkpoint_copy)]
        valid = subprocess.run(verify_command, check=False, capture_output=True, text=True, timeout=30)
        if valid.returncode != 0:
            raise RuntimeError("standalone verifier rejected the unmodified demo bundle")
        valid_report = json.loads(valid.stdout)

        altered_bundle = workspace / "altered-bundle"
        shutil.copytree(bundle, altered_bundle)
        records_path = altered_bundle / "records.jsonl"
        raw_records = records_path.read_bytes()
        if b"local-simulator" not in raw_records:
            raise RuntimeError("demo fixture lacks expected simulator provider metadata")
        records_path.write_bytes(raw_records.replace(b"local-simulator", b"tampered-simulator", 1))
        altered_command = [sys.executable, str(ROOT / "verify_evidence.py"), "--bundle", str(altered_bundle),
                           "--trusted-key", str(trusted_public), "--checkpoint", str(checkpoint_copy)]
        altered = subprocess.run(altered_command, check=False, capture_output=True, text=True, timeout=30)
        if altered.returncode == 0:
            raise RuntimeError("standalone verifier accepted an altered evidence record")
        altered_report = json.loads(altered.stdout)
        return {
            "monitor_scenarios": [{"scenario_label_for_demo": item["scenario_for_demo_only"],
                                   "alert_rules": item["alert_rules"],
                                   "ledger_verified": item["ledger"]["verified"]} for item in demo_rows],
            "export": export_result,
            "valid_verification": valid_report,
            "tampered_verification": altered_report,
            "tampered_exit_code": altered.returncode,
            "private_key_in_bundle": (bundle / private_path.name).exists(),
            "dashboard_started": False,
            "temporary_keys_removed_on_exit": True,
        }


if __name__ == "__main__":
    print(json.dumps(run_demo(), sort_keys=True, indent=2))
