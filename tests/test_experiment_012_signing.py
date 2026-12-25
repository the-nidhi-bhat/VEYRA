import tempfile
import unittest
from pathlib import Path

from experiment_012.crypto_signing import (
    CHECKPOINT_SCHEMA, SignatureVerificationError, SigningError, generate_keypair,
    load_private_key, load_public_key, public_key_id, sign_checkpoint,
    verify_checkpoint_signature,
)


class Experiment012SigningTests(unittest.TestCase):
    def test_encrypted_keypair_and_public_only_checkpoint_verification(self):
        with tempfile.TemporaryDirectory() as temp:
            private_path = Path(temp) / "signer.pem"
            public_path = Path(temp) / "verifier.pem"
            identifier = generate_keypair(private_path, public_path, "long demo passphrase")
            private = load_private_key(private_path, "long demo passphrase")
            public = load_public_key(public_path)
            self.assertEqual(identifier, public_key_id(public))
            payload = {"schema_version": CHECKPOINT_SCHEMA, "record_count": 1,
                       "chain_head": "a" * 64, "records_sha256": "b" * 64,
                       "manifest_sha256": "c" * 64, "key_id": identifier,
                       "signed_at_utc": "2026-12-25T12:00:00Z"}
            signed = sign_checkpoint(payload, private)
            self.assertEqual(verify_checkpoint_signature(signed, public), payload)
            with self.assertRaises(SigningError):
                load_private_key(private_path, "wrong passphrase")

    def test_checkpoint_edit_replacement_and_unsupported_algorithm_fail(self):
        with tempfile.TemporaryDirectory() as temp:
            private_path, public_path = Path(temp) / "private.pem", Path(temp) / "public.pem"
            generate_keypair(private_path, public_path, "long demo passphrase")
            key, public = load_private_key(private_path, "long demo passphrase"), load_public_key(public_path)
            identifier = public_key_id(public)
            payload = {"schema_version": CHECKPOINT_SCHEMA, "record_count": 1,
                       "chain_head": "a" * 64, "records_sha256": "b" * 64,
                       "manifest_sha256": "c" * 64, "key_id": identifier,
                       "signed_at_utc": "2026-12-25T12:00:00Z"}
            signed = sign_checkpoint(payload, key)
            changed = {"payload": dict(signed["payload"], record_count=2), "signature": signed["signature"]}
            with self.assertRaises(SignatureVerificationError):
                verify_checkpoint_signature(changed, public)
            unsupported = {"payload": signed["payload"],
                           "signature": dict(signed["signature"], algorithm="RSA-PSS")}
            with self.assertRaises(SignatureVerificationError):
                verify_checkpoint_signature(unsupported, public)
            other_private_path, other_public_path = Path(temp) / "other-private.pem", Path(temp) / "other-public.pem"
            generate_keypair(other_private_path, other_public_path, "another long passphrase")
            with self.assertRaises(SignatureVerificationError):
                verify_checkpoint_signature(signed, load_public_key(other_public_path))

    def test_key_generation_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as temp:
            private_path, public_path = Path(temp) / "private.pem", Path(temp) / "public.pem"
            generate_keypair(private_path, public_path, "long demo passphrase")
            before = private_path.read_bytes()
            with self.assertRaises(SigningError):
                generate_keypair(private_path, public_path, "another long passphrase")
            self.assertEqual(private_path.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
