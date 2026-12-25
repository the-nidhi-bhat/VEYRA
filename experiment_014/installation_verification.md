# Experiment 014 installation verification

## Verified on the existing local environment

- Windows PowerShell session, Windows 10, Python 3.11.9.
- `setup.ps1` and `start_veyra.ps1` parse successfully in PowerShell.
- `.\setup.ps1 -SkipTests` passed. The existing ignored `.venv` already contained `cryptography==51.0.1`, so pip confirmed the pinned requirements were satisfied without installing another package.
- `.\start_veyra.ps1 -Port 8877` started VEYRA 0.3.0 on loopback. Root, CSS, JavaScript, and `/api/status` returned HTTP 200. A separate local provider request returned a request ID and measured latency. Ctrl+C exited cleanly.
- Full test suite: 142 passed and 8 subtests passed; security integration: 9 passed.

## Fresh-environment attempt — blocked

A new virtual environment was created under `$env:TEMP`. The pinned test dependency install did not produce a package-index response within 30 seconds and had to be stopped. This sandbox does not currently provide a working pip package-index path. Therefore dependency installation, test execution, evidence export, and startup from a truly fresh venv are **not verified**. The existing environment is not being presented as a clean install.

On a network-enabled Windows machine, verify with:

```powershell
$freshVenv = Join-Path $env:TEMP 'veyra-e014-fresh'
py -3.11 -m venv $freshVenv
& (Join-Path $freshVenv 'Scripts\python.exe') -m pip install -r requirements-test.txt
& (Join-Path $freshVenv 'Scripts\python.exe') -m pytest -q
& (Join-Path $freshVenv 'Scripts\python.exe') integration_test.py
```

Then launch the app in the repository using `.\start_veyra.ps1`, run the judge-demo and signed-export workflow from `judge_demo_runbook.md`, and verify the downloaded bundle with `verify_evidence.py`. Do not run these commands on an endpoint with untrusted packages or expose the loopback application publicly.

`setup.ps1` avoids global Python modifications by using the project `.venv`. Its default path installs the pinned runtime/test requirements and runs both test groups; `-SkipTests` only prepares the runtime dependency.
