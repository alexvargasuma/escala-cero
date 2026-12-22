#!/usr/bin/env python3
"""Revisión automática de un vídeo con Gemini (imagen + audio) antes de publicarlo.

    python pipeline/revision_gemini.py <archivo.mp4 | URL pública de YouTube> [--guion videos/<id>/video.json] [--salida informe.json]

Detecta: palabras que no se entienden o mal pronunciadas, voz robótica, música/efectos que tapan la voz,
imágenes que no cuadran con lo narrado y frases confusas. Es INFORMATIVA: nunca bloquea una publicación
(cualquier error o falta de cuota sale como aviso y código 0). Usa modelos «flash» con nivel gratuito; su cuota es
independiente de la de voz (gemini-*-tts), así que no gasta la voz de los vídeos.
Variables: GEMINI_API_KEY, GEMINI_REVIEW_MODELS (lista separada por comas, por orden de preferencia).
"""
import json, os, subprocess, sys, tempfile, time, urllib.error, urllib.request
from pathlib import Path

API = "https://generativelanguage.googleapis.com"
MODELOS = [m.strip() for m in os.environ.get("GEMINI_REVIEW_MODELS", "gemini-3.8-flash,gemini-3.5-flash-lite,gemini-2.5-flash").split(",") if m.strip()]

PROMPT = """Eres el revisor de calidad de un canal de YouTube en español de documentales animados sobre desastres e historia real.
Escucha y mira el vídeo entero y devuelve SOLO un JSON. Sé concreto y honesto: si no estás seguro, di baja confianza; no inventes fallos.
Busca:
1. "ininteligible": palabras o frases que se oyen mal, se pisan con la música/efectos o se pronuncian mal (incluye nombres propios, cifras y siglas).
2. "voz_robotica": momentos en que la voz suena robótica, monótona, con ritmo o entonación antinatural, o cortes bruscos.
3. "mezcla": música o efectos que tapan la voz o volumen desequilibrado.
4. "imagen_no_cuadra": imágenes que no corresponden a lo que se narra, escenas repetidas o artefactos visuales (manos, texto deformado).
5. "frase_confusa": frases que un oyente no entendería a la primera.
Formato exacto:
{"nota_global": 0-10, "resumen": "2 frases",
 "problemas": [{"tipo": "ininteligible|voz_robotica|mezcla|imagen_no_cuadra|frase_confusa", "t": "mm:ss", "cita": "lo que se oye o se ve", "gravedad": "alta|media|baja", "confianza": 0-1, "propuesta": "arreglo concreto"}]}
"""


def _req(url, data=None, headers=None, method=None, timeout=300):
    h = {"x-goog-api-key": os.environ["GEMINI_API_KEY"].strip(), **(headers or {})}
    return urllib.request.urlopen(urllib.request.Request(url, data, h, method=method), timeout=timeout)


def comprimir(src, dst):
    """360p, 1 fps: Gemini muestrea el vídeo a 1 fps; el audio se conserva con buena calidad."""
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-vf", "scale=-2:360,fps=2", "-c:v", "libx264", "-crf", "30",
                    "-preset", "veryfast", "-c:a", "aac", "-b:a", "96k", str(dst)], check=True)


def subir(path):
    size = os.path.getsize(path)
    r = _req(f"{API}/upload/v1beta/files", json.dumps({"file": {"display_name": Path(path).name}}).encode(),
             {"X-Goog-Upload-Protocol": "resumable", "X-Goog-Upload-Command": "start", "X-Goog-Upload-Header-Content-Length": str(size),
              "X-Goog-Upload-Header-Content-Type": "video/mp4", "Content-Type": "application/json"})
    up = r.headers["X-Goog-Upload-URL"]
    r = _req(up, Path(path).read_bytes(), {"X-Goog-Upload-Offset": "0", "X-Goog-Upload-Command": "upload, finalize", "Content-Length": str(size)})
    f = json.load(r)["file"]
    for _ in range(60):  # espera a que el archivo esté procesado
        if f.get("state") == "ACTIVE":
            return f
        if f.get("state") == "FAILED":
            raise RuntimeError("Gemini no pudo procesar el archivo")
        time.sleep(5)
        f = json.load(_req(f"{API}/v1beta/{f['name']}"))
    raise RuntimeError("tiempo agotado procesando el archivo")


def revisar(fuente, guion=None):
    tmp = None
    if fuente.startswith("http"):
        parte = {"fileData": {"fileUri": fuente}}
    else:
        tmp = tempfile.mkdtemp(prefix="rev_")
        c = Path(tmp) / "revision.mp4"
        comprimir(fuente, c)
        f = subir(c)
        parte = {"fileData": {"fileUri": f["uri"], "mimeType": "video/mp4"}}
    texto = PROMPT
    if guion:
        escenas = json.loads(Path(guion).read_text(encoding="utf-8")).get("scenes", [])
        texto += "\nGuion previsto (para saber qué debería oírse):\n" + "\n".join(f"{i}. {s.get('narration','')}" for i, s in enumerate(escenas, 1))
    body = {"contents": [{"parts": [parte, {"text": texto}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2}}
    ultimo = None
    for m in MODELOS:
        try:
            j = json.load(_req(f"{API}/v1beta/models/{m}:generateContent", json.dumps(body).encode(), {"Content-Type": "application/json"}, timeout=900))
            out = "".join(p.get("text", "") for p in j["candidates"][0]["content"]["parts"])
            informe = json.loads(out)
            informe["modelo"] = m
            return informe
        except urllib.error.HTTPError as e:
            ultimo = f"{m}: HTTP {e.code} {e.read()[:300]!r}"
        except Exception as e:  # noqa: BLE001
            ultimo = f"{m}: {e!r}"[:400]
        print("AVISO revisión:", ultimo, flush=True)
    raise RuntimeError(ultimo or "sin modelos")


def main():
    a = sys.argv[1:]
    if not a:
        raise SystemExit(__doc__)
    guion = a[a.index("--guion") + 1] if "--guion" in a else None
    salida = a[a.index("--salida") + 1] if "--salida" in a else None
    try:
        inf = revisar(a[0], guion)
    except Exception as e:  # noqa: BLE001  — informativa: nunca bloquea
        inf = {"error": str(e)[:500]}
        print("AVISO: revisión con Gemini no disponible:", inf["error"])
    if "problemas" in inf:
        print(f"Nota {inf.get('nota_global')}/10 ({inf['modelo']}): {inf.get('resumen','')}")
        for p in inf["problemas"]:
            print(f"- [{p.get('gravedad')}] {p.get('t')} {p.get('tipo')}: {p.get('cita')} → {p.get('propuesta')} (conf. {p.get('confianza')})")
    if salida:
        Path(salida).parent.mkdir(parents=True, exist_ok=True)
        Path(salida).write_text(json.dumps(inf, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
