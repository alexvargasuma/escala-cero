"""Comprueba que el token de YouTube funciona (sin subir nada)."""
import json
import urllib.request

import upload

token = upload._access_token()
req = urllib.request.Request(
    "https://www.googleapis.com/youtube/v3/channels?part=snippet,status&mine=true",
    headers={"Authorization": f"Bearer {token}"},
)
items = json.load(urllib.request.urlopen(req)).get("items", [])
print("Canal conectado:", items[0]["snippet"]["title"] if items else "ninguno (¿cuenta sin canal?)")
if items:
    print("Estado del canal:", json.dumps(items[0]["status"]), "| id:", items[0]["id"])
req = urllib.request.Request(
    "https://youtubeanalytics.googleapis.com/v2/reports?ids=channel==MINE&startDate=2026-11-01&endDate=2026-12-01&metrics=views",
    headers={"Authorization": f"Bearer {token}"},
)
try:
    urllib.request.urlopen(req).read()
    print("YouTube Analytics: permiso OK")
except Exception as e:
    print("YouTube Analytics: error", e)
