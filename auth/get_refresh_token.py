#!/usr/bin/env python3
"""Paso único: obtiene el refresh token de YouTube. Solo usa la biblioteca estándar.

Ejecútalo en tu ordenador o en Google Cloud Shell. Pide tres cosas por teclado:
el client_id y el client_secret del JSON de Google y, después de autorizar en el
navegador, la dirección a la que te redirige. El token solo se muestra en tu pantalla.
"""
import getpass
import json
import urllib.parse
import urllib.request

REDIRECT = "http://127.0.0.1:8080"
SCOPE = (
    "https://www.googleapis.com/auth/youtube.upload "
    "https://www.googleapis.com/auth/youtube "
    "https://www.googleapis.com/auth/yt-analytics.readonly "
    "https://www.googleapis.com/auth/youtube.force-ssl"  # leer y publicar comentarios
)

client_id = input("client_id: ").strip()
client_secret = getpass.getpass("client_secret (no se ve al escribir): ").strip()

url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode(
    {
        "client_id": client_id,
        "redirect_uri": REDIRECT,
        "response_type": "code",
        "scope": SCOPE,
        "access_type": "offline",
        "prompt": "consent",
    }
)
print("\n1. Abre esta dirección en el navegador y acepta los permisos con la cuenta del canal:\n")
print(url)
print("\n2. Al terminar verás una página que no carga (127.0.0.1). Es normal.")
print("   Copia la dirección COMPLETA de esa página, la que empieza por http://127.0.0.1:8080/?code=...\n")
redirected = input("Pega aquí esa dirección: ").strip()
code = urllib.parse.parse_qs(urllib.parse.urlparse(redirected).query)["code"][0]

data = urllib.parse.urlencode(
    {
        "code": code,
        "client_id": client_id,
        "client_secret": client_secret,
        "redirect_uri": REDIRECT,
        "grant_type": "authorization_code",
    }
).encode()
with urllib.request.urlopen(urllib.request.Request("https://oauth2.googleapis.com/token", data=data)) as r:
    tokens = json.load(r)
print("\nGuarda este valor como secreto YOUTUBE_REFRESH_TOKEN en GitHub (no lo compartas):\n")
print(tokens["refresh_token"])
