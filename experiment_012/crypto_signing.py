"""Ed25519 key handling and detached signed-checkpoint primitives."""

from __future__ import annotations

import base64
import hashlib
import os
from datetime import datetime
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

from experiment_012.evidence_format import EvidenceFormatError, HASH_RE, TIMESTAMP_RE, canonical_bytes


CHECKPOINT_SCHEMA = "veyra-signed-checkpoint/v1"
CHECKPOINT_FIELDS = frozenset({
    "schema_version", "record_count", "chain_head", "records_sha256", "manifest_sha256",
    "key_id", "signed_at_utc",
})


class SigningError(ValueError):
    """Signing key or checkpoint could not be safely handled."""


class SignatureVerificationError(ValueError):
    """Checkpoint signature does not verify under the supplied public key."""


def _validate_checkpoint_payload(payload):
    if not isinstance(payload, dict) or set(payload) != set(CHECKPOINT_FIELDS):
        raise SigningError("invalid checkpoint payload fields")
    if payload.get("schema_version") != CHECKPOINT_SCHEMA:
        raise SigningError("unsupported checkpoint schema")
    count = payload.get("record_count")
    if isinstance(count, bool) or not isinstance(count, int) or count < 1:
        raise SigningError("invalid checkpoint record count")
    for field in ("chain_head", "records_sha256", "manifest_sha256", "key_id"):
        value = payload.get(field)
        if not isinstance(value, str) or not HASH_RE.fullmatch(value):
            raise SigningError(f"invalid checkpoint {field}")
    timestamp = payload.get("signed_at_utc")
    if not isinstance(timestamp, str) or not TIMESTAMP_RE.fullmatch(timestamp):
        raise SigningError("invalid checkpoint UTC timestamp")
    try:
        datetime.fromisoformat(timestamp[:-1] + "+00:00")
    except ValueError as exc:
        raise SigningError("invalid checkpoint UTC timestamp") from exc


def public_key_id(public_key):
    if not isinstance(public_key, Ed25519PublicKey):
        raise SigningError("unsupported public-key type")
    der = public_key.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    return hashlib.sha256(der).hexdigest()


def _write_new_file(path, content):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    try:
        descriptor = os.open(str(path), flags, 0o600)
    except FileExistsError as exc:
        raise SigningError(f"refusing to overwrite existing key file: {path.name}") from exc
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        try:
            os.chmod(path, 0o600)
        except OSError:
            # Windows ACLs, not POSIX mode bits, are authoritative there.
            pass
    except Exception:
        try:
            path.unlink()
        except OSError:
            pass
        raise


def generate_keypair(private_path, public_path, passphrase):
    private_path, public_path = Path(private_path), Path(public_path)
    if private_path.resolve() == public_path.resolve():
        raise SigningError("private and public key paths must differ")
    if private_path.exists() or public_path.exists():
        raise SigningError("refusing to overwrite an existing key file")
    if not isinstance(passphrase, (str, bytes)) or not passphrase:
        raise SigningError("a nonempty passphrase is required for signing-key encryption")
    secret = passphrase.encode("utf-8") if isinstance(passphrase, str) else passphrase
    if len(secret) < 12:
        raise SigningError("signing-key passphrase must contain at least 12 bytes")
    private_key = Ed25519PrivateKey.generate()
    private_bytes = private_key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
        serialization.BestAvailableEncryption(secret),
    )
    public_bytes = private_key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    _write_new_file(private_path, private_bytes)
    try:
        _write_new_file(public_path, public_bytes)
    except Exception:
        try:
            private_path.unlink()
        except OSError:
            pass
        raise
    return public_key_id(private_key.public_key())


def load_private_key(path, passphrase):
    secret = passphrase.encode("utf-8") if isinstance(passphrase, str) else passphrase
    if not isinstance(secret, bytes) or not secret:
        raise SigningError("a passphrase is required to load the signing key")
    try:
        key = serialization.load_pem_private_key(Path(path).read_bytes(), password=secret)
    except Exception as exc:
        raise SigningError("could not load signing key; check file and passphrase") from exc
    if not isinstance(key, Ed25519PrivateKey):
        raise SigningError("unsupported private-key algorithm")
    return key


def load_public_key(path):
    try:
        key = serialization.load_pem_public_key(Path(path).read_bytes())
    except Exception as exc:
        raise SigningError("could not load public verification key") from exc
    if not isinstance(key, Ed25519PublicKey):
        raise SigningError("unsupported public-key algorithm")
    return key


def public_key_pem(public_key):
    if not isinstance(public_key, Ed25519PublicKey):
        raise SigningError("unsupported public-key type")
    return public_key.public_bytes(serialization.Encoding.PEM,
                                   serialization.PublicFormat.SubjectPublicKeyInfo)


def sign_checkpoint(payload, private_key):
    if not isinstance(private_key, Ed25519PrivateKey):
        raise SigningError("unsupported private-key algorithm")
    _validate_checkpoint_payload(payload)
    key_id = public_key_id(private_key.public_key())
    if payload.get("schema_version") != CHECKPOINT_SCHEMA or payload.get("key_id") != key_id:
        raise SigningError("checkpoint schema or signing key id mismatch")
    try:
        signature = private_key.sign(canonical_bytes(payload))
    except (EvidenceFormatError, ValueError) as exc:
        raise SigningError("checkpoint payload cannot be signed") from exc
    return {
        "payload": payload,
        "signature": {"algorithm": "Ed25519", "key_id": key_id,
                      "value_base64": base64.b64encode(signature).decode("ascii")},
    }


def verify_checkpoint_signature(checkpoint, public_key):
    if not isinstance(public_key, Ed25519PublicKey):
        raise SignatureVerificationError("unsupported trusted public-key algorithm")
    if not isinstance(checkpoint, dict) or set(checkpoint) != {"payload", "signature"}:
        raise SignatureVerificationError("invalid signed checkpoint structure")
    payload, signature = checkpoint["payload"], checkpoint["signature"]
    try:
        _validate_checkpoint_payload(payload)
    except SigningError as exc:
        raise SignatureVerificationError(str(exc)) from exc
    if not isinstance(signature, dict) or set(signature) != {"algorithm", "key_id", "value_base64"}:
        raise SignatureVerificationError("invalid checkpoint signature metadata")
    trusted_id = public_key_id(public_key)
    if signature.get("algorithm") != "Ed25519":
        raise SignatureVerificationError("unsupported signature algorithm")
    if signature.get("key_id") != trusted_id or payload.get("key_id") != trusted_id:
        raise SignatureVerificationError("checkpoint does not match trusted key")
    encoded = signature.get("value_base64")
    if not isinstance(encoded, str):
        raise SignatureVerificationError("malformed checkpoint signature")
    try:
        raw = base64.b64decode(encoded, validate=True)
        if base64.b64encode(raw).decode("ascii") != encoded:
            raise ValueError("noncanonical base64")
        public_key.verify(raw, canonical_bytes(payload))
    except (ValueError, InvalidSignature, EvidenceFormatError) as exc:
        raise SignatureVerificationError("checkpoint signature invalid") from exc
    return payload
