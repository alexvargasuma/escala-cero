"""Aplica banner, descripción y palabras clave al canal con la YouTube Data API.
La foto de perfil NO se puede cambiar por API: se sube a mano en YouTube Studio."""
import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from upload import _access_token

API = "https://www.googleapis.com/youtube/v3"
CANAL = Path(__file__).resolve().parent.parent / "assets" / "canal"


def call(url, token, body=None, data=None, ctype="application/json", method=None):
    payload = json.dumps(body).encode() if body is not None else data
    req = urllib.request.Request(url, data=payload, method=method,
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": ctype})
    with urllib.request.urlopen(req) as r:
        return json.load(r)


def main():
    token = _access_token()
    canal = call(f"{API}/channels?part=id,brandingSettings&mine=true", token, method="GET")["items"][0]
    banner = call("https://www.googleapis.com/upload/youtube/v3/channelBanners/insert?uploadType=media",
                  token, data=(CANAL / "banner.jpg").read_bytes(), ctype="image/jpeg")["url"]
    branding = canal.get("brandingSettings", {})
    ch = branding.setdefault("channel", {})
    ch["description"] = (CANAL / "descripcion.txt").read_text(encoding="utf-8").strip()
    ch["keywords"] = " ".join(f'"{k}"' if " " in k else k
                              for k in (CANAL / "palabras_clave.txt").read_text(encoding="utf-8").strip().split(","))
    ch["defaultLanguage"] = "es"
    ch["country"] = ch.get("country", "ES")
    branding.setdefault("image", {})["bannerExternalUrl"] = banner
    call(f"{API}/channels?part=brandingSettings", token,
         body={"id": canal["id"], "brandingSettings": branding}, method="PUT")
    print("Canal actualizado: banner, descripción y palabras clave.")


if __name__ == "__main__":
    main()
