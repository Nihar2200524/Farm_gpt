$ErrorActionPreference = "Stop"

$modelsDir = $env:FARMER_GPT_MODELS_DIR
if ([string]::IsNullOrWhiteSpace($modelsDir)) { $modelsDir = "models" }

New-Item -ItemType Directory -Force -Path $modelsDir | Out-Null

Write-Host "This script downloads Vosk STT models for offline voice."
Write-Host "It needs internet only while downloading."
Write-Host ""
Write-Host "Choose and download models manually, then extract to:"
Write-Host "- $modelsDir\\vosk-en"
Write-Host "- $modelsDir\\vosk-te"
Write-Host ""
Write-Host "Suggested Vosk models (examples):"
Write-Host "- English: vosk-model-small-en-us"
Write-Host "- Telugu:  vosk-model-small-te"
Write-Host ""
Write-Host "Download from the official Vosk models page:"
Write-Host "  https://alphacephei.com/vosk/models"
Write-Host ""
Write-Host "After extracting, restart the server."

