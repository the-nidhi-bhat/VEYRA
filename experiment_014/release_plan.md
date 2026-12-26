# Experiment 014 prioritized release plan

This plan describes product integration and release-candidate checks. It does not authorize paid services, new model downloads, public deployment, or a new scientific model-identification claim.

## Work sequence

1. **Application service and security boundary:** create one loopback-only server and app service; define bounded JSON APIs; keep simulator, direct provider, and evidence workflows explicit; add request IDs and safe errors.
2. **Provider adapter:** preserve the existing synchronous interface; add OpenAI-compatible nonstreaming and SSE streaming parsing, status/error metadata, request correlation, and opt-in bounded retries. Default retry count is zero. Do not send external requests in tests except to local controlled servers.
3. **Dashboard integration:** replace the old landing experience with an accessible responsive app that reads persisted verified data and can submit local demo actions. Use text-safe DOM APIs and show verified, unverified, incomplete, and uncalibrated states distinctly.
4. **Evidence workflow:** link session run to a locally scoped evidence ledger, signed export, and standalone verifier. Return only public bundle contents and verification summaries. Reject path input and keep private signing material out of routes and logs.
5. **Reliability and Windows launcher:** add thread/process-safe ledger append behavior, bounded graceful server shutdown, repeated-start checks, and a PowerShell entry point that validates the environment before startup.
6. **Clean installation and validation:** add declared dependencies, rebuild a fresh virtual environment, run the full unit/security suite and end-to-end flows, and measure startup, HTTP, verification, export, and memory on disclosed local fixtures.
7. **Documentation and release candidate:** complete README and all required Experiment 014 reports; record actual commands and failures; run secret scans; commit each verified subsystem separately; push the feature branch if network access permits.

## Release acceptance gates

- One local command launches the integrated application on `127.0.0.1`; it exits cleanly and does not mutate historical experiments.
- The overview, live observation view, alert explanation, judge scenarios, evidence export, and standalone verification are exercised end to end.
- Direct provider observations show missing telemetry and calibration limitations. E013 synthetic thresholds are not applied to external-provider sessions without matching calibration.
- Invalid JSON, oversized bodies, traversal attempts, untrusted evidence, corrupt ledgers, and concurrent writes fail safely.
- Fresh-venv dependency install, documented test commands, PowerShell startup, and clean shutdown are verified.
- Research metrics remain byte-identical. Performance numbers identify simulator/local fixtures, runtime, units, and whether memory means RSS or `tracemalloc`.
- Gitleaks history and staged-content scans find no secrets. The branch is reviewed and not merged into `main`.

## Out-of-scope unless separately authorized

- Paid APIs, production credentials, model downloads, cloud deployment, public service binding, automated evidence publication, or exact-model identity attestation.
- Any alteration of historical Experiment 010B–013 results or detector thresholds based on those result labels.

## Execution status — 2026-12-25

- Local app, monitoring integration, provider adapter telemetry, evidence workflow, and UI implemented and committed incrementally.
- Final regression run: 142 passed and 8 subtests passed; the security integration script passed 9 tests.
- PowerShell launch and live loopback HTTP checks passed; signed export verified and changed-copy rejection passed.
- Performance was measured on local synthetic fixtures and recorded with raw values.
- **Unresolved gate:** dependency installation in a newly created venv stalled at package-index access. The existing venv setup path works, but that does not satisfy clean-install acceptance. No public deployment or merge to main occurred.
