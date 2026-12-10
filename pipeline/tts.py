"""Voz sintética gratuita con Piper (código abierto)."""
import subprocess
import sys
import wave
from pathlib import Path

DEFAULT_VOICE = "es_ES-davefx-medium"


def ensure_voice(voice: str, data_dir: Path) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    if not (data_dir / f"{voice}.onnx").exists():
        subprocess.run(
            [sys.executable, "-m", "piper.download_voices", "--data-dir", str(data_dir), voice],
            check=True,
        )


def synth(text: str, out: Path, voice: str, data_dir: Path) -> float:
    """Genera un WAV con la voz y devuelve su duración en segundos."""
    if not out.exists():
        subprocess.run(
            [sys.executable, "-m", "piper", "-m", voice, "--data-dir", str(data_dir), "-f", str(out)],
            input=text.encode("utf-8"),
            check=True,
        )
    return wav_duration(out)


def wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / float(w.getframerate())
