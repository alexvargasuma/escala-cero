"""Radar de tendencias con la YouTube Data API (sin yt-dlp, no raspa youtube.com).

Busca vídeos recientes del nicho, toma los canales que aparecen, lista sus últimos
vídeos con visualizaciones y guarda [{channel,title,views,url,duration,published}]
en datos/tendencias/AAAA-MM-DD.json (formato de swipe.py).
"""
import datetime
import json
import os
import re
import urllib.parse
import urllib.request

import upload

TOKEN = upload._access_token()
QUERIES = [
    "documental desastres historia",
    "documental terremoto tsunami historia",
    "grandes catástrofes de la historia documental",
    "historia real documental animado",
    "accidentes y desastres históricos explicados",
]
MAX_CHANNELS = 14
PER_CHANNEL = 12


def api(path, **params):
    url = "https://www.googleapis.com/youtube/v3/" + path + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {TOKEN}"})
    return json.load(urllib.request.urlopen(req))


def dur(iso):
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    h, mi, s = (int(x or 0) for x in m.groups()) if m else (0, 0, 0)
    return h * 3600 + mi * 60 + s


since = (datetime.datetime.utcnow() - datetime.timedelta(days=90)).strftime("%Y-%m-%dT00:00:00Z")
channels = {}
for q in QUERIES:
    r = api("search", part="snippet", q=q, type="video", order="viewCount", relevanceLanguage="es",
            publishedAfter=since, maxResults=25)
    for it in r.get("items", []):
        channels.setdefault(it["snippet"]["channelId"], it["snippet"]["channelTitle"])
print(len(channels), "canales candidatos")

rows = []
ids = list(channels)[:MAX_CHANNELS]
info = api("channels", part="contentDetails", id=",".join(ids), maxResults=50)
for ch in info.get("items", []):
    up = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    pl = api("playlistItems", part="contentDetails", playlistId=up, maxResults=PER_CHANNEL)
    vids = [i["contentDetails"]["videoId"] for i in pl.get("items", [])]
    if not vids:
        continue
    vs = api("videos", part="snippet,statistics,contentDetails", id=",".join(vids))
    for v in vs.get("items", []):
        rows.append({
            "channel": v["snippet"]["channelTitle"],
            "title": v["snippet"]["title"],
            "views": int(v["statistics"].get("viewCount", 0)),
            "url": "https://www.youtube.com/watch?v=" + v["id"],
            "duration": dur(v["contentDetails"].get("duration")),
            "published": v["snippet"]["publishedAt"][:10],
        })

out = f"datos/tendencias/{datetime.date.today().isoformat()}.json"
os.makedirs("datos/tendencias", exist_ok=True)
json.dump(rows, open(out, "w"), ensure_ascii=False, indent=1)
print(len(rows), "vídeos de", len({r['channel'] for r in rows}), "canales ->", out)
