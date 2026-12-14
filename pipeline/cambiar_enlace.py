"""Cambia en la descripción de los vídeos dados el id antiguo por el nuevo. Uso: cambiar_enlace.py viejo nuevo id1 id2..."""
import json, sys, urllib.request
import upload
viejo, nuevo, *ids = sys.argv[1:]
tok = upload._access_token()
H = {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}
for i in ids:
    v = json.load(urllib.request.urlopen(urllib.request.Request(f"https://www.googleapis.com/youtube/v3/videos?part=snippet&id={i}", headers=H)))["items"][0]["snippet"]
    sn = {k: v[k] for k in ("title", "description", "categoryId") if k in v}
    sn["tags"] = v.get("tags", [])
    sn["description"] = sn["description"].replace(viejo, nuevo)
    urllib.request.urlopen(urllib.request.Request("https://www.googleapis.com/youtube/v3/videos?part=snippet", json.dumps({"id": i, "snippet": sn}).encode(), H, method="PUT")).read()
    print(i, "descripción actualizada:", nuevo in sn["description"])
