"""Pone la miniatura elegida (la primera del ranking) a un vídeo ya subido. Uso: set_thumb.py carpeta_thumbs id_video"""
import json
import sys
from pathlib import Path

import upload

d = Path(sys.argv[1])
best = json.loads((d / "scores.json").read_text())["ranking"][0]
upload.set_thumbnail(sys.argv[2], d / best)
print("Miniatura puesta:", best)
