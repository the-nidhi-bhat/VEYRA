# VEYRA — The Truth Behind Every Token

**Team Infinity ∞ · India AI Fest 2027 · PS7: Verify What You Pay For**

## The problem

Inference customers can observe the answers and timing returned to their client, but usually cannot independently inspect the provider's serving stack. A model update, quantization, sampling change, rate limit, or ordinary infrastructure variation can affect those observations. A provider-reported model name is only metadata.

## What VEYRA does

VEYRA is an experimental, local-first inference monitoring and evidence tool. It records selected client-visible signals—response behavior, latency, available provider metadata, task-specific probe results, and errors—then shows rule-based alerts with their supporting evidence. The user can export a privacy-filtered Ed25519-signed bundle and verify it with a standalone offline command and separately supplied trusted key/checkpoint.

The default demo uses a deterministic local mock and seeded simulator. An OpenAI-compatible adapter is opt-in and requires explicit operator confirmation. No paid service, model download, cloud deployment, or external provider is required for the synthetic demonstration.

## Why it is different

- **Client-visible evidence:** it focuses on observations a buyer can actually collect, including cases where telemetry is unavailable.
- **Explicit uncertainty:** rule alerts are not calibrated probabilities; metadata mismatch is not proof of model identity; an unevaluated quality probe is not a pass or failure.
- **Verifiable export:** canonical records, a hash chain, Ed25519 signatures, and an independently supplied checkpoint help detect edits and stale bundles.
- **Honest experimental history:** synthetic results, a small real local Qwen quantization study, and product software tests are reported separately. Weak signals and false alarms remain visible.

## Architecture

The Windows PowerShell launcher starts a Python loopback HTTP server and local dashboard. `VeyraApplication` routes requests to the mock or explicitly enabled HTTP adapter, the monitoring pipeline, and authenticated local ledger. The judge simulator keeps evaluator truth outside detector inputs until the reveal action. Evidence export and offline verification use the Experiment 012 format.

## Research status

The existing results demonstrate software behavior on declared fixtures and simulators. Experiment 010 compared Q4 and Q8 quantizations over 20 held-out prompt clusters and found that frozen VEYRA behavior rules detected 12/40 changed comparisons while alerting on 13/40 same-quantization controls; simple frozen lexical features detected 0/40 changes. Experiment 010B's post-hoc punctuation-density AUC was 0.569 with a cluster-bootstrap 95% interval of 0.474–0.663. These findings do not establish reliable provider substitution detection.

Experiment 013's strongest outcomes apply to its fixed simulator and declared scenario mixture. No authenticated external-provider evaluation, representative production false-positive estimate, exact-model identity proof, or finding of provider misconduct is claimed. Full sample counts and dependencies are in [the evaluation summary](../docs/EVALUATION.md).

## Judge demonstration

Start the local app, use the exact photosynthesis probe prompt for an evaluated normal/quality control, then show a selected seeded synthetic scenario. Inspect rule explanations and telemetry, export a signed bundle, verify the download with the independent CLI, alter a disposable copy to demonstrate rejection, and reveal simulator truth only after detector output is reviewed. The [judge runbook](../experiment_014/judge_demo_runbook.md) provides commands and recovery steps.

## Setup and verification

Requirements are Windows 10 or later, PowerShell, and Python 3.11+. From the repository root, run `.\start_veyra.ps1` to launch the local demo. For development, run `.\setup.ps1`, then `.\.venv\Scripts\python.exe -m pytest -q` and `.\.venv\Scripts\python.exe integration_test.py`.

See the [README](../README.md) for features and the [release verification report](../docs/RELEASE_VERIFICATION.md) for current test, security, installation, and publication status.
