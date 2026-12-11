"""Muestras de voz: Gemini TTS y HeyGen (OpenRouter), con Álvaro (edge-tts) de referencia.

Nunca falla el conjunto por una voz: cada intento se registra en demo/voz-nube/informe.json.
"""
import asyncio
import base64
import json
import os
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

TEXT = ("Tú estás en Lituya Bay, 1958, con tu hijo de siete años. El agua sube quinientos veinticuatro metros. "
        "¿Cómo sobrevives? Esta es la historia real de la ola más alta jamás registrada. "
        "Y de los tres barcos que estaban dentro cuando llegó. "
        "Lituya Bay es un fiordo del sureste de Alaska, largo, estrecho y con forma de te. "
        "Su entrada es tan angosta que las corrientes la hacen peligrosa. "
        "Al fondo, dos glaciares. Y justo por la cabecera de la bahía pasa la falla de Fairweather.")
STYLE = ("Narrador de documental serio y tenso, voz grave y pausada, español de España, "
         "tono de suspense contenido, sin exagerar ni sonar publicitario")
OUT = Path("demo/voz-nube")
OUT.mkdir(parents=True, exist_ok=True)
WORK = Path("voz_tmp")
WORK.mkdir(exist_ok=True)
REPORT = []

GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "")
OR_KEY = os.environ.get("OPENROUTER_API_KEY", "")
GEMINI_MODELS = os.environ.get("GEMINI_MODELS", "gemini-3.8-flash-tts,gemini-2.5-flash-preview-tts").split(",")
GEMINI_VOICES = os.environ.get("GEMINI_VOICES", "Charon,Orus,Algenib,Alnilam,Rasalgethi,Gacrux,Enceladus,Iapetus").split(",")
HEYGEN_VOICES = os.environ.get("HEYGEN_VOICES", "nadine").split(",")


def log(**kw):
    REPORT.append(kw)
    print(json.dumps(kw, ensure_ascii=False))


def post(url, headers, body, timeout=120):
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read()


def to_mp3(src: Path, name: str, fmt=None):
    cmd = ["ffmpeg", "-y", "-loglevel", "error"] + (fmt or []) + ["-i", str(src), "-ar", "44100", "-ac", "1", "-b:a", "128k", str(OUT / f"{name}.mp3")]
    subprocess.run(cmd, check=True)


def edge():
    import edge_tts
    p = WORK / "edge.mp3"
    asyncio.run(edge_tts.Communicate(TEXT, "es-ES-AlvaroNeural", rate="-5%").save(str(p)))
    to_mp3(p, "0_referencia_edge_Alvaro")
    log(proveedor="edge", voz="Alvaro", ok=True)


def gemini_one(model, voice):
    name = f"gemini_{model.replace('gemini-', '').replace('-preview', '')}_{voice}"
    t0 = time.time()
    # Ruta clásica generateContent (transcripción + instrucción de estilo en el texto)
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = {"contents": [{"parts": [{"text": f"{STYLE}. Lee exactamente este texto:\n\n{TEXT}"}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
    st, hd, raw = post(url, {"x-goog-api-key": GEMINI_KEY}, body)
    audio = None
    if st == 200:
        try:
            j = json.loads(raw)
            audio = base64.b64decode(j["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
        except Exception as e:  # noqa: BLE001
            log(proveedor="gemini", modelo=model, voz=voice, ok=False, via="generateContent", error=f"parse {e!r} {raw[:300]!r}")
    else:
        log(proveedor="gemini", modelo=model, voz=voice, ok=False, via="generateContent", http=st, error=raw[:400].decode("utf8", "replace"))
    # Ruta Interactions (documentada para 3.8)
    if audio is None:
        body = {"model": model,
                "input": [{"type": "user_input", "content": [{"type": "text", "text": TEXT,
                           "annotations": [{"type": "speech_metadata", "style": STYLE}]}]}],
                "response_format": {"type": "audio"},
                "generation_config": {"speech_config": [{"voice": voice}]}}
        st, hd, raw = post("https://generativelanguage.googleapis.com/v1beta/interactions", {"x-goog-api-key": GEMINI_KEY}, body)
        if st == 200:
            def find(o):
                if isinstance(o, dict):
                    for k, v in o.items():
                        if k in ("data", "audio") and isinstance(v, str) and len(v) > 5000:
                            return v
                        r = find(v)
                        if r:
                            return r
                elif isinstance(o, list):
                    for v in o:
                        r = find(v)
                        if r:
                            return r
            b64 = find(json.loads(raw))
            if b64:
                audio = base64.b64decode(b64)
        if audio is None:
            log(proveedor="gemini", modelo=model, voz=voice, ok=False, via="interactions", http=st, error=raw[:400].decode("utf8", "replace"))
            return st
    src = WORK / f"{name}.bin"
    src.write_bytes(audio)
    # WAV con cabecera (RIFF) o PCM crudo 24 kHz mono 16 bit
    fmt = None if audio[:4] == b"RIFF" else ["-f", "s16le", "-ar", "24000", "-ac", "1"]
    to_mp3(src, name, fmt)
    log(proveedor="gemini", modelo=model, voz=voice, ok=True, segundos=round(time.time() - t0, 1), bytes=len(audio))
    return 200


def gemini():
    if not GEMINI_KEY:
        log(proveedor="gemini", ok=False, error="falta GEMINI_API_KEY")
        return
    for m in GEMINI_MODELS:
        fails = 0
        for v in GEMINI_VOICES:
            st = gemini_one(m, v)
            if st == 429:
                time.sleep(30)  # límite por minuto del nivel gratuito
                st = gemini_one(m, v)
            fails = fails + 1 if st != 200 else 0
            if fails >= 2 and v == GEMINI_VOICES[1]:
                break  # modelo no disponible: no gastar más intentos
            time.sleep(8)


def heygen():
    if not OR_KEY:
        log(proveedor="heygen", ok=False, error="falta OPENROUTER_API_KEY")
        return
    url = "https://openrouter.ai/api/v1/audio/speech"
    hdr = {"Authorization": f"Bearer {OR_KEY}"}
    # Voz inválida a propósito: el error suele listar las voces válidas
    st, hd, raw = post(url, hdr, {"model": "heygen/heygen-voice-1-turbo:free", "input": "Hola.", "voice": "zzz_no_existe", "response_format": "pcm"})
    log(proveedor="heygen", sondeo="voz inexistente", http=st, error=raw[:1500].decode("utf8", "replace"))
    voices = list(HEYGEN_VOICES)
    try:
        for u in ("https://openrouter.ai/api/v1/audio/speech/models/heygen/heygen-voice-1-turbo",
                  "https://openrouter.ai/api/v1/audio/speech/models/heygen/heygen-voice-1-turbo:free"):
            req = urllib.request.Request(u, headers=hdr)
            body = urllib.request.urlopen(req, timeout=30).read().decode("utf8", "replace")
            log(proveedor="heygen", sondeo="lista de voces", url=u, cuerpo=body[:4000])
            try:
                found = []
                def walk(o):
                    if isinstance(o, dict):
                        for k, x in o.items():
                            if k in ("voice", "voice_id", "id", "name") and isinstance(x, str) and 2 < len(x) < 30 and "/" not in x and " " not in x:
                                found.append(x)
                            walk(x)
                    elif isinstance(o, list):
                        for x in o:
                            walk(x)
                walk(json.loads(body))
                for x in found:
                    if x not in voices:
                        voices.append(x)
            except Exception:  # noqa: BLE001
                pass
            break
    except Exception as e:  # noqa: BLE001
        log(proveedor="heygen", sondeo="lista de voces", ok=False, error=repr(e))
    voices = voices[:14]
    for v in voices:
        t0 = time.time()
        st, hd, raw = post(url, hdr, {"model": "heygen/heygen-voice-1-turbo:free", "input": TEXT, "voice": v, "response_format": "pcm"})
        if st == 200 and len(raw) > 5000:
            p = WORK / f"heygen_{v}.pcm"
            p.write_bytes(raw)
            to_mp3(p, f"heygen_{v}", ["-f", "s16le", "-ar", "44100", "-ac", "1"])
            log(proveedor="heygen", voz=v, ok=True, segundos=round(time.time() - t0, 1), bytes=len(raw),
                limites={k: x for k, x in hd.items() if "ratelimit" in k.lower() or "remaining" in k.lower()})
        else:
            log(proveedor="heygen", voz=v, ok=False, http=st, error=raw[:600].decode("utf8", "replace"))
        time.sleep(3)
    if os.environ.get("HEYGEN_EXPERIMENTO"):
        for tag, extra in (("lang_es", {"language": "es"}), ("lang_esES", {"language": "es-ES", "locale": "es-ES"})):
            body = {"model": "heygen/heygen-voice-1-turbo:free", "input": TEXT, "voice": "bram", "response_format": "pcm", **extra}
            st, hd, raw = post(url, hdr, body)
            if st == 200 and len(raw) > 5000:
                pth = WORK / f"exp_{tag}.pcm"
                pth.write_bytes(raw)
                to_mp3(pth, f"heygen_bram_{tag}", ["-f", "s16le", "-ar", "44100", "-ac", "1"])
                log(proveedor="heygen", experimento=tag, ok=True, bytes=len(raw))
            else:
                log(proveedor="heygen", experimento=tag, ok=False, http=st, error=raw[:500].decode("utf8", "replace"))
            time.sleep(3)


for fn in ((heygen,) if os.environ.get("SOLO_HEYGEN") else (edge, gemini, heygen)):
    try:
        fn()
    except Exception as e:  # noqa: BLE001
        log(paso=fn.__name__, ok=False, error=repr(e))
(OUT / ("informe_heygen2.json" if os.environ.get("SOLO_HEYGEN") else "informe.json")).write_text(json.dumps(REPORT, ensure_ascii=False, indent=1))
