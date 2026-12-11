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


DIBUJOS = {"reloj_15_11": reloj_15_11, "circulos_energia": circulos_energia}
