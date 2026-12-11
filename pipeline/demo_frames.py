"""Solo para demos: recupera una imagen por escena a partir de un vídeo ya producido,
para no gastar cuota de Cloudflare. Uso: demo_frames.py video.mp4 carpeta_salida miniatura.jpg [escenas_a_regenerar]
Guarda fallback_XX.jpg de todas las escenas y scene_XX.jpg de las que no se regeneran."""
import subprocess
import sys
from pathlib import Path

# Duración de cada escena (con pausa) en la producción original de Valdivia.
D = [4.4, 7.9, 4.1, 11.6, 4.4, 9.1, 4.1, 8.4, 6.3, 4.1, 5.7, 5.9, 7.5, 2.2, 7.0, 5.6, 5.7, 5.1, 10.7, 5.6, 7.2, 6.8, 9.8, 24.8]
src, out, thumb = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
except_scenes = {int(x) for x in sys.argv[4].split(",")} if len(sys.argv) > 4 and sys.argv[4] else set()
out.mkdir(parents=True, exist_ok=True)
t = 0.0
for i, d in enumerate(D, 1):
    kind = (i - 1) % 4
    # zoom casi 1.0 al inicio (tipo 0) o al final (tipo 1); en los paneos se coge el centro
    at = t + 0.35 if kind == 0 else (t + d - 0.15 if kind == 1 else t + d / 2)
    dst = out / f"fallback_{i:02d}.jpg"
    # prueba varios instantes cercanos y se queda con el más luminoso (evita fotogramas negros)
    from PIL import Image, ImageStat
    best, best_b = None, -1.0
    for dt in (0, -0.4, 0.4, -0.8, 0.8, -1.5, 1.5):
        cand = max(t + 0.1, min(at + dt, t + d - 0.05))
        tmp = out / f"_cand.jpg"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{cand:.2f}", "-i", str(src), "-frames:v", "1",
                        "-vf", "scale=1344:768", "-q:v", "2", str(tmp)], check=True)
        b = ImageStat.Stat(Image.open(tmp).convert("L")).mean[0]
        if b > best_b:
            best_b = b
            tmp.replace(dst)
        if b > 25:
            break
    if i not in except_scenes:
        subprocess.run(["cp", str(dst), str(out / f"scene_{i:02d}.jpg")], check=True)
    print(f"escena {i}: brillo {best_b:.0f}" + (" (se regenerará)" if i in except_scenes else ""))
    if i == 19:
        subprocess.run(["cp", str(dst), str(thumb)], check=True)
    t += d
print("escenas recuperadas:", len(D))
