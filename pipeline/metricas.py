"""Métricas reales de los vídeos del canal (YouTube Data + Analytics). Imprime y guarda datos/metricas.json."""
import datetime, json, os, urllib.error, urllib.parse, urllib.request
import upload

TOKEN = upload._access_token()


def get(url, **p):
    req = urllib.request.Request(url + "?" + urllib.parse.urlencode(p), headers={"Authorization": f"Bearer {TOKEN}"})
    return json.load(urllib.request.urlopen(req))


yt = "https://www.googleapis.com/youtube/v3/"
up = get(yt + "channels", part="contentDetails,statistics", mine="true")["items"][0]
print("canal:", up["statistics"])
os.makedirs("datos", exist_ok=True)
json.dump({**up["statistics"], "actualizado": datetime.datetime.now(datetime.timezone.utc).isoformat()}, open("datos/canal.json", "w"), indent=1)
_todos, _tok = [], None
while True:
    _q = dict(part="contentDetails", maxResults=50, playlistId=up["contentDetails"]["relatedPlaylists"]["uploads"])
    if _tok:
        _q["pageToken"] = _tok
    _r = get(yt + "playlistItems", **_q)
    _todos += [i["contentDetails"]["videoId"] for i in _r["items"]]
    _tok = _r.get("nextPageToken")
    if not _tok:
        break
# totales de TODOS los vídeos (el detalle con Analytics se limita a los 50 más recientes)
_tot = {}
for _k in range(0, len(_todos), 50):
    for _v in get(yt + "videos", part="statistics,contentDetails,status", id=",".join(_todos[_k:_k + 50]))["items"]:
        _tot[_v["id"]] = {"vistas": int(_v["statistics"].get("viewCount", 0)), "dur": _v["contentDetails"]["duration"], "privacidad": _v["status"]["privacyStatus"]}
os.makedirs("datos", exist_ok=True)
json.dump({"actualizado": datetime.datetime.now(datetime.timezone.utc).isoformat(), "videos": _tot}, open("datos/totales.json", "w"), indent=1)
ids = _todos[:50]
vids = get(yt + "videos", part="snippet,status,statistics,contentDetails", id=",".join(ids))["items"]
today = datetime.date.today().isoformat()
out = []
for v in vids:
    e = {"id": v["id"], "titulo": v["snippet"]["title"], "privacidad": v["status"]["privacyStatus"],
         "publicado": v["snippet"]["publishedAt"], "dur": v["contentDetails"]["duration"], "stats": v["statistics"]}
    pub = v["snippet"]["publishedAt"][:10]
    for nombre, metrics, dims in [
        ("resumen", "views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,subscribersGained,likes,comments,shares", None),
        ("impresiones", "videoThumbnailImpressions,videoThumbnailImpressionsClickRate", None),
        ("fuentes", "views,estimatedMinutesWatched", "insightTrafficSourceType"),
        ("curva", "audienceWatchRatio,relativeRetentionPerformance", "elapsedVideoTimeRatio"),
    ]:
        try:
            q = dict(ids="channel==MINE", startDate=pub, endDate=today, metrics=metrics, filters=f"video=={v['id']}")
            if dims:
                q["dimensions"] = dims
                q["sort"] = dims if dims.startswith("elapsed") else "-views"
            e[nombre] = get("https://youtubeanalytics.googleapis.com/v2/reports", **q).get("rows")
        except urllib.error.HTTPError as ex:
            e[nombre] = f"error {ex.code} {ex.read()[:160]}"
    print(json.dumps(e, ensure_ascii=False))
    out.append(e)
os.makedirs("datos", exist_ok=True)
json.dump(out, open("datos/metricas.json", "w"), ensure_ascii=False, indent=1)
