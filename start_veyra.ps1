param(
    [ValidateRange(0, 65535)]
    [int]$Port = 8765,
    [switch]$AllowExternal,
    [string]$DataDir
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
$dependencyVersion = & $venvPython -c 'import cryptography; print(cryptography.__version__)' 2>$null
if ($LASTEXITCODE -ne 0 -or $dependencyVersion -ne '51.0.1') {
    & $venvPython -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'Could not install the pinned local evidence dependency.' }
}

$arguments = @('-m', 'veyra_app', '--port', "$Port")
if ($AllowExternal) { $arguments += '--allow-external' }
if (-not [string]::IsNullOrWhiteSpace($DataDir)) { $arguments += @('--data-dir', $DataDir) }
Write-Host 'Starting VEYRA on loopback. Press Ctrl+C to stop.' -ForegroundColor Cyan
& $venvPython @arguments
if ($LASTEXITCODE -ne 0) { throw "VEYRA exited with status $LASTEXITCODE." }
