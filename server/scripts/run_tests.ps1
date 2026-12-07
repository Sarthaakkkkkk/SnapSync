# Run the SnapSync server test suite (Windows PowerShell).
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
if (Test-Path .\.venv\Scripts\Activate.ps1) { . .\.venv\Scripts\Activate.ps1 }
python -m pytest -v
