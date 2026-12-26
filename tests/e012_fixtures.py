"""Deterministic, temporary-only Experiment 012 signed bundle fixtures."""

import hashlib

from experiment_012.checkpoints import create_signed_checkpoint
from experiment_012.crypto_signing import public_key_id, public_key_pem
from experiment_012.evidence_format import GENESIS_HASH, canonical_document, encode_records, record_hash


def fixture_record(record_id, previous_hash, key_id, *, latency="0.25", provider="fixture-provider"):
    record = {
        "schema_version": "veyra-evidence-record/v1", "record_id": record_id,
        "timestamp_utc": "2026-12-25T12:34:56Z", "provider_id": provider,
        "claimed_model": "fixture-model",
        "observed_provider_metadata": {"source": "provider_reported", "model": "fixture-model", "version": "1"},
        "probe_id": "fixture-probe", "detectors": [{"id": "behavior", "version": "frozen-1"}],
        "configuration_digest": "a" * 64,
        "measurements": {"total_latency_seconds": latency, "time_to_first_token_seconds": "0.1",
                         "output_tokens": 12, "throughput_tokens_per_second": "48",
                         "status_code": 200, "concurrency": 1},
        "alerts": [], "evidence_classification": "no change evidence detected",
        "source_provenance": {"source": "test-fixture", "source_ledger_schema_version": "1.2",
                              "source_hmac_verified_at_export": True, "exporter_version": "012.1"},
        "previous_hash": previous_hash,
        "signature_metadata": {"algorithm": "Ed25519", "key_id": key_id},
    }
    record["record_hash"] = record_hash(record)
    return record


def fixture_chain(key_id, count=3):
    records = []
    previous = GENESIS_HASH
    for index in range(count):
        record = fixture_record(f"fixture-{index + 1}", previous, key_id,
                                latency=f"0.{25 + index}")
        records.append(record)
        previous = record["record_hash"]
    return records


def write_fixture_bundle(path, private_key, public_key, records, *, signed_at="2026-12-25T12:34:56Z"):
    path.mkdir(parents=True, exist_ok=False)
    records_bytes = encode_records(records)
    readme_bytes = b"Temporary signed fixture; not production evidence.\n"
    key_id = public_key_id(public_key)
    head = records[-1]["record_hash"]
    detectors = sorted({(item["id"], item["version"]) for record in records for item in record["detectors"]})
    manifest = {
        "bundle_schema": "veyra-evidence-bundle/v1", "record_schema": "veyra-evidence-record/v1",
        "records_file": "records.jsonl", "record_count": len(records),
        "records_sha256": hashlib.sha256(records_bytes).hexdigest(), "chain_head": head,
        "signing_key_id": key_id, "readme_sha256": hashlib.sha256(readme_bytes).hexdigest(),
        "source_ledger_schema_versions": ["1.2"],
        "source_ledger_hmac_verified_at_export": True, "exporter_version": "012.1",
        "exported_at_utc": signed_at,
        "detector_versions": [{"id": detector, "version": version} for detector, version in detectors],
        "privacy": {"raw_prompts_included": False, "raw_responses_included": False,
                    "prompt_response_hashes_included": False},
    }
    manifest_bytes = canonical_document(manifest)
    checkpoint = create_signed_checkpoint(
        record_count=len(records), chain_head=head,
        records_sha256=hashlib.sha256(records_bytes).hexdigest(),
        manifest_sha256=hashlib.sha256(manifest_bytes).hexdigest(),
        private_key=private_key, signed_at_utc=signed_at,
    )
    (path / "manifest.json").write_bytes(manifest_bytes)
    (path / "records.jsonl").write_bytes(records_bytes)
    (path / "checkpoint.json").write_bytes(canonical_document(checkpoint))
    (path / "public_key.pem").write_bytes(public_key_pem(public_key))
    (path / "README.md").write_bytes(readme_bytes)
    return checkpoint
