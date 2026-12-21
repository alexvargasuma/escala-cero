#!/usr/bin/env python3
"""Revisión de claridad de un guion (paso previo a producir).

Detecta lo que hace que una narración "no se entienda" al oírla una sola vez:
  - frases largas o escenas demasiado cargadas de datos;
  - frases telegráficas seguidas («Magnitud 9,1. Minuto a minuto.»);
  - cifras sin unidad o sin explicar qué significan;
  - términos técnicos que aparecen sin explicación;
  - nombres propios que salen por primera vez sin decir quiénes/dónde son;
  - escenas que empiezan con «Pero/Y/Entonces» sin un sujeto claro o que saltan de lugar/tiempo sin avisar.

Es heurístico: avisa, no corrige. La reescritura la hace el guionista (Opus) siguiendo docs/claridad.md.

    python3 pipeline/claridad.py videos/<id>/video.json [--estricto]

Con --estricto devuelve código 1 si hay AVISOS GRAVES (los de nivel «error»).
"""
import json
import re
import sys
from pathlib import Path

MAX_PALABRAS_FRASE = 24       # aviso
MAX_PALABRAS_FRASE_ERR = 34   # error
MAX_PALABRAS_ESCENA = 45      # aviso (≈18 s a 150 ppm)
MAX_CIFRAS_ESCENA = 3
TERMINOS = {
    "magnitud": "explicar qué mide («la escala que mide la energía de un terremoto»)",
    "epicentro": "decir dónde está",
    "placas": "decir qué son («grandes bloques de la corteza»)",
    "falla": "explicar («una grieta enorme en la corteza»)",
    "tsunami": "definir la primera vez («una ola gigante provocada por un terremoto submarino»)",
    "lahar": "definir («un río de barro y hielo»)",
    "caldera": "definir",
    "magma": "definir",
    "piroclástico": "definir («una nube de gas y ceniza ardiendo»)",
    "fiordo": "definir («un brazo de mar encajado entre montañas»)",
    "glaciar": "explicar si es clave",
    "remaches": "decir qué son («los tornillos de metal que sujetan las planchas»)",
    "melaza": "decir qué es la primera vez («un jarabe espeso»)",
    "ola de calor": "",
}
SIN_SUJETO = re.compile(r"^(pero|y|entonces|mientras|además|así|luego|después)\b", re.I)
SALTO = re.compile(r"^(dos|tres|cuatro|cinco|seis|siete|unas?|unos?|\d+)\s+(horas?|minutos?|días|semanas|años|meses)\s+(después|más tarde|antes)", re.I)
NOMBRE = re.compile(r"(?<![.¿¡:]\s)(?<!^)\b([A-ZÁÉÍÓÚÑ][a-záéíóúñü]{3,}(?:\s+[A-ZÁÉÍÓÚÑ][a-záéíóúñü]+)*)")
COMUNES = {"Pero", "Entonces", "Mientras", "Además", "Desde", "Esta", "Este", "Unas", "Unos", "Cuando", "Después", "Hoy", "Nadie", "Mucha"}
CIFRA = re.compile(r"\d[\d.,:]*")
UNIDAD = re.compile(r"\d[\d.,:]*\s*(%|km|kilómetros|metros|m\b|segundos?|minutos?|horas?|días?|semanas?|meses|años?|toneladas|personas|muertos|grados|litros|millones|mil|pasajeros|barcos|casas|kilos?|de la mañana|de la tarde)", re.I)


def frases(texto: str) -> list[str]:
    return [f.strip() for f in re.split(r"(?<=[.!?…])\s+", texto) if f.strip()]


def revisar(meta: dict) -> list[tuple[str, int, str]]:
    """Devuelve [(nivel, nº de escena (1..n), mensaje)]. nivel: error | aviso | idea."""
    out = []
    vistos_terminos, vistos_nombres = set(), set()
    escenas = meta["scenes"]
    for n, s in enumerate(escenas, 1):
        t = s["narration"]
        fr = frases(t)
        palabras = len(t.split())
        if palabras > MAX_PALABRAS_ESCENA:
            out.append(("aviso", n, f"escena de {palabras} palabras: demasiada información de golpe (máx. {MAX_PALABRAS_ESCENA})"))
        for f in fr:
            w = len(f.split())
            if w > MAX_PALABRAS_FRASE_ERR:
                out.append(("error", n, f"frase de {w} palabras, imposible de seguir al oído: «{f[:60]}…»"))
            elif w > MAX_PALABRAS_FRASE:
                out.append(("aviso", n, f"frase larga ({w} palabras): «{f[:60]}…»"))
        cortas = [f for f in fr if len(f.split()) <= 3]
        if len(cortas) >= 2:
            out.append(("aviso", n, f"frases telegráficas ({len(cortas)}): «{' | '.join(cortas)}». Unirlas en una frase hablada"))
        cifras = CIFRA.findall(t)
        if len(cifras) > MAX_CIFRAS_ESCENA:
            out.append(("aviso", n, f"{len(cifras)} cifras en una escena: dejar las que cuentan la historia, el resto fuera o repartidas"))
        for m in CIFRA.finditer(t):
            ctx = t[m.start():m.start() + 40]
            if not UNIDAD.match(ctx) and not re.match(r"(de |del )?(19|20)\d\d|\d{1,2}\s+de\s+\w+|\d{1,2}:\d\d", ctx):
                out.append(("aviso", n, f"cifra sin unidad ni referencia: «{ctx.strip()}…» (¿qué mide? ¿es mucho o poco?)"))
        low = t.lower()
        for term, ayuda in TERMINOS.items():
            if term in low and term not in vistos_terminos:
                vistos_terminos.add(term)
                if ayuda:
                    out.append(("idea", n, f"primer uso de «{term}»: {ayuda}"))
        if n > 1 and SIN_SUJETO.match(t):
            out.append(("idea", n, "empieza con conector («Pero/Y/Entonces…») sin sujeto: ¿se entiende de qué se habla sin ver la escena anterior?"))
        if n > 1 and SALTO.match(t):
            out.append(("idea", n, "salto temporal al inicio: decir también DÓNDE y respecto a qué hecho («dos horas después del terremoto…»)"))
        nuevos = []
        for m in NOMBRE.finditer(t):
            nom = m.group(1)
            if nom.split()[0] in COMUNES:
                continue
            if nom not in vistos_nombres:
                vistos_nombres.add(nom)
                nuevos.append(nom)
        if len(nuevos) >= 3:
            out.append(("aviso", n, f"{len(nuevos)} nombres propios nuevos ({', '.join(nuevos)}): el oyente no retiene más de 2 por escena"))
        elif nuevos and n > 2:
            out.append(("idea", n, f"nombre nuevo sin presentar: {', '.join(nuevos)} (¿queda claro quién/dónde es?)"))
    return out


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print(__doc__)
        return 2
    meta = json.loads(Path(args[0]).read_text(encoding="utf-8"))
    res = revisar(meta)
    graves = [r for r in res if r[0] == "error"]
    for nivel, n, msg in res:
        print(f"[{nivel.upper():5}] escena {n:02d}: {msg}")
    total_p = sum(len(s["narration"].split()) for s in meta["scenes"])
    print(f"\n{meta['id']}: {len(meta['scenes'])} escenas, {total_p} palabras, {len(graves)} errores, "
          f"{sum(1 for r in res if r[0] == 'aviso')} avisos, {sum(1 for r in res if r[0] == 'idea')} ideas")
    return 1 if (graves and "--estricto" in sys.argv) else 0


if __name__ == "__main__":
    sys.exit(main())
