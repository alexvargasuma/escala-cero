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
        return np.load(cache)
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
    np.save(cache, d)
    return d


def _path(index: int):
    """Movimiento de cámara según la escena: (zoom0, zoom1, lateral0, lateral1, vertical)."""
    return [
        (1.08, 1.22, -1.0, 1.0, 0.0),
        (1.22, 1.08, 1.0, -1.0, 0.0),
        (1.14, 1.14, -1.0, 1.0, 0.3),
        (1.14, 1.14, 1.0, -1.0, -0.3),
    ][index % 4]


def render_clip(index: int, image: Path, depth: np.ndarray, duration: float, out: Path,
                size=(1920, 1080), amp: float = 0.03, shake: float = 0.0) -> None:
    """Genera un clip de vídeo sin audio. `shake` en píxeles de la imagen original."""
    img = cv2.imread(str(image))
    h0, w0 = img.shape[:2]
    W, H = size
    frames = max(2, round(duration * FPS))
    cover = max(W / w0, H / h0)
    z0, z1, l0, l1, vert = _path(index)
    u, v = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
    rng = np.random.default_rng(index + 7)
    ph = rng.uniform(0, 6.28, 4)
    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
         "-r", str(FPS), "-i", "-", "-vf", f"fade=t=in:st=0:d=0.25",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", str(out)],
        stdin=subprocess.PIPE,
    )
    for f in range(frames):
        p = f / (frames - 1)
        e = p * p * (3 - 2 * p)  # suavizado de entrada y salida
        zoom = z0 + (z1 - z0) * e
        s = cover * zoom
        lateral = (l0 + (l1 - l0) * e) * amp * w0
        cx = w0 / 2 + lateral * 0.35
        cy = h0 / 2 + vert * (e - 0.5) * 0.03 * h0
        if shake:
            t = f / FPS
            cx += shake * (np.sin(t * 31 + ph[0]) + 0.6 * np.sin(t * 57 + ph[1]))
            cy += shake * (np.sin(t * 37 + ph[2]) + 0.6 * np.sin(t * 61 + ph[3]))
        sx = (u - W / 2) / s + cx
        sy = (v - H / 2) / s + cy
        d = cv2.remap(depth, sx, sy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        # lo cercano (d alto) se desplaza más que lo lejano: ese es el efecto de profundidad
        sx2 = sx + (d - 0.5) * 2 * lateral * 0.65
        frame = cv2.remap(img, sx2, sy, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
        proc.stdin.write(frame.tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("FFmpeg falló al escribir el clip con paralaje")
