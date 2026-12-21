"""Prepara el texto para el TTS: cifras, horas, años y nombres propios escritos como se pronuncian.

Los subtítulos y el guion siguen usando el texto original; solo la voz recibe el texto «hablado».
Respelling de nombres: pipeline/pronunciacion.json {"Maikhao": "Maicao"}. Añadir ahí cada nombre que la voz lea mal.
"""
import json
import re
from pathlib import Path

U = ["cero", "uno", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez", "once", "doce", "trece",
     "catorce", "quince", "dieciséis", "diecisiete", "dieciocho", "diecinueve", "veinte", "veintiuno", "veintidós",
     "veintitrés", "veinticuatro", "veinticinco", "veintiséis", "veintisiete", "veintiocho", "veintinueve"]
D = ["", "", "", "treinta", "cuarenta", "cincuenta", "sesenta", "setenta", "ochenta", "noventa"]
C = ["", "ciento", "doscientos", "trescientos", "cuatrocientos", "quinientos", "seiscientos", "setecientos", "ochocientos", "novecientos"]


def _lt1000(n: int) -> str:
    if n == 100:
        return "cien"
    c, r = divmod(n, 100)
    out = [C[c]] if c else []
    if r < 30:
        if r or not c:
            out.append(U[r])
    else:
        d, u = divmod(r, 10)
        out.append(D[d] + (f" y {U[u]}" if u else ""))
    return " ".join(x for x in out if x)


def numero(n: int, masc: bool = True) -> str:
    if n < 1000:
        return _lt1000(n)
    if n < 1_000_000:
        m, r = divmod(n, 1000)
        pre = "mil" if m == 1 else f"{_lt1000(m).replace('uno', 'un')} mil"
        return pre + (f" {_lt1000(r)}" if r else "")
    m, r = divmod(n, 1_000_000)
    pre = "un millón" if m == 1 else f"{numero(m).replace(' uno', ' un')} millones"
    return pre + (f" {numero(r)}" if r else "")


def _num_txt(s: str) -> str:
    """'230.000' -> doscientos treinta mil; '9,1' -> nueve coma uno; '1.300' -> mil trescientos."""
    if re.fullmatch(r"\d{1,3}(\.\d{3})+", s):
        return numero(int(s.replace(".", "")))
    if "," in s:
        ent, dec = s.split(",", 1)
        ent = ent.replace(".", "")
        return f"{numero(int(ent))} coma {' '.join(U[int(c)] for c in dec)}"
    return numero(int(s))


def _hora(m: re.Match) -> str:
    h, mi = int(m.group(1)), int(m.group(2))
    art = "la una" if h == 1 else f"las {numero(h)}"
    return art + ("" if mi == 0 else f" {numero(mi)}")


def _dic() -> dict:
    p = Path(__file__).with_name("pronunciacion.json")
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def hablado(texto: str) -> str:
    t = texto
    for k, v in sorted(_dic().items(), key=lambda kv: -len(kv[0])):
        t = re.sub(rf"\b{re.escape(k)}\b", v, t)
    t = re.sub(r"\b(?:a )?las (\d{1,2}):(\d{2})\b", lambda m: ("a " if m.group(0).startswith("a ") else "") + _hora(m), t)
    t = re.sub(r"\b(\d{1,2}):(\d{2})\b", _hora, t)
    t = re.sub(r"(\d+(?:[.,]\d+)*)\s?km/h", lambda m: f"{_num_txt(m.group(1))} kilómetros por hora", t)
    t = re.sub(r"(\d+(?:[.,]\d+)*)\s?%", lambda m: f"{_num_txt(m.group(1))} por ciento", t)
    t = re.sub(r"(\d+(?:[.,]\d+)*)\s?km\b", lambda m: f"{_num_txt(m.group(1))} kilómetros", t)
    t = re.sub(r"(\d+(?:[.,]\d+)*)\s?m\b", lambda m: f"{_num_txt(m.group(1))} metros", t)
    t = re.sub(r"\d+(?:[.,]\d+)*", lambda m: _num_txt(m.group(0)), t)
    t = re.sub(r"\bla una (\d)", r"la una y \1", t)
    t = re.sub(r"\b(las|la) (las|la) ", r"\1 ", t)
    # concordancia: uno/veintiuno + sustantivo
    def conc(m):
        w, nxt = m.group(1), m.group(2)
        if (nxt.endswith("as") or nxt in ("hora",)) and nxt not in ("días", "lunes", "martes"):
            return w[:-1] + "a " + nxt
        return ("veintiún" if w == "veintiuno" else "un") + " " + nxt
    t = re.sub(r"\b(uno|veintiuno) (?!coma\b|y\b|de\b)(\w+)", conc, t)
    return re.sub(r"\s+", " ", t).strip()


if __name__ == "__main__":
    import sys
    print(hablado(" ".join(sys.argv[1:])))
