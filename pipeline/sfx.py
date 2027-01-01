"""Sonido original generado por código: sin licencias ni derechos de terceros.

Efectos (retumbar, impacto, viento, agua, crepitar, sirena, derrumbe, tren, telégrafo, whoosh) y una base musical
ambiental. Todo se sintetiza con numpy, así que se puede usar comercialmente sin atribución.
"""
import subprocess
from pathlib import Path

import numpy as np

SR = 44100
CONTINUOUS = {"rumble", "wind", "water", "crackle", "siren", "train"}


def _rng(seed: str):
    return np.random.default_rng(sum(ord(c) * (i + 1) for i, c in enumerate(seed)) % (2**32))


def _filter(x: np.ndarray, lo: float | None, hi: float | None) -> np.ndarray:
    spec = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    mask = np.ones_like(f)
    if lo:
        mask *= 1 / (1 + (lo / np.maximum(f, 1e-3)) ** 4)
    if hi:
        mask *= 1 / (1 + (f / hi) ** 4)
    return np.fft.irfft(spec * mask, len(x))


def _norm(x: np.ndarray, peak: float = 0.9) -> np.ndarray:
    return x / max(np.abs(x).max(), 1e-9) * peak


def _env(n: int, fade: float = 0.3) -> np.ndarray:
    k = int(fade * SR)
    e = np.ones(n)
    k = min(k, n // 2)
    if k:
        e[:k] = np.linspace(0, 1, k)
        e[-k:] = np.linspace(1, 0, k)
    return e


def make(kind: str, dur: float, seed: str = "") -> np.ndarray:
    n = max(int(dur * SR), 1)
    r = _rng(kind + seed)
    t = np.arange(n) / SR
    if kind == "rumble":
        x = _filter(r.standard_normal(n), 25, 90)
        x *= 0.6 + 0.4 * np.sin(2 * np.pi * 0.7 * t) * np.sin(2 * np.pi * 0.23 * t + 1)
        x += 0.5 * _filter(r.standard_normal(n), 120, 260) * np.abs(np.sin(2 * np.pi * 1.7 * t)) ** 3
        return _norm(x, 0.85) * _env(n)
    if kind == "impact":
        n = int(min(dur, 2.5) * SR)
        t = np.arange(n) / SR
        x = np.sin(2 * np.pi * (48 + 40 * np.exp(-t * 9)) * t) * np.exp(-t * 3.2)
        x += 0.5 * _filter(r.standard_normal(n), 40, 700) * np.exp(-t * 6)
        return _norm(x, 0.95)
    if kind == "whoosh":
        n = int(min(dur, 1.6) * SR)
        t = np.arange(n) / SR
        x = _filter(r.standard_normal(n), 300, 3500)
        x *= np.sin(np.pi * t / t[-1]) ** 2
        return _norm(x, 0.6)
    if kind == "wind":
        x = _filter(r.standard_normal(n), 180, 900)
        x *= 0.55 + 0.45 * np.sin(2 * np.pi * 0.13 * t + 2) * np.sin(2 * np.pi * 0.31 * t)
        return _norm(x, 0.5) * _env(n, 0.8)
    if kind == "water":
        x = _filter(r.standard_normal(n), 100, 1800)
        x *= 0.45 + 0.55 * (0.5 + 0.5 * np.sin(2 * np.pi * 0.17 * t - 1)) ** 2
        return _norm(x, 0.55) * _env(n, 0.8)
    if kind == "crackle":
        x = np.zeros(n)
        idx = r.integers(0, n, int(dur * 40))
        x[idx] = r.uniform(0.3, 1.0, len(idx)) * r.choice([-1, 1], len(idx))
        x = _filter(x, 400, 5000)
        x += 0.3 * _filter(r.standard_normal(n), 80, 400) * 0.3
        return _norm(x, 0.5) * _env(n, 0.5)
    if kind == "siren":
        f = 700 + 180 * np.sin(2 * np.pi * 0.35 * t)
        x = np.sin(2 * np.pi * np.cumsum(f) / SR)
        x = _filter(x, 300, 2500)
        return _norm(x, 0.35) * _env(n, 0.6)
    if kind == "crumble":  # derrumbe: cascotes sobre un fondo grave que se apaga
        n = int(min(dur, 4.0) * SR)
        t = np.arange(n) / SR
        x = np.zeros(n)
        idx = (n * r.random(int(120 * n / SR)) ** 1.6).astype(int)
        x[idx] = r.uniform(0.2, 1.0, len(idx)) * r.choice([-1, 1], len(idx))
        x = _norm(_filter(x, 90, 1400)) + 0.8 * _norm(_filter(r.standard_normal(n), 35, 220))
        return _norm(x * np.exp(-t * 0.9) * np.minimum(1, t / 0.05), 0.85) * _env(n, 0.04)
    if kind == "train":  # traqueteo sobre raíles y vapor
        x = 0.35 * _norm(_filter(r.standard_normal(n), 60, 500))
        g = np.exp(-np.arange(int(0.09 * SR)) / (0.02 * SR)) * _filter(r.standard_normal(int(0.09 * SR)), 120, 1500)
        for k in np.arange(0, dur, 0.62):
            for off, v in ((0, 1.0), (0.14, 0.7)):
                a = int((k + off) * SR)
                if a + len(g) < n:
                    x[a:a + len(g)] += g * v
        return _norm(x, 0.5) * _env(n, 0.6)
    if kind == "telegraph":  # pulsos cortos y largos
        n = int(min(dur, 5.0) * SR)
        x = np.zeros(n)
        a = int(0.2 * SR)
        while True:
            m = int((0.07 if r.random() < 0.6 else 0.2) * SR)
            if a + m >= n:
                break
            x[a:a + m] = np.sin(2 * np.pi * 620 * np.arange(m) / SR) * _env(m, 0.006)
            a += m + int(0.09 * SR * (1 if r.random() < 0.75 else 3))
        return _norm(x, 0.3)
    print(f"AVISO: efecto de sonido desconocido «{kind}»; se omite")  # un sonido nunca tumba la versión animada
    return np.zeros(int(0.1 * SR))


def music(dur: float, mood: str = "tension") -> np.ndarray:
    """Base ambiental: acordes graves que cambian despacio y un pulso lejano."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    chords = {"tension": [(55.0, 82.4, 130.8), (51.9, 77.8, 123.5), (49.0, 73.4, 116.5), (46.2, 69.3, 110.0)],
              "calm": [(65.4, 98.0, 164.8), (61.7, 92.5, 155.6), (73.4, 110.0, 174.6), (65.4, 98.0, 146.8)]}[mood]
    out = np.zeros(n)
    seg = 12.0
    for i in range(int(np.ceil(dur / seg)) + 1):
        a, b = int(i * seg * SR), min(int((i + 1) * seg * SR + 2 * SR), n)
        if a >= n:
            break
        tt = t[a:b]
        pad = np.zeros(b - a)
        for f in chords[i % len(chords)]:
            for det in (-0.4, 0.0, 0.5):
                pad += np.sin(2 * np.pi * (f + det) * tt) + 0.3 * np.sin(2 * np.pi * 2 * (f + det) * tt)
        pad *= np.minimum(1, np.minimum(tt - tt[0], tt[-1] - tt) / 3.0)
        out[a:b] += pad
    out *= 0.7 + 0.3 * np.sin(2 * np.pi * 0.05 * t)
    if mood == "tension":
        beat = (np.sin(2 * np.pi * 1.0 * t) > 0.985).astype(float)
        out += 4 * _filter(np.convolve(beat, np.exp(-np.arange(int(0.4 * SR)) / (0.08 * SR)), "same"), 30, 90)
    return _norm(out, 0.8)


def _load(wav: Path) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(wav), "-f", "f32le", "-ar", str(SR), "-ac", "1", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


def mix(wavs: list[Path], durations: list[float], scenes: list[dict], out_wav: Path,
        mood: str = "tension", with_sound: bool = True, events: list | None = None) -> None:
    """Voz de todas las escenas + efectos por escena + música baja. Escribe un WAV mono 44,1 kHz."""
    total = int(sum(durations) * SR) + SR
    voice = np.zeros(total)
    sfx = np.zeros(total)
    t0 = 0.0
    for w, d, sc in zip(wavs, durations, scenes):
        a = int(t0 * SR)
        v = _load(w)
        voice[a:a + len(v)] += v[: total - a]
        if with_sound:
            for kind in sc.get("sfx", []):
                gain = 0.55
                if kind in CONTINUOUS:
                    x = make(kind, d + 0.4, str(a))
                else:
                    x = make(kind, d, str(a))
                    gain = 0.8
                sfx[a:a + len(x)] += x[: total - a] * gain
        t0 += d
    if with_sound:
        for when, kind, gain in events or []:  # golpes de sonido en los cortes
            a = int(when * SR)
            x = make(kind, 1.2, f"ev{a}")
            if a < total:
                sfx[a:a + len(x)] += x[: total - a] * gain
    mixed = voice * 1.0
    if with_sound:
        # Ducking: música y efectos bajan bajo la voz (la voz se entiende mejor) y suben en las pausas.
        win = int(0.25 * SR)
        env = np.convolve(np.abs(voice), np.ones(win) / win, mode="same")
        duck = 1.0 - 0.65 * np.clip(env / 0.05, 0.0, 1.0)  # 1 = sin voz, 0,35 = voz sonando
        duck = np.convolve(duck, np.ones(int(0.12 * SR)) / int(0.12 * SR), mode="same")
        mixed += sfx * 0.22 * (0.45 + 0.55 * duck)
        m = music(total / SR, mood)
        k = min(len(m), len(mixed))
        mixed[:k] += m[:k] * 0.10 * duck[:k]
    mixed = mixed[: total - SR + int(0.5 * SR)]
    pcm = (np.clip(mixed, -1, 1) * 32767).astype("<i2").tobytes()
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-", str(out_wav)],
                   input=pcm, check=True)
