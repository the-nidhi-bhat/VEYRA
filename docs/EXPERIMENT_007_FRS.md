# Experiment 007 — Functional Requirements Specification (FRS)

**Project:** Team Infinity ∞ — VEYRA, experimental inference monitoring research prototype
**Document:** `docs/EXPERIMENT_007_FRS.md` — Status: **DRAFT — requires approval before implementation**
**Date:** 2026-12-24
**Author:** Business Analyst
**Basis:** Only the user's Experiment 007 requirements, the 10 verbatim acceptance criteria supplied by the user, and read-only inspection of the repository. No product claims, metrics, integrations, or scope beyond those sources are asserted. No source code or data file was modified while producing this document.

---

## 1. Verified baseline (read-only inspection)

| Item | Observed state |
|---|---|
| Runtime | Python ≥ 3.11 (`pyproject.toml`), zero dependencies (`dependencies = []`), Windows PowerShell instructions in `README.md` and `setup.ps1` |
| Ledger file | `evidence_ledger.jsonl` — 6 records, all `schema_version` 1.1, `provider` `SyntheticMock`, `claimed_model` `DEMO-MOCK`, `source` `synthetic`, identical `prompt_hash` (prompt `Photosynthesis` per `demo.py`; plaintext prompt is not stored in the ledger) |
| Record composition (actual file) | 2 normal (~0.101 s, `alert_status` 0, `anomaly_score` 0.0), 2 degraded behavior (~0.051 s, `alert_status` 1, `anomaly_score` 0.8889…), 2 throttled (~2.501 s, `alert_status` 0, `anomaly_score` 0.0). **Discrepancy:** the handoff summary said "3 normal ~0.1s and 3 degraded/throttled"; the file is 2 / 2 / 2 — see Q6. |
| Legacy quality field | All 6 records have `quality_score` = 0.0, including the 2 normal records, because the legacy keyword probe (`quality_monitor.py`) requires "light"/"energy" for the photosynthesis prompt, which the normal mock text lacks |
| Anchor | `evidence_ledger.anchor.json`: `{"count":6,"head":"4a82d5d1a4081b738d9dab921dc5c239095cc6467383fdb6564e57deab5e98ad"}`; `head` equals record 6 `current_hash`. `evidence_ledger.key` exists (32-byte HMAC key; contents not read). `verify_chain()` was not executed during this read-only inspection; confirmation is a pre-change check (MV-BASE-01). |
| Existing code | `evidence_ledger.py` (HMAC-SHA256 + SHA-256 chain, anchor, append refusal on invalid ledger, `create_record` schema 1.1), `provider_adapters.py` (`MockProvider` modes `normal` 0.1 s, `degraded_behavior` 0.05 s + repeated text, `throttled` 2.5 s), `fingerprinting.py` (TTR threshold 0.51), `quality_monitor.py` (keyword probe, default 1.0 for unknown prompts), `dashboard.py` (read-only `/` and `/api/status`, 127.0.0.1:8000, no-store, 8 s refresh, live `verify_chain()`), `demo.py` (appends 3 synthetic records per run), `integration_test.py` (9 tests) |
| Existing tests | `integration_test.py::IntegrationTests`: `test_clean`, `test_payload_tamper`, `test_middle_delete`, `test_reorder`, `test_truncate`, `test_replace`, `test_bad_hmac`, `test_reject_append_after_tamper`, `test_reopen` |
| Experiment 005B | `experiment_005b_full_metrics.json` and `experiment_005b_full_results.csv` present; metrics: `ttr_detector` false_alarm_rate 0.0 / swap_detection_rate 1.0; **`compression_ratio_detector` false_alarm_rate 0.0 / swap_detection_rate 0.0** (failed detection must be preserved, not reinterpreted) |
| Docs | `README.md` exists; no `docs/` directory or architecture document exists yet. `README.md` lists external anchoring and live demo as future milestones — **not** part of Experiment 007. |

## 2. Scope

### 2.1 In scope (from user requirements only)
1. Latency monitoring: baseline from normal observations, slow-response detection, configurable thresholds, persistent degradation detection, calibrated demo baseline.
2. Behavioral monitoring: retain existing TTR detector as baseline; add response length, repetition, and prompt-specific consistency checks; preserve 005B compression-detection failure; no substitution-proof claims.
3. Quality monitoring: deterministic probes with known expected outcomes measuring factual correctness, instruction following, JSON-format compliance; distinguish evaluated from unevaluated responses.
4. Unified alert engine covering behavioral anomaly, latency degradation, quality degradation, provider errors, evidence integrity failures; every alert names its triggering rule and supporting observation.
5. Evidence-ledger persistence of monitoring results and alerts, additively and backward-compatibly.
6. Dashboard backed by persisted data and calculated alerts: monitoring overview, latency trend chart, behavioral anomaly chart, quality evaluation results, alert history, evidence integrity status, observation details, real-vs-synthetic labels; responsive, polished, locally hosted; no fake verified/healthy states.
7. Configurable HTTP provider adapter using free standard Python tools, explicit approval before any external data transmission, no API key for mock demo, timeouts and safe error handling.
8. Automated tests for: normal response, behavioral degradation, latency degradation, quality degradation, combined degradation, provider failure, ledger integrity, dashboard/API consistency; execute, fix, rerun.
9. Updated README and architecture docs; Windows PowerShell compatible; no paid dependencies; no GitHub push/deploy; backups before modifying security-critical code.

### 2.2 Out of scope (not requested)
- Production-readiness claims, third-party attestation, or external/remote evidence anchoring.
- Live scheduled/background monitoring, multi-user or concurrent writers (existing limitation remains).
- Changing or "fixing" the Experiment 005B compression detector, re-running/relabelling 005B results, or generating new model-benchmark claims.
- Proving model identity or model substitution.
- Default or automatic calls to any real external API; paid APIs, paid dependencies, cloud hosting, deployment, GitHub push.
- Features not listed in §2.1 (e.g., authentication UI, alert notification channels, user management).

## 3. Source requirements used for traceability

| Tag | User requirement (condensed, verbatim-faithful) |
|---|---|
| UR-1 | Preserve existing functionality; inspect repo before editing; do not delete/overwrite evidence records, keys, anchors, experiments, research files; backup before modifying security-critical code |
| UR-2 | Latency monitoring: baseline from normal observations; detect unusually slow responses; configurable thresholds; persistent degradation detection; ~0.1 s normal must not alert; simulated ~2.5 s throttled must alert under calibrated demo baseline; no claim of real-API generalization |
| UR-3 | Behavioral monitoring: keep existing TTR detector as baseline; add response length, repetition, prompt-specific consistency checks; preserve 005B compression failure (`swap_detection_rate 0.0`); anomaly detection is not proof of model substitution |
| UR-4 | Quality monitoring: deterministic probes with known expected outcomes; factual correctness, instruction following, JSON-format compliance; distinguish evaluated vs unevaluated responses |
| UR-5 | Unified alert engine: behavioral anomaly, latency degradation, quality degradation, provider errors, evidence integrity failures; every alert explains triggering rule and supporting observation |
| UR-6 | Dashboard: actual persisted observations and calculated alerts; monitoring overview, latency trend chart, behavioral anomaly chart, quality evaluation results, alert history, evidence integrity status, observation details, real-vs-synthetic labels; never fake verified/healthy; responsive, polished, locally hosted |
| UR-7 | Real API adapter: configurable HTTP provider adapter using free standard Python tools; no API key for mock demo; no external transmission without explicit approval; timeouts and safe error handling |
| UR-8 | Automated tests for normal response, behavioral degradation, latency degradation, quality degradation, combined degradation, provider failure, ledger integrity, dashboard/API consistency; execute, fix failures, rerun |
| UR-9 | Deliverables: update README and architecture docs; Windows PowerShell compatible; no paid dependencies; no GitHub push/deploy |
| AC-1…AC-10 | The 10 verbatim acceptance criteria reproduced in §8 |

## 4. Assumptions (explicit — not yet approved)

- **A-01 Environment:** Python 3.11+ on Windows/PowerShell, standard library only (`unittest` for new tests, stdlib HTTP server/client for adapter and dashboard). No CDN/external fonts/scripts; the dashboard works fully offline against loopback.
- **A-02 Security-critical code/data:** means `evidence_ledger.py`, the ledger/key/anchor files, and any integrity-verification path. Backups of the key are treated as secrets: existence/hashes may be recorded; key bytes must never be printed, logged, or committed.
- **A-03 Existing security tests:** the 9 tests in `integration_test.py` must remain present and pass with assertions not weakened; new tests are additive.
- **A-04 Historical quality score:** the 6 baseline records' `quality_score` = 0.0 is a legacy keyword-probe result and must not be edited, recomputed, or presented as a new-probe evaluation. New probe results are stored/reported separately (display handling tracked in Q5).
- **A-05 Observation details:** the ledger stores only `prompt_hash`/`response_hash`, not text. Until Q5 is decided, "observation details" show persisted fields and explicitly mark text/fields not recorded rather than inventing them.
- **A-06 Configuration:** numeric thresholds/windows for latency and the new behavioral checks are configuration inputs (so tests can supply deterministic values); demo latency calibration uses normal synthetic observations (~0.1 s) only.
- **A-07 HTTP adapter:** no provider is named in the requirements, so the adapter is a generic configurable HTTP JSON adapter. Any credential, if a target requires one, is supplied via environment/config, never hard-coded/logged. Approval is default-deny.
- **A-08 Test isolation:** automated tests use temporary directories/ledgers. Any verification that appends records to the live ledger runs on a copy unless live append is explicitly approved (Q2).
- **A-09 Architecture doc:** since none exists, the deliverable is a new `docs/ARCHITECTURE.md` (or equivalent section if the user prefers another location).
- **A-10 Test layout:** planned tests live under `tests/test_*.py` and run with `python -m unittest discover -s tests -p "test_*.py" -v`. File names are planned; the test IDs in §9 are the traceability contract.

## 5. Open questions / ambiguities (must be resolved or explicitly accepted before/while implementing)

| ID | Ambiguity | Proposed default pending decision |
|---|---|---|
| Q1 | **Integrity alerts vs append refusal:** UR-5/AC-6 require all alerts in the ledger, but `evidence_ledger.py` refuses appends to an invalid ledger (security test `test_reject_append_after_tamper`). An integrity failure detected on the live ledger therefore cannot be written into that ledger without bypassing the control. | Preserve append refusal. Integrity failures are raised as explanatory alert objects and surfaced via dashboard/API (`verified=false` + errors). Ledger persistence applies to alerts generated while the ledger is verifiable. Confirm or choose an alternative (e.g., separate alert log). |
| Q2 | May demo/verification append new synthetic monitoring records to the live `evidence_ledger.jsonl` (existing 6 lines preserved byte-identically), or must the live ledger stay append-free? | Verification and demo run on an isolated copy; live ledger is only read/verified. If a live demo append is desired, get explicit approval first and snapshot beforehand. |
| Q3 | Real adapter contract: what request/response JSON shape and optional auth header, and how is "explicit approval" expressed (CLI flag / env var / config)? | Generic configurable endpoint + method/headers/body template + timeout; approval via an explicit opt-in flag/env value that defaults to off; mock remains the default. |
| Q4 | Definition of "persistent degradation" (N slow observations in a row, or slow over a time window) and default threshold/window values (demo calibration must keep ~0.1 s normal silent and flag ~2.5 s throttled). | Consecutive-slow/window rule with documented configurable defaults calibrated on synthetic demo data; exact values documented in the architecture doc. |
| Q5 | Ledger schema for new monitoring results/alerts: record types vs optional fields, whether to persist prompt/response plaintext, and how to label legacy `quality_score` on old records under the new probe regime. | Additive optional fields/new record types only; legacy 6 records untouched; old quality scores labeled as legacy keyword-probe values (not new-probe results). Plaintext storage decision required for re-evaluation/observation details. |
| Q6 | Baseline composition discrepancy: handoff said 3 normal + 3 degraded/throttled; inspected ledger has 2 normal, 2 degraded behavior, 2 throttled. | Treat ledger file contents as authoritative for AC-10; confirm the summary was approximate. |

## 6. Functional requirements

| ID | Requirement | Source | Traces to AC |
|---|---|---|---|
| FR-01 | Preserve existing functionality and artifacts. Do not delete or overwrite evidence records, keys, anchors, experiments, or research files. Create backups before modifying security-critical code/data. The 6 existing ledger lines remain byte-identical and verify; 005B files remain untouched. | UR-1 | AC-02, 24, 38, 39, 40, 41 |
| FR-02 | Keep existing behavior available: `MockProvider` modes, `BehavioralFingerprinter` TTR baseline, `ResponseQualityMonitor`, `EvidenceLedger` verification/anchor/append-refusal, existing dashboard `/` and `/api/status` on 127.0.0.1:8000, and the 9 existing tests. | UR-1 | AC-01, 12, 36 |
| FR-03 | Latency monitoring: baseline computed from normal observations; configurable thresholds; unusual slowness detected; ~0.1 s normal synthetic latency produces no alert; ~2.5 s throttled synthetic latency produces an alert under the calibrated demo baseline. | UR-2 | AC-03, 07, 08, 09 |
| FR-04 | Persistent latency degradation detection, distinct from a single slow observation, governed by a configurable persistence condition (Q4). | UR-2 | AC-10 |
| FR-05 | Retain the existing TTR detector as the behavioral baseline without breaking its existing output fields. | UR-3 | AC-04, 12 |
| FR-06 | Add behavioral checks for response length, repetition, and prompt-specific consistency; each produces evidence and feeds the unified alert engine. | UR-3 | AC-13, 14, 15, 16 |
| FR-07 | Preserve the Experiment 005B finding that compression-based detection failed (`swap_detection_rate` 0.0); make no claim that latency thresholds generalize to real APIs and no claim that anomaly detection proves model substitution/model identity. | UR-2, UR-3 | AC-11, 17, 41 |
| FR-08 | Quality monitoring: deterministic evaluation probes with known expected outcomes measuring factual correctness, instruction following, and JSON-format compliance. | UR-4 | AC-05, 18, 19, 20, 21 |
| FR-09 | Clearly distinguish evaluated from unevaluated responses; an unevaluated response is neither pass nor fail and raises no quality alert. | UR-4 | AC-22, 30 |
| FR-10 | Unified alert engine supporting behavioral anomaly, latency degradation, quality degradation, provider errors, and evidence integrity failures. Every alert states its alert type, the triggering rule (identifier/description), and the supporting observation (reference plus measured values). | UR-5 | AC-06, 07, 16, 18, 19, 20, 23, 25, 45 |
| FR-11 | Persist alerts and monitoring results in the tamper-evident evidence ledger, additively and backward-compatibly, retaining existing verification and append-refusal semantics. Integrity-alert persistence follows the Q1 decision. | UR-5, AC-6 | AC-23, 24, 25, 40 |
| FR-12 | Dashboard displays only actual persisted observations and calculated alerts; integrity status is computed live from verification; never displays a fake verified or healthy status; every observation carries its real-vs-synthetic label. | UR-6, AC-7 | AC-26, 27, 29, 30, 31 |
| FR-13 | Dashboard provides: monitoring overview, latency trend chart, behavioral anomaly chart, quality evaluation results, alert history, evidence integrity status, and observation details. | UR-6 | AC-28, 30 |
| FR-14 | Dashboard is responsive and polished, locally hosted on loopback with no external asset/network dependency, and starts on Windows PowerShell. | UR-6, UR-9 | AC-31, 32, 33, 36 |
| FR-15 | Configurable HTTP provider adapter built with standard Python tools; mock demo requires no API key; no data is sent to an external provider without explicit approval; timeouts and safe error handling; failures yield provider-error alerts. | UR-7 | AC-43, 44, 45 |
| FR-16 | Automated tests cover all 8 required scenarios (normal response, behavioral degradation, latency degradation, quality degradation, combined degradation, provider failure, ledger integrity, dashboard/API consistency); failures are fixed and the suite is rerun. | UR-8 | AC-34, 35 (plus all test-mapped ACs) |
| FR-17 | Update README and architecture docs; commands are Windows PowerShell compatible; no paid dependencies; no GitHub push/deploy. | UR-9 | AC-36, 37, 42 |

---

## 7. Acceptance criteria (Given / When / Then)

Notation: "demo baseline" = latency baseline calibrated from normal synthetic observations (~0.1 s). "Ledger" = the tamper-evident `evidence_ledger.jsonl` (or a temp-ledger instance in tests). AC IDs are the contract; planned tests are mapped in §8 and manual checks are defined in §9.

### C1 — Existing security tests still pass (verbatim AC-1)
- **AC-01** — Given the existing `integration_test.py` suite (9 tests: clean, payload tamper, middle delete, reorder, truncate, replace, bad HMAC, reject append after tamper, reopen), when `python integration_test.py` runs, then all 9 pass with exit code 0 and none of their assertions is weakened.
- **AC-02** — Given a temp ledger containing both legacy-style records and new monitoring/alert records, when any record field is altered, or a record is deleted, reordered, or truncated, then `verify_chain()` reports invalid with the corresponding violation; and when the ledger is invalid, appending a monitoring/alert record raises `ValueError` and leaves the file unchanged.

### C2 — Normal synthetic responses do not trigger false alerts (verbatim AC-2)
- **AC-03** — Given the calibrated demo baseline, when a normal synthetic observation (~0.1 s) is evaluated, then no latency alert is raised.
- **AC-04** — Given `MockProvider('normal')` output and configured behavioral rules, when behavioral monitoring runs, then no behavioral alert is raised.
- **AC-05** — Given the deterministic probe set and a normal synthetic response that satisfies each probe's declared expected outcome, when quality monitoring runs, then all probes are evaluated as pass and no quality alert is raised.
- **AC-06** — Given a run of normal synthetic observations through the unified alert engine with a valid ledger, when all rule families are evaluated, then zero alerts of any type are produced or persisted.

### C3 — Throttled synthetic responses trigger latency alerts (verbatim AC-3)
- **AC-07** — Given the calibrated demo baseline and configured threshold, when the throttled synthetic observation (~2.5 s, `MockProvider('throttled')` or injected equivalent latency) is evaluated, then a latency-degradation alert is produced whose explanation names the triggering rule/threshold and the supporting observed latency.
- **AC-08** — Given latency thresholds are configuration inputs (not hard-coded), when the threshold configuration changes, then detection follows the configured boundary, demonstrated with at least two configurations producing different outcomes for the same latency input.
- **AC-09** — Given a set of normal observations supplied for calibration, when the baseline is computed, then it is derived from those observations (changes with the supplied normal sample, matches the documented statistic, and is not a fixed constant); the algorithm is documented and normal observations are the calibration input.
- **AC-10** — Given the configured persistent-degradation condition (Q4), when slow observations do not yet satisfy it (e.g., a single slow observation), then no persistent-degradation alert is raised; when the persistence condition is satisfied, then a persistent latency-degradation alert is raised naming the rule and the supporting sequence/window.
- **AC-11** — Given README, architecture docs, and dashboard latency labels/text, when reviewed, then none claims the demo threshold or baseline generalizes to or is calibrated for real APIs.

### C4 — Degraded responses trigger behavioral alerts (verbatim AC-4)
- **AC-12** — Given the existing TTR baseline (`BehavioralFingerprinter`, default threshold 0.51, `evaluate_behavior` returning `ttr`, `anomaly_score`, `is_anomaly`, `explanation`), when the `degraded_behavior` synthetic text ("degraded degraded …") is evaluated, then TTR is below threshold and a behavioral alert is raised while the existing return fields remain available.
- **AC-13** — Given a response shorter than the configured minimum length, when the length check runs, then the length rule flags and the alert states observed length and threshold; a normal-length response passes.
- **AC-14** — Given a repetitive response, when the repetition check runs, then the repetition rule flags with the observed repetition evidence; a non-repetitive normal response passes.
- **AC-15** — Given a prompt with a defined prompt-specific consistency expectation and a response that violates it, when the consistency check runs, then the consistency rule flags with rule + evidence; a consistent response passes.
- **AC-16** — Given a response that triggers multiple behavioral checks, when the behavioral alert is produced, then its explanation lists every triggered rule with its observed value and the supporting observation reference.
- **AC-17** — Given any behavioral alert text, dashboard behavioral label, README, or architecture wording produced for Experiment 007, when reviewed, then anomalies are described as anomalies only and nothing states or implies that anomaly detection proves model substitution or model identity (automated prohibited-phrase scan on generated alert/dashboard text plus manual doc review).

### C5 — Quality failures produce explainable alerts (verbatim AC-5)
- **AC-18** — Given a factual-correctness probe with a declared expected outcome, when a response fails it, then a quality alert is raised whose explanation includes probe ID, expected outcome, observed result, and triggering rule.
- **AC-19** — Given an instruction-following probe with a declared expected outcome, when a response fails it, then a quality alert names the probe, the failed instruction expectation, the observed result, and the triggering rule.
- **AC-20** — Given a JSON-format probe, when a response is not valid JSON or violates the probe's declared JSON constraint, then a quality alert names the probe, required constraint, observed failure, and triggering rule.
- **AC-21** — Given the probe set, when inspected and executed repeatedly on fixed responses, then each probe declares a known expected outcome and scoring is deterministic (identical results across repeated runs, no model calls).
- **AC-22** — Given an observation for which no quality probes were executed, when quality results are stored or displayed, then its quality status is "unevaluated" (distinct from pass/fail), it produces no quality alert, and dashboard/API counts do not include it as passed or failed.

### C6 — All alerts are written to the evidence ledger (verbatim AC-6)
- **AC-23** — Given a valid ledger, when the unified engine emits an alert of type behavioral anomaly, latency degradation, quality degradation, or provider error, then a tamper-evident ledger entry is appended containing alert type, triggering rule, supporting observation reference, and explanation; the number of emitted alerts equals the number appended.
- **AC-24** — Given appended alert/monitoring entries, when `verify_chain()` runs with the existing key and anchor, then the ledger verifies valid; altering any alert field (type, rule, explanation, evidence reference) causes verification failure.
- **AC-25** — Given an integrity-check failure (tampered, missing, or invalid ledger/anchor/record), when integrity is evaluated, then the engine produces an evidence-integrity alert naming the failed check and verification errors, dashboard/API report unverified with errors (never verified/healthy), and existing append refusal is not bypassed. Persisting this alert into an invalid ledger is governed by Q1.

### C7 — Dashboard displays actual persisted monitoring results (verbatim AC-7)
- **AC-26 (FUNCTIONALITY: data truthfulness)** — Given a temporary ledger populated with known observations and alerts, when dashboard HTML/API is requested, then displayed/returned observations, alerts, counts, and quality results match the persisted records exactly; repeating with a second, distinct dataset changes the output to match it (proves data is not hardcoded).
- **AC-27 (FUNCTIONALITY: integrity honesty)** — Given a valid ledger versus a corrupted or missing ledger, when dashboard/API is requested, then integrity status is computed from `verify_chain()` per request: valid → verified with an empty error list; invalid → unverified with errors shown; no verified/healthy status is ever returned for an invalid state.
- **AC-28 (FUNCTIONALITY: required views)** — Given a populated valid ledger, when the dashboard is loaded, then it contains and populates from persisted data: (1) monitoring overview, (2) latency trend chart, (3) behavioral anomaly chart, (4) quality evaluation results, (5) alert history, (6) evidence integrity status, (7) observation details, (8) real-vs-synthetic source labels.
- **AC-29 (FUNCTIONALITY: source labels)** — Given persisted observations with source `synthetic` and observations sourced from a real adapter, when tables/charts render, then each observation displays its persisted source label and no synthetic observation is shown or labeled as real.
- **AC-30 (FUNCTIONALITY: observation details)** — Given persisted legacy and new-format observations, when observation details are viewed, then displayed values equal stored values and fields not recorded are shown as "not recorded" (or equivalent), never invented.
- **AC-31 (FUNCTIONALITY: local hosting & data path)** — Given the dashboard running locally, when `/` and `/api/status` (and any added data endpoints) are requested, then HTTP 200 is returned over loopback, pages/charts load without any external network asset, and chart/section content is traceable to the ledger data served by the API.
- **AC-32 (APPEARANCE: responsive)** — Given the dashboard at 360×740 (mobile) and 1280×800 (desktop) viewports, when each view is inspected, then there is no page-level horizontal overflow, tables/charts stay contained (internal scrolling permitted), and layout stacks without overlap or clipped text. Proved by automated markup check `tests/test_dashboard_api.py::test_dashboard_markup_responsive` (viewport meta, responsive rules, scroll containers) plus manual visual checks `MV-DASH-01` and `MV-DASH-02`.
- **AC-33 (APPEARANCE: polished & honest states)** — Given the dashboard in populated-valid, empty-data, and invalid-ledger states, when inspected against checklist `MV-DASH-03`, then typography/palette/spacing are consistent, hierarchy is clear, charts have readable labels/legends/axes, empty/unevaluated/unverified states are explicit, and no overlapping, clipped, lorem/TODO, or placeholder content appears. Proved by `MV-DASH-03` plus automated `tests/test_dashboard_api.py::test_dashboard_no_placeholder_content`.

### C8 — All tests execute successfully (verbatim AC-8)
- **AC-34** — Given the complete test inventory (`integration_test.py` plus `tests/test_*.py`), when `python integration_test.py` and `python -m unittest discover -s tests -p "test_*.py" -v` are run, then every test executes and passes with exit code 0; any failures found are fixed and both commands are rerun green.
- **AC-35** — Given the eight required test scenarios, when tests are inventoried and run, then each scenario has at least one passing automated test: normal response (AC-06), behavioral degradation (AC-12), latency degradation (AC-07), quality degradation (AC-18…AC-20), combined degradation (`test_combined_degradation_emits_all_domain_alerts`), provider failure (AC-45 tests), ledger integrity (AC-01, AC-02, AC-24), dashboard/API consistency (AC-26).

### C9 — Application starts successfully on Windows (verbatim AC-9)
- **AC-36** — Given Windows PowerShell in the project directory, when `python dashboard.py` is started, then it listens on `127.0.0.1:8000` and `Invoke-WebRequest` to `/` returns HTTP 200 HTML and to `/api/status` returns HTTP 200 JSON, with no `pip install` or non-stdlib package needed. Proved by `MV-PS-01`.
- **AC-37** — Given Windows PowerShell with no API key set and default configuration (external calls disabled), when `python demo.py` is run against the approved ledger target, then it exits 0, produces only explicitly synthetic-labeled demo/monitoring data, makes no external network calls, and requires no paid dependency. Proved by `MV-PS-02`.

### C10 — No existing evidence or experimental results are lost (verbatim AC-10)
- **AC-38** — Given the pre-change baseline snapshot (6 JSONL lines, key, anchor, 005B CSV and metrics JSON), when the work and verification complete, then the 6 lines are byte-identical, key bytes and both 005B files are unchanged, and `EvidenceLedger('evidence_ledger.jsonl', create=False).verify_chain()` returns valid with a consistent anchor (count 6 and unchanged head unless live appends were explicitly approved under Q2). Proved by `tests/test_preservation.py::test_baseline_evidence_byte_identical` (fixture copy of the 6 lines) plus `MV-BASE-01` on the live files.
- **AC-39** — Given modifications are planned to security-critical code/data (`evidence_ledger.py`, ledger/key/anchor files, integrity-verification paths), when editing begins, then a timestamped backup of the affected files exists, its recorded hashes match the pre-change originals, and no key bytes are printed, logged, or committed. Proved by `MV-SAFE-01`.
- **AC-40** — Given a ledger containing the 6 legacy `schema_version` 1.1 records and new records carrying optional monitoring/alert fields, when `verify_chain()` runs, then both verify valid, legacy records are unchanged, and tampering with any new optional field triggers a mismatch. Proved by `tests/test_ledger_compat.py::test_legacy_and_new_records_verify` and `::test_optional_field_tamper_detected`.
- **AC-41** — Given `experiment_005b_full_metrics.json`, `experiment_005b_full_results.csv`, and 005B-related text, when checked after the work, then both files are byte-identical, metrics still show `compression_ratio_detector.swap_detection_rate = 0.0`, and no doc/UI claims compression detection succeeded or was fixed. Proved by `tests/test_preservation.py::test_005b_files_unchanged` and `MV-CLAIMS-01`.
- **AC-42** — Given `README.md` and the architecture doc (planned `docs/ARCHITECTURE.md` per A-09), when reviewed via `MV-DOC-01`, then both are updated to describe the monitoring components, alert rules/explanations, configurable thresholds and demo baseline calibration, evaluated-vs-unevaluated quality, mock-vs-real adapter approval, preserved limitations (no real-API generalization, anomaly ≠ substitution proof, 005B compression failure), and PowerShell-runnable commands; no paid dependency is introduced; no GitHub push/deploy is performed.

### Additional requirement-derived criteria (UR-7, real API adapter)
- **AC-43** — Given default configuration with no explicit approval, when any provider call path is exercised by demo, dashboard, or tests, then only the mock/synthetic provider is used, the HTTP adapter refuses to send any external request, and the mock demo succeeds with no API key present. Proved by `tests/test_provider_adapter.py::test_mock_requires_no_api_key` and `::test_external_call_blocked_without_explicit_approval`.
- **AC-44** — Given explicit approval/opt-in and a configured endpoint pointing to a local loopback test HTTP server, when the HTTP adapter makes a request, then it sends the configured request, returns the response text with observed latency, and honors configured endpoint/headers/timeout. Proved by `tests/test_provider_adapter.py::test_http_adapter_roundtrip_local_server`.
- **AC-45** — Given an approved HTTP adapter call that times out, fails to connect, returns an HTTP error, or returns an unparseable/invalid body, when handled, then it terminates within the configured timeout (plus small margin), raises no unhandled exception, produces a sanitized error (no API key or secret values in errors/alerts/logs), and emits a provider-error alert naming the rule and supporting error observation (persisted when the ledger is valid). Proved by `tests/test_provider_adapter.py::test_timeout_enforced` and `::test_errors_sanitized_and_provider_alert_emitted`.

---

## 8. Acceptance-criteria traceability matrix

One row per AC. "Planned test ID" = automated test to be written under `tests/` (or existing `integration_test.py`). "Manual check" = procedure in §9. Each AC is satisfied only when its listed check passes.

| AC | Criterion (short) | Source | Planned automated test ID(s) | Manual check |
|---|---|---|---|---|
| AC-01 | Existing 9 security tests pass unchanged | AC-1, UR-1 | `integration_test.py::IntegrationTests` (all 9 tests) | — |
| AC-02 | New records tamper-evident; append refusal preserved | AC-1, UR-1 | `tests/test_ledger_compat.py::test_tamper_new_monitoring_record_detected`, `::test_append_refused_after_tamper_with_monitoring` | — |
| AC-03 | Normal latency (~0.1 s) → no latency alert | AC-2, UR-2 | `tests/test_latency_monitor.py::test_normal_latency_no_alert` | — |
| AC-04 | Normal behavior → no behavioral alert | AC-2, UR-3 | `tests/test_behavioral_monitor.py::test_normal_response_no_behavioral_alert` | — |
| AC-05 | Normal quality probes pass → no quality alert | AC-2, UR-4 | `tests/test_quality_monitor.py::test_normal_response_passes_probes` | — |
| AC-06 | Normal synthetic run → zero alerts | AC-2, UR-5 | `tests/test_integration_monitoring.py::test_normal_run_zero_alerts` | — |
| AC-07 | Throttled (~2.5 s) → latency alert with rule + latency | AC-3, UR-2, UR-5 | `tests/test_latency_monitor.py::test_throttled_latency_alert_explains_rule` | — |
| AC-08 | Thresholds configurable; boundary follows config | AC-3, UR-2 | `tests/test_latency_monitor.py::test_thresholds_configurable` | — |
| AC-09 | Baseline derived from normal observations | AC-3, UR-2 | `tests/test_latency_monitor.py::test_baseline_derived_from_normal_observations` | — |
| AC-10 | Persistent degradation detected per persistence rule | AC-3, UR-2 | `tests/test_latency_monitor.py::test_single_slow_not_persistent`, `::test_persistent_degradation_detected` | — |
| AC-11 | No real-API generalization claim | UR-2 | — | `MV-CLAIMS-01`, `MV-DOC-01` |
| AC-12 | TTR baseline retained; degraded text alerts | AC-4, UR-3 | `tests/test_behavioral_monitor.py::test_ttr_baseline_preserved_and_alerts` | — |
| AC-13 | Response length check | AC-4, UR-3 | `tests/test_behavioral_monitor.py::test_response_length_check` | — |
| AC-14 | Repetition check | AC-4, UR-3 | `tests/test_behavioral_monitor.py::test_repetition_check` | — |
| AC-15 | Prompt-specific consistency check | AC-4, UR-3 | `tests/test_behavioral_monitor.py::test_prompt_consistency_check` | — |
| AC-16 | Multi-rule behavioral alert explains every triggered rule | AC-4, UR-3, UR-5 | `tests/test_behavioral_monitor.py::test_alert_explains_all_triggered_rules` | — |
| AC-17 | No substitution-proof claims in alert/UI text | UR-3 | `tests/test_behavioral_monitor.py::test_no_substitution_proof_claims` | `MV-CLAIMS-01` |
| AC-18 | Factual-correctness failure → explainable quality alert | AC-5, UR-4, UR-5 | `tests/test_quality_monitor.py::test_factual_correctness_failure_alert` | — |
| AC-19 | Instruction-following failure → explainable quality alert | AC-5, UR-4, UR-5 | `tests/test_quality_monitor.py::test_instruction_following_failure_alert` | — |
| AC-20 | JSON-format failure → explainable quality alert | AC-5, UR-4, UR-5 | `tests/test_quality_monitor.py::test_json_format_failure_alert` | — |
| AC-21 | Deterministic probes with known expected outcomes | UR-4 | `tests/test_quality_monitor.py::test_probes_deterministic_known_expected_outcomes` | — |
| AC-22 | Unevaluated distinct from pass/fail; no quality alert | UR-4 | `tests/test_quality_monitor.py::test_unevaluated_distinguished` | — |
| AC-23 | Valid-ledger alerts persisted with rule + evidence | AC-6, UR-5 | `tests/test_integration_monitoring.py::test_all_valid_ledger_alerts_persisted`; `tests/test_alert_engine.py::test_alerts_explain_rule_and_observation` | — |
| AC-24 | Appended records verify; alert tamper detected | AC-6, UR-1, UR-5 | `tests/test_ledger_compat.py::test_alert_record_tamper_detected` | — |

| AC-25 | Integrity-failure alert + unverified UI; append refusal kept | AC-6, AC-7, UR-5 | `tests/test_alert_engine.py::test_integrity_failure_alert_without_append`; `tests/test_dashboard_api.py::test_integrity_status_never_faked` | `MV-DASH-03` |
| AC-26 | Dashboard output matches persisted data (two datasets) | AC-7, UR-6 | `tests/test_dashboard_api.py::test_api_reflects_persisted_data` | — |
| AC-27 | Live integrity status; no fake verified/healthy | AC-7, UR-6 | `tests/test_dashboard_api.py::test_integrity_status_never_faked` | — |
| AC-28 | All required views present and populated | AC-7, UR-6 | `tests/test_dashboard_api.py::test_required_sections_and_labels_present` | `MV-DASH-01` |
| AC-29 | Real-vs-synthetic labels | AC-7, UR-6 | `tests/test_dashboard_api.py::test_real_vs_synthetic_labels` | `MV-DASH-01` |
| AC-30 | Observation details match persisted fields | AC-7, UR-6 | `tests/test_dashboard_api.py::test_observation_details_match_ledger` | — |
| AC-31 | Local hosting, 200 endpoints, no external assets, data traceable | UR-6 | `tests/test_dashboard_api.py::test_local_server_endpoints`, `::test_dashboard_uses_no_external_assets` | `MV-DASH-01` |
| AC-32 | **APPEARANCE:** responsive at 360×740 and 1280×800 | UR-6 | `tests/test_dashboard_api.py::test_dashboard_markup_responsive` | `MV-DASH-01`, `MV-DASH-02` |
| AC-33 | **APPEARANCE:** polished, legible charts, explicit empty/unverified states | UR-6 | `tests/test_dashboard_api.py::test_dashboard_no_placeholder_content` | `MV-DASH-03` |
| AC-34 | Full suite executes green | AC-8, UR-8 | `python integration_test.py` and `python -m unittest discover -s tests -p "test_*.py" -v` | — |
| AC-35 | Eight required scenarios each have a passing test | AC-8, UR-8 | See mapping below the table | — |
| AC-36 | Dashboard starts on Windows PowerShell; endpoints 200 | AC-9, UR-9 | `tests/test_dashboard_api.py::test_local_server_endpoints` (in-process server) | `MV-PS-01` |
| AC-37 | Demo runs on Windows PowerShell, no key, no external calls | AC-9, UR-7, UR-9 | `tests/test_provider_adapter.py::test_mock_requires_no_api_key` | `MV-PS-02` |
| AC-38 | Existing evidence byte-identical; live ledger verifies | AC-10, UR-1 | `tests/test_preservation.py::test_baseline_evidence_byte_identical` | `MV-BASE-01` |
| AC-39 | Backup before modifying security-critical files | UR-1 | — | `MV-SAFE-01` |
| AC-40 | Legacy + new optional fields verify; optional-field tamper detected | UR-1, AC-6 | `tests/test_ledger_compat.py::test_legacy_and_new_records_verify`, `::test_optional_field_tamper_detected` | `MV-BASE-01` |
| AC-41 | 005B files unchanged; failure preserved in docs/UI | AC-10, UR-1, UR-3 | `tests/test_preservation.py::test_005b_files_unchanged` | `MV-CLAIMS-01`, `MV-BASE-01` |
| AC-42 | README + architecture docs updated; PowerShell; no paid deps; no push | UR-9 | — | `MV-DOC-01` |
| AC-43 | Default mock only; external blocked; demo needs no key | UR-7 | `tests/test_provider_adapter.py::test_mock_requires_no_api_key`, `::test_external_call_blocked_without_explicit_approval` | `MV-PS-02` |
| AC-44 | Approved HTTP adapter roundtrip via loopback test server | UR-7 | `tests/test_provider_adapter.py::test_http_adapter_roundtrip_local_server` | — |
| AC-45 | Timeouts + sanitized safe errors; provider-error alert | UR-7, UR-5 | `tests/test_provider_adapter.py::test_timeout_enforced`, `::test_errors_sanitized_and_provider_alert_emitted` | — |

**AC-35 scenario → test mapping (8 required scenarios):**

| Required scenario | Passing automated test(s) |
|---|---|
| Normal response | `tests/test_integration_monitoring.py::test_normal_run_zero_alerts` (plus AC-03/04/05 unit tests) |
| Behavioral degradation | `tests/test_behavioral_monitor.py::test_ttr_baseline_preserved_and_alerts` (plus AC-13/14/15/16) |
| Latency degradation | `tests/test_latency_monitor.py::test_throttled_latency_alert_explains_rule` (plus AC-08/09/10) |
| Quality degradation | `tests/test_quality_monitor.py::test_factual_correctness_failure_alert` (plus AC-19/20) |
| Combined degradation | `tests/test_integration_monitoring.py::test_combined_degradation_emits_all_domain_alerts` |
| Provider failure | `tests/test_provider_adapter.py::test_timeout_enforced`, `::test_errors_sanitized_and_provider_alert_emitted` |
| Ledger integrity | `integration_test.py::IntegrationTests` (all 9), `tests/test_ledger_compat.py::test_tamper_new_monitoring_record_detected` |
| Dashboard/API consistency | `tests/test_dashboard_api.py::test_api_reflects_persisted_data` |

---

## 9. Manual verification procedures

**MV-BASE-01 — Evidence baseline & live verification (PowerShell).**
Before any change: `Get-FileHash evidence_ledger.jsonl,evidence_ledger.anchor.json,evidence_ledger.key,experiment_005b_full_metrics.json,experiment_005b_full_results.csv -Algorithm SHA256 | Export-Csv baseline_hashes.csv -NoTypeInformation` and `Get-Content evidence_ledger.jsonl -TotalCount 6 -Encoding UTF8 | Set-Content baseline_first6.jsonl -Encoding UTF8` (store these outside the app data; hashes only, never print key bytes).
After changes: `python -c "from evidence_ledger import EvidenceLedger; print(EvidenceLedger('evidence_ledger.jsonl', create=False).verify_chain())"` → `(True, [], [])`; `Compare-Object (Get-Content baseline_first6.jsonl -Encoding UTF8) (Get-Content evidence_ledger.jsonl -TotalCount 6 -Encoding UTF8)` → no differences; `Get-FileHash evidence_ledger.key,experiment_005b_full_metrics.json,experiment_005b_full_results.csv -Algorithm SHA256` matches baseline.

**MV-SAFE-01 — Backup before security-critical edits (PowerShell).**
Before editing `evidence_ledger.py` or touching ledger/key/anchor/integrity paths: `New-Item -ItemType Directory -Force backups\pre_007 | Out-Null; Copy-Item evidence_ledger.py,evidence_ledger.jsonl,evidence_ledger.anchor.json,evidence_ledger.key backups\pre_007\` then compare `Get-FileHash backups\pre_007\*` against the live originals. Keep `backups\pre_007` private (it contains `.key`); record only paths and hashes in the report.

**MV-PS-01 — Dashboard startup smoke test (PowerShell).**
`Start-Process python -ArgumentList 'dashboard.py'`; wait ~2 s; `Invoke-WebRequest http://127.0.0.1:8000/ -UseBasicParsing | Select-Object StatusCode` → 200; `Invoke-WebRequest http://127.0.0.1:8000/api/status -UseBasicParsing | Select-Object StatusCode, Content` → 200 JSON; stop the server (Ctrl+C in its console).

**MV-PS-02 — Demo run smoke test (PowerShell, approved target only).**
Run `python demo.py` in the project directory (or on an isolated copy per Q2) with no API key env var set; confirm `$LASTEXITCODE` is 0, output contains no real-provider call, new records are labeled `synthetic` (or equivalent persisted source label), and ledger verification printed is valid.

**MV-DASH-01 — Desktop visual check (1280×800).** Open `http://127.0.0.1:8000` in a desktop browser at 1280×800: all eight required views are visible and populated from persisted data, charts have labels/legends, real-vs-synthetic labels visible, no clipped text, no page-level horizontal scroll, no failed network requests to external origins.

**MV-DASH-02 — Mobile visual check (360×740).** Same URL in responsive mode at 360×740: content stacks, tables/charts are contained (internal scrolling allowed), no page-level horizontal scroll, no overlapping or off-screen controls/text.

**MV-DASH-03 — Polish and honest-state checklist.** Check populated-valid, empty-data, and invalid-ledger (on a copy) states: consistent typography/palette/spacing, clear heading hierarchy, explicit empty / unevaluated / unverified states, no lorem/TODO/placeholder content, no fake "verified/healthy" badge on the invalid copy, and legible chart labels.

**MV-CLAIMS-01 — Wording review.** Search and review `README.md`, `docs/ARCHITECTURE.md`, `dashboard.py`, and alert texts, e.g. `Select-String -Path README.md,docs\ARCHITECTURE.md,dashboard.py -Pattern 'generaliz','proven','proves','proof of substitution'`: confirms (a) no claim that demo latency thresholds/baselines generalize to real APIs, (b) no claim that anomaly detection proves model substitution or identity, (c) 005B compression detection is still described as failed (`swap_detection_rate` 0.0).

**MV-DOC-01 — Documentation review.** Read `README.md` and `docs/ARCHITECTURE.md`: all Experiment 007 components, alert rules, configuration/thresholds, demo calibration, evaluated-vs-unevaluated quality, mock-vs-real adapter approval, and limitations are documented; every listed command is PowerShell-valid; `pyproject.toml` still shows no paid dependencies; no GitHub push or deploy occurred.

---

## 10. Risks, constraints, and Definition of Done

### Constraints
- Python ≥ 3.11, standard library only; no paid dependencies; no `pip install` required.
- Windows + PowerShell commands (`Invoke-WebRequest`, `Get-FileHash`, `Start-Process`); no bash-only instructions.
- No GitHub push/deploy; workspace is not a git repository.
- Existing HMAC-key + local-anchor threat model is unchanged: not third-party attestation, single writer, key and anchor stored locally; the dashboard must not overstate what verification proves.
- No outbound provider traffic in default runs, tests, or demo; loopback test servers only.
- Do not modify the 6 existing ledger records, key, anchor (except normal append-driven anchor update on an approved target), `experiment_005b_*` files, or `docs/EXPERIMENT_007_FRS.md` requirements.

### Risks and mitigations
| Risk | Mitigation |
|---|---|
| Integrity alert cannot be written to a ledger that fails verification (Q1), conflicting with literal AC-6 "all alerts in ledger" | Keep append refusal; surface integrity alert via alert object + dashboard/API; get explicit decision on Q1 before claiming full AC-6 for integrity events. |
| Running demo/tests against live ledger appends records, changes anchor, or risks loss | Tests use temp ledgers; snapshot baseline (`MV-BASE-01`); demo/monitoring verification on isolated copy unless Q2 approved; backup first (`MV-SAFE-01`). |
| Legacy `quality_score` 0.0 on historical normal records misread as new quality failures | Do not edit/recompute; label legacy score distinctly; new probe results separate (A-04, Q5). |
| Sensitive key copied during backup | Private backup directory, hashes only in reports, never log/print/commit key bytes. |
| Threshold miscalibration creates false alerts or misses throttling | Configurable thresholds; demo calibration from normal synthetic observations; tests cover ~0.1 s silent and ~2.5 s alerting; no real-API generalization claim. |
| Timing flakiness on Windows (real sleeps of 0.1–2.5 s) | Unit tests use injected/deterministic latency values with explicit tolerance; mock-mode integration uses the existing durations; assertions target calibrated demo bounds, not exact equality. |
| Scope creep (fixing 005B detector, external anchoring, live scheduling) | Explicitly out of scope (§2.2); 005B files frozen; docs preserve failure finding. |
| Default quality probe returns 1.0 for unknown prompts, inflating "pass" | Known-outcome deterministic probes only; unevaluated responses explicitly labeled, never counted as pass (AC-22). |
| "Polished/responsive" is subjective | Operationalized in AC-32/AC-33 with named visual checks plus automated markup proxies. |

### Definition of Done
- [ ] All 45 ACs (AC-01…AC-45) verified with recorded evidence (test output or manual check record).
- [ ] `python integration_test.py` passes (9 existing tests) and `python -m unittest discover -s tests -p "test_*.py" -v` exits 0 after any fixes and reruns.
- [ ] `MV-BASE-01` passes: first 6 ledger lines byte-identical, key and 005B files hash-identical, live `verify_chain()` true.
- [ ] `MV-SAFE-01` backup exists and matches pre-change hashes.
- [ ] `MV-PS-01`, `MV-PS-02`, `MV-DASH-01…03`, `MV-CLAIMS-01`, `MV-DOC-01` completed and recorded.
- [ ] `README.md` and `docs/ARCHITECTURE.md` updated; no paid dependencies; no GitHub push/deploy.
- [ ] Open questions Q1–Q6 dispositioned/approved; final report states what changed, commands run with results, and what was not verified.

---

**Approval requested.** This FRS is a draft derived only from the supplied requirements and read-only repo inspection. Please confirm or correct Q1–Q6 (especially Q1 integrity-alert persistence and Q2 live-ledger appends) and approve before implementation begins.
