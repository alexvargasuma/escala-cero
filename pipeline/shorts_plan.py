"""Planificador de Shorts de reciclaje: corta el vídeo largo (voz e imágenes ya generadas, 0 cuota) en ventanas
de escenas consecutivas de 18-52 s, con el mejor gancho como título y como rótulo en el primer segundo."""
import re
from pathlib import Path

import hookscore_es

MIN_S, TARGET_S, MAX_S = 13.0, 20.0, 50.0
MAX_AUTO = 8
TAGS = ["shorts", "historia", "desastres", "documental animado", "curiosidades", "historia real"]
FONT = Path(__file__).resolve().parent.parent / "assets" / "fonts" / "Oswald.ttf"


def _frases(txt):
    return [f.strip() for f in re.split(r"(?<=[.!?…])\s+", txt) if len(f.split()) >= 4]


def mejor_gancho(narraciones):
    """Frase con más puntuación de gancho (hookscore_es) entre las narraciones de la ventana."""
    mejor, mejor_v = None, -1
    for t in narraciones:
        for f in _frases(t):
            v = hookscore_es.score(f)[1] + (6 if f.rstrip().endswith("?") else 0)
            if v > mejor_v:
                mejor, mejor_v = f, v
    return mejor or narraciones[0], mejor_v


def titulo_de(gancho, limite=88):
    t = re.sub(r"\s+", " ", gancho).strip().rstrip(".")
    if len(t) > limite:
        t = t[:limite].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    return f"{t} #Shorts"


def ventanas(durs, usadas):
    """Ventanas (a, b) 1-based de escenas consecutivas no usadas. durs[i] = duración de la escena i+1."""
    out, i, n = [], 0, len(durs)
    while i < n:
        if (i + 1) in usadas:
            i += 1
            continue
        j, tot = i, 0.0
        while j < n and (j + 1) not in usadas and tot < TARGET_S and tot + durs[j] <= MAX_S:
            tot += durs[j]
            j += 1
        if j == i:  # una sola escena larga que ya pasa del máximo
            i += 1
            continue
        if tot >= MIN_S:
            out.append((i + 1, j))
        elif out and out[-1][1] == i and sum(durs[out[-1][0] - 1:j]) <= MAX_S:
            out[-1] = (out[-1][0], j)  # el resto corto se une a la ventana anterior
        i = j
    return out[:MAX_AUTO]


def plan(narraciones, durs, manuales):
    usadas = {k for sh in manuales for k in range(sh["scenes"][0], sh["scenes"][1] + 1)}
    res = []
    for a, b in ventanas(durs, usadas):
        textos = [re.sub(r"[^.!?…]*próximo vídeo[^.!?…]*[.!?…]*", "", t) for t in narraciones[a - 1:b]]  # el avance del siguiente vídeo no es un gancho
        if b == len(narraciones) and a == b:  # la despedida sola no es un Short
            continue
        g, v = mejor_gancho(textos)
        res.append({"scenes": [a, b], "title": titulo_de(g), "gancho": g, "score": v,
                    "description": f"{g}\n\nUn desastre real, contado en menos de un minuto."})
    return res


def envolver(txt, ancho=20):
    lineas, cur = [], ""
    for w in txt.split():
        if len(cur) + len(w) + 1 > ancho and cur:
            lineas.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        lineas.append(cur)
    return "\n".join(lineas[:4])
