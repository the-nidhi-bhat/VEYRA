param(
    [switch]$SkipTests
)

$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    throw 'Python 3.11 or later is required. Install Python, then rerun this script.'
}
$versionParts = (& python -c 'import sys; print(sys.version_info[0], sys.version_info[1])') -split '\s+'
if ($LASTEXITCODE -ne 0 -or $versionParts.Count -lt 2 -or [int]$versionParts[0] -lt 3 -or ([int]$versionParts[0] -eq 3 -and [int]$versionParts[1] -lt 11)) {
    throw "Python 3.11 or later is required; found $($versionParts -join '.')."
}

if (-not (Test-Path -LiteralPath '.venv\Scripts\python.exe')) {
    & python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Could not create the project virtual environment.' }
}
$venvPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if ($SkipTests) {
    & $venvPython -m pip install -r requirements.txt
} else {
    & $venvPython -m pip install -r requirements-test.txt
}
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed; the application was not started.' }

if (-not $SkipTests) {
    & $venvPython -m pytest -q
    if ($LASTEXITCODE -ne 0) { throw 'The test suite failed.' }
    & $venvPython integration_test.py
    if ($LASTEXITCODE -ne 0) { throw 'The security integration suite failed.' }
}
Write-Host 'Setup complete. Start the application with .\start_veyra.ps1' -ForegroundColor Cyan
