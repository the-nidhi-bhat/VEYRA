# VEYRA Experiment 014 judge demo runbook

**Target duration:** about 3–5 minutes. **Mode:** local synthetic by default; no credentials, paid APIs, or model downloads.

## Start

From a Windows PowerShell window at the repository root:

```powershell
.\start_veyra.ps1
```

The default uses temporary storage. For a persistent demo directory, pass `-DataDir` and review its Windows ACL before collecting evidence. The app's HMAC key and local anchor are stored beneath that directory; the demo Ed25519 signing key remains in memory.

Open the printed `http://127.0.0.1:8765` URL. Leave this terminal open. With the default configuration, temporary runtime data is removed when the app closes; when `-DataDir` is supplied, evidence files persist there. Do not expose the port outside the local machine.

## Demo sequence

1. **Overview (20–30 seconds):** show the local ledger verification state, observation count, latest successful observation, recent alerts, and provider calibration state. The default ledger is a fresh demo ledger.
2. **Normal control (30–45 seconds):** open Provider monitoring, paste the exact probe prompt `Explain what photosynthesis is in two or three sentences.`, and run one normal local observation. Point out measured latency, the evaluated quality result, absent optional telemetry, claimed versus reported metadata, and detector versions. The local mock does not supply TTFB or provider status codes. Other prompts can be marked unevaluated because the demo uses fixed known-answer probes.
3. **Configuration/anomaly investigation (30–45 seconds):** change the claimed model field or choose a local degraded mode and run a second request. Use `degraded_quality` with the same exact probe prompt to produce the documented quality failure. Review the rule identifier, supporting measurements, and rule-based confidence note. A detector may legitimately remain quiet or return an inconclusive result; do not claim the output proves substitution.
4. **Synthetic judge session (60–90 seconds):** open Judge demo, run `honest_provider` first as a negative control, then select an adversarial scenario. `probe_evasion` is useful for explaining missing coverage: absence of a probe is not proof of fraud. Alternatively use randomize. The detector receives observations only; reveal simulator truth using the explicit reveal button after reviewing the result.
5. **Evidence workflow (45–60 seconds):** open Evidence center, export the filtered ledger, verify the original bundle, and run the altered-copy test. Explain that the tampered copy is rejected and the original remains valid. Download the ZIP, public key, and independent checkpoint if the judge wants to verify separately.
6. **Stop:** press Ctrl+C in the launch window. Confirm the clean-stop message.

## Independent verification

In a second PowerShell window, extract the downloaded archive and run:

```powershell
Expand-Archive .\evidence-bundle.zip .\demo-output
python verify_evidence.py --bundle .\demo-output\evidence-bundle --trusted-key .\trusted-public.pem --checkpoint .\independent-checkpoint.json
```

Use files from the same export. Keep the trusted key and checkpoint separate from a bundle under investigation. A signature authenticates bundle integrity under those supplied trust inputs; it does not establish observation truth, completeness, or exact model identity.

## Reproducibility notes

- Simulator scenarios and seed are shown in the revealed truth, and the run ID is displayed before reveal.
- The built-in E013 session has eight observations across its selected prompt suite and concurrency setting. It runs the existing matched detector; Experiment 011/013 historical benchmarks are not rewritten.
- The UI intentionally separates detector analysis and evaluator truth. Revealing truth is a judge action after analysis.
- The app’s in-memory demo keys and temporary files are not durable evidence for future sessions. Save the downloaded public material and checkpoint with the bundle if preserving a demonstration.
- If the local server returns HTTP 503 with `server is busy`, wait one second and retry after the active demo operation finishes. A partial request that exceeds the socket timeout receives HTTP 408 and should be resubmitted.
- If the quality result is unevaluated, confirm the exact known-answer prompt above and rerun. Do not interpret unevaluated output as a quality pass or failure.
- The PowerShell process must have an installed pinned `cryptography==51.0.1`; `start_veyra.ps1` bootstraps it in the ignored `.venv` when missing.
