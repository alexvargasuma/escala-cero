"""Muestra ANTES/DESPUÉS de la voz (Gemini 3.8 Flash TTS, Iapetus) con las mismas escenas del guion de Tsunami.

ANTES : guion antiguo, texto crudo, pausas borradas y aceleración hasta 1,6x (proceso anterior).
DESPUÉS: guion claro, cifras/nombres hablados, pausas comprimidas (no borradas), sin aceleración fuerte.
ESTILO : igual que DESPUÉS pero con una indicación de estilo delante (se mide la duración para detectar lecturas en voz alta/relleno).
Deja MP3 + informe.json en demo/voz-natural/. Gasta pocas llamadas (2 escenas × 3 variantes).
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import tts

OUT = Path("demo/voz-natural")
OUT.mkdir(parents=True, exist_ok=True)
WORK = Path("build/voz_natural")
ESCENAS = [int(x) for x in os.environ.get("ESCENAS", "2,3,4").split(",")]  # base 0
STYLES = {
    "estilo_A": "Narra como un buen documental: cercano, con ritmo natural y pausas breves entre ideas. Texto:",
    "estilo_B": "Dilo con voz natural y tranquila, como contándole una historia real a un amigo, sin prisa ni tono de robot:",
}
STYLES.update({"corto_C": "Con tensión contenida:", "tono_D": ""})  # tono_D: tono por escena (ver tono())
CHOSEN = os.environ.get("ESTILOS", "corto_C,tono_D,estilo_B").split(",")


def tono(text: str, i: int, n: int) -> str:
    """Indicación MUY corta según la escena (el prefijo largo alarga la lectura >50 %)."""
    if i == 0:
        return "Directo y con gancho:"
    if "?" in text:
        return "Con intriga, entonación de pregunta:"
    if i == n - 1:
        return "Cercano, para cerrar:"
    if any(w in text.lower() for w in ("mueren", "murieron", "muertos", "mata", "desaparecen", "arrastra")):
        return "Grave y serio:"
    return "Con tensión contenida:"
informe = []


def old_fit(wav: Path, text: str) -> Path:
    trimmed, fit = wav.with_suffix(".t.wav"), wav.with_suffix(".old.wav")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-af",
                    "silenceremove=start_periods=1:start_threshold=-45dB:stop_periods=-1:stop_duration=0.45:stop_threshold=-45dB",
                    str(trimmed)], check=True)
    d = tts.wav_duration(trimmed)
    wpm = len(text.split()) / (d / 60)
    tempo = min(1.6, max(1.0, 140 / wpm))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(trimmed), "-af", f"atempo={tempo:.3f}", str(fit)], check=True)
    return fit


def concat(wavs, name):
    lst = WORK / f"{name}.txt"
    sil = WORK / "pausa.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", "0.4", str(sil)], check=True)
    lst.write_text("".join(f"file '{w.resolve()}'\nfile '{sil.resolve()}'\n" for w in wavs))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-ar", "44100", "-ac", "1",
                    "-b:a", "128k", str(OUT / f"{name}.mp3")], check=True)


def variante(name, textos, style, viejo, por_escena=False, todas=None):
    tts.GEMINI_STYLE = style
    if style or por_escena:  # con estilo la lectura se alarga: se compensa con algo más de ritmo (máx. 1,25x)
        tts.MAX_TEMPO = 1.25
    cache = tts._gemini_cache_dir(WORK / name / "voice")
    wavs = []
    for k, t in enumerate(textos):
        if por_escena:
            tts.GEMINI_STYLE = tono(t, ESCENAS[k], len(todas))
        try:
            raw = tts._gemini_scene(t, cache)
        except Exception as e:  # noqa: BLE001
            informe.append({"variante": name, "error": repr(e)[:300]})
            print("ERROR", name, e)
            return
        brut = tts.wav_duration(raw)
        w = old_fit(raw, t) if viejo else tts._gemini_fit(raw, t)
        informe.append({"variante": name, "estilo": tts.GEMINI_STYLE, "palabras": len(t.split()), "bruto_s": round(brut, 1), "final_s": round(tts.wav_duration(w), 1)})
        wavs.append(w)
    concat(wavs, name)


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    antes = json.loads(Path(sys.argv[1]).read_text())["antes"]
    despues = json.loads(Path(sys.argv[1]).read_text())["despues"]
    if os.environ.get("BASE", "1") == "1":
        variante("1_ANTES", [antes[i] for i in ESCENAS], "", True)
        variante("2_DESPUES", [despues[i] for i in ESCENAS], "", False)
    for st in CHOSEN:
        variante(f"3_DESPUES_{st}", [despues[i] for i in ESCENAS], STYLES[st], False, por_escena=(st == "tono_D"), todas=despues)
    (OUT / "informe.json").write_text(json.dumps(informe, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
