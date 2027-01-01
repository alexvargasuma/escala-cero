"""Más piezas para escenas animadas: terremotos en ciudades, minas, puertos y explosiones. Mismo uso que piezas.py (que las registra).
Catálogo y parámetros: docs/animacion.md."""
import math
import random

import skia

import animadas as A
from animadas import (BROWN, CREAM, DARK, FOAM, H, OCHRE, ORANGE, P, PETROL, RED, W, back, bote, lerp, mix, nubes, persona, poly, sm, smooth, text, vgrad)
from piezas import Mapa, camara, etiqueta, flecha, fondo

LADRILLO, NIEVE, HUMO = 0xA9583A, 0xE8EEF0, 0x3B3F45
R4 = skia.Rect.MakeLTRB
RW = skia.Rect.MakeXYWH


# ---------- dibujos comunes ----------
def _pop(t, t0, s=.45):
    return back((t - t0) / s) if t0 is not None and t > t0 else 0


def _bloque(c, x, base, w, h, col, luz=0.0, seed=0, refuerzo=False, tejado=False):
    """Edificio de ladrillo con ventanas; `luz` = parte de ventanas encendidas."""
    r = random.Random(seed); c.drawRect(R4(x, base - h, x + w, base), P(col)); c.drawRect(R4(x + w * .8, base - h, x + w, base), P(DARK, .22)); c.drawRect(R4(x - 6, base - h - 10, x + w + 6, base - h + 4), P(mix(col, DARK, .5)))
    if tejado: c.drawPath(poly([(x - 14, base - h), (x + 26, base - h - 62), (x + w - 26, base - h - 62), (x + w + 14, base - h)]), P(0x9C4A34)); [c.drawLine(x + 30 + n * 24, base - h - 58, x + 14 + n * 26, base - h - 4, P(DARK, .2, stroke=4)) for n in range(int((w - 40) / 26))]
    nx, ny = max(2, int(w / (60 if tejado else 46))), max(1, int(h / (88 if tejado else 62)))
    for i in range(nx):
        for j in range(ny):
            c.drawRect(RW(x + (i + .5) * w / nx - 11, base - h + 24 + j * (h - 30) / ny, 22, 30), P(0xFFD27A if r.random() < luz else mix(col, 0x0F2A36, .7)))
    if refuerzo:
        for j in range(ny): y = base - h + j * h / ny; c.drawLine(x, y, x + w, y + h / ny, P(0xB9C4BE, .8, stroke=5)); c.drawLine(x + w, y, x, y + h / ny, P(0xB9C4BE, .8, stroke=5))
        c.drawRect(R4(x, base - h, x + w, base), P(0xB9C4BE, stroke=8))


def _polvo(c, x, y, w, u, rgb=0xC9A980, seed=1, a=.5):
    """Nube de polvo que se levanta; u = segundos desde el golpe."""
    if u <= 0 or u > 5: return
    r = random.Random(seed)
    for _ in range(16): c.drawCircle(x + r.uniform(-.1, 1.1) * w + r.gauss(0, 26) * u, y - r.uniform(0, 70) * min(u, 2.4) - 8, r.uniform(20, 48) * (1 + .5 * min(u, 3)), P(rgb, a * min(1, u * 4) * max(0, 1 - u / 5)))


def _escombros(c, x, y, w, h, seed=1, col=LADRILLO):
    r = random.Random(seed); c.drawPath(poly([(x - 14, y + 4), (x + w * .15, y - h * .6), (x + w * .4, y - h), (x + w * .62, y - h * .7), (x + w * .85, y - h * .85), (x + w + 14, y + 4)]), P(mix(col, DARK, .45)))
    for _ in range(int(w / 9)):
        u = r.random(); X = x + u * w; Y = y - r.random() * h * .8 * (1 - abs(u - .5)); c.save(); c.translate(X, Y); c.rotate(r.uniform(-50, 50)); c.drawRect(RW(-13, -6, r.uniform(16, 34), 12), P(r.choice([col, mix(col, CREAM, .3), 0x8A7A66, mix(col, DARK, .3)]))); c.restore()


def _cae(c, x, base, w, h, col, t, tc, seed, luz=0.0, dur=1.1, tejado=False):
    """Edificio que se hunde a partir de tc y deja escombros."""
    k = max(0, (t - tc) / dur)
    if k > 0: _escombros(c, x, base, w, min(h * .24, 70) * min(1, k), seed, col)
    if k < 1:
        c.save(); c.clipRect(R4(x - 300, -900, x + w + 300, base)); s = random.Random(seed).choice([-1, 1]); c.translate(x + w / 2, base + h * k * k); c.rotate(s * 9 * k + (1.2 * math.sin(t * 38 + seed) if -1.5 < t - tc < 0 else 0)); c.translate(-x - w / 2, -base); _bloque(c, x, base, w, h, col, luz if t < tc - .3 else 0, seed, False, tejado)
        if t > tc - .9: c.drawPath(poly([(x + w * .3, base - h), (x + w * .45, base - h * .7), (x + w * .34, base - h * .45), (x + w * .55, base - h * .2), (x + w * .5, base)], False), P(0x120C0A, .9, stroke=7))
        c.restore()
    _polvo(c, x, base, w, t - tc, seed=seed)


def _fuego(c, x, y, s, t, seed=0):
    r = random.Random(seed); c.drawCircle(x, y - 40 * s, 120 * s, P(ORANGE, .35, blur=40 * s))
    for col, e in ((RED, 1.0), (ORANGE, .72), (0xFFD27A, .42)):
        for i in range(5):
            X = x + (i - 2) * 26 * s; h = (95 + 45 * math.sin(t * 9 + i * 1.9 + seed)) * s * e * (1 - .16 * abs(i - 2)); w = 26 * s * e + 5 * s; c.drawPath(smooth([(X - w, y), (X - w * .9, y - h * .4), (X + 7 * s * math.sin(t * 11 + i), y - h), (X + w * .9, y - h * .4), (X + w, y), (X, y + 8 * s), (X - w, y)], True), P(col))


def _humo(c, x, y, s, t, viento=60, alto=700, rgb=HUMO, seed=0, a=.8, n=34):
    r = random.Random(seed)
    for i in range(n): u = (i / n + t * .09) % 1; c.drawCircle(x + viento * u * u * 5 + r.gauss(0, 20) * s * (1 + 3 * u), y - alto * u, (26 + 120 * u) * s * r.uniform(.8, 1.2), P(mix(rgb, 0x7C8288, u * .6), a * min(1, u * 12) * (1 - u) ** .8))


def _nieva(c, t, n=150, a=.9, viento=60, seed=5):
    r = random.Random(seed)
    for _ in range(n): z = r.uniform(.4, 1.3); c.drawCircle((r.uniform(0, 2400) + viento * t * z * 3) % 2300 - 150, (r.uniform(0, 1300) + 190 * t * z) % 1250 - 80, 5.5 * z, P(FOAM, a * min(1, z)))


def _pino(c, x, y, h, rgb=0x35544B, nieve=True):
    c.drawRect(RW(x - h * .03, y - h * .16, h * .06, h * .18), P(0x5A3A24))
    for i in range(3): b, w = y - h * (.12 + .25 * i), h * (.27 - .06 * i); c.drawPath(poly([(x - w, b), (x, b - h * .42), (x + w, b)]), P(mix(rgb, DARK, .1 * (2 - i)))); nieve and c.drawPath(poly([(x - w * .42, b - h * .24), (x, b - h * .42), (x + w * .42, b - h * .24), (x + w * .1, b - h * .2)]), P(NIEVE))


def _casita(c, x, y, e, col, nieve=True, ang=0.0):
    c.save(); c.translate(x, y); c.rotate(ang); w, h = 92 * e, 62 * e; c.drawRect(R4(-w / 2, -h, w / 2, 0), P(col)); c.drawRect(R4(w * .28, -h, w / 2, 0), P(DARK, .18)); [c.drawLine(-w / 2, -h * k, w / 2, -h * k, P(DARK, .13, stroke=2 * e)) for k in (.2, .4, .6, .8)]
    c.drawRect(RW(w * .16, -h - 52 * e, 13 * e, 34 * e), P(0x7A3324)); c.drawPath(poly([(-w / 2 - 9 * e, -h), (0, -h - 44 * e), (w / 2 + 9 * e, -h)]), P(NIEVE if nieve else 0x6B3A2C)); c.drawRect(RW(-w * .34, -h * .74, w * .2, h * .36), P(0xFFD27A)); c.drawRect(RW(w * .04, -h * .62, w * .2, h * .62), P(DARK, .8)); c.restore()


def _reloj(c, x, y, R, mm):
    c.drawCircle(x + 8, y + 10, R, P(0x080C10, .45, blur=8)); c.drawCircle(x, y, R, P(PETROL)); c.drawCircle(x, y, R * .9, P(CREAM))
    for i in range(12): z = i * math.pi / 6; c.drawLine(x + R * .7 * math.cos(z), y + R * .7 * math.sin(z), x + R * .82 * math.cos(z), y + R * .82 * math.sin(z), P(PETROL, stroke=R * .05))
    for z, l, w in ((mm / 720 * 2 * math.pi, .46, .1), (mm / 60 * 2 * math.pi, .7, .06)): c.drawLine(x, y, x + R * l * math.sin(z), y - R * l * math.cos(z), P(RED if l > .5 else PETROL, stroke=R * w))
    c.drawCircle(x, y, R * .07, P(PETROL))


def _carguero(c, x, y, s, rgb=0x2E3A40, ang=0.0, corte=0.0, dir=1, franja=RED, t=0.0):
    """Barco de vapor de costado; (x, y) = centro en la línea de flotación. `corte` abre el casco y enseña la bodega."""
    c.save(); c.translate(x, y); c.rotate(ang); c.scale(s * dir, s)
    casco = poly([(-420, -86), (-396, 60), (360, 60), (440, -120), (300, -86)]); c.drawPath(casco, P(rgb)); c.save(); c.clipPath(casco, True); c.drawRect(R4(-500, 14, 500, 80), P(franja)); c.drawRect(R4(-500, -86, 500, -74), P(CREAM, .8)); c.restore()
    c.drawRect(R4(-70, -176, 130, -86), P(CREAM)); c.drawRect(R4(-40, -226, 90, -176), P(CREAM)); c.drawRect(R4(-50, -234, 100, -222), P(BROWN)); [c.drawCircle(-46 + i * 32, -130, 9, P(PETROL)) for i in range(6)]; [c.drawRect(RW(-28 + i * 30, -212, 20, 22), P(PETROL)) for i in range(4)]
    c.drawRect(R4(6, -350, 62, -226), P(0x20262A)); c.drawRect(R4(6, -326, 62, -300), P(franja))
    for m in (-270, 250): c.drawLine(m, -86, m, -350, P(BROWN, stroke=10)); c.drawLine(m, -330, m + 110, -140, P(BROWN, stroke=6)); c.drawLine(m, -330, m - 110, -140, P(BROWN, stroke=6))
    if corte > 0:
        v = R4(-372, -70, -90, 48), R4(-78, -70, 120, 48), R4(132, -70, 330, 48); c.save(); c.clipPath(casco, True)
        for r in v: m = r.centerX(); w = r.width() / 2 * min(1, corte); z = R4(m - w, r.top(), m + w, r.bottom()); c.drawRect(z, P(0x3A1F16)); c.save(); c.clipRect(z); [c.drawRoundRect(RW(r.left() + 6 + i * 30, 16 - j * 32, 26, 29), 5, 5, P((OCHRE, RED, 0xC9A777)[(v.index(r) + (i + j) % 2) % 3])) or c.drawLine(r.left() + 8 + i * 30, 30 - j * 32, r.left() + 30 + i * 30, 30 - j * 32, P(DARK, .5, stroke=3)) for i in range(10) for j in range(3)]; c.restore(); c.drawRect(z, P(CREAM, stroke=5))
        c.restore()
    c.restore()


def _mar(c, y, t, a=0x2C6470, b=0x12303C, olas=7):
    xs = range(-300, W + 320, 24); c.drawPath(poly([(x, y + 6 * math.sin(x / 70 + t * 1.8)) for x in xs] + [(W + 300, H + 300), (-300, H + 300)]), P(shader=vgrad(y, H, a, b))); c.drawPath(smooth([(x, y + 6 * math.sin(x / 70 + t * 1.8)) for x in xs]), P(FOAM, .7, stroke=5))
    for i in range(olas): c.drawPath(smooth([(x, y + 40 + i * 44 + 5 * math.sin(x / 60 + i * 2 + t * 2)) for x in xs]), P(FOAM, .22, stroke=4, dash=((80, 130), i * 67 + t * 45)))


def _colina(c, y=560, nieve=True, t=0.0, casas=26, seed=3, hum=True):
    """Ladera de ciudad portuaria con casas de madera."""
    lo = lambda x: y - 90 - 60 * math.sin(x / 420 + 1) - 34 * math.sin(x / 170); c.drawPath(smooth([(x, lo(x)) for x in range(-300, W + 340, 40)] + [(W + 320, y + 60), (-300, y + 60)], True), P(0xC7D3D6 if nieve else 0x6F8F58)); r = random.Random(seed)
    for i in range(casas): x = -40 + i * 2000 / casas + r.uniform(-20, 20); f = r.random(); Y = lerp(lo(x) + 34, y + 4, f); _casita(c, x, Y, .42 + .28 * f, r.choice([RED, 0x3F7C88, OCHRE, CREAM, 0x8A6A4A]), nieve)
    x = 1240; c.drawRect(RW(x - 17, lo(x) - 74, 34, 100), P(CREAM)); c.drawPath(poly([(x - 21, lo(x) - 74), (x, lo(x) - 158), (x + 21, lo(x) - 74)]), P(PETROL))


# ---------- mapas ----------
def lugar(c, t, d, p, q):
    """Mapa real que se acerca a un sitio y lo marca; con `radio_km`, un círculo que crece hasta esa distancia."""
    a = q(p.get("empieza", .3)); b = max(a + 1.2, q(p.get("termina", d * .45))); g = sm(a, b, t); M = Mapa(c, *(lerp(u, v, g) for u, v in zip(*p["vista"])), p.get("tono", "crema")); M.agua(); M.tierra(); o = p["en"]; m = q(p.get("marca", b - .3))
    for i, (lo, la, al, an, gi) in enumerate(p.get("islas", [])):  # islas que el mapa general no trae: lon, lat, largo y ancho en km, giro
        x, y = M.xy(lo, la); z = M.e / 111 / 2; f = [1 + .16 * math.sin(n * 2.3 + i * 1.7) + .09 * math.sin(n * 4.1 + i) for n in range(18)]; c.save(); c.translate(x, y); c.rotate(gi); J = smooth([(an * z * f[n] * math.cos(n * math.pi / 9), al * z * f[n] * math.sin(n * math.pi / 9)) for n in range(18)] + [(an * z * f[0], 0)]); c.drawPath(J, P(M.lin, .25, stroke=26)); c.drawPath(J, P(M.tie[0] if isinstance(M.tie, tuple) else M.tie)); c.drawPath(J, P(DARK, .35, stroke=3)); c.restore()
    if p.get("pais"): M.pais(p["pais"], RED, .55 * sm(a, a + .8, t) * (1 - .75 * g))
    if p.get("radio_km"):
        e = q(p.get("radio_en", b)); k = sm(e, e + 2.6, t); km = p["radio_km"] * k; x, y = M.xy(*o); R = km / 111 * M.e
        if k > 0: c.drawCircle(x, y, R, P(RED, .16)); [c.drawCircle(x, y, R * ((i / 5 + t * .25) % 1), P(RED, .6 * (1 - (i / 5 + t * .25) % 1), stroke=7)) for i in range(5)]; c.drawCircle(x, y, R, P(RED, stroke=9)); c.drawLine(x, y, x + R * .8, y - R * .6, P(FOAM, stroke=6, dash=((20, 14), 0))); etiqueta(c, f"{A.miles(km)} KM", x + R * .8 + 24, y - R * .6, 1, 64)
    for nom, lo, la in p.get("ciudades", []): x, y = M.xy(lo, la); c.drawCircle(x, y, 10, P(FOAM)); c.drawCircle(x, y, 10, P(PETROL, stroke=4)); text(c, nom, x, y - 26, 40, FOAM, sm(b - 1, b, t), "m", halo=0x103643)
    if t > m: M.foco(*o, t); x, y = M.xy(*o); etiqueta(c, p["nombre"], x - 44, y + 26, _pop(t, m), 84, anchor="r")
    if p.get("sub"): z = q(p.get("sub_en", m + .6)); x, y = M.xy(*o); etiqueta(c, p["sub"], x - 44, y + 126, _pop(t, z), 50, OCHRE, OCHRE, "r")


def _icono(c, x, y, tipo, dir, t):
    if tipo == "barco": _carguero(c, x, y, .15, dir=dir, franja=RED); return
    if tipo == "tren":
        c.save(); c.translate(x, y); c.scale(.55 * dir, .55)
        for i, col in enumerate((RED, PETROL, PETROL)): c.drawRoundRect(RW(-60 - i * 135, -62, 125, 56), 10, 10, P(col)); [c.drawCircle(-36 - i * 135 + k * 76, 0, 13, P(DARK)) for k in (0, 1)]
        c.drawRect(R4(28, -96, 50, -58), P(DARK)); c.restore(); _humo(c, x + 20 * dir, y - 50, .22, t, -30 * dir, 120, 0x9AA0A6, n=12); return
    c.save(); c.translate(x, y); c.rotate(6 * math.sin(t * 5 + x * .01)); c.drawRect(R4(-32, -30, 32, 30), P(0xC98841)); c.drawRect(R4(-32, -30, 32, 30), P(DARK, stroke=5)); c.drawRect(R4(-6, -18, 6, 18), P(RED)); c.drawRect(R4(-18, -6, 18, 6), P(RED)); c.restore()


def ruta(c, t, d, p, q):
    """Barcos, trenes o cajas que recorren un mapa. Con `rebota`, no se les deja entrar y vuelven."""
    a = q(p.get("empieza", .5)); g = sm(0, d * .7, t); M = Mapa(c, *(lerp(u, v, g) for u, v in zip(*p["vista"])), p.get("tono", "mar")); M.agua(); M.tierra(); rb = q(p.get("rebota", None))
    if p.get("pais"): M.pais(p["pais"], RED, .7 * sm(a - .3, a + .3, t) if not rb else lerp(.35, .85, sm(rb - .2, rb + .2, t)))
    v = p.get("tarda", 5.0); n = p.get("n", 5)
    for j, r in enumerate(p["rutas"]):
        x0, y0 = M.xy(*r["de"]); x1, y1 = M.xy(*r["a"]); L = math.hypot(x1 - x0, y1 - y0); cv = r.get("curva", .18); mx, my = (x0 + x1) / 2 + (y1 - y0) * cv, (y0 + y1) / 2 - (x1 - x0) * cv; B = lambda u: ((1 - u) ** 2 * x0 + 2 * u * (1 - u) * mx + u * u * x1, (1 - u) ** 2 * y0 + 2 * u * (1 - u) * my + u * u * y1)
        k = sm(a + j * .2, a + 1.6 + j * .2, t); pt = [B(i / 40 * k) for i in range(41)]
        if k > 0: c.drawPath(smooth(pt), P(0x0C2A34, .5, stroke=12)); c.drawPath(smooth(pt), P(ORANGE, stroke=7, dash=((22, 16), 0)))
        for i in range(n):
            u = (t - a - .4 - j * .2 - i * v / n) / v
            if rb: u = min(u, .8)
            elif p.get("sigue", True) and u > 0: u %= 1.0
            if not 0 < u <= 1: continue
            if rb and t > rb: u = max(0, u - (t - rb) * .32)
            X, Y = B(u); _icono(c, X, Y, p.get("icono", "caja"), 1 if x1 >= x0 else -1, t)
        x, y = M.xy(*r["de"]); c.drawCircle(x, y, 13, P(PETROL)); c.drawCircle(x, y, 13, P(FOAM, stroke=4)); r.get("nombre") and text(c, r["nombre"], x + r.get("dx", 24), y + r.get("dy", 14), 46, FOAM, 1, r.get("lado", "l"), halo=0x103643)
    D = p["destino"]; x, y = M.xy(*D["en"])
    if rb and t > rb: k = _pop(t, rb); c.drawCircle(x, y, 190 * k, P(RED, .28)); c.drawCircle(x, y, 190 * k, P(RED, stroke=16)); etiqueta(c, p.get("rebota_texto", "RECHAZADA"), x, y - 215, k, 72, anchor="m")
    c.drawCircle(x, y, 15, P(RED)); c.drawCircle(x, y, 15, P(FOAM, stroke=5)); text(c, D["nombre"], x + D.get("dx", 28), y + D.get("dy", 16), 58, FOAM, 1, D.get("lado", "l"), halo=0x103643)
    if p.get("nieve"): c.drawPaint(P(0xDDE6EA, .16)); _nieva(c, t, 220, .95, 110)


# ---------- terremoto ----------
def derrumbe(c, t, d, p, q):
    """Calle de edificios de ladrillo que se hunden uno a uno, con contador. Con `reconstruye`, crece una ciudad nueva y reforzada."""
    a, b = q(p.get("empieza", d * .4)), q(p.get("termina", d * .75)); no = p.get("noche", True); rec = p.get("reconstruye"); S = 860; te = 0 if rec else 15 * sm(a - .2, a + .3, t) * (1 - sm(b, b + 1.5, t)); c.save(); camara(c, lerp(1.14, 1.0, sm(0, b, t)), 960, lerp(600, 540, sm(0, b, t)), te, t); r = random.Random(p.get("semilla", 5))
    if no:
        fondo(c, 0, 860, 0x0B1822, 0x1D3E4C, 0x4A5A58); [c.drawCircle(r.uniform(0, W), r.uniform(0, 460), r.uniform(1, 3.4), P(FOAM, .5 + .4 * math.sin(t * 2 + i))) for i in range(90)]; c.drawCircle(1560, 190, 66, P(CREAM)); c.drawCircle(1590, 176, 60, P(0x122530))
    else: g = sm(0, d, t); fondo(c, 0, 860, 0x7FB0B4, 0xF4CF8E, 0xF0B070); c.drawCircle(1500, lerp(700, 260, g), 90, P(0xFFF0C0)); c.drawCircle(1500, lerp(700, 260, g), 190, P(0xFFF0C0, .22)); nubes(c, t, 190, FOAM, .85, 8, 6, 1.5, 12)
    L = mix(0x10242E, 0x24414A, .5) if no else 0x9DB0A0
    if p.get("piedra"): c.drawPath(smooth([(-300, S), (-100, 700), (260, 480), (560, 250), (700, 262), (1000, 520), (1500, 690), (2300, S)]), P(0x86966A))
    for i in range(0 if p.get("piedra") else 16): x = -120 + i * 135; h = r.uniform(120, 300); c.drawRect(RW(x, S - h - 60, 116, h + 80), P(L)); i % 4 == 1 and not p.get("piedra") and (c.drawRect(RW(x + 40, S - h - 220, 34, 180), P(L)), t < a and _humo(c, x + 57, S - h - 220, .4, t, 50, 260, 0x50606A if no else 0xB9C4BE, i, .4, 14))
    X = -110; i = 0
    while X < W + 80:
        w, h = (r.uniform(190, 270), r.uniform(170, 300)) if p.get("piedra") else (r.uniform(165, 235), r.uniform(230, 470)); f = r.random(); tc = a + .25 + (b - a - .6) * f
        if rec:
            _escombros(c, X, S, w, 50, i + 3); col = r.choice([0xD9C9A4, 0x7FA3A8, 0xC98B62, 0xE3D8BC]); k = sm(a + (b - a) * .8 * X / W, a + (b - a) * .8 * X / W + 1.5, t)
            if k > 0: c.save(); c.clipRect(R4(X - 20, -200, X + w + 20, S)); c.translate(0, (1 - k) * (h * 1.25 + 30)); _bloque(c, X, S, w, h * 1.25, col, .15, i, True); c.restore()
            if 0 < k < 1: x = X + w / 2; c.drawLine(x, S, x, S - h * 1.25 - 130, P(OCHRE, stroke=12)); c.drawLine(x - 80, S - h * 1.25 - 110, x + 170, S - h * 1.25 - 110, P(OCHRE, stroke=10)); c.drawLine(x + 130, S - h * 1.25 - 110, x + 130, S - h * 1.25 * k, P(DARK, stroke=4))
        else: _cae(c, X, S, w, h, r.choice([0xD9C39A, 0xC9A06A, 0xE3D2AE, 0xB98A62] if p.get("piedra") else [LADRILLO, 0x8E4A34, 0xB97048, 0x7A4433]), t, tc if f < p.get("parte", .94) else 1e9, i, .16 if no else 0, tejado=p.get("piedra", False))
        X += w + r.uniform(8, 26); i += 1
    c.drawRect(R4(-400, S, W + 400, H + 300), P(shader=vgrad(S, H, 0x2B2A2C if no else 0x8E8A72, 0x141619 if no else 0x5E5A48)))
    if rec:
        for x in range(-60, W + 100, 190): _pino(c, x, S + 60, 150, 0x4F7B4A, False)
        k = _pop(t, q(p.get("monumento", b)), .8)
        if k: c.save(); c.translate(960, S + 90); c.scale(1, min(k, 1.04)); [c.drawPath(poly([(x - 30, 0), (x - 15, -330), (x + 15, -330), (x + 30, 0)]), P(NIEVE)) or c.drawPath(poly([(x + 6, 0), (x + 4, -330), (x + 15, -330), (x + 30, 0)]), P(DARK, .18)) for x in (-90, -30, 30, 90)]; c.drawRect(R4(-190, -26, 190, 6), P(0xB9C4BE)); c.restore()
    else:
        k = sm(a, a + 1.6, t)
        if k > 0 and not p.get("piedra"):
            n = 26; pt = [(-60 + (W + 160) * i / n * k, 950 + 26 * math.sin(i * 2.1) + 12 * math.sin(i * 5.3)) for i in range(n + 1)]; an = [16 * k * (1 - abs(i / n - .5)) + 3 for i in range(n + 1)]; g = poly([(x, y - e) for (x, y), e in zip(pt, an)] + [(x, y + e) for (x, y), e in list(zip(pt, an))[::-1]]); c.drawPath(g, P(0xFF5A30, .6, blur=18)); c.drawPath(g, P(0x1A0807)); c.drawPath(poly(pt, False), P(0xFF6A2E, .8, stroke=7))
        for x in (330, 960, 1590): c.save(); c.translate(x, S + 40); c.rotate(te * .5 * math.sin(t * 9 + x) + (24 if t > b and x != 960 else 0)); c.drawLine(0, 0, 0, -210, P(0x20262A, stroke=11)); c.drawLine(0, -206, 50, -214, P(0x20262A, stroke=9)); t < a + .8 and no and (c.drawCircle(52, -200, 70, P(0xFFD27A, .35, blur=24)), c.drawCircle(52, -202, 13, P(0xFFE9A8))); c.restore()
        if p.get("fuego") and t > b - .8: g = sm(b - .8, b + .8, t); c.drawRect(R4(-400, -400, W + 400, S), P(0x8A2F16, .38 * g)); [(_humo(c, x, S - 60, .9 * g, t, 60, 800, seed=x, a=.7, n=22), _fuego(c, x, S + 10, (1.3 + .5 * (x % 3)) * g, t, x)) for x in range(70, W, 255)]
        if t > b: _polvo(c, 0, S + 40, W, min(2.6, t - b), a=.35, seed=77)
    c.restore()
    if p.get("contador"): n = p["contador"]; a - .1 < t and etiqueta(c, f"{round(n * max(0, min(1, (t - a) / (b - a))))} {p.get('unidad', 'SEGUNDOS')}", 110, 190, _pop(t, a - .1), 110)


def ladrillo(c, t, d, p, q):
    """Ciudad de fábricas y, delante, un muro de ladrillo sin refuerzo que se agrieta y se cae."""
    g0, a = q(p.get("muro", d * .55)), q(p.get("rompe", d * .8)); g = sm(g0 - .7, g0 + .5, t); fondo(c, 0, 900, 0x9C9A86, 0xE2B87A, 0xC98B52); r = random.Random(8); c.save(); camara(c, lerp(1.0, 1.16, t / d), 960, 620)
    for i in range(13):
        x = -140 + i * 175; h = r.uniform(130, 300); c.drawRect(RW(x, 900 - h, 160, h), P(mix(LADRILLO, 0x5A4A42, r.random()))); [c.drawPath(poly([(x + k * 53, 900 - h), (x + k * 53, 900 - h - 46), (x + k * 53 + 53, 900 - h)]), P(0x5A3A30)) for k in range(3)]; [c.drawRect(RW(x + 16 + k * 36, 900 - h + 34, 20, 30), P(0xFFC46A, .8)) for k in range(4)]
        if i % 2: H0 = 900 - h - r.uniform(180, 330); c.drawPath(poly([(x + 60, 900 - h), (x + 68, H0), (x + 100, H0), (x + 108, 900 - h)]), P(0x6A382A)); c.drawRect(RW(x + 64, H0 + 14, 40, 14), P(CREAM)); _humo(c, x + 84, H0, .55, t, 80, 380, 0x4A4642, i, .55, 20)
    x = 1330; [c.drawLine(x + s * 130, 900, x + s * 20, 520, P(0x2A2E33, stroke=14)) for s in (-1, 1)]; [c.drawLine(x - 120 + i * 24, 880 - i * 85, x + 105 - i * 22, 800 - i * 85, P(0x2A2E33, stroke=7)) for i in range(4)]; c.save(); c.translate(x, 510); c.rotate(t * 80); c.drawCircle(0, 0, 58, P(0x2A2E33, stroke=12)); [c.drawLine(0, 0, 54 * math.cos(z), 54 * math.sin(z), P(0x2A2E33, stroke=7)) for z in (0, 1.05, 2.09, 3.14, 4.19, 5.24)]; c.restore()
    c.drawRect(R4(-300, 895, W + 300, H + 300), P(0x4A4038))
    for k in range(4): X = (k * 420 + t * 95) % 2300 - 200; [c.drawCircle(X + s * 44, 965, 34, P(DARK, stroke=7)) for s in (-1, 1)]; c.drawPath(poly([(X - 44, 965), (X - 10, 915), (X + 34, 915), (X + 44, 965)], False), P(RED if k % 2 else PETROL, stroke=7)); persona(c, X - 8, 968, 150, (0x4F6B7A, 0x6B7A5A)[k % 2], t * 7 + k, .6)
    c.restore()
    if g > 0:
        u = max(0, t - a); tem = 9 * sm(a - .5, a, t); c.save(); c.translate(tem * math.sin(t * 61), (1 - g) * 1150); c.drawRect(R4(210, 116, W - 210, H + 60), P(0xCDBB98) if u < .4 else P(0x241814, 0)); bw, bh = 150, 74; rr = random.Random(4)
        for j in range(13):
            for i in range(-1, 11):
                x = 210 + i * bw + (j % 2) * bw / 2; y = 116 + j * bh; q0 = rr.random(); cx = 960 + 190 * math.sin(j * 1.3); dist = abs(x + 75 - cx) / 900; s = max(0, u - dist * 1.5 - (12 - j) * .02 - q0 * .3); x0, x1 = max(x + 4, 212), min(x + bw - 4, W - 212); col = mix(LADRILLO, (0x7E3E2A, 0xC47A52)[rr.random() < .5], .6 * rr.random())
                if x1 - x0 < 12: continue
                Y = y + 900 * s * s; 
                if Y > H + 100: continue
                c.save(); c.translate((x0 + x1) / 2 + 60 * s * (q0 - .5), Y + bh / 2); c.rotate(160 * s * (q0 - .5)); c.drawRect(R4(-(x1 - x0) / 2, -bh / 2 + 4, (x1 - x0) / 2, bh / 2 - 4), P(col)); c.drawRect(R4(-(x1 - x0) / 2, bh / 2 - 14, (x1 - x0) / 2, bh / 2 - 4), P(DARK, .22)); c.restore()
        k = sm(a - .7, a + .15, t)
        if 0 < k and u < .6: pt = [(960 + 190 * math.sin(j * 1.3) + (40 if j % 2 else -30), 116 + j * bh) for j in range(int(13 * k) + 1)]; len(pt) > 1 and (c.drawPath(poly(pt, False), P(0x120806, stroke=17)), c.drawPath(poly(pt, False), P(0xFF7A45, .5, stroke=5)))
        u and _polvo(c, 300, 1000, 1300, u, seed=5, a=.6); c.restore(); etiqueta(c, p.get("texto", "LADRILLO SIN REFORZAR"), 960, 96, _pop(t, g0 + .3) * (u < 2), 58, anchor="m")


def pozo(c, t, d, p, q):
    """Pozo en corte: el agua sube y baja sola."""
    a = q(p.get("empieza", d * .35)); g = sm(a - .6, a + .4, t); c.save(); camara(c, lerp(1.2, 1.0, sm(0, a, t)), 960, lerp(440, 540, sm(0, a, t))); fondo(c, 0, 420, 0x7FB0B4, 0xF4CF8E); c.drawCircle(400, 170, 60, P(FOAM, .9)); nubes(c, t, 140, FOAM, .8, 14, 6, 1.4, 10)
    c.drawPath(smooth([(-300, 420), (200, 300), (700, 360), (1200, 280), (1700, 340), (2300, 300), (2300, 460), (-300, 460)], True), P(0x7F9A5C)); [_casita(c, x, 408, 1.25, col, False) for x, col in ((230, LADRILLO), (420, 0xB97048), (1600, 0x8E4A34), (1790, LADRILLO))]
    c.drawRect(R4(-400, 400, W + 400, H + 400), P(shader=vgrad(400, H + 40, 0xB98A4C, 0x7E5630, 0x3E2418))); r = random.Random(6)
    for i in range(5): c.drawPath(smooth([(x, 500 + i * 125 + 18 * math.sin(x / 200 + i * 2)) for x in range(-300, W + 340, 60)]), P((0x94602F, 0x5E3A22)[i % 2], .55, stroke=26))
    for _ in range(70): c.drawOval(RW(r.uniform(-100, W + 60), r.uniform(450, H), r.uniform(16, 60), r.uniform(10, 30)), P(0x4A2E1E, .4))
    n = 790 - g * (190 * math.sin((t - a) * 1.25) + 60 * math.sin((t - a) * 2.9)); c.drawRect(R4(690, 330, 1230, 1300), P(0x8A7A66)); [c.drawRect(RW(690 + (j % 2) * 24 + s * 456, 400 + j * 44, 60, 38), P((0x9C8C76, 0x75674F)[(j + s) % 2])) for j in range(20) for s in (0, 1)]; c.drawRect(R4(774, 330, 1146, 1300), P(shader=vgrad(330, 1050, 0x2A201C, 0x0F1A20)))
    xs = range(774, 1147, 12); w = lambda x: n + 7 * math.sin(x / 26 + t * 5) + 4 * g * math.sin(x / 11 - t * 9); c.drawPath(poly([(x, w(x)) for x in xs] + [(1146, 1300), (774, 1300)]), P(shader=vgrad(n, n + 420, 0x4AA3A9, 0x174552))); c.drawPath(smooth([(x, w(x)) for x in xs]), P(FOAM, stroke=8)); [c.drawCircle(800 + (i * 79) % 330, n + 40 + (i * 97 - t * 130) % 480, 5 + i % 5, P(FOAM, .45, stroke=3)) for i in range(14)]
    c.drawRect(R4(670, 330, 1250, 400), P(0x9C8C76)); c.drawRect(R4(770, 330, 1150, 400), P(0x2A201C)); c.drawRect(R4(670, 318, 1250, 342), P(0xB9A78A)); [c.drawRect(R4(x, 110, x + 24, 330), P(BROWN)) for x in (690, 1206)]; c.drawPath(poly([(640, 122), (960, 24), (1280, 122)]), P(0x7A3324)); c.drawLine(700, 170, 1220, 170, P(0x5A3A24, stroke=20)); c.drawLine(960, 170, 960, n - 70 if n < 900 else 830, P(0xD9C39A, stroke=6)); c.drawPath(poly([(918, n - 74), (1002, n - 74), (988, n + 4), (932, n + 4)]), P(0x5E6A70))
    for x, col, f in ((560, RED, 1), (470, PETROL, 1), (1370, OCHRE, -1), (1470, 0x6B7A5A, -1)): persona(c, x, 410, 190, col, .3 * math.sin(t + x), .4, f, .55 * sm(a, a + .5, t) * (.6 + .4 * math.sin(t * 3 + x)))
    if g > .5: v = math.cos((t - a) * 1.25); s = 1 if v > 0 else -1; flecha(c, 1330, 800 + 100 * s, 1330, 800 - 100 * s, RED if s > 0 else OCHRE, min(1, abs(v) * 3), 20); etiqueta(c, "SUBE" if s > 0 else "BAJA", 1390, 826, 1, 76, barra=RED if s > 0 else OCHRE)
    c.restore()


def luces(c, t, d, p, q):
    """Destellos en el cielo nocturno y un zumbido que sale de la tierra."""
    a, b = q(p.get("destellos", d * .25)), q(p.get("zumbido", d * .55)); c.save(); camara(c, lerp(1.0, 1.1, t / d), 960, 560, 3 * sm(b, b + .5, t), t); fondo(c, 0, 840, 0x07111C, 0x14303E, 0x2F4650); r = random.Random(9); [c.drawCircle(r.uniform(-60, W), r.uniform(-40, 560), r.uniform(1, 3.4), P(FOAM, .8 * r.random())) for _ in range(150)]
    for i, (x, col) in enumerate(((330, 0x7FD6E8), (760, 0xE98AC0), (1150, 0x8FE0A8), (1540, 0xF2C46A), (980, 0xA9A0F0))):
        u = t - a - i * .55; f = max(0, math.sin(u * (2.0 + .3 * i))) ** 3 * sm(0, .3, u)
        if f > .02:
            for w, al in ((300, .28), (150, .4), (56, .7)): c.drawPath(smooth([(x - w * .3, 800), (x - w * .7, 420), (x - w * .9, 60), (x, -30), (x + w * .9, 90), (x + w * .6, 430), (x + w * .3, 800)], True), P(col, al * f, blur=w * .22))
            c.drawPath(poly([(x, 40), (x + 50, 210), (x - 30, 350), (x + 40, 520), (x, 760)], False), P(FOAM, .75 * f, stroke=6, blur=3)); c.drawRect(R4(-200, 0, W + 200, 860), P(col, .07 * f))
    X = -60; i = 0
    while X < W + 60: w, h = r.uniform(120, 210), r.uniform(120, 330); _bloque(c, X, 840, w, h, mix(0x3A2A2A, 0x1C2A32, r.random()), .22, i); X += w + 8; i += 1
    c.drawRect(R4(-300, 836, W + 300, H + 300), P(shader=vgrad(836, H + 60, 0x3A2A20, 0x160E0C)))
    if t > b:
        for k in range(6): u = ((t - b) * .55 + k / 6) % 1; c.drawArc(R4(960 - 1250 * u, 1180 - 480 * u, 960 + 1250 * u, 1180 + 480 * u), 180, 180, False, P(ORANGE, .85 * (1 - u) * sm(b, b + .6, t), stroke=15))
    for x, col in ((560, CREAM), (650, RED), (1330, OCHRE)): persona(c, x, 930, 150, col, .2 * math.sin(t), .3, 1 if x < 900 else -1, .7 * sm(a, a + .6, t) * (x != 560))
    c.restore()


def hipocentro(c, t, d, p, q):
    """Corte del terreno: la rotura en el fondo y las ondas que suben hasta la ciudad."""
    a, b = q(p.get("rompe", 1.0)), q(p.get("llega", d * .5)); fx, fy, S = 700, 960, 420; te = 17 * sm(b, b + .4, t) * (1 - .45 * sm(b + 1.5, b + 4, t)); c.save(); camara(c, lerp(1.3, 1.0, sm(0, b - .3, t)), lerp(780, 960, sm(0, b - .3, t)), lerp(760, 540, sm(0, b - .3, t)), te * .35, t)
    fondo(c, 0, S, 0x0B1822, 0x274552, 0x5F6A60); r = random.Random(2); [c.drawCircle(r.uniform(0, W), r.uniform(-60, 250), r.uniform(1, 3), P(FOAM, .7)) for _ in range(70)]; g = lambda x: S + te * 1.5 * math.sin(x / 90 - t * 13)
    xs = list(range(-300, W + 320, 20)); c.drawPath(poly([(x, g(x)) for x in xs] + [(W + 300, 1500), (-300, 1500)]), P(shader=vgrad(S, H + 60, 0xA9743C, 0x6E4028, 0x2E1614))); des = 34 * sm(a, a + .3, t)
    for i, col in enumerate((0xC98841, 0x7E4B2A, 0xB0713A, 0x5A3020, 0x8A4F2C)):
        for z in (0, 1): c.drawPath(poly([(x, g(x) * .15 + S * .85 + 80 + i * 122 + (des if z else -des * .5)) for x in (range(-300, 820 + i * -30, 20) if not z else range(820 + i * -30, W + 320, 20))], False), P(col, .8, stroke=34))
    F = [(870, S + 20), (820, 560), (842, 660), (770, 780), (780, 860), (fx, fy), (650, 1080), (600, 1200)]; k = sm(a, a + .5, t); c.drawPath(poly(F, False), P(0x120806, stroke=12)); k and (c.drawPath(poly(F, False), P(0xFF5A30, .7 * k, stroke=30, blur=14)), c.drawPath(poly(F, False), P(0xFFD08A, k, stroke=7)))
    if t > a:
        c.save(); c.clipPath(poly([(x, g(x)) for x in xs] + [(W + 300, 1500), (-300, 1500)]), True); v = 545 / max(.8, b - a)
        for i in range(14): R = (t - a - i * .33) * v; 0 < R < 2300 and c.drawCircle(fx, fy, R, P(FOAM if i % 3 else ORANGE, .8 * max(0, 1 - R / 1700), stroke=13 - (i % 3) * 3))
        c.restore(); c.drawCircle(fx, fy, 60 + 14 * math.sin(t * 14), P(0xFFD08A, .8, blur=20)); c.drawCircle(fx, fy, 22, P(RED)); c.drawCircle(fx, fy, 22, P(FOAM, stroke=5))
    X = 90; i = 0
    while X < W + 40:
        w, h = r.uniform(95, 160), r.uniform(110, 260); y = g(X + w / 2) + 6; c.save(); c.translate(X + w / 2, y); c.rotate(te * .55 * math.sin(t * 12 + i * 1.7)); _bloque(c, -w / 2, 0, w, h, r.choice([LADRILLO, 0x8E4A34, 0x7A4433]), .2 if t < b else .05, i); c.restore(); X += w + r.uniform(14, 40); i += 1
    if t > b: [persona(c, 200 + k * 260 + 18 * math.sin(t * 9 + k), g(200 + k * 260) + 20, 92, (RED, CREAM, OCHRE)[k % 3], t * 16 + k, 1, -1 if k % 2 else 1, .8) for k in range(7)]
    c.restore()


def mina(c, t, d, p, q):
    """Corte de una mina: arriba cae la ciudad; abajo los túneles aguantan y los mineros suben."""
    a, b = q(p.get("tiembla", d * .3)), q(p.get("salen", d * .65)); S = 300; te = 14 * sm(a, a + .3, t) * (1 - sm(a + 2.5, a + 4, t)); c.save(); camara(c, lerp(1.22, 1.0, sm(0, a + 1, t)), 960, lerp(680, 540, sm(0, a + 1, t)), te * .5, t); fondo(c, 0, S, 0x14303E, 0x5F6A60, 0xC98B52); r = random.Random(12)
    X = -60; i = 0
    while X < W + 60:
        w, h = r.uniform(100, 170), r.uniform(80, 170)
        if not 1180 < X + w / 2 < 1500: _cae(c, X, S, w, h, r.choice([LADRILLO, 0x8E4A34, 0x7A4433]), t, a + .3 + 2.6 * r.random(), i, .15)
        X += w + 14; i += 1
    c.drawRect(R4(-400, S, W + 400, H + 400), P(shader=vgrad(S, H + 60, 0x7E5630, 0x3E2A22, 0x17120F)))
    for i in range(6): c.drawPath(smooth([(x, 380 + i * 128 + 20 * math.sin(x / 230 + i)) for x in range(-300, W + 340, 60)]), P((0x15110F, 0x5E4030)[i % 2], .55, stroke=30))
    P0 = 1340; T = (500, 730, 960)
    c.drawRect(R4(P0 - 62, S - 6, P0 + 62, 1010), P(0x0E0B0A)); [c.drawRect(R4(P0 + s * 62 - 8, S - 6, P0 + s * 62 + 8, 1010), P(0x6B4A2E)) for s in (-1, 1)]; [c.drawLine(P0 - 22, y, P0 + 22, y, P(0xB98A5A, stroke=7)) for y in range(S + 10, 1000, 34)]; [c.drawLine(P0 + s * 22, S - 30, P0 + s * 22, 1000, P(0xB98A5A, stroke=8)) for s in (-1, 1)]
    for j, y in enumerate(T):
        c.drawRoundRect(R4(120 + j * 40, y - 118, P0 - 40, y + 16), 26, 26, P(0x0E0B0A)); [c.drawPath(poly([(x, y + 14), (x + 8, y - 108), (x + 104, y - 108), (x + 112, y + 14)], False), P(0x7A5230, stroke=13)) for x in range(180 + j * 40, P0 - 160, 210)]; c.drawLine(140 + j * 40, y + 12, P0 - 50, y + 12, P(0x8A9298, stroke=5))
        c.drawCircle(150 + j * 40, y - 40, 60, P(0x1A1614)); [c.drawCircle(130 + j * 40 + r.uniform(0, 90), y - r.uniform(0, 80), r.uniform(8, 20), P(0x2E2A2A)) for _ in range(16)]
    [c.drawLine(P0 + s * 120, S, P0 + s * 16, S - 250, P(0x20262A, stroke=13)) for s in (-1, 1)]; [c.drawLine(P0 - 100 + i * 28, S - 40 - i * 62, P0 + 100 - i * 28, S - 40 - i * 62, P(0x20262A, stroke=7)) for i in range(4)]; c.save(); c.translate(P0, S - 252); c.rotate(t * 90 * (t > b)); c.drawCircle(0, 0, 44, P(0x20262A, stroke=10)); [c.drawLine(-42 * math.cos(z), -42 * math.sin(z), 42 * math.cos(z), 42 * math.sin(z), P(0x20262A, stroke=6)) for z in (0, 1.05, 2.1)]; c.restore()
    if t > a: [c.drawCircle(200 + (k * 137) % 1100, T[k % 3] - 110 + 118 * (((t - a) * 1.3 + k * .17) % 1), 4 + k % 5, P(0xB98A5A, .8 * (1 - sm(a + 4, a + 5, t)))) for k in range(26)]
    for k in range(15):
        y = T[k % 3]; x0 = P0 - 170 - 62 * (k // 3) - r.uniform(0, 30); u = t - b - .3 * (k // 3) - .12 * (k % 3); dist = max(0, u) * 230; x = min(P0, x0 + dist); sub = max(0, dist - (P0 - x0)); Y = y + 6 - sub * .9; m = u > 0
        if Y < S - 4: x = P0 + 90 + 48 * (k % 9) + 0; Y = S + 4; m = False
        c.drawPath(poly([(x + 12, Y - 88), (x + 190, Y - 140), (x + 190, Y - 20)]), P(0xFFE9A8, .20, blur=10)) if x < P0 else c.drawCircle(x, Y - 92, 44, P(0xFFE9A8, .3, blur=14)); persona(c, x, Y, 92, (0x5E7F8A, 0x8A6A4A, 0x6B7A5A)[k % 3], t * (11 if m else 2) + k, 1 if m else .15, 1, .9 if x >= P0 and Y < y else 0); c.drawArc(RW(x - 12, Y - 108, 26, 26), 180, 180, True, P(OCHRE)); c.drawCircle(x + 10, Y - 96, 6, P(0xFFF6D0))
    c.restore(); etiqueta(c, p.get("texto", "10.000 MINEROS"), 110, 1000, _pop(t, q(p.get("texto_en", .6))), 78)


def servicios(c, t, d, p, q):
    """Cuatro servicios que se apagan cuando la voz los nombra: luz, agua, teléfonos y carretera."""
    fondo(c, 0, H, 0x6E6A5E, 0xC99A62, 0xE9C48A); c.drawCircle(960, 640, 210, P(0xFFE2A8, .55)); r = random.Random(3); [_escombros(c, x, 1080, 260, r.uniform(90, 190), int(x) + 400, 0x6B4A3C) for x in range(-100, W, 230)]; [_polvo(c, x, 900, 500, 1.8 + .6 * math.sin(t * .4 + x), 0xB9A78A, x + 9, .3) for x in (0, 500, 1000, 1500)]
    for i, z in enumerate(p["en"]):
        e = q(z); x = 330 + i * 420; k = _pop(t, .15 + i * .15, .6); of = t > e
        if not k: continue
        c.save(); c.translate(x, 470 + 7 * math.sin(t * 1.6 + i)); c.scale(k, k); of and t < e + .4 and c.rotate(5 * math.sin(t * 70)); c.drawRoundRect(R4(-178, -238, 190, 250), 24, 24, P(0x080C10, .4, blur=14)); c.drawRoundRect(R4(-184, -244, 184, 244), 24, 24, P(0x33393C if of else PETROL)); c.drawRoundRect(R4(-170, -230, 170, 230), 18, 18, P(FOAM, .6, stroke=5)); f = 0x8A9298 if of else CREAM
        if i == 0:
            if not of: c.drawCircle(0, -40, 150, P(0xFFD27A, .5, blur=34))
            c.drawCircle(0, -50, 92, P(0x7C8288 if of else 0xFFD27A)); c.drawRect(R4(-38, 26, 38, 100), P(f)); [c.drawLine(-38, 46 + j * 20, 38, 46 + j * 20, P(DARK, stroke=6)) for j in range(3)]; c.drawPath(poly([(-28, -20), (-14, -66), (0, -30), (14, -66), (28, -20)], False), P(DARK, stroke=7))
        elif i == 1:
            c.drawPath(poly([(-130, -90), (40, -90), (90, -40), (90, 0)], False), P(f, stroke=54)); c.drawLine(-40, -110, -40, -170, P(f, stroke=20)); c.drawLine(-90, -172, 10, -172, P(RED, stroke=24))
            if not of: [c.drawOval(RW(76, 40 + ((t * 320 + j * 55) % 170), 28, 42), P(0x7FC6D0)) for j in range(3)]
        elif i == 2:
            c.drawPath(smooth([(-70, -50), (-94, 20), (-130, 96), (-120, 122), (120, 122), (130, 96), (94, 20), (70, -50)], True), P(f)); c.drawCircle(0, 44, 50, P(0x33393C if of else PETROL)); c.drawCircle(0, 44, 18, P(f)); y = -92 + (0 if of else 6 * math.sin(t * 50)); au = skia.Path(); au.moveTo(-122, y + 26); au.cubicTo(-110, y - 50, 110, y - 50, 122, y + 26); c.drawPath(au, P(f, stroke=38))
        else:
            c.drawPath(poly([(-150, 190), (-34, -160), (34, -160), (150, 190)]), P(0x20262A)); [c.drawLine(0, 170 - j * 80, 0, 130 - j * 80, P(OCHRE, stroke=10 - 1.5 * j)) for j in range(4)]; of and _escombros(c, -110, 90, 220, 120, 4)
        if of: s = _pop(t, e, .3); c.drawLine(-130 * s, -190 * s, 130 * s, 190 * s, P(RED, stroke=26)); c.drawLine(130 * s, -190 * s, -130 * s, 190 * s, P(RED, stroke=26))
        c.restore(); text(c, ("LUZ", "AGUA", "TELÉFONO", "CARRETERAS")[i], x, 792, 60, FOAM, 1, halo=0x2A2018)


def replica(c, t, d, p, q):
    """Registro sísmico de un día: el golpe de la madrugada y, horas después, otro casi igual."""
    a = q(p.get("segundo", d * .4)); L = p.get("textos", ["MADRUGADA", "TARDE"]); fondo(c, 0, H, 0x2B1A18, 0x120C0E); c.save(); camara(c, lerp(1.08, 1.0, sm(0, a, t)), 960, 540, 11 * sm(a, a + .2, t) * (1 - sm(a + 2.4, a + 4, t)), t); c.drawRect(R4(110, 170, 1810, 900), P(CREAM)); c.save(); c.clipRect(R4(110, 170, 1810, 900))
    [c.drawLine(x, 170, x, 900, P(OCHRE, .4, stroke=3)) for x in range(110, 1811, 68)]; [c.drawLine(110, y, 1810, y, P(OCHRE, .4, stroke=3)) for y in range(170, 901, 66)]
    cab = lerp(250, 1235, sm(.2, a, t)) if t < a else min(1790, 1235 + 95 * (t - a)); E = lambda x: 9 + 250 * math.exp(-(max(0, x - 330)) / 130) * (x > 330) + 230 * math.exp(-(max(0, x - 1240)) / 190) * (x > 1240); pt = [(x, 535 + E(x) * (.6 * math.sin(x * .62) + .4 * math.sin(x * 1.13)) * (.7 + .3 * math.sin(x * .21))) for x in [110 + i * 2.5 for i in range(int((cab - 110) / 2.5))]]
    z = [u for u in pt if u[0] <= 1240]; c.drawPath(poly(z, False), P(PETROL, stroke=5)); w = [u for u in pt if u[0] >= 1238]; len(w) > 1 and c.drawPath(poly(w, False), P(RED, stroke=7)); c.restore(); pt and (c.drawLine(pt[-1][0], pt[-1][1], pt[-1][0] + 60, 120, P(0x20262A, stroke=13)), c.drawCircle(*pt[-1], 13, P(RED)))
    etiqueta(c, L[0], 330, 860, _pop(t, .7), 58, barra=PETROL); etiqueta(c, L[1], 1240, 860, _pop(t, a + .2), 70); c.restore()


def paracaidas(c, t, d, p, q):
    """Aviones que lanzan cajas de ayuda sobre una ciudad en ruinas."""
    a = q(p.get("empieza", d * .35)); c.save(); camara(c, lerp(1.0, 1.08, t / d), 960, lerp(700, 520, sm(0, a, t))); fondo(c, 0, 900, 0x6FA3AC, 0xCFD8C4, 0xE9C48A); nubes(c, t, 260, FOAM, .9, 5, 7, 1.7, 14); nubes(c, t, 470, FOAM, .5, 6, 6, 1.1, 8); r = random.Random(21)
    for i in range(14): x = -100 + i * 160; h = r.uniform(70, 210); c.drawPath(poly([(x, 880), (x, 880 - h), (x + 40, 880 - h * .7), (x + 70, 880 - h * .9), (x + 120, 880 - h * .4), (x + 140, 880)]), P(0x8A7464))
    c.drawRect(R4(-300, 870, W + 300, H + 300), P(shader=vgrad(870, H, 0x9A8468, 0x5E4A3A))); [_escombros(c, x, 1000, 240, r.uniform(50, 110), int(x) + 999) for x in range(-80, W, 270)]
    for i in range(3):
        T = a - 1.2 + i * 1.7; X = -350 + 430 * max(0, t - T); y = 170 + 85 * (i % 2)
        if t < T: continue
        for j in range(5):
            tj = T + 1.15 + j * .75; u = t - tj; xc = -350 + 430 * (tj - T) + 26 * u
            if u <= 0 or xc > 2100: continue
            yc = min(960 + 20 * (j % 3), y + 40 + 105 * u + 60 * min(u, .5)); ab = sm(.3, .8, u) * (1 if yc < 950 else 0); c.save(); c.translate(xc, yc); c.rotate(7 * math.sin(t * 2 + j + i) * (ab > 0))
            if ab: c.drawPath(smooth([(-74 * ab, -110), (-60 * ab, -168), (0, -196), (60 * ab, -168), (74 * ab, -110), (0, -128), (-74 * ab, -110)], True), P((RED, CREAM, OCHRE)[(i + j) % 3])); [c.drawLine(k * 72 * ab, -114, k * 20, -28, P(DARK, .8, stroke=3)) for k in (-1, -.3, .3, 1)]
            c.drawRect(R4(-30, -30, 30, 26), P(0xB97F45)); c.drawRect(R4(-30, -30, 30, 26), P(DARK, stroke=4)); c.drawRect(R4(-5, -20, 5, 16), P(RED)); c.drawRect(R4(-18, -7, 18, 3), P(RED)); c.restore()
        c.save(); c.translate(X, y); c.scale(1.15, 1.15); c.drawPath(smooth([(-190, -10), (-60, -40), (120, -36), (186, -4), (120, 28), (-60, 24), (-190, -10)], True), P(0x5E7352)); c.drawPath(poly([(-176, -12), (-206, -100), (-160, -100), (-112, -22)]), P(0x4A5C42)); c.drawPath(poly([(50, -6), (-60, 62), (-16, 62), (100, 0)]), P(0x4A5C42)); [c.drawCircle(90 - k * 34, -14, 8, P(0x20363E)) for k in range(6)]; [c.drawOval(RW(60 - k * 60, 34 + k * 16 - 52, 10, 70), P(FOAM, .4)) for k in range(2)]; c.restore()
    for k in range(9): persona(c, 180 + k * 205, 1030, 120, (RED, CREAM, OCHRE, PETROL)[k % 4], t * 3 + k, .3, 1, .9 * sm(a + .5, a + 1.2, t) * (.7 + .3 * math.sin(t * 5 + k)))
    c.restore()


def dos_edificios(c, t, d, p, q):
    """El mismo temblor en dos edificios: el frágil se hunde y el reforzado aguanta."""
    a, b = q(p.get("tiembla", d * .3)), q(p.get("cae", d * .5)); S = 850; te = 16 * sm(a, a + .4, t) * (1 - sm(b + 2.2, b + 3.6, t)); fondo(c, 0, S, 0x3F7C88, 0xE9C48A); nubes(c, t, 180, FOAM, .7, 44, 6, 1.4, 10); c.save(); c.translate(te * .5 * math.sin(t * 60), 0); c.drawRect(R4(-300, S, W + 300, H + 60), P(shader=vgrad(S, H, 0x7E5630, 0x3E2418)))
    if te > .5: [c.drawPath(smooth([(x, S + 60 + j * 60 + te * 1.4 * math.sin(x / 80 - t * 15 + j)) for x in range(-100, W + 120, 30)]), P(ORANGE, .7 - .2 * j, stroke=9)) for j in range(3)]
    _cae(c, 330, S, 420, 600, LADRILLO, t, b, 7, .1, 1.5); an = te * .12 * math.sin(t * 11); c.save(); c.translate(1380, S); c.skew(-an * .03, 0); _bloque(c, -210, 0, 420, 600, 0x7FA3A8, .3, 9, True); c.restore(); c.restore(); L = p.get("textos", ["SIN REFORZAR", "REFORZADO"]); etiqueta(c, L[0], 540, 980, _pop(t, .5), 62, anchor="m"); etiqueta(c, L[1], 1380, 980, _pop(t, .8), 62, barra=0x4F9B6A, anchor="m")
    k = _pop(t, b + 2)
    if k: c.save(); c.translate(1380, 140); c.scale(k, k); c.drawCircle(0, 0, 66, P(0x4F9B6A)); c.drawPath(poly([(-30, 2), (-8, 26), (34, -24)], False), P(FOAM, stroke=16)); c.restore()


def rejilla(c, t, d, p, q):
    """Pictograma: cada figura vale lo que diga `clave`; los grupos se encienden (o caen) cuando la voz da la cifra."""
    ic = p.get("icono", "casa"); G = p["grupos"]; n = p.get("total", sum(g["n"] for g in G)); co = p.get("cols", 20); fi = math.ceil(n / co); fondo(c, 0, H, *(p.get("fondo") and [int(z, 16) for z in p["fondo"]] or [0x17404E, 0x0F2A36])); an, al = 1640 / co, min(1640 / co * 1.15, 700 / fi); x0, y0 = 140 + an / 2, 250 + al / 2; e = min(an, al) / 100; ini = 0; est = []
    for g in G: a = q(g["en"]); dur = g.get("dura", 1.8); est += [(a + dur * i / g["n"], int(g.get("color", "D63A2F"), 16)) for i in range(g["n"])]
    p.get("nieve") and _nieva(c, t, 90, .35); c.save(); camara(c, lerp(1.0, 1.04, t / d))
    for i in range(n):
        x, y = x0 + (i % co) * an, y0 + (i // co) * al; tc, col = est[i] if i < len(est) else (1e9, 0); on = t > tc; k = min(1, max(0, (t - tc) / .4)); a0 = sm(0, .3, t - .02 * (i % co) - .03 * (i // co)); c.save(); c.translate(x, y); c.scale(e * a0 * (.8 if ic == "casa" else 1), e * a0 * (.8 if ic == "casa" else 1))
        if ic == "casa":
            if k < 1: c.save(); c.clipRect(R4(-60, -70, 60, 40)); c.translate(0, 95 * k * k); c.rotate(12 * k); _bloque(c, -34, 40, 68, 88, CREAM, 0, i); c.restore()
            if k > 0: _escombros(c, -40, 40, 80, 40 * k, i, col); _polvo(c, -30, 40, 60, (t - tc) * 1.6, seed=i, a=.3)
        elif ic == "vela":
            c.drawRect(R4(-13, -8, 13, 42), P(CREAM if on else 0x3A4A52))
            if on: f = 1 + .15 * math.sin(t * 9 + i); c.drawCircle(0, -26, 34, P(ORANGE, .35 * k, blur=12)); c.drawPath(smooth([(-9, -14), (-8, -28), (0, -50 * f), (8, -28), (9, -14), (0, -8), (-9, -14)], True), P(0xFFD27A, k))
        else: s = 1 + .3 * math.sin(math.pi * k); c.scale(s, s); f = mix(p.get("base", 0x7F939A), col, k); c.drawCircle(0, -34, 14, P(f)); c.drawRoundRect(R4(-19, -16, 19, 42), 15, 15, P(f))
        c.restore()
    c.restore(); X = 140
    for g in G:
        a = q(g["en"]); dur = g.get("dura", 1.8)
        if t > a: v = g["hasta"] * min(1, (t - a) / dur); s, w = (f"{g.get('antes', '')}{A.miles(z)}{g.get('texto', '')}" for z in (v, g["hasta"])); etiqueta(c, s, X, 190, _pop(t, a), 88, barra=int(g.get("color", "D63A2F"), 16)); X += A.font(88).measureText(w) + 160
    p.get("clave") and text(c, p["clave"], W - 140, 1030, 38, FOAM, .85 * sm(.4, 1, t), "r")


# ---------- volcán ----------
def volcan(c, t, d, p, q):
    """Volcán sobre una ciudad costera. modo: «nube» (la nube ardiente baja y la cubre), «corte» (el magma empuja por dentro),
    «lodo» (una avalancha entra en una fábrica) o «vigilado» (hoy, con sensores)."""
    m = p.get("modo", "nube"); a, b = q(p.get("empieza", d * .3)), q(p.get("llega", d * .6)); S = 800; CX = {"nube": 620, "corte": 960, "lodo": 380, "vigilado": 1250}[m]; top = 170 if m != "lodo" else -60; g = sm(a, b, t); r = random.Random(13)
    cono = lambda x: S - (S - top) * math.exp(-(abs(x - CX) / (430 if m != "lodo" else 640)) ** 1.25) + 9 * math.sin(x / 47) + 5 * math.sin(x / 19)
    te = {"nube": 9 * sm(a, a + .3, t) * (1 - .6 * sm(b, b + 2, t)), "corte": 7 * (.5 + .5 * math.sin(t * 1.9)) ** 4 * sm(a, a + .5, t), "lodo": 6 * sm(a, a + .5, t), "vigilado": 0}[m]; c.save()
    if m == "nube": camara(c, lerp(1.1, 1.0, sm(0, a, t)) + .09 * sm(b, d, t), lerp(CX, 1000, sm(a, b, t)), 540, te, t)
    elif m == "corte": camara(c, lerp(1.0, 1.1, t / d), 960, 560, te, t)
    elif m == "lodo": camara(c, lerp(1.12, 1.0, sm(0, b, t)), lerp(760, 960, g), 560, te, t)
    else: camara(c, lerp(1.12, 1.0, sm(0, d * .7, t)), 1000, 560)
    os_ = {"nube": .25 + .6 * g, "corte": .35 * g, "lodo": .3, "vigilado": 0}[m]; fondo(c, 0, S, mix(0x6FA8B4, 0x3A3638, os_), mix(0xF4CF8E, 0x8A5A44, os_)); nubes(c, t, 150, mix(FOAM, 0x6A6460, os_), .8, 41, 6, 1.5, 9)
    xs = list(range(-320, W + 340, 20)); mon = poly([(x, cono(x)) for x in xs] + [(W + 340, H + 300), (-320, H + 300)])
    if m == "corte": _humo(c, CX, top + 20, 1.5 * sm(.1, 2, t) + .5 * g, t, 60, 620, 0x55504E, 4, .85, 36)
    elif m == "vigilado": _humo(c, CX, top + 20, .35, t, 40, 190, 0xD5D0C4, 4, .6, 14)
    elif m == "nube": _humo(c, CX, top + 30, 1.0 + 1.2 * g, t, 40, 620, 0x3A3436, 4, .9, 40)
    c.drawPath(mon, P(shader=vgrad(top, S + 60, 0x8A7A68 if m != "vigilado" else 0x7A8A62, 0x5E7F4A, 0x6F8F50))); c.save(); c.clipPath(mon, True)
    for i in range(26): x = CX + (i - 13) * 62; c.drawPath(smooth([(CX + (x - CX) * .12, top), (CX + (x - CX) * .5, top + 170), (x, top + 420), (x + (x - CX) * .5, S + 40)]), P(DARK, .11, stroke=13))
    if m == "corte":
        k = sm(.2, 1.4, t); z = poly([(CX - 30, top - 20), (CX + 30, top - 20), (CX + 330, S), (CX + 430, H + 200), (CX - 430, H + 200), (CX - 330, S)]); c.drawPath(z, P(0x4A3028, k)); c.save(); c.clipPath(z, True); [c.drawPath(smooth([(CX - 480 + n * 60, top + 90 + i * 92 + 12 * math.sin(n + i)) for n in range(17)]), P((0x6E4632, 0x35211C)[i % 2], .9 * k, stroke=26)) for i in range(10)]; c.restore()
        c.drawOval(R4(CX - 340, 850, CX + 340, 1180), P(0xFF7A35, .5 * k, blur=44)); c.drawOval(R4(CX - 290, 880, CX + 290, 1180), P(shader=vgrad(880, 1100, 0xFFC45A, 0xD63A2F), a=k)); y = lerp(880, top + 60, sm(a - .5, d * .92, t)); w = lambda Y: 22 + 30 * (Y - top) / (S - top) + 5 * math.sin(Y / 30 + t * 4)
        if y < 870: Y = [y + (900 - y) * i / 14 for i in range(15)]; L = [(CX - w(v) + 14 * math.sin(v / 90), v) for v in Y] + [(CX + w(v) + 14 * math.sin(v / 90), v) for v in Y[::-1]]; c.drawPath(poly(L), P(0xFF7A35, .6, blur=26)); c.drawPath(poly(L), P(shader=vgrad(y, 900, 0xFFD27A, 0xE0512A)))
        for i in range(24): u = (t * .5 + i / 24) % 1; c.drawCircle(CX + r.uniform(-210, 210) * (1 - u * .8), lerp(1020, max(y, 880 - 300 * u), u), r.uniform(5, 15), P(0xFFF0C0, .8 * (1 - u) * k))
    c.restore(); c.drawPath(smooth([(x, cono(x)) for x in xs]), P(mix(0x5E7F4A, DARK, .5), .5, stroke=5)); mar = {"nube": 1500, "corte": 1650, "lodo": 1640, "vigilado": 330}[m]
    M = (mar, W + 400) if m != "vigilado" else (-400, mar); c.drawRect(R4(M[0], S + 4, M[1], H + 300), P(shader=vgrad(S, H, 0x3F8A98, 0x12404E))); [c.drawLine(M[0] + 20 + (i * 137) % 400, S + 34 + i * 25, M[0] + 110 + (i * 137) % 400, S + 34 + i * 25, P(FOAM, .5, stroke=4)) for i in range(10)]
    def pueblo(x0, x1, n, sem=6, vivo=lambda x: True):
        rr = random.Random(sem)
        for f in range(3):
            for i in range(n):
                x = x0 + (x1 - x0) * (i + .5 * (f % 2)) / n + rr.uniform(-9, 9); y = S + 26 + f * 62; e = .95 + .3 * f; col = rr.choice([CREAM, 0xE9C48A, 0xD98A5A, 0x8FB4B0, 0xE3D2AE])
                if vivo(x): _casita(c, x, y, e, col, False)
                else: _escombros(c, x - 40 * e, y, 80 * e, 26 * e, i + f * 40, 0x8A7868)
    if m == "nube":
        fr = lerp(CX, 1640, g ** 1.3); pueblo(860, 1490, 9, vivo=lambda x: not (x < fr and t > b + 2.3)); tx = 1180; (t < b + 1.2) and (c.drawRect(RW(tx - 24, S - 120, 48, 150), P(CREAM)), c.drawPath(poly([(tx - 32, S - 120), (tx, S - 190), (tx + 32, S - 120)]), P(0x9C4A34))); [bote(c, 1600 + i * 120, S + 60 + 50 * i, .8, (RED, PETROL, OCHRE)[i], 3 * math.sin(t + i)) for i in range(3)]
        if t > a:
            rr = random.Random(5); baja = 1 - .55 * sm(b + 2.2, b + 4.5, t)
            for i in range(330):
                u = rr.random() ** .7; x = lerp(CX - 90, fr, u) + 22 * math.sin(t * 2.4 + i); y0 = min(cono(x), S + 130) if x < 860 else lerp(cono(860), S + 150, min(1, (x - 860) / 180)); al = (70 + 210 * min(1, u * 1.6) * min(1, g * 1.5)) * rr.random(); R_ = rr.uniform(36, 84) * (.6 + .6 * u) * min(1, (t - a) * 1.4); h = al / 280; c.drawCircle(x, y0 - al + 10 * math.cos(t * 3 + i), R_, P(mix(mix(0xE8602A, 0x4A3A38, min(1, h * 2.2 + .25 + .1 * (1 - g))), 0x8A7C74, rr.random() * .4), .95 * baja))
    elif m == "corte": pueblo(60, 560, 6, 4); pueblo(1330, 1640, 4, 5); _nieva(c, t, int(150 * sm(a + .5, a + 3, t)), .55, 14)
    elif m == "lodo":
        F = 1230; c.save(); te and t > b and c.translate(5 * math.sin(t * 50), 0); ro = sm(b, b + 1.4, t); c.translate(F, S + 60); c.rotate(7 * ro); c.translate(0, 60 * ro); c.drawRect(R4(-190, -210, 230, 20), P(0xC98B62)); [c.drawPath(poly([(-190 + i * 105, -210), (-190 + i * 105, -270), (-85 + i * 105, -210)]), P(0x7A3324)) for i in range(4)]; [c.drawRect(RW(-160 + i * 76, -150, 42, 62), P(0xFFD27A if t < b else 0x3A2A22)) for i in range(5)]; c.drawPath(poly([(120, -210), (132, -520), (172, -520), (184, -210)]), P(0x9C5A40)); c.restore(); t < b + .5 and _humo(c, F + 152, S - 460, .5, t, 60, 300, 0x9A948C, 6, .6, 16); pueblo(1440, 1620, 2, 9)
        if t > a:
            X = lerp(CX + 60, 1560, sm(a, b + 1.6, t) ** 1.1); L = [x for x in range(CX + 40, int(X), 18)]; h = lambda x: (26 + 95 * sm(CX + 60, 1000, x)) * min(1, (X - x) / 130 + .25)
            if len(L) > 3:
                su = lambda x: min(cono(x), S + 40) - h(x) + 9 * math.sin(x / 34 - t * 9); c.drawPath(poly([(x, su(x)) for x in L] + [(L[-1] + 50, S + 90), (L[-1] - 20, S + 130)] + [(x, min(cono(x), S + 40) + 34 + 90 * sm(CX + 60, 1000, x) + 10 * math.sin(x / 50)) for x in L[::-1]]), P(shader=vgrad(300, 980, 0x8A5A38, 0x4E3222))); c.drawPath(smooth([(x, su(x)) for x in L]), P(0xC79A6A, stroke=9)); rr = random.Random(2)
                for i in range(70): u = (rr.random() + t * .22) % 1; x = lerp(L[0], L[-1], u); y = su(x) + rr.uniform(-16, 90) * (.3 + .7 * u); c.drawCircle(x, y, rr.uniform(6, 25) * (.4 + u), P(rr.choice([0x3A2A22, 0x6E5A48, 0x9A8468])))
                for i in range(12): c.drawCircle(X + rr.uniform(-60, 60), su(L[-1]) + rr.uniform(-50, 90), rr.uniform(14, 42), P(0xB99A78, .55)); u = (t * .5 + i / 12) % 1; c.drawCircle(lerp(L[0], L[-1], i / 12), su(lerp(L[0], L[-2], i / 12)) - 130 * u, 20 + 40 * u, P(FOAM, .3 * (1 - u)))
    else:
        pueblo(430, 1020, 8, 7); [_pino(c, x, S + 20 + (x % 40), 110, 0x4F7B4A, False) for x in (1120, 1260, 1390, 1560, 1700, 1850)]
        for i, x in enumerate((1000, 1130, 1390, 1520)):
            k = _pop(t, a + i * .4)
            if not k: continue
            y = cono(x); c.drawLine(x, y, x, y - 70 * k, P(0x20262A, stroke=9)); c.drawCircle(x, y - 78 * k, 16, P(RED)); [c.drawCircle(x, y - 78, 20 + 90 * u, P(FOAM, 1 - u, stroke=6)) for u in [((t * .7 + j / 3 + i * .2) % 1) for j in range(3)]]
        c.drawRoundRect(R4(120, 150, 640, 400), 18, 18, P(0x080C10, .8)); L = [(140 + i * 4, 275 + (4 + 22 * math.exp(-(((i * 4 + t * 120) % 420 - 200) / 26) ** 2)) * math.sin(i * 1.9 + t * 5)) for i in range(121)]; c.drawPath(poly(L, False), P(0x8FE0A8, stroke=5)); text(c, p.get("texto", "VOLCÁN ACTIVO"), 380, 200, 40, OCHRE)
    c.restore()
    if p.get("cifra"): z = p["cifra"]; e = q(z["en"]); t > e and etiqueta(c, f"{z.get('antes', '')}{A.miles(z['hasta'] * min(1, (t - e) / 1.4))} {z['texto']}", 110, 190, _pop(t, e), 92)


# ---------- puerto y explosión ----------
def barco(c, t, d, p, q):
    """Carguero en un puerto nevado. Opciones: `choca` (otro barco), `fuego`, `corte` (se ve la carga, con `cargas`), `muelle` (deriva hasta él), `reloj` y `estalla`."""
    S = 700; co, fu, cr, mu, es = (q(p.get(k, None)) for k in ("choca", "fuego", "corte", "muelle", "estalla")); INF = 1e9; f = t > (fu if fu is not None else INF); z = sm(cr - 1, cr + .6, t) if cr is not None else 0; te = 9 * max(0, 1 - abs(t - co - .3) * 1.5) if co is not None else 0
    c.save(); camara(c, lerp(1.0, 1.42, z) if cr is not None else lerp(1.1, 1.0, sm(0, d * .6, t)), 960, lerp(540, 590, z), te, t); fondo(c, 0, 600, 0x7E98A0, 0xD5DAD2, 0xF0CFA0); nubes(c, t, 150, FOAM, .8, 33, 7, 1.6, 10); _colina(c, 590, True, t); _mar(c, 640, t)
    x = lerp(640, 900, sm(0, mu, t)) if mu is not None else 960 + (30 * sm(co, co + .6, t) if co is not None else 0); an = 1.2 * math.sin(t * 1.3) + (-4 * sm(co, co + .4, t) if co is not None else 0)
    if f: _humo(c, x - 40, S - 180, 1.25 * sm(fu, fu + 2, t) + .1, t, 75, 900, seed=2)
    _carguero(c, x, S, 1.12, ang=an, corte=sm(cr, cr + 1, t) if cr is not None else 0)
    if f: k = sm(fu, fu + 1.2, t); [_fuego(c, x + X * 1.12, S - 95, s * k + .01, t, i) for i, (X, s) in enumerate(((-230, 1.0), (-130, .7), (190, .85)))]
    if co is not None: X = lerp(2650, x + 850, sm(co - 3, co, t)) + 130 * sm(co + .6, co + 5, t); _carguero(c, X, S + 34, 1.12, 0x5A3A34, 1.5 * math.sin(t + 1), dir=-1, franja=CREAM); (0 < t - co < .7) and [c.drawLine(x + 440, S - 60, x + 440 + 260 * (t - co) * 1.6 * math.cos(w), S - 60 + 260 * (t - co) * 1.6 * math.sin(w), P(0xFFD27A, 1 - (t - co) / .7, stroke=9)) for w in [i * .52 for i in range(12)]]
    if mu is not None:
        c.drawRect(R4(1420, 640, W + 400, 700), P(0x7A5230)); [c.drawLine(1440, 652 + i * 14, W + 300, 652 + i * 14, P(DARK, .35, stroke=3)) for i in range(3)]; [c.drawRect(RW(X, 690, 26, 330), P(0x5A3A24)) for X in range(1430, W + 60, 110)]; c.drawRect(R4(1700, 470, 2100, 640), P(RED)); c.drawPath(poly([(1680, 470), (1890, 390), (2110, 470)]), P(NIEVE)); u = sm(mu, mu + 1.5, t); X = lerp(2150, 1560, u); c.drawRect(RW(X - 60, 566, 150, 48), P(0xB8322A)); c.drawCircle(X - 26, 618, 24, P(DARK, stroke=8)); c.drawCircle(X + 56, 618, 24, P(DARK, stroke=8)); c.drawRect(RW(X + 6, 536, 46, 34), P(OCHRE)); [persona(c, X - 100 - 46 * i, 640, 100, (0x20363E, RED)[i % 2], t * 9 + i, 1 if u < 1 else .1, -1) for i in range(3)]
        if u >= 1: [c.drawCircle(lerp(X - 60, x + 230, w), 580 - 330 * w * (1 - w) + 30 * w, 11 + 5 * w, P(0x9CD0CB, .85)) for w in [((t * .9 + i / 22) % 1) for i in range(22)]]
    c.restore()
    for i, g in enumerate(p.get("cargas", [])): etiqueta(c, g["texto"], 110 + 0, 200 + i * 112, _pop(t, q(g["en"])), 72, barra=(OCHRE, RED, 0xC9A777, FOAM)[i % 4])
    if p.get("reloj"):
        w = p["reloj"]; b = q(w["en"]); e = q(w.get("hasta_en", b + 2.5)); k = _pop(t, b - .4)
        if k: X = 1600; _reloj(c, X, 230, 150 * min(k, 1.05), lerp(w["de"], w["a"], sm(b, e, t))); etiqueta(c, w["texto"], X, 470, _pop(t, e - .4), 60, anchor="m")
    if es is not None and t > es:  # destello y bola de fuego que llena la pantalla
        u = t - es; r = random.Random(7); g = sm(.25, 1.6, u); c.drawCircle(x, S - 80, 2600 * u ** 1.3, P(0xFFB347)); c.drawCircle(x, S - 80, 1900 * u ** 1.3, P(0xFFF6D8, 1 - .4 * g)); c.save(); camara(c, 1 + .05 * u, 960, 600, 14 * max(0, 1 - u / 4), t)
        for i in range(170):
            m = r.random() ** .5; w = r.uniform(0, 2 * math.pi) + .1 * u; D = m * (150 + 640 * (1 - math.exp(-u * .8))) * g; q0 = r.random(); c.drawCircle(960 + 1.35 * D * math.cos(w), 560 - 60 * u * (1 - m) + .8 * D * math.sin(w), r.uniform(60, 150) * g, P(mix(mix(0xFFD27A, RED, q0), mix(HUMO, 0x6A6460, q0), max(0, min(1, m * 1.25 - .55 + .1 * u))), .96))
        for i in range(46): w, v = r.uniform(0, 2 * math.pi), r.uniform(350, 1100); X, Y = 960 + math.cos(w) * v * u, 560 + math.sin(w) * v * u + 120 * u * u; c.save(); c.translate(X, Y); c.rotate(r.uniform(-300, 300) * u); c.drawRect(RW(-22, -7, r.uniform(20, 60), 14), P(r.choice([0x20262A, BROWN, RED]))); c.restore()
        c.restore(); c.drawPaint(P(0xFFF6D8, 1 - sm(.3, .95, u)) if u > .3 else P(0, 0))


def cruce(c, t, d, p, q):
    """Paso estrecho visto desde arriba: dos barcos, sus rumbos, las señales y el choque."""
    a, b, s = q(p.get("senales", d * .4)), q(p["choca"]), 1.0; c.save(); camara(c, lerp(1.0, 1.45, sm(b - 2.2, b, t)), lerp(960, 985, sm(b - 2, b, t)), 540, 10 * max(0, 1 - abs(t - b - .3) * 1.6), t); c.drawPaint(P(shader=skia.GradientShader.MakeRadial((960, 540), 1200, [A.argb(0x2F7886), A.argb(0x12303C)]))); r = random.Random(4); [c.drawPath(smooth([(x, y + 9 * math.sin(x / 90 + y + t)) for x in range(-200, W + 240, 40)]), P(FOAM, .16, stroke=4, dash=((70, 120), y * 3 + t * 30))) for y in range(-60, H + 100, 52)]
    for z in (0, 1):
        o = lambda x: (250 + 60 * math.sin(x / 260) + 26 * math.sin(x / 90)) if not z else (830 - 50 * math.sin(x / 300 + 1) + 24 * math.sin(x / 80)); L = [(x, o(x)) for x in range(-300, W + 340, 40)]; b0 = -500 if not z else H + 500; tie = smooth(L + [(W + 340, b0), (-300, b0)], True); c.drawPath(tie, P(FOAM, .35, stroke=26)); c.drawPath(tie, P(0xDDE4E2))
        for i in range(40): x = r.uniform(-100, W + 100); y = o(x) + (-1 if not z else 1) * r.uniform(60, 330); q0 = r.uniform(26, 44); c.save(); c.translate(x, y); c.rotate(r.choice([0, 90]) + r.uniform(-8, 8)); c.drawRect(R4(-q0, -q0 * .62, q0, q0 * .62), P(r.choice([RED, 0x3F7C88, OCHRE, 0x8A6A4A]))); c.drawRect(R4(-q0, -q0 * .62, q0, 0), P(FOAM, .55)); c.restore()
        [c.drawRect(RW(x, o(x) - (30 if not z else 60), 24, 90), P(0x7A5230)) for x in range(80, W, 260)]
    k = min(1, max(0, t / b)); A_ = lambda u: (lerp(-120, 830, u), lerp(610, 560, u) + 34 * math.sin(u * 3)); B_ = lambda u: (lerp(2080, 1130, u), lerp(430, 520, u) - 30 * math.sin(u * 3)); re = 26 * sm(b, b + 2, t)
    for F, col in ((A_, OCHRE), (B_, FOAM)): c.drawPath(smooth([F(i / 20 * 1.12) for i in range(21)]), P(col, .7, stroke=7, dash=((26, 18), -t * 40)))
    for F, col, nom, dy, sg in ((A_, 0x2E3A40, "MONT-BLANC", 140, 1), (B_, 0x5A3A34, "IMO", -110, -1)):
        x, y = F(k); u, v = F(min(1, k) + .01); x -= sg * re * .5; g = math.degrees(math.atan2(v - y, u - x + sg * re * .5)); c.save(); c.translate(x, y); c.rotate(g); [c.drawPath(poly([(-150, m * 20), (-420, m * 110)], False), P(FOAM, .45 * (k < 1), stroke=9)) for m in (-1, 1)]; H_ = smooth([(-168, -40), (60, -48), (120, -34), (190, 0), (120, 34), (60, 48), (-168, 40), (-184, 0), (-168, -40)], True); c.drawPath(H_, P(0x080C10, .35, blur=12)); c.drawPath(H_, P(col)); c.drawPath(H_, P(CREAM, stroke=5)); c.drawRect(R4(-60, -28, 40, 28), P(CREAM)); c.drawCircle(-10, 0, 16, P(0x20262A)); [c.drawRect(R4(m, -20, m + 44, 20), P(0xB97F45)) for m in (-140, 60)]; c.restore()
        if a < t < b + .2: [c.drawCircle(x, y, 60 + 190 * w, P(RED if sg < 0 else OCHRE, 1 - w, stroke=8)) for w in [((t * 1.1 + i / 3 + (sg < 0) * .17) % 1) for i in range(3)]]
        text(c, nom, x, y + dy, 50, FOAM, 1, halo=0x103643)
    if t > b: u = t - b; [c.drawLine(985 + 40 * math.cos(w), 540 + 40 * math.sin(w), 985 + (60 + 300 * min(u, .8)) * math.cos(w), 540 + (60 + 300 * min(u, .8)) * math.sin(w), P(0xFFD27A if i % 2 else RED, max(0, 1 - u / 1.1), stroke=13)) for i, w in enumerate([j * .42 for j in range(15)])]; _humo(c, 985, 545, .5, t, 40, 260, seed=3, a=.7 * sm(.4, 1.6, u), n=20)
    c.restore()


def telegrafo(c, t, d, p, q):
    """Un telégrafo manda el aviso por el cable, con su código, hasta un tren."""
    a = q(p.get("envia", d * .6)); g = sm(a - 1.6, a - .2, t); c.save(); fondo(c, 0, H, 0x3A2A22, 0x1E1614); c.save(); camara(c, lerp(1.45 + .03 * t, 1.0, g), lerp(560, 960, g), lerp(820, 540, g)); fondo(c, 0, 640, 0x7E98A0, 0xDCDCD0); nubes(c, t, 130, FOAM, .7, 17, 6, 1.3, 8); c.drawRect(R4(-300, 560, W + 300, 700), P(NIEVE)); [_pino(c, x, 590, h) for x, h in ((880, 210), (1010, 160), (1370, 190), (1840, 230))]
    X = [(820 + i * 260, 250) for i in range(6)]; [(c.drawLine(x, 240, x, 610, P(0x5A3A24, stroke=15)), c.drawLine(x - 54, 268, x + 54, 268, P(0x5A3A24, stroke=11)), c.drawCircle(x - 44, 256, 8, P(CREAM)), c.drawCircle(x + 44, 256, 8, P(CREAM))) for x, _ in X]; cab = lambda x: 262 + 56 * (1 - ((((x - 820) % 260) / 130 - 1) ** 2)) if x > 820 else lerp(640, 262, max(0, (x - 640) / 180)); c.drawPath(poly([(x, cab(x)) for x in range(640, W + 200, 12)], False), P(DARK, stroke=5))
    if t > a: [c.drawCircle(x, cab(x), 13, P(0xFFD27A)) or c.drawCircle(x, cab(x), 32, P(0xFFD27A, .6, blur=11)) for x in [640 + ((t - a) * 720 - i * 130) for i in range(int((t - a) * 5.5) + 1)] if 640 < x < W + 100]
    x = 1610 - 0 * t; c.drawRect(R4(1180, 640, W + 300, 652), P(0x4A4F55)); [_icono(c, 1700, 638, "tren", -1, t)]; c.drawRect(R4(-300, 690, W + 300, H + 300), P(shader=vgrad(690, H, 0x8A5A34, 0x4A2E1E))); [c.drawLine(-300, y, W + 300, y, P(DARK, .25, stroke=5)) for y in (770, 850, 940)]
    pu = t > a - 1.5 and math.sin(t * 17) + .5 * math.sin(t * 7.3) > .1; an = -3 if pu else -8; c.drawRoundRect(R4(300, 900, 860, 960), 12, 12, P(0x3A1F16)); c.drawRoundRect(R4(300, 890, 860, 936), 12, 12, P(0x7A3324)); c.drawRect(R4(560, 812, 600, 892), P(OCHRE)); c.save(); c.translate(580, 826); c.rotate(an); c.drawLine(-230, 0, 210, 0, P(0xD9A441, stroke=26)); c.drawCircle(-230, -26, 44, P(0x20262A)); c.drawLine(-230, 0, -230, 46, P(OCHRE, stroke=16)); c.drawCircle(200, 6, 18, P(0xB9C4BE)); c.restore(); c.drawRect(R4(332, 868, 368, 892), P(OCHRE)); pu and c.drawCircle(350, 868, 32, P(0xFFD27A, .9, blur=10))
    m = skia.Path(); m.moveTo(60, 1120); m.cubicTo(40, 960, 160, 860, 300, 800 + (12 if pu else 0)); m.cubicTo(370, 770, 420, 800, 400, 830); m.cubicTo(360, 850, 330, 870, 330, 900); m.cubicTo(320, 1000, 270, 1040, 260, 1120); m.close(); c.drawPath(m, P(0xD9A07A)); c.drawPath(poly([(-60, 1130), (70, 960), (270, 1030), (290, 1140)]), P(PETROL))
    c.drawRect(R4(980, 850, W + 300, 930), P(CREAM)); r = random.Random(6); c.save(); c.clipRect(R4(980, 850, W + 300, 930)); w = 980
    if t > a - 1.5:
        w = 980 - 0; L = (t - a + 1.5) * 260
        while L > -40: k = r.choice([18, 18, 66]); c.drawLine(980 + L, 890, 980 + L + k - 14, 890, P(RED, stroke=15)); L -= k + 26
    c.restore(); c.restore(); c.restore(); etiqueta(c, p.get("texto", "DETENGAN LOS TRENES"), 1810, 1010, _pop(t, a + .5), 66, anchor="r")


def _locomotora(c, x, y, s, t, v, dir=1):
    c.save(); c.translate(x, y); c.scale(s * dir, s); c.drawRoundRect(R4(-40, -150, 230, -50), 40, 40, P(0x20262A)); c.drawRect(R4(-150, -210, -30, -40), P(0x20262A)); c.drawRect(R4(-166, -224, -14, -206), P(RED)); c.drawRect(R4(-126, -186, -64, -130), P(0xFFD27A)); c.drawRect(R4(150, -220, 190, -140), P(0x20262A)); c.drawRect(R4(140, -234, 200, -214), P(RED)); c.drawCircle(70, -154, 24, P(OCHRE)); c.drawRect(R4(-150, -58, 236, -36), P(RED)); c.drawPath(poly([(230, -40), (300, 4), (226, 4)]), P(RED)); c.drawCircle(234, -108, 17, P(0xFFE9A8))
    for u, R in ((-96, 44), (0, 44), (96, 44), (188, 28)): c.drawCircle(u, -R + 4, R, P(0x6B2A22)); c.drawCircle(u, -R + 4, R, P(DARK, stroke=9)); [c.drawLine(u, -R + 4, u + (R - 5) * math.cos(v + k * 1.05), -R + 4 + (R - 5) * math.sin(v + k * 1.05), P(DARK, stroke=5)) for k in range(6)]
    c.drawLine(-96 + 22 * math.cos(v), -40 + 22 * math.sin(v), 96 + 22 * math.cos(v), -40 + 22 * math.sin(v), P(0xB9C4BE, stroke=11))
    for i in range(4): u = -200 - i * 330; c.drawRoundRect(R4(u - 300, -196, u, -40), 14, 14, P(PETROL)); c.drawRect(R4(u - 306, -212, u + 6, -190), P(NIEVE)); [c.drawRoundRect(RW(u - 284 + k * 56, -168, 38, 58), 6, 6, P(0xFFD27A)) or (c.drawCircle(u - 265 + k * 56, -126, 12, P(0x5A3A34)), c.drawRect(RW(u - 279 + k * 56, -114, 28, 4), P(0x5A3A34))) for k in range(5)]; [c.drawCircle(u - w, -22, 24, P(DARK)) for w in (56, 244)]
    c.restore()


def tren_para(c, t, d, p, q):
    """Un tren de pasajeros frena en la nieve ante una señal roja; al fondo, la ciudad y el humo."""
    a = q(p.get("para", d * .5)); se = q(p.get("senal", max(.5, a - 2.5))); X = lerp(-420, 1130, 1 - (1 - min(1, t / a)) ** 1.8); fondo(c, 0, 700, 0x7E98A0, 0xDCDCD0, 0xF0CFA0); nubes(c, t, 150, FOAM, .7, 19, 6, 1.4, 9); c.save(); camara(c, lerp(1.12, 1.0, sm(0, a, t)), 1040, 640); c.drawPath(smooth([(-300, 600), (200, 510), (700, 560), (1200, 480), (1700, 540), (2300, 500), (2300, 760), (-300, 760)], True), P(0xB9C8CC)); _humo(c, 1730, 520, .8, t, 40, 520, seed=8, n=30); [_casita(c, 1560 + i * 48, 560 + 14 * (i % 3), .38, (RED, OCHRE, 0x3F7C88, CREAM)[i % 4]) for i in range(9)]
    c.drawRect(R4(-400, 640, W + 400, H + 300), P(shader=vgrad(640, H, 0xF1F4F2, 0xB9CAD0))); [_pino(c, x, 700 + 20 * (x % 3), h) for x, h in ((60, 300), (330, 230), (610, 270), (930, 210), (1880, 320))]; c.drawRect(R4(-400, 868, W + 400, 900), P(0x8A7A66)); [c.drawRect(RW(x, 860, 46, 16), P(0x5A3A24)) for x in range(-300, W + 300, 76)]; c.drawLine(-400, 858, W + 400, 858, P(0x4A4F55, stroke=9)); _humo(c, X + 175, 640, .7, t, -190 * (1 - sm(a - 1, a, t)) - 14, 420, 0xD5DAD8, 4, .85, 26); _locomotora(c, X, 852, 1.0, t, X / 44)
    if a - 2 < t < a + .1: r = random.Random(int(t * 25)); [c.drawLine(X - 90 + k * 95, 850, X - 90 + k * 95 - r.uniform(20, 90), 850 - r.uniform(0, 46), P(0xFFD27A, stroke=5)) for k in range(4) for _ in range(4)]
    c.drawLine(1590, 900, 1590, 470, P(0x20262A, stroke=20)); c.drawRoundRect(R4(1540, 420, 1640, 610), 20, 20, P(0x20262A)); on = t > se; c.drawCircle(1590, 468, 34, P(RED if on else 0x4A2A28)); c.drawCircle(1590, 560, 34, P(0x2A3A30 if on else 0x5FC98A)); on and c.drawCircle(1590, 468, 90, P(RED, .5 + .3 * math.sin(t * 6), blur=30)); c.drawRect(R4(-400, 960, W + 400, H + 300), P(NIEVE)); _nieva(c, t, 90, .9, 30); c.restore(); p.get("texto") and etiqueta(c, p["texto"], 110, 1010, _pop(t, q(p.get("texto_en", a))), 84)


def explosion(c, t, d, p, q):
    """Gran explosión en un puerto: destello, bola de fuego, columna con regla de altura y onda de choque."""
    a = q(p.get("explota", 1.0)); al = q(p.get("altura_en", d * .45)); on = q(p.get("onda", d * .7)); u = t - a; S = 800; cie = sm(0, .15, u) * (1 - sm(.3, 4, u)); c.save(); camara(c, lerp(1.35, 1.0, sm(a, a + 2.5, t)), 960, lerp(700, 540, sm(a, a + 2.5, t)), 15 * sm(0, .1, u) * (1 - sm(.5, 3, u)) + 10 * sm(on - .1, on + .1, t) * (1 - sm(on + .6, on + 2, t)), t)
    fondo(c, 0, S, mix(0x7E98A0, 0x5A3A34, .7 * sm(0, 1, u)), mix(0xD5DAD2, 0xE98234, .75 * sm(0, .4, u)), mix(0xF0CFA0, 0xFFD27A, sm(0, .4, u))); nubes(c, t, 170, FOAM, .6, 23, 6, 1.5, 8)
    if u < 0: _humo(c, 960, S - 70, .5, t, 50, 460, seed=2, n=24)
    c.drawPath(smooth([(-300, S), (100, 690), (500, 740), (900, 700), (1400, 730), (1800, 680), (2300, S)], True), P(0x9FB0B2)); c.drawRect(R4(-400, S - 40, W + 400, H + 300), P(shader=vgrad(S - 40, H, 0x3F7480, 0x12303C)))
    if u < 0: _carguero(c, 960, S, .3); _fuego(c, 930, S - 26, .4, t)
    else:
        h = 640 * (1 - math.exp(-u * .75)); r = random.Random(5); top = S - h; c.drawCircle(960, S - 60, 380 + 40 * math.sin(t * 8), P(0xFFB347, .75 * (1 - sm(1, 6, u)), blur=70))
        for i in range(90): f = i / 90; y = S - h * f; an = (60 + 70 * math.sin(f * 3 + 1) ** 2) * min(1, u * 2); x = 960 + r.gauss(0, an * .55) + 12 * math.sin(t * 1.5 + i); R = r.uniform(44, 88) * min(1, u * 2.5); c.drawCircle(x, y, R, P(mix(0xFFB347 if r.random() < .5 else RED, mix(HUMO, 0x6A6460, r.random()), min(1, .1 + f * .55 + u * .08))))
        for i in range(80): w = r.uniform(0, 2 * math.pi); m = r.random() ** .5; B = min(1, u * .8) * (330 if u < 40 else 0); x, y = 960 + math.cos(w + t * .12) * m * B * 1.15, top + math.sin(w + t * .12) * m * B * .52; c.drawCircle(x, y, r.uniform(48, 96) * min(1, u * 1.6), P(mix(mix(ORANGE, 0xFFD27A, r.random()), mix(HUMO, 0x857C74, r.random()), min(1, u * .1 + .35 * m))))
        if u < 6: [c.drawCircle(960 + math.cos(w) * v * u, S - 80 - math.sin(w) * v * u + 150 * u * u, 7 + 6 * (i % 3), P(0x20262A if i % 2 else ORANGE)) for i, (w, v) in enumerate([(r.uniform(.3, 2.8), r.uniform(280, 760)) for _ in range(34)])]
        for i, z in enumerate((a, on)): R = (t - z) * 900; 0 < R < 2300 and (c.drawOval(R4(960 - R, S - R * .3, 960 + R, S + R * .3), P(FOAM, .9 * (1 - R / 2300), stroke=20)), c.drawArc(R4(960 - R, S - R, 960 + R, S + R), 180, 180, False, P(FOAM, .5 * (1 - R / 2300), stroke=30, blur=10)))
    r = random.Random(9)
    for i in range(24): x = -60 + i * 88; y = 985 + 26 * math.sin(i * 1.7); to = on + abs(x - 960) / 900; k = sm(to, to + .5, t); _casita(c, x + (x - 960) * .12 * k, y + 10 * k, 1.0, r.choice([RED, 0x3F7C88, OCHRE, CREAM]), True, (1 if x > 960 else -1) * 62 * k) if k < .98 else _escombros(c, x - 40, y + 8, 90, 34, i, 0x7A5A44)
    c.drawPath(smooth([(-300, 1020), (400, 990), (960, 1020), (1500, 995), (2300, 1020), (2300, 1400), (-300, 1400)], True), P(NIEVE)); km = p.get("km", 3); k = sm(al, al + 1.6, t)
    if k > 0: X = 1430; T = S - 640; y = S - 640 * k; c.drawLine(X, S, X, y, P(0x080C10, .5, stroke=18)); c.drawLine(X, S, X, y, P(FOAM, stroke=9)); [S - 640 * i / (km * 2) >= y - 2 and c.drawLine(X, S - 640 * i / (km * 2), X + (46 if i % 2 == 0 else 26), S - 640 * i / (km * 2), P(FOAM, stroke=7)) for i in range(km * 2 + 1)]; etiqueta(c, f"+{km} KM" if k > .96 else f"{km * k:.1f} KM".replace(".", ","), X + 66, max(y, T) + 40, 1, 92)
    c.restore(); 0 <= u < 1.2 and c.drawPaint(P(0xFFF6D8, 1 - sm(.1, 1.2, u)))


def onda(c, t, d, p, q):
    """La onda de choque barre una calle de casas de madera; quedan ruinas y fuego."""
    a, b = q(p.get("llega", .8)), q(p.get("pasa", d * .35)); S = 840; ni = p.get("nieve", True); nb = p.get("nube"); fr = lerp(-250, 2350, (t - a) / (b - a)) if t > a else -999; po = sm(b, b + 1.5, t); c.save(); camara(c, lerp(1.0, 1.07, t / d), 960, 600, 13 * sm(a, a + .2, t) * (1 - sm(b, b + 1, t)), t); fondo(c, 0, S, mix(0x7E98A0, 0x4A4442, po), mix(0xDCDCD0, 0xC97A45, po)); nubes(c, t, 160, mix(FOAM, 0x6A6460, po), .7, 27, 7, 1.7, 12); r = random.Random(p.get("semilla", 14))
    for i in range(24): x = -100 + i * 92; y = 640 + 24 * math.sin(i); col = r.choice([RED, 0x3F7C88, OCHRE, 0x8A6A4A]); _casita(c, x, y, .75, col, ni) if x > fr else _escombros(c, x - 34, y, 70, 22, i, 0x6B4A3C)
    c.drawPath(smooth([(x, 660 + 24 * math.sin(x / 200)) for x in range(-300, W + 340, 60)] + [(W + 340, H + 300), (-300, H + 300)], True), P(shader=vgrad(660, H, *((0xE8EEF0, 0xAEBDC2) if ni else (mix(0xC9A868, 0x8A7C6E, po), mix(0x8A6A40, 0x5A4E46, po)))))); po and [_humo(c, x, 660, .5, t, 60, 520, seed=x, a=.6 * po, n=20) for x in (260, 820, 1500)]
    for i in range(8):
        x = 60 + i * 262; col = r.choice([RED, 0x3F7C88, OCHRE, CREAM, 0x8A6A4A]); u = (fr - x) / 2600 * (b - a) if t > a else -1
        if u <= 0: _casita(c, x, S + 30, 2.25, col, ni, 0)
        else:
            _escombros(c, x - 110, S + 34, 220, 66 * min(1, u * 2), i + 40, mix(col, 0x7A5230, .6)); q0 = random.Random(i)
            for k in range(20):
                w, v = q0.uniform(-.2, 1.1), q0.uniform(350, 900); X, Y = x + q0.uniform(-90, 90) + math.cos(w) * v * u, S - q0.uniform(20, 190) - math.sin(w) * v * u + 420 * u * u
                if Y < S + 60 and u < 3: c.save(); c.translate(X, Y); c.rotate(q0.uniform(-400, 400) * u); c.drawRect(RW(-50, -9, q0.uniform(50, 120), 18), P(q0.choice([col, 0x7A5230, NIEVE if ni else CREAM]))); c.restore()
            _polvo(c, x - 100, S, 220, u, 0xB9B0A4, i, .5); i % 3 == 0 and po > 0 and _fuego(c, x + 20, S + 10, .9 * po, t, i)
    if nb and t > a:  # nube ardiente: un frente de ceniza que rueda por la calle
        r2 = random.Random(8); al = 1 - .78 * sm(b, b + 2.2, t)
        for k in range(230): q1, q2 = r2.random(), r2.random(); X = fr - 1500 * q1 * q1 + 46 * math.sin(t * 3 + k); Y = 930 - 900 * q2 * (.35 + .65 * min(1, q1 * 3)) + 16 * math.cos(t * 4 + k); -200 < X < 2150 and c.drawCircle(X, Y, r2.uniform(50, 125), P(mix(mix(0xC8502A, HUMO, min(1, q1 * 4 + q2 * .7)), 0x8A8078, r2.random() * .35), al))
    elif a < t < b + .3: [c.drawPath(smooth([(fr - 60 * j + 90, -50), (fr - 60 * j + 190, 400), (fr - 60 * j + 130, 800), (fr - 60 * j, 1150)]), P(FOAM, .75 - j * .13, stroke=30 - j * 5, blur=6 if j else 3)) for j in range(5)]
    vi = q(p.get("cristales", None))
    if vi is not None and t > vi - .7:
        g = sm(vi - .7, vi - .1, t); c.restore(); c.save(); c.translate(960, 540); c.scale(lerp(.4, 1, g), lerp(.4, 1, g)); c.drawRect(R4(-1200, -800, 1200, 800), P(0x120C0A, .72 * g)); c.drawRect(R4(-480, -400, 480, 400), P(0x6B4A2E)); u = t - vi; c.drawRect(R4(-440, -360, 440, 360), P(shader=vgrad(-360, 360, 0xE98234, 0xFFD27A) if u > 0 else vgrad(-360, 360, 0x8FB9C4, 0xDCE6E2))); q0 = random.Random(3); u < 0 and [c.drawLine(-400 + i * 190, 300, -240 + i * 190, -300, P(FOAM, .35, stroke=26)) for i in range(4)]
        [c.drawRect(z, P(0x6B4A2E)) for z in (R4(-14, -400, 14, 400), R4(-480, -14, 480, 14))]
        if u > 0:
            for i in range(80): w, v = q0.uniform(0, 6.28), q0.uniform(300, 1500); s = q0.uniform(16, 60) * (1 + u); c.save(); c.translate(q0.uniform(-400, 400) + math.cos(w) * v * u, q0.uniform(-330, 330) + math.sin(w) * v * u + 400 * u * u); c.rotate(q0.uniform(-500, 500) * u); c.drawPath(poly([(-s * .6, s * .5), (s * .7, s * .2), (0, -s)]), P(0xDCEEF0, .85)); c.drawPath(poly([(-s * .6, s * .5), (s * .7, s * .2), (0, -s)]), P(FOAM, stroke=3)); c.restore()
    c.restore(); g = p.get("cifra")
    if g: e = q(g["en"]); t > e and etiqueta(c, f"{g.get('antes', '')}{A.miles(g['hasta'] * min(1, (t - e) / 1.4))} {g['texto']}", 110, 190, _pop(t, e) * (1 if vi is None or t < vi - .7 else 0), 100)


def ancla(c, t, d, p, q):
    """Un ancla enorme vuela por encima de la ciudad y cae a kilómetros."""
    a, b = q(p.get("sale", .5)), q(p.get("cae", d * .6)); k = max(0, (t - a) / (b - a)); F = lambda u: (lerp(230, 1610, u), 760 - 1500 * u * (1 - u) * .98 + 30 * u); fondo(c, 0, 800, 0x54606A, 0xC98B62, 0xF0CFA0); nubes(c, t, 210, 0xC9BDB0, .7, 37, 7, 1.6, 14); c.save(); camara(c, lerp(1.0, 1.05, t / d), 960, 540, 14 * max(0, 1 - abs(t - b - .3) * 2), t); _humo(c, 190, 760, 2.1, t, 26, 980, seed=6, n=44); _fuego(c, 190, 770, 1.3, t); _colina(c, 800, True, t, 22, 6); c.drawRect(R4(-300, 780, 900, H + 300), P(shader=vgrad(780, H, 0x3F7480, 0x12303C))); c.drawPath(smooth([(330, H + 60), (460, 860), (900, 830), (1400, 850), (1700, 800), (2300, 780), (2300, H + 300), (330, H + 300)], True), P(NIEVE)); [_pino(c, x, y, h) for x, y, h in ((760, 900, 190), (980, 960, 240), (1830, 860, 260), (1240, 930, 200))]
    n = min(1, k); pt = [F(i / 60 * n) for i in range(61)]; k > 0 and c.drawPath(smooth(pt), P(FOAM, .9, stroke=7, dash=((22, 18), 0))); r = random.Random(4)
    for i in range(16):
        w = r.uniform(.4, 1.0); u = (t - a) / (b - a) / w * .9
        if 0 < u < 1: X = lerp(230, 230 + 1250 * r.random(), u); Y = 760 - r.uniform(900, 2300) * u * (1 - u); c.save(); c.translate(X, Y); c.rotate(t * r.uniform(-400, 400)); c.drawPath(poly([(-34, -14), (22, -22), (36, 12), (-20, 20)]), P(r.choice([0x2E3A40, RED, 0x5A3A34]))); c.restore()
        else: r.random(), r.uniform(0, 1), r.uniform(0, 1)
    x, y = F(n); an = lerp(-40, 745, n); c.save(); c.translate(x, y); c.rotate(an); s = 1.25; c.scale(s, s); c.drawLine(0, -120, 0, 90, P(0x20262A, stroke=30)); c.drawCircle(0, -140, 26, P(0x20262A, stroke=14)); c.drawLine(-66, -92, 66, -92, P(0x20262A, stroke=19)); c.drawArc(R4(-112, -100, 112, 104), 20, 140, False, P(0x20262A, stroke=28)); [c.drawPath(poly([(m * 86, 34), (m * 140, 60), (m * 126, -14)]), P(0x20262A)) for m in (-1, 1)]; c.drawLine(-6, -110, -6, 80, P(0x8A9298, .7, stroke=6)); c.restore()
    if k >= 1: _polvo(c, x - 90, y + 60, 180, t - b, NIEVE, 3, .95); c.drawPath(smooth([(x - 150, y + 96), (x - 60, y + 50), (x + 40, y + 66), (x + 150, y + 96)], True), P(0xCBD6DA)); c.drawLine(230, 1000, x, 1000, P(RED, stroke=8)); [c.drawLine(X, 976, X, 1024, P(RED, stroke=8)) for X in (230, x)]; etiqueta(c, p.get("texto", "VARIOS KILÓMETROS"), (230 + x) / 2, 1022, _pop(t, b + .2), 64, anchor="m")
    c.restore()


def arbol(c, t, d, p, q):
    """Un gran árbol de Navidad se ilumina de abajo arriba en una plaza nevada."""
    a = q(p.get("enciende", d * .35)); k = sm(a, a + 2.6, t); fondo(c, 0, 880, 0x0B1822, 0x1F4250, 0x6A6A70); r = random.Random(31); [c.drawCircle(r.uniform(0, W), r.uniform(0, 420), r.uniform(1, 3), P(FOAM, .7)) for _ in range(80)]; c.save(); camara(c, lerp(1.18, 1.0, sm(0, a + 1, t)), 960, lerp(700, 540, sm(0, a + 1, t))); X = -80; i = 0
    while X < W + 60: w, h = r.uniform(130, 210), r.uniform(230, 520); abs(X + w / 2 - 960) > 250 and (_bloque(c, X, 880, w, h, mix(0x3A3A48, 0x5A3A34, r.random()), .4, i), c.drawRect(RW(X - 8, 880 - h - 22, w + 16, 16), P(NIEVE))); X += w + 10; i += 1
    c.drawRect(R4(-300, 872, W + 300, H + 300), P(shader=vgrad(872, H, 0xDDE6EA, 0x8FA3AE))); k and c.drawOval(R4(960 - 620, 850, 960 + 620, 1040), P(0xFFD27A, .35 * k, blur=40)); c.drawRect(R4(930, 800, 990, 910), P(0x5A3A24)); L = [(830 - j * 118, 340 - j * 44) for j in range(6)]
    for j, (y, w) in enumerate(L): c.drawPath(smooth([(960 - w, y), (960 - w * .5, y - 90), (960, y - 250), (960 + w * .5, y - 90), (960 + w, y), (960 + w * .5, y + 26), (960, y + 36), (960 - w * .5, y + 26), (960 - w, y)], True), P(mix(0x1F4A3A, 0x3F7A54, j / 6))); [c.drawCircle(960 + w * z, y - 4 + 28 * (1 - z * z), 11, P(NIEVE, .8)) for z in (-.95, -.6, .6, .95)]
    for j, (y, w) in enumerate(L):
        for m in range(11): z = m / 5 - 1; Y = y + 14 * (1 - z * z) - 40 - 24 * (m % 2); e = (830 - Y) / 760; on = sm(e, e + .06, k * 1.1); col = (0xFFD27A, RED, 0x7FD6E8, 0xFFD27A, 0x8FE0A8)[(m + j) % 5]; x = 960 + w * z * .82; c.drawCircle(x, Y, 10, P(mix(0x33443C, col, on))); on and c.drawCircle(x, Y, 26, P(col, .5 * on * (.7 + .3 * math.sin(t * 4 + m * 2 + j)), blur=9))
    s = _pop(t, a + 2.5, .6); Y = 24
    if s: c.save(); c.translate(960, Y + 10); c.scale(s, s); c.drawCircle(0, 0, 80, P(0xFFE9A8, .6, blur=26)); c.drawPath(poly([((52 if i % 2 == 0 else 22) * math.sin(i * math.pi / 5), -(52 if i % 2 == 0 else 22) * math.cos(i * math.pi / 5)) for i in range(10)]), P(0xFFD27A)); c.restore()
    for i in range(22): x = 60 + i * 86 + 20 * math.sin(i * 3); persona(c, x, 985 + 34 * (i % 3), 118 + 12 * (i % 4), (RED, PETROL, OCHRE, 0x6B7A5A, CREAM)[i % 5], .2 * math.sin(t + i), .3, 1 if x < 960 else -1, .7 * sm(a + 1, a + 2, t) * (i % 3 == 0))
    _nieva(c, t, 150, .9, 16); c.restore(); p.get("texto") and etiqueta(c, p["texto"], 110, 180, _pop(t, q(p.get("texto_en", .6))), 72)


PIEZAS_CIUDAD = {f.__name__: f for f in (volcan, lugar, ruta, derrumbe, ladrillo, pozo, luces, hipocentro, mina, servicios, replica, paracaidas, dos_edificios, rejilla, barco, cruce, telegrafo, tren_para, explosion, onda, ancla, arbol)}
