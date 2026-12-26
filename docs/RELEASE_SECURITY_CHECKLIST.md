# Release security checklist

VEYRA remains an experimental local inference-integrity monitor. These items are required for a responsible release review; a checked item is not a certification.

## Verified in this audit

- [x] Main application and judge demo bind only to loopback addresses by default.
- [x] Main application validates Host/origin, caps JSON bodies at 8,192 bytes, rejects transfer encoding, and applies browser security headers.
- [x] HTTP handling is capped at eight concurrent requests; incomplete request sockets time out, overload returns 503, and timed-out body reads return 408.
- [x] Artifact routes use in-memory IDs and an allowlist of filenames; evidence verification rejects unexpected bundle contents and symlinks.
- [x] Provider HTTP requires explicit approval and refuses redirects; credentials and response bodies are not copied into sanitized error messages.
- [x] Evidence export uses canonical records and Ed25519 signatures; offline verification compares against separately trusted key material and signed checkpoint values.
- [x] Ledger chain/anchor tampering, malformed bundles, signing identity mismatches, missing/reordered/truncated records, and blocked appends have regression coverage.
- [x] Experiment 010's local inference helper validates loopback/port/path and cannot follow redirects; new local regression tests pass.
- [x] Full unittest discovery, pytest application suite, security integration suite, resource-boundary regressions, and dependency consistency checks passed (final counts are recorded in `docs/SECURITY_TEST_RESULTS.md`).
- [x] Gitleaks scanned Git history and found no leaks.
- [x] Existing untracked Experiment 011 failure outputs, the untracked Bandit review, and `.venv-fresh-test` were preserved and not staged by this audit.

## Outstanding before public production use

- [ ] Run `pip-audit -r requirements.txt` and retain the result when the authorized vulnerability service is reachable. This audit's query was blocked by the sandbox proxy at `127.0.0.1:9`.
- [ ] Review and close or explicitly accept Bandit findings under the target deployment's tool policy; the current all-source scan reports 13 medium and 97 low findings, with file/line dispositions documented.
- [ ] Review Windows ACLs for any persistent `-DataDir` containing the ledger, HMAC key, and anchor. The Ed25519 demo signing key remains in process memory and is not stored there. POSIX mode bits alone are not a Windows ACL proof.
- [ ] Obtain trusted public keys and latest checkpoints through an independently authenticated channel; embedded bundle keys are not trust anchors.
- [ ] Add an explicit concurrency/resource policy before exposing any service beyond a single user's local workstation.
- [ ] Complete an independent security review/penetration test if deployment exposure or sensitive telemetry warrants it.
- [ ] Publish clear user guidance that signatures prove integrity under a trusted key, not model identity, provider truth, completeness, or intent.

For a new empty persistent directory, an operator can restrict inherited access to the current account plus Windows SYSTEM and Administrators, then inspect the result before starting the app. Do not apply this blindly to a directory containing unrelated files:

```powershell
$dataDir = Join-Path $env:LOCALAPPDATA 'VEYRA\data'
New-Item -ItemType Directory -Path $dataDir -Force | Out-Null
$account = (whoami).Trim()
icacls $dataDir /inheritance:r
icacls $dataDir /grant:r "${account}:(OI)(CI)F" "*S-1-5-18:(OI)(CI)F" "*S-1-5-32-544:(OI)(CI)F"
icacls $dataDir
.\start_veyra.ps1 -DataDir $dataDir
```

Confirm the `icacls` output contains only the intended account, SYSTEM, and Administrators before collecting persistent evidence. Stop if unexpected access entries remain or the commands fail. This procedure is operator guidance, not a measured ACL audit of this machine. An attempt to apply it to a newly created isolated temp directory inside the Codex sandbox returned `Access is denied`; the real persistent data directory was not modified, and Windows ACL behavior remains unverified here.

## Release claims to avoid

- Do not describe VEYRA as production-certified or as a definitive fraud detector.
- Do not claim behavioral observations prove the exact underlying model or provider substitution.
- Do not treat a valid signed bundle as proof that its source observations were truthful or complete.
- Do not claim current dependency vulnerability clearance until the blocked audit can complete.
