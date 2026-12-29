"""Voz de varias escenas en una sola llamada a Gemini, cortada después escena a escena.

La cuota diaria gratuita de Gemini TTS cuenta LLAMADAS (unas 10-15 al día), no palabras. Con una llamada por escena, un vídeo de
23 escenas ocupa dos días y no caben 4 vídeos por semana. Agrupando 3 escenas por llamada bastan unas 8.

El corte se hace alineando la transcripción (faster-whisper, con tiempos por palabra) con el guion y buscando el silencio que hay
entre la última palabra de una escena y la primera de la siguiente. Si algo no cuadra se lanza CorteDudoso y tts.py genera esas
escenas una a una, como siempre: nunca se guarda un trozo dudoso.

    python pipeline/voz_bloques.py videos/<id>/video.json   # prueba el corte uniendo voces en caché (no gasta cuota)
"""
import difflib
import sys
import wave
from pathlib import Path

import numpy as np

import pronunciacion
import voz_limpia

ESCENAS = 3         # escenas por llamada
PALABRAS = 135      # máximo de palabras por llamada
SILENCIO_MIN = 0.15  # segundos de silencio exigidos en el corte


class CorteDudoso(RuntimeError):
    pass


def disponible() -> bool:
    try:
        import faster_whisper  # noqa: F401
        return True
    except ImportError:
        return False


def grupos(textos: list[str], falta: list[bool]) -> list[list[int]]:
    """Índices de escenas seguidas que faltan, en grupos de hasta ESCENAS escenas y PALABRAS palabras."""
    out, act = [], []
    for i, t in enumerate(textos):
        if act and (not falta[i] or len(act) == ESCENAS or sum(len(textos[k].split()) for k in act) + len(t.split()) > PALABRAS):
            out.append(act)
            act = []
        if falta[i]:
            act.append(i)
    return out + ([act] if act else [])


def _fichas(texto: str) -> list[str]:
    return [n for n in (voz_limpia._norm(p) for p in pronunciacion.hablado(texto).split()) if n]


def silencio(x: np.ndarray, sr: int, desde: float, hasta: float) -> tuple[float, float]:
    """Silencio más largo (inicio, fin) entre dos instantes; (desde, desde) si no hay."""
    paso = int(sr * 0.01)
    a, b = max(0, int(desde * 100)), min(len(x) // paso, int(hasta * 100) + 1)
    umbral = max(120.0, 0.04 * float(np.abs(x.astype(np.int32)).max()))
    mejor, ini = (a, a), None
    for i in range(a, b + 1):
        callado = i < b and np.sqrt(np.mean(x[i * paso:(i + 1) * paso].astype(np.float64) ** 2)) < umbral
        if callado and ini is None:
            ini = i
        elif not callado and ini is not None:
            if i - ini > mejor[1] - mejor[0]:
                mejor = (ini, i)
            ini = None
    return mejor[0] / 100, mejor[1] / 100


def cortes(x: np.ndarray, sr: int, palabras: list[tuple[str, float, float]], textos: list[str]) -> list[float]:
    """Instantes (s) en que se separan las escenas. Lanza CorteDudoso si la voz no se corresponde con el guion."""
    guion = [(f, k) for k, t in enumerate(textos) for f in _fichas(t)]
    oido = [(f, a, b) for p, a, b in palabras for f in _fichas(p)]
    pares = [(m.a + i, m.b + i) for m in difflib.SequenceMatcher(None, [g[0] for g in guion], [o[0] for o in oido], autojunk=False).get_matching_blocks()
             for i in range(m.size)]
    por_escena, base = [], 0
    for k in range(len(textos)):
        n = sum(1 for g in guion if g[1] == k)
        mios = [(g - base, o) for g, o in pares if guion[g][1] == k]
        if len(mios) < 0.7 * n:
            raise CorteDudoso(f"escena {k + 1} del bloque: solo se reconocen {len(mios)} de {n} palabras")
        # Una frase leída dos veces casa una sola vez: se nota en que entre la primera y la última palabra se oyen muchas más
        if (mios[-1][1] - mios[0][1] + 1) > 1.25 * (mios[-1][0] - mios[0][0] + 1) + 3:
            raise CorteDudoso(f"escena {k + 1} del bloque: se oyen palabras de más (¿frase repetida?)")
        por_escena.append((n, mios))
        base += n
    n, mios = por_escena[-1]
    if (len(oido) - 1 - mios[-1][1]) - (n - 1 - mios[-1][0]) > 2:  # andes-1972, escena 6: Gemini la leyó dos veces y se coló en el último trozo
        raise CorteDudoso("sobran palabras al final del bloque: " + " ".join(o[0] for o in oido[mios[-1][1] + 1:])[:120])
    out = []
    for k in range(len(textos) - 1):
        n, mios = por_escena[k]
        (gi, oi), (gs, os_) = mios[-1], por_escena[k + 1][1][0]
        if n - 1 - gi > 3 or gs > 3:
            raise CorteDudoso(f"no se reconoce la frontera entre las escenas {k + 1} y {k + 2} del bloque")
        if os_ - oi - 1 > (n - 1 - gi) + gs + 2:  # palabras de más en medio (p. ej. la instrucción de estilo leída otra vez)
            raise CorteDudoso(f"hay palabras de más entre las escenas {k + 1} y {k + 2} del bloque")
        a, b = silencio(x, sr, oido[oi][2] - 0.25, oido[os_][1] + 0.25)
        if b - a < SILENCIO_MIN:
            raise CorteDudoso(f"no hay silencio entre las escenas {k + 1} y {k + 2} del bloque")
        out.append(max(a + (b - a) / 2, b - 0.12))
    return out


def separar(wav: Path, textos: list[str], destinos: list[Path]) -> None:
    """Corta `wav` en una pista por escena. O salen todas bien o no se guarda ninguna."""
    with wave.open(str(wav), "rb") as w:
        sr, x = w.getframerate(), np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    t = [0.0, *cortes(x, sr, voz_limpia._palabras(wav), textos), len(x) / sr]
    for txt, a, b in zip(textos, t, t[1:]):
        ppm = len(pronunciacion.hablado(txt).split()) / ((b - a) / 60)
        if not 70 <= ppm <= 260:
            raise CorteDudoso(f"trozo de {b - a:.1f} s para {len(txt.split())} palabras ({ppm:.0f} ppm)")
    for dst, a, b in zip(destinos, t, t[1:]):
        tmp = dst.with_suffix(".tmp")
        with wave.open(str(tmp), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes(x[int(a * sr):int(b * sr)].tobytes())
        tmp.rename(dst)


if __name__ == "__main__":
    import json
    import os
    import tempfile
    os.environ["GEMINI_SOLO_CACHE"] = "1"
    import tts
    v = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    textos = [s["narration"] for s in v["scenes"]]
    cache, tmp, mal = tts._gemini_cache_dir(Path.cwd() / "build" / v["id"]), Path(tempfile.mkdtemp()), 0
    pistas = []
    for t in textos:
        with wave.open(str(tts._gemini_fit(tts._gemini_scene(t, cache), t)), "rb") as w:
            sr = w.getframerate()
            pistas.append(np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16))
    for g in grupos(textos, [True] * len(textos)):
        x, reales = np.zeros(0, np.int16), []
        for k in g:
            if len(x):
                hueco = np.zeros(int(0.3 * sr), np.int16)
                reales.append((len(x) / sr, (len(x) + len(hueco)) / sr))
                x = np.concatenate([x, hueco])
            x = np.concatenate([x, pistas[k]])
        f = tmp / "bloque.wav"
        with wave.open(str(f), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes(x.tobytes())
        try:
            c = cortes(x, sr, voz_limpia._palabras(f), [textos[k] for k in g])
            ok = all(a - 0.25 <= p <= b + 0.25 for p, (a, b) in zip(c, reales))
            print(f"escenas {[k + 1 for k in g]}: cortes {[round(p, 2) for p in c]}, uniones reales {[(round(a, 2), round(b, 2)) for a, b in reales]} -> {'bien' if ok else 'MAL'}")
            mal += not ok
        except CorteDudoso as e:
            print(f"escenas {[k + 1 for k in g]}: dudoso, se generarían una a una ({e})")
    print(f"cortes mal colocados: {mal}")
    sys.exit(1 if mal else 0)
