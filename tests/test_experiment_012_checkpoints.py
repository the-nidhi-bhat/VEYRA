import tempfile
import unittest
from pathlib import Path

from experiment_012.checkpoints import create_signed_checkpoint, verify_checkpoint_file, write_checkpoint_copy
from experiment_012.crypto_signing import (
    SignatureVerificationError, generate_keypair, load_private_key, load_public_key, public_key_id,
)


class Experiment012CheckpointTests(unittest.TestCase):
    def test_signed_checkpoint_is_independently_readable_and_cannot_be_overwritten(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            private_path, public_path = root / "private.pem", root / "public.pem"
            generate_keypair(private_path, public_path, "long checkpoint passphrase")
            private, public = load_private_key(private_path, "long checkpoint passphrase"), load_public_key(public_path)
            checkpoint = create_signed_checkpoint(record_count=3, chain_head="a" * 64,
                                                   records_sha256="b" * 64, manifest_sha256="c" * 64,
                                                   private_key=private, signed_at_utc="2026-12-25T12:00:00Z")
            copy_path = write_checkpoint_copy(checkpoint, root / "trust" / "latest.json")
            loaded, payload = verify_checkpoint_file(copy_path, public)
            self.assertEqual(loaded, checkpoint)
            self.assertEqual(payload["record_count"], 3)
            self.assertEqual(payload["key_id"], public_key_id(public))
            with self.assertRaises(FileExistsError):
                write_checkpoint_copy(checkpoint, copy_path)

    def test_checkpoint_copy_rejects_corruption_and_wrong_trusted_key(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            keys = []
            for suffix in ("a", "b"):
                private_path, public_path = root / f"{suffix}-private.pem", root / f"{suffix}-public.pem"
                generate_keypair(private_path, public_path, "long checkpoint passphrase")
                keys.append((load_private_key(private_path, "long checkpoint passphrase"), load_public_key(public_path)))
            checkpoint = create_signed_checkpoint(record_count=1, chain_head="a" * 64,
                                                   records_sha256="b" * 64, manifest_sha256="c" * 64,
                                                   private_key=keys[0][0], signed_at_utc="2026-12-25T12:00:00Z")
            path = write_checkpoint_copy(checkpoint, root / "checkpoint.json")
            with self.assertRaises(SignatureVerificationError):
                verify_checkpoint_file(path, keys[1][1])
            path.write_bytes(path.read_bytes().replace(b'"record_count":1', b'"record_count":2'))
            with self.assertRaises(SignatureVerificationError):
                verify_checkpoint_file(path, keys[0][1])


if __name__ == "__main__":
    unittest.main()
