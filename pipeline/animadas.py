"""Escenas animadas dibujadas por código (skia, en CPU, sin GPU, sin IA y sin cuota).

Cada escena es una función `escena(c, t, d)` que pinta el instante t (segundos) de una escena de d segundos
en un lienzo de 1920x1080. Costas: Natural Earth (dominio público), en assets/geo.
"""
import json
import math
import random
import subprocess
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import skia

W, H, FPS = 1920, 1080, 25
ROOT = Path(__file__).resolve().parent.parent
CREAM, OCHRE, DEEP_OCHRE = 0xF6E9CA, 0xE3A857, 0xC4873E
PETROL, RED, ORANGE = 0x1E4E5F, 0xD63A2F, 0xE98234
NIGHT, TEAL, FOAM, BROWN, DARK = 0x0F2A36, 0x2C7A87, 0xF3F1E2, 0x7A4A2A, 0x3A2A22


# ---------- utilidades ----------
def argb(rgb, a=1.0):
    return (int(max(0, min(1, a)) * 255) << 24) | rgb


def mix(a, b, k):
    k = max(0, min(1, k))
    return sum(int(((a >> s) & 255) * (1 - k) + ((b >> s) & 255) * k) << s for s in (16, 8, 0))


def lerp(a, b, k):
    return a + (b - a) * k


def sm(a, b, t):
    x = max(0.0, min(1.0, (t - a) / (b - a)))
    return x * x * (3 - 2 * x)


def back(x):
    x = max(0.0, min(1.0, x))
    return 1 + 2.4 * (x - 1) ** 3 + 1.4 * (x - 1) ** 2


def P(rgb=0, a=1.0, stroke=None, blur=0, cap=True, blend=None, shader=None, dash=None):
    p = skia.Paint(AntiAlias=True, Color=argb(rgb, a))
    if stroke:
        p.setStyle(skia.Paint.kStroke_Style)
        p.setStrokeWidth(stroke)
        if cap:
            p.setStrokeCap(skia.Paint.kRound_Cap)
            p.setStrokeJoin(skia.Paint.kRound_Join)
    if blur:
        p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur))
    if blend:
        p.setBlendMode(blend)
    if shader:
        p.setShader(shader)
    if dash:
        p.setPathEffect(skia.DashPathEffect.Make(list(dash[0]), dash[1]))
    return p


def vgrad(y0, y1, *cols, a=1.0):
    return skia.GradientShader.MakeLinear([(0, y0), (0, y1)], [argb(c, a) for c in cols])


def poly(pts, close=True):
    p = skia.Path()
    p.addPoly([skia.Point(float(x), float(y)) for x, y in pts], close)
    return p


def smooth(pts, close=False):
    """Curva suave que pasa cerca de los puntos (cuadráticas por puntos medios)."""
    p = skia.Path()
    p.moveTo(*map(float, pts[0]))
    for i in range(1, len(pts) - 1):
        mx, my = (pts[i][0] + pts[i + 1][0]) / 2, (pts[i][1] + pts[i + 1][1]) / 2
        p.quadTo(float(pts[i][0]), float(pts[i][1]), float(mx), float(my))
    p.lineTo(*map(float, pts[-1]))
    if close:
        p.close()
    return p


@lru_cache(None)
def face():
    tf = skia.Typeface.MakeFromFile(str(ROOT / "assets/fonts/Oswald.ttf"))
    try:
        A = skia.FontArguments
        coord = A.VariationPosition.Coordinate(int.from_bytes(b"wght", "big"), 700.0)
        args = A()
        args.setVariationDesignPosition(A.VariationPosition(A.VariationPosition.Coordinates([coord])))
        return tf.makeClone(args)
    except Exception:
        return tf


@lru_cache(None)
def font(size):
    f = skia.Font(face(), size)
    f.setEdging(skia.Font.Edging.kAntiAlias)
    f.setSubpixel(True)
    f.setEmbolden(False)
    return f


def text(c, s, x, y, size, rgb=FOAM, a=1.0, anchor="m", halo=None, space=0.0):
    f = font(size)
    w = f.measureText(s) + space * (len(s) - 1)
    x -= {"m": w / 2, "l": 0, "r": w}[anchor]
    for paint in ([P(halo, a * 0.9, stroke=size * 0.2)] if halo is not None else []) + [P(rgb, a)]:
        if space:
            xx = x
            for ch in s:
                c.drawString(ch, xx, y, f, paint)
                xx += f.measureText(ch) + space
        else:
            c.drawString(s, x, y, f, paint)
    return w


def miles(v):
    return f"{int(round(v)):,}".replace(",", ".")


def rotulo(c, t, t0, t1, txt, label, ancho=None, x=110, y=975):
    """Misma caja de los rótulos actuales del canal: fondo oscuro, barra roja, cifra y etiqueta dorada."""
    if not t0 <= t < t1:
        return
    k = back((t - t0) / 0.42)
    a = min(1, (t - t0) / 0.18) * min(1, (t1 - t) / 0.3)
    x -= (1 - k) * 140
    wt = font(150).measureText(ancho or txt)
    wl = font(44).measureText(label) + 3.5 * len(label)
    w = max(wt, wl) + 105
    c.drawRect(skia.Rect.MakeXYWH(x, y - 260, w, 260), P(0x080C10, 0.72 * a))
    c.drawRect(skia.Rect.MakeXYWH(x, y - 260, 12, 260), P(RED, a))
    text(c, txt, x + 50, y - 95, 150, 0xF5F0E4, a, "l")
    text(c, label, x + 52, y - 28, 44, OCHRE, a, "l", space=3.5)


@lru_cache(None)
def grano():
    """Textura de papel: fibras suaves y grano fino, gris medio (se funde con luz suave)."""
    r = np.random.default_rng(3)
    import cv2
    g = r.normal(0, 1, (H, W)).astype(np.float32)
    fino = cv2.GaussianBlur(g, (0, 0), 0.9) * 26
    medio = cv2.resize(r.normal(0, 1, (H // 6, W // 6)).astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC) * 7
    ancho = cv2.resize(r.normal(0, 1, (6, 10)).astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC) * 9
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    vin = -46 * np.clip(((xx / W - .5) ** 2 + (yy / H - .5) ** 2) * 2.2 - 0.25, 0, 1)
    v = np.clip(128 + fino + medio + ancho + vin, 0, 255).astype(np.uint8)
    return skia.Image.fromarray(np.dstack([v, v, v, np.full_like(v, 255)]).copy(order="C"), skia.kRGBA_8888_ColorType)


def papel(c):
    c.drawImage(grano(), 0, 0, skia.SamplingOptions(), skia.Paint(BlendMode=skia.BlendMode.kSoftLight))


def nubes(c, t, y, rgb, a, seed, n=5, esc=1.0, v=6):
    r = random.Random(seed)
    for _ in range(n):
        x = (r.uniform(0, W + 600) + v * t * r.uniform(.6, 1.4)) % (W + 600) - 300
        yy, s = y + r.uniform(-60, 60), esc * r.uniform(.6, 1.3)
        p = skia.Path()
        for dx, dy, rr in ((-120, 0, 34), (-60, -22, 52), (10, -34, 64), (80, -14, 48), (140, 2, 30)):
            p.addCircle(x + dx * s, yy + dy * s, rr * s)
        c.save()
        c.clipRect(skia.Rect.MakeLTRB(-400, 0, W + 400, yy + 14 * s), skia.ClipOp.kIntersect, True)
        p.setFillType(skia.PathFillType.kWinding)
        c.drawPath(p, P(rgb, a))
        c.restore()


def bote(c, x, y, s, rgb=RED, ang=0.0, mastil=True):
    c.save()
    c.translate(x, y)
    c.rotate(ang)
    c.scale(s, s)
    p = skia.Path()
    p.moveTo(-100, -34); p.quadTo(-88, 10, -60, 22); p.lineTo(62, 22); p.quadTo(98, 4, 118, -48)
    p.quadTo(60, -24, 0, -26); p.quadTo(-50, -26, -100, -34); p.close()
    c.drawPath(p, P(rgb))
    c.save(); c.clipPath(p, True)
    c.drawRect(skia.Rect.MakeLTRB(-130, 4, 130, 40), P(mix(rgb, DARK, .55)))
    c.restore()
    q = skia.Path(); q.moveTo(-100, -34); q.quadTo(-50, -26, 0, -26); q.quadTo(60, -24, 118, -48)
    c.drawPath(q, P(CREAM, stroke=7))
    if mastil:
        c.drawRect(skia.Rect.MakeLTRB(-46, -72, 8, -27), P(CREAM))
        c.drawRect(skia.Rect.MakeLTRB(-52, -80, 14, -70), P(PETROL))
        c.drawRect(skia.Rect.MakeLTRB(-34, -62, -8, -46), P(PETROL))
        c.drawLine(30, -28, 30, -150, P(DARK, stroke=5))
        c.drawLine(30, -146, 108, -48, P(DARK, .7, stroke=2))
        c.drawLine(30, -146, -92, -36, P(DARK, .7, stroke=2))
    c.restore()


def persona(c, x, y, alto, rgb, fase=0.0, paso=1.0, dir=1, brazos=0.0):
    """Figura sencilla con los pies en (x, y). `fase` mueve piernas y brazos."""
    u = alto / 100
    s = math.sin(fase) * paso
    c.save(); c.translate(x, y - abs(math.cos(fase)) * 2 * u * paso); c.scale(u * dir, u)
    for k in (1, -1):
        c.drawLine(0, -46, 15 * s * k, -1, P(mix(rgb, DARK, .55), stroke=10))
        bx, by = 17 * -s * k + 3, -52
        if brazos:
            bx, by = lerp(bx, 14 * k, brazos), lerp(by, -98, brazos)
        c.drawLine(0, -74, bx, by, P(mix(rgb, DARK, .2), stroke=7))
    c.drawRoundRect(skia.Rect.MakeLTRB(-11, -80, 11, -42), 8, 8, P(rgb))
    c.drawCircle(1, -91, 9.5, P(0xC98F62))
    c.drawArc(skia.Rect.MakeLTRB(-9.5, -101.5, 11.5, -81), 170, 200, True, P(DARK))
    c.restore()


def palmera(c, x, y, alto, t, inc=.1, ang=0.0, rgb=0x4F6B3C):
    c.save(); c.translate(x, y); c.rotate(ang)
    v = 6 * math.sin(t * 1.4 + x); tx, ty = alto * inc + v, -alto; e = alto / 520
    tr = skia.Path(); tr.moveTo(-15 * e, 0); tr.quadTo(-6 * e + alto * inc * .1, -alto * .5, tx - 7 * e, ty); tr.lineTo(tx + 7 * e, ty); tr.quadTo(14 * e + alto * inc * .1, -alto * .5, 17 * e, 0); tr.close()
    c.drawPath(tr, P(0x7A4F2E))
    for k in range(9):
        q = k / 9; c.drawLine(alto * inc * q * q - 11 * e * (1 - q * .4), -alto * q, alto * inc * q * q + 12 * e * (1 - q * .4), -alto * q - 5 * e, P(DARK, .35, stroke=4 * e))
    for k, a in enumerate((-2.95, -2.45, -1.95, -1.35, -.8, -.3, .15, 3.05)):
        a += .05 * math.sin(t * 1.8 + k); L = 205 * e; ex, ey = tx + math.cos(a) * L, ty + math.sin(a) * L * .72 + 70 * e
        mx, my = tx + math.cos(a) * L * .55, ty + math.sin(a) * L * .85 - 26 * e
        h = skia.Path(); h.moveTo(tx, ty); h.quadTo(mx, my - 20 * e, ex, ey); h.quadTo(mx, my + 32 * e, tx, ty); h.close(); c.drawPath(h, P(mix(rgb, [DARK, 0x9DB56A][k % 2], .22)))
    for k in (-1, 1): c.drawCircle(tx + k * 10 * e, ty + 10 * e, 11 * e, P(0x5A3520))
    c.restore()


# ---------- 1. Corte de las placas ----------
_X = np.arange(-300, 2300, 20.0)
_pend = 0.62 * np.clip((_X - 560) / 620, 0, 1) ** 1.3
_TOP = 640 + np.concatenate([[0], np.cumsum(_pend[:-1] * 20)])
FOSA = 860.0


def _placa(x, prof=0.0):
    """Punto a `prof` px bajo el techo de la placa de Nazca, en perpendicular."""
    y, m = np.interp(x, _X, _TOP), np.interp(x, _X, _pend)
    n = math.hypot(1, m)
    return x - m / n * prof, y + prof / n


def subduccion(c, t, d, rompe=8.35, nombre="PLACA DE NAZCA", tierra="SUDAMÉRICA", desde=1.2, nieve=True, casas=True):
    ten = sm(0.3, rompe * .8, t) * (1 if t < rompe else 0)
    post = t - rompe
    salto = math.exp(-post * 3.2) * math.cos(post * 17) if post > 0 else 0
    libre = sm(0, 0.25, post)
    zoom = lerp(1.0, 1.32, sm(0.5, rompe, t)) - 0.27 * sm(0, 0.5, post)
    tem = 16 * math.exp(-post * 1.3) if post > 0 else 1.6 * ten * sm(rompe - 2.5, rompe, t)
    cx, cy = lerp(960, 1010, sm(.5, 7, t)), lerp(540, 590, sm(.5, 7, t))
    c.drawPaint(P(shader=vgrad(0, 460, 0xE9C27A, CREAM)))
    c.save()
    c.translate(960 + tem * math.sin(t * 61), 540 + tem * math.sin(t * 73 + 1))
    c.scale(zoom, zoom); c.translate(-cx, -cy)
    c.drawCircle(420, 210, 74, P(ORANGE, .85)); c.drawCircle(420, 210, 120, P(ORANGE, .16))
    nubes(c, t, 190, FOAM, .75, 4, 5, 1.0, 9)
    # deformación del borde continental: arrastrado y abombado mientras está atascado; rebota al soltarse
    e = ten * 1.0 - (0.75 * libre if post > 0 else 0) - salto * .55

    def dx(x): return 46 * e * math.exp(-max(0, x - FOSA) / 330)
    def dy(x): return 40 * e * math.exp(-((x - FOSA - 60) / 190) ** 2) - 30 * e * math.exp(-((x - 1330) / 170) ** 2)
    perfil = [(FOSA, float(np.interp(FOSA, _X, _TOP))), (920, 655), (985, 560), (1050, 470), (1105, 412), (1160, 396), (1230, 390),
              (1300, 372), (1360, 330), (1420, 262), (1462, 236), (1500, 268), (1545, 214), (1598, 150), (1650, 218),
              (1700, 262), (1760, 232), (1830, 300), (1930, 336), (2050, 346), (2300, 350)]
    sup = [(x + dx(x), y + dy(x)) for x, y in perfil]
    sup[0] = (sup[0][0], float(np.interp(sup[0][0], _X, _TOP)))
    sup[1] = (sup[1][0], min(sup[1][1], float(np.interp(sup[1][0], _X, _TOP)) - 6))
    # cordillera lejana
    c.drawPath(poly([(1150, 400), (1260, 300), (1340, 340), (1440, 200), (1530, 270), (1690, 130), (1800, 230), (1920, 170), (2300, 300), (2300, 500), (1150, 500)]), P(0xC9A777, .8))
    # manto
    c.drawRect(skia.Rect.MakeLTRB(-300, 640, 2300, 1500), P(shader=vgrad(640, 1250, 0x8A2F24, 0x4A1A1C)))
    for k in range(7):
        pts = [(x, 1010 + k * 62 + 26 * math.sin(x / 210 + k * 1.7 + t * .35)) for x in range(-300, 2320, 40)]
        c.drawPath(smooth(pts), P(ORANGE, .20, stroke=9, dash=((130, 90), -t * 34 - k * 50)))
    # placa de Nazca
    G = 135
    xs = np.arange(-300, 2260, 20.0)
    techo = [_placa(x) for x in xs]
    base = [_placa(x, G) for x in xs]
    placa = poly(techo + base[::-1])
    c.drawPath(placa, P(0x2A2526, .45, blur=16))
    c.drawPath(placa, P(shader=vgrad(620, 1150, 0x35687A, 0x1B3946)))
    c.save(); c.clipPath(placa, True)
    av = 15 * t + (95 * libre + 12 * max(post, 0) - 16 * salto if post > 0 else 0)
    r = random.Random(8)
    for k in range(-14, 46):  # bloques que avanzan con la placa: se ve el empuje
        x = -300 + k * 70 + av
        a, b = _placa(x), _placa(x + 26, G)
        c.drawLine(*map(float, a), *map(float, b), P(0x122C37, .55, stroke=4))
        for _ in range(3):
            q, z = r.uniform(4, 60), r.uniform(26, 122)
            u, v = _placa(x + q, z), _placa(x + q + 22, z)
            c.drawLine(*map(float, u), *map(float, v), P(0x7FB1B5, .35, stroke=5))
    c.drawPath(smooth([_placa(x, 13) for x in xs]), P(0x6FA3AB, .9, stroke=20))
    c.restore()
    # continente
    techo_c = [_placa(x) for x in np.arange(2260, FOSA, -20)]
    cont = poly(sup + techo_c)
    c.drawPath(cont, P(shader=vgrad(150, 1050, 0xE0A050, 0xB06A34, 0x7E4327)))
    c.save(); c.clipPath(cont, True)
    for k, (col, w) in enumerate([(0xC98841, 34), (0xA9622F, 24), (0xD39A55, 14), (0x94522B, 30), (0xBC7638, 18)]):
        pts = [(x + dx(x), np.interp(x, [p[0] for p in perfil], [p[1] for p in perfil]) * .45 + 330 + k * 74 + 14 * math.sin(x / 120 + k) + dy(x) * (1 - k * .13)) for x in range(840, 2320, 30)]
        c.drawPath(smooth(pts), P(col, .8, stroke=w))
    c.drawPath(smooth(sup[4:]), P(0x6F8F58, 1, stroke=22))
    c.restore()
    for x0, y0, s in ((1420 + 42, 236, 38), (1598, 150, 62), (1760, 232, 34)) if nieve else ():
        X, Y = x0 + dx(x0), y0 + dy(x0)
        c.drawPath(poly([(X, Y - 2), (X + s * .78, Y + s), (X + s * .3, Y + s * .72), (X, Y + s * 1.1), (X - s * .32, Y + s * .7), (X - s * .8, Y + s)]), P(FOAM))
    # zona atascada
    zona = smooth([_placa(x, -2) for x in np.arange(FOSA + 10, 1420, 20)])
    if post < 0:
        pul = .72 + .28 * math.sin(t * (5 + 6 * ten))
        c.drawPath(zona, P(RED, .55 * ten * pul, stroke=54, blur=20))
        c.drawPath(zona, P(RED, ten, stroke=lerp(4, 15, ten)))
        c.drawPath(zona, P(0xFFD08A, ten * pul, stroke=lerp(1, 5, ten)))
        for k in range(8):  # flechas de esfuerzo acumulado
            x, y = _placa(FOSA + 60 + k * 58)
            l = 34 * ten
            if l > 4:
                X, Y = float(x) + l + 6 * math.sin(t * 6 + k), float(y) + 34 + l * .5
                c.drawLine(X - l, Y - l * .5, X, Y, P(CREAM, .85 * ten, stroke=5)); c.drawPath(poly([(X - 17, Y + 1), (X, Y), (X - 7, Y - 15)], False), P(CREAM, .85 * ten, stroke=5))
    else:
        k = math.exp(-post * 1.1)
        c.drawPath(zona, P(0xFF6A3C, .9 * k, stroke=90 * k + 10, blur=26))
        c.drawPath(zona, P(0xFFF0C8, k, stroke=26 * k + 3))
        ox, oy = _placa(1130)
        c.save(); c.clipPath(cont, True)
        for j in range(6):
            rr = (post - j * .16) * 760
            if rr > 0:
                c.drawCircle(float(ox), float(oy), rr, P(CREAM, .75 * max(0, 1 - rr / 1400), stroke=9))
        rg = random.Random(5)
        for j in range(7):  # grietas
            a, L = rg.uniform(-2.0, -1.1), sm(0, .35, post) * rg.uniform(70, 190)
            gx, gy = _placa(930 + j * 78); x, y = float(gx), float(gy); pts = [(x, y)]
            for _ in range(7):
                a += rg.uniform(-.55, .55); x += math.cos(a) * L / 7; y += math.sin(a) * L / 7; pts.append((x, y))
            c.drawPath(poly(pts, False), P(0x2A1512, .75, stroke=5)); c.drawPath(poly(pts, False), P(0xFF7A45, .8 * k, stroke=3))
        c.restore()
    # mar
    def ola(x):
        y = 405 + 5 * math.sin(x / 46 + t * 2.1) + 3 * math.sin(x / 23 - t * 3)
        if post > 0:
            for v in (-1, 1):
                y -= 78 * min(1, post * 3) * math.exp(-((x - 900 - v * post * 300) / 130) ** 2)
        return y
    xs = list(range(-300, 1181, 12))
    fondo = [(x, float(np.interp(x, _X, _TOP))) for x in range(-300, int(FOSA) + 1, 20)] + sup[:6]
    mar = poly([(x, ola(x)) for x in xs] + fondo[::-1])
    c.save(); c.clipPath(cont, skia.ClipOp.kDifference, True)
    c.drawPath(mar, P(shader=vgrad(395, 820, 0x3F97A0, 0x1B5566, a=.93)))
    c.save(); c.clipPath(mar, True)
    for k in range(9):
        x = -200 + k * 165 + 24 * math.sin(t * .4 + k)
        c.drawPath(poly([(x, 380), (x + 60, 380), (x - 60, 900), (x - 210, 900)]), P(CREAM, .06))
    for k in range(1, 6):
        c.drawPath(smooth([(x, ola(x) + k * 34 + 5 * math.sin(x / 70 + k + t)) for x in xs[::3]]), P(0x9CD0CB, .32 - k * .045, stroke=4, dash=((80, 60), k * 37 + t * 22)))
    c.restore()
    c.drawPath(smooth([(x, ola(x)) for x in xs]), P(FOAM, 1, stroke=7))
    c.restore()
    bx = 640
    bote(c, bx, ola(bx) - 12, .55, RED, math.degrees(math.atan2(ola(bx + 40) - ola(bx - 40), 80)))
    # casas en la costa
    for k, x in enumerate((1138, 1176, 1212, 1250)):
        X, Y = x + dx(x), 394 + dy(x) - (x - 1138) * .05
        c.save(); c.translate(X, Y); c.rotate(2.5 * ten + (9 * math.exp(-post) * math.sin(t * 40 + k) if post > 0 else 0))
        c.drawRect(skia.Rect.MakeLTRB(-13, -24, 13, 4), P([CREAM, RED, 0x3F7C88, CREAM][k]))
        c.drawPath(poly([(-17, -23), (0, -40), (17, -23)]), P(0x7A3324)); c.restore()
    # nombres
    a = sm(desde, desde + .6, t)
    x, y = 250 + av * .8, 742
    text(c, nombre, 520, y, 46, CREAM, a, space=3)
    for k in range(3):
        xx = 520 + 180 + k * 30 + 10 * ((t * 1.6) % 1)
        c.drawPath(poly([(xx, y - 32), (xx + 17, y - 16), (xx, y)], False), P(OCHRE, a * (.4 + .3 * k), stroke=8))
    text(c, tierra, 1570, 520, 60, CREAM, sm(desde + .8, desde + 1.4, t), space=5)
    c.restore()
    if rompe - 3.4 < t < rompe:
        k = back((t - rompe + 3.4) / .35) * (1 + .03 * math.sin(t * 16))
        c.save(); c.translate(1010, 815); c.scale(k, k)
        c.drawRoundRect(skia.Rect.MakeLTRB(-190, -52, 190, 36), 8, 8, P(0x080C10, .8)); text(c, "ATASCADA", 0, 20, 66, 0xFF6A55, space=5); c.restore()
    if 0 < post < .3:
        c.drawPaint(P(0xFFF4DC, .85 * (1 - post / .3)))


# ---------- 2. La fractura de Chile ----------
@lru_cache(None)
def _geo(n):
    return [np.array(r) for r in json.loads((ROOT / f"assets/geo/{n}.json").read_text())]


PXG = 100.0  # px por grado de latitud


def _m(lon, lat):
    return (lon + 73) * PXG * math.cos(math.radians(41)), -(lat + 41.5) * PXG


@lru_cache(None)
def _chile():
    p = skia.Path()
    k = PXG * math.cos(math.radians(41))
    for r in _geo("chile"):
        p.addPoly([skia.Point(float((x + 73) * k), float(-(y + 41.5) * PXG)) for x, y in r], True)
    p.setFillType(skia.PathFillType.kEvenOdd)
    return p


_FA = [(-74.35, -37.3), (-74.55, -38.2), (-74.75, -39.2), (-75.0, -40.3), (-75.2, -41.4), (-75.4, -42.5), (-75.65, -43.6), (-75.95, -44.8), (-76.3, -46.2)]


@lru_cache(None)
def _falla():
    p = np.array([_m(*q) for q in _FA])
    s = np.linspace(0, len(p) - 1, 400)
    q = np.column_stack([np.interp(s, range(len(p)), p[:, 0]), np.interp(s, range(len(p)), p[:, 1])])
    r = random.Random(2)
    j = np.array([r.uniform(-1, 1) for _ in range(400)])
    q[:, 0] += np.convolve(j, np.ones(5) / 5, "same") * 7
    L = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])
    return q, L


def fractura(c, t, d):
    q, L = _falla()
    prog = sm(.55, 5.35, t) * .35 + .65 * max(0, min(1, (t - .55) / 4.8))
    tip = prog * L[-1]
    fin = sm(5.0, 6.1, t)
    tx, ty = (float(np.interp(tip, L, q[:, i])) for i in (0, 1))
    z = lerp(lerp(2.3, 2.0, sm(0, 4, t)), 1.02, fin)
    cx, cy = lerp(tx + 130, -270, fin), lerp(ty + 40, 5, fin)
    tem = 7 * sm(.5, .8, t) * (1 - sm(5.3, 6.2, t))
    c.drawPaint(P(0x2B6F7D))
    c.save()
    c.translate(960 + tem * math.sin(t * 57), 540 + tem * math.sin(t * 71 + 2)); c.scale(z, z); c.translate(-cx, -cy)
    c.drawRect(skia.Rect.MakeLTRB(-2200, -1400, 2200, 1400), P(shader=skia.GradientShader.MakeLinear([(-900, 0), (0, 0)], [argb(0x174552), argb(0x34808C)])))
    for g in range(-90, -55, 2):
        x, _ = _m(g, 0); c.drawLine(x, -1400, x, 1400, P(CREAM, .10, stroke=1.5))
    for g in range(-54, -28, 2):
        _, y = _m(0, g); c.drawLine(-2200, y, 2200, y, P(CREAM, .10, stroke=1.5))
    r = random.Random(4)
    for _ in range(70):  # olas del mapa
        x, y = r.uniform(-1500, -190), r.uniform(-700, 700)
        o = 5 * math.sin(t * 1.4 + x)
        c.drawPath(smooth([(x - 26, y + o), (x - 13, y - 7 + o), (x, y + o), (x + 13, y - 7 + o), (x + 26, y + o)]), P(0x9CD0CB, .33, stroke=3))
    ch = _chile()
    for w, a in ((64, .10), (42, .13), (22, .18)):
        c.drawPath(ch, P(0x9CD0CB, a, stroke=w))
    c.save(); c.translate(7, 9); c.drawPath(ch, P(0x0C2A34, .5)); c.restore()
    c.drawPath(ch, P(shader=skia.GradientShader.MakeLinear([(-60, 0), (420, 0)], [argb(0xE8B368), argb(0xD0954B)])))
    c.drawPath(ch, P(0x7A4A2A, .9, stroke=2.2))
    c.save(); c.clipPath(ch, True)
    r = random.Random(9)
    for lat in np.arange(-34, -50, -.21):  # Andes
        for k in range(2):
            lon = -70.6 - (max(0, -lat - 36) * .16) + r.uniform(-.35, .35) + k * .5
            x, y = _m(lon, lat + r.uniform(-.08, .08)); s = r.uniform(11, 21)
            c.drawPath(poly([(x - s, y), (x, y - s * 1.35), (x + s, y)]), P(0xA0622F))
            c.drawPath(poly([(x, y - s * 1.35), (x + s, y), (x + s * .1, y)]), P(0x7A4527))
            c.drawPath(poly([(x - s * .32, y - s * .9), (x, y - s * 1.35), (x + s * .32, y - s * .9), (x, y - s * .7)]), P(FOAM))
    # ondas sísmicas en tierra
    for k in range(14):
        t0 = .55 + k * .36
        if t > t0 and t0 < 5.4:
            pr = max(0, min(1, (t0 - .55) / 4.8)); x, y = (float(np.interp(pr * L[-1], L, q[:, i])) for i in (0, 1))
            rr = (t - t0) * 330
            c.drawCircle(x, y, rr, P(RED, .7 * max(0, 1 - rr / 520), stroke=7))
    c.restore()
    # línea de falla por abrir
    todo = poly(q, False)
    c.drawPath(todo, P(0x0C2A34, .55, stroke=5, dash=((14, 12), 0)))
    # cremallera
    if tip > 2:
        n = max(2, int(np.searchsorted(L, tip)))
        cen = np.vstack([q[:n], [tx, ty]])
        ll = np.append(L[:n], tip)
        gap = 21 * np.clip((tip - ll) / 170, 0, 1) ** .8 * (np.clip(ll / 60, 0, 1) ** .6)
        tg = np.gradient(cen, axis=0); nn = np.maximum(np.hypot(*tg.T), 1e-6)
        nor = np.column_stack([-tg[:, 1], tg[:, 0]]) / nn[:, None]
        A, B = cen + nor * gap[:, None], cen - nor * gap[:, None]
        hueco = poly(np.vstack([A, B[::-1]]))
        c.drawPath(hueco, P(0xFF5A30, .8, blur=20)); c.drawPath(hueco, P(0xFF5A30, .5, stroke=20, blur=10))
        c.drawPath(hueco, P(0x5A0F12)); 
        c.save(); c.clipPath(hueco, True)
        c.drawPath(poly(cen, False), P(0xFF6A2E, 1, stroke=17, blur=6)); c.drawPath(poly(cen, False), P(0xFFE9A8, 1, stroke=6, blur=2)); c.restore()
        for s in (1, -1):
            c.drawPath(poly(cen + nor * (gap * s)[:, None], False), P(CREAM, stroke=4.5))
        for k, l in enumerate(np.arange(8, tip, 15)):  # dientes alternos
            s = 1 if k % 2 else -1
            x, y = (np.interp(l, ll, cen[:, i]) for i in (0, 1)); nx, ny = (np.interp(l, ll, nor[:, i]) for i in (0, 1)); g = np.interp(l, ll, gap)
            x0, y0 = x + nx * s * (g + 5), y + ny * s * (g + 5); x1, y1 = x + nx * s * (g - 8), y + ny * s * (g - 8)
            c.drawLine(float(x0), float(y0), float(x1), float(y1), P(CREAM, stroke=6, cap=False))
        c.save(); c.translate(tx, ty)  # cursor
        c.drawCircle(0, 0, 46, P(0xFFD08A, .5 * (1 - fin), blur=18))
        c.drawRoundRect(skia.Rect.MakeLTRB(-15, -26, 15, 12), 7, 7, P(RED)); c.drawRoundRect(skia.Rect.MakeLTRB(-6, 2, 6, 40), 5, 5, P(0x8E211B)); c.drawCircle(0, -10, 5, P(CREAM)); c.restore()
    u = 1 / z
    for name, lon, lat in (("CONCEPCIÓN", -73.05, -36.83), ("VALDIVIA", -73.24, -39.81), ("PUERTO MONTT", -72.94, -41.47), ("CASTRO", -73.76, -42.48)):
        x, y = _m(lon, lat)
        g = sm(0, .3, (ty - y) / 90)
        jx = 4 * math.sin(t * 50 + lat) * g * (1 - fin)
        c.drawCircle(x + jx, y, 9 * u ** .6, P(mix(PETROL, RED, g))); c.drawCircle(x + jx, y, 9 * u ** .6, P(CREAM, stroke=3 * u ** .6))
        text(c, name, x + jx + 20 * u ** .6, y + 9 * u ** .6, 40 * u ** .75, 0x2A1A12, 1, "l", halo=0xE8B368)
    c.restore()
    if fin > 0:  # cota de 1.000 km
        y0, y1 = (540 + (q[i, 1] - 5) * 1.02 for i in (0, -1)); x = 960 + (q[-1, 0] + 270) * 1.02 - 75
        ym = lerp(y0, y1, fin)
        c.drawLine(x, y0, x, ym, P(CREAM, fin, stroke=6)); c.drawLine(x - 24, y0, x + 24, y0, P(CREAM, fin, stroke=6)); c.drawLine(x - 24, ym, x + 24, ym, P(CREAM, fin, stroke=6))
    km = 1000 * prog
    rotulo(c, t, .7, d + 1, ("+" if km > 995 else "") + miles(km) + " KM", "DE FRACTURA", "+1.000 KM")
    text(c, "N", 1800, 130, 60, CREAM, .9); c.drawPath(poly([(1800, 150), (1822, 214), (1800, 200), (1778, 214)]), P(RED))


# ---------- 3. El mar se retira ----------
def _pez(c, x, y, s, ang, rgb):
    c.save(); c.translate(x, y); c.rotate(ang); c.scale(s, s)
    p = skia.Path(); p.moveTo(-34, 0); p.quadTo(-4, -20, 30, -2); p.quadTo(-4, 17, -34, 0); p.close()
    c.drawPath(poly([(-28, 0), (-52, -15), (-46, 0), (-52, 14)]), P(mix(rgb, DARK, .25)))
    c.drawPath(p, P(rgb)); c.save(); c.clipPath(p, True); c.drawRect(skia.Rect.MakeLTRB(-40, 3, 40, 24), P(FOAM, .55)); c.restore()
    c.drawCircle(18, -4, 3, P(DARK)); c.restore()


def mar_se_retira(c, t, d, r0=1.7, r1=6.2, tropical=False, gente=0, ola=None):
    ret = sm(r0, r1, t)
    HZ = 400
    c.save()
    z = lerp(1.0, 1.10, sm(0, d, t)); c.translate(960, 560); c.scale(z, z); c.translate(-960, -lerp(560, 580, t / d))
    c.drawRect(skia.Rect.MakeLTRB(-100, -100, W + 100, HZ + 4), P(shader=vgrad(0, HZ, 0x8FB9B4, 0xE9DDB8, 0xF4CF8E)))
    c.drawCircle(1390, 300, 54, P(FOAM, .9)); c.drawCircle(1390, 300, 96, P(FOAM, .18))
    nubes(c, t, 170, FOAM, .7, 12, 6, 1.25, 10); nubes(c, t, 300, 0xF2DDB4, .6, 13, 5, .7, 6)
    c.drawPath(poly([(-100, HZ + 4), (-100, 330), (80, 296), (210, 332), (360, 310), (520, 372), (700, HZ + 4)]), P(0x5E8C8C))
    c.drawPath(poly([(1500, HZ + 4), (1640, 362), (1790, 340), (1900, 300), (2020, 290), (2020, HZ + 4)]), P(0x5E8C8C))
    if ola is not None and t > ola:  # la ola asoma en el horizonte y crece hasta tapar el cielo
        k = sm(ola, d, t) ** 1.5; hh = 14 + 330 * k
        def cr(x): return HZ - hh * (.86 + .14 * math.sin(x / 260 + 1)) - 7 * k * math.sin(x / 40 + t * 3)
        X = list(range(-100, W + 101, 20)); muro = poly([(x, cr(x)) for x in X] + [(W + 100, HZ + 30), (-100, HZ + 30)])
        c.drawPath(muro, P(shader=vgrad(HZ - hh, HZ + 20, 0x3F939B, 0x1F5F70, 0x12303C))); c.save(); c.clipPath(muro, True)
        for q in range(26): c.drawLine(q * 82 - 60, HZ + 30, q * 82 - 20 + 30 * math.sin(q), HZ - hh, P(0x9CD0CB, .35, stroke=5, dash=((50, 34), -t * 150 - q * 31)))
        c.restore()
        rr = random.Random(5)
        for q in range(150):
            x = rr.uniform(-100, W + 100); c.drawCircle(x, cr(x) + rr.uniform(-6, 10) * k, (4 + 17 * k) * rr.uniform(.5, 1) * (1 + .2 * math.sin(t * 6 + q)), P(FOAM))
    # fondo marino descubierto
    c.drawRect(skia.Rect.MakeLTRB(-100, HZ, W + 100, H + 100), P(shader=vgrad(HZ, H, 0xB9A078, 0xA57F52, 0x8D6238)))
    r = random.Random(6)
    for k in range(46):  # ondulaciones de arena mojada en perspectiva
        f = (k / 46) ** 1.9; y = HZ + 14 + f * 560
        pts = [(x, y + (3 + 11 * f) * math.sin(x / (60 + 210 * f) + k * 2.3)) for x in range(-100, W + 101, 40)]
        c.drawPath(smooth(pts), P(0x6E4A2C if k % 2 else 0xD9BC8A, .30, stroke=1.5 + 7 * f))
    for _ in range(16):  # charcos que reflejan el cielo
        f = r.random() ** 1.3; y = HZ + 40 + f * 470; x = r.uniform(-60, W); w = (60 + 300 * f) * r.uniform(.5, 1.1)
        c.drawOval(skia.Rect.MakeXYWH(x, y, w, w * .11), P(0xBFD2C4, .8)); c.drawOval(skia.Rect.MakeXYWH(x + w * .12, y + w * .02, w * .5, w * .035), P(FOAM, .7))
    for _ in range(20):  # rocas y algas
        f = r.random(); y = HZ + 34 + f * 470; x = r.uniform(-40, W); s = 10 + 40 * f
        c.drawOval(skia.Rect.MakeXYWH(x - s * .2, y - s * .06, s * 2.4, s * .34), P(0x4A3222, .4))
        if r.random() < .5:
            c.drawPath(smooth([(x, y + s * .1), (x + s * .25, y - s * .6), (x + s, y - s * .75), (x + s * 1.7, y - s * .3), (x + s * 1.9, y + s * .1)], True), P(0x55493F))
        else:
            for k in range(5):
                c.drawPath(smooth([(x, y), (x + s * (.3 + k * .3), y - s * .2 - k), (x + s * (.8 + k * .28), y + s * .1 * (k - 2))]), P(0x4F6B3C, .95, stroke=3 + 5 * f))
    peces = []
    for k in range(34):
        f = [.08, .16, .25, .34, .45, .55, .66, .78][k % 8] + r.uniform(-.03, .03)
        peces.append((f, r.uniform(120, W - 120), r.uniform(0, 6), r.uniform(1.5, 2.5), r.choice([0x8FB3B8, RED, 0xB9C4BE, ORANGE])))
    peces = [q for q in peces if not any(abs(q[1] - bx) < 210 for bx in (560, 1330, 1500))]
    borde = lerp(955, HZ + 20, ret)

    def orilla(x, o=0): return borde + o + (3 + 26 * (borde - HZ) / 560) * (math.sin(x / 330 + t * .8) + .45 * math.sin(x / 120 - t * 1.6))
    objetos = [(y, "b", x, s, col, inc) for x, y, s, col, inc in ((1330, 520, .62, PETROL, -13), (560, 610, .98, RED, 12), (1500, 742, 1.55, 0xC9762F, -15))]
    objetos += [(HZ + 40 + f * 520, "p", x, f, fa, v, col) for f, x, fa, v, col in peces]

    def pinta(o, seco):
        if o[1] == "b":
            y, _, x, s, col, inc = o
            k = sm(0, 1, (y - borde) / 60)
            ang = lerp(2.4 * math.sin(t * 1.5 + x), inc + 4 * math.exp(-max(0, (y - borde) / 70)) * math.sin(t * 6), k)
            yy = y - 6 * s + (1 - k) * 5 * math.sin(t * 1.8 + x)
            if k > .3:
                c.drawOval(skia.Rect.MakeXYWH(x - 130 * s, y + 4 * s, 270 * s, 34 * s), P(0x3A2417, .45 * k))
            c.save()
            if k < 1: c.clipRect(skia.Rect.MakeLTRB(-300, -300, W + 300, yy + (9 + 40 * k) * s), skia.ClipOp.kIntersect, True)
            bote(c, x, yy, s, col, ang); c.restore()
            if k < .6: c.drawPath(smooth([(x + q * s, yy + (9 + 3 * math.sin(q / 14 + t * 4)) * s) for q in range(-112, 113, 14)]), P(FOAM, .9 * (1 - k), stroke=7 * s))
        elif seco:
            y, _, x, f, fa, v, col = o
            s = .32 + f * 1.15; u = (t * v / 1.4 + fa) % 1.6
            h = math.sin(math.pi * u) * 95 * s if u < 1 else 0
            g = math.sin(math.pi * 2 * u) * 55 if u < 1 else 6 * math.sin(t * 25)
            c.drawOval(skia.Rect.MakeXYWH(x - 34 * s, y - 2, 70 * s, 12 * s), P(0x3A2417, .4))
            _pez(c, x, y - h, s, g, col)
            if u < .25:
                for j in (-1, 1): c.drawCircle(x + j * 40 * s, y - 60 * s * u, 5 * s, P(FOAM, 1 - 4 * u))
    objetos.sort(key=lambda o: o[0])
    for o in objetos:
        if o[0] > borde + 12: pinta(o, True)
    # agua
    xs = range(-100, W + 101, 24)
    agua = poly([(-100, HZ)] + [(W + 100, HZ)] + [(x, orilla(x)) for x in reversed(xs)])
    c.drawPath(smooth([(x, orilla(x, 16)) for x in xs]), P(0x5D3D24, .4, stroke=34, blur=9))
    c.drawPath(agua, P(shader=vgrad(HZ, max(borde, HZ + 60), 0x2E7785, 0x3F939B, 0x7DBFB6)))
    c.save(); c.clipPath(agua, True)
    for k in range(26):
        f = ((k / 26 - t * .05 * (1 + 2 * ret)) % 1) ** 1.9; y = HZ + 6 + f * 560
        c.drawPath(smooth([(x, y + (2 + 9 * f) * math.sin(x / (50 + 190 * f) + k * 1.9 + t * 1.2)) for x in range(-100, W + 101, 36)]),
                   P(0xD8EEE4, .42, stroke=1.5 + 5 * f, dash=((60 + 200 * f, 50 + 160 * f), k * 91 + t * 30)))
    c.drawOval(skia.Rect.MakeLTRB(1300, HZ - 30, 1480, HZ + 190), P(FOAM, .28, blur=18))
    c.restore()
    for o, a, w in ((0, 1, 15), (-24, .75, 7), (-50, .5, 4)):
        kk = .3 + .7 * (borde - HZ) / 560
        c.drawPath(smooth([(x, orilla(x, o * kk)) for x in xs]), P(FOAM, a, stroke=w * kk + 2))
    for o in objetos:
        if o[0] <= borde + 12: pinta(o, False)
    rg = random.Random(44)
    for k in range(gente):  # curiosos que caminan hacia el agua
        f, x = rg.random(), rg.uniform(500, W - 80); y0 = 1000 - 40 * f; y = max(borde + 46 + 170 * f, y0 - 62 * t * (.7 + .6 * f)); e = .16 + .84 * (y - HZ) / 600
        c.drawOval(skia.Rect.MakeXYWH(x - 30 * e, y - 5 * e, 90 * e, 13 * e), P(0x3A2417, .4)); persona(c, x, y, 165 * e, rg.choice([RED, CREAM, ORANGE, PETROL, 0x6F8F58]), t * 7 + k, 1 if y > borde + 47 + 170 * f else 0)
    # flechas de retirada
    a = sm(r0 + .1, r0 + .6, t) * (1 - sm(r1 - 1.6, r1 - .8, t))
    if a > 0:
        for x in (330, 960, 1590):
            for k in range(3):
                y = borde - 40 - k * 34 - 30 * ((t * 1.7) % 1)
                if y > HZ + 20: c.drawPath(poly([(x - 34, y + 20), (x, y), (x + 34, y + 20)], False), P(FOAM, a * (.9 - .25 * k), stroke=9))
    # primer plano: playa seca con hierba
    pts = [(x, 985 + 16 * math.sin(x / 260) + 6 * math.sin(x / 90)) for x in range(-100, W + 101, 30)]
    c.drawPath(poly(pts + [(W + 100, H + 200), (-100, H + 200)]), P(shader=vgrad(960, 1090, 0xE3B468, 0xC4873E)))
    if tropical:
        palmera(c, 90, 1010, 620, t, .16); palmera(c, 330, 1050, 430, t + 1, -.1); palmera(c, 1820, 1030, 560, t + 2, -.18)
    r = random.Random(31)
    for _ in range(0 if tropical else 90):
        x = r.choice([r.uniform(-60, 420), r.uniform(1480, W + 60)]); b = 1040 + r.uniform(-20, 60); h = r.uniform(50, 120); v = 10 * math.sin(t * 1.6 + x / 90)
        c.drawPath(smooth([(x, b), (x + v * .3, b - h * .6), (x + v + r.uniform(-16, 16), b - h)]), P(r.choice([0x4F6B3C, 0x6F8F58, 0x3C5434]), 1, stroke=5))
    c.restore()


# ---------- 4. Muchos bajan a mirar (vista cenital, sombras largas) ----------
def _bajan_cenital(c, t, d):
    c.save(); c.translate(960, 540); z = lerp(1.18, 1.0, sm(0, d, t)); c.scale(z, z); c.rotate(-4); c.translate(-960, -540 - 24 * t)
    c.drawRect(skia.Rect.MakeLTRB(-300, -300, W + 300, H + 400), P(shader=vgrad(-100, 1100, 0x9C7447, 0xB98E5A, 0xE3B468)))
    for k in range(48):
        y = -260 + k * 24
        c.drawPath(smooth([(x, y + 9 * math.sin(x / 95 + k * .9) + 6 * math.sin(x / 37 + k * 2)) for x in range(-300, W + 301, 32)]), P(0x7A5430 if k % 2 else 0xD9BC8A, .34 * (1 - sm(30, 48, k)), stroke=6))
    r = random.Random(3)
    for _ in range(15):
        x, y, w = r.uniform(-100, W), r.uniform(60, 640), r.uniform(80, 240)
        c.drawOval(skia.Rect.MakeXYWH(x, y, w, w * .42), P(0x7FA9A5, .75)); c.drawOval(skia.Rect.MakeXYWH(x + w * .2, y + w * .06, w * .4, w * .1), P(FOAM, .6))
    # el mar, lejos, arriba; al final empieza a volver
    vuelta = sm(1.7, d, t)
    def eje(x, o=0): return 26 + 74 * vuelta + o + 14 * math.sin(x / 170 + t) + 7 * math.sin(x / 60 - t * 2)
    xs = list(range(-300, W + 301, 24))
    c.drawPath(poly([(-300, -400), (W + 300, -400)] + [(x, eje(x)) for x in reversed(xs)]), P(mix(TEAL, PETROL, vuelta)))
    for o, w, a in ((0, 16, 1), (-26, 6, .7), (-56, 4, .45)): c.drawPath(smooth([(x, eje(x, o)) for x in xs]), P(FOAM, a, stroke=w))
    # huellas y personas
    r = random.Random(21)
    gente = sorted(((r.uniform(120, W - 260), r.uniform(330, 1120), r.uniform(80, 120), r.choice([RED, PETROL, CREAM, ORANGE, 0x4F6B3C, 0xB9C4BE]), r.uniform(0, 6)) for _ in range(27)), key=lambda q: q[1])
    for x0, y0, v, col, fa in gente:
        dirx = .22 * math.sin(fa); x, y = x0 + dirx * v * t, y0 - v * t
        for k in range(1, 15):
            q = (math.floor((t * v) / 26) - k) * 26 / v
            c.drawOval(skia.Rect.MakeXYWH(x0 + dirx * v * q + (9 if k % 2 else -9) - 4, y0 - v * q + 8, 8, 14), P(0x5D3D24, .5 * (1 - k / 15)))
        ph = t * v / 26 * math.pi + fa; s = math.sin(ph)
        c.save(); c.translate(x, y)  # sombra larga, con la zancada
        c.rotate(104); c.scale(1.05, 1.75)
        for k in (1, -1):
            c.drawLine(0, -52, 17 * s * k, 0, P(0x3A2417, .55, stroke=11)); c.drawLine(0, -88, -19 * s * k, -58, P(0x3A2417, .55, stroke=8))
        c.drawRoundRect(skia.Rect.MakeLTRB(-13, -98, 13, -48), 9, 9, P(0x3A2417, .55)); c.drawCircle(0, -112, 12, P(0x3A2417, .55)); c.restore()
        c.save(); c.translate(x, y); c.rotate(math.degrees(dirx)); c.scale(1.3, 1.3)
        for k in (1, -1):
            c.drawOval(skia.Rect.MakeXYWH(-6 + 8 * k - 1, -12 * s * k - 8, 9, 18), P(DARK)); c.drawOval(skia.Rect.MakeXYWH(19 * k - 6, 10 * s * k - 9, 12, 18), P(mix(col, DARK, .25)))
        c.drawOval(skia.Rect.MakeLTRB(-23, -11, 23, 12), P(col)); c.drawCircle(0, -2, 11, P([DARK, 0x6B452A, 0x23262B][int(fa) % 3])); c.restore()
    c.restore()


# ---------- 5. El muro de agua, a escala ----------
M = 57.0  # px por metro
SUELO = 915


def _casa(c, x, w, h, col, tejado, ang=0.0):
    c.save(); c.translate(x, SUELO); c.rotate(ang)
    c.drawRect(skia.Rect.MakeLTRB(0, -h, w, 0), P(col))
    for k in range(int(h // 22)): c.drawLine(0, -k * 22, w, -k * 22, P(DARK, .16, stroke=2.5))
    c.drawRect(skia.Rect.MakeLTRB(w * .72, -h, w, 0), P(DARK, .16))
    c.drawPath(poly([(-22, -h + 4), (w * .5, -h - 92), (w + 22, -h + 4)]), P(tejado)); c.drawPath(poly([(w * .5, -h - 92), (w + 22, -h + 4), (w * .62, -h + 4)]), P(DARK, .2))
    for fy in range(max(1, int(h // 150))):
        for fx in (.16, .60):
            if fy == 0 and fx > .5: continue
            X, Y = w * fx, -70 - fy * 150
            c.drawRect(skia.Rect.MakeXYWH(X - 5, Y - 63, 62, 68), P(CREAM)); c.drawRect(skia.Rect.MakeXYWH(X, Y - 58, 52, 58), P(0xF2B65A)); c.drawLine(X + 26, Y - 58, X + 26, Y, P(CREAM, stroke=4)); c.drawLine(X, Y - 29, X + 52, Y - 29, P(CREAM, stroke=4))
    c.drawRect(skia.Rect.MakeXYWH(w * .58, -112, 58, 112), P(mix(tejado, DARK, .4))); c.restore()


def _muro(c, fx, h, t, a=1.0, SUELO=SUELO):
    """Ola de altura h (px) con el pie delantero en fx."""
    w = 1 + .02 * math.sin(t * 3)
    def q(x, y): return fx + x * h, SUELO + 40 - (y * (h + 40)) * w
    def forma(o=0.0):
        p = skia.Path(); p.moveTo(*q(-40, -.2)); p.lineTo(*q(-40, .62)); p.cubicTo(*q(-3.6, .62), *q(-2.4, .70 - o), *q(-1.5, .86 - o)); p.cubicTo(*q(-1.0, 1.0 - o), *q(-.55, 1.03 - o), *q(-.22 - o, .95 - o))
        p.cubicTo(*q(-.02 - o, .90 - o), *q(.08 - o * 1.3, .78 - o), *q(.10 - o * 1.4, .64 - o * .6)); p.cubicTo(*q(-.02 - o, .78 - o), *q(-.20 - o, .74 - o), *q(-.29 - o, .55)); p.cubicTo(*q(-.38 - o, .34), *q(-.22 - o, .12), *q(.10 - o * .8, 0)); p.lineTo(*q(.10, -.2)); p.close(); return p
    F = forma()
    c.save(); c.clipRect(skia.Rect.MakeLTRB(-400, -900, W + 400, SUELO + 16), skia.ClipOp.kIntersect, True)
    c.save(); c.translate(26, 0); c.drawPath(F, P(0x0C2A34, .35, blur=22)); c.restore()
    c.drawPath(F, P(shader=vgrad(SUELO - h, SUELO, 0x3F939B, 0x1F5F70, 0x12303C)))
    c.save(); c.clipPath(F, True)
    for k, (o, col) in enumerate(((.05, 0x56A9AA), (.12, 0x2C7A87), (.21, 0x46959B), (.31, 0x22687A), (.43, 0x3A8791), (.57, 0x1C5868))):
        c.save(); c.translate(-o * h * .5, o * h * .34 + 5 * math.sin(t * 2 + k)); c.drawPath(forma(o * .16), P(col)); c.restore()
    for k in range(17):  # agua que sube por la cara
        o = .03 + k * .055
        p = skia.Path(); p.moveTo(*q(.06 - o * 1.7, 0)); p.cubicTo(*q(-.25 - o * 1.35, .16), *q(-.42 - o, .38), *q(-.30 - o, .62)); p.quadTo(*q(-.22 - o, .84 - o * .15), *q(-.02 - o * 1.2, .86 - o * .2))
        c.drawPath(p, P(FOAM if k % 3 == 0 else 0x9CD0CB, .75 - k * .032, stroke=max(3, 10 - k * .45), dash=((h * .30, h * (.10 + .03 * (k % 4))), -t * 420 - k * 83)))
    r = random.Random(17)
    for _ in range(30):
        x, y = r.uniform(-5, -.8), r.uniform(.1, .6); X, Y = q(x, y)
        c.drawPath(smooth([(X - 60, Y), (X - 20, Y - 16), (X + 20, Y + 4), (X + 70, Y - 10)]), P(0x9CD0CB, .35, stroke=6))
    c.restore()
    c.restore()
    r = random.Random(23)  # espuma de la cresta y del pie
    def espuma(u):
        if u < .62: v = u / .62; return q(lerp(-1.55, -.22, v), .86 + .15 * math.sin(v * math.pi * .62) - .02 * v)
        v = (u - .62) / .38; return q(-.22 + .33 * math.sin(v * 1.57), .95 - .32 * v ** 1.5)
    bl = [(r.random(), r.uniform(.4, 1), r.uniform(0, 6)) for _ in range(120)]
    for col, esc, off in ((0x9CC9C6, 1.18, 10), (FOAM, 1.0, 0)):
        for u, s, f in bl:
            X, Y = espuma(u); rr = h * .042 * s * esc * (1 + .22 * math.sin(t * 5 + f)) * (.55 + .7 * u)
            c.drawCircle(X + 7 * math.sin(t * 4 + f), Y + off + 6 * math.cos(t * 5 + f), rr, P(col, a))
        for u, s, f in bl[:64]:
            X, Y = q(lerp(-.34, .30, u), .03 + .10 * s * math.sin(math.pi * min(1, u * 1.1)) * abs(math.sin(t * 4 + f)))
            c.drawCircle(X, Y + off, h * .05 * s * esc, P(col, a))
    for u, s, f in bl[:80]:  # salpicaduras
        k = (t * (.7 + s * .5) + f) % 1; X, Y = espuma(.45 + .55 * u)
        c.drawCircle(X + k * h * (.12 + .35 * s), Y - h * .20 * s * math.sin(k * 2.6) + k * k * h * .4, max(1.5, h * .013 * s * (1 - k * .5)), P(FOAM, 1 - k))


def muro_de_agua(c, t, d):
    lento = 5.0
    if t < 3.9: fx = lerp(-260, 560, (t / 3.9) ** 1.35)
    elif t < 8.3: fx = 560 + (t - 3.9) * 21
    else: fx = 652 + 1700 * (t - 8.3) ** 1.7
    h = 10 * M * lerp(.42, 1.0, sm(.2, 3.8, t))
    osc = sm(0, 4, t)
    c.save()
    tem = 2 + 3 * sm(2, 4, t) + 10 * sm(8.3, 8.8, t)
    z = lerp(1.10, 1.0, sm(0, 3.6, t)); c.translate(960 + tem * math.sin(t * 47), 700 + tem * math.sin(t * 59 + 1)); c.scale(z, z); c.translate(-960, -700)
    c.drawRect(skia.Rect.MakeLTRB(-200, -200, W + 200, H), P(shader=vgrad(0, 900, mix(0x8FB9B4, 0x35555F, osc), mix(0xE9DDB8, 0xB9A078, osc), mix(0xF4CF8E, 0xE9B46C, osc))))
    nubes(c, t, 150, mix(FOAM, 0x51707A, osc), .75, 41, 7, 1.8, 24); nubes(c, t, 290, mix(FOAM, 0x7F9393, osc), .55, 42, 6, 1.1, 14)
    c.drawPath(smooth([(-200, 900), (-200, 640), (180, 560), (480, 640), (820, 520), (1150, 610), (1480, 470), (1800, 560), (2140, 500), (2140, 900)], True), P(mix(0x7FA39A, 0x4B6C6C, osc)))
    c.drawPath(smooth([(700, 930), (900, 760), (1180, 700), (1500, 640), (1800, 610), (2140, 640), (2140, 930)], True), P(mix(0x6F8F58, 0x3F5B45, osc)))
    r = random.Random(2)
    for _ in range(34):
        x = r.uniform(960, 2060); y = lerp(800, 690, (x - 960) / 1000) + r.uniform(-10, 70); s = r.uniform(26, 54)
        c.drawPath(poly([(x - s * .45, y), (x, y - s * 1.8), (x + s * .45, y)]), P(mix(0x3C5434, 0x24403A, osc)))
    c.drawRect(skia.Rect.MakeLTRB(-200, SUELO, W + 200, H + 200), P(shader=vgrad(SUELO, H, 0xB98A4C, 0x7E5630)))
    c.drawRect(skia.Rect.MakeLTRB(-200, SUELO, W + 200, SUELO + 10), P(0xD9BC8A))
    for k in range(26): c.drawLine(k * 90 - 60 + (k % 3) * 20, SUELO + 30 + (k % 4) * 30, k * 90 + (k % 3) * 20, SUELO + 30 + (k % 4) * 30, P(0x5D3D24, .4, stroke=5))
    tb = .7 * sm(3, 4, t) * math.sin(t * 34)
    _casa(c, 1290, 210, 176, 0x3F7C88, 0x7A3324, tb); _casa(c, 1540, 236, 326, RED, 0x5A2A22, -tb); _casa(c, 1815, 200, 176, 0xE3B468, 0x7A3324, tb)
    c.drawLine(1255, SUELO, 1255, SUELO - 330, P(DARK, stroke=9)); c.drawLine(1225, SUELO - 312, 1285, SUELO - 312, P(DARK, stroke=7))
    c.drawPath(smooth([(1255, SUELO - 312), (1580, SUELO - 270 + 8 * math.sin(t * 5)), (2040, SUELO - 330)]), P(DARK, .8, stroke=3))
    huye = sm(3.0, 4.2, t)
    for k, (x, al, col, v) in enumerate(((1010, 1.72, CREAM, 0), (1105, 1.62, ORANGE, 34), (1178, 1.15, RED, 40), (1240, 1.7, PETROL, 46))):
        X = x + v * max(0, t - 3.0) * (1 + 3 * sm(8.2, 9, t))
        persona(c, X, SUELO + 6, al * M, col, t * 9 * huye + k if v else 0, huye if v else 0, 1 if v else -1, 0 if v else sm(4, 4.5, t) * .9)
    # regla de altura
    k10 = back((t - 4.85) / .7) if t > 4.85 else 0
    if t < 8.6 and k10 > 0:
        x, alt = 905, 10 * M * k10; al = 1 - sm(8.2, 8.5, t)
        c.drawLine(x, SUELO, x, SUELO - alt, P(0x080C10, .5 * al, stroke=16)); c.drawLine(x, SUELO, x, SUELO - alt, P(FOAM, al, stroke=8))
        for m in range(0, 11):
            if m * M <= alt + 1: c.drawLine(x, SUELO - m * M, x + (40 if m % 5 == 0 else 22), SUELO - m * M, P(FOAM, al, stroke=6))
        c.drawLine(x - 330, SUELO - alt, x + 60, SUELO - alt, P(RED, al, stroke=8, dash=((26, 16), 0)))
        c.drawRect(skia.Rect.MakeXYWH(x + 74, SUELO - alt - 76, 430, 134), P(0x080C10, .78 * al)); c.drawRect(skia.Rect.MakeXYWH(x + 74, SUELO - alt - 76, 10, 134), P(RED, al))
        text(c, f"{round(10 * min(1, k10))} M", x + 104, SUELO - alt + 30, 104, FOAM, al, "l"); text(c, "CORRAL", x + 326, SUELO - alt + 24, 44, OCHRE, al, "l", space=2)
        k9 = back((t - 6.65) / .5) if t > 6.65 else 0
        if k9 > 0:
            y = SUELO - 9 * M + 60; c.drawLine(x, SUELO - 9 * M, x + 40, SUELO - 9 * M, P(ORANGE, al, stroke=9)); c.drawLine(x + 40, SUELO - 9 * M, x + 74, y + 24, P(ORANGE, al, stroke=5))
            X = x + 74 + (1 - k9) * 160; aa = al * min(1, k9)
            c.drawRect(skia.Rect.MakeXYWH(X, y, 430, 88), P(0x080C10, .78 * aa)); c.drawRect(skia.Rect.MakeXYWH(X, y, 10, 88), P(ORANGE, aa))
            text(c, "9 M", X + 30, y + 67, 66, FOAM, aa, "l"); text(c, "PUERTO SAAVEDRA", X + 142, y + 57, 32, OCHRE, aa, "l", space=1)
        a = al * sm(5.4, 5.8, t); text(c, "1,7 M", 1010, SUELO + 66, 38, FOAM, a, halo=0x5D3D24)
    _muro(c, fx, h, t)
    c.restore()
    if t < 3.6:
        rotulo(c, t, .35, 3.6, "15–30 MIN", "DESPUÉS DEL TERREMOTO", x=1130, y=330)


# ---------- 6. El tsunami cruza el Pacífico ----------
EPI, HAW, JAP = (-74.5, -39.5), (-155.1, 19.7), (142.0, 39.0)


def _vec(lon, lat):
    lon, lat = np.radians(lon), np.radians(lat)
    return np.stack([np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)], -1)


@lru_cache(None)
def _mundo():
    return [_vec(r[:, 0], r[:, 1]) for r in _geo("mundo")]


def _gc(a, b, f):
    a, b = _vec(*a), _vec(*b); w = math.acos(float(a @ b))
    return (math.sin((1 - f) * w) * a + math.sin(f * w) * b) / math.sin(w)


PACIFICO = [(HAW, "HAWÁI", "15 H", "l"), (JAP, "JAPÓN", "22 H", "r")]


def cruza_pacifico(c, t, d, EPI=EPI, JAP=JAP, sitios=PACIFICO, t0=1.9, t1=6.2, avion=True, cartel=True, radios=(900, 452), giro=(.03, .52)):
    prog = .07 * sm(.2, t0 + .1, t) + .93 * max(0, min(1, (t - t0) / (t1 - t0))) ** 1.05
    g = sm(t0 - .2, t1 - .6, t)
    cen = _gc(EPI, JAP, lerp(*giro, g)); cen = cen / np.linalg.norm(cen)
    R = lerp(*radios, sm(t0 - .5, t0 + 1.9, t))
    X0, Y0 = lerp(1020, 1080, g), lerp(560, 545, g)
    norte = np.array([0, 0, 1.0]); e = np.cross(norte, cen); e /= np.linalg.norm(e); n = np.cross(cen, e)

    def pr(v): return X0 + R * (v @ e), Y0 - R * (v @ n), v @ cen
    c.drawPaint(P(shader=skia.GradientShader.MakeRadial((X0, Y0), 1300, [argb(0x24505E), argb(0x0B1D26)])))
    r = random.Random(1)
    for _ in range(190):
        x, y = r.uniform(0, W), r.uniform(0, H); c.drawCircle(x - 14 * t * r.random(), y, r.uniform(.8, 2.6), P(CREAM, .35 + .35 * math.sin(t * 2 + x)))
    c.drawCircle(X0, Y0, R + 26, P(0x7FC4C0, .35, blur=34))
    disco = skia.Path(); disco.addCircle(X0, Y0, R)
    c.drawPath(disco, P(shader=skia.GradientShader.MakeRadial((X0 - R * .3, Y0 - R * .35), R * 1.5, [argb(0x3E97A1), argb(0x216070), argb(0x103643)])))
    c.save(); c.clipPath(disco, True)

    def linea(V, paint):
        x, y, z = pr(V); p = skia.Path(); on = False
        for i in range(len(x)):
            if z[i] > 0:
                (p.lineTo if on else p.moveTo)(float(x[i]), float(y[i])); on = True
            else: on = False
        c.drawPath(p, paint)
    s = np.linspace(-180, 180, 121)
    for la in range(-60, 61, 20): linea(_vec(s, np.full_like(s, la)), P(CREAM, .13, stroke=2))
    for lo in range(-180, 180, 20): linea(_vec(np.full(61, lo), np.linspace(-85, 85, 61)), P(CREAM, .13, stroke=2))
    # frentes de onda: círculos máximos desde el epicentro
    E0 = _vec(*EPI); u = np.cross(E0, [0, 0, 1.0]); u /= np.linalg.norm(u); w = np.cross(E0, u)
    total = math.acos(float(E0 @ _vec(*JAP))); th = np.linspace(0, 2 * np.pi, 181)[:, None]
    ang = prog * total
    def anillo(a): return math.cos(a) * E0 + math.sin(a) * (np.cos(th) * u + np.sin(th) * w)
    for k in range(16, 0, -1):
        a = ang - k * .062
        if a > .01: linea(anillo(a), P(0x9CE0DA, .62 * (1 - k / 17), stroke=lerp(3, 7, 1 - k / 16) * R / 520))
    if ang > .005:
        linea(anillo(ang), P(FOAM, .55, stroke=26 * R / 520, blur=9)); linea(anillo(ang), P(FOAM, 1, stroke=9 * R / 520))
    # tierra
    p = skia.Path()
    for V in _mundo():
        x, y, z = pr(V)
        vis = z > 0
        if vis.sum() < 2: continue
        if vis.all():
            q = np.column_stack([x, y])
        else:  # tramos ocultos: se unen por el limbo, por el arco más corto
            k = int(np.argmax(vis & ~np.roll(vis, 1))); x, y, vis = np.roll(x, -k), np.roll(y, -k), np.roll(vis, -k)
            q, i, m = [], 0, len(x)
            while i < m:
                j = i
                while j < m and vis[j]: j += 1
                q += list(zip(x[i:j], y[i:j]))
                i = j
                while i < m and not vis[i]: i += 1
                sx, sy = (x[i], y[i]) if i < m else (x[0], y[0])
                a0, a1 = math.atan2(y[j - 1] - Y0, x[j - 1] - X0), math.atan2(sy - Y0, sx - X0)
                da = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
                q += [(X0 + R * 1.01 * math.cos(a0 + da * u_), Y0 + R * 1.01 * math.sin(a0 + da * u_)) for u_ in np.linspace(0, 1, 12)]
        p.addPoly([skia.Point(float(i), float(j)) for i, j in q], True)
    p.setFillType(skia.PathFillType.kEvenOdd)
    c.save(); c.translate(4, 6); c.drawPath(p, P(0x0C2A34, .5)); c.restore()
    c.drawPath(p, P(shader=vgrad(Y0 - R, Y0 + R, 0xE8B368, 0xD0954B))); c.drawPath(p, P(0x7A4A2A, .8, stroke=1.8))
    c.drawPath(disco, P(shader=skia.GradientShader.MakeRadial((X0 - R * .28, Y0 - R * .32), R * 1.42, [argb(0xFFFFFF, .10), argb(0, 0), argb(0x04141B, .72)])))
    c.restore()
    x, y, _ = pr(E0)  # epicentro
    for k in range(3):
        q = (t * .8 + k / 3) % 1; c.drawCircle(float(x), float(y), 14 + 70 * q, P(RED, (1 - q), stroke=6))
    c.drawCircle(float(x), float(y), 13, P(RED)); c.drawCircle(float(x), float(y), 13, P(FOAM, stroke=4))
    # avión a la par de la ola
    va = sm(3.0, 3.6, t) if avion else 0
    if va > 0:
        f = min(.955, prog + .012); ruta = np.array([_gc(EPI, JAP, i / 60 * f) for i in range(61)])
        linea(ruta * 1.0, P(ORANGE, va, stroke=6, dash=((18, 14), 0)))
        A, B = _gc(EPI, JAP, f), _gc(EPI, JAP, f - .01); xa, ya, _ = pr(A); xb, yb, _ = pr(B)
        c.save(); c.translate(float(xa), float(ya)); c.rotate(math.degrees(math.atan2(float(ya - yb), float(xa - xb)))); c.scale(1.5 * va, 1.5 * va)
        for off, col, al in ((7, 0x04141B, .45), (0, FOAM, 1)):
            c.save(); c.translate(off * .5, off); q = P(col, al)
            c.drawRoundRect(skia.Rect.MakeLTRB(-36, -6, 38, 6), 7, 7, q); c.drawPath(poly([(10, 0), (-14, -42), (-24, -42), (-8, 0), (-24, 42), (-14, 42)]), q); c.drawPath(poly([(-28, 0), (-40, -17), (-46, -17), (-38, 0), (-46, 17), (-40, 17)]), q); c.restore()
        c.drawCircle(27, 0, 4, P(PETROL)); c.restore()
    for (lo, la), name, hrs, an in sitios:
        v = _vec(lo, la); x, y, z = map(float, pr(v)); lleg = math.acos(float(E0 @ v))
        a = sm(.05, .2, z)
        if a <= 0: continue
        hit = ang >= lleg - .012; c.drawCircle(x, y, 11, P(RED if hit else PETROL, a)); c.drawCircle(x, y, 11, P(FOAM, a, stroke=4))
        if hit:
            q = min(1, (ang - lleg) * 5 + (.25 if name == "JAPÓN" else 0)); c.drawCircle(x, y, 11 + 60 * q, P(RED, 1 - q * .8, stroke=6))
        if an == "l": text(c, name, x + 26, y - 14, 44, FOAM, a, "l", halo=0x103643); (hit and text(c, hrs, x + 26, y + 34, 44, OCHRE, a, "l", halo=0x103643))
        else: text(c, name, x - 30, y - 24, 44, FOAM, a, "r", halo=0x103643); (hit and text(c, hrs, x - 30, y + 24, 44, OCHRE, a, "r", halo=0x103643))
    if not cartel: return
    v = 700 * (1 - (1 - min(1, max(0, (t - 3.3) / 1.0))) ** 3)
    rotulo(c, t, 3.2, d + 1, f"+{miles(v)} KM/H", "COMO UN AVIÓN DE PASAJEROS", "+700 KM/H")


# ---------- Personas de cerca ----------
def _cara(c, x, y, s, piel, pelo, ropa, t, mujer, susto, mira, fase):
    """Busto de frente. `susto` 0..1 abre ojos y boca; `mira` desplaza las pupilas."""
    c.save(); c.translate(x, y + 3 * math.sin(t * 2.2 + fase)); c.scale(s, s); c.rotate(1.6 * math.sin(t * 1.3 + fase))
    v = 9 * math.sin(t * 3 + fase); som = mix(piel, 0x8A3F22, .32)
    if mujer:
        c.drawPath(smooth([(-118, -60), (-128, 60), (-150 + v, 190), (-96 + v, 250), (0, 200), (100 + v, 250), (150 + v, 180), (126, 60), (118, -60)], True), P(mix(pelo, DARK, .4)))
    cuerpo = smooth([(-40, 80), (-46, 170), (-150, 206), (-232, 262), (-262, 620), (262, 620), (232, 262), (150, 206), (46, 170), (40, 80)], True)
    c.drawPath(cuerpo, P(ropa))
    c.drawPath(poly([(-44, 90), (-48, 186), (0, 236), (48, 186), (44, 90)]), P(som))
    if mujer:
        c.drawPath(smooth([(-120, 196), (-60, 246), (0, 262), (60, 246), (124, 196), (110, 164), (50, 214), (0, 226), (-50, 214), (-108, 164), (-120, 196)], True), P(RED))
        c.drawPath(smooth([(34, 240), (70, 330), (60 + v, 430), (112 + v, 420), (112, 320), (76, 232)], True), P(mix(RED, DARK, .2)))
    else:
        c.save(); c.clipPath(cuerpo, True)
        for k in range(8): c.drawLine(-270, 290 + k * 42, 270, 290 + k * 42, P(CREAM, .55, stroke=13, cap=False))
        c.restore()
        c.drawPath(poly([(-50, 180), (0, 252), (-74, 262), (-104, 200)]), P(CREAM)); c.drawPath(poly([(50, 180), (0, 252), (74, 262), (104, 200)]), P(CREAM))
    for k in (-1, 1): c.drawOval(skia.Rect.MakeXYWH(108 * k - 20, -22, 40, 62), P(som))
    cab = skia.Path(); cab.moveTo(-108, -40); cab.cubicTo(-112, -170, 112, -170, 108, -40); cab.cubicTo(110, 60, 62, 134, 0, 138); cab.cubicTo(-62, 134, -110, 60, -108, -40); cab.close()
    c.drawPath(cab, P(piel)); c.save(); c.clipPath(cab, True); c.drawRect(skia.Rect.MakeLTRB(38, -200, 160, 200), P(som, .55)); c.restore()
    for k in (-1, 1): c.drawCircle(66 * k, 50, 22, P(0xD9684A, .30))
    ciclo = (t + fase * .37) % 2.4; parp = 1 - max(0, 1 - abs(ciclo - 1.0) / .09)
    ab = max(.06, parp * (1 + .28 * susto))
    for k in (-1, 1):
        X = 44 * k
        c.save(); c.translate(X, 4); c.scale(1, ab); c.drawOval(skia.Rect.MakeLTRB(-23, -17, 23, 17), P(FOAM)); c.drawCircle(mira * 9, 1, 12, P(0x3A2417)); c.drawCircle(mira * 9 + 4, -4, 4, P(FOAM)); c.restore()
        c.drawArc(skia.Rect.MakeLTRB(X - 25, 4 - 20 * ab, X + 25, 4 + 22 * ab), 195, 150, False, P(DARK, stroke=6))
        yb = -32 - 15 * susto
        c.drawPath(smooth([(X - 28 * k, yb - 6 * susto + 2), (X, yb - 9), (X + 30 * k, yb + 6)]), P(pelo, stroke=10))
    c.drawPath(smooth([(3, 14), (13, 44), (-5, 50)]), P(mix(som, DARK, .25), stroke=5))
    if susto > .15: c.drawOval(skia.Rect.MakeLTRB(-19, 86 - 13 * susto, 19, 86 + 21 * susto), P(0x5A1E1A)); c.drawOval(skia.Rect.MakeLTRB(-11, 86 + 6 * susto, 11, 86 + 18 * susto), P(0xC4574A))
    else: c.drawPath(smooth([(-22, 84), (0, 89), (22, 84)]), P(0x7A2E22, stroke=6))
    if mujer:
        c.drawPath(smooth([(-122, 30), (-136, -110), (-62, -186), (30, -186), (132, -128), (122, 40), (104, -30), (62, -96), (-20, -118), (-88, -76), (-108, -10), (-122, 30)], True), P(pelo))
        for k in range(3): c.drawPath(smooth([(60, -110 + k * 5), (110 + v, -90 + k * 16), (150 + v * 2, -40 + k * 26)]), P(pelo, stroke=7 - k * 2))
    else:
        c.drawPath(smooth([(-120, 0), (-132, -120), (-54, -186), (50, -188), (130, -116), (118, 2), (96, -56), (66, -88), (40, -60), (10, -96), (-24, -58), (-52, -92), (-92, -50), (-120, 0)], True), P(pelo))
        for a in (-60, -10, 44): c.drawPath(smooth([(a, -160), (a + 14, -196), (a + 38 + v, -206)]), P(pelo, stroke=14))
    c.restore()


def _madre_e_hijo(c, t, d):
    c.save(); z = lerp(1.0, 1.09, t / d); c.translate(960, 600); c.scale(z, z); c.translate(-960, -600)
    c.drawPaint(P(shader=vgrad(0, 620, 0x8FB9B4, 0xF4CF8E))); nubes(c, t, 170, FOAM, .7, 77, 5, 1.6, 22)
    c.drawPath(smooth([(-100, 640), (-100, 420), (300, 330), (760, 430), (1200, 310), (1700, 400), (2020, 340), (2020, 640)], True), P(0x6F8F58))
    for k, (x, col) in enumerate(((90, RED), (300, 0xE3B468), (1500, 0x3F7C88), (1716, CREAM), (820, 0x3F7C88))):
        c.drawRect(skia.Rect.MakeXYWH(x, 470, 150, 130), P(mix(col, 0xF4CF8E, .3))); c.drawPath(poly([(x - 16, 474), (x + 75, 404), (x + 166, 474)]), P(mix(0x7A3324, 0xF4CF8E, .25))); c.drawRect(skia.Rect.MakeXYWH(x + 24, 505, 38, 42), P(0xFBE2A8))
    c.drawRect(skia.Rect.MakeLTRB(-100, 596, W + 100, H + 100), P(shader=vgrad(596, H, 0xE3B468, 0xA57F52)))
    for k, (x, col) in enumerate(((210, PETROL), (420, ORANGE), (1610, 0x4F6B3C), (1790, RED), (900, CREAM))): persona(c, x + 26 * t, 700 + 14 * (k % 3), 175, mix(col, 0xE3B468, .2), t * 7 + k, 1)
    k = sm(.75, 1.15, t); br = back(max(0, (t - .55) / .45)) if t > .55 else 0
    _cara(c, 1200, 420, 1.55, 0xD9A074, 0x3B2418, PETROL, t, True, k, lerp(.8, -.1, sm(.3, .5, t)), 1.0)
    _cara(c, 640, 640, 1.28, 0xE0A97C, 0x5A3520, ORANGE, t + .3, False, k, lerp(-.8, .1, sm(.15, .35, t)), 0.2)
    if br > 0:  # el niño señala hacia el mar
        X, Y = lerp(430, 300, br), lerp(1130, 640, br)
        c.drawPath(smooth([(410, 1110), (lerp(410, 330, br), lerp(1120, 920, br)), (X, Y)]), P(mix(ORANGE, DARK, .12), stroke=92))
        c.drawCircle(X, Y - 26, 44, P(0xE0A97C)); c.drawLine(X, Y - 40, X - 20, Y - 118, P(0xE0A97C, stroke=25))
    c.restore()


def bajan_a_mirar(c, t, d):
    corte = 1.36
    _bajan_cenital(c, t * 1.5, d) if t < corte else _madre_e_hijo(c, t - corte, d - corte)


# ---------- Energía: 25 veces ----------
def energia(c, t, d):
    c.drawPaint(P(shader=vgrad(0, H, CREAM, 0xEBCF98)))
    r = random.Random(1); X, Y, rp = 1235, 520, 74
    for k in range(48):
        a = k * math.pi / 24 + t * .03; c.drawPath(poly([(X, Y), (X + 2200 * math.cos(a), Y + 2200 * math.sin(a)), (X + 2200 * math.cos(a + .065), Y + 2200 * math.sin(a + .065))]), P(OCHRE, .20))
    def bola(x, y, rr, col, a=1.0):
        c.drawOval(skia.Rect.MakeXYWH(x - rr * .9, y + rr * .93, rr * 1.8, rr * .22), P(DARK, .20 * a, blur=6))
        q = skia.Path(); q.addCircle(x, y, rr); c.drawPath(q, P(col, a)); c.save(); c.clipPath(q, True); c.drawCircle(x - rr * .22, y - rr * .24, rr * 1.02, P(mix(col, FOAM, .16), a)); c.drawCircle(x - rr * .4, y - rr * .46, rr * .2, P(FOAM, .35 * a)); c.restore()
    k = back((t - .3) / .5) if t > .3 else 0
    if k: bola(380, 400, rp * k, ORANGE); text(c, "2010", 380, 575, 84, PETROL, min(1, k)); text(c, "MAGNITUD 8,8", 380, 628, 36, BROWN, min(1, k), space=2)
    une = sm(3.0, 3.5, t); n = 0
    ord_ = sorted(range(25), key=lambda i: (i % 5 - 2) ** 2 + (i // 5 - 2) ** 2 + r.random() * .3)
    if t < 3.5:
        for j, i in enumerate(ord_):
            t0 = .95 + j * .075
            if t < t0: continue
            n += 1; q = back((t - t0) / .35); gx, gy = X + (i % 5 - 2) * 164 * (1 - une), Y + (i // 5 - 2) * 164 * (1 - une)
            u = 1 - sm(0, .35, t - t0); vib = 3 * sm(2.5, 3.0, t)
            bola(lerp(gx, 380, u) + vib * math.sin(t * 60 + i), lerp(gy, 400, u) - 150 * math.sin(math.pi * u), rp * min(q, 1.1), mix(ORANGE, RED, une))
    if t > 3.25:
        q = back((t - 3.25) / .5); R = 370 * q; s = max(0, t - 3.4)
        for j in range(4):
            rr = 370 + ((s * .55 + j / 4) % 1) * 520; c.drawCircle(X, Y, rr, P(RED, .5 * (1 - (rr - 370) / 520) * min(1, s * 3), stroke=10))
        tem = 9 * math.exp(-s * 1.5) + 2; bola(X + tem * math.sin(t * 60), Y + tem * math.sin(t * 73), R, RED)
        a = sm(3.5, 3.8, t); text(c, "1960", X, Y + 50, 220, CREAM, a); text(c, "MAGNITUD 9,5", X, Y + 130, 58, 0xFFD9A0, a, space=3)
        if s < .25: c.drawPaint(P(0xFFF4DC, .7 * (1 - s / .25)))
        n = 25
    if t > .95: rotulo(c, t, .95, d + 1, f"×{max(1, n)}", "MÁS ENERGÍA QUE EN 2010", "×25")


# ---------- La tierra se hunde ----------
def tierra_hundida(c, t, d):
    MAR, px = 668, 92.0
    h = 1.25 * px * (sm(1.5, 3.7, t)); tem = 4 * sm(1.4, 1.7, t) * (1 - sm(3.4, 4, t))
    dc = sm(0, d, t)
    c.save(); z = lerp(1.02, 1.13, dc); c.translate(960 + tem * math.sin(t * 50), 640 + tem * math.sin(t * 63)); c.scale(z, z); c.translate(-960, -640)
    c.drawRect(skia.Rect.MakeLTRB(-100, -100, W + 100, H + 100), P(shader=vgrad(0, MAR, 0x3C6470, 0x9FA98E, 0xE9B46C)))
    c.drawCircle(560, 560, 80, P(ORANGE, .9)); c.drawCircle(560, 560, 150, P(ORANGE, .18)); nubes(c, t, 170, 0x6F8A8A, .7, 91, 6, 1.7, 9); nubes(c, t, 330, 0xD9B98A, .6, 92, 5, 1.0, 6)
    c.drawPath(smooth([(-100, 700), (-100, 560), (260, 600), (620, 610), (1000, 540), (1400, 480), (2020, 520), (2020, 700)], True), P(0x4B6C6C))
    c.drawRect(skia.Rect.MakeLTRB(-100, MAR - 14, W + 100, MAR + 60), P(shader=vgrad(MAR - 14, MAR + 60, 0x7DA79F, 0x2E7785)))
    c.save(); c.translate(0, h)
    def g(x): return 655 - 48 * sm(500, 900, x) + 5 * math.sin(x / 90) + 40 * (1 - sm(200, 560, x)) * 1.6
    xs = list(range(-100, W + 101, 20))
    # iglesia de madera
    c.save(); c.translate(1010, g(1010) + 4)
    c.drawRect(skia.Rect.MakeLTRB(-60, -170, 210, 0), P(0xE3B468)); c.drawPath(poly([(-60, -168), (-30, -236), (180, -236), (228, -168)]), P(0x7A3324)); c.drawRect(skia.Rect.MakeLTRB(-110, -250, 0, 0), P(CREAM)); c.drawRect(skia.Rect.MakeLTRB(-26, -250, 0, 0), P(DARK, .15))
    c.drawRect(skia.Rect.MakeLTRB(-92, -322, -18, -250), P(0xE3B468)); c.drawPath(poly([(-104, -320), (-55, -430), (-6, -320)]), P(0x7A3324)); c.drawLine(-55, -430, -55, -476, P(DARK, stroke=6)); c.drawLine(-69, -460, -41, -460, P(DARK, stroke=6))
    c.drawCircle(-55, -284, 17, P(DARK)); c.drawRoundRect(skia.Rect.MakeLTRB(-78, -84, -32, 20), 22, 22, P(0x5A2A22))
    for k in range(3): c.drawRoundRect(skia.Rect.MakeXYWH(30 + k * 58, -122, 28, 62), 14, 14, P(0x2F4A52))
    c.restore()
    for x, w, hh, col in ((640, 160, 112, RED), (1330, 176, 126, 0x3F7C88), (1590, 190, 118, CREAM)):
        c.save(); c.translate(x, g(x + 80) + 6); c.rotate((-2.4 if x < 700 else 1.6) * sm(1.5, 3.6, t)); c.drawRect(skia.Rect.MakeLTRB(0, -hh, w, 0), P(col)); c.drawRect(skia.Rect.MakeLTRB(w * .74, -hh, w, 0), P(DARK, .16)); c.drawPath(poly([(-18, -hh + 3), (w / 2, -hh - 76), (w + 18, -hh + 3)]), P(0x6B2D22))
        luz = 1 if t < 2.6 or (t < 3.0 and int(t * 14) % 2) else 0
        for k in (0, 1): c.drawRect(skia.Rect.MakeXYWH(22 + k * 74, -hh + 28, 44, 42), P(0xF2B65A if luz else 0x263A42)); c.drawRect(skia.Rect.MakeXYWH(22 + k * 74, -hh + 28, 44, 42), P(CREAM, stroke=5))
        c.restore()
    r = random.Random(14)
    for x in (500, 860, 1270, 1545, 1840):
        y = g(x) + 4
        for a, L in ((-1.57, 150), (-1.1, 90), (-2.1, 84), (-1.35, 128), (-1.85, 120)):
            yy = y - (0 if a == -1.57 else 60 + r.uniform(0, 34)); c.drawLine(x, yy, x + L * math.cos(a) * .8, yy + L * math.sin(a) * (1 if a == -1.57 else .7), P(DARK, stroke=9 if a == -1.57 else 5))
    c.drawPath(poly([(x, g(x)) for x in xs] + [(W + 100, 1300), (-100, 1300)]), P(shader=vgrad(610, 1000, 0x6F8F58, 0x8B6238, 0x5A3520)))
    for k, (col, w) in enumerate(((0x9C6A3C, 22), (0x6B4226, 30), (0xB07A46, 14), (0x54301E, 34))):
        c.drawPath(smooth([(x, g(x) * .5 + 420 + k * 68 + 9 * math.sin(x / 130 + k)) for x in xs]), P(col, .8, stroke=w))
    for k in range(16):  # cerca
        x = 560 + k * 84; c.drawLine(x, g(x) + 8, x + 2, g(x) - 34, P(CREAM, stroke=8))
        if k < 15: c.drawLine(x, g(x) - 22, x + 84, g(x + 84) - 22, P(CREAM, stroke=5))
    c.restore()
    # el nivel del mar no se mueve: es la tierra la que baja
    def ola(x): return MAR + 4 * math.sin(x / 48 + t * 2) + 2 * math.sin(x / 21 - t * 3)
    agua = poly([(x, ola(x)) for x in xs] + [(x, max(ola(x), g(x) + h)) for x in reversed(xs)])
    c.drawPath(agua, P(shader=vgrad(MAR, MAR + 130, 0x3F939B, 0x1F5F70, a=.80)))
    c.save(); c.clipPath(agua, True)
    for k in range(5): c.drawPath(smooth([(x, ola(x) + 14 + k * 20) for x in xs]), P(0xBFE3DA, .45 - k * .07, stroke=4, dash=((70, 60), k * 41 + t * 26)))
    c.drawOval(skia.Rect.MakeLTRB(470, MAR - 5, 650, MAR + 100), P(0xF2B65A, .4, blur=14)); c.restore()
    seg = [x for x in xs if g(x) + h > ola(x)]
    if len(seg) > 1: c.drawPath(smooth([(x, ola(x)) for x in seg]), P(FOAM, stroke=7))
    # cota
    a = sm(1.7, 2.0, t); y0 = g(1490); X = 1490
    c.drawLine(300, y0, W + 100, y0, P(FOAM, .9 * a, stroke=5, dash=((22, 16), 0)))
    if h > 8:
        y1 = y0 + h; c.drawLine(X, y0, X, y1, P(RED, a, stroke=10)); c.drawPath(poly([(X - 22, y1 - 24), (X, y1), (X + 22, y1 - 24)], False), P(RED, a, stroke=10))
    text(c, "NIVEL ANTERIOR DEL SUELO", 312, y0 - 16, 34, FOAM, a, "l", halo=0x3C5A5C, space=1)
    c.restore()
    rotulo(c, t, 2.2, d + 1, "+1 M" if h > px else f"{h / px:.1f} M".replace(".", ","), "SE HUNDIÓ LA COSTA", "+1 M", y=1010)
