"""Curva de retención de cada vídeo publicado, con la YouTube Analytics API.

Para cada vídeo público del canal pide audienceWatchRatio por elapsedVideoTimeRatio y guarda
datos/retencion/<id>.csv (dos columnas, % del vídeo y % de audiencia, formato de retention.py)
y datos/retencion/resumen.json con la regla del segundo 3.
Regla: se avisa al guionista si en los primeros 3 s se pierde >= UMBRAL_S3 puntos de audiencia.
"""
import csv
import datetime
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

import upload

TOKEN = upload._access_token()
UMBRAL_S3 = 15.0  # puntos porcentuales perdidos en los 3 primeros segundos
OUT = "datos/retencion"


def get(url, **params):
    req = urllib.request.Request(url + "?" + urllib.parse.urlencode(params),
                                 headers={"Authorization": f"Bearer {TOKEN}"})
    return json.load(urllib.request.urlopen(req))


def dur(iso):
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    h, mi, s = (int(x or 0) for x in m.groups()) if m else (0, 0, 0)
    return h * 3600 + mi * 60 + s


def loss_at(curve, seconds, duration):
    """Pérdida (puntos %) entre t=0 (100 %) y el segundo indicado, interpolando la curva."""
    target = seconds / duration * 100
    prev = (0.0, 100.0)
    for x, y in curve:
        if x >= target:
            frac = (target - prev[0]) / ((x - prev[0]) or 1)
            return 100.0 - (prev[1] + (y - prev[1]) * frac)
        prev = (x, y)
    return 100.0 - prev[1]


yt = "https://www.googleapis.com/youtube/v3/"
chan = get(yt + "channels", part="contentDetails", mine="true")["items"][0]
uploads = chan["contentDetails"]["relatedPlaylists"]["uploads"]
vids, tok = [], None
while True:
    p = get(yt + "playlistItems", part="contentDetails", playlistId=uploads, maxResults=50,
            **({"pageToken": tok} if tok else {}))
    vids += [i["contentDetails"]["videoId"] for i in p["items"]]
    tok = p.get("nextPageToken")
    if not tok:
        break
info = []
for i in range(0, len(vids), 50):
    info += get(yt + "videos", part="snippet,status,contentDetails",
                id=",".join(vids[i:i + 50]))["items"]

os.makedirs(OUT, exist_ok=True)
resumen = []
for v in info:
    if v["status"]["privacyStatus"] != "public":
        continue
    d = dur(v["contentDetails"]["duration"])
    pub = v["snippet"]["publishedAt"][:10]
    try:
        r = get("https://youtubeanalytics.googleapis.com/v2/reports", ids="channel==MINE",
                startDate=pub, endDate=datetime.date.today().isoformat(),
                metrics="audienceWatchRatio", dimensions="elapsedVideoTimeRatio",
                filters=f"video=={v['id']}", sort="elapsedVideoTimeRatio")
    except urllib.error.HTTPError as e:
        print(v["id"], "error", e.code, e.read()[:200])
        continue
    rows = r.get("rows") or []
    entry = {"id": v["id"], "titulo": v["snippet"]["title"], "publicado": pub, "duracion_s": d,
             "puntos": len(rows)}
    if len(rows) < 8:
        entry["estado"] = "sin datos suficientes (poca audiencia todavía)"
    else:
        curve = [(x * 100, y * 100) for x, y in rows]
        with open(f"{OUT}/{v['id']}.csv", "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["elapsedVideoTimeRatio_pct", "audienceWatchRatio_pct"])
            w.writerows([(round(x, 2), round(y, 2)) for x, y in curve])
        perdida = loss_at(curve, 3, d) if d else None
        entry.update(estado="ok", perdida_s3=round(perdida, 1) if perdida is not None else None,
                     alerta_s3=bool(perdida is not None and perdida >= UMBRAL_S3),
                     final_pct=round(curve[-1][1], 1))
    resumen.append(entry)
    print(entry)

json.dump({"actualizado": datetime.datetime.utcnow().isoformat() + "Z", "umbral_s3": UMBRAL_S3,
           "videos": resumen}, open(f"{OUT}/resumen.json", "w"), ensure_ascii=False, indent=1)
