# Environment audit

- Project path: local project checkout (machine-specific path omitted from the published copy).
- Git: local repository initialized on branch `main`; no commits exist. Project files are untracked. No commit was created.
- Python: 3.11.9.
- Project-declared runtime dependencies: none (`pyproject.toml`). Tests and application use the standard library. The global Python environment has many unrelated packages; this is not a project dependency lock.
- Existing test commands: `python -m unittest discover -s tests -v` and `python integration_test.py`.
- RAM, CPU and free disk: Windows CIM resource queries were denied by the execution sandbox. Free disk was not available from the queried PowerShell drive provider. Values are unverified.
- Ignore rules exclude `.env`, `*.key`, `*.anchor.json`, `*.jsonl`, ZIPs, the persisted monitoring baseline, bytecode, and generated Experiment 008 outputs.
- Evidence files are in the project root: `evidence_ledger.jsonl`, `evidence_ledger.key`, `evidence_ledger.anchor.json`. They remain untracked/ignored.
- Experiment 005B metrics and CSV remain at project root. Original invalid Experiment 008 output is under `experiment_008_historical/invalid_initial_outputs/`; current output is generated under ignored `experiment_008_results/`.
- Recoverable full-project backup: `%TEMP%\PS7-Repaired_exp009_mission0_20261225_001356`.
- Secret exposure: the local 32-byte HMAC key and private ledger are present on disk but ignored by Git. Git has no commits/remotes. No credential value was printed or copied into reports. Rotation is not indicated by evidence of exposure; if this directory is later shared, rotate the key and protect a fresh external anchor first.
