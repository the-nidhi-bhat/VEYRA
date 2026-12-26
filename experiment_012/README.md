# VEYRA Experiment 012 — Independent Evidence Verification

Experiment 012 exports a locally verified Experiment 008–011 HMAC ledger as a new, privacy-filtered evidence bundle. The bundle uses canonical records, a SHA-256 record chain, and a signed Ed25519 checkpoint. A standalone verifier checks the bundle without the dashboard or monitor.

**Cryptographic claim:** verification means the bundle matches the supplied trusted public key and signed checkpoint, and the record chain is internally continuous. It does not prove provider statements are true, records are complete, an alert is correct, or a provider committed fraud.

## Setup (Windows PowerShell)

Python 3.11+ is required. Experiment 012 uses the pinned `cryptography==51.0.1` library in an isolated virtual environment; this is an open-source package, not a paid API.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r experiment_012\requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
python integration_test.py
```

## Judge demo

```powershell
.\.venv\Scripts\python.exe -m experiment_012.demo
```

The demo runs normal, latency, quality, metadata-change, rate-limit, and timeout simulator sessions; verifies the existing local HMAC ledger; exports 48 sanitized records; verifies a valid bundle in a separate Python process; and modifies an exported record to show a `CHAIN_INVALID` rejection. It does not start the dashboard or contact an external service. Temporary test signing keys are encrypted and removed when the demo exits.

## Create and export with a persistent signing identity

Create a passphrase-encrypted Ed25519 private key and public key. The command prompts for the passphrase; do not put it on the command line.

```powershell
$keyRoot = Join-Path $env:LOCALAPPDATA 'VEYRA\experiment-012'
New-Item -ItemType Directory -Force $keyRoot | Out-Null
.\.venv\Scripts\python.exe export_evidence.py keygen `
  --private-key (Join-Path $keyRoot 'signing-private.pem') `
  --public-key (Join-Path $keyRoot 'verification-public.pem')
```

After `python -m experiment_011.demo` has created a verified local simulator ledger, export it. Choose a checkpoint path on separately controlled storage and copy the public key there through an authenticated channel.

```powershell
$ledger = Join-Path $env:TEMP 'veyra-experiment-011-demo\evidence_ledger.jsonl'
.\.venv\Scripts\python.exe export_evidence.py export `
  --ledger $ledger `
  --private-key (Join-Path $keyRoot 'signing-private.pem') `
  --bundle '.\evidence-bundle' `
  --checkpoint-copy '<separately-controlled-storage>\latest-checkpoint.json'
```

Verify on another machine or in a separate process. `--trusted-key` must be the independently obtained key; the copy inside the bundle is not a trust anchor.

```powershell
.\.venv\Scripts\python.exe verify_evidence.py `
  --bundle '.\evidence-bundle' `
  --trusted-key '<trusted-storage>\verification-public.pem' `
  --checkpoint '<trusted-storage>\latest-checkpoint.json'
```

Exit code `0` means the signed bundle matches the supplied key and, when supplied, checkpoint. Code `2` indicates malformed or inconsistent bundle data. Code `3` indicates a trust-key/checkpoint mismatch or invalid trusted checkpoint. Code `4` is an internal safe failure. Without `--checkpoint`, the verifier reports `not-independently-established`; rollback and truncation are not guaranteed detectable.

## Contents

- `threat_model.md`, `evidence_schema.md`, `trust_model.md`: assumptions and exact evidence/trust boundaries.
- `adversarial_results.json`, `statistical_review.md`: deterministic fixture results and interpretation.
- `security_review.md`, `limitations.md`: package, key handling, and residual risks.
- `experiment_013_handoff.md`: recommendations only; Experiment 013 was not started.

## Existing ledger compatibility

The exporter reads an existing HMAC ledger and stops if its existing verification fails. It never repairs or rewrites that source ledger. Legacy records can be included as `unclassified` when fields are unavailable. Their provenance says they were locally HMAC-verified at export; the new Ed25519 signature authenticates the sanitized export, not the old records retroactively.
