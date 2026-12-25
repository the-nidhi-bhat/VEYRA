# Experiment 008 architecture and verification

`MonitoringPipeline` coordinates provider calls, behavioral heuristics, a demo-calibrated latency baseline, deterministic quality probes, and `AlertEngine`. Every observation and its alert evidence is appended to the authenticated JSONL ledger. The dashboard reads that ledger on every request and reports the live integrity result; it never invents a healthy or verified state.

Latency calibration is intentionally local and synthetic for the demo. It is not a general API performance threshold. Behavioral findings are heuristic indicators, not proof of model substitution. Responses without a matching deterministic probe remain unevaluated.

Run on Windows PowerShell:

```powershell
python -m unittest discover -s tests -v
python integration_test.py
python dashboard.py
```

Experiment 008 uses `python experiment_008.py`. It freezes a latency threshold from 40 synthetic calibration samples and evaluates seven categories with 40 positive and 40 matched control cases per category. Output is synthetic detector testing only, not evidence of model generalization. The original invalid output set is retained in `experiment_008_historical/invalid_initial_outputs/`; valid reruns are written to the ignored `experiment_008_results/` directory.

Experiment 011 is isolated in `experiment_011/`. Its session monitor consumes structured client-visible observations, calibrates session telemetry from a disjoint normal set, and runs local exact-reference quality checks. The frozen behavioral fingerprinter remains an anomaly signal. Provider-reported metadata mismatches are labeled as change evidence, not identity proof; behavior-only deviations return insufficient evidence. A deterministic simulator keeps labels in the benchmark runner rather than observation objects. Optional evidence writes use the existing `EvidenceLedger` and its local key/anchor behavior. The Experiment 011 loopback dashboard reads persisted nested records and suppresses chart data after failed ledger verification. It does not alter the root dashboard, evidence ledger policy, keys, or prior experiment results.

Dashboard SVG charts derive from persisted records only after ledger verification succeeds. A failed verification suppresses plotted points and reports `UNVERIFIED`. The local anchor remains stored beside the ledger and therefore is not an independently trusted anchor.
