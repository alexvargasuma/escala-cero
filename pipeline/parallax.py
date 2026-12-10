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


def _caption_layer(text: str, width: int, gold: bool = True):
    from PIL import Image, ImageDraw, ImageFont
    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    text = text.upper()
    for size in range(96, 40, -4):
        font = ImageFont.truetype(font_path, size)
        tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
        w = tmp.textlength(text, font=font)
        if w <= width * 0.88:
            break
    pad = 24
    img = Image.new("RGBA", (int(w) + pad * 2, size + pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    fill = (255, 214, 10, 255) if gold else (255, 255, 255, 255)
    d.text((pad + 5, pad + 6), text, font=font, fill=(0, 0, 0, 170), stroke_width=7, stroke_fill=(0, 0, 0, 170))
    d.text((pad, pad), text, font=font, fill=fill, stroke_width=7, stroke_fill=(0, 0, 0, 255))
    return np.array(img)  # RGBA


def _blend(frame: np.ndarray, layer: np.ndarray, cx: int, cy: int, scale: float, alpha: float) -> None:
    if scale != 1.0:
        layer = cv2.resize(layer, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    lh, lw = layer.shape[:2]
    x0, y0 = int(cx - lw / 2), int(cy - lh / 2)
    x1, y1 = x0 + lw, y0 + lh
    fx0, fy0, fx1, fy1 = max(x0, 0), max(y0, 0), min(x1, frame.shape[1]), min(y1, frame.shape[0])
    if fx0 >= fx1 or fy0 >= fy1:
        return
    sub = layer[fy0 - y0:fy1 - y0, fx0 - x0:fx1 - x0]
    a = (sub[..., 3:4].astype(np.float32) / 255.0) * alpha
    reg = frame[fy0:fy1, fx0:fx1].astype(np.float32)
    frame[fy0:fy1, fx0:fx1] = (reg * (1 - a) + sub[..., 2::-1].astype(np.float32) * a).astype(np.uint8)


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
    caps = []
    for c in captions or []:
        caps.append({"layer": _caption_layer(c["text"], W, c.get("gold", True)), "at": c.get("at", 0.4),
                     "dur": c.get("dur", 2.4), "y": c.get("y", H - 190)})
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
            for c in caps:
                lt = t_now - c["at"]
                if 0 <= lt < c["dur"]:
                    pop = min(lt * FPS / 7, 1.0)
                    fade = min(1.0, (c["dur"] - lt) * FPS / 5)
                    _blend(frame, c["layer"], W // 2, c["y"], 1.25 - 0.25 * pop * (2 - pop), min(pop * 1.5, 1.0) * fade)
            if f == nfr // 2 and frame.mean() < 3:
                print(f"AVISO: fotograma casi negro en escena {index + 1}, plano {si} (lateral={lateral:.1f}, cx={cx:.1f}, cy={cy:.1f}, s={s:.3f})")
            proc.stdin.write(frame.tobytes())
            frame_no += 1
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("FFmpeg falló al escribir el clip con paralaje")
    return cuts
