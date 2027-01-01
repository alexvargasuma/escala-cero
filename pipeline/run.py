#!/usr/bin/env python3
"""Produce un vídeo completo a partir de un video.json.

Uso: python pipeline/run.py videos/valdivia-1960/video.json [--upload] [--publish-at 2026-12-14T17:00:00Z]
"""
import argparse
import os
import json
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import assemble
import images
import thumbnails
import tts

ROOT = Path(__file__).resolve().parent.parent
REGISTRY = ROOT / "registry.json"
PAUSE = 0.55  # segundos de silencio al final de cada escena


def _solo_imagenes(meta, scenes, style, out) -> None:
    """Prepara con antelación las imágenes de un vídeo. Lo ya generado queda en disco (y en la caché del workflow)."""
    pendientes = []
    for i, s in enumerate(scenes, 1):
        if s.get("draw"):
            continue
        dst = out / f"scene_{i:02d}{s.get('version', '')}.jpg"
        if not dst.exists():
            pendientes.append((f"{s['prompt']}. {style}", dst, f"escena {i}"))
    (out / "thumbs").mkdir(parents=True, exist_ok=True)
    for i, c in enumerate(meta.get("thumbnails", []), 1):
        dst = out / "thumbs" / f"raw_{i:02d}.jpg"
        if not dst.exists():
            pendientes.append((f"{c['prompt']}. {style}", dst, f"miniatura {i}"))
    hechas = 0
    for prompt, dst, nombre in pendientes:
        try:
            images.generate(prompt, dst)
            hechas += 1
        except images.QuotaError:
            print(f"{meta['id']}: cuota agotada; generadas {hechas} de {len(pendientes)}, el resto mañana")
            return
    print(f"{meta['id']}: imágenes listas (generadas hoy {hechas}, ya en caché antes {len([s for s in scenes if not s.get("draw")]) + len(meta.get("thumbnails", [])) - len(pendientes)})")


def _anota(i, s, clip, clips, starts, chapters, srt, t, dur) -> None:
    clips.append(clip)
    starts.append(t)
    if s.get("chapter"):
        chapters.append(f"{assemble.fmt_ts(t)} {s['chapter']}")
    srt.append(f"{i}\n{assemble.srt_ts(t)} --> {assemble.srt_ts(t + dur - PAUSE)}\n{s['narration']}\n")


def main(force_classic: bool = False) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("video_json")
    ap.add_argument("--upload", action="store_true", help="sube a YouTube (si no, solo produce)")
    ap.add_argument("--publish-at", help="fecha ISO 8601 UTC para programar la publicación")
    ap.add_argument("--scenes", help="solo las escenas a-b, para demos (ej. 1-9)")
    ap.add_argument("--skip-thumbs", action="store_true", help="no generar miniaturas (demos)")
    ap.add_argument("--solo-imagenes", action="store_true",
                    help="solo genera (y cachea) las imágenes de escenas y miniaturas; se detiene sin error al agotarse la cuota")
    ap.add_argument("--solo-voz", action="store_true",
                    help="solo pregenera (y cachea) la voz de Gemini; se detiene sin error al agotarse la cuota")
    ap.add_argument("--solo-shorts", action="store_true",
                    help="reciclaje: rehace el vídeo desde la caché (sin cuota) y solo encola Shorts nuevos; no sube el largo ni miniaturas")
    ap.add_argument("--out", default=str(ROOT / "build"))
    args = ap.parse_args()

    meta = json.loads(Path(args.video_json).read_text(encoding="utf-8"))
    out = Path(args.out) / meta["id"]
    (out / "clips").mkdir(parents=True, exist_ok=True)
    scenes = meta["scenes"]
    if args.scenes:
        a0, b0 = (int(x) for x in args.scenes.split("-"))
        scenes = scenes[a0 - 1:b0]
    style = meta["style"]
    anim = {} if force_classic else meta.get("animation", {})  # {"parallax": true, "sound": true}; sin esto, producción clásica

    # 0. Claridad del guion (informativo; CLARIDAD_ESTRICTO=1 bloquea con errores)
    try:
        import claridad
        res = claridad.revisar(meta)
        for nivel, n, msg in res:
            if nivel != "idea":
                print(f"[claridad {nivel}] escena {n}: {msg}")
        if os.environ.get("CLARIDAD_ESTRICTO") == "1" and any(r[0] == "error" for r in res):
            sys.exit("El guion tiene frases ilegibles al oído (ver [claridad error]); reescribir según docs/claridad.md.")
    except ImportError:
        pass

    # 1. Escenas únicas: ni dentro del vídeo ni respecto a los vídeos anteriores.
    registry = json.loads(REGISTRY.read_text()) if REGISTRY.exists() else {}
    keys = [images.prompt_key(s["prompt"]) for s in scenes]
    if len(set(keys)) != len(keys):
        sys.exit("Hay escenas con el mismo prompt dentro del vídeo.")
    repeated = [i + 1 for i, k in enumerate(keys) if registry.get(k, {}).get("video") not in (None, meta["id"])]
    if repeated:
        sys.exit(f"Escenas repetidas de vídeos anteriores: {repeated}")

    if args.solo_imagenes:
        _solo_imagenes(meta, scenes, style, out)
        return

    if args.solo_voz:
        hechas, total = tts.pregenerate_gemini([s["narration"] for s in scenes], out)
        print(f"{meta['id']}: voz Gemini, generadas hoy {hechas}; escenas del vídeo {total}")
        return

    # 2. Voz (con respaldo automático entre motores)
    wavs, engine = tts.synth_all([s["narration"] for s in scenes], out)
    if not engine.startswith("Gemini") and os.environ.get("TTS_ALLOW_FALLBACK") != "1":
        sys.exit(f"Voz «{engine}» no permitida: solo Gemini Iapetus (regla de Alejandro).")
    durations = [tts.wav_duration(w) + PAUSE for w in wavs]
    print(f"voz lista con {engine}: {sum(durations) / 60:.1f} min")

    # 3. Imágenes y clips
    use_new = bool(anim.get("parallax") or anim.get("sound"))
    clips, t, chapters, srt, starts, events = [], 0.0, [], [], [], []
    for i, s in enumerate(scenes, 1):
        if use_new and anim.get("parallax") and s.get("anima"):  # escena animada por código (pipeline/piezas.py); si falla, imagen de siempre
            try:
                import piezas
                clip = out / "clips" / f"clip_{i:02d}.mp4"
                golpes = piezas.render(s, durations[i - 1], clip)
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{durations[i - 1] * 0.8:.2f}", "-i", str(clip), "-frames:v", "1",
                                str(out / "clips" / f"anim_{i:02d}.jpg")], check=False)  # respaldo para miniaturas
                events += [(t, "impact", 0.9 if i == 1 else 0.4)] + [(t + g, k, v) for g, k, v in golpes]
                _anota(i, s, clip, clips, starts, chapters, srt, t, durations[i - 1])
                t += durations[i - 1]
                print(f"escena {i}/{len(scenes)} lista (animada: {s['anima']['tipo']})")
                continue
            except Exception as e:  # noqa: BLE001
                print(f"AVISO: la escena animada {i} ha fallado ({e!r}); se usa la imagen")
        try:
            if s.get("draw"):  # ilustración dibujada por código: dato exacto y sin cuota
                import infografias
                img = infografias.DIBUJOS[s["draw"]](out / f"scene_{i:02d}{s.get('version', '')}.jpg")
            else:
                img = images.generate(f"{s['prompt']}. {style}", out / f"scene_{i:02d}{s.get('version', '')}.jpg")
        except images.QuotaError:
            fb = out / f"fallback_{i:02d}.jpg"
            if not fb.exists():
                raise
            print(f"AVISO: sin cuota de Cloudflare; escena {i} usa la imagen de la producción anterior")
            img = out / f"scene_{i:02d}{s.get('version', '')}.jpg"
            img.write_bytes(fb.read_bytes())
        clip = out / "clips" / f"clip_{i:02d}.mp4"
        if use_new:
            if anim.get("parallax"):
                import parallax
                depth = parallax.estimate_depth(img, out / f"depth_{i:02d}.npy")
                cuts = parallax.render_scene(i - 1, img, depth, durations[i - 1], clip,
                                             shake=s.get("shake", 0.0), captions=s.get("captions"))
                for c in cuts:  # golpe de sonido en cada corte; más fuerte en el gancho (primeros 20 s)
                    when = t + c
                    events.append((when, "impact", 0.9) if when < 20 else (when, "whoosh", 0.5))
                if i == 1:
                    events.append((0.0, "impact", 1.0))
            else:
                assemble.scene_clip(i - 1, img, wavs[i - 1], durations[i - 1], clip)
        else:
            assemble.scene_clip(i - 1, img, wavs[i - 1], durations[i - 1], clip)
        _anota(i, s, clip, clips, starts, chapters, srt, t, durations[i - 1])
        t += durations[i - 1]
        print(f"escena {i}/{len(scenes)} lista")

    # 4. Montaje final
    final = out / "video.mp4"
    if use_new:
        import sfx
        mixwav = out / "mezcla.wav"
        try:
            sfx.mix(wavs, durations, scenes, mixwav, mood=anim.get("music", "tension"), with_sound=bool(anim.get("sound")), events=events)
        except Exception as e:  # noqa: BLE001  (un fallo de efectos no debe tirar la versión animada)
            print(f"AVISO: los efectos de sonido han fallado ({e!r}); se monta solo con la voz")
            sfx.mix(wavs, durations, scenes, mixwav, with_sound=False)
        if anim.get("parallax"):
            assemble.mux_video_audio(clips, mixwav, final)
        else:
            # clips clásicos: se usa solo su vídeo y la mezcla completa como audio
            assemble.mux_video_audio(clips, mixwav, final)
    else:
        music_files = sorted((ROOT / "assets" / "music").glob("*.mp3")) if (ROOT / "assets" / "music").exists() else []
        assemble.concat(clips, final, music_files[0] if music_files else None)
    (out / "subtitulos.srt").write_text("\n".join(srt), encoding="utf-8")
    description = meta["description"].replace("{chapters}", "\n".join(chapters))
    (out / "descripcion.txt").write_text(description, encoding="utf-8")
    print(f"vídeo: {final} ({t / 60:.1f} min)")

    # 5. Shorts verticales con los mismos clips (voz e imágenes ya generadas). Todos van a la cola diaria de Shorts
    #    (pipeline/shorts_cola.py): la cuota de la API de YouTube (~6 subidas/día) no admite subirlos todos de golpe.
    import shorts_plan
    cola_dir = out / "cola_shorts"
    cola_dir.mkdir(parents=True, exist_ok=True)
    manuales = meta.get("shorts", [])
    extra_f = Path(args.video_json).with_name("shorts_extra.json")
    extras = json.loads(extra_f.read_text(encoding="utf-8")) if extra_f.exists() else []
    plan_shorts = ([] if args.solo_shorts else [(sh, True) for sh in manuales]) + [(sh, True) for sh in extras]
    if use_new:
        narr = [s["narration"] for s in scenes]
        auto = shorts_plan.plan(narr, durations, manuales + extras)
        plan_shorts += [(sh, False) for sh in auto]
    shorts = []
    for n, (sh, manual) in enumerate(plan_shorts, 1):
        a, b = sh["scenes"]  # la primera escena es la 1
        if not 1 <= a <= b <= len(meta["scenes"]):  # un Short mal numerado no tumba el vídeo
            print(f"AVISO: Short con escenas fuera de rango {sh['scenes']}; se omite: {sh['title']}")
            continue
        if args.scenes and b > len(scenes):
            continue
        path = cola_dir / f"{meta['id']}_{a:02d}-{b:02d}.mp4"  # id estable: no se duplica al repetir el reciclaje
        if use_new:
            secs = assemble.short_hook(final, starts[a - 1], starts[b - 1] + durations[b - 1], path,
                                       sh.get("gancho") or sh["title"].replace(" #Shorts", ""))
        else:
            secs = assemble.short_clip(clips[a - 1:b], path)
        if secs > 59:  # no bloquea el vídeo largo: se omite ese Short
            print(f"AVISO: el Short {n} dura {secs:.0f}s (>59 s); se omite.")
            path.unlink(missing_ok=True)
            continue
        shorts.append({"archivo": path.name, "titulo": sh["title"], "descripcion": sh["description"],
                       "scenes": sh["scenes"], "manual": manual, "segundos": round(secs)})
        print(f"short {n}: {path.name} ({secs:.0f}s) {'curado' if manual else 'auto'}: {sh['title']}")
    (cola_dir / "manifest.json").write_text(json.dumps({"video": meta["id"], "tags": meta.get("tags", []), "publish_at": args.publish_at, "voz": f"{tts.GEMINI_VOICE}", "shorts": shorts},
                                                       ensure_ascii=False, indent=1), encoding="utf-8")
    # 5b. Revisión Gemini de los Shorts curados (máx. 4 por vídeo para cuidar la cuota gratuita; informativa)
    if os.environ.get("GEMINI_API_KEY") and not os.environ.get("REVISION_OFF") and not args.solo_shorts:
        for sh in [x for x in shorts if x["manual"]][:4]:
            try:
                subprocess.run([sys.executable, str(ROOT / "pipeline" / "revision_gemini.py"), str(cola_dir / sh["archivo"]), "--registro",
                                str(ROOT / "datos" / "revisiones.json"), "--nombre", Path(sh["archivo"]).stem], timeout=900, check=False)
            except Exception as e:  # noqa: BLE001
                print(f"AVISO: revisión de Short omitida: {e!r}")
            time.sleep(10)

    if args.solo_shorts:
        print(f"reciclaje: {len(shorts)} Shorts nuevos listos para la cola")
        return

    # 6. Miniaturas
    thumb = None if args.skip_thumbs else thumbnails.build(meta["thumbnails"], style, out / "thumbs", fallback=[out / f"scene_{n:02d}.jpg" for n in meta.get("thumbnail_fallback_scenes", [])] + sorted((out / "clips").glob("anim_*.jpg")))

    # 6b. Revisión con Gemini (informativa: un fallo, un 503 o falta de cuota NUNCA impide publicar; no usa la cuota de voz)
    if os.environ.get("GEMINI_API_KEY") and not os.environ.get("REVISION_OFF"):
        try:
            subprocess.run([sys.executable, str(ROOT / "pipeline" / "revision_gemini.py"), str(final), "--guion", args.video_json,
                            "--salida", str(out / "revision.json"), "--registro", str(ROOT / "datos" / "revisiones.json"), "--nombre", meta["id"]],
                           timeout=1500, check=False)
        except Exception as e:  # noqa: BLE001
            print(f"AVISO: revisión Gemini omitida: {e!r}")

    # 7. Subida
    if args.upload:
        import upload
        vid = upload.upload_video(final, {**meta, "description": description}, args.publish_at)
        print(f"subido: https://youtu.be/{vid}")
        try:
            upload.set_thumbnail(vid, thumb)
        except Exception as e:  # p. ej. canal sin verificar por teléfono
            print(f"AVISO: no se pudo poner la miniatura: {e}")
        reemplaza = os.environ.get("REEMPLAZA", "").strip()
        if reemplaza:  # rehacer solo el vídeo largo: los Shorts ya subidos no cambian, no se duplican
            upload.delete_video(reemplaza)
            print(f"vídeo anterior {reemplaza} borrado; lo sustituye {vid}")
        (out / "largo_id.txt").write_text(vid)
        if reemplaza and os.environ.get("REHACER_SHORTS") != "true":
            (cola_dir / "manifest.json").unlink(missing_ok=True)  # rehacer solo el largo: no se vuelven a encolar Shorts
        for k in keys:
            registry[k] = {"video": meta["id"]}
        REGISTRY.write_text(json.dumps(registry, indent=1))
    else:
        print("Modo prueba: no se ha subido nada a YouTube.")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001
        # Red de seguridad: si la versión animada falla, se repite con la clásica para no perder la subida.
        import traceback
        animated = bool(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")).get("animation"))
        if not animated or "--solo-shorts" in sys.argv:
            raise
        traceback.print_exc()
        if "motor de voz" in str(e):  # fallo de voz (cuota): se reintenta igual, sin perder la animación
            print("AVISO: ha fallado la voz; se reintenta una vez con la misma versión animada.")
            time.sleep(60)
            main()
        else:
            print(f"AVISO: la versión animada ha fallado ({e!r}). Se repite con la versión clásica.")
            main(force_classic=True)
