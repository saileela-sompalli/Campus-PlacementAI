$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $root
$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) { throw "Existing .venv not found at $python. Create it with Python 3.12, then rerun this script." }
& $python -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed." }
& $python -m pip check
if ($LASTEXITCODE -ne 0) { throw "Dependency consistency check failed." }
& $python scripts\setup_local.py
if ($LASTEXITCODE -ne 0) { throw "Dataset setup or model training failed." }
Write-Host "Local setup and training completed. Start the app with .\run.ps1"
