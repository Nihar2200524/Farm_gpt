from __future__ import annotations

import base64
import io
import json
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional, Tuple

import pyttsx3
from vosk import KaldiRecognizer, Model


@dataclass(frozen=True)
class SttResult:
    text: str
    language: str  # 'en' or 'te' (best-effort)


_vosk_models: Dict[str, Model] = {}
_tts_engine: Optional[pyttsx3.Engine] = None


def _models_dir() -> Path:
    # Default: ./models/ relative to repo root (works when run from project folder)
    return Path(os.getenv("FARMER_GPT_MODELS_DIR", "models")).resolve()


def _get_vosk_model(lang: str) -> Model:
    """
    Loads and caches a Vosk model from disk.

    Expected directories:
    - models/vosk-en
    - models/vosk-te
    """
    key = "te" if lang == "te" else "en"
    if key in _vosk_models:
        return _vosk_models[key]

    model_path = _models_dir() / ("vosk-te" if key == "te" else "vosk-en")
    if not model_path.exists():
        raise FileNotFoundError(
            f"Missing Vosk model at {model_path}. "
            f"Download and extract an offline model into that folder."
        )

    m = Model(str(model_path))
    _vosk_models[key] = m
    return m


def stt_from_wav_bytes(wav_bytes: bytes, lang: str, sample_rate: int = 16000) -> SttResult:
    """
    Speech-to-text from WAV (PCM mono) bytes using Vosk.
    The browser side sends 16 kHz mono PCM WAV.
    """
    model = _get_vosk_model(lang)
    rec = KaldiRecognizer(model, float(sample_rate))
    rec.SetWords(False)

    # Feed in chunks
    bio = io.BytesIO(wav_bytes)
    chunk = bio.read(4000)
    while chunk:
        rec.AcceptWaveform(chunk)
        chunk = bio.read(4000)

    final = json.loads(rec.FinalResult() or "{}")
    text = (final.get("text") or "").strip()
    return SttResult(text=text, language=("te" if lang == "te" else "en"))


def _get_tts_engine() -> pyttsx3.Engine:
    global _tts_engine
    if _tts_engine is None:
        _tts_engine = pyttsx3.init()
        _tts_engine.setProperty("rate", int(os.getenv("FARMER_GPT_TTS_RATE", "175")))
        _tts_engine.setProperty("volume", float(os.getenv("FARMER_GPT_TTS_VOLUME", "1.0")))
    return _tts_engine


def _pick_voice(engine: pyttsx3.Engine, lang: str) -> Optional[str]:
    """
    Best-effort voice selection.
    On Windows (SAPI5) this depends on installed voices/language packs.
    """
    want = "te" if lang == "te" else "en"
    voices = engine.getProperty("voices") or []

    def score(v) -> int:
        hay = " ".join(
            [
                str(getattr(v, "id", "") or ""),
                str(getattr(v, "name", "") or ""),
                str(getattr(v, "languages", "") or ""),
            ]
        ).lower()
        if want == "te":
            return 2 if ("te" in hay or "telugu" in hay) else 0
        return 2 if ("en" in hay or "english" in hay) else 0

    best = None
    best_score = -1
    for v in voices:
        s = score(v)
        if s > best_score:
            best_score = s
            best = getattr(v, "id", None)
    return best if best_score > 0 else None


def tts_to_wav_bytes(text: str, lang: str) -> bytes:
    """
    Text-to-speech using offline engine (pyttsx3).
    Writes to a temporary WAV file and returns bytes.
    """
    engine = _get_tts_engine()
    voice_id = _pick_voice(engine, lang)
    if voice_id:
        engine.setProperty("voice", voice_id)

    with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as tmp:
        out_path = tmp.name

    try:
        engine.save_to_file(text, out_path)
        engine.runAndWait()
        return Path(out_path).read_bytes()
    finally:
        try:
            Path(out_path).unlink(missing_ok=True)
        except Exception:
            pass


def wav_bytes_to_data_url(wav_bytes: bytes) -> str:
    b64 = base64.b64encode(wav_bytes).decode("ascii")
    return f"data:audio/wav;base64,{b64}"

