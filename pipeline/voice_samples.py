"""Genera muestras de voz en español con varias opciones gratuitas, para elegir."""
import json
import subprocess
import sys
import traceback
import urllib.request
from pathlib import Path

TEXT = ("Durante ocho minutos, el suelo de Chile no dejó de moverse. "
        "Fue el terremoto más fuerte que la humanidad ha medido jamás. "
        "Y lo más inquietante: la Tierra avisó un día antes.")
OUT = Path("demo/voz")
OUT.mkdir(parents=True, exist_ok=True)
WORK = Path("voices_tmp")
WORK.mkdir(exist_ok=True)


def to_mp3(src: Path, name: str) -> None:
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-b:a", "96k", str(OUT / f"{name}.mp3")], check=True)
    print("OK", name)


def piper():
    url = "https://huggingface.co/rhasspy/piper-voices/resolve/main/voices.json"
    voices = json.load(urllib.request.urlopen(url))
    names = sorted(v for v in voices if v.startswith("es_") and v.endswith(("-medium", "-high")))
    print("Voces Piper en español:", names)
    for v in names:
        try:
            subprocess.run([sys.executable, "-m", "piper.download_voices", "--data-dir", str(WORK), v], check=True)
            wav = WORK / f"{v}.wav"
            subprocess.run([sys.executable, "-m", "piper", "-m", v, "--data-dir", str(WORK), "-f", str(wav)],
                           input=TEXT.encode(), check=True)
            to_mp3(wav, f"piper_{v}")
        except Exception:
            print("FALLO piper", v)
            traceback.print_exc()


def kokoro():
    base = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
    for f in ("kokoro-v1.0.onnx", "voices-v1.0.bin"):
        if not (WORK / f).exists():
            urllib.request.urlretrieve(base + f, WORK / f)
    import soundfile as sf
    from kokoro_onnx import Kokoro
    k = Kokoro(str(WORK / "kokoro-v1.0.onnx"), str(WORK / "voices-v1.0.bin"))
    for v in ("em_alex", "em_santa", "ef_dora"):
        try:
            samples, sr = k.create(TEXT, voice=v, speed=0.95, lang="es")
            wav = WORK / f"kokoro_{v}.wav"
            sf.write(wav, samples, sr)
            to_mp3(wav, f"kokoro_{v}")
        except Exception:
            print("FALLO kokoro", v)
            traceback.print_exc()


def edge():
    for v in ("es-ES-AlvaroNeural", "es-MX-JorgeNeural", "es-US-AlonsoNeural"):
        try:
            mp3 = OUT / f"edge_{v}.mp3"
            subprocess.run([sys.executable, "-m", "edge_tts", "--voice", v, "--rate=-5%", "--text", TEXT,
                            "--write-media", str(mp3)], check=True)
            print("OK edge", v)
        except Exception:
            print("FALLO edge", v)
            traceback.print_exc()


for fn in (piper, kokoro, edge):
    try:
        fn()
    except Exception:
        print("FALLO grupo", fn.__name__)
        traceback.print_exc()
