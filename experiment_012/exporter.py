"""Sanitize verified VEYRA HMAC-ledger records into a signed portable bundle."""

from __future__ import annotations

import hashlib
import math
import os
import re
import tempfile
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

from evidence_ledger import EvidenceLedger
from experiment_012.checkpoints import create_signed_checkpoint, utc_now, write_checkpoint_copy
from experiment_012.crypto_signing import public_key_id, public_key_pem
from experiment_012.evidence_format import (
    GENESIS_HASH, SCHEMA_VERSION, canonical_document, canonical_bytes, record_hash, validate_chain,
)


EXPORTER_VERSION = "014.1"
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class ExportFailure(ValueError):
    """Source ledger or output bundle failed a safety check."""


def _sanitize(value, limit=512):
    if not isinstance(value, str):
        return None
    cleaned = _CONTROL_RE.sub("", value).strip()
    return cleaned[:limit] if cleaned else None


def _decimal(value, field):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ExportFailure(f"source {field} measurement has invalid type")
    if isinstance(value, float) and not math.isfinite(value):
        raise ExportFailure(f"source {field} measurement is non-finite")
    try:
        number = Decimal(str(value))
    except InvalidOperation as exc:
        raise ExportFailure(f"source {field} measurement is invalid") from exc
    if not number.is_finite() or number < 0:
        raise ExportFailure(f"source {field} measurement is invalid")
    if number == 0:
        return "0"
    text = format(number.normalize(), "f")
    if len(text) > 128:
        raise ExportFailure(f"source {field} measurement exceeds size limit")
    return text


def _integer(value, field, *, minimum=0, maximum=None):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum or (maximum is not None and value > maximum):
        raise ExportFailure(f"source {field} measurement has invalid type or range")
    return value


def _timestamp(value):
    if not isinstance(value, str):
        raise ExportFailure("source timestamp is invalid")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ExportFailure("source timestamp is invalid") from exc
    if parsed.tzinfo is None or parsed.utcoffset() != timezone.utc.utcoffset(parsed):
        raise ExportFailure("source timestamp must include UTC offset")
    result = parsed.astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")
    if "." in result:
        result = result.replace("Z", "").rstrip("0").rstrip(".") + "Z"
    return result


def _source_details(record):
    details = record.get("details")
    if isinstance(details, dict):
        for source_key in ("experiment_014", "experiment_013", "experiment_011"):
            source = details.get(source_key)
            if isinstance(source, dict):
                return source
    return {}


def _e011_observation(details):
    event = details.get("event")
    return event if isinstance(event, dict) else {}


def _detectors(details):
    versions = details.get("detector_versions")
    if not isinstance(versions, dict):
        summary = details.get("session_summary")
        versions = summary.get("detector_versions") if isinstance(summary, dict) else None
    if not isinstance(versions, dict):
        return []
    result = []
    for detector_id, version in versions.items():
        if isinstance(detector_id, str) and isinstance(version, str) and detector_id and version:
            result.append({"id": detector_id, "version": version})
    return sorted(result, key=lambda item: item["id"])


def _alerts(details):
    rows = details.get("alerts")
    if not isinstance(rows, list):
        return []
    output = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        category = _sanitize(row.get("category"))
        rule_id = _sanitize(row.get("rule_id"))
        severity = _sanitize(row.get("severity"))
        reason = _sanitize(row.get("message") or row.get("reason"))
        if all((category, rule_id, severity, reason)):
            output.append({"category": category, "rule_id": rule_id, "severity": severity, "reason": reason})
    return output


def _classification(details):
    summary = details.get("session_summary")
    evidence = summary.get("model_change_evidence") if isinstance(summary, dict) else None
    value = evidence.get("status") if isinstance(evidence, dict) else None
    allowed = {"change evidence detected", "no change evidence detected", "insufficient evidence"}
    return value if value in allowed else "unclassified"


def _make_record(source_record, key_id, previous_hash):
    details = _source_details(source_record)
    event = _e011_observation(details)
    observed_model = _sanitize(event.get("observed_model"))
    observed_version = _sanitize(event.get("observed_version"))
    observed_metadata = None
    if observed_model is not None or observed_version is not None:
        observed_metadata = {"source": "provider_reported", "model": observed_model, "version": observed_version}
    config_id = _sanitize(event.get("config_id"))
    config_digest = hashlib.sha256(canonical_bytes({"configuration_id": config_id})).hexdigest() if config_id else None
    latency = event.get("total_latency_sec", source_record.get("latency_sec"))
    ttfb = event.get("first_token_latency_sec")
    tokens = event.get("output_tokens")
    throughput = event.get("throughput_tps")
    status = event.get("status_code")
    concurrency = event.get("concurrency")
    model = _sanitize(source_record.get("claimed_model"))
    provider = _sanitize(source_record.get("provider"))
    record_id = _sanitize(source_record.get("observation_id"), limit=4096)
    if not all((record_id, provider, model)):
        raise ExportFailure("source ledger record lacks required identity fields")
    timestamp = _timestamp(source_record.get("timestamp_utc"))
    probe_id = _sanitize(event.get("task_id"))
    classification = _classification(details)
    record = {
        "schema_version": SCHEMA_VERSION,
        "record_id": record_id,
        "timestamp_utc": timestamp,
        "provider_id": provider,
        "claimed_model": model,
        "observed_provider_metadata": observed_metadata,
        "probe_id": probe_id,
        "detectors": _detectors(details),
        "configuration_digest": config_digest,
        "measurements": {
            "total_latency_seconds": _decimal(latency, "total latency"),
            "time_to_first_token_seconds": _decimal(ttfb, "time to first token"),
            "output_tokens": _integer(tokens, "output token count"),
            "throughput_tokens_per_second": _decimal(throughput, "throughput"),
            "status_code": _integer(status, "status code", maximum=599) if status is None else _integer(status, "status code", minimum=100, maximum=599),
            "concurrency": _integer(concurrency, "concurrency", minimum=1),
        },
        "alerts": _alerts(details),
        "evidence_classification": classification,
        "source_provenance": {
            "source": "veyra-local-evidence-ledger",
            "source_ledger_schema_version": _sanitize(source_record.get("schema_version")),
            "source_hmac_verified_at_export": True,
            "exporter_version": EXPORTER_VERSION,
        },
        "previous_hash": previous_hash,
        "signature_metadata": {"algorithm": "Ed25519", "key_id": key_id},
    }
    record["record_hash"] = record_hash(record)
    return record


def sanitize_records(source_records, key_id):
    if not isinstance(source_records, list) or not source_records:
        raise ExportFailure("source ledger contains no evidence records")
    output = []
    previous = GENESIS_HASH
    for source_record in source_records:
        if not isinstance(source_record, dict):
            raise ExportFailure("source ledger contains malformed record")
        item = _make_record(source_record, key_id, previous)
        output.append(item)
        previous = item["record_hash"]
    try:
        validate_chain(output)
    except Exception as exc:
        raise ExportFailure("sanitized evidence chain failed validation") from exc
    return output


def _bundle_readme():
    return ("# VEYRA signed evidence bundle\n\n"
            "This bundle contains sanitized evidence, a signed checkpoint, and a public verification key. "
            "The embedded key is not a trust anchor. Obtain the trusted public key and the latest checkpoint "
            "through a separately authenticated channel, then run:\n\n"
            "```powershell\n"
            "python verify_evidence.py --bundle .\\evidence-bundle --trusted-key .\\trusted-public.pem --checkpoint .\\latest-checkpoint.json\n"
            "```\n\n"
            "Without an independently held checkpoint, rollback and truncation are not guaranteed detectable. "
            "Signature verification establishes integrity under the trusted key, not provider truth or misconduct.\n").encode("utf-8")


def export_ledger(ledger_path, private_key, bundle_path, *, checkpoint_copy_path=None,
                  ledger_key_path=None, ledger_anchor_path=None):
    """Export a verified existing HMAC ledger without modifying it."""
    bundle_path = Path(bundle_path)
    if bundle_path.exists():
        raise ExportFailure("refusing to overwrite an existing evidence bundle")
    if checkpoint_copy_path is not None:
        checkpoint_copy_path = Path(checkpoint_copy_path)
        if checkpoint_copy_path.exists():
            raise ExportFailure("refusing to overwrite an existing trusted checkpoint copy")
        if bundle_path.resolve() == checkpoint_copy_path.resolve() or bundle_path.resolve() in checkpoint_copy_path.resolve().parents:
            raise ExportFailure("checkpoint copy must be stored outside the evidence bundle")
    try:
        ledger = EvidenceLedger(ledger_path, key_path=ledger_key_path, anchor_path=ledger_anchor_path, create=False)
        valid, _, _errors = ledger.verify_chain()
        if not valid:
            raise ExportFailure("source HMAC ledger failed verification; export stopped without repair")
        source_records = ledger._read()
    except ExportFailure:
        raise
    except Exception as exc:
        raise ExportFailure("source ledger unavailable or malformed") from exc

    signer_id = public_key_id(private_key.public_key())
    records = sanitize_records(source_records, signer_id)
    records_bytes = b"".join(canonical_bytes(record) + b"\n" for record in records)
    head = records[-1]["record_hash"]
    readme_bytes = _bundle_readme()
    source_versions = sorted({str(record.get("schema_version")) for record in source_records})
    detector_versions = sorted({(detector["id"], detector["version"]) for record in records for detector in record["detectors"]})
    manifest = {
        "bundle_schema": "veyra-evidence-bundle/v1",
        "record_schema": SCHEMA_VERSION,
        "records_file": "records.jsonl",
        "record_count": len(records),
        "records_sha256": hashlib.sha256(records_bytes).hexdigest(),
        "chain_head": head,
        "signing_key_id": signer_id,
        "readme_sha256": hashlib.sha256(readme_bytes).hexdigest(),
        "source_ledger_schema_versions": source_versions,
        "source_ledger_hmac_verified_at_export": True,
        "exporter_version": EXPORTER_VERSION,
        "exported_at_utc": utc_now(),
        "detector_versions": [{"id": detector, "version": version} for detector, version in detector_versions],
        "privacy": {"raw_prompts_included": False, "raw_responses_included": False,
                    "prompt_response_hashes_included": False},
    }
    manifest_bytes = canonical_document(manifest)
    checkpoint = create_signed_checkpoint(
        record_count=len(records), chain_head=head,
        records_sha256=manifest["records_sha256"],
        manifest_sha256=hashlib.sha256(manifest_bytes).hexdigest(),
        private_key=private_key,
    )
    files = {
        "README.md": readme_bytes,
        "records.jsonl": records_bytes,
        "manifest.json": manifest_bytes,
        "checkpoint.json": canonical_document(checkpoint),
        "public_key.pem": public_key_pem(private_key.public_key()),
    }
    try:
        bundle_path.parent.mkdir(parents=True, exist_ok=True)
        if bundle_path.exists():
            raise ExportFailure("refusing to overwrite an existing evidence bundle")
        with tempfile.TemporaryDirectory(prefix=".veyra-e012-", dir=bundle_path.parent) as staging_dir:
            staging = Path(staging_dir)
            for name, content in files.items():
                (staging / name).write_bytes(content)
            staging.rename(bundle_path)
    except ExportFailure:
        raise
    except Exception as exc:
        raise ExportFailure("bundle export could not be completed") from exc
    if checkpoint_copy_path is not None:
        write_checkpoint_copy(checkpoint, checkpoint_copy_path)
    return {"bundle_path": str(bundle_path), "record_count": len(records), "chain_head": head,
            "signing_key_id": signer_id, "checkpoint_copy_path": str(checkpoint_copy_path) if checkpoint_copy_path else None}
