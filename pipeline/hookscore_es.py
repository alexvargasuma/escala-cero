#!/usr/bin/env python3
"""hookscore_es.py - versión en español de hookscore.py (skill yt-script).

Misma fórmula (cinco propiedades 0-100; veredicto = 60 % la media + 40 % la más débil), pero con
listas de palabras en español. El original solo reconoce inglés ("you", "why", "die"...), por eso
cualquier gancho en español sacaba 30-40 aunque fuera bueno.

    python3 pipeline/hookscore_es.py ganchos.txt
    python3 pipeline/hookscore_es.py --hook "una frase"
    python3 pipeline/hookscore_es.py --json ganchos.txt
"""
import json, os, re, sys

FILLER = {"básicamente", "realmente", "literalmente", "simplemente", "muy", "pues", "tipo", "hola",
          "bienvenidos", "hoy", "vídeo", "video", "suscríbete", "canal", "bueno"}
VAGUE = {"increíble", "impresionante", "brutal", "loco", "locura", "enorme", "masivo", "secreto",
         "poderoso", "mejor", "épico", "alucinante", "flipante", "tremendo", "revolucionario"}
UNITS = r"(%|km|m|metros|kilómetros|segundos?|minutos?|horas?|días?|semanas?|meses|mes|años?|toneladas|personas|muertos)"
CONCRETE = re.compile(r"\b\d[\d.,:]*\s?" + UNITS + r"?\b", re.I)
YOU = re.compile(r"\b(tú|tu|tus|te|ti|contigo|usted|imagínate|imagina)\b", re.I)
STAKE = re.compile(r"\b(muer\w*|mur\w*|mat\w*|morir|perd\w*|sobreviv\w*|peligro|desaparec\w*|antes|nunca|jamás|"
                   r"error|fallo|cost\w*|riesgo|borr\w*|arras\w*|huy\w*)\b", re.I)
CURIOSITY = re.compile(r"\b(por qué|cómo|qué|quién|cuál|hasta|antes|pero|nadie|casi|excepto|razón|sin embargo|solo)\b", re.I)


def words(t):
    return re.findall(r"[\wáéíóúñü'%$.]+", t.lower())


def specificity(t):
    w = words(t)
    if not w:
        return 0
    nums = len(CONCRETE.findall(t))
    vague = sum(1 for x in w if x in VAGUE)
    filler = sum(1 for x in w if x in FILLER)
    s = 34 + nums * 22 - vague * 16 - filler * 5
    toks = t.replace("¿", " ").replace("¡", " ").split()
    s += min(18, 6 * sum(1 for x in toks[1:] if x[:1].isupper()))  # nombres propios
    return max(0, min(100, s))


def address(t):
    n = len(YOU.findall(t))
    first = 30 if YOU.search(" ".join(t.split()[:6])) else 0
    return max(0, min(100, 26 + n * 20 + first))


def stakes(t):
    n = len(STAKE.findall(t))
    return max(0, min(100, 22 + n * 26 + (14 if CONCRETE.search(t) else 0)))


def curiosity(t):
    n = len(CURIOSITY.findall(t))
    q = 18 if t.strip().endswith("?") else 0
    closed = -18 if re.search(r"\b(porque|así que|lo que significa)\b", t, re.I) else 0
    return max(0, min(100, 24 + n * 17 + q + closed))


def brevity(t):
    n = len(words(t))
    if n == 0:
        return 0
    if 9 <= n <= 24:
        return 100
    if n < 9:
        return max(30, 100 - (9 - n) * 11)
    return max(10, 100 - (n - 24) * 7)


PROPS = [("CONCRECIÓN", specificity), ("A TI", address), ("LO QUE ESTÁ EN JUEGO", stakes),
         ("CURIOSIDAD", curiosity), ("BREVEDAD", brevity)]


def score(t):
    parts = {n: fn(t) for n, fn in PROPS}
    vals = list(parts.values())
    return parts, round(0.6 * (sum(vals) / len(vals)) + 0.4 * min(vals))


def band(v):
    return "FUERTE" if v >= 72 else "VÁLIDO" if v >= 55 else "FLOJO"


def main():
    a = sys.argv[1:]
    as_json = "--json" in a
    a = [x for x in a if x != "--json"]
    if "--hook" in a:
        lines = [a[a.index("--hook") + 1]]
    elif a and os.path.exists(a[0]):
        lines = [l for l in open(a[0], encoding="utf-8").read().splitlines() if l.strip()]
    else:
        print(__doc__)
        sys.exit(1)
    out = []
    for t in lines:
        parts, v = score(t)
        out.append({"hook": t.strip(), "properties": parts, "verdict": v, "band": band(v)})
    out.sort(key=lambda r: -r["verdict"])
    if as_json:
        print(json.dumps(out, indent=1, ensure_ascii=False))
        return
    for r in out:
        print(f"\n  {r['hook']}")
        for k, v in r["properties"].items():
            print(f"    {k:<22} {v:3d}  {'#' * (v // 5)}")
        print(f"    {'VEREDICTO':<22} {r['verdict']:3d}  {r['band']}")


if __name__ == "__main__":
    main()
