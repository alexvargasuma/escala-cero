"""Rehace solo las miniaturas (sin cuota) con fondos coherentes con cada texto y pone una en el vídeo.
Uso: thumbs_only.py video.json carpeta_build id_video numero_de_miniatura"""
import json
import sys
from pathlib import Path

import infografias
import thumbnails
import upload

meta = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
out, vid, pick = Path(sys.argv[2]), sys.argv[3], int(sys.argv[4])
for i, s in enumerate(meta["scenes"], 1):
    if s.get("draw"):
        infografias.DIBUJOS[s["draw"]](out / f"scene_{i:02d}.jpg")
fb = [out / f"scene_{n:02d}.jpg" for n in meta["thumbnail_fallback_scenes"]]
# sin cuota: cada concepto usa la escena correspondiente como fondo
import images
images.generate = lambda *a, **k: (_ for _ in ()).throw(images.QuotaError("sin cuota"))
for p in out.glob("thumbs/raw_*.jpg"):
    p.unlink()
thumbnails.build(meta["thumbnails"], meta["style"], out / "thumbs", fallback=fb)
chosen = out / "thumbs" / f"thumb_{pick:02d}.jpg"
Path("demo5").mkdir(exist_ok=True)
for n in range(1, 11):
    (Path("demo5") / f"thumb_{n:02d}.jpg").write_bytes((out / "thumbs" / f"thumb_{n:02d}.jpg").read_bytes())
upload.set_thumbnail(vid, chosen)
print("Miniatura puesta:", chosen.name)
