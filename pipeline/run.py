#!/usr/bin/env python3
"""Produce un vídeo completo a partir de un video.json.

Uso: python pipeline/run.py videos/valdivia-1960/video.json [--upload] [--publish-at 2026-12-14T17:00:00Z]
"""
import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import assemble
import images
import thumbnails
import tts

ROOT = Path(__file__).resolve().parent.parent
REGISTRY = ROOT / "registry.json"
PAUSE = 0.55  # segundos de silencio al final de cada escena


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("video_json")
    ap.add_argument("--upload", action="store_true", help="sube a YouTube (si no, solo produce)")
    ap.add_argument("--publish-at", help="fecha ISO 8601 UTC para programar la publicación")
    ap.add_argument("--out", default=str(ROOT / "build"))
    args = ap.parse_args()

    meta = json.loads(Path(args.video_json).read_text(encoding="utf-8"))
    out = Path(args.out) / meta["id"]
    (out / "clips").mkdir(parents=True, exist_ok=True)
    scenes = meta["scenes"]
    style = meta["style"]

    # 1. Escenas únicas: ni dentro del vídeo ni respecto a los vídeos anteriores.
    registry = json.loads(REGISTRY.read_text()) if REGISTRY.exists() else {}
    keys = [images.prompt_key(s["prompt"]) for s in scenes]
    if len(set(keys)) != len(keys):
        sys.exit("Hay escenas con el mismo prompt dentro del vídeo.")
    repeated = [i + 1 for i, k in enumerate(keys) if registry.get(k, {}).get("video") not in (None, meta["id"])]
    if repeated:
        sys.exit(f"Escenas repetidas de vídeos anteriores: {repeated}")

    # 2. Voz
    voice = meta.get("voice", tts.DEFAULT_VOICE)
    voices_dir = ROOT / ".voices"
    tts.ensure_voice(voice, voices_dir)
    durations = []
    for i, s in enumerate(scenes, 1):
        wav = out / f"voice_{i:02d}.wav"
        durations.append(tts.synth(s["narration"], wav, voice, voices_dir) + PAUSE)
        print(f"voz {i}/{len(scenes)}: {durations[-1]:.1f}s")

    # 3. Imágenes y clips
    clips, t, chapters, srt = [], 0.0, [], []
    for i, s in enumerate(scenes, 1):
        img = images.generate(f"{s['prompt']}. {style}", out / f"scene_{i:02d}.jpg")
        clip = out / "clips" / f"clip_{i:02d}.mp4"
        assemble.scene_clip(i - 1, img, out / f"voice_{i:02d}.wav", durations[i - 1], clip)
        clips.append(clip)
        if s.get("chapter"):
            chapters.append(f"{assemble.fmt_ts(t)} {s['chapter']}")
        srt.append(f"{i}\n{assemble.srt_ts(t)} --> {assemble.srt_ts(t + durations[i - 1] - PAUSE)}\n{s['narration']}\n")
        t += durations[i - 1]
        print(f"escena {i}/{len(scenes)} lista")

    # 4. Montaje final
    music_files = sorted((ROOT / "assets" / "music").glob("*.mp3")) if (ROOT / "assets" / "music").exists() else []
    final = out / "video.mp4"
    assemble.concat(clips, final, music_files[0] if music_files else None)
    (out / "subtitulos.srt").write_text("\n".join(srt), encoding="utf-8")
    description = meta["description"].replace("{chapters}", "\n".join(chapters))
    (out / "descripcion.txt").write_text(description, encoding="utf-8")
    print(f"vídeo: {final} ({t / 60:.1f} min)")

    # 5. Shorts verticales con los mismos clips (voz e imágenes ya generadas)
    shorts = []
    for n, sh in enumerate(meta.get("shorts", []), 1):
        a, b = sh["scenes"]
        path = out / f"short_{n}.mp4"
        secs = assemble.short_clip(clips[a - 1:b], path)
        if secs > 59:
            sys.exit(f"El Short {n} dura {secs:.0f}s: debe durar menos de 60s.")
        shorts.append((sh, path))
        print(f"short {n}: {path.name} ({secs:.0f}s)")

    # 6. Miniaturas
    thumb = thumbnails.build(meta["thumbnails"], style, out / "thumbs")

    # 7. Subida
    if args.upload:
        import upload
        vid = upload.upload_video(final, {**meta, "description": description}, args.publish_at)
        print(f"subido: https://youtu.be/{vid}")
        try:
            upload.set_thumbnail(vid, thumb)
        except Exception as e:  # p. ej. canal sin verificar por teléfono
            print(f"AVISO: no se pudo poner la miniatura: {e}")
        for n, (sh, path) in enumerate(shorts, 1):
            when = None
            if args.publish_at:
                base = datetime.strptime(args.publish_at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
                when = (base + timedelta(hours=sh.get("publish_offset_hours", 24))).strftime("%Y-%m-%dT%H:%M:%SZ")
            desc = f"{sh['description']}\n\nVídeo completo: https://youtu.be/{vid}\nNarración e ilustraciones generadas con inteligencia artificial."
            sid = upload.upload_video(path, {**meta, "title": sh["title"], "description": desc}, when)
            print(f"short {n} subido: https://youtu.be/{sid} (publicación: {when or 'privado'})")
        for k in keys:
            registry[k] = {"video": meta["id"]}
        REGISTRY.write_text(json.dumps(registry, indent=1))
    else:
        print("Modo prueba: no se ha subido nada a YouTube.")


if __name__ == "__main__":
    main()
