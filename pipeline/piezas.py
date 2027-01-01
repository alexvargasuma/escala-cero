"""Piezas reutilizables para animar escenas desde video.json, sin escribir código nuevo en cada vídeo.

En la escena:  "anima": {"tipo": "muro", "metros": 30, "regla": "alcanza 30 metros"}
Los parámetros de tiempo admiten un trozo de la narración: la acción ocurre cuando la voz lo dice (posición
aproximada por número de letras) o un número de segundos. En "captions" se puede usar "en": "texto" igual.
Catálogo: ver docs/animacion.md. Si una pieza falla, run.py usa la imagen de siempre.
"""
import math
import random
import subprocess
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import skia

import animadas as A
from animadas import (BROWN, CREAM, DARK, DEEP_OCHRE, FOAM, FPS, H, NIGHT, OCHRE, ORANGE, P, PETROL, RED, TEAL, W, back, bote, lerp, mix,
                      nubes, palmera, persona, poly, sm, smooth, text, vgrad)

COLA = 0.55  # silencio al final de cada escena (run.PAUSE)


def cuando(x, narr, d):
    """Segundo en que la voz llega a `x` (texto de la narración) o el propio número."""
    if x is None or isinstance(x, (int, float)):
        return x
    i = narr.lower().find(x.lower())
    if i < 0:
        raise ValueError(f"«{x}» no está en la narración")
    return 0.1 + (d - COLA - 0.1) * i / max(len(narr), 1)


def fondo(c, y0, y1, *cols):
    c.drawRect(skia.Rect.MakeLTRB(-400, -400, W + 400, H + 400), P(shader=vgrad(y0, y1, *cols)))


def camara(c, z, cx=960, cy=540, tem=0, t=0):
    c.translate(960 + tem * math.sin(t * 57), 540 + tem * math.sin(t * 71 + 1)); c.scale(z, z); c.translate(-cx, -cy)


def etiqueta(c, s, x, y, k=1.0, size=48, rgb=FOAM, barra=RED, anchor="l"):
    """Caja oscura con barra de color, como los rótulos del canal."""
    if k <= 0:
        return
    w = A.font(size).measureText(s) + size * 1.1
    x -= {"l": 0, "m": w / 2, "r": w}[anchor]
    a = min(1, k); x -= (1 - k) * 60
    c.drawRect(skia.Rect.MakeXYWH(x, y - size * 1.12, w, size * 1.5), P(0x080C10, .78 * a)); c.drawRect(skia.Rect.MakeXYWH(x, y - size * 1.12, 8, size * 1.5), P(barra, a))
    text(c, s, x + size * .55, y, size, rgb, a, "l")


def flecha(c, x0, y0, x1, y1, rgb=FOAM, a=1.0, g=10):
    q = math.atan2(y1 - y0, x1 - x0); s = g * 2.6
    c.drawLine(x0, y0, x1, y1, P(rgb, a, stroke=g))
    c.drawPath(poly([(x1 - s * math.cos(q - .6), y1 - s * math.sin(q - .6)), (x1, y1), (x1 - s * math.cos(q + .6), y1 - s * math.sin(q + .6))], False), P(rgb, a, stroke=g))


# ---------- mapas planos ----------
@lru_cache(None)
def _tierras():
    p = skia.Path()
    for r in A._geo("mundo"):
        p.addPoly([skia.Point(float(x), float(-y)) for x, y in r], True)
    p.setFillType(skia.PathFillType.kEvenOdd)
    return p


@lru_cache(None)
def _pais(n):
    import json
    p = skia.Path()
    for r in json.loads((A.ROOT / "assets/geo/paises.json").read_text())[n]:
        p.addPoly([skia.Point(float(x), float(-y)) for x, y in r], True)
    return p


TONOS = {"mar": ((0x174552, 0x34808C), (0xE8B368, 0xD0954B), 0x9CD0CB), "crema": ((0xE9D7AE, 0xF6E9CA), (0x3F7C88, 0x1E4E5F), 0xB98A4C),
         "noche": ((0x0B1D26, 0x17404E), (0x7E8F78, 0x4C6660), 0x3F7C88)}


class Mapa:
    """Mapa plano centrado en (lon, lat) con `esc` píxeles por grado. Se dibuja en grados; xy() da píxeles."""

    def __init__(self, c, lon, lat, esc, tono="mar", cx=960, cy=540):
        self.c, self.lon, self.lat, self.e, self.cx, self.cy = c, lon, lat, esc, cx, cy
        self.k = math.cos(math.radians(lat)); self.mar, self.tie, self.lin = TONOS[tono]

    def xy(self, lon, lat):
        return self.cx + (lon - self.lon) * self.e * self.k, self.cy - (lat - self.lat) * self.e

    def _en(self, f):
        c = self.c; c.save(); c.translate(self.cx, self.cy); c.scale(self.e * self.k, self.e); c.translate(-self.lon, self.lat); f(); c.restore()

    def agua(self):
        self.c.drawPaint(P(shader=skia.GradientShader.MakeRadial((960, 540), 1150, [A.argb(self.mar[1]), A.argb(self.mar[0])])))
        paso = 5 if self.e > 24 else 10
        for g in range(-180, 181, paso):
            x, y = self.xy(g, g)
            self.c.drawLine(x, 0, x, H, P(self.lin, .22, stroke=1.5)); self.c.drawLine(0, y, W, y, P(self.lin, .22, stroke=1.5))

    def tierra(self):
        c, T, u = self.c, _tierras(), 1 / self.e
        self._en(lambda: [c.drawPath(T, P(self.lin, a, stroke=w * u)) for w, a in ((46, .12), (24, .18))])
        c.save(); c.translate(5, 7); self._en(lambda: c.drawPath(T, P(0x0C2A34, .45))); c.restore()
        self._en(lambda: (c.drawPath(T, P(self.tie[0])), c.drawPath(T, P(mix(self.tie[1], DARK, .45), .9, stroke=2 * u))))

    def pais(self, n, rgb, a):
        c = self.c; self._en(lambda: (c.drawPath(_pais(n), P(rgb, a)), c.drawPath(_pais(n), P(FOAM, .8 * a, stroke=2.5 / self.e))))

    def frentes(self, lon, lat, km, n=12, paso=190, rgb=None):
        """Frentes de onda a `km` del origen (111 km por grado)."""
        x, y = self.xy(lon, lat); c = self.c; rgb = rgb or self.lin
        for i in range(n, 0, -1):
            r = (km - i * paso) / 111 * self.e
            if r > 0: c.drawCircle(x, y, r, P(rgb, .7 * (1 - i / (n + 1)), stroke=6))
        r = km / 111 * self.e
        if r > 2: c.drawCircle(x, y, r, P(FOAM if rgb != RED else RED, .45, stroke=26, blur=9)); c.drawCircle(x, y, r, P(FOAM if rgb != RED else RED, 1, stroke=9))

    def foco(self, lon, lat, t, s=None, lado="l"):
        x, y = self.xy(lon, lat); c = self.c
        for k in range(3):
            q = (t * .8 + k / 3) % 1; c.drawCircle(x, y, 12 + 60 * q, P(RED, 1 - q, stroke=6))
        c.drawCircle(x, y, 13, P(RED)); c.drawCircle(x, y, 13, P(FOAM, stroke=4))
        if s: text(c, s, x + (28 if lado == "l" else -28), y + 14, 42, FOAM, 1, lado, halo=0x103643)


def fractura_mapa(c, t, d, p, q):
    """Fractura que recorre un mapa real; al final, la silueta de un país a la misma escala para comparar."""
    L = p["linea"]; a0, a1 = q(p.get("empieza", .6)), q(p.get("termina", d * .6)); cmp = q(p.get("compara", None)) if p.get("pais") else None
    prog = sm(a0, a1, t) * .4 + .6 * max(0, min(1, (t - a0) / (a1 - a0))); fin = sm(a1 - .8, a1 + .6, t)
    mid = ((L[0][0] + L[-1][0]) / 2, (L[0][1] + L[-1][1]) / 2)
    seg = np.array(L, float); s = np.linspace(0, len(L) - 1, 260); cur = np.column_stack([np.interp(s, range(len(L)), seg[:, k]) for k in (0, 1)])
    r = np.random.default_rng(2); cur[:, 0] += np.convolve(r.uniform(-1, 1, 260), np.ones(5) / 5, "same") * .12
    n = max(2, int(prog * 259)); tip = cur[n]
    e = lerp(p.get("cerca", 105), p.get("lejos", 62), fin)
    M = Mapa(c, lerp(tip[0] + 1.2, mid[0] + p.get("dx", 1.5), fin), lerp(tip[1], mid[1] + p.get("dy", 0), fin), e)
    tem = 6 * sm(a0, a0 + .3, t) * (1 - sm(a1, a1 + .8, t)); M.cx += tem * math.sin(t * 57); M.cy += tem * math.sin(t * 71)
    M.agua(); M.frentes(*L[0], 0)
    for k in range(12):
        tk = a0 + (a1 - a0) * k / 12
        if t > tk:
            x, y = M.xy(*cur[int(k / 12 * 259)]); rr = (t - tk) * 210; c.drawCircle(x, y, rr, P(RED, .5 * max(0, 1 - rr / 620), stroke=6))
    M.tierra()
    pts = np.array([M.xy(*z) for z in cur]); c.drawPath(poly(pts, False), P(0x0C2A34, .55, stroke=6, dash=((16, 14), 0)))
    if t > a0:
        w = 19 * np.clip((n - np.arange(n + 1)) / 45, 0, 1) ** .8 * np.clip(np.arange(n + 1) / 14, 0, 1) ** .6
        cen = pts[:n + 1]; tg = np.gradient(cen, axis=0); nn = np.maximum(np.hypot(*tg.T), 1e-6); nor = np.column_stack([-tg[:, 1], tg[:, 0]]) / nn[:, None]
        hu = poly(np.vstack([cen + nor * w[:, None], (cen - nor * w[:, None])[::-1]]))
        c.drawPath(hu, P(0xFF5A30, .8, blur=20)); c.drawPath(hu, P(0x5A0F12)); c.save(); c.clipPath(hu, True); c.drawPath(poly(cen, False), P(0xFF6A2E, stroke=16, blur=5)); c.drawPath(poly(cen, False), P(0xFFE9A8, stroke=6)); c.restore()
        for s_ in (1, -1): c.drawPath(poly(cen + nor * (w * s_)[:, None], False), P(CREAM, stroke=4))
        c.drawCircle(float(cen[-1, 0]), float(cen[-1, 1]), 44, P(0xFFD08A, .7 * (1 - fin), blur=16))
    for nom, lo, la in p.get("ciudades", []):
        x, y = M.xy(lo, la); c.drawCircle(x, y, 10, P(RED)); c.drawCircle(x, y, 10, P(CREAM, stroke=3)); text(c, nom, x + 20, y + 12, 40, 0x2A1A12, 1, "l", halo=0xE8B368)
    if t > a0 and p.get("km"):
        x, y = pts[n // 2]; etiqueta(c, f"{A.miles(p['km'] * prog)} KM", float(x) - 50, float(y) + 12, back((t - a0) / .4), 66, anchor="r")
    if cmp and t > cmp:  # misma escala que el mapa
        k = back((t - cmp) / .6); la = p.get("pais_lat", 40); esp = _pais(p["pais"])
        c.save(); c.translate(lerp(2300, p.get("pais_x", 1500), min(k, 1)), p.get("pais_y", 560)); c.scale(M.e * math.cos(math.radians(la)), M.e); c.translate(-p.get("pais_lon", -3.6), la)
        c.clipRect(skia.Rect.MakeLTRB(-11, -45, 6, -35)); c.drawPath(esp, P(0x0C2A34, .6, blur=.2)); c.drawPath(esp, P(CREAM)); c.drawPath(esp, P(RED, stroke=4 / M.e)); c.restore()
        text(c, p["pais_nombre"], p.get("pais_x", 1500), p.get("pais_y", 560) + 14, 56, PETROL, sm(cmp + .4, cmp + .7, t))


def mapa_ondas(c, t, d, p, q):
    """Frentes de ola sobre un mapa plano, con destino, distancia y horas."""
    o, v0, v1 = p["origen"], p["vista"][0], p["vista"][1]; a0, a1 = q(p.get("empieza", .3)), q(p.get("termina", d * .6)); g = sm(a0, a1 + .6, t)
    k = max(0, min(1, (t - a0) / (a1 - a0))); km = p["km"] * k
    fin = p.get("acerca"); z = sm(q(fin), d, t) if fin else 0; V = [lerp(a, b, g) for a, b in zip(v0, v1)]
    if z: V = [lerp(a, b, z) for a, b in zip(V, p["final"])]
    M = Mapa(c, *V, p.get("tono", "mar")); M.agua(); M.frentes(*o, km + (130 * (t - a1) if t > a1 else 0), 10, p.get("paso", 200), p.get("rojo") and RED); M.tierra()
    D = p["destino"]; x0, y0 = M.xy(*o); x1, y1 = M.xy(*D["en"]); kk = min(1, k)
    c.drawLine(x0, y0, lerp(x0, x1, kk), lerp(y0, y1, kk), P(ORANGE, stroke=8, dash=((22, 15), 0)))
    M.foco(*o, t, p.get("origen_nombre"), p.get("lado", "l"))
    if k >= .97 and D.get("pais"): M.pais(D["pais"], RED, sm(a1 - .1, a1 + .5, t) * (.75 + .2 * math.sin(t * 5)))
    c.drawCircle(x1, y1, 12, P(RED if k >= .97 else PETROL)); c.drawCircle(x1, y1, 12, P(FOAM, stroke=4)); text(c, D["nombre"], x1 + D.get("dx", 26), y1 + D.get("dy", 12), 56, FOAM, 1, D.get("lado", "l"), halo=0x103643)
    if k > .04: etiqueta(c, f"{A.miles(p.get('dicho', p['km']) * kk)} KM", lerp(x0, x1, kk * .5), lerp(y0, y1, kk * .5) - 34, 1, 50, anchor="m", barra=ORANGE)
    if p.get("horas"):  # reloj que avanza con la ola
        X, Y, R = 1690, 220, 120; h = p["horas"] * k
        c.drawCircle(X + 6, Y + 8, R, P(0x0C2A34, .4)); c.drawCircle(X, Y, R, P(CREAM)); c.drawCircle(X, Y, R, P(PETROL, stroke=12))
        c.drawArc(skia.Rect.MakeLTRB(X - R + 14, Y - R + 14, X + R - 14, Y + R - 14), -90, 30 * h, True, P(RED, .35))
        for i in range(12): z = i * math.pi / 6; c.drawLine(X + 92 * math.cos(z), Y + 92 * math.sin(z), X + 104 * math.cos(z), Y + 104 * math.sin(z), P(PETROL, stroke=5))
        for z, l, w in ((h * math.pi / 6 - math.pi / 2, 58, 11), (h * 2 * math.pi - math.pi / 2, 86, 6)): c.drawLine(X, Y, X + l * math.cos(z), Y + l * math.sin(z), P(PETROL, stroke=w))
        etiqueta(c, f"+{int(h + .02)} H", X, Y + R + 88, 1, 64, anchor="m")


def mapa_paises(c, t, d, p, q):
    """Países que se encienden uno a uno."""
    a0, a1 = q(p.get("empieza", .4)), q(p.get("termina", d * .7)); g = sm(0, d, t); L = p["paises"]
    M = Mapa(c, *(lerp(a, b, g) for a, b in zip(*p["vista"])), p.get("tono", "noche")); M.agua(); M.frentes(*p["origen"], 6800 * sm(0, a1, t), 16, 330); M.tierra(); n = 0
    for i, (nom, es, lo, la) in enumerate(L):
        ti = a0 + (a1 - a0) * i / len(L)
        if t < ti: continue
        n += 1; k = min(1, (t - ti) / .35); M.pais(nom, mix(0xFFD08A, RED, k), .92 * min(1, k * 3)); x, y = M.xy(lo, la)
        if k < 1 or t - ti < 1.2: c.drawCircle(x, y, 90 * min(1, (t - ti) / 1.2), P(RED, max(0, 1 - (t - ti) / 1.2), stroke=8))
        c.drawCircle(x, y, 7, P(FOAM))
    for i, (nom, es, lo, la) in enumerate(L):
        a = sm(0, .3, t - a0 - (a1 - a0) * i / len(L))
        if a > 0: x, y = M.xy(lo, la); text(c, es, x + 14, y + 11, 32, FOAM, a, "l", halo=0x0B1D26)
    M.foco(*p["origen"], t)


def globo(c, t, d, p, q):
    A.cruza_pacifico(c, t, d, tuple(p["origen"]), tuple(p["destino"]), [(tuple(s["en"]), s["nombre"], s.get("hora", ""), s.get("lado", "l")) for s in p["sitios"]],
                     q(p.get("empieza", 1.5)), q(p.get("termina", d * .8)), False, False, tuple(p.get("radios", (880, 470))), tuple(p.get("giro", (.05, .5))))


# ---------- mar y ola ----------
def placas(c, t, d, p, q):
    A.subduccion(c, t, d, q(p.get("rompe", d * .8)), p.get("placa", "PLACA"), p.get("tierra", ""), q(p.get("nombres", 1.2)), p.get("nieve", True))


def retirada(c, t, d, p, q):
    A.mar_se_retira(c, t, d, q(p.get("empieza", 1.5)), q(p.get("termina", d * .5)), p.get("tropical", False), p.get("gente", 0), q(p.get("ola", None)))


def levantamiento(c, t, d, p, q):
    """El fondo sube de golpe, empuja el agua y la joroba se parte en dos olas."""
    s0, s1, s2 = q(p["sube"]), q(p["empuja"]), q(p["nace"]); k = back((t - s0) / .55) if t > s0 else 0; tem = 13 * math.exp(-max(0, t - s0) * 1.3) if t > s0 else 0
    c.save(); camara(c, lerp(1.12, 1.0, sm(s0 - 1, s0 + 1, t)) , 960, 470, tem, t)
    fondo(c, 0, 420, 0x8FB9B4, 0xF4CF8E); c.drawCircle(1500, 200, 62, P(FOAM, .9)); nubes(c, t, 150, FOAM, .75, 8, 6, 1.3, 9)
    sep = 620 * sm(s2, d + .4, t); al = 118 * sm(s0 + .1, s0 + 1.3, t)
    def ola(x):
        g = lambda m, w: math.exp(-((x - m) / w) ** 2)
        return 372 + 5 * math.sin(x / 50 + t * 2) - (al * .8 * (g(960 - sep, 200) + g(960 + sep, 200)) if sep > 1 else al * g(960, 330) ) - (0 if sep <= 1 else al * .2 * g(960, 330) * max(0, 1 - sep / 260))
    xs = list(range(-200, W + 201, 16)); sube = 92 * k
    def suelo(x): return 846 - sube * (sm(560, 640, x) - sm(1290, 1370, x)) + 6 * math.sin(x / 80)
    mar = poly([(x, ola(x)) for x in xs] + [(W + 200, 1000), (-200, 1000)])
    c.drawPath(mar, P(shader=vgrad(300, 900, 0x4AA3A9, 0x1F5F70, 0x12303C))); c.save(); c.clipPath(mar, True)
    for i in range(6): c.drawPath(smooth([(x, ola(x) * (1 - i * .15) + (430 + i * 70) * i * .15 + 30 + i * 46) for x in xs[::3]]), P(0x9CD0CB, .3 - i * .03, stroke=4, dash=((80, 60), i * 41 + t * 24)))
    for i in range(9):
        x = -100 + i * 260; c.drawPath(poly([(x, 300), (x + 70, 300), (x - 60, 900), (x - 220, 900)]), P(CREAM, .05))
    e = sm(s1 - .2, s1 + .3, t) * (1 - sm(s2, s2 + .5, t))
    if e > 0:
        for i in range(7): x = 660 + i * 100; y = 720 - 46 * ((t * 1.6 + i * .13) % 1); flecha(c, x, y, x, y - 130, FOAM, e * .9, 11)
    c.restore(); c.drawPath(smooth([(x, ola(x)) for x in xs]), P(FOAM, stroke=8))
    tie = poly([(x, suelo(x)) for x in xs] + [(W + 200, 1400), (-200, 1400)]); c.drawPath(tie, P(shader=vgrad(740, 1150, 0xC98841, 0x7E4327, 0x4A1A1C))); c.save(); c.clipPath(tie, True)
    for i, col in enumerate((0xE0A050, 0x94522B, 0xBC7638, 0x6B3420)): c.drawPath(poly([(x, suelo(x) + 34 + i * 62) for x in xs], False), P(col, .8, stroke=20 - i * 2))
    c.restore()
    for x in (600, 1330):
        c.drawPath(poly([(x, suelo(x) - 10), (x + 14, 900), (x - 10, 980), (x + 16, 1080), (x, 1200)], False), P(0x2A1512, .8, stroke=9))
        if t > s0: c.drawPath(poly([(x, suelo(x) - 10), (x + 14, 900), (x - 10, 980), (x + 16, 1080), (x, 1200)], False), P(0xFF7A45, math.exp(-(t - s0) * .5), stroke=5))
    r = random.Random(4)
    if t > s0:
        for i in range(60):
            x = r.choice([600, 1330]) + r.gauss(0, 60); u = (t - s0) * r.uniform(.4, 1); c.drawCircle(x + r.gauss(0, 50) * u, 830 - 150 * u + 20 * u * u, r.uniform(8, 30) * (1 + u), P(0xB98A5A, .35 * max(0, 1 - u / 3)))
        flecha(c, 1440, 846, 1440, 846 - max(2, sube), RED, min(1, k), 12); text(c, p.get("texto", "SUBE EL FONDO"), 1470, 826, 44, FOAM, sm(s0 + .2, s0 + .6, t), "l", halo=0x3A2417)
    bote(c, 960, ola(960) - 14, .6, RED, 0)
    if sep > 60:
        for z in (-1, 1): X = 960 + z * sep; flecha(c, X + z * 40, ola(X) - 48, X + z * 190, ola(X) - 48, FOAM, sm(s2 + .4, s2 + .9, t), 13)
    c.restore()


def mar_abierto(c, t, d, p, q):
    """Alta mar en corte: la ola casi no se ve arriba, pero mueve toda la columna de agua."""
    av = q(p.get("avion", d * .6)); fo = q(p.get("bajo", d * .35)); z = lerp(1.35, 1.0, sm(fo - 1.6, fo + .6, t)); c.save(); camara(c, z, 960, lerp(420, 540, sm(fo - 1.6, fo + .6, t)))
    fondo(c, 0, 400, 0xE9A15C, 0xF4CF8E, 0xF6E9CA); c.drawCircle(420, 330, 110, P(ORANGE, .9)); c.drawCircle(420, 330, 190, P(ORANGE, .16)); nubes(c, t, 170, FOAM, .8, 28, 6, 1.4, -70); nubes(c, t, 300, 0xF2DDB4, .7, 29, 5, .8, -40)
    xs = list(range(-200, W + 201, 16)); m = (t * 330) % 2700 - 500
    def ola(x): return 420 + 6 * math.sin(x / 42 + t * 2.4) + 3 * math.sin(x / 19 - t * 3) - 26 * math.exp(-((x - m) / 300) ** 2)
    mar = poly([(x, ola(x)) for x in xs] + [(W + 200, 1300), (-200, 1300)]); c.drawPath(mar, P(shader=vgrad(400, 1080, 0x3F97A0, 0x1B5566, 0x0B2430))); c.save(); c.clipPath(mar, True)
    r = random.Random(6); en = sm(fo - .3, fo + .6, t)
    for i in range(95):  # estelas de energía por toda la profundidad
        y = 460 + 560 * i / 95; x = m + r.gauss(0, 190) - 60; l = r.uniform(50, 170); c.drawLine(x - l, y, x + l * .3, y, P(0x9CE0DA, .75 * en * r.uniform(.3, 1), stroke=r.uniform(3, 8)))
    for i in range(4):
        x = m - i * 120 + 100; c.drawPath(smooth([(x - 30, 430), (x + 34, 640), (x + 20, 860), (x - 60, 1080)]), P(FOAM, .5 * en * (1 - i * .22), stroke=10 - i * 2))
    for i in range(7): x = (i * 330 - t * 30) % 2300 - 200; A._pez(c, x, 560 + 60 * (i % 4), .55, 0, 0x5E9AA0)
    c.drawPath(smooth([(x, 1010 + 34 * math.sin(x / 210) + 12 * math.sin(x / 60)) for x in xs] + [(W + 300, 1400), (-300, 1400)], True), P(0x5A4632)); c.restore()
    c.drawPath(smooth([(x, ola(x)) for x in xs]), P(FOAM, stroke=6)); X = 1010; bote(c, X, ola(X) - 17, .85, RED, math.degrees(math.atan2(ola(X + 60) - ola(X - 60), 120)) + 1.5 * math.sin(t * 1.5)); persona(c, X + 66, ola(X) - 36, 60, CREAM, 0, 0)
    if t > av - .6:
        x = lerp(-300, 1500, (t - av + .6) / max(1.5, d - av)); y = 215
        for i in range(3): c.drawLine(x - 170 - i * 40, y - 14 + i * 16, x - 420 - i * 90, y - 14 + i * 16, P(FOAM, .7, stroke=6))
        c.drawPath(smooth([(x - 150, y - 14), (x - 60, y - 34), (x + 90, y - 32), (x + 150, y - 4), (x + 90, y + 22), (x - 90, y + 20), (x - 150, y - 14)], True), P(FOAM)); c.drawPath(poly([(x - 128, y - 18), (x - 178, y - 92), (x - 138, y - 92), (x - 78, y - 28)]), P(RED)); c.drawPath(poly([(x + 20, y + 4), (x - 74, y + 74), (x - 38, y + 74), (x + 66, y + 6)]), P(0xB9C4BE))
        for i in range(7): c.drawCircle(x - 66 + i * 22, y - 12, 5, P(PETROL))
    c.restore()


def _edificio(c, x, w, h, pisos, col, luz, suelo):
    c.drawRect(skia.Rect.MakeXYWH(x, suelo - h, w, h), P(col)); c.drawRect(skia.Rect.MakeXYWH(x + w * .78, suelo - h, w * .22, h), P(DARK, .2)); c.drawRect(skia.Rect.MakeXYWH(x - 8, suelo - h - 12, w + 16, 14), P(mix(col, DARK, .5)))
    ph = h / pisos
    for i in range(pisos):
        for j in range(4): c.drawRect(skia.Rect.MakeXYWH(x + w * (.1 + j * .22), suelo - (i + 1) * ph + ph * .24, w * .14, ph * .5), P(0xFFD27A if i < luz else mix(col, 0x12303C, .7)))
        c.drawLine(x, suelo - i * ph, x + w, suelo - i * ph, P(DARK, .3, stroke=2.5))


def muro(c, t, d, p, q):
    """Ola a escala junto a palmeras, casas, personas y un edificio de la misma altura."""
    m = p["metros"]; px = 600 / m; S = 930; a = q(p.get("regla", d * .5)); b = q(p.get("edificio", d * .8)); g = q(p.get("llega", 1.0)); fin = d - .9
    fx = lerp(-330, 420, sm(g - 1.2, a, t) * .55 + .45 * sm(g - 1.2, g + 1.6, t)) + 26 * max(0, t - a) + (1700 * max(0, t - fin) ** 1.6 if t > fin else 0); h = 600 * lerp(.5, 1, sm(g - 1.2, g + 2, t)); o = sm(0, a, t)
    c.save(); camara(c, lerp(1.14, 1.0, sm(g, a, t)), 1000, 600, 2 + 4 * sm(g, a, t) + 9 * sm(fin, d, t), t)
    fondo(c, 0, 900, mix(0x8FB9B4, 0x35555F, o), mix(0xF4CF8E, 0xD9A666, o)); nubes(c, t, 150, mix(FOAM, 0x51707A, o), .8, 51, 7, 1.9, 26); nubes(c, t, 330, mix(FOAM, 0x7F9393, o), .5, 52, 6, 1.0, 14)
    c.drawPath(smooth([(-300, 960), (200, 780), (640, 700), (1100, 640), (1500, 560), (1900, 640), (2300, 600), (2300, 960)], True), P(mix(*((0xC7D3D6, 0x7E949C) if p.get("nieve") else (0x6F8F58, 0x35544B)), o)))
    c.drawRect(skia.Rect.MakeLTRB(-400, S, W + 400, H + 300), P(shader=vgrad(S, H + 40, *((0xE8EEF0, 0xAEBDC2) if p.get("nieve") else (0xE3B468, 0x9A6B3C)))))
    for x, al, i in ((760, 13, .1), (880, 10, -.12), (1010, 14, .08), (1130, 11, -.06), (1610, 12, .1), (1850, 14, -.1)): piezas_ciudad._pino(c, x, S + 6, al * px * 1.1) if p.get("nieve") else palmera(c, x, S + 6, al * px, t * (1 + 2 * o), i - .05 * o, 0, 0x4F6B3C)
    r = random.Random(3)
    for x, col in ((930, RED), (1070, 0x3F7C88), (1190, 0xE3B468), (1690, CREAM)): w, hh = 6 * px, 4 * px; c.drawRect(skia.Rect.MakeXYWH(x, S - hh, w, hh), P(col)); c.drawPath(poly([(x - 9, S - hh), (x + w / 2, S - hh - 2.4 * px), (x + w + 9, S - hh)]), P(0x7A3324)); c.drawRect(skia.Rect.MakeXYWH(x + w * .4, S - 2.2 * px, w * .22, 2.2 * px), P(DARK, .7))
    k = back((t - b) / .5) if t > b else 0
    if k > 0: hb = m * px * min(k, 1.03); _edificio(c, 1380, 210, hb, p.get("pisos", 10), 0xC9A777, int((t - b - .3) / .1), S)
    for i in range(9): persona(c, r.uniform(850, 1300) + 46 * max(0, t - g) * r.uniform(.6, 1.2), S + 10 + r.uniform(0, 26), 1.7 * px * 1.15, r.choice([RED, CREAM, ORANGE, PETROL]), t * 11 + i, 1)
    ka = back((t - a) / .7) if t > a else 0
    if ka > 0 and t < fin + .2:
        y = S - 600 * ka; x = 700; c.drawLine(x, S, x, y, P(0x080C10, .5, stroke=16)); c.drawLine(x, S, x, y, P(FOAM, stroke=8))
        for i in range(0, m + 1, 5): (S - i * px >= y - 1) and c.drawLine(x, S - i * px, x + (38 if i % 10 == 0 else 22), S - i * px, P(FOAM, stroke=6))
        c.drawLine(x - 260, y, 1380 if k > 0 else x + 60, y, P(RED, stroke=7, dash=((26, 16), 0))); etiqueta(c, f"{round(m * min(1, ka))} M", x + 60, y - 30 if y > 260 else y + 84, 1, 84)
    if k > 0: text(c, f"{p.get('pisos', 10)} PISOS", 1485, S + 62, 46, FOAM, min(1, k), halo=0x5D3D24)
    A._muro(c, fx, h, t, 1.0, S); c.restore()


def arrasada(c, t, d, p, q):
    """Un pueblo visto en filas: el agua pasa y solo queda en pie un edificio."""
    a, b = q(p.get("ola", .6)), q(p.get("queda", d * .4)); fr = lerp(-300, 2400, max(0, min(1, (t - a) / max(1.2, b - a)))) ; baja = sm(b, b + 1.6, t)
    c.save(); camara(c, lerp(1.0, 1.22, sm(b, d, t)), lerp(960, 1040, sm(b, d, t)), lerp(540, 560, sm(b, d, t)), 5 * (1 - sm(b, b + 1, t)), t)
    fondo(c, 0, 430, mix(0x8FB9B4, 0x6C8589, baja), mix(0xF4CF8E, 0xE2BE8A, baja)); nubes(c, t, 170, mix(FOAM, 0x8FA0A0, baja), .8, 61, 6, 1.6, 10)
    c.drawPath(smooth([(-300, 470), (100, 350), (480, 400), (860, 300), (1300, 390), (1700, 310), (2300, 400), (2300, 500), (-300, 500)], True), P(0x5E7F6A))
    c.drawRect(skia.Rect.MakeLTRB(-400, 440, W + 400, H + 300), P(shader=vgrad(440, H, mix(0x7F9A5C, 0x9A8562, baja), mix(0xC9A25C, 0x7E6242, baja))))
    r = random.Random(12); filas = [(520, .55), (610, .72), (720, .95), (860, 1.25), (1010, 1.55)]
    for f, (y, e) in enumerate(filas):
        obj = [(x * e * 155 - 200 + r.uniform(-14, 14) * e, r.choice([RED, 0x3F7C88, 0xE3B468, CREAM, ORANGE]), r.random()) for x in range(int(2400 / (155 * e)) + 1)]
        for x, col, u in obj:
            w, hh = 92 * e, 58 * e
            if f == 2 and 880 < x + w and x < 1250: continue
            if x > fr - 40:
                if u < .24: palmera(c, x + w / 2, y, 150 * e, t, .1)
                else:
                    tw = 7 * math.sin(t * 40 + x) if x < fr + 130 else 0
                    c.save(); c.translate(x + w / 2, y); c.rotate(tw); c.translate(-w / 2, 0); c.drawRect(skia.Rect.MakeLTRB(0, -hh, w, 0), P(col)); c.drawRect(skia.Rect.MakeLTRB(w * .75, -hh, w, 0), P(DARK, .16)); c.drawPath(poly([(-9 * e, -hh), (w / 2, -hh - 38 * e), (w + 9 * e, -hh)]), P(0x7A3324)); c.drawRect(skia.Rect.MakeXYWH(w * .16, -hh * .72, w * .2, hh * .36), P(0xF2B65A)); c.drawRect(skia.Rect.MakeXYWH(w * .5, -hh * .62, w * .2, hh * .62), P(DARK, .75)); c.restore()
            elif u >= .24:  # cimientos
                c.drawPath(poly([(x, y), (x + 12 * e, y - 12 * e), (x + w + 6 * e, y - 12 * e), (x + w, y)]), P(0xB9A78A)); c.drawPath(poly([(x + 14 * e, y - 3 * e), (x + 21 * e, y - 9 * e), (x + w - 6 * e, y - 9 * e), (x + w - 10 * e, y - 3 * e)]), P(0x6E5A42))
                if u > .6: c.drawRect(skia.Rect.MakeXYWH(x + 8 * e, y - 30 * e, 8 * e, 24 * e), P(col))
            else: c.drawLine(x, y, x + 70 * e, y - 10 * e, P(0x6B4A2E, stroke=9 * e))
        if f == 2:  # la mezquita
            c.save(); c.translate(1065, 724); s = 1.28; c.scale(s, s); c.drawOval(skia.Rect.MakeLTRB(-170, -12, 180, 18), P(DARK, .3))
            for x in (-138, 122): c.drawRect(skia.Rect.MakeXYWH(x, -205, 18, 205), P(CREAM)); c.drawRect(skia.Rect.MakeXYWH(x - 5, -150, 28, 9), P(0xC9A777)); c.drawPath(smooth([(x - 4, -203), (x, -226), (x + 9, -246), (x + 18, -226), (x + 22, -203)], True), P(PETROL))
            c.drawRect(skia.Rect.MakeLTRB(-108, -92, 110, 0), P(FOAM)); c.drawRect(skia.Rect.MakeLTRB(60, -92, 110, 0), P(DARK, .13)); c.drawRect(skia.Rect.MakeLTRB(-114, -100, 116, -90), P(0xC9A777))
            for x, R in ((1, 56), (-78, 24), (80, 24)): dm = skia.Path(); dm.moveTo(x - R, -98); dm.cubicTo(x - R * 1.25, -98 - R * .9, x - R * .3, -98 - R * 1.1, x, -98 - R * 1.6); dm.cubicTo(x + R * .3, -98 - R * 1.1, x + R * 1.25, -98 - R * .9, x + R, -98); dm.close(); c.drawPath(dm, P(PETROL)); c.drawLine(x, -98 - R * 1.6, x, -108 - R * 1.8, P(OCHRE, stroke=4))
            for x in (-78, -40, 1, 42, 82): w = 17 if x == 1 else 11; ar = skia.Path(); ar.moveTo(x - w, 0); ar.lineTo(x - w, -40); ar.quadTo(x - w, -58, x, -68); ar.quadTo(x + w, -58, x + w, -40); ar.lineTo(x + w, 0); ar.close(); c.drawPath(ar, P(0x2F4A52))
            c.restore()
        ag = sm(a - .2, a + .3, t) * (1 - baja)
        if ag > 0:  # lámina de agua entre filas
            top = y - 46 * e * ag; xs = range(-300, int(min(fr + f * 26, 2300)), 22)
            if len(xs) > 2:
                pts = [(x, top + 7 * e * math.sin(x / 40 + t * 7 + f) - 34 * e * math.exp(-((x - xs[-1]) / 90) ** 2)) for x in xs]
                c.drawPath(poly(pts + [(xs[-1] + 20, y + 14 * e), (-300, y + 14 * e)]), P(mix(0x6E7F6A, 0x4C7F84, .5), .86)); c.drawPath(smooth(pts), P(FOAM, .9, stroke=6 * e))
                for i in range(12): c.drawCircle(xs[-1] + r.uniform(-60, 24) * e, top - r.uniform(-20, 50) * e, r.uniform(8, 24) * e, P(FOAM, .95 * (1 - sm(b - .4, b, t))))
    c.restore()


# ---------- objetos ----------
def calendario(c, t, d, p, q):
    """Hojas que se arrancan hasta el día clave y, después, un reloj que se pone en hora."""
    a = q(p.get("dia_en", d * .4)); b = q(p.get("reloj_en", d * .7)); dias = p["dias"]; g = sm(b - .5, b + .4, t)
    fondo(c, 0, H, 0xC4873E, 0x8E5A2C)
    for i in range(9): c.drawRect(skia.Rect.MakeXYWH(0, i * 124, W, 4), P(DARK, .28)); [c.drawPath(smooth([(x, i * 124 + 40 + k * 26 + 7 * math.sin(x / 170 + i * 2 + k)) for x in range(0, W + 60, 60)]), P(DARK, .10, stroke=4)) for k in range(3)]
    c.save(); camara(c, lerp(1.0, 1.06, t / d))
    X = lerp(960, 560, g); c.save(); c.translate(X, 560); c.rotate(-3)
    c.drawRect(skia.Rect.MakeLTRB(-282, -352, 318, 408), P(DARK, .4, blur=16)); paso = (a - .3) / max(1, len(dias) - 1); n = min(len(dias) - 1, int(max(0, t - .3) / paso) + (0 if t < .3 else 1)) if t < a else len(dias) - 1
    def hoja(k):
        u = k == len(dias) - 1; c.drawRect(skia.Rect.MakeLTRB(-300, -370, 300, 390), P(FOAM)); c.drawRect(skia.Rect.MakeLTRB(-300, -370, 300, -210), P(RED if u else PETROL)); text(c, p["mes"], 0, -258, 86, FOAM, space=6)
        text(c, str(dias[k]), 0, 190, 420, RED if u else PETROL); text(c, p["anio"], 0, 330, 92, BROWN, space=8)
    hoja(n)
    if n and t < a + .6:
        u = min(1, (t - .3 - (n - 1) * paso) / .5) if t < a else 1
        if u < 1: c.save(); c.translate(-500 * u * u, 900 * u * u); c.rotate(-38 * u); hoja(n - 1); c.restore()
    for x in range(-240, 241, 80): c.drawCircle(x, -352, 13, P(DARK, .7)); c.drawArc(skia.Rect.MakeLTRB(x - 13, -404, x + 13, -346), 150, 240, False, P(0xB9C4BE, stroke=8))
    if t > a: k = back((t - a) / .5); c.drawArc(skia.Rect.MakeLTRB(-250, -190, 250, 250), -80, 350 * min(1, k), False, P(RED, .85, stroke=15))
    c.restore()
    if g > 0:
        h, m = p["hora"]; x, y, R = lerp(2300, 1330, back(g)), 560, 310; k = sm(b, b + 1.6, t); mm = lerp(h * 60 + m - 190, h * 60 + m, k)
        c.drawCircle(x + 22, y + 26, R, P(DARK, .4, blur=14)); c.drawCircle(x, y, R, P(PETROL)); c.drawCircle(x, y, R - 26, P(CREAM))
        for i in range(60): z = i * math.pi / 30; r0 = R - (62 if i % 5 == 0 else 46); c.drawLine(x + r0 * math.cos(z), y + r0 * math.sin(z), x + (R - 36) * math.cos(z), y + (R - 36) * math.sin(z), P(PETROL, stroke=8 if i % 5 == 0 else 3))
        for i in range(1, 13): z = i * math.pi / 6 - math.pi / 2; text(c, str(i), x + (R - 102) * math.cos(z), y + (R - 102) * math.sin(z) + 22, 60, PETROL)
        for z, l, w in ((mm / 720 * 2 * math.pi, 140, 20), (mm / 60 * 2 * math.pi, 220, 12)): c.drawLine(x, y, x + l * math.sin(z), y - l * math.cos(z), P(PETROL, stroke=w))
        z = t * 2 * math.pi / 60 * 6; c.drawLine(x, y, x + 235 * math.sin(z), y - 235 * math.cos(z), P(RED, stroke=5)); c.drawCircle(x, y, 18, P(RED))
    c.restore()


def tren(c, t, d, p, q):
    """Tren parado junto al mar; la ola lo levanta y lo arrastra."""
    a, b = q(p.get("ola", d * .5)), q(p.get("arrastra", d * .65)); k = sm(a, b, t); niv = lerp(960, 640, k); o = sm(a - 2, b, t)
    c.save(); camara(c, lerp(1.16, 1.0, sm(0, a, t)) + .08 * sm(b, d, t), lerp(860, 960, sm(0, a, t)), 600, 2 + 8 * sm(a, b, t) * (1 - sm(b + 1, b + 3, t)), t)
    fondo(c, 0, 620, mix(0x8FB9B4, 0x5F7B82, o), mix(0xF4CF8E, 0xD9B98A, o)); nubes(c, t, 170, mix(FOAM, 0x8FA0A0, o), .8, 71, 6, 1.6, 12)
    c.drawRect(skia.Rect.MakeLTRB(-400, 560, W + 400, 800), P(shader=vgrad(560, 760, 0x2C7A87, 0x5FA9A8)))
    for i in range(7): c.drawPath(smooth([(x, 580 + i * 24 + 4 * math.sin(x / 60 + i + t * 2)) for x in range(-300, W + 340, 40)]), P(FOAM, .4, stroke=4, dash=((90, 80), i * 61 + t * 40)))
    if t > a - 2.2 and k < 1:  # ola que llega desde el mar
        z = sm(a - 2.2, b, t); y = lerp(566, 700, z); hh = 12 + 210 * z; xs = range(-300, W + 320, 20); cr = lambda x: y - hh - 12 * z * math.sin(x / 60 + t * 5)
        c.drawPath(poly([(x, cr(x)) for x in xs] + [(W + 300, 820), (-300, 820)]), P(shader=vgrad(y - hh, 800, 0x4A8F92, 0x2A5F66))); rr = random.Random(7)
        for i in range(110): x = rr.uniform(-300, W + 300); c.drawCircle(x, cr(x), (5 + 24 * z) * rr.uniform(.5, 1), P(FOAM))
    c.drawRect(skia.Rect.MakeLTRB(-400, 770, W + 400, H + 300), P(shader=vgrad(770, H, 0x9DAE62, 0x6B5A34)))
    for x, h, i in ((120, 480, .1), (520, 430, -.1), (1330, 460, .12), (1790, 500, -.08)): palmera(c, x, 800, h, t * (1 + 2 * k), i, 12 * k * (1 + .2 * math.sin(t * 2 + x)))
    c.drawRect(skia.Rect.MakeLTRB(-400, 846, W + 400, 880), P(0x8A7A66)); [c.drawRect(skia.Rect.MakeXYWH(x, 838, 44, 14), P(0x5A3A24)) for x in range(-300, W + 300, 74)]; c.drawLine(-400, 834, W + 400, 834, P(0x4A4F55, stroke=9))
    def agua(x): return niv + 13 * math.sin(x / 95 + t * 3) + 6 * math.sin(x / 38 - t * 4)
    der = 26 * max(0, t - b) ** 1.15 * 1.6
    for i in range(5):
        w = 372; x = 60 + i * (w + 18); fl = k * (1 + .1 * i); X = x + der * (1 + .28 * i); y = lerp(828, agua(X + w / 2) + 74, fl); an = fl * ((-1) ** i * (6 + 3 * i) + 4 * math.sin(t * 1.7 + i * 1.3))
        c.save(); c.translate(X + w / 2, y); c.rotate(an); col = 0x2F6F9A if i else RED
        for u in (-130, -90, 90, 130): c.drawCircle(u, -6, 21, P(0x2A2E33)); c.drawCircle(u, -6, 8, P(0x8A9298))
        c.drawRoundRect(skia.Rect.MakeLTRB(-w / 2, -176, w / 2, -18), 16, 16, P(col)); c.drawRoundRect(skia.Rect.MakeLTRB(-w / 2 - 4, -192, w / 2 + 4, -166), 12, 12, P(mix(col, DARK, .5))); c.drawRect(skia.Rect.MakeLTRB(-w / 2, -72, w / 2, -58), P(CREAM)); c.drawRect(skia.Rect.MakeLTRB(-w / 2, -46, w / 2, -18), P(DARK, .22))
        for u in range(6): c.drawRoundRect(skia.Rect.MakeXYWH(-w / 2 + 26 + u * 56, -150, 40, 56), 6, 6, P(0xF2D9A0 if t < a else 0x263A42))
        c.restore()
    if k > 0:
        xs = list(range(-400, W + 420, 20)); c.drawPath(poly([(x, agua(x) + 46) for x in xs] + [(W + 420, 1500), (-400, 1500)]), P(0, .92 if k > .5 else .8, shader=vgrad(niv, niv + 420, 0x6E8A78, 0x3F5F5C))); c.drawPath(smooth([(x, agua(x) + 46) for x in xs]), P(FOAM, .9, stroke=9)); rr = random.Random(9)
        for i in range(26): x = (rr.uniform(-300, 2300) + t * 120) % 2500 - 300; y = agua(x) + rr.uniform(70, 330); c.save(); c.translate(x, y); c.rotate(rr.uniform(-30, 30) + 6 * math.sin(t * 2 + i)); c.drawRect(skia.Rect.MakeXYWH(-40, -6, rr.uniform(50, 120), 12), P(rr.choice([0x7A4F2E, 0x5A3520, 0xB98A5A]), .85)); c.restore()
        for i in range(9): c.drawPath(smooth([(x, agua(x) + 80 + i * 32) for x in xs[::3]]), P(FOAM, .22, stroke=5, dash=((90, 120), i * 77 - t * 170)))
    c.restore()


def sismografo(c, t, d, p, q):
    """Sismógrafo que se dispara y un teléfono que no sabe a quién llamar."""
    a, b = q(p.get("detecta", d * .5)), q(p.get("llamar", d * .8)); g = sm(b - .8, b + .1, t)
    fondo(c, 0, H, 0x17404E, 0x0F2A36); r = random.Random(3)
    for i in range(12): c.drawLine(i * 176, 0, i * 176, H, P(0x3F7C88, .15, stroke=3)); c.drawLine(0, i * 100, W, i * 100, P(0x3F7C88, .15, stroke=3))
    c.save(); camara(c, lerp(1.0, 1.05, t / d)); X = lerp(1010, 640, g); c.save(); c.translate(X, 400); s = lerp(1.18, .95, g); c.scale(s, s)
    c.drawRoundRect(skia.Rect.MakeLTRB(-610, -300, 630, 330), 24, 24, P(0x050D12, .5, blur=16)); c.drawRoundRect(skia.Rect.MakeLTRB(-620, -310, 620, 310), 24, 24, P(0x7A4F2E)); c.drawRect(skia.Rect.MakeLTRB(-580, -270, 580, 270), P(CREAM)); c.save(); c.clipRect(skia.Rect.MakeLTRB(-580, -270, 580, 270))
    for i in range(26): x = 580 - ((i * 50 + t * 150) % 1250); c.drawLine(x, -270, x, 270, P(OCHRE, .45, stroke=2))
    for j, y0 in enumerate((-180, 0, 180)):
        pts = []
        for x in range(-580, 421, 4):
            u = t - (420 - x) / 150; amp = 5 + 78 * sm(a, a + .5, u) * (.65 + .35 * math.sin(u * 3)); pts.append((x, y0 + amp * (.6 * math.sin(u * 47 + j) + .4 * math.sin(u * 83 + j * 2)) * (.6 + .4 * math.sin(u * 13 + j))))
        c.drawPath(poly(pts, False), P(PETROL if j != 1 else RED, stroke=4)); x, y = pts[-1]; c.drawLine(x, y, 600, y0 - 40, P(0x3A2A22, stroke=9)); c.drawCircle(x, y, 9, P(RED))
    c.restore()
    if t > a: c.drawCircle(540, -232, 22, P(RED, .5 + .5 * math.sin(t * 12))); c.drawCircle(540, -232, 60, P(RED, .35 * (.5 + .5 * math.sin(t * 12)), blur=20))
    c.restore()
    if g > 0:
        x, y = lerp(2400, 1480, back(g)), 640; v = 5 * math.sin(t * 50) if (t * 1.1) % 1 < .5 else 0; c.save(); c.translate(x + v, y); c.scale(1.15, 1.15)
        c.drawOval(skia.Rect.MakeLTRB(-190, 120, 200, 170), P(0x050D12, .5)); c.drawPath(smooth([(-90, -70), (-120, 20), (-190, 110), (-180, 150), (180, 150), (190, 110), (120, 20), (90, -70)], True), P(RED)); c.drawCircle(0, 50, 72, P(CREAM)); c.drawCircle(0, 50, 26, P(RED))
        for i in range(10): z = i * math.pi / 5.6 + .4; c.drawCircle(52 * math.cos(z), 50 + 52 * math.sin(z), 9, P(DARK))
        au = skia.Path(); au.moveTo(-170, -70); au.cubicTo(-150, -170, 150, -170, 170, -70); c.drawPath(au, P(0xA82A22, stroke=46)); [c.drawOval(skia.Rect.MakeLTRB(z * 170 - 46, -92, z * 170 + 46, -30), P(0xA82A22)) for z in (-1, 1)]; c.restore()
        for i in range(3): z = back((t - b - i * .28) / .4) if t > b + i * .28 else 0; z and text(c, "?", 1300 + i * 170, 350 - 40 * (i % 2) + 9 * math.sin(t * 3 + i), 190 * min(1.1, max(.1, z)), OCHRE)
    c.restore()


def boya(c, t, d, p, q):
    """Sensor en el fondo, boya, satélite y aviso a la costa: la señal recorre el sistema."""
    a, b = q(p.get("sensor", d * .5)), q(p.get("avisa", d * .75)); c.save(); camara(c, lerp(1.12, 1.0, sm(0, a, t)), 960, lerp(480, 540, sm(0, a, t)))
    fondo(c, 0, 470, 0x17404E, 0x5E9AA0, 0xF4CF8E); r = random.Random(5); [c.drawCircle(r.uniform(0, W), r.uniform(0, 210), r.uniform(1, 3), P(FOAM, .7)) for _ in range(60)]; nubes(c, t, 330, FOAM, .5, 81, 6, 1.0, 9)
    xs = list(range(-200, W + 220, 18)); m = -400 + 330 * max(0, t - a + 1.5); ola = lambda x: 480 + 7 * math.sin(x / 55 + t * 2) + 3 * math.sin(x / 21 - t * 3) - 30 * math.exp(-((x - m) / 170) ** 2)
    costa = [(1420, 1300), (1480, 900), (1540, 640), (1600, 470), (1700, 430), (2200, 400), (2200, 1300)]
    c.drawPath(poly([(x, ola(x)) for x in xs] + [(W + 220, 1300), (-200, 1300)]), P(shader=vgrad(470, 1080, 0x3F97A0, 0x1B5566, 0x0B2430))); c.drawPath(smooth([(x, ola(x)) for x in xs]), P(FOAM, stroke=6))
    c.save(); c.clipRect(skia.Rect.MakeLTRB(-300, 500, 1430, 960)); rs = random.Random(2); [c.drawLine(m + dx - l, y, m + dx, y, P(0x9CE0DA, .55 * v, stroke=2 + 5 * v)) for y, dx, l, v in ((rs.uniform(510, 950), rs.gauss(0, 90), rs.uniform(40, 150), rs.uniform(.3, 1)) for _ in range(60))]; c.restore()
    c.drawPath(smooth([(-300, 1300), (-300, 985), (200, 1000), (700, 970), (1100, 1000), (1420, 960), (1500, 1300)], True), P(0x5A4632)); c.drawPath(smooth(costa, True), P(shader=vgrad(400, 1100, 0x6F8F58, 0x7E5630)))
    for x, h in ((1660, 190), (1880, 230)): palmera(c, x, 440, h, t, .1)
    for x, col in ((1720, RED), (1800, CREAM)): c.drawRect(skia.Rect.MakeXYWH(x, 372, 62, 56), P(col)); c.drawPath(poly([(x - 8, 374), (x + 31, 340), (x + 70, 374)]), P(0x7A3324))
    B = (640, ola(640)); c.save(); c.translate(*B); c.rotate(5 * math.sin(t * 1.6)); c.drawPath(poly([(-92, -6), (92, -6), (64, 44), (-64, 44)]), P(RED)); c.drawRect(skia.Rect.MakeLTRB(-98, -20, 98, 0), P(FOAM)); c.drawPath(poly([(-52, -20), (-14, -160), (14, -160), (52, -20)], False), P(OCHRE, stroke=11)); c.drawLine(-36, -80, 36, -80, P(OCHRE, stroke=8)); c.drawRect(skia.Rect.MakeLTRB(-34, -128, 34, -94), P(PETROL)); c.drawLine(0, -160, 0, -205, P(FOAM, stroke=6)); c.drawCircle(0, -210, 11, P(RED if (t * 2) % 1 < .5 else 0xFFD08A)); c.restore()
    S = (640, 958); c.drawLine(640, B[1] + 44, 760, 965, P(0xB9C4BE, .6, stroke=4)); c.drawRect(skia.Rect.MakeXYWH(S[0] - 60, S[1] - 18, 120, 34), P(OCHRE)); c.drawCircle(S[0], S[1] - 28, 26, P(CREAM)); c.drawCircle(S[0], S[1] - 28, 10, P(RED))
    T = (1130, 130); c.save(); c.translate(*T); c.rotate(-14 + 3 * math.sin(t)); [c.drawRect(skia.Rect.MakeXYWH(x, -28, 118, 56), P(0x3F7C88)) or [c.drawLine(x + i * 30, -28, x + i * 30, 28, P(FOAM, .6, stroke=3)) for i in range(5)] for x in (-172, 54)]; c.drawRect(skia.Rect.MakeLTRB(-46, -40, 46, 40), P(OCHRE)); c.drawArc(skia.Rect.MakeLTRB(-32, 26, 32, 84), 0, 180, True, P(FOAM)); c.restore()
    K = (1840, 330); c.drawLine(1840, 430, 1840, 300, P(DARK, stroke=10)); [c.drawPath(poly([(1840, 306), (1840 + z * 52, 280), (1840 + z * 52, 332)]), P(RED)) for z in (-1, 1)]
    def pulso(u, v, t0, col):
        for i in range(4):
            k = (t - t0 - i * .3) / .9
            if t > t0 + i * .3: k %= 1.5
            if 0 <= k <= 1: x, y = lerp(u[0], v[0], k), lerp(u[1], v[1], k); an = math.degrees(math.atan2(v[1] - u[1], v[0] - u[0])); c.save(); c.translate(x, y); c.rotate(an); [c.drawArc(skia.Rect.MakeLTRB(-20 - j * 18, -20 - j * 18, 20 + j * 18, 20 + j * 18), -38, 76, False, P(col, 1 - j * .3, stroke=8)) for j in range(1, 3)]; c.restore()
    pulso((640, 910), (640, 560), a, 0xFFD08A); pulso((640, 270), (1080, 160), a + 1.0, 0xFFD08A); pulso((1180, 170), (1790, 290), b, RED)
    if t > b + .8: [c.drawArc(skia.Rect.MakeLTRB(1840 - j, 306 - j, 1840 + j, 306 + j), z, 60, False, P(RED, .5 + .5 * math.sin(t * 9 - j / 20), stroke=9)) for j in (76, 104, 132) for z in (-30, 150)]
    for s_, x, y, t0, an in (("BOYA", 770, 420, .6, "l"), ("SENSOR EN EL FONDO", 730, 940, a, "l"), ("SATÉLITE", 1130, 262, a + 1, "m"), ("AVISO A LA COSTA", 1700, 540, b + .5, "m")): t > t0 and etiqueta(c, s_, x, y, back((t - t0) / .4), 40, anchor=an)
    c.restore()


def a_lo_alto(c, t, d, p, q):
    """El mar se retira y la gente sube la colina siguiendo la señal."""
    a, b = q(p.get("retira", d * .35)), q(p.get("corre", d * .5)); ret = sm(a, a + 2.2, t); g = sm(b, b + 2.5, t)
    c.save(); camara(c, lerp(1.1, 1.0, sm(0, b, t)) + .06 * sm(b + 2, d, t), lerp(860, 1010, g), lerp(600, 520, g))
    fondo(c, 0, 640, 0x8FB9B4, 0xE9DDB8, 0xF4CF8E); c.drawCircle(420, 300, 64, P(FOAM, .9)); c.drawCircle(420, 300, 120, P(FOAM, .2)); nubes(c, t, 180, FOAM, .8, 101, 6, 1.5, 11)
    def col(x): return 806 - 420 * sm(860, 1760, x) + 34 * (1 - sm(-200, 700, x)) * 3.2
    xs = list(range(-300, W + 320, 20)); c.drawPath(smooth([(900, 760), (1200, 520), (1500, 330), (1800, 250), (2300, 240), (2300, 900), (900, 900)], True), P(0x5E8C6A))
    bd = lerp(690, 40, ret); L = [x for x in xs if x <= bd]
    if len(L) > 2: c.drawPath(poly([(x, 742 + 5 * math.sin(x / 45 + t * 2)) for x in L] + [(L[-1] + 60, 1300), (-300, 1300)]), P(shader=vgrad(740, 1000, 0x3F97A0, 0x1B5566))); c.drawPath(smooth([(x, 742 + 5 * math.sin(x / 45 + t * 2)) for x in L]), P(FOAM, stroke=8))
    if t > b + 2:
        k = sm(b + 2, d, t); X = lerp(-900, 260, k); A._muro(c, X, 260 + 160 * k, t, 1, 860)
    tie = poly([(x, col(x)) for x in xs] + [(W + 320, 1400), (-300, 1400)]); c.drawPath(tie, P(shader=skia.GradientShader.MakeLinear([(500, 0), (1300, 0)], [A.argb(0xE3B468), A.argb(0x6F8F58)]))); c.save(); c.clipPath(tie, True); [c.drawPath(smooth([(x, col(x) + 40 + i * 52) for x in xs[::2]]), P(DARK, .10, stroke=15)) for i in range(7)]; c.restore()
    if ret > .3: r = random.Random(2); [A._pez(c, x, col(x) - 8 - 40 * abs(math.sin(t * 4 + x)), .6, 30 * math.sin(t * 8 + x), 0x8FB3B8) for x in (170, 300, 430)]; bote(c, 540, col(540) - 18, .9, RED, 13)
    r = random.Random(8)
    for x, h in ((820, 330), (1130, 270), (1420, 300), (1660, 250), (1880, 280)): palmera(c, x, col(x) + 8, h, t, r.uniform(-.12, .12))
    c.drawPath(smooth([(x, col(x) + 14) for x in range(700, 1900, 20)]), P(0xF2DDB4, .9, stroke=16, dash=((34, 26), 0)))
    y = col(960); c.drawRect(skia.Rect.MakeXYWH(952, y - 260, 16, 270), P(0x7A4F2E)); s = back((t - .5) / .5) if t > .5 else 0
    if s: c.save(); c.translate(960, y - 290); c.scale(s, s); c.drawRoundRect(skia.Rect.MakeLTRB(-190, -84, 190, 84), 14, 14, P(PETROL)); c.drawRoundRect(skia.Rect.MakeLTRB(-180, -74, 180, 74), 10, 10, P(FOAM, stroke=6)); text(c, "TSUNAMI", -44, -8, 58, FOAM); text(c, "ZONA ALTA", -44, 46, 42, OCHRE); flecha(c, 92, 42, 146, -34, FOAM, 1, 13); c.restore()
    for i in range(10):
        u = r.uniform(0, 1); x0 = 560 + 300 * u; x = x0 + (150 + 40 * r.random()) * max(0, t - b - .1 * i) ** 1.02; x = min(x, 1560 + 34 * i); an = t > b + .1 * i and x < 1560 + 34 * i; persona(c, x, col(x) + 12, r.uniform(74, 104), r.choice([RED, CREAM, ORANGE, PETROL, 0xB9C4BE]), t * 11 + i, 1 if an else 0, 1 if t > b else -1)
    if g > .6: k = back((t - b - 1.8) / .5) if t > b + 1.8 else 0; k and etiqueta(c, "AQUÍ ESTÁS A SALVO", 1600, 250, k, 46, barra=0x6F8F58, anchor="m")
    c.restore()


PIEZAS = {f.__name__: f for f in (placas, retirada, levantamiento, mar_abierto, muro, arrasada, calendario, tren, sismografo, boya, a_lo_alto, globo, fractura_mapa, mapa_ondas, mapa_paises)}

import piezas_ciudad  # noqa: E402  (usa las funciones de arriba)
PIEZAS.update(piezas_ciudad.PIEZAS_CIUDAD)


# ---------- rótulos y render ----------
def rotulos(c, caps, t, narr, d):
    import parallax
    for k in caps or []:
        t0 = cuando(k.get("en", k.get("at", .4)), narr, d); t1 = min(t0 + k.get("dur", 2.6), d)
        if not t0 <= t < t1: continue
        fin = k["text"].upper() if k.get("kind") in ("type", "pop", None) else f"{k.get('prefix', '')}{parallax._num(k['value'], k.get('decimals', 0))}{k.get('suffix', '')}".upper()
        A.rotulo(c, t, t0, t1, parallax._caption_text(k, t - t0).upper(), k.get("label", "").upper(), fin)


_S = None


def fotograma(esp, t, d, narr, caps=None):
    global _S
    if _S is None: _S = skia.Surface(W, H)
    c = _S.getCanvas(); c.restoreToCount(1); c.save();  # si otra pieza falló a medias, no deforma esta
    PIEZAS[esp["tipo"]](c, t, d, esp, lambda x: cuando(x, narr, d)); c.restore(); rotulos(c, caps, t, narr, d); A.papel(c)
    return _S.toarray(colorType=skia.kBGRA_8888_ColorType)


def _tarea(a):
    return np.ascontiguousarray(fotograma(*a)).tobytes()


def render(escena: dict, d: float, out: Path) -> list:
    """Escribe el clip (sin audio) y devuelve los golpes de sonido [(segundo, efecto, volumen)] de la escena."""
    esp, narr, caps = escena["anima"], escena["narration"], escena.get("captions"); n = max(2, round(d * FPS))
    ev = [(cuando(e[0], narr, d), e[1], e[2] if len(e) > 2 else .7) for e in esp.get("golpes", [])]
    fotograma(esp, d * .5, d, narr, caps)  # si la pieza está mal descrita, falla aquí y no a medio vídeo
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", str(out)], stdin=subprocess.PIPE)
    from multiprocessing import get_context
    with get_context("spawn").Pool() as pool:
        for b in pool.imap(_tarea, [(esp, i / FPS, d, narr, caps) for i in range(n)], chunksize=2): ff.stdin.write(b)
    ff.stdin.close()
    if ff.wait(): raise RuntimeError("FFmpeg falló al escribir la escena animada")
    return ev
