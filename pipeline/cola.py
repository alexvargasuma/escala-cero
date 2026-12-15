#!/usr/bin/env python3
"""Cola de producción del calendario.

    python pipeline/cola.py siguiente      # escribe video=... y publish_at=... (UTC) para el siguiente vídeo a producir
    python pipeline/cola.py preparar       # lista (JSON) de vídeos de los próximos 8 días, para pregenerar imágenes
    python pipeline/cola.py hecho <video>  # lo marca como subido
    python pipeline/cola.py ver            # muestra la cola con las fechas en UTC
    python pipeline/cola.py sueltos        # Shorts sueltos (temas en tendencia) que pueden usar la voz hoy (lista JSON)

Prioridad de la cuota diaria gratuita de Gemini TTS (voz Iapetus): primero los vídeos largos programados y sus
Shorts derivados; los Shorts sueltos de `shorts_sueltos` en cola.json solo se producen con la cuota sobrante, es
decir, cuando no queda ningún vídeo largo pendiente en los próximos 8 días, y nunca retrasan un estreno.

Un vídeo se produce cuando faltan 4 días o menos para su fecha (así hay margen si Cloudflare se queda
sin cuota y hay que reintentar). Si faltan menos de 2 horas, o la fecha ya pasó, se mueve al siguiente
hueco libre del calendario (lun/mié/vie/sáb 18:00 Madrid).
"""
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
COLA = ROOT / "cola.json"
ANTELACION = timedelta(days=4)  # la producción en sí (voz y montaje) no gasta cuota; las imágenes se pregeneran con «imagenes.yml»
MARGEN = timedelta(hours=2)


def _load():
    return json.loads(COLA.read_text(encoding="utf-8"))


def _save(c):
    COLA.write_text(json.dumps(c, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def _local(c, txt):
    return datetime.strptime(txt, "%Y-%m-%d %H:%M").replace(tzinfo=ZoneInfo(c["huecos"]["zona"]))


def _utc(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _siguiente_hueco(c, desde, ocupados):
    tz = ZoneInfo(c["huecos"]["zona"])
    hh, mm = (int(x) for x in c["huecos"]["hora"].split(":"))
    d = desde.astimezone(tz).date()
    for _ in range(60):
        cand = datetime(d.year, d.month, d.day, hh, mm, tzinfo=tz)
        if d.weekday() in c["huecos"]["dias"] and cand - desde > ANTELACION / 3 and cand.strftime("%Y-%m-%d %H:%M") not in ocupados:
            return cand
        d += timedelta(days=1)
    raise SystemExit("No hay hueco libre en los próximos 60 días")


def _out(**kv):
    lines = "".join(f"{k}={v}\n" for k, v in kv.items())
    print(lines, end="")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(lines)


def siguiente(now=None):
    now = now or datetime.now(timezone.utc)
    c = _load()
    cambiado = False
    pendientes = sorted((v for v in c["videos"] if v["estado"] == "pendiente"), key=lambda v: _local(c, v["publicar"]))
    for v in pendientes:
        when = _local(c, v["publicar"])
        if when - now < MARGEN:  # se pasó la fecha: al siguiente hueco libre
            ocupados = {x["publicar"] for x in c["videos"] if x is not v}
            nuevo = _siguiente_hueco(c, now, ocupados)
            print(f"{v['video']}: {v['publicar']} ya no llega; pasa a {nuevo:%Y-%m-%d %H:%M}", file=sys.stderr)
            v["publicar"] = nuevo.strftime("%Y-%m-%d %H:%M")
            cambiado = True
    if cambiado:
        _save(c)
    for v in sorted((v for v in c["videos"] if v["estado"] == "pendiente"), key=lambda v: _local(c, v["publicar"])):
        when = _local(c, v["publicar"])
        if when - now <= ANTELACION:
            _out(video=v["video"], publish_at=_utc(when), cola_cambiada=str(cambiado).lower())
            return
    _out(video="", publish_at="", cola_cambiada=str(cambiado).lower())


def preparar(now=None, dias=8):
    """Vídeos pendientes que se publican en los próximos `dias` días, por orden (para pregenerar imágenes)."""
    now = now or datetime.now(timezone.utc)
    c = _load()
    lista = [v["video"] for v in sorted((v for v in c["videos"] if v["estado"] == "pendiente"),
                                         key=lambda v: _local(c, v["publicar"]))
             if _local(c, v["publicar"]) - now <= timedelta(days=dias)]
    _out(lista=json.dumps(lista))


def sueltos(now=None, dias=8):
    """Shorts sueltos autorizados hoy: solo si ningún vídeo largo pendiente espera voz en los próximos `dias` días."""
    now = now or datetime.now(timezone.utc)
    c = _load()
    hay_largo = any(v["estado"] == "pendiente" and _local(c, v["publicar"]) - now <= timedelta(days=dias) for v in c["videos"])
    lista = [] if hay_largo else [s["video"] for s in c.get("shorts_sueltos", []) if s.get("estado") == "pendiente"]
    _out(sueltos=json.dumps(lista))


def hecho(video):
    c = _load()
    for v in c["videos"]:
        if v["video"] == video:
            v["estado"] = "subido"
            v["subido_el"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    _save(c)


def ver():
    c = _load()
    for v in c["videos"]:
        print(f"{v['publicar']} Madrid = {_utc(_local(c, v['publicar']))}  {v['estado']:<10} {v['video']}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "ver"
    if cmd == "siguiente":
        siguiente()
    elif cmd == "preparar":
        preparar()
    elif cmd == "sueltos":
        sueltos()
    elif cmd == "hecho":
        hecho(sys.argv[2])
    else:
        ver()
