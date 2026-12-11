"""Imágenes con FLUX.1 schnell en Cloudflare Workers AI (capa gratuita)."""
import base64
import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

class QuotaError(RuntimeError):
    """Cuota diaria gratuita de Cloudflare agotada."""


MODEL = "@cf/black-forest-labs/flux-1-schnell"


def _call(prompt: str, width: int, height: int, steps: int, use_size: bool) -> bytes:
    account = os.environ["CLOUDFLARE_ACCOUNT_ID"].strip()
    token = os.environ["CLOUDFLARE_API_TOKEN"].strip()
    if not re.fullmatch(r"[0-9a-f]{32}", account):
        raise RuntimeError(
            f"CLOUDFLARE_ACCOUNT_ID no tiene el formato esperado (32 caracteres hexadecimales); "
            f"tiene {len(account)} caracteres."
        )
    url = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{MODEL}"
    body = {"prompt": prompt, "steps": steps}
    if use_size:
        body.update({"width": width, "height": height})
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=180) as r:
        data = json.load(r)
    return base64.b64decode(data["result"]["image"])


def generate(prompt: str, out: Path, width: int = 1344, height: int = 768, steps: int = 4) -> Path:
    """Genera una imagen; si ya existe en caché no gasta cuota."""
    if out.exists():
        return out
    if os.environ.get("FAKE_QUOTA") == "true":  # prueba del respaldo sin cuota
        raise QuotaError("Cuota simulada")
    if os.environ.get("FAKE_IMAGES") == "true":  # prueba del montaje sin gastar cuota
        from PIL import Image, ImageDraw
        h = int(prompt_key(prompt)[:4], 16) % 360
        im = Image.new("HSV", (width, height), (h * 255 // 360, 160, 140)).convert("RGB")
        ImageDraw.Draw(im).ellipse((width * 0.35, height * 0.25, width * 0.65, height * 0.75), fill=(220, 60, 40))
        im.save(out, "JPEG")
        return out
    use_size = True
    last_err = None
    for attempt in range(4):
        try:
            out.write_bytes(_call(prompt, width, height, steps, use_size))
            return out
        except urllib.error.HTTPError as e:
            last_err = f"HTTP {e.code}: {e.read()[:300]!r}"
            if e.code == 400 and use_size:
                use_size = False  # el modelo no acepta tamaño: usa el de por defecto
                continue
            if e.code == 429:
                raise QuotaError("Cuota diaria de Cloudflare agotada: " + last_err)
        except Exception as e:  # red, JSON...
            last_err = repr(e)
        time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"No se pudo generar la imagen: {last_err}")


def prompt_key(prompt: str) -> str:
    return hashlib.sha256(" ".join(prompt.lower().split()).encode()).hexdigest()[:16]
