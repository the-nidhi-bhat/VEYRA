# VEYRA Experiment 013

Experiment 013 evaluates detector reliability on newly generated local sessions. It compares the unchanged Experiment 011 rules, matched task/concurrency telemetry rules, and fixed-threshold baselines. It also provides a local judge dashboard for selecting or randomizing simulator behavior and exporting independently verifiable evidence.

**Scope:** all Experiment 013 benchmark results are synthetic. No real external provider, paid API, or new model was used. Provider-reported identity remains a claim, and missing probe output does not prove evasion intent.

## Reproduce the frozen benchmark

From the repository root in Windows PowerShell, use Python 3.11+ and the existing isolated Experiment 012 environment:

```powershell
.\.venv\Scripts\python.exe -m experiment_013.benchmark_runner
```

The runner refuses to overwrite either benchmark output. It uses 240 calibration sessions and 120 evaluation sessions in each of 11 scenarios. The evaluation includes 1,320 independent session seeds and 10,560 nested requests. Prompt-suite and concurrency strata are recorded. If you have removed the ignored environment, recreate it and install the pinned dependency with:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r experiment_012\requirements.txt
```

The JSON preserves each session's ground truth, detector outputs, diagnostics, and exact client-visible observations. The CSV carries the same session rows with JSON-encoded fields. `reproducibility` records source hashes and both calibration profiles. The runtime and memory measure are local process measurements; `tracemalloc` is not process RSS.

## Start the judge dashboard

```powershell
.\.venv\Scripts\python.exe -m experiment_013.judge_demo
```

Open `http://127.0.0.1:8765`. Choose one of the 11 simulator scenarios or randomize the hidden provider behavior. The detector receives only the generated observations. The page shows the actual observations and explanations, with evaluator ground truth behind a reveal control. A run also writes a temporary local HMAC ledger, exports a sanitized Ed25519 signed bundle, verifies it through the standalone Experiment 012 CLI, and verifies that an altered record fails. Demo artifacts are local and ignored by Git. Private ledger files are not served by the dashboard.

The demo binds to loopback only. It makes no provider calls. `seed` may be supplied to `/api/run` for deterministic replay. Download the portable bundle and the separate trusted public key/checkpoint links, then use the displayed PowerShell commands to verify it independently.

## Results

The matched detector reduced latency false alarms and improved intermittent-slowdown recall on the new simulator sessions. The intermittent signal still misses 22 of 89 sessions where at least two slow requests were realized. The detector reports probe coverage gaps, not probe-evasion intent. See `statistical_review.md` and `red_team_report.md` for denominators, intervals, and limitations.

Experiment 011's reported outcomes remain unchanged in its original files. Experiment 013's same-session comparison recalibrates the frozen Experiment 011 implementation on Experiment 013's independent controls. It is not a reanalysis of Experiment 011's held-out set.

## Files

- `threat_scenarios.md`: modeled behavior and boundaries.
- `preregistered_protocol.md`: frozen session design and decision rules.
- `benchmark_runner.py`, `benchmark_results.json`, `benchmark_results.csv`: reproducible held-out evaluation and raw observations.
- `statistical_review.md`: confusion matrices, uncertainty, and interpretation.
- `red_team_report.md`: adversarial and failure-path outcomes.
- `demo_instructions.md`: judge dashboard and evidence verification steps.
- `limitations.md`: scientific and security limits.
- `experiment_014_handoff.md`: recommendations only. Experiment 014 was not started.

Historical report-generation attempts are kept under `failures/` and labeled invalid. They are not the valid benchmark result set.
