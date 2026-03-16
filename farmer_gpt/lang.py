from __future__ import annotations

from langdetect import DetectorFactory, detect_langs


DetectorFactory.seed = 0  # make language detection deterministic


def detect_primary_language(text: str) -> str:
    """
    Returns 'te' for Telugu, 'en' for English, else best-effort fallback.
    """
    cleaned = (text or "").strip()
    if not cleaned:
        return "en"

    # Fast heuristic: Telugu unicode block
    if any("\u0C00" <= ch <= "\u0C7F" for ch in cleaned):
        return "te"

    try:
        langs = detect_langs(cleaned)
        if not langs:
            return "en"
        best = langs[0].lang
        if best in {"te", "en"}:
            return best
        return best
    except Exception:
        return "en"


def language_name(code: str) -> str:
    return {"te": "Telugu", "en": "English"}.get(code, code)

