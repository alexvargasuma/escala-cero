"""Ilustraciones dibujadas por código (sin IA ni cuota): donde importa que el dato sea exacto."""
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, S = 1344, 768, 2  # tamaño final y factor de suavizado
CREAM, OCHRE, DEEP_OCHRE = (246, 233, 202), (227, 168, 87), (196, 135, 62)
PETROL, RED, ORANGE = (30, 78, 95), (214, 58, 47), (233, 130, 52)
FONT = Path(__file__).resolve().parent.parent / "assets" / "fonts" / "Oswald.ttf"


def _font(size: int) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FONT), size * S)
    f.set_variation_by_axes([700])
    return f


def _canvas(bg):
    img = Image.new("RGB", (W * S, H * S), bg)
    return img, ImageDraw.Draw(img, "RGBA")


def _save(img: Image.Image, out: Path) -> Path:
    img = img.resize((W, H), Image.LANCZOS)
    img.save(out, "JPEG", quality=92)
    return out


def reloj_15_11(out: Path) -> Path:
    """Reloj de pared marcando exactamente las 15:11, tarde soleada de domingo."""
    img, d = _canvas(OCHRE)
    for k in range(60):  # rayos de luz de fondo
        a0 = math.radians(k * 6)
        d.polygon([(W * S * 0.5, H * S * 0.5), (W * S * 0.5 + 2400 * math.cos(a0), H * S * 0.5 + 2400 * math.sin(a0)),
                   (W * S * 0.5 + 2400 * math.cos(a0 + 0.05), H * S * 0.5 + 2400 * math.sin(a0 + 0.05))],
                  fill=(255, 240, 200, 26 if k % 2 else 0))
    cx, cy, r = W * S // 2, H * S // 2, 330 * S
    d.ellipse((cx - r + 36 * S, cy - r + 30 * S, cx + r + 36 * S, cy + r + 30 * S), fill=(120, 80, 30, 90))  # sombra
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=PETROL)
    d.ellipse((cx - r + 26 * S, cy - r + 26 * S, cx + r - 26 * S, cy + r - 26 * S), fill=CREAM)
    inner = r - 26 * S
    for k in range(60):
        a = math.radians(k * 6 - 90)
        long = k % 5 == 0
        r1, r2 = inner - (34 if long else 16) * S, inner - 6 * S
        d.line((cx + r1 * math.cos(a), cy + r1 * math.sin(a), cx + r2 * math.cos(a), cy + r2 * math.sin(a)),
               fill=PETROL, width=(7 if long else 3) * S)
    f = _font(66)
    for n in range(1, 13):
        a = math.radians(n * 30 - 90)
        rr = inner - 84 * S
        d.text((cx + rr * math.cos(a), cy + rr * math.sin(a)), str(n), font=f, fill=PETROL, anchor="mm")
    hour_a = math.radians((3 + 11 / 60) * 30 - 90)   # 15:11 -> las 3 y 11 minutos
    min_a = math.radians(11 * 6 - 90)
    for ang, length, width in ((hour_a, 150, 20), (min_a, 235, 13)):
        d.line((cx, cy, cx + length * S * math.cos(ang), cy + length * S * math.sin(ang)), fill=PETROL, width=width * S)
    d.ellipse((cx - 20 * S, cy - 20 * S, cx + 20 * S, cy + 20 * S), fill=RED)
    return _save(img.filter(ImageFilter.GaussianBlur(0.3)), out)


def circulos_energia(out: Path) -> Path:
    """Comparación de energía: 2010 frente a 1960 (25 veces más: el área es 25 veces mayor)."""
    img, d = _canvas(CREAM)
    d.rectangle((0, int(H * S * 0.86), W * S, H * S), fill=DEEP_OCHRE)
    r_small = 62 * S
    r_big = int(r_small * math.sqrt(25))  # área 25 veces mayor
    cy = int(H * S * 0.52)
    cx_small, cx_big = 250 * S, 790 * S
    d.ellipse((cx_big - r_big + 22 * S, cy - r_big + 22 * S, cx_big + r_big + 22 * S, cy + r_big + 22 * S), fill=(150, 100, 60, 70))
    d.ellipse((cx_big - r_big, cy - r_big, cx_big + r_big, cy + r_big), fill=RED)
    d.ellipse((cx_small - r_small, cy - r_small, cx_small + r_small, cy + r_small), fill=ORANGE)
    f = _font(78)
    d.text((cx_small, cy + r_small + 70 * S), "2010", font=f, fill=PETROL, anchor="mm")
    d.text((cx_big, cy), "1960", font=_font(120), fill=CREAM, anchor="mm")
    return _save(img, out)


NIGHT, NIGHT_LIGHT = (18, 32, 48), (40, 62, 82)


def reloj_21_09(out: Path) -> Path:
    """Reloj marcando las 21:09 sobre fondo nocturno (erupción del Nevado del Ruiz, Armero 1985)."""
    img, d = _canvas(NIGHT)
    cx, cy, r = W * S // 2, H * S // 2, 330 * S
    d.ellipse((cx - r - 40 * S, cy - r - 40 * S, cx + r + 40 * S, cy + r + 40 * S), fill=(214, 58, 47, 60))  # halo rojo
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=RED)
    d.ellipse((cx - r + 26 * S, cy - r + 26 * S, cx + r - 26 * S, cy + r - 26 * S), fill=CREAM)
    inner = r - 26 * S
    for k in range(60):
        a = math.radians(k * 6 - 90)
        long = k % 5 == 0
        r1, r2 = inner - (34 if long else 16) * S, inner - 6 * S
        d.line((cx + r1 * math.cos(a), cy + r1 * math.sin(a), cx + r2 * math.cos(a), cy + r2 * math.sin(a)),
               fill=NIGHT, width=(7 if long else 3) * S)
    f = _font(66)
    for n in range(1, 13):
        a = math.radians(n * 30 - 90)
        rr = inner - 84 * S
        d.text((cx + rr * math.cos(a), cy + rr * math.sin(a)), str(n), font=f, fill=NIGHT, anchor="mm")
    hour_a = math.radians((9 + 9 / 60) * 30 - 90)   # 21:09 -> las 9 y 9 minutos
    min_a = math.radians(9 * 6 - 90)
    for ang, length, width in ((hour_a, 150, 20), (min_a, 235, 13)):
        d.line((cx, cy, cx + length * S * math.cos(ang), cy + length * S * math.sin(ang)), fill=NIGHT, width=width * S)
    d.ellipse((cx - 20 * S, cy - 20 * S, cx + 20 * S, cy + 20 * S), fill=RED)
    return _save(img.filter(ImageFilter.GaussianBlur(0.3)), out)


def altura_lituya(out: Path) -> Path:
    """Altura a escala: Torre Eiffel (330 m), Empire State (381 m hasta la azotea) y la ola de Lituya Bay (524 m)."""
    img, d = _canvas(CREAM)
    ground = int(H * S * 0.88)
    d.rectangle((0, ground, W * S, H * S), fill=DEEP_OCHRE)
    px_per_m = (ground - 110 * S) / 524
    items = [("TORRE EIFFEL", 330, PETROL, 250), ("EMPIRE STATE", 381, PETROL, 560), ("LITUYA BAY", 524, RED, 990)]
    fl, fv = _font(34), _font(58)
    for label, m, col, cx in items:
        h = int(m * px_per_m)
        cx *= S
        if label == "TORRE EIFFEL":  # silueta triangular
            d.polygon([(cx - 95 * S, ground), (cx, ground - h), (cx + 95 * S, ground)], fill=col)
        elif label == "EMPIRE STATE":  # silueta escalonada
            d.rectangle((cx - 70 * S, ground - int(h * 0.75), cx + 70 * S, ground), fill=col)
            d.rectangle((cx - 45 * S, ground - int(h * 0.92), cx + 45 * S, ground), fill=col)
            d.rectangle((cx - 16 * S, ground - h, cx + 16 * S, ground), fill=col)
        else:  # ola: ladera con la marca del agua
            d.polygon([(cx - 230 * S, ground), (cx + 60 * S, ground - h), (cx + 230 * S, ground - h), (cx + 230 * S, ground)], fill=(120, 140, 100))
            d.polygon([(cx - 230 * S, ground), (cx + 60 * S, ground - h), (cx - 30 * S, ground - h + 40 * S), (cx - 260 * S, ground)], fill=col)
            d.line((cx - 260 * S, ground - h, cx + 260 * S, ground - h), fill=RED, width=5 * S)
        d.text((cx, ground - h - 50 * S), f"{m} M", font=fv, fill=col, anchor="mm")
        d.text((cx, ground + 45 * S), label, font=fl, fill=CREAM, anchor="mm")
    return _save(img, out)


def pista_los_rodeos(out: Path) -> Path:
    """Esquema de la pista de Los Rodeos: el KLM al final, el Pan Am pasando la salida C3, niebla."""
    img, d = _canvas(PETROL)
    y0, y1 = int(H * S * 0.42), int(H * S * 0.58)
    x0, x1 = 80 * S, (W - 80) * S
    d.rectangle((x0, y0, x1, y1), fill=(70, 74, 78))
    for x in range(x0 + 40 * S, x1 - 40 * S, 90 * S):  # eje de pista
        d.rectangle((x, (y0 + y1) // 2 - 4 * S, x + 50 * S, (y0 + y1) // 2 + 4 * S), fill=CREAM)
    d.rectangle((x0, y0 - 150 * S, x1, y0 - 110 * S), fill=(70, 74, 78))  # calle de rodaje paralela
    f = _font(40)
    exits = [("C1", 0.20), ("C2", 0.38), ("C3", 0.56), ("C4", 0.74)]
    for name, fx in exits:
        x = x0 + int((x1 - x0) * fx)
        # salidas oblicuas hacia atrás (la C3 exigía un giro de 148 grados)
        d.polygon([(x, y0), (x + 34 * S, y0), (x - 110 * S, y0 - 110 * S), (x - 144 * S, y0 - 110 * S)], fill=(70, 74, 78))
        d.text((x - 40 * S, y0 - 60 * S), name, font=f, fill=RED if name == "C3" else CREAM, anchor="mm")

    def plane(cx, cy, facing, col):
        s = 1 if facing == "right" else -1
        d.polygon([(cx + s * 70 * S, cy), (cx - s * 60 * S, cy - 12 * S), (cx - s * 60 * S, cy + 12 * S)], fill=col)
        d.polygon([(cx + s * 5 * S, cy), (cx - s * 25 * S, cy - 60 * S), (cx - s * 35 * S, cy - 60 * S), (cx - s * 20 * S, cy)], fill=col)
        d.polygon([(cx + s * 5 * S, cy), (cx - s * 25 * S, cy + 60 * S), (cx - s * 35 * S, cy + 60 * S), (cx - s * 20 * S, cy)], fill=col)

    yc = (y0 + y1) // 2
    plane(x0 + int((x1 - x0) * 0.66), yc, "right", ORANGE)   # Pan Am, ya pasada la C3
    plane(x1 - 40 * S, yc, "left", RED)                       # KLM, alineado en la cabecera
    fb = _font(46)
    d.text((x0 + int((x1 - x0) * 0.66), y1 + 90 * S), "PAN AM", font=fb, fill=ORANGE, anchor="mm")
    d.text((x1 - 90 * S, y1 + 90 * S), "KLM", font=fb, fill=RED, anchor="mm")
    fog = Image.new("RGBA", img.size, (0, 0, 0, 0))
    fd = ImageDraw.Draw(fog)
    for k in range(9):  # bancos de niebla
        cx = x0 + (k * 173 * S) % (x1 - x0)
        fd.ellipse((cx - 260 * S, yc - 200 * S, cx + 260 * S, yc + 200 * S), fill=(235, 235, 235, 55))
    fog = fog.filter(ImageFilter.GaussianBlur(40 * S))
    img = Image.alpha_composite(img.convert("RGBA"), fog).convert("RGB")
    return _save(img, out)


DIBUJOS = {"reloj_15_11": reloj_15_11, "circulos_energia": circulos_energia, "reloj_21_09": reloj_21_09,
           "altura_lituya": altura_lituya, "pista_los_rodeos": pista_los_rodeos}
