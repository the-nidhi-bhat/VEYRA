# VEYRA final release verification

**Run date:** 2026-12-26

**Branch:** `feature/final-release`

**Verdict:** **CONDITIONAL PASS** — local release gates passed; merging to `main` and creating the proposed release tag remain subject to explicit approval.

VEYRA remains an experimental local inference-integrity monitor. This verification is not a security certification and does not establish exact model identity or provider misconduct.

## Acceptance matrix

| Gate | Result | Evidence |
|---|---|---|
| Remote branch identity | PASS | Local and remote `feature/final-release` both matched `1e6374df6d35f7f5883249e2a8333cb690a08935`; the subsequent clean-checkout test fix was committed and pushed, with remote SHA verified as `0774c4cbb37d4c56dfeba3091d0a953cac114c30`. |
| Clean dependency install | PASS | Committed source was extracted to a new OS-temp directory. A new Python 3.11 venv installed `requirements-test.txt` with `--no-cache-dir`: cryptography 51.0.1, pytest 9.1.1, and dependencies. `setup.ps1 -SkipTests` also created its own fresh `.venv` and installed the pinned runtime dependency. |
| Dependency availability diagnosis | PASS | With authorized network access, `pip index versions cryptography` listed 51.0.1 and pip downloaded the `cp311-abi3-win_amd64` wheel. The prior “no versions available” result came from the restricted sandbox package path, not package unavailability or Python compatibility. No pin was changed. |
| Fresh-checkout tests | PASS | Pytest: 139 passed, 2 skipped, 22 subtests passed in 84.66 seconds. The two skips are preservation checks for private ledger/key/anchor files intentionally absent from a clean source tree. The 005B historical-result preservation test passed. Security integration: 9 passed. |
| Dependency consistency and advisories | PASS | `pip check`: no broken requirements. `pip-audit -r requirements.txt --timeout 20`: no known vulnerabilities found. |
| Windows persistent-data ACL | PASS | The documented `%LOCALAPPDATA%\VEYRA\data` path did not exist. It was created empty and both parent and data directory received explicit Full Control for only the current user, SYSTEM, and Administrators, with inherited ACLs disabled. The app-generated ledger, HMAC key, anchor, and lock file inherited those same principals. No existing key or ledger was present or modified. The Ed25519 demo signing key remains in process memory. |
| Application and monitoring smoke test | PASS | Fresh setup and `start_veyra.ps1 -Port 8878 -DataDir ...` ran on loopback. Page, CSS, JS, and status returned HTTP 200; external calls were disabled and ledger verification was true. The fixed normal quality probe passed; the same probe in `degraded_quality` failed as expected. |
| Demo, signed export, and tamper checks | PASS | Seeded metadata-substitution demo withheld truth until reveal. Signed export exposed no private key. Independent `verify_evidence.py` exited 0, returned `verified: true`, matched the independent checkpoint, and verified two records. The altered copy was rejected as `CHAIN_INVALID`; the original remained verified. |
| Static/security findings | PASS WITH DOCUMENTED RESIDUALS | Full Bandit scan completed outside the restricted sandbox: 78 tracked Python files, 12,128 lines, 0 skipped, 0 high, 13 medium, 97 low. All medium findings have dispositions in `SECURITY_AUDIT.md`; exit 1 reflects remaining findings. Final Gitleaks scan reported no leaks. |
| Historical/local artifact preservation | PASS | All eight untracked Experiment 011 failure outputs, `bandit-review.json`, and `.venv-fresh-test` remain preserved and unstaged. Existing source-workspace private evidence was not modified. |
| Publication | PASS | The clean-checkout test fix and verification documentation were pushed normally to `feature/final-release`; local and remote branch SHAs matched. No force push, merge, or tag was used. |

## Fresh installation and live rehearsal

The isolated source archive was created at `1e6374df6d35f7f5883249e2a8333cb690a08935`. The only later source change before testing was the focused, pushed `tests/test_preservation.py` fix at `0774c4cbb37d4c56dfeba3091d0a953cac114c30`; that exact file was copied into the isolated snapshot before the full pytest run. Runtime and dependency files were unchanged. The new venv installed declared runtime and test dependencies with no pip cache. The actual PowerShell setup script was also run with Python 3.11 on `PATH`; its new `.venv` installed cryptography 51.0.1 and passed `pip check`.

The launched application used the newly ACL-protected persistent data directory and made no external inference calls. It served the dashboard and static assets, recorded normal and degraded-quality observations, ran the seeded demo with truth separation, created and locally verified a signed export, and rejected a tampered copy. The standalone offline verifier independently accepted the original two-record bundle.

## Release boundary

The feature branch is verified and published. Package, app response, and README metadata are prepared for proposed version `1.0.0`. VEYRA has not been merged into `main`, and `v1.0.0` has not been tagged or published; those actions require explicit approval. No public-provider benchmark or production false-positive estimate is established.

## Pull-request content review

- The reviewed diff contains 143 paths, about 3.02 million inserted lines, and 199 deletions. The main line-count source is preserved Experiment 013 synthetic session output: the primary JSON plus four historical attempt JSONs, each about 22 MB and containing 1,320 sessions. Their SHA-256 values differ. Attempts 001 and 002 have differing session rows; 003 and 004 have the same session rows as the primary output but differ in other fields. These are retained benchmark snapshots, not machine telemetry, cache, or accidental application logs. The benchmark files identify the data as synthetic; they were not deleted or rewritten.
- The separately tracked Experiment 011 failure outputs in the working directory remain untracked and were not included in the PR. No keys, private ledgers, anchors, environment files, model weights, runtimes, or ZIP archives are in the changed-path set. Gitleaks found no secrets.
- The three-slide deck is an intended submission artifact. It contains no notes, comments, or personal author metadata, and its Experiment 013 figures match the preserved benchmark. It still contains team-member, institution, and contact placeholders; it was not edited.
- No project `LICENSE` or `NOTICE` file exists. The declared third-party dependencies are pinned in `requirements.txt` and `requirements-test.txt`; no third-party source is vendored. The project license remains an owner decision.
- GitHub reports PR #1 open and mergeable, with no review decision and zero status checks. `main` has no branch-protection configuration. Do not merge until a human review and explicit owner approval.
