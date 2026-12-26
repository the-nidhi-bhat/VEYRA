"""Signed checkpoint construction and independently stored checkpoint copies."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path

from experiment_012.crypto_signing import CHECKPOINT_SCHEMA, public_key_id, sign_checkpoint, verify_checkpoint_signature
from experiment_012.evidence_format import canonical_document, parse_canonical_document


def utc_now():
    value = datetime.now(timezone.utc).isoformat(timespec="microseconds")
    value = value.replace("+00:00", "Z")
    if "." in value:
        value = value.replace("Z", "").rstrip("0").rstrip(".") + "Z"
    return value


def create_signed_checkpoint(*, record_count, chain_head, records_sha256, manifest_sha256, private_key,
                             signed_at_utc=None):
    payload = {
        "schema_version": CHECKPOINT_SCHEMA,
        "record_count": record_count,
        "chain_head": chain_head,
        "records_sha256": records_sha256,
        "manifest_sha256": manifest_sha256,
        "key_id": public_key_id(private_key.public_key()),
        "signed_at_utc": signed_at_utc or utc_now(),
    }
    return sign_checkpoint(payload, private_key)


def write_checkpoint_copy(checkpoint, destination):
    """Write a signed public checkpoint without replacing an existing trust file."""
    path = Path(destination)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = canonical_document(checkpoint)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    try:
        descriptor = os.open(str(path), flags, 0o600)
    except FileExistsError as exc:
        raise FileExistsError("refusing to overwrite an existing checkpoint copy") from exc
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
    except Exception:
        try:
            path.unlink()
        except OSError:
            pass
        raise
    return path


def read_checkpoint(path):
    try:
        return parse_canonical_document(Path(path).read_bytes())
    except OSError as exc:
        raise ValueError("checkpoint file unavailable") from exc


def verify_checkpoint_file(path, public_key):
    checkpoint = read_checkpoint(path)
    payload = verify_checkpoint_signature(checkpoint, public_key)
    return checkpoint, payload
