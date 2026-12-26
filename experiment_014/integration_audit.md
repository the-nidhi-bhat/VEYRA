# Experiment 014 integration audit

## Repository state

- Work begins from `feature/experiment-013` at `184a27ed7c30d9f2b1c4587fea520ec1beaaac36`; the local `origin/feature/experiment-013` tracking ref matched this commit at audit time.
- `feature/experiment-014` is based directly on that tip. The configured author is `Nidhi <the.nidhi.bhat@gmail.com>`.
- The E011 branch contains seven E011 commits plus its E010B ancestor; E012 contains eleven commits after E011. E013 contains fourteen commits after E012.
- No `AGENTS.md` instructions were found. The repository uses Python 3.11+, stdlib `unittest`, and `cryptography==51.0.1` for signed evidence. The root project metadata incorrectly declares no runtime dependencies.
- Local evidence and key artifacts exist in the working directory but are ignored and untracked. They were not read, edited, or added. Eight pre-existing untracked E011 failure-result files are preserved and remain unstaged.

## Existing architecture verified

1. `provider_adapters.py` contains deterministic mock modes and a default-deny OpenAI-compatible JSON/HTTP adapter. It enforces timeouts and response-size bounds, rejects redirects, and sanitizes provider errors. It does not implement streaming or bounded retries, and there is no first-class request correlation ID.
2. `monitoring_pipeline.py` composes the legacy behavior, latency, quality, alert, and ledger modules. Its persisted record carries response latency and probe outputs, but does not expose the E011 session TTFB/throughput/configuration model through the root application.
3. `experiment_011/monitoring.py` provides structured client-visible events and calibrated session telemetry. `experiment_013/detectors.py` adds matched TTFB/throughput rules with explicit calibration requirements. These modules are useful for review/demo paths; synthetic calibration is not suitable for a real provider.
4. `dashboard.py` is a small read-only persisted-ledger page. `experiment_011/dashboard.py` is a separate telemetry page. `experiment_013/judge_demo.py` is a separate loopback scenario/demo server. There is no single navigation shell or common application service.
5. `experiment_012/exporter.py`, `verifier.py`, and `cli.py` implement sanitized signed export and independent verification. The E013 demo uses them, but the root dashboard has no evidence center or export/verify workflow.
6. The root `setup.ps1` creates a venv and runs only the nine legacy integration tests; it does not install dependencies, launch one app, or provide a clean stop path. `pyproject.toml` currently omits the `cryptography` dependency required by tests and evidence features.

## Prioritized gaps

### P0 — one trustworthy application entry point

- Route the overview, provider observations, anomaly explanations, evidence status, and judge demo through one loopback-only server.
- Keep simulator truth out of detector inputs and never display it before the judge reveal action.
- Keep real-provider monitoring explicitly uncalibrated until that provider/configuration has its own approved calibration. The synthetic matched detector must not silently become a real-provider detector.
- Keep signing private keys server-side and do not expose private ledger files or arbitrary filesystem paths via HTTP.

### P1 — complete local workflows

- Reuse `MonitoringPipeline` for direct mock/approved adapter requests and E013/E012 paths for scenario sessions and portable signed evidence.
- Add correlation IDs, streaming-aware response accounting, explicit bounded retry configuration, and stable error classification to the OpenAI-compatible adapter without adding dependencies.
- Add safe export and independent verification routes using generated, clearly labeled demo keys unless a user intentionally configures a persistent signer outside the dashboard.
- Add a PowerShell launcher with dependency checks, loopback startup, URL output, and clean Ctrl+C shutdown.

### P2 — security and reliability

- Bound all request bodies and result sizes; validate JSON shapes; reject traversal, unexpected routes, external Host/Origin requests, and unsupported methods.
- Keep loopback binding as the default and reject public binds from the release launcher.
- Serialize ledger writes across threads and processes, preserve verified prefixes on failures, and test restart, malformed data, path handling, concurrent access, and export failures.
- Use safe DOM text insertion in the dashboard and avoid exposing exception strings, credentials, raw ledger records, prompts, or responses in diagnostic endpoints.

### P3 — reproducible release candidate

- Declare exact runtime dependencies and provide a clean venv setup path.
- Add full application and end-to-end tests; run them in a fresh venv without using local caches as evidence of reproducibility.
- Measure startup, HTTP response time, process RSS where available, traced Python allocations, ledger verification, and bundle export using disclosed local fixtures.
- Document the synthetic-only evidence, absent external-provider validation, platform limits, runbook, and exact release state.

## Evidence preserved

Experiment 010B, 011, 012, and 013 result files are read-only inputs for this milestone. No benchmark is being rerun or rewritten as a new scientific result. The E013 matched rules remain experimental. The baseline test suites most recently passed 118 unit tests and 9 security integration tests before this branch began.

## Implementation follow-up — 2026-12-25

The application integration, provider-session grouping, signed evidence workflow, and local dashboard are now implemented in `app_service.py`, `veyra_app.py`, and `static/`. The PowerShell launcher and pinned dependency manifests are present. Final regression evidence is in `validation_results.md`; measured local performance is in `performance_results.md` and `performance_measurement.json`.

The implementation closes the listed P0–P2 product integration gaps for the local demo. The fresh virtual-environment installation gate remains blocked because package-index access did not complete in the sandbox. External-provider validation and a full dependency advisory scan were also not performed. Treat Experiment 014 as an implemented local release candidate with those gates unresolved, not a fully accepted release.
