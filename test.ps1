$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location -LiteralPath $root
$python = Join-Path $root ".venv\Scripts\python.exe"
& $python -m pip check
if ($LASTEXITCODE -ne 0) { throw "Dependency consistency check failed." }
& $python -m compileall -q app.py src scripts tests
if ($LASTEXITCODE -ne 0) { throw "Python compilation failed." }
& $python -m pytest -q
if ($LASTEXITCODE -ne 0) { throw "Automated tests failed." }
Write-Host "Dependency, compilation, and automated tests passed."
