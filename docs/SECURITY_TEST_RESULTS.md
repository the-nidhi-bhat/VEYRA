# Security and fresh-install verification results

**Run date:** 2026-12-26

## Test environments

- Existing Windows Python 3.11 environment: `.venv-fresh-test`, pre-existing and not modified intentionally.
- Isolated source snapshot: clean OS-temp archive plus the exact committed `tests/test_preservation.py` change from `0774c4c`; a new Python 3.11 venv was created. No existing environment or pip cache was used for dependency installation.
- Persistent evidence smoke directory: `%LOCALAPPDATA%\VEYRA\data`, confirmed absent before creation. The app generated a new local HMAC key, ledger, and anchor there under a restrictive DACL. No prior key or ledger was modified.

## Executed checks

| Check | Command or method | Result |
|---|---|---|
| Focused HTTP-boundary regressions | `python -m unittest tests.test_experiment_010_http_boundary -v` | PASS: 5 tests. Local POST/health, URL rejection, redirect refusal, invalid ports. |
| HTTP resource regressions | `python -m pytest -q tests/test_veyra_app.py -k "capacity or incomplete_timed or invalid_resource"` | PASS: 3 tests. Overload 503, incomplete-body 408, invalid limit rejection. |
| Existing-environment unittest discovery | `python -m unittest discover -s tests -v` | PASS: 131 tests. |
| Existing-environment pytest suite | `python -m pytest -q` | PASS: 150 tests and 22 subtests. This suite overlaps unittest coverage; counts are not additive. |
| Preservation checks with existing local evidence | `python -m pytest -q tests/test_preservation.py` | PASS: 3 tests; the private ledger, key, anchor, and 005B snapshots were present and verified read-only. |
| Fresh-isolated pytest suite | New venv: `python -m pytest -q <isolated-source>\tests` | PASS: 139 passed, 2 skipped, 22 subtests passed in 84.66 seconds. The two skips are checks for private local ledger/key/anchor files intentionally absent from clean source. The historical 005B checksum test passed. |
| Fresh-isolated security integration | New venv: `python <isolated-source>\integration_test.py` | PASS: 9 tests in 5.486 seconds. Covers clean ledger, bad HMAC, payload tamper, deletion, reorder, replacement, truncation, reopen, and append refusal after tampering. |
| Fresh dependency install | `pip install --no-cache-dir -r requirements-test.txt` in a new Python 3.11 venv | PASS: cryptography 51.0.1, pytest 9.1.1, and transitive dependencies installed. Index listed the pinned version and served a `cp311-abi3-win_amd64` wheel. No downgrade or dependency change. |
| Project setup script | `setup.ps1 -SkipTests` in the isolated source with Python 3.11 selected and pip cache disabled | PASS: created its own `.venv` and installed cryptography 51.0.1. |
| Dependency consistency | `python -m pip check` in both isolated venvs | PASS: no broken requirements. |
| Dependency advisory scan | `pip-audit -r requirements.txt --timeout 20` | PASS: no known vulnerabilities found. Advisory access succeeded with authorized network access. |
| Live fresh-install application | `start_veyra.ps1 -Port 8878 -DataDir %LOCALAPPDATA%\VEYRA\data` | PASS: `/`, CSS, JS, status all HTTP 200; external calls disabled; ledger verified. Normal quality probe passed and degraded-quality probe failed as expected. |
| Demo and evidence export | HTTP smoke against the isolated app | PASS: seeded demo withheld truth until reveal; signed export locally verified; private signing key was not exported. |
| Independent offline verifier | `verify_evidence.py --bundle ... --trusted-key ... --checkpoint ...` | PASS: exit 0, `verified: true`, `matched-independent-checkpoint`, two records. |
| Tamper rejection | App tamper-copy endpoint followed by original verification | PASS: altered copy rejected with `CHAIN_INVALID`; original remained verified. |
| Windows ACL | `icacls` on newly created parent/data path and generated files | PASS: only current user, SYSTEM, and Administrators have Full Control; file/directory entries inherit from the protected data directory. |
| PowerShell/JavaScript syntax | Parser checks and `node --check static/app.js` | PASS: 0 PowerShell parser errors; JavaScript syntax valid. |
| Gitleaks | Final full-history scan and staged-content checks | PASS: no leaks detected. The final full history scan covered about 181.19 MB. |
| Bandit | Full first-party Python scan | Last completed full scan: 78 files, 12,117 lines, 0 high, 13 medium, 97 low. All medium findings are dispositioned in `SECURITY_AUDIT.md`. A repeat scan after the test-only preservation change did not complete within several minutes and was stopped; it yielded no updated totals. Production runtime code was unchanged. |

## Dependency failure diagnosis

An earlier unprivileged sandbox attempt reported no available `cryptography==51.0.1` versions because its configured package path was blocked. With authorized package access, `pip index versions cryptography` listed 51.0.1, pip downloaded its compatible CPython 3.11 Windows wheel, and both a dedicated fresh venv and the repository setup script installed it successfully. The failure was network-path related; the pin is available and compatible. No dependency version was changed.

## Security findings and scope

The 13 medium Bandit findings are local HTTP calls in a controlled timeout fixture/tests, one intentional negative bind test, and test-only parsing of local pitch XML. The 97 low findings are documented by class and callsite in `SECURITY_AUDIT.md`; no findings were suppressed. Bandit exits nonzero while these findings remain.

The ACL was applied only after confirming the documented `%LOCALAPPDATA%\VEYRA` path did not exist. The new parent and data directory were explicitly limited to the current account, Windows SYSTEM, and Administrators. The app's Ed25519 demo signing key is in memory; the persistent HMAC key, ledger, anchor, and lock file inherited the restricted ACL. Existing source-workspace evidence was untouched.

No live public provider was called. These checks do not establish production false-positive rates, exact model identity, provider intent, or fraud. The repository remains an experimental monitor, not a security-certified product.
