# Experiment 014 local performance results

Measurements were taken on 2026-12-25 using Python 3.11.9 on the local Windows 10 environment. The run used the synthetic provider and one seeded, honest Experiment 013 simulator session. It made zero external API calls and downloaded zero models. Raw measurement data and the runnable script are `performance_measurement.json` and `measure_local.py`.

| Operation | Samples | Median | P95 / result |
|---|---:|---:|---:|
| App plus HTTP server startup | 1 | — | 0.0653 s |
| `/api/status` | 30 | 17.43 ms | 36.21 ms |
| Synthetic monitored request | 10 | 265.23 ms | 274.30 ms |
| Verified ledger snapshot | 30 | 3.81 ms | 12.35 ms |
| Signed export of 10 records | 1 | — | 0.4813 s; 3,659-byte ZIP |
| Signed bundle verification | 10 | 8.29 ms | 31.57 ms |
| Altered-copy test and rejection | 1 | — | 79.92 ms |
| Judge demo, including matched detector calibration and standalone verifier subprocesses | 1 session / 8 observations | — | 2.502 s |

Windows process working set was 34,635,776 bytes after startup, 35,131,392 bytes before export, and 38,440,960 bytes after all work. Peak Python-traced allocation during export was 358,140 bytes. RSS and `tracemalloc` measure different things; the latter excludes native allocations and child-process memory. Results are one local run, not service-level performance guarantees. Timings are sensitive to background load and filesystem state.

Reproduce from the project root after the pinned dependency is installed:

```powershell
.\.venv\Scripts\python.exe experiment_014\measure_local.py
```

The script creates temporary demo state and closes its loopback server in a `finally` block. It does not write to historical experiment outputs.
