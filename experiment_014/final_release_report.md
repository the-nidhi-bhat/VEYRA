# Experiment 014 final release report

**Date:** 2026-12-25
**Branch:** `feature/experiment-014`
**Verdict:** integrated local release candidate; **Experiment 014 acceptance is incomplete**.

## Acceptance gate status

| Gate | Status | Evidence / blocker |
|---|---|---|
| Functional integration | PASS | Local monitoring, grouped sessions, three seeded judge scenarios, and evidence workflow exercised. Synthetic scope only. |
| Security | UNVERIFIED | Implemented controls, regression cases, and Gitleaks pass; no full dynamic review or dependency advisory scan. |
| Test coverage | PASS | 142 tests and 8 subtests; security integration 9/9. |
| Windows launcher | PASS | PowerShell parse, live loopback start/routes, request, and Ctrl+C shutdown. |
| Fresh installation | UNVERIFIED | `PIP_NO_INDEX=1`, no cached wheel; dependency install fails. See installation report. |
| Reproducible demo | PASS | Fixed-seed honest, suspicious, and inconclusive simulator cases; no real-provider claim. |
| Evidence verification | PASS | Original signed evidence verified; altered copies rejected with `CHAIN_INVALID`; standalone verifier exercised by simulator runner. |
| Documentation | PASS | Root setup, judge runbook, reports, and 181-entry hashed source manifest present; final docs are not yet committed. |
| Git history | PASS | Meaningful commits preserved on feature branch with verified author; final closure files remain uncommitted due approval usage limit. |
| GitHub publication | BLOCKED | HTTPS access through configured local proxy failed; no push or remote verification. |

## Delivered

- One Windows loopback app with Overview, Provider monitoring, Anomaly investigation, Evidence center, and Judge demo panels.
- Local mock and explicitly opt-in OpenAI-compatible adapter, with provider-reported metadata, request IDs, bounded request/response handling, streaming parsing, retry policy, and stable error categories.
- Per-configuration provider-session grouping, session sequence, configuration-change evidence, latency/quality observations, and rule explanations. Missing telemetry stays missing. Confidence text states that rules are not calibrated probabilities.
- Privacy-filtered signed evidence export, verification, download, and modified-copy rejection. Ground truth remains in a separate server-side map until the reveal action.
- PowerShell setup and launch scripts; root README and complete Experiment 014 audit, security, performance, validation, installation, runbook, and limitations reports.
- Historical Experiment 008–013 outputs were not regenerated. No detector threshold was tuned from final evaluation labels, no model or runtime was downloaded, and no external provider was called.

## Validation

- Final full repository test run: **142 passed, 8 subtests passed in 92.84 seconds**.
- Security integration script: **9 passed in 5.520 seconds**.
- Cross-origin HTTP rejection test: five consecutive passes after a Windows connection-close fix.
- PowerShell setup/launcher parse checks passed. `setup.ps1 -SkipTests` passed against the existing `.venv`.
- Live launcher check at `127.0.0.1:8877`: root, CSS, JS, and status returned HTTP 200; local mock observation returned an ID and measured latency; Ctrl+C shut down cleanly.
- Original signed export verified; modified copy was rejected. Raw performance values and commands are recorded in `performance_results.md` and `performance_measurement.json`.
- Gitleaks staged scans: no leaks. Full Git history scan: 43 commits, no leaks.
- Judge scenarios were run end-to-end: `honest_provider` produced no detector signals; `metadata_substitution` produced an explainable model-change signal; `probe_evasion` produced an inconclusive probe-coverage signal. Each run withheld ground truth until reveal, verified its original signed bundle, and rejected its tampered copy (`CHAIN_INVALID`). These are seeded synthetic simulator results.
- Release source manifest: `release_candidate_manifest.json` lists 181 reviewed source/documentation files with SHA-256 hashes. It excludes nine tracked unreviewed E013 failure exports and the eight preserved untracked E011 failure outputs. It is a manifest, not a binary archive.

## Unresolved acceptance gates

1. **Fresh install:** a new Python 3.11.9 x64 venv and bundled `ensurepip` succeeded, but dependency installation failed with `No matching distribution found`. This environment sets `PIP_NO_INDEX=1`, has no cached wheels, and its configured proxy is unavailable at `127.0.0.1:9`. No settings were changed. Fresh installation remains **UNVERIFIED**; follow `installation_verification.md` from an authenticated PowerShell session with approved package-index access.
2. **Publication:** a single remote-read check failed with `Failed to connect to github.com port 443 via 127.0.0.1 after 2109 ms: Could not connect to server`. No push was attempted after that. The local branch and commits are intact; remote publication is blocked by the sandbox network path.
3. **External provider/security scope:** no real external provider or credentials were available or used; no full dynamic penetration test or dependency advisory scan was completed. The pinned runtime dependency is `cryptography==51.0.1`; this is not a claim of a complete vulnerability audit.
4. **Operational assurance:** no production key custody, independent checkpoint service, user authentication, long-duration stress test, or representative provider dataset is included.

Therefore do not present the result as a production-ready release or a fully accepted Experiment 014. It is suitable as a locally runnable synthetic judge demo. Clean-install and publication gates still need to be completed in their authorized environments.

## Git history and authorship

Configured author: `Nidhi <the.nidhi.bhat@gmail.com>`. No history was rewritten. The feature branch was not merged into `main`.

| Commit | Work |
|---|---|
| `4100b2f` | audited integration gaps and release priorities |
| `9421663` | hardened provider telemetry, streaming, correlation, and bounded retry behavior |
| `a68e763` | serialized ledger access and added safe verified snapshots |
| `226ab5f` | integrated local application service, HTTP routes, and dashboard |
| `65dcf80` | exposed privacy-safe detector evidence and quality status |
| `b155cd5` | grouped observations into provider sessions |
| `cecdaa7` | closed rejected HTTP connections safely on Windows |
| `0e96553` | added reproducible Windows setup, pinned dependencies, and root documentation |
| `58201e1` | recorded performance, security, validation, installation, and judge reports |

This report, the release-manifest builder, generated manifest, and four updated reports remain uncommitted. Staging/commit was rejected by automatic approval review because its usage limit was exhausted; Git did not run. The rejection stated approval review is unavailable until **Jan 9, 2027 at 1:13 AM** (timezone was not specified). No alternate write path was used. The last committed change is `58201e1`; do not treat these files as part of that commit.

Unpublished branch refs identified locally: `feature/experiment-011`, `feature/experiment-012`, and `feature/experiment-014`. `feature/experiment-013`, `main`, and `research/experiment-010b` have remote-tracking refs. No refs were pushed in this turn because the read-only GitHub check failed with a connection error to the configured local proxy. No force push, proxy change, authentication change, or merge was attempted.

## Commands

```powershell
.\start_veyra.ps1
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe integration_test.py
```

For independent export verification, use the command in `judge_demo_runbook.md`. Complete the fresh-venv setup gate before calling this a release-ready milestone. Do not expose the local server or merge this branch into `main` without a separate authorization.
