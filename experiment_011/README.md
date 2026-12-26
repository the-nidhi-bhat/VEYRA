# VEYRA Experiment 011

Experiment 011 adds an isolated monitoring prototype for client-visible provider metadata, request latency and time-to-first-token, token throughput, rate-limit/timeout events, deterministic known-answer quality checks, behavior anomalies, alerts, and optional writes through VEYRA's existing authenticated local evidence ledger.

The model-change interface has exactly three outcomes: `change evidence detected`, `no change evidence detected`, and `insufficient evidence`. A provider metadata discrepancy is evidence of a reported metadata mismatch. Behavior alone yields at most insufficient evidence. Neither result proves exact model identity, provider fraud, or malicious substitution. The existing behavioral fingerprinter is imported without algorithm changes.

## Reproduce

Python 3.11+ and the standard library are sufficient. No model, runtime, package, or network access is required.

```powershell
python -m unittest tests.test_experiment_011 -v
python -m experiment_011.benchmark_runner
python -m experiment_011.demo
python -m experiment_011.dashboard
```

The benchmark writes `benchmark_results.json` and `benchmark_results.csv` and refuses to overwrite existing outputs. The small checkpoint `benchmark_progress.local.json` is local execution state. The demo writes its authenticated ledger, key, and anchor under the system temporary directory at `veyra-experiment-011-demo/`; these are private local artifacts. The dashboard binds only to loopback at `http://127.0.0.1:8011` and reads persisted ledger records. If verification fails, it displays `UNVERIFIED` and suppresses charts.

## Evidence boundary

The evaluation is a deterministic simulator exercise. It includes 50 independent calibration sessions and 100 sessions for each of eleven scenarios, with seven known-answer tasks and one free-form prompt per session. Labels are held outside detector inputs. The unit is a session; repeated requests are dependent. Results measure whether this code responds to the simulator's specified conditions, not general provider/model detection performance. See `evaluation_protocol.md` for the frozen rules, seeds, comparisons, and uncertainty limits.

Files `threat_model.md`, `requirements_matrix.md`, `evaluation_protocol.md`, `benchmark_results.*`, `statistical_review.md`, and `limitations.md` record scope and evidence. No production detector, key-management policy, or old experiment result is replaced by this experiment.
