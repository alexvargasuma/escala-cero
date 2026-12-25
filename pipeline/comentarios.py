"""Comentarios del canal: descarga los nuevos sin responder y publica las respuestas preparadas.

  python pipeline/comentarios.py fetch    -> datos/comentarios/pendientes.json
  python pipeline/comentarios.py publish  -> publica datos/comentarios/respuestas.json

respuestas.json: {"respuestas": [{"id": "<hilo>", "texto": "..."}], "omitir": ["<hilo>", ...]}
datos/comentarios/respondidos.json guarda lo ya tratado (respondido u omitido) para no repetir.
Antes de publicar se vuelve a comprobar en YouTube que el canal no haya contestado ya ese hilo.
"""
import datetime
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

import upload

D = "datos/comentarios"
API = "https://www.googleapis.com/youtube/v3/"
MAX_PUBLICAR = 40  # 50 unidades de cuota por respuesta
DIAS = 14


def call(path, method="GET", body=None, **params):
    url = API + path + ("?" + urllib.parse.urlencode(params) if params else "")
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req))


def load(name, default):
    try:
        return json.load(open(f"{D}/{name}"))
    except FileNotFoundError:
        return default


def save(name, obj):
    os.makedirs(D, exist_ok=True)
    json.dump(obj, open(f"{D}/{name}", "w"), ensure_ascii=False, indent=1)


def mi_canal():
    return call("channels", part="id", mine="true")["items"][0]["id"]


def ya_respondido_por_mi(thread_id, yo):
    for r in call("comments", part="snippet", parentId=thread_id, maxResults=100).get("items", []):
        if r["snippet"].get("authorChannelId", {}).get("value") == yo:
            return True
    return False


def fetch():
    yo = mi_canal()
    hechos = load("respondidos.json", {})
    limite = (datetime.datetime.utcnow() - datetime.timedelta(days=DIAS)).isoformat() + "Z"
    pendientes, token = [], None
    while len(pendientes) < 100:
        p = dict(part="snippet", allThreadsRelatedToChannelId=yo, order="time", maxResults=100,
                 textFormat="plainText")
        if token:
            p["pageToken"] = token
        try:
            r = call("commentThreads", **p)
        except urllib.error.HTTPError as e:
            if e.code == 403:  # comentarios desactivados / sin vídeos públicos
                print("commentThreads 403:", e.read()[:300])
                print("::error::El token no puede leer comentarios (falta el permiso youtube.force-ssl): regenera YOUTUBE_REFRESH_TOKEN con auth/get_refresh_token.py")
                sys.exit(1)
            raise
        stop = False
        for t in r.get("items", []):
            c = t["snippet"]["topLevelComment"]["snippet"]
            if c["publishedAt"] < limite:
                stop = True
                break
            if t["id"] in hechos or c.get("authorChannelId", {}).get("value") == yo:
                continue
            if t["snippet"]["totalReplyCount"] and ya_respondido_por_mi(t["id"], yo):
                continue
            pendientes.append({"id": t["id"], "videoId": c.get("videoId"), "autor": c["authorDisplayName"],
                               "texto": c["textDisplay"], "likes": c["likeCount"], "fecha": c["publishedAt"]})
        token = r.get("nextPageToken")
        if stop or not token:
            break
    titulos = {}
    ids = sorted({p["videoId"] for p in pendientes if p["videoId"]})
    for i in range(0, len(ids), 50):
        for v in call("videos", part="snippet", id=",".join(ids[i:i + 50]))["items"]:
            titulos[v["id"]] = v["snippet"]["title"]
    for p in pendientes:
        p["video"] = titulos.get(p["videoId"], "")
    save("pendientes.json", {"generado": datetime.datetime.utcnow().isoformat() + "Z", "pendientes": pendientes})
    print(f"{len(pendientes)} comentarios sin tratar")


def publish():
    yo = mi_canal()
    hechos = load("respondidos.json", {})
    resp = load("respuestas.json", {})
    hoy = datetime.date.today().isoformat()
    for tid in resp.get("omitir", []):
        hechos.setdefault(tid, {"estado": "omitido", "fecha": hoy})
    n = 0
    for r in resp.get("respuestas", []):
        tid, texto = r["id"], r["texto"].strip()
        if tid in hechos or not texto or n >= MAX_PUBLICAR:
            continue
        if ya_respondido_por_mi(tid, yo):
            hechos[tid] = {"estado": "ya_respondido", "fecha": hoy}
            continue
        try:
            call("comments", method="POST", part="snippet", body={"snippet": {"parentId": tid, "textOriginal": texto}})
            hechos[tid] = {"estado": "respondido", "fecha": hoy}
            n += 1
            time.sleep(3)
        except urllib.error.HTTPError as e:
            print("Error al responder", tid, e.code, e.read()[:300])
    save("respondidos.json", hechos)
    print(f"{n} respuestas publicadas")


TOKEN = upload._access_token()
{"fetch": fetch, "publish": publish}[sys.argv[1]]()
