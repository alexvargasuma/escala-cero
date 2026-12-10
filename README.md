# Escala Cero

Producción automática de vídeos para el canal [@EscalaCeroHistoria](https://www.youtube.com/@EscalaCeroHistoria), con herramientas gratuitas.

| Paso | Herramienta |
| --- | --- |
| Voz | Piper (voz sintética en español, código abierto) |
| Imágenes | FLUX.1 schnell en Cloudflare Workers AI (capa gratuita) |
| Montaje | FFmpeg: zoom y paneo sobre cada imagen, voz, música opcional |
| Miniaturas | 10 versiones, puntuadas con una heurística de contraste y color |
| Subida | YouTube Data API v3, vídeo privado o programado |

## Cómo se usa

1. Cada vídeo es una carpeta `videos/<id>/video.json` con escenas (narración + prompt de imagen), miniaturas, título y descripción.
2. En la pestaña **Actions**, elige **Producir vídeo**, pulsa **Run workflow** y escribe la carpeta. Con `upload` desmarcado solo produce y deja el MP4 y las miniaturas como archivo descargable.
3. Con `upload` marcado sube a YouTube. Con `publish_at` (UTC) lo programa; sin fecha queda privado.

## Secretos necesarios (Settings > Secrets and variables > Actions)

`CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, `GOOGLE_OAUTH_CLIENT_JSON` y `YOUTUBE_REFRESH_TOKEN` (se obtiene una vez con `auth/get_refresh_token.py`).

## Escenas sin repetir

`registry.json` guarda el prompt de cada escena ya usada. La producción se detiene si una escena repite otra del mismo vídeo o de uno anterior.

## Música

Deja un `.mp3` sin derechos de autor en `assets/music/` y se mezclará a bajo volumen. Sin él, el vídeo lleva solo voz.
