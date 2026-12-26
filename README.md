# VEYRA — The Truth Behind Every Token

**Team Infinity ∞ · Experiment 014 · Proposed release 1.0.0**

VEYRA is an experimental local AI inference integrity monitor for observing provider behavior and preserving reviewable evidence. It helps investigate serving changes with latency, output, quality, provider status, and configuration signals. A behavior signal cannot prove exact model identity, provider fraud, or intent.

## The problem

An inference service can change because of a model update, quantization, sampling, infrastructure, configuration, or ordinary output variation. Users need visibility into what their client observed and a way to preserve those observations. VEYRA collects selected signals, explains detector decisions, and exports signed evidence with explicit limits on what the evidence establishes.

## Current capabilities

- Local synthetic provider and configurable OpenAI-compatible HTTP adapter.
- Provider-reported metadata, request correlation, bounded response sizes, timeout and error classification, optional streaming, and bounded retries (zero retries by default).
- Latency, first-token time, throughput, provider status, quality probes, configuration changes, and explainable alerts when the available adapter supplies those measurements.
- One loopback application with overview, provider monitoring, anomaly investigation, evidence center, and a reproducible synthetic judge demo.
- Local authenticated ledger verification, Ed25519-signed privacy-filtered export, offline bundle verification, and an altered-copy check.
- Experiment 013 matched telemetry simulator, with ground truth held outside the detector result until the judge requests its reveal.
- Windows PowerShell launch and setup scripts; no paid API, model download, Docker, or cloud service is needed for the default demo. A first-time dependency installation still needs an approved package source unless the pinned dependency is already present.

The default application uses temporary local demo storage. Its synthetic calibration does not apply to an external provider. External calls are disabled unless the process is deliberately started with `-AllowExternal`, a compatible URL is configured, and the user confirms each request or 20-request calibration in the UI.

## Architecture

```text
Provider adapter
      ↓
Request observation → Monitoring pipeline → detector signals and explanations
      ↓                                      ↓
Authenticated local ledger ← alerts and measured telemetry
      ↓
Sanitized signed export → standalone verifier → dashboard evidence status
```

The integrated HTTP server and dashboard use Python’s standard library. Existing experiment modules remain available for their original benchmark and research workflows. The new app composes the provider adapter, monitoring pipeline, Experiment 013 simulator, and Experiment 012 exporter/verifier.

## Windows quick start

Requirements: Windows 10 or later, PowerShell, and Python 3.11 or later. From the repository root:

```powershell
.\start_veyra.ps1
```

The script creates the ignored `.venv` if needed and installs only the pinned `cryptography==51.0.1` dependency when it is absent. It starts the local application at `http://127.0.0.1:8765`. Press Ctrl+C in that window to stop it. No model or runtime is downloaded.

To prepare the development environment and run the tests:

```powershell
.\setup.ps1
```

For persistent local evidence, choose a data directory whose Windows ACL you have reviewed and pass it to the launcher. The default remains temporary demo storage:

```powershell
.\start_veyra.ps1 -DataDir (Join-Path $env:LOCALAPPDATA 'VEYRA\data')
```

For manual startup after setup:

```powershell
.\.venv\Scripts\python.exe -m veyra_app --port 8765
```

The server rejects non-loopback binds. Do not place it behind a public proxy or expose it to an untrusted network.

## Judge demo

1. Open **Provider monitoring**, leave **Local synthetic provider** selected, and use the exact known-answer probe prompt `Explain what photosynthesis is in two or three sentences.` Run the normal control. The UI records measured timing and an evaluated quality result. Arbitrary prompts may correctly be marked unevaluated.
2. Run another local observation with a changed claimed model or a degraded local mode. Inspect the result and its explanation under **Anomaly investigation**. An alert may not be emitted for every change.
3. Open **Judge demo** and run `honest_provider` as a negative control, then choose a scenario or use **Randomize behavior**. The simulator uses a fixed seed per run when one is provided; detector input does not include the evaluator label.
4. Review the returned observations, detector statuses, and explanation. Ground truth is revealed only after pressing its button.
5. Open **Evidence center**, create a signed evidence bundle, verify it, and run the altered-copy check. The check changes a copy; the original remains available.
6. Download the bundle, trusted public key, and checkpoint. Verify outside the running dashboard using the command below.

```powershell
Expand-Archive .\evidence-bundle.zip .\demo-output
python verify_evidence.py --bundle .\demo-output\evidence-bundle --trusted-key .\trusted-public.pem --checkpoint .\independent-checkpoint.json
```

The bundle signature proves integrity under the separately supplied public key and checkpoint. It does not prove provider claims, observation truth, completeness, or model identity. Keep signing keys and private local ledgers out of public repositories.

### Optional OpenAI-compatible endpoint

No endpoint is contacted by default. To enable one, set configuration in the current PowerShell process and explicitly launch with `-AllowExternal`:

```powershell
$env:VEYRA_OPENAI_COMPATIBLE_URL = 'http://127.0.0.1:9000/v1/chat/completions'
$env:VEYRA_MODEL = 'your-configured-model-name'
$env:VEYRA_API_KEY = 'your-secret-value'
.\start_veyra.ps1 -AllowExternal
```

Use only an endpoint you control or are authorized to access. The key is read from the named environment variable and is never written to the project configuration. External calls can incur provider charges. The user must also confirm the operation in the UI.

## Tests

The full test suite uses pytest; the security integration suite is a separate script. After `setup.ps1`:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe integration_test.py
```

The tests cover provider parsing and failure handling, monitoring regressions, signed export verification, ledger tampering and concurrency, API input bounds, loopback origin checks, and end-to-end judge-demo behavior. Test results are software-fixture results, not estimates of real-world provider detection performance.

## Research results and limitations

- **Experiment 005B:** the preserved 30-sample-per-model pilot reports 0.0 false alarms and 1.0 swap detection for its TTR rule; its compression-ratio rule reports 0.0 for both. This small pilot is not a production estimate.
- **Experiment 008:** the valid synthetic benchmark used 40 calibration observations and 40 positive plus 40 normal controls per scenario. It detected obvious synthetic behavior, latency, quality, combined, provider-error, and timeout changes, while missing subtle-behavior cases. Earlier invalid outputs remain labeled in the historical folder.
- **Experiment 009:** diagnosed the subtle-change miss in the existing rules without changing the production detector.
- **Experiment 010:** on 40 Q4→Q8 quantization comparisons, frozen distributional distance and output-length baselines detected 0; frozen VEYRA behavior rules detected 12, with alerts on 13 of 40 same-model controls. This small, clustered, single-checkpoint evaluation shows substantial false alarms and misses. It is not identity or fraud evidence.
- **Experiment 010B:** exploratory diagnostics on those same prompt clusters found punctuation-density AUC 0.569 (cluster-bootstrap 95% interval 0.474–0.663), including chance-level separation. No reliable expanded detector was established.
- **Experiment 011:** a deterministic local simulator covered 50 calibration sessions and 100 sessions per scenario. Its results describe that simulator only, not real providers.
- **Experiment 012:** the verifier rejected 14 of 14 declared tampered or malformed fixtures. A compromised signing key can forge a history unless an independently held checkpoint detects rollback. Fixture coverage is not a real-world attacker success estimate.
- **Experiment 013:** a newly generated synthetic evaluation of 1,320 sessions found the matched latency rule detected 240/240 target sessions and reduced cross-scenario false positives from 44 to 22. Matched intermittent-slowdown detection was 67/89 sessions with at least two realized slow requests, with 0/1,231 cross-signal false alarms. These are simulator results only.
- **Experiment 014:** integrates the app and records product validation separately. No external-provider evaluation or fresh scientific model benchmark is claimed as part of this milestone unless documented in `experiment_014/` with its actual sample source and results.

Natural sampling variation can trigger alerts, and subtle changes can be missed. A provider-reported name is untrusted metadata. Local HMAC keys and anchors are not independent custody against a privileged attacker. An ephemeral dashboard signing key demonstrates export and verification; it is not a durable production key-management service. No production-grade false-positive rate, exact model identification, or fraud claim is supported.

## Earlier research workflows

Existing benchmarks and experiment reports are preserved. Their scripts and interpretation remain scoped to their own protocols. For example:

```powershell
python -m experiment_011.benchmark_runner
python -m experiment_011.demo
python -m experiment_011.dashboard
```

Experiment 010 model weights and inference runtime are excluded from the repository. Do not download models unless separately authorized; use that experiment’s manifest and exact hashes when its approved workflow is run.

## Security and roadmap

The app binds to loopback, bounds JSON bodies and concurrent handlers, times out idle request sockets, rejects unexpected routes and artifacts, uses restrictive browser response headers, avoids rendering user data through HTML, verifies the ledger before showing persisted records, and keeps private signing keys out of API responses. These protections reduce risk; they do not certify the application as secure against a privileged local attacker or malicious provider.

The [project summary](submission/PROJECT_SUMMARY.md), [scientific evaluation summary](docs/EVALUATION.md), [architecture](docs/ARCHITECTURE.md), [security audit](docs/SECURITY_AUDIT.md), and [release verification](docs/RELEASE_VERIFICATION.md) explain the evidence and current acceptance gates. Use the short [judge demo script](submission/JUDGE_DEMO_SCRIPT.md), detailed [judge demo runbook](experiment_014/judge_demo_runbook.md), and [submission checklist](submission/SUBMISSION_CHECKLIST.md) to prepare the presentation. The [proposed release notes](docs/RELEASE_NOTES_v1.0.0.md) summarize the tagged version proposal, while the [limitations](experiment_014/limitations.md) remain the operational research reference. Future work should use authorized representative provider sessions, independently held checkpoints, and separate calibration/evaluation clusters before making broader claims.

## Proposed release and license status

Version `1.0.0` is prepared on `feature/final-release`; the pull request is open and no release tag has been published. No project `LICENSE` file has been selected or included, so VEYRA makes no claim to a specific open-source license. See the [proposed release notes](docs/RELEASE_NOTES_v1.0.0.md) and obtain the owner’s license decision before describing source reuse terms.
