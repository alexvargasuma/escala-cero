"""Comprueba las escenas animadas de un guion antes de encolarlo: python pipeline/comprobar_anima.py videos/<id>/video.json
Dibuja tres fotogramas de cada una y revisa tiempos, golpes, efectos de sonido y piezas repetidas. Sale con error si algo falla."""
import json
import sys
from collections import Counter

import piezas

CONOCIDOS = {"rumble", "impact", "whoosh", "wind", "water", "crackle", "siren", "crumble", "train", "telegraph"}


def main(ruta):
    S, mal = json.load(open(ruta, encoding="utf-8"))["scenes"], []
    for i, s in enumerate(S, 1):
        mal += [f"escena {i}: efecto de sonido desconocido «{k}»" for k in s.get("sfx", []) if k not in CONOCIDOS]
        a = s.get("anima")
        if not a:
            continue
        d = len(s["narration"]) / 14.6 + .55
        try:
            for q in (.1, .5, .95):
                piezas.fotograma(a, d * q, d, s["narration"], s.get("captions"))
            for e in a.get("golpes", []):
                piezas.cuando(e[0], s["narration"], d)
                if e[1] not in CONOCIDOS:
                    mal.append(f"escena {i}: golpe desconocido «{e[1]}»")
        except Exception as e:  # noqa: BLE001
            mal.append(f"escena {i} ({a.get('tipo')}): {e!r}")
    n = Counter(s["anima"]["tipo"] for s in S if "anima" in s)
    print(f"{sum(n.values())} de {len(S)} escenas animadas; piezas usadas más de una vez: {[k for k, v in n.items() if v > 1] or 'ninguna'}")
    print("\n".join(mal) or "todo correcto")
    return bool(mal)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
