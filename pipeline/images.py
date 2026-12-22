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


SIN_TEXTO = " Purely visual image: no text, no letters, no numbers, no words, no labels, no captions, no signs with writing."


def _call(prompt: str, width: int, height: int, steps: int, use_size: bool) -> bytes:
    prompt = prompt.rstrip() + SIN_TEXTO  # FLUX escribe mal (revisión Gemini 22-dic: «NACCA TECTIC LATE», «CHILLE»); los rótulos los pone el montaje. Solo cambia lo enviado: la caché no se invalida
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


GEMINI_MODEL = os.environ.get("GEMINI_IMAGE_MODEL", "gemini-2.5-flash-image")


def _gemini(prompt: str, out: Path) -> Path:
    """Imagen con la API de Gemini (solo si IMAGE_PROVIDER=gemini). Requiere GEMINI_API_KEY."""
    key = os.environ["GEMINI_API_KEY"].strip()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "16:9"}},
    }
    last = None
    for attempt in range(4):
        req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                     headers={"x-goog-api-key": key, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                data = json.load(r)
            for part in data["candidates"][0]["content"]["parts"]:
                inline = part.get("inlineData") or part.get("inline_data")
                if inline:
                    from PIL import Image
                    import io
                    im = Image.open(io.BytesIO(base64.b64decode(inline["data"]))).convert("RGB")
                    im = im.resize((1344, 768))
                    im.save(out, "JPEG", quality=92)
                    return out
            last = "respuesta sin imagen: " + json.dumps(data)[:300]
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}: {e.read()[:400]!r}"
            if e.code == 429:
                raise QuotaError("Cuota de Gemini agotada: " + last)
            if e.code in (400, 401, 403, 404):
                break
        except Exception as e:
            last = repr(e)
        time.sleep(6 * (attempt + 1))
    raise RuntimeError(f"Gemini no pudo generar la imagen: {last}")


def generate(prompt: str, out: Path, width: int = 1344, height: int = 768, steps: int = 4) -> Path:
    """Genera una imagen; si ya existe en caché no gasta cuota."""
    if out.exists():
        return out
    if os.environ.get("IMAGE_PROVIDER") == "gemini":
        return _gemini(prompt, out)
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
