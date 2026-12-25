import unittest

from experiment_012.evidence_format import (
    EvidenceFormatError, EvidenceIntegrityError, GENESIS_HASH, canonical_bytes,
    encode_records, parse_canonical_document, parse_records, record_hash, validate_chain,
)


def sample_record(record_id="rec-1", previous=GENESIS_HASH, latency="0.25"):
    record = {
        "schema_version": "veyra-evidence-record/v1",
        "record_id": record_id,
        "timestamp_utc": "2026-12-25T12:34:56Z",
        "provider_id": "local-test",
        "claimed_model": "model-a",
        "observed_provider_metadata": {"source": "provider_reported", "model": "model-a", "version": "1"},
        "probe_id": "quality-1",
        "detectors": [{"id": "latency", "version": "1.0"}],
        "configuration_digest": "a" * 64,
        "measurements": {"total_latency_seconds": latency, "time_to_first_token_seconds": "0.1",
                         "output_tokens": 10, "throughput_tokens_per_second": "40",
                         "status_code": 200, "concurrency": 1},
        "alerts": [],
        "evidence_classification": "no change evidence detected",
        "source_provenance": {"source": "test-fixture", "source_ledger_schema_version": "1.2",
                              "source_hmac_verified_at_export": True, "exporter_version": "012.1"},
        "previous_hash": previous,
        "signature_metadata": {"algorithm": "Ed25519", "key_id": "b" * 64},
    }
    record["record_hash"] = record_hash(record)
    return record


class Experiment012CanonicalFormatTests(unittest.TestCase):
    def test_canonical_json_is_sorted_compact_and_round_trips(self):
        encoded = canonical_bytes({"z": 1, "a": "é"})
        self.assertEqual(encoded, '{"a":"é","z":1}'.encode("utf-8"))
        self.assertEqual(parse_canonical_document(encoded + b"\n"), {"a": "é", "z": 1})

    def test_duplicate_keys_float_noncanonical_newline_and_unicode_rejected(self):
        for data in (b'{"a":1,"a":2}\n', b'{"a": 1}\n', b'{"a":1.0}\n',
                     b'{"a":1}\r\n', '{"a":"e\u0301"}\n'.encode("utf-8")):
            with self.subTest(data=data), self.assertRaises(EvidenceFormatError):
                parse_canonical_document(data)

    def test_canonical_record_chain_round_trips_and_detects_edit(self):
        first = sample_record()
        second = sample_record("rec-2", first["record_hash"], "0.5")
        content = encode_records([first, second])
        self.assertEqual(parse_records(content), [first, second])
        changed = dict(first)
        changed["measurements"] = dict(first["measurements"], total_latency_seconds="0.26")
        with self.assertRaises(EvidenceIntegrityError):
            validate_chain([changed, second])

    def test_reordering_deletion_duplicate_ids_and_unsupported_versions_fail(self):
        first = sample_record()
        second = sample_record("rec-2", first["record_hash"])
        third = sample_record("rec-3", second["record_hash"])
        for rows, error in (([second, first], EvidenceIntegrityError),
                            ([first, third], EvidenceIntegrityError),
                            ([first, dict(first)], EvidenceFormatError)):
            with self.subTest(rows=len(rows)), self.assertRaises(error):
                validate_chain(rows)
        unsupported = dict(first, schema_version="veyra-evidence-record/v99")
        unsupported["record_hash"] = record_hash(unsupported)
        with self.assertRaises(EvidenceFormatError):
            validate_chain([unsupported])


if __name__ == "__main__":
    unittest.main()
