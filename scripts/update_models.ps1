$ErrorActionPreference = "Stop"

$model = $env:FARMER_GPT_MODEL
if ([string]::IsNullOrWhiteSpace($model)) {
  $model = "qwen2.5:7b-instruct"
}

Write-Host "Updating Ollama model(s)..."
Write-Host "- Primary model: $model"

if (-not (Get-Command ollama -ErrorAction SilentlyContinue)) {
  Write-Error "Ollama is not installed or not in PATH. Install from https://ollama.com/download"
}

ollama pull $model

Write-Host ""
Write-Host "Done. You can now go offline and use the app."

