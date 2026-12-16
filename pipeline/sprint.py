#!/usr/bin/env python3
"""Progreso del sprint de 30 días contra las metas semanales (datos/sprint.json). Escribe datos/sprint_estado.json."""
import datetime, json, re
from pathlib import Path

R = Path(__file__).resolve().parent.parent
sp = json.loads((R / "datos/sprint.json").read_text())
met = json.loads((R / "datos/metricas.json").read_text())
canal = json.loads((R / "datos/canal.json").read_text()) if (R / "datos/canal.json").exists() else {}
cola = json.loads((R / "datos/shorts_cola.json").read_text()) if (R / "datos/shorts_cola.json").exists() else {"items": []}
hoy = datetime.date.today()
ini = datetime.date.fromisoformat(sp["inicio"])


def seg(d):
    m = re.search(r"PT(?:(\d+)M)?(?:(\d+)S)?", d)
    return int(m.group(1) or 0) * 60 + int(m.group(2) or 0)


shorts = [v for v in met if v["privacidad"] == "public" and seg(v["dur"]) <= 60 and v["publicado"][:10] >= sp["inicio"]]
vistas = [int(v["stats"].get("viewCount", 0)) for v in shorts]
sem = next((s for s in sp["semanas"] if hoy.isoformat() <= s["hasta"]), sp["semanas"][-1])
acum = sum(s["shorts_publicados"] for s in sp["semanas"] if s["n"] <= sem["n"])
est = {
    "dia": (hoy - ini).days + 1, "semana": sem["n"],
    "shorts_publicados_desde_inicio": len(shorts), "meta_acumulada_shorts": acum,
    "shorts_en_cola": sum(1 for i in cola["items"] if i["estado"] == "pendiente"),
    "shorts_programados": sum(1 for i in cola["items"] if i["estado"] == "subido" and i.get("slot", "") > datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')),
    "vistas_shorts_total": sum(vistas), "media_vistas_short": round(sum(vistas) / len(vistas), 1) if vistas else None,
    "mediana_vistas_short": sorted(vistas)[len(vistas) // 2] if vistas else None,
    "suscriptores": int(canal.get("subscriberCount", 0)), "meta_semana": sem,
    "top_shorts": sorted(({"id": v["id"], "titulo": v["titulo"], "vistas": int(v["stats"].get("viewCount", 0))} for v in shorts), key=lambda x: -x["vistas"])[:5],
}
voces = json.loads((R / "datos/voces_shorts.json").read_text()) if (R / "datos/voces_shorts.json").exists() else {}
for i in cola["items"]:
    if i.get("yt_id"):
        voces[i["yt_id"]] = i.get("voz", "Iapetus")
por_voz = {}
for v in (x for x in met if x["privacidad"] == "public" and seg(x["dur"]) <= 60):
    por_voz.setdefault(voces.get(v["id"], "?"), []).append(int(v["stats"].get("viewCount", 0)))
est["vistas_por_voz"] = {k: {"shorts": len(x), "media": round(sum(x) / len(x), 1)} for k, x in por_voz.items()}
(R / "datos/sprint_estado.json").write_text(json.dumps(est, ensure_ascii=False, indent=1))
print(json.dumps(est, ensure_ascii=False, indent=1))
