"""Prueba rápida de los motores de voz y su respaldo (no gasta cuota de imágenes)."""
import sys
from pathlib import Path

import tts

texts = ["Durante ocho minutos, el suelo de Chile no dejó de moverse.", "Y lo más inquietante: la Tierra avisó un día antes."]
wavs, engine = tts.synth_all(texts, Path("build/test_voz/voice"))
print("MOTOR:", engine, [round(tts.wav_duration(w), 1) for w in wavs])
