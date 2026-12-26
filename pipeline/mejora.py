"""Resume datos/metricas.json para el ciclo de mejora continua: vistas/hora, Shorts vs largos, retención y CTR."""
import datetime, json, re
from pathlib import Path

m = json.load(open("datos/metricas.json"))
ahora = datetime.datetime.now(datetime.timezone.utc)
out = []
for v in m:
    if v["privacidad"] != "public":
        continue
    pub = datetime.datetime.fromisoformat(v["publicado"].replace("Z", "+00:00"))
    horas = max((ahora - pub).total_seconds() / 3600, 1)
    vistas = int(v["stats"].get("viewCount", 0))
    dur = re.search(r"PT(?:(\d+)M)?(?:(\d+)S)?", v["dur"])
    seg = int(dur.group(1) or 0) * 60 + int(dur.group(2) or 0)
    r = v["resumen"][0] if isinstance(v.get("resumen"), list) and v["resumen"] else None
    out.append({"id": v["id"], "titulo": v["titulo"], "tipo": "short" if seg <= 60 else "largo", "horas": round(horas),
                "vistas": vistas, "vistas_por_hora": round(vistas / horas, 2),
                "pct_visto": r[3] if r else None, "subs": r[4] if r else None,
                "ctr": v.get("impresiones") if isinstance(v.get("impresiones"), list) else None})
out.sort(key=lambda x: -x["vistas_por_hora"])
import cola  # noqa: E402  (al principio del informe: si la cola de largos se está vaciando, es lo primero que hay que ver)
res = {"actualizado": ahora.isoformat(), "cola_largos": cola.vigilar(), "videos": out}
for t in ("short", "largo"):
    xs = [x for x in out if x["tipo"] == t and x["horas"] >= 24]
    res[f"media_vistas_{t}"] = round(sum(x["vistas"] for x in xs) / len(xs), 1) if xs else None
Path("datos/mejora.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
print(json.dumps(res, ensure_ascii=False, indent=1))
