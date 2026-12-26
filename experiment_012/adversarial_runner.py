"""Reproduce the preregistered Experiment 012 bundle-tampering fixture suite."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import tempfile
import time
import tracemalloc
from pathlib import Path

from evidence_ledger import EvidenceLedger
from experiment_012.checkpoints import create_signed_checkpoint, write_checkpoint_copy
from experiment_012.crypto_signing import generate_keypair, load_private_key, load_public_key, public_key_id, public_key_pem
from experiment_012.evidence_format import canonical_document, canonical_bytes, parse_canonical_document, parse_records, record_hash
from experiment_012.exporter import export_ledger
from experiment_012.verifier import VerificationFailure, verify_bundle


EXPECTED_REJECTIONS = 14


def _write_document(path, value):
    path.write_bytes(canonical_document(value))


def _copy_bundle(source, destination):
    shutil.copytree(source, destination)


def _mutate_record_file(path, transform):
    records = parse_records(path.read_bytes())
    transform(records)
    path.write_bytes(b"".join(canonical_bytes(record) + b"\n" for record in records))


def _run_expected_failure(name, bundle, trusted_key, checkpoint, expected_codes):
    try:
        report = verify_bundle(bundle, trusted_key, checkpoint)
        code = "ACCEPTED" if report["verified"] else "UNEXPECTED_RESULT"
    except VerificationFailure as exc:
        code = exc.code
    return {"case": name, "expected": "rejected", "expected_codes": list(expected_codes),
            "observed_code": code, "passed": code in expected_codes}


def _make_compromised_valid_bundle(source, destination, private_key):
    records = parse_records((source / "records.jsonl").read_bytes())
    records[0]["claimed_model"] = "attacker-fabricated-model"
    records[0]["source_provenance"]["source"] = "content-created-after-simulated-key-compromise"
    records[0]["source_provenance"]["source_hmac_verified_at_export"] = False
    previous = "0" * 64
    for record in records:
        record["previous_hash"] = previous
        record["record_hash"] = record_hash(record)
        previous = record["record_hash"]
    records_bytes = b"".join(canonical_bytes(record) + b"\n" for record in records)
    manifest = parse_canonical_document((source / "manifest.json").read_bytes())
    manifest["records_sha256"] = hashlib.sha256(records_bytes).hexdigest()
    manifest["chain_head"] = previous
    manifest["source_ledger_hmac_verified_at_export"] = False
    manifest_bytes = canonical_document(manifest)
    checkpoint = create_signed_checkpoint(
        record_count=len(records), chain_head=previous,
        records_sha256=hashlib.sha256(records_bytes).hexdigest(),
        manifest_sha256=hashlib.sha256(manifest_bytes).hexdigest(), private_key=private_key,
    )
    destination.mkdir()
    (destination / "README.md").write_bytes((source / "README.md").read_bytes())
    (destination / "records.jsonl").write_bytes(records_bytes)
    (destination / "manifest.json").write_bytes(manifest_bytes)
    (destination / "checkpoint.json").write_bytes(canonical_document(checkpoint))
    (destination / "public_key.pem").write_bytes(public_key_pem(private_key.public_key()))


def run_adversarial():
    from experiment_011.demo import run_demo as run_monitor_demo

    tracemalloc.start()
    with tempfile.TemporaryDirectory(prefix="veyra-e012-adversarial-") as temp:
        root = Path(temp)
        source_ledger = root / "source-ledger.jsonl"
        demo_sessions = run_monitor_demo(source_ledger)
        if any(not item["ledger"]["verified"] for item in demo_sessions):
            raise RuntimeError("source Experiment 011 demo ledger failed verification")
        private_path, public_path = root / "signer.pem", root / "trusted-public.pem"
        passphrase = "temporary-adversarial-fixture-passphrase"
        generate_keypair(private_path, public_path, passphrase)
        private_key, public_key = load_private_key(private_path, passphrase), load_public_key(public_path)
        bundle, trusted_checkpoint = root / "baseline-bundle", root / "trusted" / "latest-checkpoint.json"
        export_start = time.perf_counter()
        export_result = export_ledger(source_ledger, private_key, bundle, checkpoint_copy_path=trusted_checkpoint)
        export_seconds = time.perf_counter() - export_start
        baseline = verify_bundle(bundle, public_path, trusted_checkpoint)
        offline = verify_bundle(bundle, public_path)
        if not baseline["verified"] or not offline["verified"]:
            raise RuntimeError("valid baseline bundle was rejected")
        bundle_size = sum(path.stat().st_size for path in bundle.iterdir())
        cases = []

        def attack(name, mutator, codes):
            target = root / ("attack-" + str(len(cases) + 1))
            _copy_bundle(bundle, target)
            mutator(target)
            cases.append(_run_expected_failure(name, target, public_path, trusted_checkpoint, codes))

        def edit_first_latency(rows):
            rows[0]["measurements"]["total_latency_seconds"] = "999"
        attack("modify recorded latency", lambda p: _mutate_record_file(p / "records.jsonl", edit_first_latency), {"CHAIN_INVALID"})

        def edit_first_provider(rows):
            rows[0]["provider_id"] = "attacker-provider"
        attack("change provider name", lambda p: _mutate_record_file(p / "records.jsonl", edit_first_provider), {"CHAIN_INVALID"})

        def edit_alert_reason(rows):
            row = next(item for item in rows if item["alerts"])
            row["alerts"][0]["reason"] = "forged alert explanation"
        attack("modify alert reason", lambda p: _mutate_record_file(p / "records.jsonl", edit_alert_reason), {"CHAIN_INVALID"})

        def delete_interior(path):
            lines = (path / "records.jsonl").read_bytes().splitlines()
            del lines[len(lines) // 2]
            (path / "records.jsonl").write_bytes(b"\n".join(lines) + b"\n")
        attack("delete interior record", lambda p: delete_interior(p), {"CHAIN_INVALID"})

        def reorder(path):
            lines = (path / "records.jsonl").read_bytes().splitlines()
            lines[0], lines[1] = lines[1], lines[0]
            (path / "records.jsonl").write_bytes(b"\n".join(lines) + b"\n")
        attack("reorder records", lambda p: reorder(p), {"CHAIN_INVALID"})

        def duplicate(path):
            raw = (path / "records.jsonl").read_bytes()
            first = raw.split(b"\n", 1)[0] + b"\n"
            (path / "records.jsonl").write_bytes(raw + first)
        attack("duplicate a record", lambda p: duplicate(p), {"BUNDLE_FORMAT_INVALID", "CHAIN_INVALID"})

        def replace_signature(path):
            checkpoint = parse_canonical_document((path / "checkpoint.json").read_bytes())
            current = checkpoint["signature"]["value_base64"]
            checkpoint["signature"]["value_base64"] = ("A" if current[0] != "A" else "B") + current[1:]
            _write_document(path / "checkpoint.json", checkpoint)
        attack("replace signature", lambda p: replace_signature(p), {"SIGNATURE_INVALID"})

        other_private_path, other_public_path = root / "untrusted-private.pem", root / "untrusted-public.pem"
        generate_keypair(other_private_path, other_public_path, "another-adversarial-passphrase")
        target = root / "attack-untrusted-key"
        _copy_bundle(bundle, target)
        (target / "public_key.pem").write_bytes(other_public_path.read_bytes())
        cases.append(_run_expected_failure("substitute untrusted public key", target, public_path,
                                           trusted_checkpoint, {"UNTRUSTED_KEY"}))

        def truncate(path):
            lines = (path / "records.jsonl").read_bytes().splitlines()
            (path / "records.jsonl").write_bytes(b"\n".join(lines[:-1]) + b"\n")
        attack("truncate evidence bundle", lambda p: truncate(p), {"MANIFEST_MISMATCH", "CHAIN_INVALID"})

        ledger = EvidenceLedger(source_ledger, create=False)
        ledger.create_record(observation_id="later-independent-session", provider="local-simulator",
                             claimed_model="veyra-small", prompt="", response="", latency_sec=.09,
                             source="simulated")
        newer_bundle = root / "newer-valid-bundle"
        newer_checkpoint = root / "trusted" / "newer-checkpoint.json"
        export_ledger(source_ledger, private_key, newer_bundle, checkpoint_copy_path=newer_checkpoint)
        target = root / "attack-older-valid-bundle"
        _copy_bundle(bundle, target)
        cases.append(_run_expected_failure("present older valid bundle against newer checkpoint", target,
                                           public_path, newer_checkpoint, {"CHECKPOINT_MISMATCH"}))

        def corrupt_checkpoint(path):
            checkpoint = parse_canonical_document((path / "checkpoint.json").read_bytes())
            checkpoint["payload"]["chain_head"] = "f" * 64
            _write_document(path / "checkpoint.json", checkpoint)
        attack("corrupt checkpoint", lambda p: corrupt_checkpoint(p), {"SIGNATURE_INVALID"})

        def unsupported_schema(path):
            manifest = parse_canonical_document((path / "manifest.json").read_bytes())
            manifest["bundle_schema"] = "veyra-evidence-bundle/v999"
            _write_document(path / "manifest.json", manifest)
        attack("unsupported schema version", lambda p: unsupported_schema(p), {"UNSUPPORTED_SCHEMA"})

        def malformed_records(path):
            (path / "records.jsonl").write_bytes(b"{bad json\n")
        attack("malformed serialized data", lambda p: malformed_records(p), {"BUNDLE_FORMAT_INVALID"})

        def unsupported_algorithm(path):
            checkpoint = parse_canonical_document((path / "checkpoint.json").read_bytes())
            checkpoint["signature"]["algorithm"] = "RSA-PSS"
            _write_document(path / "checkpoint.json", checkpoint)
        attack("unsupported signature algorithm", lambda p: unsupported_algorithm(p), {"UNSUPPORTED_ALGORITHM"})

        compromised_bundle = root / "simulated-key-compromise-bundle"
        _make_compromised_valid_bundle(bundle, compromised_bundle, private_key)
        accepted_without_external = verify_bundle(compromised_bundle, public_path)
        try:
            verify_bundle(compromised_bundle, public_path, trusted_checkpoint)
            rejected_with_external = False
            compromised_code = "ACCEPTED"
        except VerificationFailure as exc:
            rejected_with_external = exc.code == "CHECKPOINT_MISMATCH"
            compromised_code = exc.code
        _, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        return {
            "experiment": "012",
            "evidence_type": "temporary synthetic Experiment 011 demo ledger; no external provider/model",
            "protocol_cases": EXPECTED_REJECTIONS,
            "baseline_valid_bundle_accepted": True,
            "valid_bundle_false_rejections": 0,
            "record_count": export_result["record_count"],
            "export_seconds": export_seconds,
            "verification_seconds": baseline["verification_seconds"],
            "bundle_size_bytes": bundle_size,
            "python_tracemalloc_peak_bytes": peak_bytes,
            "verification_without_external_checkpoint": offline["freshness"],
            "attacks": cases,
            "rejection_cases_passed": sum(case["passed"] for case in cases),
            "rejection_cases_total": len(cases),
            "fixture_rejection_fraction": sum(case["passed"] for case in cases) / len(cases) if cases else None,
            "signing_key_compromise_demonstration": {
                "valid_forged_history_accepted_without_independent_checkpoint": bool(accepted_without_external["verified"]),
                "forged_history_rejected_with_prior_external_checkpoint": rejected_with_external,
                "observed_code_with_external_checkpoint": compromised_code,
                "meaning": "A trusted private-key holder can sign fabricated history; a separately held old checkpoint detects this different head, but compromise is not intrinsically detectable.",
            },
            "interpretation_guard": "Deterministic fixture coverage only; not an empirical attacker success rate or proof of universal tamper resistance.",
        }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(__file__).parent / "adversarial_results.json")
    args = parser.parse_args(argv)
    if args.output.exists():
        parser.error("refusing to overwrite existing adversarial results")
    result = run_adversarial()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"result_file": str(args.output),
                      "rejection_cases_passed": result["rejection_cases_passed"],
                      "rejection_cases_total": result["rejection_cases_total"],
                      "bundle_size_bytes": result["bundle_size_bytes"],
                      "export_seconds": result["export_seconds"],
                      "verification_seconds": result["verification_seconds"]}, indent=2))
    return 0 if result["rejection_cases_passed"] == result["rejection_cases_total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
