from __future__ import annotations

import os
import time
from typing import Any, Dict, List, Optional

import requests
from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from farmer_gpt.lang import detect_primary_language, language_name
from farmer_gpt.prompts import FARMER_SYSTEM_PROMPT


OLLAMA_URL = os.getenv("FARMER_GPT_OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
MODEL = os.getenv("FARMER_GPT_MODEL", "qwen2.5:7b-instruct")


VOICE_ENABLED = os.getenv("FARMER_GPT_ENABLE_VOICE", "1") not in {"0", "false", "False", "no", "NO"}


def _voice_available() -> bool:
    if not VOICE_ENABLED:
        return False
    try:
        import farmer_gpt.speech  # noqa: F401

        return True
    except Exception:
        return False


class ChatMessage(BaseModel):
    role: str = Field(pattern="^(system|user|assistant)$")
    content: str


class ChatRequest(BaseModel):
    message: str
    history: List[ChatMessage] = Field(default_factory=list)


class ChatResponse(BaseModel):
    reply: str
    model: str
    detected_language: str
    detected_language_name: str
    latency_ms: int


def ollama_chat(
    *,
    model: str,
    messages: List[Dict[str, str]],
    ollama_url: str,
    timeout_s: int = 180,
) -> str:
    url = f"{ollama_url}/api/chat"
    payload: Dict[str, Any] = {
        "model": model,
        "messages": messages,
        "stream": False,
    }
    r = requests.post(url, json=payload, timeout=timeout_s)
    if r.status_code != 200:
        raise HTTPException(status_code=502, detail=f"Ollama error: {r.status_code} {r.text}")
    data = r.json()
    msg = (data.get("message") or {}).get("content")
    if not isinstance(msg, str):
        raise HTTPException(status_code=502, detail="Unexpected Ollama response shape.")
    return msg


def build_messages(user_text: str, history: List[ChatMessage]) -> List[Dict[str, str]]:
    lang = detect_primary_language(user_text)
    lang_hint = (
        "Respond in Telugu."
        if lang == "te"
        else "Respond in English."
        if lang == "en"
        else f"Respond in the user's language ({lang})."
    )

    system = FARMER_SYSTEM_PROMPT + "\n\n" + f"Language policy: {lang_hint}"

    msgs: List[Dict[str, str]] = [{"role": "system", "content": system}]
    for m in history[-20:]:
        msgs.append({"role": m.role, "content": m.content})
    msgs.append({"role": "user", "content": user_text})
    return msgs


app = FastAPI(title="FarmerGPT (Offline)", version="1.0.0")


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return """<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>FarmerGPT (Offline)</title>
    <style>
      body { font-family: system-ui, -apple-system, Segoe UI, Roboto, Arial, sans-serif; margin: 0; background:#0b1220; color:#e8eefc; }
      .wrap { max-width: 900px; margin: 0 auto; padding: 24px; }
      .card { background:#121a2b; border:1px solid #22304d; border-radius: 14px; padding: 16px; }
      textarea { width: 100%; min-height: 110px; border-radius: 12px; border: 1px solid #2a3a5f; background:#0c1425; color:#e8eefc; padding: 12px; resize: vertical; }
      button { background:#2b6fff; border:none; color:white; padding: 10px 14px; border-radius: 12px; font-weight:600; cursor:pointer; }
      button:disabled { opacity:0.6; cursor:not-allowed; }
      .row { display:flex; gap:12px; align-items:center; justify-content:space-between; flex-wrap:wrap; }
      .meta { font-size: 12px; color:#b8c6ea; }
      .chat { margin-top: 16px; display:flex; flex-direction:column; gap:12px; }
      .bubble { padding: 12px 14px; border-radius: 14px; border:1px solid #22304d; background:#0c1425; white-space: pre-wrap; }
      .bubble.user { background:#0d1b33; border-color:#2a3a5f; }
      .bubble.assistant { background:#0b1f17; border-color:#1f4a3a; }
      .row-left { display:flex; gap:12px; align-items:center; flex-wrap:wrap; }
      .btn-secondary { background:#23314d; }
      .btn-danger { background:#b91c1c; }
      .title { display:flex; flex-direction:column; gap:2px; }
      .title h1 { margin:0; font-size: 18px; }
      .hint { color:#b8c6ea; font-size: 13px; margin-top:4px; }
      a { color:#8fb3ff; }
    </style>
  </head>
  <body>
    <div class="wrap">
      <div class="row">
        <div class="title">
          <h1>FarmerGPT (Offline)</h1>
          <div class="hint">Ask in English or తెలుగు. It replies in the same language.</div>
        </div>
        <div class="meta" id="meta"></div>
      </div>
      <div class="card">
        <textarea id="msg" placeholder="Type your question… (Example: వరి ఆకులపై మచ్చలు వస్తున్నాయి. ఏమి చేయాలి?)"></textarea>
        <div class="row" style="margin-top:12px">
          <div class="row-left">
            <button id="send">Send</button>
            <button id="talk" class="btn-secondary" title="Hold to record, release to send">Hold to Talk</button>
          </div>
          <div class="meta">Runs locally. Needs Ollama running on your PC.</div>
        </div>
        <div class="chat" id="chat"></div>
      </div>
      <div class="meta" style="margin-top:12px">
        Tips: include crop, stage, location, season, symptoms, and photos (describe them) for better help.
      </div>
    </div>
    <script>
      const chatEl = document.getElementById('chat');
      const metaEl = document.getElementById('meta');
      const msgEl = document.getElementById('msg');
      const sendBtn = document.getElementById('send');
      const talkBtn = document.getElementById('talk');
      const history = [];

      function addBubble(text, who) {
        const div = document.createElement('div');
        div.className = 'bubble ' + who;
        div.textContent = text;
        chatEl.appendChild(div);
        div.scrollIntoView({behavior:'smooth', block:'end'});
      }

      async function send() {
        const text = (msgEl.value || '').trim();
        if (!text) return;
        msgEl.value = '';
        addBubble(text, 'user');
        sendBtn.disabled = true;
        talkBtn.disabled = true;
        try {
          const res = await fetch('/api/chat', {
            method: 'POST',
            headers: {'Content-Type':'application/json'},
            body: JSON.stringify({message: text, history})
          });
          const data = await res.json();
          if (!res.ok) throw new Error(data.detail || 'Request failed');
          addBubble(data.reply, 'assistant');
          metaEl.textContent = `Model: ${data.model} | Detected: ${data.detected_language_name} | ${data.latency_ms} ms`;
          history.push({role:'user', content:text});
          history.push({role:'assistant', content:data.reply});

          // Voice reply (best-effort). If TTS models/voices are missing, it will fail silently.
          try {
            const ttsRes = await fetch('/api/tts', {
              method: 'POST',
              headers: {'Content-Type':'application/json'},
              body: JSON.stringify({text: data.reply, language: data.detected_language})
            });
            const tts = await ttsRes.json();
            if (ttsRes.ok && tts.audio_data_url) {
              const audio = new Audio(tts.audio_data_url);
              audio.play().catch(() => {});
            }
          } catch (_) {}
        } catch (e) {
          addBubble('Error: ' + (e.message || e), 'assistant');
        } finally {
          sendBtn.disabled = false;
          talkBtn.disabled = false;
        }
      }

      sendBtn.addEventListener('click', send);
      msgEl.addEventListener('keydown', (e) => {
        if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') send();
      });

      // Offline voice: record PCM -> downsample to 16k -> WAV -> /api/stt -> /api/chat
      let audioCtx = null;
      let mediaStream = null;
      let sourceNode = null;
      let procNode = null;
      let chunks = [];
      let recording = false;

      function downsampleBuffer(buffer, inRate, outRate) {
        if (outRate === inRate) return buffer;
        const ratio = inRate / outRate;
        const newLen = Math.round(buffer.length / ratio);
        const result = new Float32Array(newLen);
        let offsetResult = 0;
        let offsetBuffer = 0;
        while (offsetResult < result.length) {
          const nextOffsetBuffer = Math.round((offsetResult + 1) * ratio);
          let accum = 0, count = 0;
          for (let i = offsetBuffer; i < nextOffsetBuffer && i < buffer.length; i++) {
            accum += buffer[i];
            count++;
          }
          result[offsetResult] = accum / (count || 1);
          offsetResult++;
          offsetBuffer = nextOffsetBuffer;
        }
        return result;
      }

      function encodeWAV(samples, sampleRate) {
        const buffer = new ArrayBuffer(44 + samples.length * 2);
        const view = new DataView(buffer);
        function writeString(offset, str) {
          for (let i = 0; i < str.length; i++) view.setUint8(offset + i, str.charCodeAt(i));
        }
        let offset = 0;
        writeString(offset, 'RIFF'); offset += 4;
        view.setUint32(offset, 36 + samples.length * 2, true); offset += 4;
        writeString(offset, 'WAVE'); offset += 4;
        writeString(offset, 'fmt '); offset += 4;
        view.setUint32(offset, 16, true); offset += 4;       // PCM
        view.setUint16(offset, 1, true); offset += 2;        // format
        view.setUint16(offset, 1, true); offset += 2;        // mono
        view.setUint32(offset, sampleRate, true); offset += 4;
        view.setUint32(offset, sampleRate * 2, true); offset += 4;
        view.setUint16(offset, 2, true); offset += 2;        // block align
        view.setUint16(offset, 16, true); offset += 2;       // bits
        writeString(offset, 'data'); offset += 4;
        view.setUint32(offset, samples.length * 2, true); offset += 4;
        for (let i = 0; i < samples.length; i++, offset += 2) {
          let s = Math.max(-1, Math.min(1, samples[i]));
          view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7FFF, true);
        }
        return new Blob([view], { type: 'audio/wav' });
      }

      async function startRecording() {
        if (recording) return;
        recording = true;
        talkBtn.classList.add('btn-danger');
        talkBtn.textContent = 'Recording…';
        chunks = [];
        mediaStream = await navigator.mediaDevices.getUserMedia({ audio: true });
        audioCtx = new (window.AudioContext || window.webkitAudioContext)();
        sourceNode = audioCtx.createMediaStreamSource(mediaStream);
        procNode = audioCtx.createScriptProcessor(4096, 1, 1);
        procNode.onaudioprocess = (e) => {
          const input = e.inputBuffer.getChannelData(0);
          chunks.push(new Float32Array(input));
        };
        sourceNode.connect(procNode);
        procNode.connect(audioCtx.destination);
      }

      async function stopRecordingAndSend() {
        if (!recording) return;
        recording = false;
        talkBtn.classList.remove('btn-danger');
        talkBtn.textContent = 'Hold to Talk';

        try {
          procNode && procNode.disconnect();
          sourceNode && sourceNode.disconnect();
          mediaStream && mediaStream.getTracks().forEach(t => t.stop());
          const inRate = audioCtx ? audioCtx.sampleRate : 48000;
          audioCtx && audioCtx.close();
          audioCtx = null;

          // Flatten buffers
          let len = 0;
          for (const c of chunks) len += c.length;
          const merged = new Float32Array(len);
          let off = 0;
          for (const c of chunks) { merged.set(c, off); off += c.length; }

          const down = downsampleBuffer(merged, inRate, 16000);
          const wav = encodeWAV(down, 16000);

          sendBtn.disabled = true;
          talkBtn.disabled = true;
          addBubble('[Voice message…]', 'user');

          const sttRes = await fetch('/api/stt', { method:'POST', body: wav });
          const stt = await sttRes.json();
          if (!sttRes.ok) throw new Error(stt.detail || 'STT failed');
          const text = (stt.text || '').trim();
          if (!text) throw new Error('Could not recognize speech. Try again closer to the mic.');

          // Replace placeholder bubble by adding the recognized text
          addBubble(text, 'user');

          const res = await fetch('/api/chat', {
            method: 'POST',
            headers: {'Content-Type':'application/json'},
            body: JSON.stringify({message: text, history})
          });
          const data = await res.json();
          if (!res.ok) throw new Error(data.detail || 'Request failed');
          addBubble(data.reply, 'assistant');
          metaEl.textContent = `Model: ${data.model} | Detected: ${data.detected_language_name} | ${data.latency_ms} ms`;
          history.push({role:'user', content:text});
          history.push({role:'assistant', content:data.reply});

          try {
            const ttsRes = await fetch('/api/tts', {
              method: 'POST',
              headers: {'Content-Type':'application/json'},
              body: JSON.stringify({text: data.reply, language: stt.language || data.detected_language})
            });
            const tts = await ttsRes.json();
            if (ttsRes.ok && tts.audio_data_url) {
              const audio = new Audio(tts.audio_data_url);
              audio.play().catch(() => {});
            }
          } catch (_) {}
        } catch (e) {
          addBubble('Voice error: ' + (e.message || e), 'assistant');
        } finally {
          sendBtn.disabled = false;
          talkBtn.disabled = false;
        }
      }

      // Voice is optional in serverless environments; hide the button if disabled.
      fetch('/api/capabilities').then(r => r.json()).then(c => {
        if (!c.voice) {
          talkBtn.style.display = 'none';
          return;
        }
        talkBtn.addEventListener('mousedown', () => startRecording().catch(err => addBubble('Mic error: ' + err.message, 'assistant')));
        talkBtn.addEventListener('mouseup', () => stopRecordingAndSend());
        talkBtn.addEventListener('mouseleave', () => { if (recording) stopRecordingAndSend(); });
        talkBtn.addEventListener('touchstart', (e) => { e.preventDefault(); startRecording().catch(err => addBubble('Mic error: ' + err.message, 'assistant')); });
        talkBtn.addEventListener('touchend', (e) => { e.preventDefault(); stopRecordingAndSend(); });
      }).catch(() => { talkBtn.style.display = 'none'; });
    </script>
  </body>
</html>"""


@app.get("/api/health")
def health() -> Dict[str, Any]:
    try:
        r = requests.get(f"{OLLAMA_URL}/api/version", timeout=5)
        ok = r.status_code == 200
        version = r.json() if ok else {"error": r.text}
    except Exception as e:
        ok = False
        version = {"error": str(e)}
    return {"ok": ok, "ollama_url": OLLAMA_URL, "model": MODEL, "ollama": version}


@app.get("/api/capabilities")
def capabilities() -> Dict[str, Any]:
    return {"voice": _voice_available()}


@app.post("/api/chat", response_model=ChatResponse)
def chat(req: ChatRequest) -> ChatResponse:
    user_text = (req.message or "").strip()
    if not user_text:
        raise HTTPException(status_code=400, detail="Message is empty.")

    detected = detect_primary_language(user_text)
    messages = build_messages(user_text, req.history)

    t0 = time.time()
    reply = ollama_chat(model=MODEL, messages=messages, ollama_url=OLLAMA_URL)
    latency_ms = int((time.time() - t0) * 1000)

    return ChatResponse(
        reply=reply.strip(),
        model=MODEL,
        detected_language=detected,
        detected_language_name=language_name(detected),
        latency_ms=latency_ms,
    )


class SttResponse(BaseModel):
    text: str
    language: str
    language_name: str


@app.post("/api/stt", response_model=SttResponse)
async def stt(request: Request) -> SttResponse:
    """
    Accepts raw audio/wav bytes from the browser (16kHz mono PCM WAV).
    Language choice is best-effort: Telugu if Telugu characters are likely, else English.
    """
    wav_bytes = await request.body()
    if not wav_bytes:
        raise HTTPException(status_code=400, detail="No audio received.")

    if not _voice_available():
        raise HTTPException(status_code=503, detail="Voice is disabled or speech dependencies are not installed.")

    # Heuristic: default to English; user can switch by speaking Telugu (models are separate).
    # For now, try Telugu first if the user typed Telugu last in chat history isn't available here.
    # We'll just do English by default, and if it returns empty, try Telugu.
    try:
        from farmer_gpt.speech import stt_from_wav_bytes

        res = stt_from_wav_bytes(wav_bytes, "en")
        if not res.text:
            res = stt_from_wav_bytes(wav_bytes, "te")
    except FileNotFoundError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"STT failed: {e}")

    return SttResponse(text=res.text, language=res.language, language_name=language_name(res.language))


class TtsRequest(BaseModel):
    text: str
    language: str = "en"


class TtsResponse(BaseModel):
    audio_data_url: str


@app.post("/api/tts", response_model=TtsResponse)
def tts(req: TtsRequest) -> TtsResponse:
    text = (req.text or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="Text is empty.")

    if not _voice_available():
        raise HTTPException(status_code=503, detail="Voice is disabled or speech dependencies are not installed.")

    lang = "te" if req.language == "te" else "en"
    try:
        from farmer_gpt.speech import tts_to_wav_bytes, wav_bytes_to_data_url

        wav_bytes = tts_to_wav_bytes(text, lang)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"TTS failed: {e}")

    return TtsResponse(audio_data_url=wav_bytes_to_data_url(wav_bytes))


def main() -> None:
    import uvicorn

    uvicorn.run("farmer_gpt.server:app", host="127.0.0.1", port=8000, reload=False)


if __name__ == "__main__":
    main()

