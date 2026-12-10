"""Voz sintética gratuita con respaldo automático.

Orden: edge-tts (Álvaro) -> Kokoro (Alex) -> Piper. La voz se decide para el vídeo entero:
si falla cualquier escena con un motor, se rehacen todas con el siguiente, para que
nunca se mezclen dos voces en el mismo vídeo.
"""
import asyncio
import os
import subprocess
import sys
import urllib.request
import wave
from pathlib import Path

EDGE_VOICE = "es-ES-AlvaroNeural"
KOKORO_VOICE = "em_alex"
PIPER_VOICE = "es_ES-davefx-medium"
KOKORO_BASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"


def wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / float(w.getframerate())


def _to_wav(src: Path, dst: Path) -> None:
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-ar", "44100", "-ac", "1", str(dst)], check=True)


def _edge(texts: list[str], outdir: Path) -> list[Path]:
    import edge_tts

    async def one(text: str, mp3: Path) -> None:
        last = None
        for attempt in range(3):
            try:
                await edge_tts.Communicate(text, EDGE_VOICE, rate="-5%").save(str(mp3))
                if mp3.stat().st_size > 1000:
                    return
            except Exception as e:  # noqa: BLE001
                last = e
            await asyncio.sleep(2 * (attempt + 1))
        raise RuntimeError(f"edge-tts falló: {last!r}")

    outs = []
    for i, t in enumerate(texts, 1):
        mp3, wav = outdir / f"voice_{i:02d}.mp3", outdir / f"voice_{i:02d}.wav"
        asyncio.run(one(t, mp3))
        _to_wav(mp3, wav)
        outs.append(wav)
    return outs


def _kokoro(texts: list[str], outdir: Path) -> list[Path]:
    import soundfile as sf
    from kokoro_onnx import Kokoro

    models = outdir.parent.parent / ".voices"
    models.mkdir(parents=True, exist_ok=True)
    for f in ("kokoro-v1.0.onnx", "voices-v1.0.bin"):
        if not (models / f).exists():
            urllib.request.urlretrieve(KOKORO_BASE + f, models / f)
    k = Kokoro(str(models / "kokoro-v1.0.onnx"), str(models / "voices-v1.0.bin"))
    outs = []
    for i, t in enumerate(texts, 1):
        samples, sr = k.create(t, voice=KOKORO_VOICE, speed=0.95, lang="es")
        wav = outdir / f"voice_{i:02d}.wav"
        sf.write(wav, samples, sr)
        outs.append(wav)
    return outs


def _piper(texts: list[str], outdir: Path) -> list[Path]:
    models = outdir.parent.parent / ".voices"
    models.mkdir(parents=True, exist_ok=True)
    if not (models / f"{PIPER_VOICE}.onnx").exists():
        subprocess.run([sys.executable, "-m", "piper.download_voices", "--data-dir", str(models), PIPER_VOICE], check=True)
    outs = []
    for i, t in enumerate(texts, 1):
        wav = outdir / f"voice_{i:02d}.wav"
        subprocess.run([sys.executable, "-m", "piper", "-m", PIPER_VOICE, "--data-dir", str(models), "-f", str(wav)],
                       input=t.encode("utf-8"), check=True)
        outs.append(wav)
    return outs


ENGINES = (("edge-tts Álvaro", _edge), ("Kokoro Alex", _kokoro), ("Piper davefx", _piper))


def synth_all(texts: list[str], outdir: Path) -> tuple[list[Path], str]:
    """Devuelve los WAV de cada escena y el nombre del motor usado."""
    outdir.mkdir(parents=True, exist_ok=True)
    skip = [s for s in os.environ.get("TTS_SKIP", "").lower().split(",") if s]
    for name, fn in ENGINES:
        if any(s in name.lower() for s in skip):
            print(f"Voz {name} omitida (TTS_SKIP)")
            continue
        try:
            wavs = fn(texts, outdir)
            print(f"Voz: {name}")
            return wavs, name
        except Exception as e:  # noqa: BLE001
            print(f"AVISO: la voz {name} ha fallado ({e!r}); se prueba la siguiente.")
            for f in outdir.glob("voice_*"):
                f.unlink()
    raise RuntimeError("No ha funcionado ningún motor de voz.")
