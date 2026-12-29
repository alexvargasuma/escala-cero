"""Voz sintética gratuita con respaldo automático.

Producción: solo Gemini Iapetus (ver ENGINES); Álvaro/Kokoro/Piper solo con TTS_ALLOW_FALLBACK=1. La voz se decide para el vídeo entero:
si falla cualquier escena con un motor, se rehacen todas con el siguiente, para que
nunca se mezclen dos voces en el mismo vídeo.
"""
import asyncio
import base64
import hashlib
import json
import os
import re
import time
import urllib.error
import subprocess
import sys
import urllib.request
import wave
from pathlib import Path

import pronunciacion

GEMINI_MODEL = os.environ.get("GEMINI_TTS_MODEL", "gemini-3.8-flash-tts")
GEMINI_VOICE = os.environ.get("GEMINI_TTS_VOICE", "Iapetus")
# Sin instrucción de estilo: con «Narrador... pausada... Lee exactamente este texto:» delante, Gemini leía/rellenaba ~17 s
# extra por escena (11 palabras = 21,6 s; solo el texto = 4,2 s) y el vídeo de Lituya salía de 9,7 min en vez de ~3,5.
# Estilo opcional (variable de entorno GEMINI_TTS_STYLE); vacío = sin prefijo. Solo activarlo tras medir duración (workflow «Voz natural»).
GEMINI_STYLE = os.environ.get("GEMINI_TTS_STYLE", "Con tensión contenida:")  # activo desde 22-dic. Gemini la lee en alto al empezar: voz_limpia.py la recorta. Vacío = sin prefijo
GEMINI_GAP = float(os.environ.get("GEMINI_GAP", "21"))  # segundos mínimos entre llamadas (cuota por minuto)
EDGE_VOICE = "es-ES-AlvaroNeural"
KOKORO_VOICE = "em_alex"
PIPER_VOICE = "es_ES-davefx-medium"
KOKORO_BASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"


def wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / float(w.getframerate())


def _to_wav(src: Path, dst: Path) -> None:
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-ar", "44100", "-ac", "1", str(dst)], check=True)


def _edge(texts: list[str], outdir: Path) -> list[Path]:
    import edge_tts

    async def one(text: str, mp3: Path) -> None:
        last = None
        for attempt in range(3):
            try:
                await edge_tts.Communicate(text, EDGE_VOICE, rate="-5%").save(str(mp3))
                if mp3.stat().st_size > 1000:
                    return
            except Exception as e:  # noqa: BLE001
                last = e
            await asyncio.sleep(2 * (attempt + 1))
        raise RuntimeError(f"edge-tts falló: {last!r}")

    outs = []
    for i, t in enumerate(texts, 1):
        mp3, wav = outdir / f"voice_{i:02d}.mp3", outdir / f"voice_{i:02d}.wav"
        asyncio.run(one(t, mp3))
        _to_wav(mp3, wav)
        outs.append(wav)
    return outs


class GeminiQuota(RuntimeError):
    """Cuota diaria agotada: reintentar hoy no sirve; quedará en caché lo ya generado."""


def _gemini_cache_dir(outdir: Path) -> Path:
    d = outdir.parent.parent / ".voices" / "gemini"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _limite(msg: str) -> str:
    """Qué límite de la cuota ha saltado (para el registro): identificador y valor."""
    ids = re.findall(r'"quotaId":\s*"([^"]+)"', msg) + re.findall(r'"quotaValue":\s*"?(\d+)', msg) + re.findall(r"limit: \d+", msg)
    return " ".join(dict.fromkeys(ids))


def _gemini_call(text: str) -> bytes:
    text = "\n\n".join(pronunciacion.hablado(p) for p in text.split("\n\n"))  # cifras, horas y nombres tal como se pronuncian
    key = os.environ.get("GEMINI_API_KEY", "")
    if not key:
        raise RuntimeError("falta GEMINI_API_KEY")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
    body = {"contents": [{"parts": [{"text": (f"{GEMINI_STYLE}\n\n{text}" if GEMINI_STYLE else text)}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": GEMINI_VOICE}}}}}
    last = ""
    for attempt in range(8):
        req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", "x-goog-api-key": key})
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                j = json.loads(r.read())
            parts = j["candidates"][0]["content"]["parts"]
            data = next(p["inlineData"]["data"] for p in parts if "inlineData" in p)
            audio = base64.b64decode(data)
            if len(audio) > 4000:
                return audio
            last = "audio vacío"
        except urllib.error.HTTPError as e:
            msg = e.read().decode("utf8", "replace")
            last = f"HTTP {e.code} {_limite(msg)} {msg[:300]}"
            if e.code == 429:
                if re.search(r"PerDay|per day|daily", msg, re.I):
                    raise GeminiQuota(last) from None
                m = re.search(r'"retryDelay":\s*"(\d+(?:\.\d+)?)s"', msg)
                time.sleep(min(90.0, float(m.group(1)) + 2) if m else 30 * (attempt + 1) ** 0.5)
                continue
            if e.code in (400, 401, 403, 404):
                raise RuntimeError(last) from None
        except Exception as e:  # noqa: BLE001  (red, JSON, bloqueo de seguridad sin audio...)
            last = repr(e)
        time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"Gemini TTS falló tras reintentos: {last}")


def _key(text: str, spoken: bool, style: str | None = None) -> str:
    t = pronunciacion.hablado(text) if spoken else text
    st = GEMINI_STYLE if style is None else style
    return hashlib.sha1(f"{GEMINI_MODEL}|{GEMINI_VOICE}|{st}|{t}".encode()).hexdigest()[:20]


def _en_cache(text: str, cache: Path) -> bool:
    return any(f.exists() and f.stat().st_size > 4000 for f in
               (cache / f"{_key(text, False)}.wav", cache / f"{_key(text, False, '')}.wav", cache / f"{_key(text, True)}.wav"))


def _gemini_bloques(texts: list[str], cache: Path) -> int:
    """Genera las escenas que faltan de 3 en 3 por llamada (la cuota diaria cuenta llamadas). Devuelve cuántas ha dejado en caché.
    Un bloque que no se puede cortar con seguridad se deja sin guardar: _gemini_scene lo hará escena a escena."""
    if os.environ.get("GEMINI_SOLO_CACHE") == "1" or os.environ.get("GEMINI_BLOQUES", "1") == "0":
        return 0
    try:
        import voz_bloques
    except ImportError:
        return 0
    if not voz_bloques.disponible():
        return 0
    hechas = 0
    for g in voz_bloques.grupos(texts, [not _en_cache(t, cache) for t in texts]):
        if len(g) < 2:
            continue
        partes = [texts[k] for k in g]
        nombre = "bloque_" + _key(" ".join(partes), True)
        raw, wav = cache / f"{nombre}.raw", cache / f"{nombre}.tmp"
        try:
            raw.write_bytes(_gemini_call("\n\n".join(partes)))
            fmt = [] if raw.read_bytes()[:4] == b"RIFF" else ["-f", "s16le", "-ar", "24000", "-ac", "1"]
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *fmt, "-i", str(raw), "-ar", "44100", "-ac", "1", "-f", "wav", str(wav)], check=True)
            voz_bloques.separar(wav, partes, [cache / f"{_key(t, True)}.wav" for t in partes])
            hechas += len(g)
            print(f"  voz: escenas {g[0] + 1}-{g[-1] + 1} en una sola llamada")
        except voz_bloques.CorteDudoso as e:
            print(f"  AVISO voz: el bloque {g[0] + 1}-{g[-1] + 1} no se puede cortar con seguridad ({e}); irá escena a escena")
        finally:
            raw.unlink(missing_ok=True)
            wav.unlink(missing_ok=True)
        time.sleep(GEMINI_GAP)
    return hechas


def _gemini_scene(text: str, cache: Path) -> Path:
    # Compatibilidad: voces ya generadas con el texto crudo (vídeos publicados, reciclaje de Shorts) se reutilizan.
    for legacy in (cache / f"{_key(text, False)}.wav", cache / f"{_key(text, False, '')}.wav"):  # con y sin estilo
        if legacy.exists() and legacy.stat().st_size > 4000:
            return legacy
    h = _key(text, True)
    wav = cache / f"{h}.wav"
    if wav.exists() and wav.stat().st_size > 4000:
        return wav
    if os.environ.get("GEMINI_SOLO_CACHE") == "1":  # reciclaje de Shorts: no gasta nada de la cuota de voz de los largos
        raise GeminiQuota("modo solo caché: falta esta escena en la caché de voz")
    raw = cache / f"{h}.raw"
    raw.write_bytes(_gemini_call(text))
    fmt = [] if raw.read_bytes()[:4] == b"RIFF" else ["-f", "s16le", "-ar", "24000", "-ac", "1"]
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *fmt, "-i", str(raw), "-ar", "44100", "-ac", "1", str(wav)], check=True)
    raw.unlink()
    time.sleep(GEMINI_GAP)
    return wav


GEMINI_TARGET_WPM = float(os.environ.get("GEMINI_TARGET_WPM", "150"))
MAX_TEMPO = float(os.environ.get("GEMINI_MAX_TEMPO", "1.25" if GEMINI_STYLE else "1.12"))  # más rápido que esto suena a robot


def _gemini_fit(wav: Path, text: str) -> Path:
    """Recorta silencio inicial/final y COMPRIME (no borra) las pausas largas a ~0,35 s, para que queden pausas naturales entre
    frases. Antes se borraban todas las pausas >0,45 s y se aceleraba hasta 1,6x: la voz sonaba corrida y robótica.
    Solo acelera (máx. 1,12x) si la lectura es muy lenta."""
    if GEMINI_STYLE and wav.stem != _key(text, False, ""):  # voz generada con estilo: quita la instrucción si se lee en alto
        import voz_limpia
        wav = voz_limpia.limpiar(wav, GEMINI_STYLE)
    fit = wav.with_suffix(".fit.wav")
    words = len(text.split())
    if not fit.exists():
        trimmed = wav.with_suffix(".trim.wav")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-af",
                        "silenceremove=start_periods=1:start_threshold=-45dB:"
                        "stop_periods=-1:stop_duration=0.8:stop_silence=0.35:stop_threshold=-45dB",
                        str(trimmed)], check=True)
        d = wav_duration(trimmed)
        wpm = words / (d / 60) if d > 0 else GEMINI_TARGET_WPM
        tempo = min(MAX_TEMPO, max(1.0, GEMINI_TARGET_WPM / wpm))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(trimmed), "-af", f"atempo={tempo:.3f}", str(fit)], check=True)
        print(f"  voz: {words} palabras, {wav_duration(wav):.1f}s bruto -> {d:.1f}s recortado ({wpm:.0f} ppm) -> {wav_duration(fit):.1f}s (x{tempo:.2f})")
        trimmed.unlink()
    return fit




def _olvidar(text: str, cache: Path) -> None:
    """Quita de la caché una escena mala (y sus derivados) para que se genere de nuevo."""
    for k in (_key(text, False), _key(text, False, ""), _key(text, True)):
        for f in cache.glob(f"{k}*"):
            f.unlink()


def _controlar(texts: list[str], cache: Path, solo: list[int] | None = None) -> list[int]:
    """Pasa voz_control por las escenas y olvida las malas. Devuelve sus índices. Sin las librerías del control, avisa y no comprueba."""
    if os.environ.get("VOZ_CONTROL") == "0":
        return []
    try:
        import faster_whisper  # noqa: F401
        import resemblyzer  # noqa: F401
        import voz_control
    except ImportError as e:
        print(f"AVISO: control de voz no disponible ({e})")
        return []
    idx = [i for i in (range(len(texts)) if solo is None else solo) if _en_cache(texts[i], cache)]
    malas = voz_control.revisar([_gemini_fit(_gemini_scene(texts[i], cache), texts[i]) for i in idx], [texts[i] for i in idx], GEMINI_STYLE)
    for k in malas:
        _olvidar(texts[idx[k]], cache)
    return [idx[k] for k in malas]


def pregenerate_gemini(texts: list[str], outdir: Path) -> tuple[int, int]:
    """Genera (y deja en caché) las escenas que falten. Devuelve (hechas hoy, total). Para sin error si se agota la cuota."""
    cache = _gemini_cache_dir(outdir)
    faltaban = [i for i, t in enumerate(texts) if not _en_cache(t, cache)]
    antes = len(texts) - len(faltaban)
    try:
        _gemini_bloques(texts, cache)
        for t in texts:
            _gemini_scene(t, cache)
    except GeminiQuota as e:
        print(f"Gemini: cuota diaria agotada ({e}); el resto, otro día")
    if faltaban:  # las malas se borran aquí, con días de margen: se generan otra vez en la próxima pasada
        malas = _controlar(texts, cache, faltaban)
        if malas:
            print(f"control de voz: escenas {[i + 1 for i in malas]} descartadas; se repetirán")
    ahora = sum(_en_cache(t, cache) for t in texts)
    print(f"voz en caché: {ahora} de {len(texts)} escenas")
    return ahora - antes, len(texts)


def _gemini(texts: list[str], outdir: Path) -> list[Path]:
    cache = _gemini_cache_dir(outdir)
    _gemini_bloques(texts, cache)
    for t in texts:
        _gemini_scene(t, cache)
    if os.environ.get("GEMINI_SOLO_CACHE") != "1":  # el reciclaje de Shorts usa voces de vídeos ya publicados
        malas = _controlar(texts, cache)
        for _ in range(2):
            if not malas:
                break
            print(f"control de voz: se repiten las escenas {[i + 1 for i in malas]}")
            for i in malas:
                _gemini_scene(texts[i], cache)
            malas = _controlar(texts, cache, malas)
        if malas:  # mejor retrasar el vídeo que publicarlo con la voz mal
            raise RuntimeError(f"control de voz: siguen mal las escenas {[i + 1 for i in malas]}")
    outs = []
    for i, t in enumerate(texts, 1):
        wav = outdir / f"voice_{i:02d}.wav"
        wav.write_bytes(_gemini_fit(_gemini_scene(t, cache), t).read_bytes())
        outs.append(wav)
    return outs


def _kokoro(texts: list[str], outdir: Path) -> list[Path]:
    import soundfile as sf
    from kokoro_onnx import Kokoro

    models = outdir.parent.parent / ".voices"
    models.mkdir(parents=True, exist_ok=True)
    for f in ("kokoro-v1.0.onnx", "voices-v1.0.bin"):
        if not (models / f).exists():
            urllib.request.urlretrieve(KOKORO_BASE + f, models / f)
    k = Kokoro(str(models / "kokoro-v1.0.onnx"), str(models / "voices-v1.0.bin"))
    outs = []
    for i, t in enumerate(texts, 1):
        samples, sr = k.create(t, voice=KOKORO_VOICE, speed=0.95, lang="es")
        wav = outdir / f"voice_{i:02d}.wav"
        sf.write(wav, samples, sr)
        outs.append(wav)
    return outs


def _piper(texts: list[str], outdir: Path) -> list[Path]:
    models = outdir.parent.parent / ".voices"
    models.mkdir(parents=True, exist_ok=True)
    if not (models / f"{PIPER_VOICE}.onnx").exists():
        subprocess.run([sys.executable, "-m", "piper.download_voices", "--data-dir", str(models), PIPER_VOICE], check=True)
    outs = []
    for i, t in enumerate(texts, 1):
        wav = outdir / f"voice_{i:02d}.wav"
        subprocess.run([sys.executable, "-m", "piper", "-m", PIPER_VOICE, "--data-dir", str(models), "-f", str(wav)],
                       input=t.encode("utf-8"), check=True)
        outs.append(wav)
    return outs


# Decisión de Alejandro (2026-12-11): ningún vídeo sale con otra voz que Gemini Iapetus. Si Gemini falla, la producción
# FALLA y la cola (cola.yml, dos pasadas al día) reintenta; si se pasa la fecha, el vídeo se retrasa al siguiente hueco.
# Los motores antiguos solo se usan si se pide expresamente (demos): TTS_ALLOW_FALLBACK=1.
_ALL = ((f"Gemini {GEMINI_VOICE}", _gemini), ("edge-tts Álvaro", _edge), ("Kokoro Alex", _kokoro), ("Piper davefx", _piper))
ENGINES = _ALL if os.environ.get("TTS_ALLOW_FALLBACK") == "1" else _ALL[:1]


def synth_all(texts: list[str], outdir: Path) -> tuple[list[Path], str]:
    """Devuelve los WAV de cada escena y el nombre del motor usado."""
    outdir.mkdir(parents=True, exist_ok=True)
    skip = [s for s in os.environ.get("TTS_SKIP", "").lower().split(",") if s]
    for name, fn in ENGINES:
        if any(s in name.lower() for s in skip):
            print(f"Voz {name} omitida (TTS_SKIP)")
            continue
        try:
            wavs = fn(texts, outdir)
            print(f"Voz: {name}")
            return wavs, name
        except Exception as e:  # noqa: BLE001
            print(f"AVISO: la voz {name} ha fallado ({e!r}); se prueba la siguiente.")
            for f in outdir.glob("voice_*"):
                f.unlink()
    raise RuntimeError("No ha funcionado ningún motor de voz.")
