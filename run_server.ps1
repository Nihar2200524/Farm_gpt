$ErrorActionPreference = "Stop"

if (-not (Test-Path ".\.venv\Scripts\python.exe")) {
  Write-Error "Virtualenv not found. Run: python -m venv .venv ; .\.venv\Scripts\Activate.ps1 ; pip install -r requirements.txt"
}

& ".\.venv\Scripts\python.exe" -m farmer_gpt.server

