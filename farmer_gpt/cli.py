from __future__ import annotations

import os
import sys
from typing import Dict, List

import requests

from farmer_gpt.lang import detect_primary_language, language_name
from farmer_gpt.prompts import FARMER_SYSTEM_PROMPT


OLLAMA_URL = os.getenv("FARMER_GPT_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
MODEL = os.getenv("FARMER_GPT_MODEL", "qwen2.5:7b-instruct")


def ollama_chat(model: str, messages: List[Dict[str, str]]) -> str:
    r = requests.post(
        f"{OLLAMA_URL}/api/chat",
        json={"model": model, "messages": messages, "stream": False},
        timeout=180,
    )
    if r.status_code != 200:
        raise RuntimeError(f"Ollama error: {r.status_code} {r.text}")
    data = r.json()
    return ((data.get("message") or {}).get("content") or "").strip()


def main() -> int:
    print("FarmerGPT (Offline) CLI")
    print(f"- Ollama: {OLLAMA_URL}")
    print(f"- Model:  {MODEL}")
    print("Type your question in English or Telugu. Type /exit to quit.\n")

    history: List[Dict[str, str]] = [{"role": "system", "content": FARMER_SYSTEM_PROMPT}]

    while True:
        try:
            user = input("You> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0

        if not user:
            continue
        if user.lower() in {"/exit", "exit", "quit"}:
            return 0

        lang = detect_primary_language(user)
        print(f"[Detected: {language_name(lang)}]")

        # Add a per-turn language instruction so it replies in the user's language.
        messages = history + [{"role": "system", "content": f"Language policy: Respond in {language_name(lang)}."}]
        messages.append({"role": "user", "content": user})

        try:
            reply = ollama_chat(MODEL, messages)
        except Exception as e:
            print(f"Error: {e}\n")
            continue

        print(f"FarmerGPT> {reply}\n")

        history.append({"role": "user", "content": user})
        history.append({"role": "assistant", "content": reply})
        history = history[-40:]


if __name__ == "__main__":
    raise SystemExit(main())

