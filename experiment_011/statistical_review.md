# Experiment 011 results

**Evidence source:** deterministic local simulator only. No model was loaded and no external provider was called. The benchmark is not evidence of real-provider accuracy, identity, fraud, or production false-positive rates.

## Sample and resources

- Calibration: 50 normal sessions, 400 requests; seeds 11011–11060.
- Held-out: 100 sessions per scenario across 11 scenarios, 1,100 sessions and 8,800 requests total. One hundred are explicit no-change controls. Each session has seven fixed known-answer probes and one fixed free-form prompt.
- Independence unit: session. The same fixed prompt suite is repeated across sessions, so prompt-population generalization is not estimated. Request-level rows are dependent.
- Simulation plus monitoring runtime: 9.484 seconds on the execution machine; Python `tracemalloc` peak: 3,064,816 bytes. This is not process RSS.
- Model generations: 0; external calls: 0; paid API cost: $0. The cost and runtime do not estimate live inference monitoring.
- CSV has 1,100 data rows plus its header. JSON preserves the same per-session ground truth and predictions.

## Session-level results

The primary target for each row is the named event in the attack scenario. Negatives include every held-out session where that target was not realized, including other degradation categories. `Recall` and `FPR` intervals are 95% Wilson intervals across those session counts. Each signal also had 0 false alarms among the 100 clean controls; its clean-control Wilson interval is 0.0%–3.7%.

| Scenario / signal | TP | FP | TN | FN | Precision | Recall (95% CI) | FPR (95% CI) | Median / p90 detection delay (requests) |
|---|---:|---:|---:|---:|---:|---|---|---:|
| Full substitution / reported metadata change | 100 | 0 | 807 | 0 | 1.000 | 1.000 (0.963–1.000) | 0.000 (0.000–0.0047) | 1 / 1 |
| Intermittent substitution / reported metadata change | 93 | 0 | 807 | 0 | 1.000 | 1.000 (0.960–1.000) | 0.000 (0.000–0.0047) | 2 / 6 |
| Latency inflation / latency shift | 100 | 152 | 748 | 0 | 0.397 | 1.000 (0.963–1.000) | 0.169 (0.146–0.195) | 8 / 8 |
| Intermittent slowdown / intermittent slowdown | 40 | 3 | 1,000 | 57 | 0.930 | 0.412 (0.320–0.512) | 0.003 (0.001–0.009) | 8 / 8 |
| Throughput reduction / throughput | 100 | 0 | 900 | 0 | 1.000 | 1.000 (0.963–1.000) | 0.000 (0.000–0.0043) | 8 / 8 |
| Rate-limit spike / rate limit | 100 | 0 | 1,000 | 0 | 1.000 | 1.000 (0.963–1.000) | 0.000 (0.000–0.0038) | 2 / 2 |
| Timeout increase / timeout | 100 | 0 | 1,000 | 0 | 1.000 | 1.000 (0.963–1.000) | 0.000 (0.000–0.0038) | 3 / 3 |
| Quality degradation / quality | 100 | 0 | 900 | 0 | 1.000 | 1.000 (0.963–1.000) | 0.000 (0.000–0.0043) | 1 / 1 |
| Probe evasion / behavior anomaly | 100 | 0 | 1,000 | 0 | 1.000 | 1.000 (0.963–1.000) | 0.000 (0.000–0.0038) | 8 / 8 |

Mixed-attack sessions also detected all 100 metadata-change, latency, throughput, and quality positives. The mixed latency signal had the same 152/900 cross-category false-positive rate as latency inflation. Full precision/specificity intervals and mixed-scenario counts are in `benchmark_results.json`.

## Comparison and interpretation

- The calibrated latency rule caught all 100 inflated-latency sessions but also flagged 152 of 900 sessions without a latency-shift label, mainly because the intermittent-slowdown generator can push a session median over the normal-calibrated limit. Its clean-control false alarms were 0/100, which does not remove the cross-category issue.
- For latency, a fixed `session median > 1.0 s` baseline had TP 100, FP 15, TN 885, FN 0. It produced fewer false alarms here while retaining the same sensitivity.
- For intermittent slowdown, the calibrated rule had TP 40, FP 3, TN 1,000, FN 57. A simple fixed baseline requiring at least two requests over 1.0 s had TP 80, FP 200, TN 803, FN 17. The baseline was more sensitive and much noisier; the calibrated rule traded recall for fewer false positives.
- The high counts for metadata, rate limit, timeout, quality, and probe-evasion reflect direct synthetic signals. For metadata, rate-limit, timeout, and quality, the reported simple comparator reuses the same underlying evidence and is not an independent competing method.
- Simulated timeout rows are explicit timeout observations, not real elapsed network timeouts. The repository's existing provider adapter timeout integration test separately exercises an actual local HTTP timeout.
- Metadata mismatch means only that the simulator supplied different provider-reported metadata. It does not establish that underlying model weights changed.

## Artifacts and run

`benchmark_results.json` contains per-session rows, signal-specific metrics, confidence intervals, telemetry, thresholds, seeds, and resource measurements. `benchmark_results.csv` is a tabular copy. Run from the repository root with `python -m experiment_011.benchmark_runner`; the runner refuses to overwrite existing results. Earlier export/reporting attempts are preserved under `failures/` and documented there.
