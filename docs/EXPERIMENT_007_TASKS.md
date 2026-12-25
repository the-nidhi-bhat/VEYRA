# Experiment 007 — Bounded Task List (orchestrator)

FRS: `docs/EXPERIMENT_007_FRS.md` (AC-01..AC-45). Decisions: `docs/DECISIONS.md`.

| Task | Scope | Requirements / ACs | Depends | Completion condition |
|---|---|---|---|---|
| T1 | Behavioral monitor upgrade (`fingerprinting.py`): keep TTR baseline, add length, repetition, prompt-consistency checks + tests | FR-05..07; AC-04, 12..17 | FRS approved | Unit tests green; integration_test unchanged green |
| T2 | Deterministic quality probes (`quality_monitor.py`): factual, instruction, JSON; evaluated vs unevaluated + tests | FR-08, 09; AC-05, 18..22 | — | Unit tests green |
| T3 | Latency monitor (`latency_monitor.py`): baseline build/persistence, configurable threshold, breach + persistent detection + tests | FR-03, 04; AC-03, 07..10 | — | Unit tests green |
| T4 | Unified alert engine (`alert_engine.py`): all 5 categories, rule id + observation evidence + tests | FR-10; AC-06, 16, 23, 25, 45 | T1..T3 result shapes | Unit tests green |
| T5 | Provider adapters: probe-aware MockProvider modes, ProviderError, explicit-approval HTTP adapter with timeout/safe errors + tests | FR-15; AC-37, 43..45 | — | Tests green (loopback only) |
| T6 | Ledger additive extension: optional `details`, schema 1.2, backward-compatible verification + tests | FR-11; AC-02, 23, 24, 40 | — | Existing 9 tests + compat tests green |
| T7 | Monitoring pipeline (`monitoring_pipeline.py`): provider → observation → behavior/latency/quality → alerts → ledger; baseline calibration; previews policy + integration tests | FR-03..11, 15; AC-03..10, 18..25, 35 | T1..T6 | 8 required scenarios covered |
| T8 | Demo (`demo.py`): calibrate/reuse baseline, run all synthetic scenarios against live ledger, print rule summaries, verify chain | FR-03..11; AC-7, 9, 37 | T7 | Runs on PowerShell, no external calls, ledger verifies |
| T9 | Dashboard upgrade (`dashboard.py`): server-rendered sections + inline SVG charts, live integrity, labels, empty/unverified states, no external assets + tests | FR-12..14; AC-07, 25..33, 36 | T7 | API/markup tests green; server starts |
| T10 | Preservation tests fixture (`tests/legacy_baseline.json`, `tests/test_preservation.py`) | FR-01; AC-38..41 | — | Legacy bytes/005B hashes verified |
| T11 | Docs: README, `docs/ARCHITECTURE.md`, state/evidence log, `setup.ps1` test runner | FR-17; AC-42 | T1..T10 | PowerShell commands documented & tested |
| T12 | QA independent verification + reviewer + security-reviewer; final report | All ACs | T1..T11 | Evidence recorded; failures routed & retested |

## Frozen interfaces (all tasks)

- **No change** to existing `integration_test.py` or the 6 existing ledger lines / anchor history / key / 005B files.
- `BehavioralFingerprinter.evaluate_behavior(response_text, prompt=None)` keeps keys `ttr`, `anomaly_score` (= 1 − TTR), `is_anomaly` (0/1), `explanation`; adds `checks`, `rules_triggered`, `method`, `disclaimer`. Never claims proof of substitution.
- Behavioral check names/rule ids: `ttr` → `BEHAVIOR_TTR_LOW`, `length` → `BEHAVIOR_RESPONSE_TOO_SHORT`, `repetition` → `BEHAVIOR_REPETITIVE_OUTPUT`, `prompt_consistency` → `BEHAVIOR_PROMPT_INCONSISTENT`.
- `ResponseQualityMonitor.evaluate(prompt, response, probe_id=None)` returns `{evaluated: bool, passed: bool|None, score: float|None, probe_id, dimension, checks: {...}, rules_triggered: [...], explanation, method}`. Rule ids: `QUALITY_FACTUAL_INCORRECT`, `QUALITY_INSTRUCTION_NOT_FOLLOWED`, `QUALITY_JSON_INVALID`. `evaluate_correctness(prompt, response)` stays backward compatible.
- Probes (exact prompts): `factual_photosynthesis` (dimension factual_correctness), `instruction_format` (instruction_following), `json_format` (json_format). See T2 content in `quality_monitor.py` `QUALITY_PROBES`.
- `latency_monitor.build_baseline(normal_latencies, config=None)`, `LatencyMonitor(baseline, config=None).evaluate(latency_sec, prior_breaches=None)` → `{evaluated, latency_sec, threshold_sec, baseline_median_sec, baseline_mad_sec, breach, persistent, recent_breach_count, rule_id, explanation, ...}`. Rule id `LATENCY_DEGRADATION`.
- `AlertEngine.evaluate_observation(observation_context, behavior_result=None, latency_result=None, quality_result=None, provider_error=None)` → list of alert dicts each with `alert_id, observation_id, category, rule_id, severity, message, evidence`. `evaluate_integrity(valid, errors)` → integrity alert (never persisted). Categories: `behavioral_anomaly`, `latency_degradation`, `quality_degradation`, `provider_error`, `evidence_integrity_failure`. Rule id provider error: `PROVIDER_ERROR`; integrity: `EVIDENCE_INTEGRITY_FAILURE`.
- `EvidenceLedger.create_record(..., details=None)`: positional/keyword signature otherwise unchanged; `details` dict merged additively, reserved-key collision rejected; `schema_version` becomes `1.2` only when `details` is supplied; verification/anchor/append-refusal logic unchanged.
- `MockProvider` modes: `normal` (~0.1 s, probe-aware correct answers), `degraded_behavior` (repetitive), `throttled` (~2.5 s, normal answer), `degraded_quality` (diverse but fails the matching probe), `combined_degradation` (repetitive + wrong + 2.5 s), `provider_error` (raises `ProviderError`). Result keys remain `model`, `response_text`, `latency_sec`, `tokens_used`.
- `HttpProviderAdapter(endpoint, model_name=None, api_key_env=None, timeout_sec=10.0, headers=None, approved=False, ...)`: raises ValueError unless `approved=True`; urllib stdlib only; raises `ProviderError(kind, message, status_code=None)` with sanitized messages; default OpenAI-compatible JSON.
- `MonitoringPipeline(ledger, baseline=None, ...).run_observation(provider, prompt, model_name=None, source='synthetic', probe_id=None, mode=None)`; `.calibrate_baseline(provider, count=3, model_name='DEMO-MOCK', prompt=<factual probe>, persist_path=...)`. `monitoring_baseline.json` stores samples/stats/threshold/config/note.
- Dashboard routes `/` and `/api/status` only; sections ids: `monitoring-overview`, `latency-chart`, `behavior-chart`, `quality-results`, `alert-history`, `integrity-status`, `observation-details`; server-rendered, no external assets.
