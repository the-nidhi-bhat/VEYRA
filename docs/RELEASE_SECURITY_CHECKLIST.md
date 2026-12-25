# Release security checklist

VEYRA remains an experimental local inference-integrity monitor. These items are required for a responsible release review; a checked item is not a certification.

## Verified in this audit

- [x] Main application and judge demo bind only to loopback addresses by default.
- [x] Main application validates Host/origin, bounds JSON requests, rejects transfer encoding, and applies browser security headers.
- [x] Artifact routes use in-memory IDs and an allowlist of filenames; evidence verification rejects unexpected bundle contents and symlinks.
- [x] Provider HTTP requires explicit approval and refuses redirects; credentials and response bodies are not copied into sanitized error messages.
- [x] Evidence export uses canonical records and Ed25519 signatures; offline verification compares against separately trusted key material and signed checkpoint values.
- [x] Ledger chain/anchor tampering, malformed bundles, signing identity mismatches, missing/reordered/truncated records, and blocked appends have regression coverage.
- [x] Experiment 010's local inference helper validates loopback/port/path and cannot follow redirects; new local regression tests pass.
- [x] Full unittest discovery (131), pytest app suite (7), security integration suite (9), and dependency consistency checks passed.
- [x] Gitleaks scanned Git history and found no leaks.
- [x] Existing untracked Experiment 011 failure outputs, the untracked Bandit review, and `.venv-fresh-test` were preserved and not staged by this audit.

## Outstanding before public production use

- [ ] Run `pip-audit -r requirements.txt` and retain the result when the authorized vulnerability service is reachable. This audit's query was blocked by the sandbox proxy at `127.0.0.1:9`.
- [ ] Review and close or explicitly accept Bandit findings under the target deployment's tool policy; the current all-source scan reports 13 medium and 89 low findings, with relevant test/fixture context documented.
- [ ] Define account isolation and Windows ACLs for ledger, HMAC key, signing key, and checkpoint directories. POSIX mode bits alone are not a Windows ACL proof.
- [ ] Obtain trusted public keys and latest checkpoints through an independently authenticated channel; embedded bundle keys are not trust anchors.
- [ ] Add an explicit concurrency/resource policy before exposing any service beyond a single user's local workstation.
- [ ] Complete an independent security review/penetration test if deployment exposure or sensitive telemetry warrants it.
- [ ] Publish clear user guidance that signatures prove integrity under a trusted key, not model identity, provider truth, completeness, or intent.

## Release claims to avoid

- Do not describe VEYRA as production-certified or as a definitive fraud detector.
- Do not claim behavioral observations prove the exact underlying model or provider substitution.
- Do not treat a valid signed bundle as proof that its source observations were truthful or complete.
- Do not claim current dependency vulnerability clearance until the blocked audit can complete.
