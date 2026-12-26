# Experiment 012 limitations

- Signatures establish that the holder of a trusted private key signed this bundle state. They do not prove observations are truthful, alerts correct, records complete, or providers fraudulent.
- The local HMAC ledger is only checked at export time. Its earlier history is not retroactively signed or independently attested.
- A compromised signing key can sign fabricated evidence. A separately held prior checkpoint can reject a different head, but compromise time and attribution are not established.
- Rollback/truncation detection requires a verifier-held newer checkpoint. Without it, an older internally valid signed bundle can pass. A checkpoint bundled with untrusted records does not establish freshness.
- Deleting every bundle and checkpoint copy is not detectable unless an independent party knows they should exist. Cryptography does not provide availability.
- The signed timestamp is from the exporter’s local clock. No trusted timestamping authority is used. A Git commit is not claimed as a universal timestamp.
- Provider-returned model metadata can be false. A metadata mismatch is evidence of a reported discrepancy, not proof the underlying model changed.
- Keys are encrypted at rest by the library’s PKCS#8 serializer, but Windows ACLs, endpoint malware, process memory, passphrase strength, and backup custody remain operational responsibilities. No HSM, hardware-backed key, revocation service, or secure timestamp exists.
- Tests and resource measurements use temporary local simulator evidence. They do not establish broad real-world tamper-detection probabilities or production-grade security.
