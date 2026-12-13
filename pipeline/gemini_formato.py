"""Prueba de formatos de prompt de Gemini TTS: mide cuánto dura una frase corta con cada uno."""
import base64, json, os, subprocess, time, urllib.request, wave
KEY = os.environ["GEMINI_API_KEY"]
URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash-tts:generateContent"
T = "La ola levanta el Edrie. La cadena del ancla se parte."
STYLE = "Narrador de documental serio y tenso, voz grave y pausada, español de España, tono de suspense contenido, sin exagerar ni sonar publicitario"
VARS = {
    "actual": f"{STYLE}. Lee exactamente este texto:\n\n{T}",
    "solo_texto": T,
    "di": f"Di con tono de narrador de documental serio y tenso: {T}",
}
os.makedirs("demo/formato", exist_ok=True)
for n, prompt in VARS.items():
    body = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": "Iapetus"}}}}}
    req = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json", "x-goog-api-key": KEY})
    try:
        j = json.load(urllib.request.urlopen(req, timeout=120))
        d = base64.b64decode(next(p["inlineData"]["data"] for p in j["candidates"][0]["content"]["parts"] if "inlineData" in p))
        raw = f"demo/formato/{n}.raw"
        open(raw, "wb").write(d)
        fmt = [] if d[:4] == b"RIFF" else ["-f", "s16le", "-ar", "24000", "-ac", "1"]
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *fmt, "-i", raw, f"demo/formato/{n}.mp3"], check=True)
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f"demo/formato/{n}.mp3"], capture_output=True, text=True).stdout.strip()
        print(f"{n}: {out} s", flush=True)
    except Exception as e:  # noqa: BLE001
        print(n, "error", repr(e)[:300], flush=True)
    time.sleep(22)
