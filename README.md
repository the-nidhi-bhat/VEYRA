# VEYRA — The Truth Behind Every Token

**Team Infinity ∞**

VEYRA is an experimental AI inference integrity monitor. It records observations from inference adapters and applies behavioral, latency, quality, and provider-error checks to help investigate changes in model-serving behavior.

## Problem and objectives

An inference service can change because of model updates, quantization, sampling, infrastructure, or ordinary output variation. A monitoring signal may help identify a change, but an output difference alone cannot establish which model produced it or prove provider fraud. VEYRA explores what can be measured locally, preserves evidence with tamper-evident checks, and reports the limits of each experiment.

Project objectives:

- Collect and inspect inference observations through a small adapter and monitoring pipeline.
- Detect selected behavioral, latency, quality, timeout, and provider-error conditions with explainable rules.
- Preserve local observations in an authenticated hash-chained ledger and show verification state in a read-only dashboard.
- Compare monitoring ideas with reproducible, explicitly labeled synthetic and local-model experiments.

## Implemented capabilities

- Python 3.11+ monitoring pipeline with mock and configurable HTTP adapters.
- Behavioral, latency, quality-probe, provider-error, and timeout checks with alert explanations.
- Local authenticated JSONL evidence ledger, local anchor verification, and append refusal after integrity failures.
- Read-only local dashboard with ledger-derived charts and an explicit unverified state.
- Deterministic unit, integration, ledger-tampering, timeout, and experiment-regression tests.
- Reproducible synthetic Experiment 008 runner and local CPU real-model Experiment 010 scripts.
- Experiment 012 privacy-filtered, hash-chained evidence bundles with Ed25519 checkpoints and a standalone verifier. This authenticates the exported bundle under a trusted key; it does not establish that model/provider claims are true.

The ledger key and anchor are local artifacts. Since they are stored on the same machine by default, they do not provide independent attestation against a privileged attacker. The system is a research prototype, not production-certified monitoring.

## Research status and results

Research files present in this checkout cover Experiment 005B, Experiments 007–010, the post hoc Experiment 010B diagnosis, and the local simulator implementation for Experiment 011. Source records for other experiment numbers are not present here. Existing results and historical outputs are retained; the README does not reinterpret them.

- **Experiment 005B:** a 30-sample-per-model behavior-only pilot. The preserved metrics report a 0.0 false-alarm rate and 1.0 swap detection rate for its TTR rule, while its compression-ratio rule reported 0.0 for both. This small pilot is not a production estimate.
- **Experiment 008:** balanced synthetic tests with 40 calibration observations and, per scenario, 40 positive and 40 normal controls. The frozen threshold detected the obvious behavior, latency, quality, combined, provider-error, and timeout cases in this synthetic setup, but missed all subtle-behavior cases. Synthetic outcomes do not establish real-model performance. The earlier invalid output set remains separately labeled as historical.
- **Experiment 009:** audited the existing baseline and diagnosed the subtle-change miss without changing production detector rules. Its results are synthetic and diagnostic.
- **Experiment 010:** compared two quantizations of one local Qwen2.5-0.5B-Instruct checkpoint. Distributional Jensen–Shannon distance and output-length delta detected 0/40 Q4→Q8 comparisons at thresholds calibrated from same-quantization controls. Frozen VEYRA behavior rules detected 12/40 positive pairs and alerted on 13/40 same-model controls (recall 0.30, false-positive rate 0.325). The 20 held-out prompt clusters are a small, clustered sample. These findings neither prove Q4 and Q8 identical nor establish model identity or provider misconduct.
- **Experiment 010B:** post hoc feature diagnostics on those same outputs. A punctuation-density difference had the strongest exploratory AUC (0.569; prompt-cluster bootstrap 95% interval 0.474–0.663), which includes chance-level separation. No expanded feature establishes a reliable detector; the same 20 held-out clusters remain the evidence base.
- **Experiment 011:** extends monitoring with provider-reported identity metadata discrepancy, session-level robust latency/TTFB and throughput telemetry, explicit rate-limit/timeout events, a seven-task exact-reference quality suite, alerts, and optional integration with the existing authenticated ledger. Its preregistered evaluation is a deterministic local simulator with 50 calibration sessions and 100 sessions per scenario. It uses no real model or external provider; its metrics describe only the simulator and do not support production false-positive, exact identity, or fraud claims. See `experiment_011/` for the frozen protocol, raw session results, and limitations.
- **Experiment 012:** adds a separate signed evidence export and offline verifier for locally HMAC-verified ledger data. In deterministic fixtures, 14/14 declared malformed/tampered cases were rejected; this is fixture coverage, not a real-world attack success estimate. A valid 48-record bundle was accepted, and a forged history made with a simulated compromised signing key was rejected only when compared with a separately held prior checkpoint. Without independent checkpoint custody, the forged history verified. See `experiment_012/` for protocol, outputs, security review, and limitations.
- **Experiment 013:** compares the unchanged Experiment 011 rules with task/concurrency-matched telemetry rules on 1,320 newly generated synthetic sessions. On that new simulator mix, the matched latency rule retained 240/240 detections and reduced cross-scenario false positives from 44 to 22. The matched intermittent-slowdown rule detected 67/89 sessions with at least two realized slow requests and had 0/1,231 cross-signal false alarms. Missing-probe signals cannot establish evasion intent. These are simulator results only; the original Experiment 011 metrics remain unchanged. See `experiment_013/` for raw sessions, frozen protocol, uncertainty, red-team findings, and judge demo.

Experiment 010’s model weights, inference runtime, local progress checkpoint, and runtime logs are excluded from publication. Its manifest records upstream revisions and file hashes; reproduce only after obtaining the authorized files from their upstream sources and verifying those hashes. Detailed protocols, result tables, failures, and limitations are in each experiment directory.

## Architecture

```text
Provider adapter → Monitoring pipeline → Behavioral / latency / quality checks
                           ↓
                 Authenticated local ledger → Read-only dashboard
```

The monitoring pipeline coordinates provider calls and checks, then appends observations and alert evidence to the local ledger. The dashboard reads persisted records and reports verification status; it suppresses verified-data charts when ledger verification fails. Behavioral flags are heuristics and are not identity proofs.

## Local setup

Requirements: Windows 10 or later, PowerShell, and Python 3.11 or later. The core project uses only the Python standard library.

```powershell
git clone https://github.com/the-nidhi-bhat/VEYRA.git
cd VEYRA
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

No package installation is needed for monitoring tests or the local demo. The demo uses synthetic observations and creates local ledger artifacts. Keep generated keys, anchors, and evidence ledgers private; `.gitignore` excludes them.

## Tests and demo

Run the monitoring suite and security integration suite from the project root:

```powershell
python -m unittest discover -s tests -v
python integration_test.py
```

Run the synthetic demo and dashboard in separate PowerShell windows:

```powershell
python demo.py
python dashboard.py
```

Open `http://127.0.0.1:8000`. Do not expose this local development dashboard to an untrusted network.

## Reproducing research

Run the Experiment 008 synthetic benchmark:

```powershell
python experiment_008.py
```

Run Experiment 011's standard-library simulator benchmark, local demo, and loopback dashboard:

```powershell
python -m experiment_011.benchmark_runner
python -m experiment_011.demo
python -m experiment_011.dashboard
```

The Experiment 011 demo writes private local ledger/key/anchor files under the system temporary directory. The benchmark refuses to overwrite existing result files. Its generated results must be interpreted only under the scope and limitations in `experiment_011/`.

The valid published Experiment 008 outputs are retained in `experiment_008_results/`; the earlier invalid outputs are in `experiment_008_historical/invalid_initial_outputs/` and labeled as historical.

Experiment 010 requires its exact Qwen GGUF model files and a compatible llama.cpp CPU runtime. The binaries are intentionally not in this repository. Follow `experiment_010/model_manifest.json` and the protocol files, place authorized artifacts in the ignored local `experiment_010/models/` and `experiment_010/runtime/` folders, then run:

```powershell
python experiment_010\run_experiment.py
python experiment_010\postprocess_results.py
```

The scripts verify model hashes and use bounded local inference. Runtime logs and the progress checkpoint are local execution artifacts and are not part of the published result set.

## Limitations and roadmap

VEYRA uses narrow heuristics and small exploratory datasets. Natural sampling variation can trigger alerts, and subtle changes can be missed. The local anchor and key do not establish an independently trusted chain of custody. Experiment 010 tests only quantization changes in one small checkpoint under one local runtime and prompt set. No production-grade false-positive rate, exact model identity, or fraud detection claim is supported.

Next research work should validate the frozen rules with authorized representative provider data, independent prompt and time clusters, and calibration uncertainty before making production-rate claims. Any new model downloads require explicit approval and source, license, and hash verification. Experiment 014 has not started.
