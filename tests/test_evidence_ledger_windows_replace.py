import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from evidence_ledger import EvidenceLedger


class EvidenceLedgerWindowsReplaceTests(unittest.TestCase):
    def test_transient_windows_share_violation_is_retried(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "atomic.dat"
            target.write_bytes(b"old")
            real_replace = os.replace
            calls = []

            def fail_once(source, destination):
                calls.append(1)
                if len(calls) == 1:
                    error = PermissionError("simulated transient Windows sharing violation")
                    error.winerror = 32
                    raise error
                return real_replace(source, destination)

            with patch("evidence_ledger.os.replace", side_effect=fail_once):
                EvidenceLedger._atomic_write(target, b"new")
            self.assertEqual(target.read_bytes(), b"new")
            self.assertEqual(len(calls), 2)

    def test_non_windows_or_unrelated_permission_error_is_not_retried(self):
        if os.name != "nt":
            self.skipTest("Windows-specific permission behavior")
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "atomic.dat"
            target.write_bytes(b"old")
            calls = []

            def fail_other(source, destination):
                calls.append(1)
                error = PermissionError("unrelated permission error")
                error.winerror = 123
                raise error

            with patch("evidence_ledger.os.replace", side_effect=fail_other):
                with self.assertRaises(PermissionError):
                    EvidenceLedger._atomic_write(target, b"new")
            self.assertEqual(len(calls), 1)
            self.assertEqual(target.read_bytes(), b"old")


if __name__ == "__main__":
    unittest.main()
