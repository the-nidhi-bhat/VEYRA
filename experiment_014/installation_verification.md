# Experiment 014 installation verification

## Verified on the existing local environment

- Windows PowerShell session, Windows 10, Python 3.11.9.
- `setup.ps1` and `start_veyra.ps1` parse successfully in PowerShell.
- `.\setup.ps1 -SkipTests` passed. The existing ignored `.venv` already contained `cryptography==51.0.1`, so pip confirmed the pinned requirements were satisfied without installing another package.
- `.\start_veyra.ps1 -Port 8877` started VEYRA 0.3.0 on loopback. Root, CSS, JavaScript, and `/api/status` returned HTTP 200. A separate local provider request returned a request ID and measured latency. Ctrl+C exited cleanly.
- Full test suite: 142 passed and 8 subtests passed; security integration: 9 passed.

## Fresh-environment attempt — blocked

A fresh Python 3.11.9 x64 virtual environment was created under the system temp directory and bundled `ensurepip` installed pip/setuptools successfully. Installing `cryptography==51.0.1` then failed explicitly with `No matching distribution found`. The environment sets `PIP_NO_INDEX=1`, pip's cache has no wheels, and `HTTP_PROXY` / `HTTPS_PROXY` point to `http://127.0.0.1:9`. The package-index path is disabled and the configured proxy is unavailable. No proxy, certificate, pip, or authentication setting was changed. Dependency install, tests, export, and startup from a truly fresh venv remain **UNVERIFIED**.

In an authenticated Windows PowerShell session that already has approved access to the configured package index, verify with:

```powershell
$freshVenv = Join-Path $env:TEMP 'veyra-e014-fresh'
py -3.11 -m venv $freshVenv
& (Join-Path $freshVenv 'Scripts\python.exe') -m pip install -r requirements-test.txt
& (Join-Path $freshVenv 'Scripts\python.exe') -m pytest -q
& (Join-Path $freshVenv 'Scripts\python.exe') integration_test.py
```

These commands intentionally do not override `PIP_NO_INDEX`, proxy, or certificate settings. If those settings are intentionally provisioned by an organization, use its supported authenticated package-index configuration; otherwise stop and request the approved package-index setup from the administrator.

Then launch the app in the repository using `.\start_veyra.ps1`, run the judge-demo and signed-export workflow from `judge_demo_runbook.md`, and verify the downloaded bundle with `verify_evidence.py`. Do not run these commands on an endpoint with untrusted packages or expose the loopback application publicly.

`setup.ps1` avoids global Python modifications by using the project `.venv`. Its default path installs the pinned runtime/test requirements and runs both test groups; `-SkipTests` only prepares the runtime dependency.
