import tempfile
import unittest
from pathlib import Path

from experiment_012.checkpoints import write_checkpoint_copy
from experiment_012.crypto_signing import generate_keypair, load_private_key, load_public_key, public_key_id
from experiment_012.verifier import VerificationFailure, verify_bundle
from tests.e012_fixtures import fixture_chain, write_fixture_bundle


class Experiment012VerifierTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.private_path, self.public_path = self.root / "signer.pem", self.root / "trusted.pem"
        generate_keypair(self.private_path, self.public_path, "long verifier passphrase")
        self.private = load_private_key(self.private_path, "long verifier passphrase")
        self.public = load_public_key(self.public_path)
        self.bundle = self.root / "bundle"
        self.checkpoint = write_fixture_bundle(
            self.bundle, self.private, self.public, fixture_chain(public_key_id(self.public)),
        )
        self.external = write_checkpoint_copy(self.checkpoint, self.root / "trusted-checkpoint.json")

    def tearDown(self):
        self.temp.cleanup()

    def test_valid_bundle_works_with_or_without_independent_checkpoint(self):
        valid = verify_bundle(self.bundle, self.public_path, self.external)
        self.assertTrue(valid["verified"])
        self.assertEqual(valid["freshness"], "matched-independent-checkpoint")
        self.assertEqual(valid["record_count"], 3)
        offline = verify_bundle(self.bundle, self.public_path)
        self.assertEqual(offline["freshness"], "not-independently-established")

    def test_record_edit_is_rejected(self):
        records_path = self.bundle / "records.jsonl"
        records_path.write_bytes(records_path.read_bytes().replace(b"fixture-provider", b"attacker-provider", 1))
        with self.assertRaises(VerificationFailure) as caught:
            verify_bundle(self.bundle, self.public_path, self.external)
        self.assertIn(caught.exception.code, {"CHAIN_INVALID", "MANIFEST_MISMATCH"})

    def test_untrusted_key_is_rejected(self):
        other_private, other_public = self.root / "other-private.pem", self.root / "other-public.pem"
        generate_keypair(other_private, other_public, "different long passphrase")
        with self.assertRaises(VerificationFailure) as caught:
            verify_bundle(self.bundle, other_public, self.external)
        self.assertEqual(caught.exception.code, "UNTRUSTED_KEY")


if __name__ == "__main__":
    unittest.main()
