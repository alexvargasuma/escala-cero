"""Control de calidad de la voz, escena a escena, ANTES de montar el vídeo. No gasta cuota.

Nació el 29-dic-2026: andes-1972 y ano-536 se subieron con una frase leída dos veces, con bloques en los que Gemini cambió de timbre
y con la instrucción de estilo leída en alto. La revisión final lo vio, pero era informativa. Esto sí bloquea.

Comprueba en cada escena:
  1. texto: que se oiga el guion entero y nada más (ni repeticiones ni la instrucción);
  2. identidad: que la voz se parezca a la de referencia (tsunami-indico-2004, la que aprobó Alejandro).

    python pipeline/voz_control.py videos/<id>/video.json [--medir] [--borrar]
        --medir   solo imprime las medidas       --borrar   quita de la caché las escenas malas, para que se generen de nuevo
"""
import difflib
import json
import os
import sys
from pathlib import Path

import numpy as np

import voz_limpia

REFERENCIA = Path(__file__).with_name("voz_referencia.json")
PARECIDO_MIN = float(os.environ.get("VOZ_PARECIDO_MIN", "0.87"))  # medido el 29-dic en 5 vídeos: siempre entre 0,905 y 0,967
_enc = None


def huella(wav: Path) -> np.ndarray:
    """Vector que identifica al hablante (resemblyzer, 256 valores)."""
    global _enc
    os.environ.setdefault("TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD", "1")  # los pesos vienen dentro del paquete de PyPI, en formato antiguo de torch
    from resemblyzer import VoiceEncoder, preprocess_wav
    if _enc is None:
        _enc = VoiceEncoder("cpu", verbose=False)
    return _enc.embed_utterance(preprocess_wav(wav))


def tono(wav: Path) -> float:
    """Tono mediano de la voz (Hz) por autocorrelación."""
    import subprocess
    x = np.frombuffer(subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(wav), "-ar", "16000", "-ac", "1", "-f", "f32le", "-"],
                                     check=True, capture_output=True).stdout, dtype=np.float32)
    f0 = []
    for i in range(0, len(x) - 640, 320):
        v = x[i:i + 640] - x[i:i + 640].mean()
        e = float(v @ v)
        if e < 640 * 0.02 ** 2:
            continue
        c = np.correlate(v, v, "full")[639:]
        k = 53 + int(c[53:229].argmax())  # 70-300 Hz
        if c[k] > 0.45 * e:
            f0.append(16000 / k)
    return float(np.median(f0)) if f0 else 0.0


def texto(wav: Path, narracion: str, estilo: str) -> list[str]:
    """Problemas de texto de una escena (lista vacía = bien)."""
    import voz_bloques
    guion = voz_bloques._fichas(narracion)
    oido = [f for p in voz_limpia._palabras(wav) for f in voz_bloques._fichas(p[0])]
    pares = [(m.a + i, m.b + i) for m in difflib.SequenceMatcher(None, guion, oido, autojunk=False).get_matching_blocks() for i in range(m.size)]
    mal = []
    r = difflib.SequenceMatcher(None, "".join(guion), "".join(oido), autojunk=False).ratio()
    if r < 0.85 or not pares:
        mal.append(f"no se oye el guion (parecido {r:.2f}): {' '.join(oido)[:160]}")
    if len(oido) > 1.2 * len(guion) + 3:
        mal.append(f"palabras de más ({len(oido)} oídas, {len(guion)} en el guion): {' '.join(oido)[-160:]}")
    if pares and pares[0][1] - pares[0][0] > 1:
        mal.append(f"sobra al principio: {' '.join(oido[:pares[0][1]])}")
    if pares and (len(oido) - 1 - pares[-1][1]) - (len(guion) - 1 - pares[-1][0]) > 1:
        mal.append(f"sobra al final: {' '.join(oido[pares[-1][1] + 1:])}")
    if voz_limpia._detecta(wav, estilo)[1]:
        mal.append("se oye la instrucción de estilo")
    return mal


def reparar(wav: Path, narracion: str) -> bool:
    """Si el guion se oye entero pero hay algo de más antes o después (instrucción leída, frase repetida), deja solo el guion.
    Corta en los silencios. Devuelve True si ha cambiado el archivo. No gasta cuota."""
    import wave
    import voz_bloques
    guion = voz_bloques._fichas(narracion)
    oido = [(f, a, b) for p, a, b in voz_limpia._palabras(wav) for f in voz_bloques._fichas(p)]
    n, mejor = len(guion), (0.0, 0, 0)
    for i in range(len(oido)):
        for j in range(i + max(1, int(0.85 * n)), min(len(oido), i + int(1.2 * n) + 1) + 1):
            r = difflib.SequenceMatcher(None, "".join(guion), "".join(o[0] for o in oido[i:j]), autojunk=False).ratio()
            if r > mejor[0] + 1e-9:
                mejor = (r, i, j)
    r, i, j = mejor
    if r < 0.85 or (i == 0 and j == len(oido)):
        return False
    with wave.open(str(wav), "rb") as w:
        sr, x = w.getframerate(), np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    ini, fin = 0.0, len(x) / sr
    if i:
        a, b = voz_bloques.silencio(x, sr, oido[i - 1][2] - 0.25, oido[i][1] + 0.25)
        if b - a < 0.1:
            return False
        ini = max(a, b - 0.06)
    if j < len(oido):
        a, b = voz_bloques.silencio(x, sr, oido[j - 1][2] - 0.25, oido[j][1] + 0.25)
        if b - a < 0.1:
            return False
        fin = min(b, a + 0.15)
    tmp = wav.with_suffix(".tmp")
    with wave.open(str(tmp), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(x[int(ini * sr):int(fin * sr)].tobytes())
    tmp.rename(wav)
    print(f"[control voz] recortado {wav.name}: queda de {ini:.2f} a {fin:.2f} s de {len(x) / sr:.2f}")
    return True


def revisar(wavs: list[Path], textos: list[str], estilo: str, medir: bool = False) -> dict[int, list[str]]:
    """{índice de escena: problemas}. Con `medir` imprime además las medidas de todas."""
    malas = {}
    ref = np.array(json.loads(REFERENCIA.read_text())["huella"]) if REFERENCIA.exists() else None
    for i, (w, t) in enumerate(zip(wavs, textos)):
        mal = texto(w, t, estilo)
        if mal and reparar(w, t):
            mal = texto(w, t, estilo)
        s = float(huella(w) @ ref) if ref is not None else 1.0
        if s < PARECIDO_MIN:
            mal.append(f"no suena a la voz de siempre (parecido {s:.2f}, mínimo {PARECIDO_MIN})")
        if medir or mal:
            print(f"[control voz] escena {i + 1:02d} parecido {s:.3f} tono {tono(w):.0f} Hz {'MAL: ' + ' | '.join(mal) if mal else 'bien'}")
        if mal:
            malas[i] = mal
    return malas


if __name__ == "__main__":
    os.environ["GEMINI_SOLO_CACHE"] = "1"
    import tts
    v = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    cache = tts._gemini_cache_dir(Path.cwd() / "build" / v["id"])
    textos = [s["narration"] for s in v["scenes"] if tts._en_cache(s["narration"], cache)]
    wavs = [tts._gemini_fit(tts._gemini_scene(t, cache), t) for t in textos]
    if "--referencia" in sys.argv:  # calcula la huella de referencia con este vídeo
        h = np.mean([huella(w) for w in wavs], axis=0)
        print("HUELLA " + json.dumps({"video": v["id"], "huella": [round(float(x), 5) for x in h / np.linalg.norm(h)]}))
        sys.exit(0)
    print(f"escenas en caché: {len(textos)} de {len(v['scenes'])}")
    malas = revisar(wavs, textos, tts.GEMINI_STYLE, medir=True)
    print(f"escenas malas: {len(malas)}")
