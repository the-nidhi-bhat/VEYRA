# Experiment 014 validation results

## Regression and integration

On Windows 10 / Python 3.11.9:

- `python -m pytest -q` with the existing project venv dependency directory available on `PYTHONPATH`: **142 passed, 8 subtests passed in 92.84 seconds**.
- `.\.venv\Scripts\python.exe integration_test.py`: **9 passed in 5.520 seconds**.
- Focused provider, monitoring, and ledger suite before the final full run: **30 passed**. App/provider/integration focused suite after session grouping: **29 passed**.
- The cross-origin rejection regression passed five consecutive runs after its Windows connection-close fix.
- `node --check static/app.js`: passed.
- PowerShell parser checks for `setup.ps1` and `start_veyra.ps1`: passed.
- `.\setup.ps1 -SkipTests`: passed against the existing project venv; its pinned cryptography dependency was already installed.

The app-specific suite tests local monitor persistence, configuration-change evidence, provider session grouping and sequencing, privacy-safe alert projection, tamper failure withholding, signed export and standalone verification, tampered-copy rejection, ground-truth withholding, loopback HTTP, CSP, request size and Origin checks, and artifact path rejection.

## Live HTTP and workflows

Started with `.\start_veyra.ps1 -Port 8877` and manually checked through Windows PowerShell HTTP requests:

- `/`: HTTP 200, 10,753 response bytes, restrictive CSP present.
- `/static/app.css`: HTTP 200, 10,758 response bytes.
- `/static/app.js`: HTTP 200, 17,811 response bytes at the first direct check; the final UI includes session and quality fields and was checked by the test suite.
- `/api/status`: HTTP 200, empty ledger verified.
- `/api/monitor`: HTTP 200 for a local synthetic request with a generated request ID and measured latency.
- Ctrl+C printed the clean-stop message and the server session exited.

Direct provider observations receive a persisted provider-session identifier and sequence number. Repeated requests for one configuration group into the same session; a claimed-model/configuration change starts a new group. Session summaries are computed only from verified ledger records.

The reproducible local measurement run verified an original signed bundle and rejected a modified copy; values are in `performance_results.md` and `performance_measurement.json`.

## Installation gate

The fresh-venv installation gate is **not passed**. A new venv was created under the system temp directory; `pip install -r requirements-test.txt` did not return while attempting package-index access and was stopped after 30 seconds. No substitution or pretense of fresh installation was used. `setup.ps1 -SkipTests` did pass against the already existing `.venv`, but this is not a clean-install result. Re-run `.\setup.ps1` on a network-enabled Windows machine to complete this gate.

No external provider, paid service, model, or runtime was used. Experiment 008–013 historical results and evidence were not regenerated or changed by the validation run.
