"""Montaje con FFmpeg: imagen con movimiento + voz por escena, y unión final."""
import subprocess
from pathlib import Path

FPS = 25
W, H = 1920, 1080


def _motion(index: int, frames: int) -> str:
    """Movimiento de cámara distinto según la escena (zoom in, zoom out, paneo)."""
    kind = index % 4
    zoom_in = f"1+0.22*on/{frames}"
    zoom_out = f"1.22-0.22*on/{frames}"
    center = "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
    if kind == 0:
        return f"zoompan=z='{zoom_in}':{center}"
    if kind == 1:
        return f"zoompan=z='{zoom_out}':{center}"
    if kind == 2:
        return f"zoompan=z='1.18':x='(iw-iw/zoom)*on/{frames}':y='ih/2-(ih/zoom/2)'"
    return f"zoompan=z='1.18':x='(iw-iw/zoom)*(1-on/{frames})':y='ih/2-(ih/zoom/2)'"


def scene_clip(index: int, image: Path, wav: Path, duration: float, out: Path) -> None:
    frames = max(1, round(duration * FPS))
    vf = (
        f"scale=2880:-2,{_motion(index, frames)}:d={frames}:s={W}x{H}:fps={FPS},"
        f"fade=t=in:st=0:d=0.25"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-loop", "1", "-framerate", str(FPS), "-t", f"{duration:.3f}", "-i", str(image),
            "-i", str(wav),
            "-vf", vf,
            "-af", f"apad=whole_dur={duration:.3f},aresample=48000",
            "-ac", "2", "-t", f"{duration:.3f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k", str(out),
        ],
        check=True,
    )


def concat(clips: list[Path], out: Path, music: Path | None = None) -> None:
    lst = out.with_suffix(".txt")
    lst.write_text("".join(f"file '{c.resolve()}'\n" for c in clips))
    joined = out.with_name("joined.mp4")
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(joined)],
        check=True,
    )
    if music and music.exists():
        cmd = [
            "ffmpeg", "-y", "-loglevel", "error", "-i", str(joined), "-stream_loop", "-1", "-i", str(music),
            "-filter_complex",
            "[1:a]volume=0.12[m];[0:a][m]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[a]",
            "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", str(out),
        ]
    else:
        cmd = [
            "ffmpeg", "-y", "-loglevel", "error", "-i", str(joined),
            "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", str(out),
        ]
    subprocess.run(cmd, check=True)


def fmt_ts(seconds: float) -> str:
    s = int(seconds)
    return f"{s // 60}:{s % 60:02d}"


def srt_ts(t: float) -> str:
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def short_clip(clips: list[Path], out: Path, music: Path | None = None) -> float:
    """Vertical 1080x1920: el clip horizontal centrado sobre su propio fondo desenfocado."""
    lst = out.with_suffix(".txt")
    lst.write_text("".join(f"file '{c.resolve()}'\n" for c in clips))
    joined = out.with_name(out.stem + "_h.mp4")
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(joined)],
        check=True,
    )
    fc = (
        "[0:v]split[a][b];"
        "[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=40:6[bg];"
        "[b]scale=1080:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,format=yuv420p[v]"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error", "-i", str(joined), "-filter_complex", fc,
            "-map", "[v]", "-map", "0:a", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-c:a", "aac", "-b:a", "160k", str(out),
        ],
        check=True,
    )
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(out)],
        capture_output=True, text=True, check=True,
    )
    return float(r.stdout.strip())


def short_from_video(final: Path, start: float, end: float, out: Path) -> float:
    """Short vertical cortado del vídeo final (conserva efectos y música)."""
    fc = (
        "[0:v]split[a][b];"
        "[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=40:6[bg];"
        "[b]scale=1080:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,format=yuv420p[v]"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{start:.2f}", "-t", f"{end - start:.2f}", "-i", str(final),
         "-filter_complex", fc, "-map", "[v]", "-map", "0:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
         "-c:a", "aac", "-b:a", "160k", str(out)],
        check=True,
    )
    return end - start


def mux_video_audio(clips: list[Path], audio: Path, out: Path) -> None:
    """Une clips de vídeo sin audio con una pista de audio ya mezclada."""
    lst = out.with_suffix(".txt")
    lst.write_text("".join(f"file '{c.resolve()}'\n" for c in clips))
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-i", str(audio),
         "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
         "-c:a", "aac", "-b:a", "192k", "-shortest", str(out)],
        check=True,
    )


def short_hook(final: Path, start: float, end: float, out: Path, hook: str, cta: str = "SUSCRÍBETE · UN DESASTRE REAL CADA DÍA") -> float:
    """Como short_from_video, con rótulo de gancho en los 3 primeros segundos y llamada a suscribirse al final."""
    import shorts_plan
    secs = end - start
    h, c = out.with_suffix(".hook.txt"), out.with_suffix(".cta.txt")
    h.write_text(shorts_plan.envolver(hook.upper()), encoding="utf-8")
    c.write_text(cta, encoding="utf-8")
    f = str(shorts_plan.FONT)
    dt = (f"drawtext=fontfile={f}:fontcolor=white:borderw=7:bordercolor=black:x=(w-text_w)/2:text_align=center")
    fc = (
        "[0:v]split[a][b];"
        "[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=40:6[bg];"
        "[b]scale=1080:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2[o];"
        f"[o]{dt}:textfile={h}:fontsize=84:line_spacing=12:y=230:enable='between(t,0,3.2)',"
        f"{dt}:textfile={c}:fontsize=58:y=1560:enable='gte(t,{max(secs - 3.0, 1):.2f})',format=yuv420p[v]"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{start:.2f}", "-t", f"{secs:.2f}", "-i", str(final),
         "-filter_complex", fc, "-map", "[v]", "-map", "0:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
         "-c:a", "aac", "-b:a", "160k", str(out)],
        check=True,
    )
    return secs
