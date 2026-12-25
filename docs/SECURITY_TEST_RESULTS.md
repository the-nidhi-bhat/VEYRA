# Security verification results

**Run date:** 2026-12-26
**Environment:** Existing `.venv-fresh-test` (Python 3.11, Windows); this pre-existing untracked environment was used in place and not modified intentionally.

## Executed checks

| Check | Command | Result |
|---|---|---|
| Focused HTTP-boundary regressions | `python -m unittest tests.test_experiment_010_http_boundary -v` | PASS: 5 tests. Local POST/health, URL rejection, redirect refusal, invalid ports. |
| Full unittest discovery | `python -m unittest discover -s tests -v` | PASS: 131 tests in 129.476 seconds. |
| Pytest application suite | `python -m pytest -q tests/test_veyra_app.py` | PASS: 7 tests in 19.20 seconds. |
| Security integration suite | `python integration_test.py` | PASS: 9 tests in 9.516 seconds. Includes clean ledger, bad HMAC, payload tamper, middle deletion, reorder, replacement, truncation, reopen, and refusal to append after tamper. |
| Bytecode compilation | `python -m py_compile experiment_010/run_experiment.py tests/test_experiment_010_http_boundary.py` | PASS against the final source. |
| Dependency consistency | `python -m pip check` | PASS: no broken requirements. |
| Bandit, all tracked first-party Python plus new security test | `bandit -q -f json -o <temporary-report> <77 tracked .py files> tests/test_experiment_010_http_boundary.py` | PASS as a completed scan; findings remain. 11,964 lines, 78 source/test files, 0 skipped, 0 high. Medium and low findings are listed below. Bandit exits 1 because findings remain. |
| Gitleaks full Git history | `gitleaks git --redact --report-format json --report-path <temporary-report> --no-banner --timeout 120 .` | PASS: 52 commits / about 181.15 MB scanned, no leaks. Report stayed in the OS temp directory. |
| Dependency vulnerability service | `pip-audit -r requirements.txt --no-deps --disable-pip --timeout 12` | BLOCKED: PyPI advisory lookup failed through configured proxy `127.0.0.1:9` with connection refused. No vulnerability-free claim. |

## Bandit detail

The full scan covers tracked `.py` files from `git ls-files` plus the new untracked regression test. It excludes `.venv-fresh-test`, generated outputs, caches, and third-party code. The earlier baseline's 4,748 LOC did not cover the root-level application and full test tree.

Fresh scan result: **78 files**, **0 skipped**, **0 high**, **13 medium**, **89 low**. Total source lines: **11,964**. The findings comprise:

- Medium: 9 B310 local/fixture/test URL calls, 1 B104 intentional non-loopback negative test, 3 B314 test-only parsing of local pitch XML.
- Low: 5 B311 reproducible noncryptographic PRNG uses; 7 B404 subprocess imports; 14 B603 fixed-argv subprocess calls; 10 B105 fixtures/probe strings/ephemeral test passphrases; 7 B607 Git executable found on developer PATH; 2 B405 ElementTree imports; 44 B101 pytest assertions.

The B310 findings in `experiment_010/run_experiment.py` were eliminated by the scoped local HTTP transport hardening. The remaining scanner findings are not hidden with suppressions. Their context and residual assumptions are described in `SECURITY_AUDIT.md`.

## Adversarial coverage

The passing existing suites exercised signed evidence and tamper handling, incorrect trusted keys, checkpoint corruption/mismatch, malformed or incomplete bundles, missing/reordered/truncated/duplicated records, rejected append after tampering, API origin and payload bounds, artifact-path allowlisting, and hidden simulator truth separation. The five added tests exercise malformed/non-loopback inference destinations and no-redirect behavior. The standalone verifier is invoked separately by existing tests and does not require the dashboard.

## Blocked or not established

- A fresh dependency vulnerability result is not established because the advisory service was unreachable. The previously reported `pip-audit` success is historical, not this run's result.
- No production-grade false-positive rate, exact-model identity, provider intent, or fraud determination is established by these software/security tests.
- No live public provider was contacted. No external endpoint or paid API was used.
