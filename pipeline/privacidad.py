#!/usr/bin/env python3
"""Pasa vídeos a privado (reversible). Uso: python pipeline/privacidad.py private ID1 ID2 ..."""
import json
import sys
import urllib.request

import upload

estado, ids = sys.argv[1], sys.argv[2:]
tok = upload._access_token()
for i in ids:
    body = {"id": i, "status": {"privacyStatus": estado, "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}}
    req = urllib.request.Request("https://www.googleapis.com/youtube/v3/videos?part=status", data=json.dumps(body).encode(), method="PUT",
                                 headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})
    r = json.load(urllib.request.urlopen(req))
    print(i, "->", r["status"]["privacyStatus"])
