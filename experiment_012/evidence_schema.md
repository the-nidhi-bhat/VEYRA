# Experiment 012 canonical evidence schema

## Version and encoding

Schema identifier: `veyra-evidence-record/v1`. Records are UTF-8 JSON Lines, one JSON object followed by exactly one LF byte (`0A`) per record; CRLF, blank lines, BOM, invalid UTF-8, and trailing bytes are rejected. Object keys are serialized lexicographically by Unicode code point, with no insignificant whitespace, `ensure_ascii=false`, and no NaN or infinity. Duplicate object keys are rejected during parsing. Strings must be Unicode NFC and contain no unpaired surrogate. JSON floating-point values are forbidden; measurements that originate as floats are rendered as canonical decimal strings by the exporter. Integers are base-10 JSON integers without leading zeroes. A verifier reserializes each parsed object and requires byte-for-byte equality with the input line.

## Record fields

Every record has exactly these top-level fields:

- `schema_version`: exact string `veyra-evidence-record/v1`.
- `record_id`: nonempty stable string, unique within a bundle.
- `timestamp_utc`: UTC RFC 3339 string ending in `Z`, seconds required, fractional seconds omitted when zero and otherwise 1–6 digits.
- `provider_id`, `claimed_model`: provider and requested model labels observed by VEYRA.
- `observed_provider_metadata`: object or null; all values are explicitly marked as provider-reported.
- `probe_id`: string or null.
- `detectors`: array of `{id, version}` objects, sorted by `id`, with no duplicate detector IDs.
- `configuration_digest`: lowercase SHA-256 hex digest of canonical configuration provenance, or null when unavailable.
- `measurements`: allow-listed fields only: total latency and time-to-first-token as decimal strings in seconds, output token count as an integer or null, throughput as a decimal string in tokens/second or null, HTTP status as an integer or null, and concurrency as an integer or null.
- `alerts`: array of allow-listed `{category, rule_id, severity, reason}` objects in source order. Reason text is sanitized and does not contain prompt or response content.
- `evidence_classification`: one of the documented Experiment 011 categories or `unclassified`; it describes the monitor output, not an identity conclusion.
- `source_provenance`: versioned statement that this record was exported from the existing ledger and whether the exporter verified that ledger at export time.
- `previous_hash`: 64 lowercase hex characters; the first record uses 64 zeroes.
- `signature_metadata`: `{algorithm: "Ed25519", key_id: <lowercase SHA-256 of DER SubjectPublicKeyInfo>}`.
- `record_hash`: lowercase SHA-256 of the canonical bytes of this object with `record_hash` omitted.

Unsupported schema versions, extra/missing fields, invalid value types, duplicate record IDs, noncanonical encodings, and invalid chain order are errors. The hash chain covers the entire canonical record including signature metadata. Records are not individually signed: a signed checkpoint authenticates the chain head and bundle manifest.

## Portable bundle manifest and checkpoint

A portable bundle contains exactly `README.md`, `manifest.json`, `records.jsonl`, `checkpoint.json`, and `public_key.pem`. `manifest.json` is canonical JSON with fields `bundle_schema` (`veyra-evidence-bundle/v1`), `record_schema`, `records_file`, `record_count`, `records_sha256`, `chain_head`, `signing_key_id`, `readme_sha256`, `source_ledger_schema_versions`, `source_ledger_hmac_verified_at_export`, `exporter_version`, `exported_at_utc`, sorted `detector_versions`, and the fixed privacy object declaring that raw prompts, raw responses, and their hashes are absent. The human README is included in the manifest digest so its instructions cannot be silently edited while retaining a successful verification.

`checkpoint.json` is canonical JSON `{payload, signature}`. The payload fields are `schema_version` (`veyra-signed-checkpoint/v1`), positive `record_count`, `chain_head`, `records_sha256`, `manifest_sha256`, `key_id`, and `signed_at_utc`. The signature object contains exactly `algorithm` (`Ed25519`), `key_id`, and canonical standard Base64 `value_base64`. The signature covers canonical payload bytes without a newline. The checkpoint’s local clock value is not a trusted timestamp. A separately stored copy of the signed checkpoint is an independent freshness reference only when the verifier obtains it through a separately trusted channel.

## Privacy

Raw prompts, responses, prompt hashes, response hashes, HMAC secrets, local paths, and private ledger details are excluded. Prompt/response hashes can reveal low-entropy content through guessing and are therefore omitted. Sanitized alerts and measurements can still disclose provider usage patterns; bundle owners must review and protect exports before sharing.
