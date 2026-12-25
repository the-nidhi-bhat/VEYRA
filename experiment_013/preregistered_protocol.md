# Experiment 013 preregistered protocol

**Freeze status:** this protocol is committed before Experiment 013 held-out benchmark execution. Experiment 011 outputs are historical and will not be edited or used to tune new rules. Experiment 013 evaluation uses new seeds and new simulator sessions.

## Questions and primary outcomes

1. Does task- and concurrency-matched TTFB calibration reduce cross-scenario false alarms for latency inflation while retaining sensitivity to broad latency inflation?
2. Does a request-level matched TTFB outlier count improve intermittent-slowdown recall over the frozen Experiment 011 rule without an unacceptable increase in cross-scenario false alarms?
3. How do the new rules compare with the unchanged Experiment 011 monitor and simple fixed-threshold baselines on independent generated sessions?

The two co-primary outcomes are session-level (a) latency-shift cross-scenario FPR among sessions with no evaluator-labeled broad latency shift and (b) intermittent-slowdown recall among sessions where at least two slowdown events were realized. Report sensitivity, specificity, precision and FPR with TP/FP/TN/FN for both. All other signal metrics are secondary and remain separately labeled.

## Independence, prompts and load

One seeded simulator session is the independent analysis unit. Each session contains seven known-answer requests and one free-form request. Repeated requests within a session are not independent samples. Four prompt-suite variants and concurrency levels 1, 4 and 8 are balanced across session seeds. Session-level Wilson 95% intervals are conditional on this generator and prompt-suite mix; per-suite results are reported to show prompt dependence. They are not production population estimates.

## Data separation and seeds

- Calibration set: 240 normal sessions, seeds `13000` through `13239`, with no attack labels used for fitting.
- Held-out evaluation: 120 sessions for each of 11 scenario labels, 1,320 sessions total. Seeds are `1,013,000 + 200 * scenario_index + session_index`, with scenario order frozen in `benchmark_runner.py` and `session_index` from 0 through 119.
- Calibration and held-out seed ranges are disjoint. Prompt suites and concurrency strata are assigned deterministically from each session seed.
- The benchmark runner holds evaluator ground truth outside each observation and passes only client-visible observations to detectors.
- Detector constants, scenario strengths, simple-baseline cutoffs and metric definitions are fixed in this protocol and implementation before the held-out benchmark is run. Held-out results must not change these rules.

## Frozen detector comparison

1. **Experiment 011 baseline:** use the existing `SessionTelemetryMonitor` algorithm unchanged, calibrated only on the new 240-session Experiment 013 calibration set. This is an implementation comparison on new sessions, not a reanalysis of Experiment 011's held-out rows.
2. **Matched TTFB detector:** calibrate a median and scaled MAD (`1.4826 * MAD`) for each task ID and concurrency stratum using calibration observations. The upper bound is median plus four scaled MADs, with a minimum radius of 0.03 seconds. Require at least six valid TTFB values per eight-request session. Broad latency shift is flagged when at least four of eight request TTFB values exceed their matched bound. Intermittent slowdown is flagged when at least two exceed, unless broad shift is already flagged. Below the coverage minimum, the result is inconclusive. The first request index reaching the relevant count is detection delay.
3. **Matched throughput detector:** derive output tokens divided by generation seconds per request, then compare each task/concurrency stratum with its calibration 10th percentile. Require at least five valid known-answer throughput values. Flag throughput reduction when at least four successful known-answer requests fall below their matched bound. Missing token or duration telemetry does not become zero throughput; below the coverage minimum, the result is inconclusive.
4. **Simple baselines:** session median successful total latency over 1 second; at least two requests over 1 second; fixed median successful known-answer throughput below 20 tokens/second; any explicit rate-limit/timeout event; provider metadata mismatch; and known-answer exact-reference failure/missing coverage. No threshold is fitted to held-out labels.
5. Metadata mismatch is reported as provider-reported discrepancy only. Quality failure and missing probe coverage are separate signals. No method may state exact model identity or provider fraud.

## Realism and observations

Normal sessions include seeded network jitter, session-level variability, response length variation, three concurrency strata, and a low rate of transient errors. Attack sessions preserve these normal variations and add the scenario-specific perturbation. Quality probes use the existing local reference suite. The prompt suite, load stratum, observations used by VEYRA, and ground-truth labels are separately exported so a judge can inspect both.

## Metrics and uncertainty

For every detector signal, calculate TP, FP, TN, FN from evaluator labels and predictions; precision, recall, specificity, and FPR; and Wilson 95% intervals for precision, recall and FPR where denominators are nonzero. Undefined denominators are `null` in JSON and blank in CSV. Report no-change-only FPR and cross-scenario FPR separately. Report median and 90th-percentile detection delay over detected positive sessions, prompt-suite-stratified metrics, alert counts, calibration counts, total runtime, Python-traced peak allocation and monetary cost. Request counts are descriptive and are not substituted for session counts.

## Environment boundary

No external provider, paid API or new model is used. The benchmark is synthetic and local. Results describe only this simulator and do not validate real-provider performance. The existing Experiment 008–012 result files, ledgers, anchors and keys are immutable inputs and must remain byte-identical.

## Stopping and preservation rules

Stop if ground-truth fields enter detector inputs, seed replay differs, calibration/evaluation overlap, an evaluation result is used to alter a rule, source evidence changes, a regression/security test fails, or the benchmark cannot preserve raw session output. Save benchmark failures separately; never overwrite Experiment 011 results. Any rule change after held-out evaluation requires a new protocol and a newly seeded independent holdout.

## Pre-evaluation amendment

Before any Experiment 013 held-out benchmark was run, a unit fixture showed that a four-scaled-MAD lower throughput bound was too permissive for the simulator's broad but bounded per-token generation-time distribution. Replace that throughput bound with the matched calibration 10th percentile. This keeps the 4-MAD TTFB rules, minimum sample coverage, scenario parameters, and all held-out seeds unchanged. The amendment was based only on calibration-distribution inspection and a deterministic rule unit test; no held-out session results or labels were accessed.
