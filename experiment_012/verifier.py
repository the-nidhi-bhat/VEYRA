"""Standalone offline verifier for portable signed VEYRA evidence bundles."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from experiment_012.checkpoints import verify_checkpoint_file
from experiment_012.crypto_signing import (
    SignatureVerificationError, load_public_key, public_key_id, verify_checkpoint_signature,
)
from experiment_012.evidence_format import (
    EvidenceFormatError, EvidenceIntegrityError, HASH_RE, TIMESTAMP_RE,
    parse_canonical_document, parse_records,
)


BUNDLE_FILES = frozenset({"README.md", "checkpoint.json", "manifest.json", "public_key.pem", "records.jsonl"})
MANIFEST_FIELDS = frozenset({
    "bundle_schema", "record_schema", "records_file", "record_count", "records_sha256", "chain_head",
    "signing_key_id", "readme_sha256", "source_ledger_schema_versions", "source_ledger_hmac_verified_at_export",
    "exporter_version", "exported_at_utc", "detector_versions", "privacy",
})


class VerificationFailure(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def _manifest_validate(manifest):
    if not isinstance(manifest, dict) or set(manifest) != set(MANIFEST_FIELDS):
        raise VerificationFailure("MANIFEST_INVALID", "manifest fields invalid")
    if manifest["bundle_schema"] != "veyra-evidence-bundle/v1":
        raise VerificationFailure("UNSUPPORTED_SCHEMA", "bundle schema unsupported")
    if manifest["record_schema"] != "veyra-evidence-record/v1":
        raise VerificationFailure("UNSUPPORTED_SCHEMA", "record schema unsupported")
    if manifest["records_file"] != "records.jsonl":
        raise VerificationFailure("MANIFEST_INVALID", "manifest record filename invalid")
    count = manifest["record_count"]
    if isinstance(count, bool) or not isinstance(count, int) or count < 1:
        raise VerificationFailure("MANIFEST_INVALID", "manifest record count invalid")
    for field in ("records_sha256", "chain_head", "signing_key_id"):
        if not isinstance(manifest[field], str) or not HASH_RE.fullmatch(manifest[field]):
            raise VerificationFailure("MANIFEST_INVALID", f"manifest {field} invalid")
    if not isinstance(manifest["source_ledger_hmac_verified_at_export"], bool):
        raise VerificationFailure("MANIFEST_INVALID", "source ledger verification status invalid")
    if not _nonempty(manifest["exporter_version"]):
        raise VerificationFailure("MANIFEST_INVALID", "exporter version invalid")
    timestamp = manifest["exported_at_utc"]
    if not isinstance(timestamp, str) or not TIMESTAMP_RE.fullmatch(timestamp):
        raise VerificationFailure("MANIFEST_INVALID", "export timestamp invalid")
    try:
        datetime.fromisoformat(timestamp[:-1] + "+00:00")
    except ValueError as exc:
        raise VerificationFailure("MANIFEST_INVALID", "export timestamp invalid") from exc
    schemas = manifest["source_ledger_schema_versions"]
    if not isinstance(schemas, list) or any(not _nonempty(item) for item in schemas) or schemas != sorted(set(schemas)):
        raise VerificationFailure("MANIFEST_INVALID", "source schema versions invalid")
    detectors = manifest["detector_versions"]
    if not isinstance(detectors, list):
        raise VerificationFailure("MANIFEST_INVALID", "detector provenance invalid")
    detector_ids = []
    for item in detectors:
        if not isinstance(item, dict) or set(item) != {"id", "version"} or not _nonempty(item["id"]) or not _nonempty(item["version"]):
            raise VerificationFailure("MANIFEST_INVALID", "detector provenance invalid")
        detector_ids.append(item["id"])
    if detector_ids != sorted(set(detector_ids)):
        raise VerificationFailure("MANIFEST_INVALID", "detector provenance order invalid")
    privacy = manifest["privacy"]
    expected_privacy = {"raw_prompts_included": False, "raw_responses_included": False,
                        "prompt_response_hashes_included": False}
    if privacy != expected_privacy:
        raise VerificationFailure("PRIVACY_MANIFEST_INVALID", "bundle privacy manifest does not match policy")


def _nonempty(value):
    return isinstance(value, str) and bool(value) and len(value) <= 4096


def _read_regular(path, *, max_size=128 * 1024 * 1024):
    if path.is_symlink() or not path.is_file():
        raise VerificationFailure("BUNDLE_FILE_INVALID", "bundle contains a non-regular file")
    try:
        size = path.stat().st_size
        if size > max_size:
            raise VerificationFailure("BUNDLE_TOO_LARGE", "bundle file exceeds verifier size limit")
        return path.read_bytes()
    except OSError as exc:
        raise VerificationFailure("BUNDLE_IO_ERROR", "bundle file could not be read") from exc


def _load_bundle_public_key(data):
    try:
        key = serialization.load_pem_public_key(data)
    except Exception as exc:
        raise VerificationFailure("PUBLIC_KEY_INVALID", "bundle public key could not be parsed") from exc
    if not isinstance(key, Ed25519PublicKey):
        raise VerificationFailure("UNSUPPORTED_ALGORITHM", "bundle public key algorithm unsupported")
    return key


def verify_bundle(bundle_path, trusted_key_path, trusted_checkpoint_path=None):
    started = time.perf_counter()
    root = Path(bundle_path)
    if not root.is_dir() or root.is_symlink():
        raise VerificationFailure("BUNDLE_IO_ERROR", "bundle directory unavailable")
    try:
        names = {child.name for child in root.iterdir()}
    except OSError as exc:
        raise VerificationFailure("BUNDLE_IO_ERROR", "bundle directory could not be listed") from exc
    if names != set(BUNDLE_FILES):
        raise VerificationFailure("BUNDLE_FILE_SET_INVALID", "bundle file set is incomplete or contains unexpected files")

    try:
        manifest_bytes = _read_regular(root / "manifest.json")
        records_bytes = _read_regular(root / "records.jsonl")
        checkpoint_bytes = _read_regular(root / "checkpoint.json")
        bundle_public_bytes = _read_regular(root / "public_key.pem")
        readme_bytes = _read_regular(root / "README.md", max_size=1024 * 1024)
    except VerificationFailure:
        raise
    try:
        manifest = parse_canonical_document(manifest_bytes)
        checkpoint = parse_canonical_document(checkpoint_bytes)
        records = parse_records(records_bytes)
    except EvidenceIntegrityError as exc:
        raise VerificationFailure("CHAIN_INVALID", str(exc)) from exc
    except EvidenceFormatError as exc:
        message = str(exc)
        code = ("UNSUPPORTED_ALGORITHM" if "algorithm" in message else
                "UNSUPPORTED_SCHEMA" if "unsupported" in message else "BUNDLE_FORMAT_INVALID")
        raise VerificationFailure(code, message) from exc
    _manifest_validate(manifest)

    try:
        trusted_key = load_public_key(trusted_key_path)
    except Exception as exc:
        raise VerificationFailure("TRUSTED_KEY_INVALID", "trusted public key unavailable or unsupported") from exc
    bundle_key = _load_bundle_public_key(bundle_public_bytes)
    trusted_id = public_key_id(trusted_key)
    if public_key_id(bundle_key) != trusted_id or manifest["signing_key_id"] != trusted_id:
        raise VerificationFailure("UNTRUSTED_KEY", "bundle key does not match separately trusted key")
    try:
        checkpoint_payload = verify_checkpoint_signature(checkpoint, trusted_key)
    except SignatureVerificationError as exc:
        code = "UNSUPPORTED_ALGORITHM" if "unsupported" in str(exc) else "SIGNATURE_INVALID"
        raise VerificationFailure(code, str(exc)) from exc

    digest = hashlib.sha256(records_bytes).hexdigest()
    manifest_digest = hashlib.sha256(manifest_bytes).hexdigest()
    readme_digest = hashlib.sha256(readme_bytes).hexdigest()
    head = records[-1]["record_hash"]
    expected = {
        "record_count": len(records), "chain_head": head, "records_sha256": digest,
        "manifest_sha256": manifest_digest, "key_id": trusted_id,
    }
    if (manifest["record_count"] != len(records) or manifest["chain_head"] != head or
            manifest["records_sha256"] != digest or manifest["readme_sha256"] != readme_digest):
        raise VerificationFailure("MANIFEST_MISMATCH", "manifest does not match canonical evidence records")
    if any(checkpoint_payload.get(key) != value for key, value in expected.items()):
        raise VerificationFailure("CHECKPOINT_MISMATCH", "signed checkpoint does not match bundle contents")
    for record in records:
        if record["signature_metadata"]["key_id"] != trusted_id:
            raise VerificationFailure("UNTRUSTED_KEY", "record signature metadata does not match trusted key")
    if trusted_checkpoint_path is not None:
        try:
            _external_checkpoint, external = verify_checkpoint_file(trusted_checkpoint_path, trusted_key)
        except Exception as exc:
            raise VerificationFailure("TRUSTED_CHECKPOINT_INVALID", "independently trusted checkpoint invalid") from exc
        if any(external.get(key) != value for key, value in expected.items()):
            raise VerificationFailure("CHECKPOINT_MISMATCH", "bundle is not the independently trusted checkpoint state")
        freshness = "matched-independent-checkpoint"
    else:
        freshness = "not-independently-established"
    return {
        "verified": True,
        "freshness": freshness,
        "record_count": len(records),
        "chain_head": head,
        "signing_key_id": trusted_id,
        "signature_algorithm": "Ed25519",
        "source_ledger_hmac_verified_at_export": manifest["source_ledger_hmac_verified_at_export"],
        "verification_seconds": time.perf_counter() - started,
        "trust_note": "Verifies signed bundle integrity and trusted signer identity; does not prove provider truth, completeness, or misconduct.",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", required=True, type=Path)
    parser.add_argument("--trusted-key", required=True, type=Path)
    parser.add_argument("--checkpoint", type=Path,
                        help="separately obtained signed checkpoint; enables rollback/freshness comparison")
    args = parser.parse_args(argv)
    try:
        report = verify_bundle(args.bundle, args.trusted_key, args.checkpoint)
        print(json.dumps(report, sort_keys=True, indent=2))
        return 0
    except VerificationFailure as exc:
        print(json.dumps({"verified": False, "code": exc.code, "error": str(exc)}, sort_keys=True))
        return 3 if exc.code in {"UNTRUSTED_KEY", "CHECKPOINT_MISMATCH", "TRUSTED_CHECKPOINT_INVALID", "TRUSTED_KEY_INVALID"} else 2
    except Exception:
        print(json.dumps({"verified": False, "code": "VERIFIER_INTERNAL_ERROR", "error": "verification failed safely"}))
        return 4


if __name__ == "__main__":
    sys.exit(main())
