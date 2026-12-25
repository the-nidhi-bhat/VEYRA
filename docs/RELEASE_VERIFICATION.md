# VEYRA final release verification

**Run date:** 2026-12-26

**Branch under review:** `feature/final-release`

**Verdict:** **BLOCKED**

This record distinguishes checks completed in the current local environment from release gates that could not be verified. VEYRA remains an experimental local inference-integrity monitor; this is not a security certification.

## Acceptance matrix

| Gate | Result | Evidence or blocker |
|---|---|---|
| Security-audit history and author identity | PASS | Security-audit commits are ancestors of this branch. Configured author is Nidhi `<the.nidhi.bhat@gmail.com>`. |
| Application resource limits | PASS | Eight concurrent handlers; overload receives 503; incomplete request body receives 408; body limit remains 8,192 bytes. Three focused regressions passed. Socket timeout does not cancel a provider call already executing. |
| Automated suites | PASS | 131 unittest tests; 150 pytest tests plus 22 subtests; 9 security integration tests. Full details are in `SECURITY_TEST_RESULTS.md`. |
| Local startup and static dashboard | PASS | PowerShell launcher served `/`, CSS, JavaScript, and `/api/status` successfully on loopback. Status reported external provider disabled and verified ledger. |
| Normal and degraded quality demo | PASS | The fixed photosynthesis probe produced an evaluated passing result in normal mode and an evaluated failing result with `QUALITY_FACTUAL_INCORRECT` in degraded mode. |
| Signed export and independent offline verification | PASS | Exported bundle, public key, and checkpoint; standalone verifier exited 0 with `verified: true`, matched independent checkpoint, and two records. HMAC key was not exposed. |
| Tamper rejection and hidden-truth flow | PASS | A disposable altered evidence copy was rejected as `CHAIN_INVALID`; original export remained valid. Demo response omitted ground truth until the designated reveal. |
| Scientific claims | PASS WITH LIMITS | `docs/EVALUATION.md` reports source-separated observed results, sample counts, and limitations. No external provider was contacted; experiments do not prove exact model identity or provider misconduct. |
| Bandit dispositions | PASS WITH ACCEPTED FINDINGS | 0 high, 13 medium, 97 low across 78 Python files. Findings remain visible and are dispositioned in `SECURITY_AUDIT.md`; Bandit exits nonzero because findings remain. |
| Gitleaks final-history scan | PASS | Final scan covered 58 commits and about 181.19 MB; zero leaks detected. The report was written under the OS temp directory. |
| Dependency vulnerability audit | BLOCKED | `pip-audit` advisory lookup failed through the configured proxy at `127.0.0.1:9`. No current vulnerability-free claim is made. |
| Fresh isolated installation | BLOCKED | Git clone into a unique OS temp directory failed because bundled `sh.exe` could not create a signal pipe (`Win32 error 5`). A committed-source archive was then extracted to a unique OS temp directory and a new Python 3.11 venv was created. `pip install --no-cache-dir --retries 0 --timeout 5 -r requirements.txt` failed: no versions were available for pinned `cryptography==51.0.1`. No clean install or smoke-test success is claimed. |
| Persistent Windows data-directory ACL | UNVERIFIED | An ACL restriction attempt against a newly created isolated sandbox temp directory returned `Access is denied`. The actual persistent user data directory was not touched. Operator procedure is in `RELEASE_SECURITY_CHECKLIST.md`. |
| GitHub publication | BLOCKED | GitHub access through the sandbox proxy failed with connection refused to `127.0.0.1:9`. No proxy or authentication controls were changed. |

## Live rehearsal scope

The launcher was run on port 8877 with an isolated temporary `-DataDir`. Observed HTTP 200 responses covered the page, CSS, JavaScript, status, normal quality check, degraded quality check, signed evidence export, and evidence verification. The exported two-record bundle passed the independent CLI verifier. A copied/tampered record failed verification, and the untampered source remained valid. The deterministic judge demo concealed scenario truth in its initial result and revealed it only when requested. The rehearsal did not contact an external model provider.

## Historical and local artifacts

The eight pre-existing untracked Experiment 011 failure outputs were preserved and not staged. `bandit-review.json` and `.venv-fresh-test` were also preserved and excluded. No historical experiment result was regenerated or rewritten. Model weights, runtime caches, local evidence, and private material remain excluded by ignore rules or explicit staging review.

## Required recovery before release acceptance

1. In an authenticated normal Windows PowerShell session with working GitHub access, publish `feature/final-release` without force and verify the remote SHA equals the local release commit.
2. In an environment where the authorized package index is reachable, install `requirements.txt` into a new Python 3.11 environment without using an existing environment, then rerun application, evidence, and demo smoke checks.
3. Re-run Gitleaks against the complete final Git history after any additional commits or file changes.
4. Review ACLs on the intended persistent data directory using the documented operator procedure before storing real evidence.
5. Rerun `pip-audit -r requirements.txt` when advisory access works and record its actual result.

Until these blockers are closed, the branch is locally tested but not a fully accepted or published release.
