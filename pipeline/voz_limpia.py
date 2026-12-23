"""Quita de la voz de Gemini la instrucción de estilo cuando el modelo la lee en voz alta.

Con GEMINI_TTS_STYLE («Con tensión contenida:») Gemini a menudo pronuncia la instrucción antes del texto (tsunami-indico-2004,
23-dic: se oía «contención contenida» al empezar cada escena). Se transcribe el principio con faster-whisper, y si suena la
instrucción se corta en el silencio que la separa del texto. Si tras cortar sigue sonando, se lanza un error: es mejor retrasar
el vídeo que publicarlo así.

    python pipeline/voz_limpia.py videos/<id>/video.json   # comprueba las voces en caché (no gasta cuota)
"""
import difflib
import re
import subprocess
import sys
import unicodedata
import wave
from pathlib import Path

import numpy as np

UMBRAL = 0.72
_modelo = None


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFD", t.lower())
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in t if unicodedata.category(c) != "Mn"))


def _palabras(wav: Path, hasta: float | None = None) -> list[tuple[str, float, float]]:
    global _modelo
    if _modelo is None:
        from faster_whisper import WhisperModel
        _modelo = WhisperModel("small", device="cpu", compute_type="int8")
    crudo = subprocess.run(["ffmpeg", "-loglevel", "error", *(["-t", str(hasta)] if hasta else []), "-i", str(wav), "-ar", "16000", "-ac", "1",
                            "-f", "f32le", "-"], check=True, capture_output=True).stdout
    segs, _ = _modelo.transcribe(np.frombuffer(crudo, dtype=np.float32), language="es", word_timestamps=True, condition_on_previous_text=False)
    return [(w.word.strip(), w.start, w.end) for s in segs for w in (s.words or [])]


def fin_instruccion(palabras: list[str], estilo: str) -> int:
    """Cuántas palabras iniciales son la instrucción leída en alto (0 si no suena)."""
    objetivo, mejor, n = _norm(estilo), 0.0, 0
    for k in range(1, min(len(palabras), len(estilo.split()) + 3) + 1):
        r = difflib.SequenceMatcher(None, objetivo, _norm("".join(palabras[:k]))).ratio()
        if r > mejor:
            mejor, n = r, k
    return n if mejor >= UMBRAL else 0


def punto_corte(x: np.ndarray, sr: int, desde: float, hasta: float) -> float:
    """Final (menos 60 ms) del silencio más largo entre dos instantes; sin silencio claro, el punto de menos volumen."""
    paso = int(sr * 0.01)
    a, b = max(0, int(desde * 100)), min(len(x) // paso, int(hasta * 100) + 1)
    rms = np.array([np.sqrt(np.mean(x[i * paso:(i + 1) * paso].astype(np.float64) ** 2)) for i in range(a, b)])
    if not len(rms):
        return desde
    callado = rms < max(120.0, 0.04 * float(np.abs(x).max()))
    mejor, ini = (0, 0), None
    for i, c in enumerate([*callado, False]):
        if c and ini is None:
            ini = i
        elif not c and ini is not None:
            if i - ini > mejor[1] - mejor[0]:
                mejor = (ini, i)
            ini = None
    if mejor[1] - mejor[0] >= 5:
        return max((a + mejor[0]) / 100, (a + mejor[1]) / 100 - 0.06)
    return (a + int(rms.argmin())) / 100


def _detecta(wav: Path, estilo: str) -> tuple[list, int]:
    """Whisper a veces se salta la instrucción en trozos largos (escena 13 del tsunami): se prueba también con trozos cortos."""
    for hasta in (12, 5, 3):
        pal = _palabras(wav, hasta)
        n = fin_instruccion([p[0] for p in pal], estilo)
        if n:
            return pal, n
    return pal, 0


def limpiar(wav: Path, estilo: str) -> Path:
    """Devuelve el WAV sin la instrucción (en caché como <nombre>.limpia2.wav)."""
    out = wav.with_suffix(".limpia2.wav")
    if out.exists() and out.stat().st_size > 4000:
        return out
    with wave.open(str(wav), "rb") as w:
        sr, x = w.getframerate(), np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    pal, n = _detecta(wav, estilo)
    corte = 0.0
    if n:
        sig = pal[n][1] if n < len(pal) else pal[n - 1][2] + 0.6
        corte = punto_corte(x, sr, pal[n - 1][2] - 0.25, sig + 0.35)
    tmp = wav.with_suffix(".tmp.wav")
    with wave.open(str(tmp), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(x[int(corte * sr):].tobytes())
    if n:
        if _detecta(tmp, estilo)[1]:
            tmp.unlink()
            raise RuntimeError(f"la voz sigue leyendo la instrucción de estilo ({wav.name})")
        print(f"  voz: quitada la instrucción leída en alto «{' '.join(p[0] for p in pal[:n])}» ({corte:.2f}s)")
    else:
        print(f"  voz: sin instrucción audible; al principio se oye: {' '.join(p[0] for p in pal)}")
    tmp.rename(out)
    return out


if __name__ == "__main__":
    import json
    import os
    os.environ["GEMINI_SOLO_CACHE"] = "1"
    import tts
    v = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    cache, malas = tts._gemini_cache_dir(Path.cwd() / "build" / v["id"]), 0
    for i, s in enumerate(v["scenes"], 1):
        wav = tts._gemini_fit(tts._gemini_scene(s["narration"], cache), s["narration"])
        oido = " ".join(p[0] for p in _palabras(wav))
        r = difflib.SequenceMatcher(None, _norm(tts.pronunciacion.hablado(s["narration"])), _norm(oido), autojunk=False).ratio()
        inicio = " ".join(p[0] for p in _palabras(wav, 3))
        malas += r < 0.8 or bool(_detecta(wav, tts.GEMINI_STYLE)[1])
        print(f"{i:02d} [{r:.2f}] {tts.wav_duration(wav):.1f}s\n   guion: {s['narration']}\n   se oye: {oido}\n   primeros 3 s: {inicio}")
    print(f"escenas dudosas: {malas}")
