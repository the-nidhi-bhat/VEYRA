$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Test-Path .venv)) { python -m venv .venv }
& .\.venv\Scripts\python.exe integration_test.py
Write-Host 'To run demo: .\.venv\Scripts\python.exe demo.py' -ForegroundColor Cyan
Write-Host 'Then dashboard: .\.venv\Scripts\python.exe dashboard.py' -ForegroundColor Cyan
