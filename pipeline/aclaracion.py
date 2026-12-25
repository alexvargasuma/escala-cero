"""Añade una aclaración a la descripción de un vídeo y la publica como comentario del canal (idempotente).
Uso: aclaracion.py video_id "marcador" "texto" """
import json, sys, urllib.error, urllib.request, urllib.parse
import upload
vid, marca, texto = sys.argv[1:4]
H = {"Authorization": f"Bearer {upload._access_token()}", "Content-Type": "application/json"}
API = "https://www.googleapis.com/youtube/v3/"


def call(path, method="GET", body=None, **p):
    url = API + path + ("?" + urllib.parse.urlencode(p) if p else "")
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, json.dumps(body).encode() if body else None, H, method=method))
    except urllib.error.HTTPError as e:
        print("ERROR", path, e.code, e.read()[:500])
        raise
    return json.load(r)


v = call("videos", part="snippet", id=vid)["items"][0]["snippet"]
print("DESCRIPCIÓN ACTUAL:\n", v["description"])
if marca.lower() in v["description"].lower():
    print("descripción: ya tenía la aclaración")
else:
    sn = {k: v[k] for k in ("title", "description", "categoryId") if k in v}
    sn["tags"] = v.get("tags", [])
    sn["description"] = v["description"].rstrip() + "\n\n" + texto
    call("videos", method="PUT", body={"id": vid, "snippet": sn}, part="snippet")
    print("descripción: aclaración añadida")
yo = call("channels", part="id", mine="true")["items"][0]["id"]
hilos = call("commentThreads", part="snippet", videoId=vid, maxResults=100, textFormat="plainText")["items"]
ya = [h for h in hilos if h["snippet"]["topLevelComment"]["snippet"].get("authorChannelId", {}).get("value") == yo
      and marca.lower() in h["snippet"]["topLevelComment"]["snippet"]["textDisplay"].lower()]
if ya:
    print("comentario: ya existía", ya[0]["id"])
else:
    r = call("commentThreads", method="POST", part="snippet", body={"snippet": {"videoId": vid, "channelId": yo,
             "topLevelComment": {"snippet": {"textOriginal": texto}}}})
    print("comentario publicado", r["id"])
