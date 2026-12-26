"""Canonical, versioned evidence records and hash-chain validation."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from datetime import datetime


SCHEMA_VERSION = "veyra-evidence-record/v1"
GENESIS_HASH = "0" * 64
HASH_RE = re.compile(r"^[0-9a-f]{64}$")
DECIMAL_RE = re.compile(r"^(?:0|[1-9][0-9]*)(?:\.[0-9]*[1-9])?$")
TIMESTAMP_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z$")
RECORD_FIELDS = frozenset({
    "schema_version", "record_id", "timestamp_utc", "provider_id", "claimed_model",
    "observed_provider_metadata", "probe_id", "detectors", "configuration_digest",
    "measurements", "alerts", "evidence_classification", "source_provenance",
    "previous_hash", "signature_metadata", "record_hash",
})
MEASUREMENT_FIELDS = frozenset({
    "total_latency_seconds", "time_to_first_token_seconds", "output_tokens",
    "throughput_tokens_per_second", "status_code", "concurrency",
})
ALERT_FIELDS = frozenset({"category", "rule_id", "severity", "reason"})
PROVENANCE_FIELDS = frozenset({
    "source", "source_ledger_schema_version", "source_hmac_verified_at_export", "exporter_version",
})
SIGNATURE_METADATA = {"algorithm": "Ed25519"}
CLASSIFICATIONS = frozenset({
    "change evidence detected", "no change evidence detected", "insufficient evidence", "unclassified",
})


class EvidenceFormatError(ValueError):
    """Malformed, ambiguous, unsupported, or noncanonical evidence input."""


class EvidenceIntegrityError(EvidenceFormatError):
    """Record hash or ordering does not match the canonical chain."""


def _validate_json_value(value, path="$", *, allow_float=False):
    if value is None or isinstance(value, bool):
        return
    if isinstance(value, int):
        return
    if isinstance(value, float):
        if not allow_float:
            raise EvidenceFormatError(f"floating-point JSON value forbidden at {path}")
        raise EvidenceFormatError(f"floating-point values are not supported at {path}")
    if isinstance(value, str):
        if unicodedata.normalize("NFC", value) != value:
            raise EvidenceFormatError(f"non-NFC string at {path}")
        if any(0xD800 <= ord(char) <= 0xDFFF for char in value):
            raise EvidenceFormatError(f"unpaired surrogate at {path}")
        return
    if isinstance(value, list):
        for index, item in enumerate(value):
            _validate_json_value(item, f"{path}[{index}]", allow_float=allow_float)
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise EvidenceFormatError(f"object key must be a string at {path}")
            _validate_json_value(key, f"{path}.<key>", allow_float=allow_float)
            _validate_json_value(item, f"{path}.{key}", allow_float=allow_float)
        return
    raise EvidenceFormatError(f"unsupported JSON value at {path}")


def canonical_bytes(value):
    """Serialize the allowed JSON subset deterministically, without a newline."""
    _validate_json_value(value)
    try:
        return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                          allow_nan=False).encode("utf-8", errors="strict")
    except (TypeError, ValueError, UnicodeEncodeError) as exc:
        raise EvidenceFormatError("value cannot be canonically serialized") from exc


def canonical_document(value):
    return canonical_bytes(value) + b"\n"


def _no_duplicate_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise EvidenceFormatError("duplicate JSON object key")
        result[key] = value
    return result


def _reject_float(_value):
    raise EvidenceFormatError("floating-point JSON value forbidden")


def _reject_constant(_value):
    raise EvidenceFormatError("non-finite JSON number forbidden")


def parse_canonical_document(data, *, one_line=True):
    if not isinstance(data, bytes) or not data.endswith(b"\n") or data.startswith(b"\xef\xbb\xbf") or b"\r" in data:
        raise EvidenceFormatError("document must be UTF-8 canonical JSON terminated by LF")
    if one_line and data.count(b"\n") != 1:
        raise EvidenceFormatError("document must contain exactly one JSON line")
    try:
        text = data[:-1].decode("utf-8", errors="strict") if one_line else data.decode("utf-8", errors="strict")
        value = json.loads(text, object_pairs_hook=_no_duplicate_pairs, parse_float=_reject_float,
                           parse_constant=_reject_constant)
    except EvidenceFormatError:
        raise
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as exc:
        raise EvidenceFormatError("malformed UTF-8 JSON document") from exc
    if canonical_document(value) != data:
        raise EvidenceFormatError("noncanonical JSON representation")
    return value


def sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


def record_hash(record):
    payload = {key: value for key, value in record.items() if key != "record_hash"}
    return sha256_hex(canonical_bytes(payload))


def _is_nonempty_string(value):
    return isinstance(value, str) and bool(value) and len(value) <= 4096


def _check_exact_keys(value, expected, label):
    if not isinstance(value, dict) or set(value) != set(expected):
        raise EvidenceFormatError(f"invalid {label} fields")


def _nullable_string(value, label):
    if value is not None and not _is_nonempty_string(value):
        raise EvidenceFormatError(f"invalid {label}")


def validate_record(record):
    _check_exact_keys(record, RECORD_FIELDS, "record")
    if record["schema_version"] != SCHEMA_VERSION:
        raise EvidenceFormatError("unsupported evidence schema version")
    for field in ("record_id", "provider_id", "claimed_model"):
        if not _is_nonempty_string(record[field]):
            raise EvidenceFormatError(f"invalid {field}")
    timestamp = record["timestamp_utc"]
    if not isinstance(timestamp, str) or not TIMESTAMP_RE.fullmatch(timestamp):
        raise EvidenceFormatError("invalid UTC timestamp representation")
    try:
        datetime.fromisoformat(timestamp[:-1] + "+00:00")
    except ValueError as exc:
        raise EvidenceFormatError("invalid UTC timestamp value") from exc
    if "." in timestamp and timestamp.split(".", 1)[1].endswith("Z"):
        fraction = timestamp.split(".", 1)[1][:-1]
        if fraction.endswith("0"):
            raise EvidenceFormatError("timestamp fractional seconds must omit trailing zeroes")
    _nullable_string(record["probe_id"], "probe_id")
    metadata = record["observed_provider_metadata"]
    if metadata is not None:
        _check_exact_keys(metadata, {"source", "model", "version"}, "observed metadata")
        if metadata["source"] != "provider_reported":
            raise EvidenceFormatError("observed metadata source must be provider_reported")
        _nullable_string(metadata["model"], "observed model")
        _nullable_string(metadata["version"], "observed version")
    config_digest = record["configuration_digest"]
    if config_digest is not None and (not isinstance(config_digest, str) or not HASH_RE.fullmatch(config_digest)):
        raise EvidenceFormatError("invalid configuration digest")
    detectors = record["detectors"]
    if not isinstance(detectors, list):
        raise EvidenceFormatError("detectors must be an array")
    ids = []
    for detector in detectors:
        _check_exact_keys(detector, {"id", "version"}, "detector")
        if not _is_nonempty_string(detector["id"]) or not _is_nonempty_string(detector["version"]):
            raise EvidenceFormatError("invalid detector identity")
        ids.append(detector["id"])
    if ids != sorted(set(ids)):
        raise EvidenceFormatError("detectors must be sorted and have unique ids")
    _check_exact_keys(record["measurements"], MEASUREMENT_FIELDS, "measurements")
    measurements = record["measurements"]
    for field in ("total_latency_seconds", "time_to_first_token_seconds", "throughput_tokens_per_second"):
        value = measurements[field]
        if value is not None and (not isinstance(value, str) or not DECIMAL_RE.fullmatch(value)):
            raise EvidenceFormatError(f"invalid canonical decimal measurement: {field}")
    for field in ("output_tokens", "status_code", "concurrency"):
        value = measurements[field]
        if value is not None and (isinstance(value, bool) or not isinstance(value, int) or value < 0):
            raise EvidenceFormatError(f"invalid integer measurement: {field}")
    if measurements["status_code"] is not None and not 100 <= measurements["status_code"] <= 599:
        raise EvidenceFormatError("invalid HTTP status code")
    if measurements["concurrency"] is not None and measurements["concurrency"] < 1:
        raise EvidenceFormatError("concurrency must be positive")
    if not isinstance(record["alerts"], list):
        raise EvidenceFormatError("alerts must be an array")
    for alert in record["alerts"]:
        _check_exact_keys(alert, ALERT_FIELDS, "alert")
        for field in ALERT_FIELDS:
            if not _is_nonempty_string(alert[field]):
                raise EvidenceFormatError(f"invalid alert {field}")
    if not isinstance(record["evidence_classification"], str) or record["evidence_classification"] not in CLASSIFICATIONS:
        raise EvidenceFormatError("unsupported evidence classification")
    _check_exact_keys(record["source_provenance"], PROVENANCE_FIELDS, "source provenance")
    provenance = record["source_provenance"]
    if not _is_nonempty_string(provenance["source"]) or not _is_nonempty_string(provenance["exporter_version"]):
        raise EvidenceFormatError("invalid source provenance")
    _nullable_string(provenance["source_ledger_schema_version"], "source ledger schema version")
    if not isinstance(provenance["source_hmac_verified_at_export"], bool):
        raise EvidenceFormatError("source HMAC verification status must be boolean")
    if not isinstance(record["previous_hash"], str) or not HASH_RE.fullmatch(record["previous_hash"]):
        raise EvidenceFormatError("invalid previous record hash")
    _check_exact_keys(record["signature_metadata"], {"algorithm", "key_id"}, "signature metadata")
    if record["signature_metadata"]["algorithm"] != "Ed25519":
        raise EvidenceFormatError("unsupported signature algorithm")
    key_id = record["signature_metadata"]["key_id"]
    if not isinstance(key_id, str) or not HASH_RE.fullmatch(key_id):
        raise EvidenceFormatError("invalid signature key id")
    if not isinstance(record["record_hash"], str) or not HASH_RE.fullmatch(record["record_hash"]):
        raise EvidenceFormatError("invalid record hash")
    return True


def validate_chain(records):
    if not isinstance(records, list) or not records:
        raise EvidenceFormatError("evidence bundle must contain at least one record")
    previous = GENESIS_HASH
    seen_ids = set()
    for index, record in enumerate(records):
        try:
            validate_record(record)
        except EvidenceFormatError as exc:
            raise EvidenceFormatError(f"record {index}: {exc}") from exc
        if record["record_id"] in seen_ids:
            raise EvidenceFormatError(f"duplicate record id at record {index}")
        seen_ids.add(record["record_id"])
        if record["previous_hash"] != previous:
            raise EvidenceIntegrityError(f"chain discontinuity at record {index}")
        expected = record_hash(record)
        if record["record_hash"] != expected:
            raise EvidenceIntegrityError(f"record hash mismatch at record {index}")
        previous = expected
    return previous


def encode_records(records):
    validate_chain(records)
    return b"".join(canonical_bytes(record) + b"\n" for record in records)


def parse_records(data):
    if not isinstance(data, bytes) or not data or not data.endswith(b"\n") or b"\r" in data:
        raise EvidenceFormatError("records must be nonempty canonical JSONL terminated by LF")
    lines = data.split(b"\n")[:-1]
    if any(not line for line in lines):
        raise EvidenceFormatError("blank record line")
    records = [parse_canonical_document(line + b"\n") for line in lines]
    validate_chain(records)
    return records
