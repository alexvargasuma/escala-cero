"""Genera varias miniaturas, las puntúa con una heurística sencilla y elige la mejor."""
import json
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageStat

import images

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
SIZE = (1280, 720)


def _fit_text(draw, text: str):
    text = text.upper()
    for size in range(125, 59, -5):
        font = ImageFont.truetype(FONT, size)
        for width in (99, 14, 9):
            lines = textwrap.wrap(text, width=width) or [text]
            if len(lines) > 2:
                continue
            w = max(draw.textlength(line, font=font) for line in lines)
            if w <= SIZE[0] - 120:
                return font, lines
    return ImageFont.truetype(FONT, 60), textwrap.wrap(text, 14)[:2]


def _compose(src: Path, text: str, out: Path) -> None:
    img = Image.open(src).convert("RGB")
    # recorte a 16:9 y tamaño final
    w, h = img.size
    target_h = int(w * 9 / 16)
    if target_h <= h:
        top = (h - target_h) // 2
        img = img.crop((0, top, w, top + target_h))
    img = img.resize(SIZE, Image.LANCZOS)
    # banda oscura degradada abajo para que el texto se lea sin tapar el motivo
    band = Image.new("L", (1, SIZE[1]), 0)
    for y in range(SIZE[1]):
        band.putpixel((0, y), int(185 * max(0, (y - SIZE[1] * 0.55) / (SIZE[1] * 0.45))))
    img.paste(Image.new("RGB", SIZE, (0, 0, 0)), (0, 0), band.resize(SIZE))
    draw = ImageDraw.Draw(img)
    font, lines = _fit_text(draw, text)
    line_h = font.size + 10
    y = SIZE[1] - 40 - line_h * len(lines)
    for line in lines:
        draw.text((60, y), line, font=font, fill="white", stroke_width=7, stroke_fill="black")
        y += line_h
    img.save(out, "JPEG", quality=88)


def score(path: Path) -> float:
    """Heurística: contraste (desviación de luminancia) + saturación media."""
    img = Image.open(path).convert("RGB").resize((320, 180))
    contrast = ImageStat.Stat(img.convert("L")).stddev[0] / 64
    saturation = ImageStat.Stat(img.convert("HSV")).mean[1] / 128
    return round(contrast + saturation, 3)


def build(concepts: list[dict], style: str, outdir: Path, fallback: list | None = None) -> Path:
    outdir.mkdir(parents=True, exist_ok=True)
    scores = {}
    for i, c in enumerate(concepts, 1):
        raw = outdir / f"raw_{i:02d}.jpg"
        final = outdir / f"thumb_{i:02d}.jpg"
        try:
            images.generate(f"{c['prompt']}. {style}", raw)
        except images.QuotaError:
            fb = [p for p in (fallback or []) if p.exists()]
            if not fb:
                raise
            print(f"AVISO: sin cuota; la miniatura {i} usa una escena del vídeo como fondo")
            raw.write_bytes(fb[(i - 1) % len(fb)].read_bytes())
        _compose(raw, c["text"], final)
        scores[final.name] = score(final)
    ranking = sorted(scores, key=scores.get, reverse=True)
    (outdir / "scores.json").write_text(json.dumps({"ranking": ranking, "scores": scores}, indent=2))
    best = outdir / "thumbnail.jpg"
    best.write_bytes((outdir / ranking[0]).read_bytes())
    return best
