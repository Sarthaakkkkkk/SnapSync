# Start the SnapSync server for development (Windows PowerShell).
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
if (Test-Path .\.venv\Scripts\Activate.ps1) { . .\.venv\Scripts\Activate.ps1 }
$host_addr = if ($env:HOST) { $env:HOST } else { "0.0.0.0" }
$port = if ($env:PORT) { $env:PORT } else { "8000" }
uvicorn app.main:app --host $host_addr --port $port --reload
