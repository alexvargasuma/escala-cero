"""Experimento A/B de título: cambia el título de un vídeo y lo anota en datos/ab.json. Uso: ab_titulo.py id "titulo nuevo" "hipotesis" """
import json, sys, urllib.request, datetime
from pathlib import Path
import upload
i, nuevo, hip = sys.argv[1:4]
H = {"Authorization": f"Bearer {upload._access_token()}", "Content-Type": "application/json"}
v = json.load(urllib.request.urlopen(urllib.request.Request(f"https://www.googleapis.com/youtube/v3/videos?part=snippet,statistics&id={i}", headers=H)))["items"][0]
sn = v["snippet"]; vistas = v["statistics"].get("viewCount")
viejo = sn["title"]
body = {k: sn[k] for k in ("title", "description", "categoryId") if k in sn}
body["tags"] = sn.get("tags", []); body["title"] = nuevo
urllib.request.urlopen(urllib.request.Request("https://www.googleapis.com/youtube/v3/videos?part=snippet", json.dumps({"id": i, "snippet": body}).encode(), H, method="PUT")).read()
p = Path("datos/ab.json"); log = json.loads(p.read_text()) if p.exists() else []
log.append({"id": i, "fecha": datetime.datetime.utcnow().isoformat(timespec="minutes") + "Z", "titulo_A": viejo, "titulo_B": nuevo, "vistas_al_cambiar": vistas, "hipotesis": hip})
p.write_text(json.dumps(log, ensure_ascii=False, indent=1))
print(i, "->", nuevo)
