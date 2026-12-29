#!/usr/bin/env python3
"""Cola de Shorts: reparte las subidas a lo largo de los días (la API de YouTube da ~10.000 unidades/día; una subida
cuesta 1.600) y programa cada Short en el siguiente hueco libre de un calendario fijo de 5 huecos diarios.

    python pipeline/shorts_cola.py encolar build/<video>/cola_shorts   # sube los MP4 a la release «shorts-cola» y los apunta
    python pipeline/shorts_cola.py subir [--max 4]                     # sube a YouTube (programados) los pendientes
    python pipeline/shorts_cola.py ver

Estado en datos/shorts_cola.json. Los MP4 viven como assets de la release `shorts-cola` hasta que se suben.
"""
import json
import os
import subprocess
import sys
import tempfile
import urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
ESTADO = ROOT / "datos" / "shorts_cola.json"
LARGOS = ROOT / "datos" / "largos.json"
RELEASE = "shorts-cola"
TZ = ZoneInfo("Europe/Madrid")
HUECOS = ["08:30", "16:00", "19:00"]  # exp. 13 (25-dic): 3 al día (antes 5)  # exp. 10 (22-dic): sin 20:00/22:00 (peor vistas/h), prueba 14:00 y 19:00; largos a las 18:00 (lun/mié/vie/sáb)
MAX_DIA = 3  # por día de cuota de YouTube (se reinicia a las 08:00 UTC); deja ~3.500 unidades para el largo y el resto
TAGS = ["shorts", "historia", "desastres", "documental animado", "curiosidades"]


def _load(p, vacio):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else vacio


def _save(p, d):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def _gh(*a, check=True):
    return subprocess.run(["gh", *a], check=check, capture_output=True, text=True)


def _parse(t):
    return datetime.strptime(t, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def encolar(carpeta):
    carpeta = Path(carpeta)
    man = carpeta / "manifest.json"
    if not man.exists():
        print("sin manifest: nada que encolar")
        return
    m = json.loads(man.read_text(encoding="utf-8"))
    est = _load(ESTADO, {"items": []})
    largos = _load(LARGOS, {})
    idf = carpeta.parent / "largo_id.txt"
    if idf.exists():
        largos[m["video"]] = idf.read_text().strip()
        _save(LARGOS, largos)
    if _gh("release", "view", RELEASE, check=False).returncode != 0:
        _gh("release", "create", RELEASE, "--title", "Cola de Shorts", "--notes", "MP4 pendientes de subir (los borra el bot al subirlos).")
    base = _parse(m["publish_at"]) + timedelta(hours=2) if m.get("publish_at") else datetime.now(timezone.utc)
    ya = {i["id"] for i in est["items"]}
    nuevos = 0
    for sh in m["shorts"]:
        iid = sh["archivo"].removesuffix(".mp4")
        if iid in ya:
            viejo = next(i for i in est["items"] if i["id"] == iid)
            if os.environ.get("REHACER_SHORTS") == "true" and viejo["estado"] == "pendiente":  # vídeo rehecho: cambia el MP4, no el título ni el turno
                _gh("release", "upload", RELEASE, str(carpeta / sh["archivo"]), "--clobber")
                print(f"rehecho {iid}")
            continue
        _gh("release", "upload", RELEASE, str(carpeta / sh["archivo"]), "--clobber")
        est["items"].append({"id": iid, "video": m["video"], "asset": sh["archivo"], "titulo": sh["titulo"],
                             "descripcion": sh["descripcion"], "tags": m.get("tags", []), "manual": sh["manual"], "voz": m.get("voz", "Iapetus"),
                             "no_antes": base.strftime("%Y-%m-%dT%H:%M:%SZ"), "estado": "pendiente"})
        nuevos += 1
    _save(ESTADO, est)
    print(f"encolados {nuevos} Shorts de {m['video']}")


def _huecos(desde, hasta):
    d = desde.astimezone(TZ).date()
    while True:
        for h in HUECOS:
            hh, mm = map(int, h.split(":"))
            c = datetime(d.year, d.month, d.day, hh, mm, tzinfo=TZ).astimezone(timezone.utc)
            if c > desde:
                yield c
        d += timedelta(days=1)


def _inicio_dia_cuota(now):
    t = now.replace(hour=8, minute=0, second=0, microsecond=0)
    return t if now >= t else t - timedelta(days=1)


def subir(maximo=MAX_DIA):
    import upload
    est = _load(ESTADO, {"items": []})
    largos = _load(LARGOS, {})
    now = datetime.now(timezone.utc)
    hechos_hoy = sum(1 for i in est["items"] if i.get("subido_el") and _parse(i["subido_el"]) >= _inicio_dia_cuota(now))
    cupo = max(0, maximo - hechos_hoy)
    ocupados = {i["slot"] for i in est["items"] if i.get("slot")}
    pend = sorted((i for i in est["items"] if i["estado"] == "pendiente"), key=lambda i: (i["no_antes"], not i["manual"], i["id"]))
    print(f"pendientes {len(pend)}, subidos hoy {hechos_hoy}, cupo {cupo}")
    tmp = Path(tempfile.mkdtemp())
    for it in pend[:cupo]:
        desde = max(now + timedelta(minutes=45), _parse(it["no_antes"]))
        slot = next(s for s in _huecos(desde, None) if s.strftime("%Y-%m-%dT%H:%M:%SZ") not in ocupados)
        slot_txt = slot.strftime("%Y-%m-%dT%H:%M:%SZ")
        try:
            _gh("release", "download", RELEASE, "-p", it["asset"], "-D", str(tmp), "--clobber")
            largo = largos.get(it["video"])
            desc = it["descripcion"]
            if largo:
                desc += f"\n\nVídeo completo: https://youtu.be/{largo}"
            desc += ("\n\nSuscríbete: un desastre real contado cada día.\n#Shorts #historia #desastres #documental\n"
                     "Narración e ilustraciones generadas con inteligencia artificial.")
            vid = upload.upload_video(tmp / it["asset"], {"title": it["titulo"], "description": desc,
                                                          "tags": sorted(set(TAGS + it.get("tags", []))), "language": "es"}, slot_txt)
        except urllib.error.HTTPError as e:
            cuerpo = e.read()[:300]
            print(f"{it['id']}: HTTP {e.code} {cuerpo!r}")
            if e.code in (403, 400) and (b"quota" in cuerpo.lower() or b"uploadLimit" in cuerpo):
                print("cuota de la API agotada: sigue mañana")
                break
            continue
        except subprocess.CalledProcessError as e:
            print(f"{it['id']}: sin asset en la release ({e.stderr.strip()[:120]}); se descarta")
            it["estado"] = "perdido"
            continue
        it.update(estado="subido", yt_id=vid, voz=it.get("voz", "Iapetus"), slot=slot_txt, subido_el=now.strftime("%Y-%m-%dT%H:%M:%SZ"))
        ocupados.add(slot_txt)
        _gh("release", "delete-asset", RELEASE, it["asset"], "-y", check=False)
        print(f"subido {it['id']} -> https://youtu.be/{vid} programado {slot_txt}")
        _save(ESTADO, est)
    _save(ESTADO, est)


def ver():
    est = _load(ESTADO, {"items": []})
    for i in est["items"]:
        print(f"{i['estado']:<9} {i.get('slot', '-'):<21} {i['id']:<22} {i['titulo']}")


if __name__ == "__main__":
    c = sys.argv[1] if len(sys.argv) > 1 else "ver"
    if c == "encolar":
        encolar(sys.argv[2])
    elif c == "subir":
        subir(int(sys.argv[sys.argv.index("--max") + 1]) if "--max" in sys.argv else MAX_DIA)
    else:
        ver()
