<div align="center">

# VEYRA
### The Truth Behind Every Token

**Independent AI inference integrity monitoring · Explainable signals · Verifiable evidence**

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Windows](https://img.shields.io/badge/Windows-10%2B-0078D4?logo=windows&logoColor=white)](#quick-start)
[![License](https://img.shields.io/badge/License-Apache%202.0-A23B30)](LICENSE)
[![Mode](https://img.shields.io/badge/Demo-Local%20%26%20Synthetic-0D9488)](#live-demo)
[![Status](https://img.shields.io/badge/Status-v1.0.0%20Release%20Candidate-E5A54C)](docs/RELEASE_VERIFICATION.md)

Built by **Team Infinity ∞** for the **Verify What You Pay For (PS7)** AI inference monitoring challenge at India AI Fest 2027.

[Quick start](#quick-start) · [Live demo](#live-demo) · [Architecture](#system-architecture) · [Research](#research-and-validation) · [Evidence verification](#signed-evidence) · [Repository map](#repository-map)

</div>

---

## Why VEYRA?

When an application pays for AI inference, a returned model name is not necessarily evidence of what actually served the request. Outputs can change because of sampling, model updates, quantization, infrastructure load, configuration, routing, or ordinary variation. Latency can rise, throughput can fall, and responses may stop meeting expected quality.

**VEYRA turns client-visible observations into explainable monitoring signals and independently checkable evidence.** It is a local-first, experimental monitoring application that lets a user inspect service changes without requiring access to a provider's internal model weights.

| What a user needs to know | What VEYRA observes |
| --- | --- |
| Is the service behaving differently? | Reported model/configuration changes and behavioral anomaly signals |
| Is the service getting slower? | Total latency, first-token time, throughput, timeouts and rate-limit/error signals when available |
| Is response quality degrading? | Fixed known-answer quality probes; unsupported prompts remain unevaluated |
| Can I investigate this later? | Rule identifiers, supporting measurements, authenticated local records and signed evidence bundles |

> **Important:** VEYRA is an experimental monitoring and evidence tool, not an identity-attestation or fraud-detection system. A signal is evidence of a measured difference; it is not proof of exact model substitution or provider intent.

## What makes it different?

- **Three complementary signal families:** behavioral/configuration change, serving performance and task quality, rather than one generic anomaly score.
- **Evidence that travels:** a privacy-filtered export with a SHA-256 record chain and Ed25519-signed checkpoint can be checked by a standalone verifier, even when the dashboard is closed.
- **Reproducible judge workflow:** run a seeded simulator scenario or an honest control, inspect the result, and reveal ground truth only afterwards.
- **Honest evaluation:** preserved negative findings, held-out synthetic comparisons and a small real local-model quantization study are reported separately from product tests.
- **Zero-cost default demo:** no API key, LLM download, GPU, Docker, paid service or cloud account is needed to use the local synthetic workflow. Initial dependency installation may need network access.

## Quick start

### Requirements

| Requirement | Details |
| --- | --- |
| OS | Windows 10 or later (verified target: Windows 10) |
| Shell | PowerShell |
| Runtime | Python 3.11 or later; fresh installation tested with Python 3.11 |
| Runtime dependency | Pinned `cryptography==51.0.1` |
| Inference service | Not required for the default local demo |

Clone the release-candidate branch while the release PR is under review:

```powershell
git clone --branch feature/final-release https://github.com/the-nidhi-bhat/VEYRA.git
Set-Location VEYRA
.\start_veyra.ps1
```

Open **http://127.0.0.1:8765** in a browser. The launcher creates a local `.venv` if necessary and installs the pinned dependency if missing. Keep the PowerShell window open; press Ctrl+C to stop the app.

To install test dependencies and run the project's verification:

```powershell
.\setup.ps1
```

The app binds to loopback only. It is designed for one local user, not deployment behind a public proxy. Default demo data is temporary; choose an ACL-reviewed directory to persist records:

```powershell
.\start_veyra.ps1 -DataDir (Join-Path $env:LOCALAPPDATA 'VEYRA\data')
```

<details>
<summary><strong>Manual startup and other configuration</strong></summary>

```powershell
.\.venv\Scripts\python.exe -m veyra_app --port 8765
```

You may use `-Port` with the PowerShell launcher to select a free local port. First-time setup needs an approved Python package source. See the [installation verification](experiment_014/installation_verification.md) and [judge runbook](experiment_014/judge_demo_runbook.md) for troubleshooting.

</details>

## User journey

```mermaid
flowchart TD
    A["Launch VEYRA on Windows"] --> B["Open local workspace"]
    B --> C{"Choose workflow"}
    C -->|"Provider monitoring"| D["Select local mock or authorized endpoint"]
    D --> E["Run normal control or calibrate profile"]
    E --> F["Observe next inference request"]
    F --> G["Inspect measured telemetry and rule signals"]
    C -->|"Judge demo"| H["Run honest control or seeded scenario"]
    H --> I["Inspect detector output with truth hidden"]
    I --> J["Reveal simulator ground truth"]
    G --> K["Open Evidence center"]
    J --> JD["Download judge-run signed evidence"]
    JD --> O
    K --> L{"Local ledger verifies?"}
    L -->|"Yes"| M["Export signed bundle"]
    L -->|"No"| N["Report unverified; refuse verified export"]
    M --> O["Verify original bundle offline"]
    O --> P["Tamper-test a separate copy"]
```

## Live demo

Five workspaces expose the monitoring workflow in one local application:

| Workspace | Purpose |
| --- | --- |
| **Overview** | Verified ledger state, observation and session counts, recent alerts, profile readiness |
| **Provider monitoring** | Run a single request, select local behavior, calibrate a selected provider profile |
| **Anomaly investigation** | Review request timing, provider-reported fields, missing data and rule explanations |
| **Evidence center** | Export privacy-filtered signed evidence; verify it; reject an altered copy |
| **Judge demo** | Choose or randomize a synthetic behavior scenario; reveal evaluator truth after analysis |

### Three-to-five-minute demonstration

1. **Start with a normal control.** In Provider monitoring choose the local synthetic provider and Normal control. Use the exact known-answer prompt: `Explain what photosynthesis is in two or three sentences.`
2. **Introduce a quality change.** Select Quality degradation (`degraded_quality`) and repeat the prompt. Inspect the resulting quality signal and explanation. A different prompt may be unevaluated.
3. **Let the judge choose.** In Judge demo select `honest_provider`, then another scenario or Randomize behavior. Review the measured signals before revealing the simulator truth. The simulator can return suspicious, normal or inconclusive outcomes.
4. **Show the evidence.** In Evidence center, create a signed bundle, verify the original, then run the altered-copy test. The original remains intact.
5. **Verify independently.** Download the ZIP, public key and checkpoint from the same export, then verify them outside the running dashboard. The Judge demo also creates its own separate signed scenario artifacts.

[Full judge demo runbook →](experiment_014/judge_demo_runbook.md)

## System architecture

The integrated application composes the core monitor, a deterministic local model-service simulator, an optional provider adapter, and the independent evidence exporter. The Experiment 013 judge detector is kept separate from the root monitoring rules.

```mermaid
flowchart TB
    U["User / judge"] --> UI["Browser workspace<br/>HTML · CSS · JavaScript"]
    subgraph LOCAL["Local trust boundary · 127.0.0.1"]
        UI --> HTTP["Bounded HTTP server<br/>veyra_app.py"]
        HTTP --> APP["Application service<br/>app_service.py"]
        APP --> CHOICE{"Workflow"}
        CHOICE -->|"Live observation"| ADAPTER["Provider adapters"]
        ADAPTER --> MOCK["Local synthetic provider"]
        MOCK --> OBS["Client-visible observation"]
        OBS --> PIPE["Monitoring pipeline"]
        PIPE --> B["Behavior / metadata"]
        PIPE --> L["Latency / serving telemetry"]
        PIPE --> Q["Known-answer quality"]
        B --> ALERT["Alert explanations"]
        L --> ALERT
        Q --> ALERT
        CHOICE -->|"Judge demo"| SIM["E013 seeded simulator"]
        SIM --> DET["E013 matched telemetry rules"]
        SIM -. "Reveal only" .-> TRUTH["Separate evaluator truth"]
        DET --> EVD["Judge evidence / results"]
        ALERT --> LEDGER["Authenticated local ledger"]
        LEDGER --> CHECK["Integrity verification"]
        CHECK --> EXPORT["E012 signed evidence export"]
        EVD --> DEMOEXPORT["E012 judge-run export and checks"]
        CHECK --> UI
    end
    ADAPTER -->|"Explicit opt-in + confirmation"| REMOTE["Authorized compatible endpoint"]
    REMOTE --> OBS
    EXPORT --> BUNDLE["Portable evidence bundle"]
    DEMOEXPORT --> BUNDLE
    BUNDLE --> VERIFY["Standalone verifier"]
    KEY["Separately trusted public key<br/>and independently held checkpoint"] --> VERIFY
```

The optional endpoint is outside the application's trust boundary even when its URL happens to be local. The judge-run bundle is separate from the ordinary monitoring ledger export. Provider metadata and outputs are observations, not trusted identity assertions. Detector explanations do not establish provider intent.

### Monitoring signals

| Signal | Interpretation | Limitation |
| --- | --- | --- |
| Reported metadata/configuration | A reported name or configuration differs | Provider labels can be wrong or misleading |
| Behavioral anomaly | Response differs according to recorded rule features | Sampling variation can trigger alerts; subtle swaps can be missed |
| Latency, TTFB and throughput | Serving behavior changed relative to a scoped baseline | Load, response length and network conditions also matter |
| Rate limits, timeouts and errors | Client observed an operational failure | Failure does not establish deliberate throttling |
| Known-answer quality | A supported deterministic probe passes or fails | It does not score arbitrary semantic quality |
| Insufficient data | A needed observation or probe is missing | Missing coverage is not proof of evasion |

Where an adapter does not provide a field (e.g., a local mock has no provider status code or first-token timestamp), VEYRA treats it as unavailable rather than inventing a measurement.

## Signed evidence

The local HMAC ledger and the portable signed export serve different purposes. The ledger authenticates locally stored records while its secret and anchor remain protected. The export binds a filtered set of canonical records to a signed checkpoint.

```mermaid
flowchart TD
    A["Persisted observations and alerts"] --> B["Verify local HMAC ledger"]
    B --> C{"Integrity check"}
    C -->|"Fail"| X["Refuse export; retain original"]
    C -->|"Pass"| D["Filter private fields"]
    D --> E["Canonical records + SHA-256 hash chain"]
    E --> F["Manifest and checkpoint digests"]
    F --> G["Sign checkpoint using Ed25519"]
    G --> H["Portable bundle"]
    H --> V["Standalone verifier"]
    I["Trusted public key obtained separately"] --> V
    J["Independent checkpoint if freshness is required"] --> V
    V --> K{"All required checks pass?"}
    K -->|"Yes"| Y["Verified under supplied trust inputs"]
    K -->|"No"| Z["Reject with evidence error"]
```

### Verify an exported bundle

From the repository root, using the files downloaded from Evidence center:

```powershell
Expand-Archive .\evidence-bundle.zip .\demo-output
.\.venv\Scripts\python.exe verify_evidence.py --bundle .\demo-output\evidence-bundle --trusted-key .\trusted-public.pem --checkpoint .\independent-checkpoint.json
```

Keep the trusted public key separate from the artifact being investigated. An independently held checkpoint is necessary to detect rollback against an already known state; a copy downloaded from an untrusted bundle alone is not independent custody.

- The dashboard's demo Ed25519 private key exists in process memory; the standalone key-generation workflow supports an encrypted private key.
- Exports omit raw prompts and responses, private keys, local paths, and unrelated detail fields. Remaining provider and usage metadata may still be sensitive.
- Signature and chain checks establish integrity under specified trust inputs. They do not prove timestamp authenticity, observation truth, record completeness, or underlying model identity.

[Evidence schema](experiment_012/evidence_schema.md) · [Trust model](experiment_012/trust_model.md) · [Verifier](experiment_012/verifier.py) · [Security review](experiment_012/security_review.md)

## Research and validation

### Selected experimental results

These numbers are recorded historical results, not new measurements from the README. The study type, denominator and limitation matter as much as the percentage.

| Study | Result | Scope |
| --- | --- | --- |
| E005B — behavior-only pilot | TTR: 30/30 swap detections; 0/30 control alarms | Small GPT-2 versus tiny-GPT-2 pilot; not representative |
| E008 — synthetic monitor | 40/40 detections in six obvious-change/error scenarios; subtle behavior 0/40 | 40 calibration observations; 40 positives and 40 controls per scenario |
| E010 — real local-model test | Frozen rules: 12/40 Q4→Q8 comparison detections; 13/40 same-quantization false alarms | Two quantizations of one Qwen 0.5B checkpoint; 20 held-out prompt clusters |
| E010B — exploratory analysis | Punctuation-density AUC 0.569; 95% cluster-bootstrap interval 0.474–0.663 | Post-hoc analysis of E010 data; near chance |
| E012 — evidence verifier | 14/14 declared tamper/malformed fixtures rejected | Deterministic fixture coverage, not an attack population estimate |
| E013 — matched latency detector | 240/240 target detections; 22/1,080 cross-scenario false alarms | Synthetic held-out sessions only |
| E013 — intermittent slowdown | 67/89 realized target detections; 0/1,231 cross-signal false alarms | Synthetic held-out sessions only |

E013 used 240 separate calibration sessions and 1,320 held-out synthetic sessions (eight dependent requests per session). Compared with frozen E011 rules on that benchmark, the matched rule reduced broad-latency cross-scenario false alarms from 44 to 22 and improved intermittent-slowdown recall from 45/89 to 67/89. These are paired simulator comparisons, not real-world reliability guarantees. The E013 matched rules are demonstrated in the judge simulator; the root monitor retains its own rules.

### Experiment trail

| Phase | Purpose and source |
| --- | --- |
| E005B | [Historical pilot metrics](experiment_005b_full_metrics.json) and [responses](experiment_005b_full_results.csv) |
| E008 | [Synthetic benchmark](experiment_008_results/metrics_report.md); earlier invalid outputs are preserved separately |
| E009 | [Reproduction and subtle-change diagnosis](experiment_009/README.md) |
| E010 | [Local Qwen quantization study](experiment_010/README.md), including the memory-limited failed attempt |
| E010B | [Feature diagnostics and uncertainty analysis](experiment_010b/README.md) |
| E011 | [Session telemetry and simulator evaluation](experiment_011/README.md) |
| E012 | [Portable evidence protocol and adversarial verification](experiment_012/README.md) |
| E013 | [Matched telemetry reliability and judge demo](experiment_013/README.md) |
| E014 | [Integrated release candidate and validation](experiment_014/README.md) |

[Full research evaluation summary](docs/EVALUATION.md) · [E013 statistical review](experiment_013/statistical_review.md)

### Release-candidate engineering checks

The [26 December 2026 release verification](docs/RELEASE_VERIFICATION.md) records:

| Check | Recorded result |
| --- | --- |
| Clean Windows/Python 3.11 installation | Passed; declared dependencies installed without pip cache |
| Fresh-checkout pytest | 139 passed, 2 private-evidence-only skips, 22 subtests passed |
| Separate security integration suite | 9 passed |
| Dependency consistency | `pip check`: no broken requirements |
| Dependency advisory lookup | `pip-audit`: no known vulnerabilities found at the time of the scan |
| Secret scanning | Gitleaks: no leaks reported at the recorded scan |
| Static analysis | Bandit: 0 high, 13 medium, 97 low; findings remain and are documented |
| Evidence and app smoke test | Original bundle verified; modified copy rejected; local UI and controls exercised |

These are software verification results. They are not a security certification, proof of fraud, or estimates of production-provider detection performance.

To run the tests locally:

```powershell
.\setup.ps1
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe integration_test.py
```

The preservation suite intentionally skips private ledger/key/anchor checks when those artifacts are entirely absent from a clean checkout. A partial private-evidence set is not considered a successful preservation check.

## Optional provider integration

External inference is disabled by default. An OpenAI-compatible endpoint requires explicit startup opt-in and per-operation confirmation. Use only an authorized endpoint and credentials; provider charges may apply.

```powershell
$env:VEYRA_OPENAI_COMPATIBLE_URL = 'http://127.0.0.1:9000/v1/chat/completions'
$env:VEYRA_MODEL = 'your-configured-model-name'
# Set VEYRA_API_KEY securely in this process if the endpoint requires it.
.\start_veyra.ps1 -AllowExternal
```

Do not commit credentials. A provider-profile calibration sends 20 known-answer requests; confirm the cost and authorization before running it externally. The synthetic calibration does not validate a third-party endpoint. No external provider was used in the release evaluation.

## Technology stack

| Layer | Implementation |
| --- | --- |
| Local application | Python 3.11+, standard-library loopback HTTP server |
| Interface | HTML, CSS, JavaScript, browser-based dashboard |
| Telemetry and detectors | Provider adapters, behavioral rules, latency baselines, known-answer probes |
| Evidence | JSONL local ledger, HMAC, SHA-256, Ed25519 via `cryptography` |
| Reproducible evaluation | Seeded synthetic sessions, frozen protocols, Python benchmark runners |
| Verification | Standalone CLI, pytest, unittest, security integration tests |
| Windows tooling | PowerShell, isolated virtual environment |

## Repository map

```mermaid
flowchart LR
    R["VEYRA repository"] --> APP["Application<br/>veyra_app.py · app_service.py · static/"]
    R --> MON["Monitoring core<br/>provider_adapters.py · monitoring_pipeline.py"]
    R --> E["Evidence<br/>evidence_ledger.py · export_evidence.py · verify_evidence.py"]
    R --> EXP["Research<br/>experiment_009/ through experiment_014/"]
    R --> DOC["Documentation<br/>docs/ · README.md"]
    R --> TEST["Verification<br/>tests/ · integration_test.py"]
    R --> START["Windows setup<br/>setup.ps1 · start_veyra.ps1"]
    R --> SUB["Submission<br/>submission/"]
```

<details>
<summary><strong>Expanded source tree</strong></summary>

```text
VEYRA/
├── README.md                     Project entry point
├── LICENSE                       Apache License 2.0
├── THIRD_PARTY_NOTICES.md        Dependency and model provenance
├── veyra_app.py                  Loopback HTTP service
├── app_service.py                Integrated application workflows
├── static/                       Browser dashboard (HTML, CSS, JS)
├── provider_adapters.py          Mock and HTTP provider adapters
├── monitoring_pipeline.py        Observation and rule orchestration
├── fingerprinting.py             Behavioral signal extraction
├── latency_monitor.py            Scoped latency baselines
├── quality_monitor.py            Known-answer probes
├── alert_engine.py               Rule explanations
├── evidence_ledger.py            Authenticated local records
├── export_evidence.py             Evidence export CLI
├── verify_evidence.py             Independent verification CLI
├── dashboard.py / demo.py        Historical local workflows
├── experiment_005b_full_*        Preserved pilot artifacts
├── experiment_008.py             Synthetic benchmark
├── experiment_008_results/      Valid historical outputs
├── experiment_008_historical/   Earlier invalid outputs
├── experiment_009/              Diagnostic audit
├── experiment_010/              Qwen quantization study
├── experiment_010b/             Feature diagnostics
├── experiment_011/              Session monitoring and simulation
├── experiment_012/              Signed evidence protocol
├── experiment_013/              Matched detectors and judge workflow
├── experiment_014/              Integration and release validation
├── docs/                         Architecture, research and security
├── tests/                        Regression and adversarial fixtures
├── integration_test.py          Security integration suite
├── requirements.txt              Runtime dependency
├── requirements-test.txt         Test dependencies
├── pyproject.toml               Project metadata
├── setup.ps1 / start_veyra.ps1   Windows setup and launch
└── submission/                   Hackathon submission materials
```

Research results are preserved as historical artifacts. Local keys, ledgers, anchors, virtual environments, downloaded model weights and inference binaries are excluded from publication.

</details>

## Security, trust and limitations

The service uses loopback binding, request-body limits, bounded concurrent handlers, idle socket timeouts, restrictive browser response headers and verification-gated presentation of persisted data. These protections reduce risk for the supported local demonstration. They do not replace authentication or isolation for a public or multi-user deployment.

**Current limitations**

- No production-provider benchmark, provider billing data or statistically representative production false-alarm estimate.
- Behavioral signals cannot reliably identify exact model weights. E010 demonstrates substantial misses and false alarms under quantization and sampling variation.
- Local HMAC key and anchor custody is not independent of a privileged local attacker; a compromised signing key can forge a history unless a trusted prior checkpoint exposes inconsistency.
- Missing coverage or a reported metadata change is not proof of intent. Exported signatures authenticate evidence under stated trust inputs, not provider truth.
- No network timestamp attestation, production key-management system or unattended public deployment is claimed.

Read the [security audit](docs/SECURITY_AUDIT.md), [security test results](docs/SECURITY_TEST_RESULTS.md), [release checklist](docs/RELEASE_SECURITY_CHECKLIST.md) and [limitations](experiment_014/limitations.md) before extending the application.

## Documentation and next steps

| Document | Use it for |
| --- | --- |
| [Architecture](docs/ARCHITECTURE.md) | Integration details, boundaries and detector composition |
| [Engineering decisions](docs/DECISIONS.md) | Recorded tradeoffs and design choices |
| [Evaluation](docs/EVALUATION.md) | Study protocols, results, uncertainty and negative findings |
| [Judge runbook](experiment_014/judge_demo_runbook.md) | Reproducible demonstration |
| [Short judge demo script](submission/JUDGE_DEMO_SCRIPT.md) | Three-to-five-minute presentation flow |
| [Submission checklist](submission/SUBMISSION_CHECKLIST.md) | Final artifact and organizer checks |
| [Release verification](docs/RELEASE_VERIFICATION.md) | Installation, integration and security check evidence |
| [Proposed v1.0.0 release notes](docs/RELEASE_NOTES_v1.0.0.md) | Release scope, verification and limitations |
| [Project summary](submission/PROJECT_SUMMARY.md) | Hackathon problem, solution and impact |

The proposed v1.0.0 is a **local experimental release candidate**, not a published stable release. Planned research is to evaluate authorized representative provider sessions, improve low-budget sequential monitoring, separate calibration and evaluation by prompt/time clusters, and establish independent checkpoint custody. None of those items is implied to be implemented by this roadmap.

## License and acknowledgments

VEYRA's original project source and documentation are licensed under the [Apache License, Version 2.0](LICENSE). See [third-party notices](THIRD_PARTY_NOTICES.md) for dependency terms and historical model provenance. Third-party materials remain subject to their original terms.

**Team Infinity ∞** · India AI Fest 2027 · PS7 — Verify What You Pay For

Built around a simple principle: **measure the service, explain the signal, preserve the evidence, and be honest about what it proves.**

## Signal Intelligence workspace

See the [two-minute demonstration and review matrix](docs/signal/README.md). Start with Try Guided Demo or open the local workspace. Use Ctrl+K to search tools and terminology. The map is illustrative. The recorder is limited to locally verified recent requests.

```mermaid
flowchart LR
    A[Local simulator or approved provider] --> B[Monitoring]
    B --> C[Local ledger]
    C --> D{Verification}
    D -->|Pass| E[Flight Recorder]
    D -->|Fail| F[Withhold records and offer recovery]
    D -->|Pass| G[Signed export]
    G --> H[Offline verifier]
    I[Trusted public key and checkpoint] --> H
```
