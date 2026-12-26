from __future__ import annotations

import multiprocessing
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from evidence_ledger import EvidenceLedger


def _append_from_process(path: str, worker_id: int, count: int) -> None:
    ledger = EvidenceLedger(path)
    for index in range(count):
        ledger.create_record(
            observation_id=f"process-{worker_id}-{index}",
            provider="local-test",
            claimed_model="fixture",
            source="test",
        )


class Experiment014LedgerConcurrencyTests(unittest.TestCase):
    def test_threaded_writes_and_verification_are_serialized(self):
        with tempfile.TemporaryDirectory() as temp:
            ledger = EvidenceLedger(Path(temp) / "ledger.jsonl")

            def append(index):
                return ledger.create_record(
                    observation_id=f"thread-{index}", provider="local-test", source="test"
                )["observation_id"]

            with ThreadPoolExecutor(max_workers=8) as executor:
                ids = list(executor.map(append, range(40)))
            snapshot = ledger.read_verified_snapshot()
            self.assertEqual(len(snapshot), 40)
            self.assertEqual(len(set(ids)), 40)
            self.assertTrue(ledger.verify_chain()[0])

    def test_multiple_processes_do_not_lose_ledger_appends(self):
        with tempfile.TemporaryDirectory() as temp:
            path = str(Path(temp) / "ledger.jsonl")
            EvidenceLedger(path)
            context = multiprocessing.get_context("spawn")
            processes = [context.Process(target=_append_from_process, args=(path, worker, 4))
                         for worker in range(3)]
            for process in processes:
                process.start()
            for process in processes:
                process.join(30)
            for process in processes:
                if process.is_alive():
                    process.terminate()
                    process.join()
                self.assertEqual(process.exitcode, 0)
            ledger = EvidenceLedger(path, create=False)
            rows = ledger.read_verified_snapshot()
            self.assertEqual(len(rows), 12)
            self.assertEqual(len({row["observation_id"] for row in rows}), 12)
            self.assertTrue(ledger.verify_chain()[0])


if __name__ == "__main__":
    unittest.main()
