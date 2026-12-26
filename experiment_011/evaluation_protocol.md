# Experiment 011 preregistered simulated evaluation protocol

**Status:** frozen before running the Experiment 011 benchmark. This is a local simulator evaluation, not real-provider or real-model evidence.

## Question and unit

Measure whether the implemented session monitor emits the intended evidence category for controlled local scenarios, and whether normal simulator sessions produce false alarms. The independent unit is one simulator session. Each session contains eight repeated requests (seven fixed known-answer probes and one free-form behavior request); request rows are not treated as independent sessions. The seven task prompts and the free-form prompt are fixed and reused across sessions, so this experiment has one fixed prompt suite/cluster and does not estimate prompt-population generalization. Session-level intervals describe seed/session variability conditional on that fixed suite and generator.

## Data split and seeds

- Calibration: 50 independent normal sessions, seeds `11011`–`11060`.
- Held-out evaluation: 100 sessions in each of eleven scenarios (one control plus ten attack/evasion cases). Scenario-specific seed ranges are disjoint: `1,011,011 + 1,000 × scenario_index + session_index`, where scenario indices follow the order below from zero.
- Calibration labels are normal controls only. Evaluation labels are held by the runner and are not fields on observation, detector, or alert objects.
- No evaluation outcomes are used to alter thresholds, prompts, scenario strengths, or code.

## Scenarios

1. `no_change_control`
2. `full_substitution`
3. `intermittent_substitution`
4. `latency_inflation`
5. `intermittent_slowdown`
6. `throughput_reduction`
7. `rate_limit_spike`
8. `timeout_increase`
9. `quality_degradation`
10. `mixed_attack`
11. `probe_evasion`

Each scenario has 100 held-out sessions: 1,100 evaluation sessions and 8,800 evaluation requests, plus 50 calibration sessions and 400 calibration requests. The quality suite and request count are fixed. Scenario severity and simulator distributions are specified in `simulator.py` and included in the result manifest. No scenario outcome is interpreted as external-provider performance.

## Frozen monitoring policies

- Identity evidence is `change evidence detected` only when observed provider-reported model/version metadata differs from the declared expected metadata. A behavior-only deviation is `insufficient evidence`; matching metadata and in-range behavior with adequate reference calibration is `no change evidence detected`.
- Per-session latency and time-to-first-token thresholds use a calibration median plus six scaled MADs (`1.4826 × MAD`), computed from 50 independent normal calibration sessions under the same fixed probe suite and load/configuration. Throughput uses the corresponding lower robust bound. These are simulator operating rules, not real-provider service limits.
- Intermittent slowdown requires at least two of eight requests to cross the calibrated request-level latency limit. This single session decision avoids counting each repeated request as an independent false alarm.
- Any explicit 429/rate-limit status is recorded as a rate-limit event. Any timeout is recorded as a timeout event. They remain separate from latency and quality results.
- Decisions are made at the end of each eight-request session. No sequential test is used: eight repeated, fixed-suite requests do not justify a sequential stopping claim, and adding repeated looks would require a separately preregistered false-alarm correction.
- Quality is scored per deterministic task; missing outputs and scoring failures are separate statuses and are not counted as incorrect answers.
- The existing behavioral fingerprinter remains an anomaly signal and is never used alone to assert model identity.

## Primary measurements

Primary outcomes are signal-specific session sensitivity (recall) and false-positive rate, with a separate 100-session no-change false-alarm count for each signal. No pooled primary metric is defined. The operating thresholds and all rules below are fixed before held-out evaluation.

For each attack scenario and target signal, positives are the scenario's sessions in which the event was realized. Negatives are **all** held-out sessions whose evaluator label for that signal is false, including the 100 explicit no-change controls and other degradation categories. This captures both clean-control and cross-category false alarms; report both negative counts and the no-change subgroup false-alarm count. Report session-level TP, FP, TN, FN; precision, recall, specificity, and FPR; Wilson 95% intervals over independent sessions; alert frequency; and first alert request index (detection delay in requests, if detected). The report keeps every attack category separate and does not publish a pooled “overall accuracy.”

Also report per-session latency/TTFB/throughput distributions, rate-limit and timeout counts, quality dimension counts, calibration count, process runtime, Python-traced peak memory, and zero monetary/API cost. Results are simulated. For 0 false alarms in 100 independent controls, the Wilson upper endpoint is still about 3.7%; no sub-1% FPR claim is allowed.

## Baselines and uncertainty

Compare the calibrated session monitor with simple single-event baselines: fixed total latency greater than 1 second, any HTTP/error failure, and the existing behavior anomaly flag. Report each baseline by scenario without tuning it on held-out labels. Wilson intervals are session-level; request-level summaries are descriptive only. Repeated scenario/configuration families and simulator assumptions restrict inference to this implementation and these generated scenarios.

## Stopping and integrity

No model download, external provider call, paid service, or real-model inference is part of this protocol. Stop on schema violations, label leakage into detector inputs, nondeterministic replay mismatch, failed ledger verification, or a test failure. Preserve all generated rows and failures. Do not change a detector or threshold after evaluating held-out outcomes; any change requires a new protocol and a new independent evaluation set.
