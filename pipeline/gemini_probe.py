"""Mide la cuota real del nivel gratuito de Gemini TTS: llama hasta recibir 429 y guarda el cuerpo del error."""
import json, os, time, urllib.request, urllib.error
KEY = os.environ["GEMINI_API_KEY"]
URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash-tts:generateContent"
body = {"contents": [{"parts": [{"text": "Narrador de documental grave y tenso, español de España. Lee exactamente este texto:\n\nEl agua sube quinientos veinticuatro metros."}]}],
        "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": "Iapetus"}}}}}
log, t0 = [], time.time()
for i in range(1, 91):
    req = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json", "x-goog-api-key": KEY})
    try:
        r = urllib.request.urlopen(req, timeout=90); r.read(); st, txt = r.status, ""
    except urllib.error.HTTPError as e:
        st, txt = e.code, e.read().decode("utf8", "replace")[:1500]
    log.append({"n": i, "t": round(time.time() - t0), "http": st, "error": txt})
    print(log[-1], flush=True)
    if st == 429 and ("PerDay" in txt or "per day" in txt.lower()):
        break
    if st == 429:
        time.sleep(30)
    json.dump(log, open("demo/voz-nube/probe_cuota_gemini.json", "w"), ensure_ascii=False, indent=1)
    time.sleep(21)
os.makedirs("demo/voz-nube", exist_ok=True)
json.dump(log, open("demo/voz-nube/probe_cuota_gemini.json", "w"), ensure_ascii=False, indent=1)
