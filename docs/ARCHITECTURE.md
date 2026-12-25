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

Dashboard SVG charts derive from persisted records only after ledger verification succeeds. A failed verification suppresses plotted points and reports `UNVERIFIED`. The local anchor remains stored beside the ledger and therefore is not an independently trusted anchor.
