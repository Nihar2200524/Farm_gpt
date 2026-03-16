# FarmerGPT (Offline) — Ollama-based local assistant

This project runs a **fully offline** “GPT-like” assistant for farmers on your own PC using **Ollama**.

## What you get

- **Offline chat**: runs on `localhost` only; no cloud calls.
- **Multilingual**: primary languages **English** + **Telugu**.
- **Replies in the same language** you speak to it (auto-detect).
- **Voice-to-voice (offline)**: talk to it and hear the reply (STT+TTS runs locally).
- **Regular updates** (when you choose): run a one-command script while online to pull newer models, then go offline again.

## Prerequisites (Windows)

1. Install **Ollama for Windows** from `https://ollama.com/download`.
2. After install, open PowerShell and verify:

```powershell
ollama --version
```

Ollama runs a local server at `http://localhost:11434`.

## Choose a model (recommended)

For strong multilingual performance (including Telugu), start with:

- `qwen2.5:7b-instruct` (good multilingual, moderate size)

Optional alternates (also good):

- `llama3.1:8b-instruct`
- `gemma2:9b-instruct`

Pull the model (one-time, needs internet):

```powershell
ollama pull qwen2.5:7b-instruct
```

## Install this app

From this folder:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Run (offline)

1. Make sure Ollama is running.
2. Start the local server:

```powershell
.\.venv\Scripts\Activate.ps1
python -m farmer_gpt.server
```

3. Open the web UI:
   - `http://127.0.0.1:8000`

Or use the CLI:

```powershell
python -m farmer_gpt.cli
```

## Voice-to-voice setup (offline)

Voice uses **offline** components:

- **STT (speech→text)**: Vosk models stored locally under `models/`
- **TTS (text→speech)**: Windows offline voices via `pyttsx3` (SAPI). Telugu voice quality depends on whether a Telugu voice is installed in Windows.

### STT models (required for voice input)

Download 2 Vosk models (when you have internet) and extract them to:

- `models/vosk-en/` (English)
- `models/vosk-te/` (Telugu)

Helper script (prints instructions/paths):

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\update_speech_models.ps1
```

### Using voice in the web UI

- Click and hold **“Hold to Talk”**, speak, then release.
- It will transcribe offline, send to Ollama, then read the reply aloud.

## Configure

Environment variables:

- `FARMER_GPT_MODEL` (default: `qwen2.5:7b-instruct`)
- `FARMER_GPT_OLLAMA_URL` (default: `http://127.0.0.1:11434`)

Example:

```powershell
$env:FARMER_GPT_MODEL="llama3.1:8b-instruct"
python -m farmer_gpt.server
```

## Update workflow (keep offline most of the time)

When you have internet (weekly/monthly), run:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\update_models.ps1
```

Then disconnect from the internet again. The app continues running offline using the locally cached model(s).

## Notes

- This project never sends data outside your PC. It only calls the local Ollama server on `localhost`.
- For best answers, be specific: crop, location/state, season/month, symptoms, photos (if available), and what you already tried.

