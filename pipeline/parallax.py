"""Animación 2.5D: mapa de profundidad (Depth Anything V2 Small, Apache-2.0, en CPU)
y cámara con paralaje. Los objetos cercanos se mueven más que el fondo."""
import subprocess
from pathlib import Path

import cv2
import numpy as np

FPS = 25
_PIPE = None


def estimate_depth(image: Path, cache: Path) -> np.ndarray:
    """Devuelve un mapa 0..1 (1 = cerca) con el tamaño de la imagen. Se guarda en caché."""
    if cache.exists():
        return np.nan_to_num(np.load(cache), nan=0.5)
    global _PIPE
    from PIL import Image
    if _PIPE is None:
        from transformers import pipeline
        _PIPE = pipeline(task="depth-estimation", model="depth-anything/Depth-Anything-V2-Small-hf", device=-1)
    img = Image.open(image).convert("RGB")
    d = np.array(_PIPE(img)["depth"], dtype=np.float32)
    d = cv2.resize(d, img.size, interpolation=cv2.INTER_CUBIC)
    lo, hi = np.percentile(d, 2), np.percentile(d, 98)
    d = np.clip((d - lo) / max(hi - lo, 1e-6), 0, 1)
    d = cv2.GaussianBlur(d, (0, 0), 3)  # bordes suaves: menos estiramientos
    d = np.nan_to_num(d, nan=0.5, posinf=1.0, neginf=0.0)
    np.save(cache, d)
    print(f"profundidad {image.name}: min {d.min():.2f} max {d.max():.2f} media {d.mean():.2f}")
    return d


# Plantillas de cámara: (zoom inicial, zoom final, centro inicial, centro final). Centro en fracción de la imagen.
MOVES = {
    "push":   (1.10, 1.34, (0.50, 0.50), (0.50, 0.46)),
    "pull":   (1.55, 1.12, (0.50, 0.45), (0.50, 0.50)),
    "left":   (1.50, 1.62, (0.34, 0.42), (0.40, 0.46)),
    "right":  (1.50, 1.62, (0.66, 0.42), (0.60, 0.46)),
    "sweep":  (1.28, 1.28, (0.36, 0.50), (0.64, 0.50)),
    "sweepr": (1.28, 1.28, (0.64, 0.50), (0.36, 0.50)),
    "rise":   (1.34, 1.40, (0.50, 0.64), (0.50, 0.38)),
    "low":    (1.45, 1.30, (0.50, 0.62), (0.46, 0.55)),
}
TRANSITIONS = ["punch", "whip", "flash", "punch", "flash", "whip"]


def plan_shots(duration: float, index: int) -> list[dict]:
    """Divide la escena en planos de 3 a 5 segundos, cada uno con cámara y transición distintas."""
    n = max(1, round(duration / 4.0))
    base = duration / n
    first = ["push", "pull"][index % 2]
    order = [first] + [m for m in ("left", "sweep", "right", "rise", "pull", "sweepr", "low") if m != first]
    shots, t = [], 0.0
    for k in range(n):
        move = order[k % len(order)] if k else first
        shots.append({"start": t, "dur": base, "move": move, "trans": TRANSITIONS[(index + k) % len(TRANSITIONS)]})
        t += base
    return shots


FONT_FILE = Path(__file__).resolve().parent.parent / "assets" / "fonts" / "Oswald.ttf"
INK, GOLD, RED = (245, 240, 228), (227, 168, 87), (214, 58, 47)


def _font(size: int, weight: int = 700):
    from PIL import ImageFont
    try:
        f = ImageFont.truetype(str(FONT_FILE), size)
        f.set_variation_by_axes([weight])
        return f
    except Exception:  # sin la fuente: cualquier negrita del sistema
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", int(size * 0.85))


def _num(v: float, decimals: int = 0) -> str:
    s = f"{v:,.{decimals}f}"
    return s.replace(",", "§").replace(".", ",").replace("§", ".")


def _ease_out_back(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    c1, c3 = 1.4, 2.4
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


def _ease_out(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def _caption_text(cap: dict, lt: float) -> str:
    """Texto visible en el instante lt (cuenta hacia arriba o máquina de escribir)."""
    kind = cap.get("kind", "pop")
    if kind == "count":
        prog = _ease_out((lt - 0.12) / 1.0)
        v = cap["value"] * prog
        dec = cap.get("decimals", 0)
        v = round(v, dec) if prog < 1 else cap["value"]
        return f"{cap.get('prefix', '')}{_num(v, dec)}{cap.get('suffix', '')}"
    text = cap["text"].upper()
    if kind == "type":
        n = int(max(0.0, lt - 0.15) * 26)
        shown = text[:n]
        return shown + ("_" if n < len(text) or int(lt * 3) % 2 == 0 else "")
    return text


def _caption_layer(cap: dict, lt: float):
    """Rótulo tipo documental: caja oscura, barra roja, cifra grande y etiqueta dorada."""
    from PIL import Image, ImageDraw
    big = _font(150)
    small = _font(44, 500)
    text = _caption_text(cap, lt)
    label = cap.get("label", "").upper()
    # el ancho se calcula con el texto final para que la caja no "respire" al contar
    final = cap["text"].upper() if cap.get("kind") in ("type", "pop", None) else (
        f"{cap.get('prefix', '')}{_num(cap['value'], cap.get('decimals', 0))}{cap.get('suffix', '')}")
    meas = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    w_text = meas.textlength(final + "_", font=big)
    w_label = meas.textlength(label, font=small) + len(label) * 3.5
    w = int(max(w_text, w_label)) + 110
    h = 190 + (70 if label else 0)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, w, h), fill=(8, 12, 16, 150))
    d.rectangle((0, 0, 12, h), fill=RED + (255,))
    d.text((50, 0), text, font=big, fill=INK + (255,))
    if label:
        x = 52
        for ch in label:
            d.text((x, 190), ch, font=small, fill=GOLD + (255,))
            x += d.textlength(ch, font=small) + 3.5
    return np.array(img)


def _blend(frame: np.ndarray, layer: np.ndarray, x: int, y: int, scale: float, alpha: float) -> None:
    """Pega el rótulo con su esquina inferior izquierda en (x, y); `scale` se aplica desde ese punto."""
    if scale != 1.0:
        layer = cv2.resize(layer, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    lh, lw = layer.shape[:2]
    x0, y0 = int(x), int(y - lh)
    fx0, fy0 = max(x0, 0), max(y0, 0)
    fx1, fy1 = min(x0 + lw, frame.shape[1]), min(y0 + lh, frame.shape[0])
    if fx0 >= fx1 or fy0 >= fy1 or alpha <= 0:
        return
    sub = layer[fy0 - y0:fy1 - y0, fx0 - x0:fx1 - x0]
    a = (sub[..., 3:4].astype(np.float32) / 255.0) * min(alpha, 1.0)
    reg = frame[fy0:fy1, fx0:fx1].astype(np.float32)
    frame[fy0:fy1, fx0:fx1] = (reg * (1 - a) + sub[..., 2::-1].astype(np.float32) * a).astype(np.uint8)


def draw_captions(frame: np.ndarray, caps: list, t_now: float, W: int, H: int) -> None:
    for c in caps:
        lt = t_now - c["at"]
        dur = c.get("dur", 2.6)
        if not 0 <= lt < dur:
            continue
        pin = _ease_out_back(lt / 0.42)                       # entrada con rebote
        slide = (1 - pin) * -140                               # desde la izquierda
        pop = 0.92 + 0.08 * pin                                # y un ligero "pop" de escala
        out = min(1.0, (dur - lt) / 0.3)                       # salida suave
        alpha = min(lt / 0.18, 1.0) * out
        yoff = (1 - out) * 22
        sh = c.get("shake", 0.0)
        jx = sh * np.sin(t_now * 43 + 1.3) if sh else 0.0
        jy = sh * np.sin(t_now * 51 + 0.4) if sh else 0.0
        _blend(frame, _caption_layer(c, lt), 110 + slide + jx, H - 105 + yoff + jy, pop, alpha)


def render_scene(index: int, image: Path, depth: np.ndarray, duration: float, out: Path,
                 size=(1920, 1080), amp: float = 0.03, shake: float = 0.0,
                 captions: list | None = None) -> list[float]:
    """Clip sin audio con varios planos, transiciones rápidas, paralaje y rótulos.
    Devuelve los instantes (s, relativos a la escena) donde hay un corte."""
    img = cv2.imread(str(image))
    h0, w0 = img.shape[:2]
    W, H = size
    cover = max(W / w0, H / h0)
    u, v = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
    rng = np.random.default_rng(index + 7)
    ph = rng.uniform(0, 6.28, 4)
    shots = plan_shots(duration, index)
    total_frames = max(2, round(duration * FPS))
    caps = [dict(c, at=c.get("at", 0.4)) for c in (captions or [])]
    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
         "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", str(out)],
        stdin=subprocess.PIPE,
    )
    frame_no = 0
    cuts = []
    for si, sh in enumerate(shots):
        nfr = round(sh["dur"] * FPS) if si < len(shots) - 1 else total_frames - frame_no
        z0, z1, c0, c1 = MOVES[sh["move"]]
        sgn = 1 if sh["move"] in ("sweep", "right", "push", "rise") else -1
        if si or index:
            cuts.append(frame_no / FPS)
        for f in range(nfr):
            p = f / max(nfr - 1, 1)
            e = 1 - (1 - p) ** 2  # arranca rápido y frena: más energía
            zoom = z0 + (z1 - z0) * e
            s = cover * zoom
            cx = (c0[0] + (c1[0] - c0[0]) * e) * w0
            cy = (c0[1] + (c1[1] - c0[1]) * e) * h0
            half_w, half_h = W / s / 2, H / s / 2
            cx, cy = min(max(cx, half_w), w0 - half_w), min(max(cy, half_h), h0 - half_h)
            lateral = sgn * (e - 0.5) * 2 * amp * w0
            if shake:
                tt = frame_no / FPS
                cx += shake * (np.sin(tt * 31 + ph[0]) + 0.6 * np.sin(tt * 57 + ph[1]))
                cy += shake * (np.sin(tt * 37 + ph[2]) + 0.6 * np.sin(tt * 61 + ph[3]))
            # transición rápida al inicio de cada plano
            trans = sh["trans"] if (si or index) else None
            punch = 0.0
            if trans == "punch" and f < 7:
                punch = 0.20 * (1 - f / 7) ** 2
            s_eff = s * (1 + punch)
            sx = ((u - W / 2) / s_eff + cx).astype(np.float32)
            sy = ((v - H / 2) / s_eff + cy).astype(np.float32)
            d = cv2.remap(depth, sx, sy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            sx2 = (sx + (d - 0.5) * 2 * lateral * 0.65).astype(np.float32)
            frame = cv2.remap(img, sx2, sy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            if trans == "whip" and f < 5:
                k = int(45 * (1 - f / 5)) | 1
                frame = cv2.blur(frame, (k, 1))
            if trans in ("flash", "punch") and f < 5:
                a = (0.45 if trans == "flash" else 0.25) * (1 - f / 5)
                frame = cv2.addWeighted(frame, 1 - a, np.full_like(frame, 255), a, 0)
            t_now = frame_no / FPS
            draw_captions(frame, caps, t_now, W, H)
            if f == nfr // 2 and frame.mean() < 3:
                print(f"AVISO: fotograma casi negro en escena {index + 1}, plano {si} (lateral={lateral:.1f}, cx={cx:.1f}, cy={cy:.1f}, s={s:.3f})")
            proc.stdin.write(frame.tobytes())
            frame_no += 1
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("FFmpeg falló al escribir el clip con paralaje")
    return cuts
