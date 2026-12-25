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

## Experiment 012 independent evidence verification

Experiment 012 reads and verifies the existing local HMAC ledger, then exports a separate privacy-filtered bundle of canonical records. Each record is bound into a SHA-256 hash chain. An Ed25519 signature covers a checkpoint that binds the chain head, record count, record-file digest, and manifest digest. A standalone verifier accepts a separately supplied trusted public key; an optional independently held checkpoint is required to detect rollback or truncation against a newer known state. The private signing key, HMAC secret, and local anchor are not included in the portable bundle.

This design authenticates a signed export and its internal consistency. It does not establish that source observations are truthful, the records complete, or provider/model identity exact. See `experiment_012/` for the frozen protocol, deterministic adversarial fixtures, results, trust assumptions, and limitations. Experiment 012 is separate from the production monitor and does not change the dashboard or detector rules.

## Experiment 013 reliability study and judge demo

Experiment 013 keeps its matched TTFB and throughput rules separate from the production monitoring pipeline. Its frozen runner compares them with the unchanged Experiment 011 implementation and fixed baselines on disjoint calibration and held-out sessions. Scenario labels stay outside detector inputs. The local judge dashboard can choose or randomize a simulator scenario, displays the actual observations and explanations, and uses Experiment 012's exporter/verifier to create and verify signed evidence. It binds to loopback only. All results remain synthetic; missing probe coverage does not prove evasion intent, and provider-reported metadata does not prove model identity. See `experiment_013/` for the full protocol, benchmark outputs and limitations.
