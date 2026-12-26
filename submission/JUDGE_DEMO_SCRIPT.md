# VEYRA judge demo script

**Target duration:** 3–5 minutes

**Mode:** local synthetic; no paid API, external provider, or model download

## 1. Start and frame the demo

From PowerShell at the repository root:

```powershell
py -3.11 --version
.\start_veyra.ps1
```

Open the printed loopback URL. Say: “VEYRA records client-visible behavior and explains rule signals. It cannot prove the exact model behind a response or provider intent.”

## 2. Show normal and degraded quality

In **Provider monitoring**, use the local synthetic provider and this exact prompt:

> Explain what photosynthesis is in two or three sentences.

Run **normal** and point out the evaluated passing probe and measured latency. Run the same prompt with **degraded_quality** and show the expected factual-quality failure. An arbitrary prompt may be unevaluated; do not call that a pass or failure.

## 3. Show the simulator and reveal boundary

Open **Judge demo**. Run `honest_provider` as a negative control, then a selected scenario such as `metadata_substitution`. Review the detector evidence first. Reveal ground truth only after explaining what the detector saw.

## 4. Export and independently verify evidence

In **Evidence center**, export and verify the bundle, then run the altered-copy check. Explain that the altered copy should fail and the original should remain valid. For a downloaded bundle, pass the public key and checkpoint produced by that export as verification inputs, and keep them separate from the bundle being checked. This demonstrates integrity relative to those trust inputs; it does not establish independent custody or observation truth:

```powershell
Expand-Archive .\evidence-bundle.zip .\demo-output
py -3.11 verify_evidence.py --bundle .\demo-output\evidence-bundle --trusted-key .\trusted-public.pem --checkpoint .\independent-checkpoint.json
```

Expected: verifier exit code 0 and `verified: true`; altered copy rejected as `CHAIN_INVALID`. Do not describe an export-supplied checkpoint as independently held unless it was actually retained through a separate trusted channel.

## 5. Close with limitations

State that the benchmark results are synthetic or small local-model observations, not production-provider validation. A signed bundle protects integrity under its trusted key/checkpoint; it does not prove source observations were truthful or complete. Stop the local app with Ctrl+C.

## Recovery

- If quality is unevaluated, confirm the exact prompt above and rerun.
- On HTTP 503, wait one second and retry after the active operation finishes.
- On HTTP 408, resend the incomplete request.
- Keep external-provider mode disabled for this offline demonstration.

See [`experiment_014/judge_demo_runbook.md`](../experiment_014/judge_demo_runbook.md) for the longer operational sequence and additional notes.
