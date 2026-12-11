# Auditoría de la API de YouTube: respuestas listas para pegar

Formulario: https://support.google.com/youtube/contact/yt_api_form
("YouTube API Services – Audit and Quota Extension Form"). Hay que enviarlo desde la cuenta propietaria del proyecto de Google Cloud.

## Antes de enviar (2 minutos)
1. Comprueba que las páginas están publicadas (GitHub Pages tarda ~1 min tras el push):
   - https://alexvargasuma.github.io/escala-cero/ , `/privacy.html` , `/terms.html`
2. En Google Cloud Console > APIs y servicios > **Pantalla de consentimiento de OAuth**: pon como "Página principal", "Política de privacidad" y "Condiciones" las tres URL anteriores y añade `alexvargasuma.github.io` como dominio autorizado. Estado: "En producción".
3. Ten a mano el **número de proyecto** (Console > Inicio > Información del proyecto) y el **ID de cliente OAuth** (Credenciales).
4. Si Google exige verificación de scopes sensibles/restringidos, usa el vídeo de demo descrito más abajo.

## Respuestas del formulario (inglés, tal cual)

**Type of request:** Compliance audit / API Services audit (the project's unaudited uploads are restricted to private).

**API project number / Client ID:** <tu número de proyecto> / <tu ID de cliente OAuth>

**YouTube channel:** https://www.youtube.com/@EscalaCeroHistoria

**Contact email:** <tu Gmail>

**Application name:** Escala Cero

**Application website / privacy policy / terms:**
- https://alexvargasuma.github.io/escala-cero/
- https://alexvargasuma.github.io/escala-cero/privacy.html
- https://alexvargasuma.github.io/escala-cero/terms.html

**Source code (open, for review):** https://github.com/alexvargasuma/escala-cero

**Describe your application and how it uses YouTube API Services:**
> Escala Cero is a private automation tool used by a single creator (the owner of the channel @EscalaCeroHistoria) to publish and analyse their own videos. The channel publishes animated documentaries about disasters and real history. The tool is not offered to third parties and has no other users. It runs as scheduled GitHub Actions workflows with a refresh token authorised once by the channel owner. It does five things: (1) uploads the owner's rendered videos and Shorts with title, description, tags and a scheduled publish time (videos.insert); (2) sets the custom thumbnail of those videos (thumbnails.set); (3) checks the processing and privacy status of the owner's own uploads (videos.list); (4) reads audience-retention analytics of the owner's own videos (YouTube Analytics API, read-only) to improve scripts; (5) once a day reads public data (search.list, channels.list, playlistItems.list, videos.list: titles, view counts, duration) to spot topic trends in the niche. We do not download or store video content from other creators, do not collect viewer personal data, do not display YouTube data to other users and do not use YouTube data for advertising.

**Scopes requested and justification:**
> - `https://www.googleapis.com/auth/youtube.upload`: upload the owner's videos.
> - `https://www.googleapis.com/auth/youtube`: update metadata, scheduling and thumbnail of the owner's own videos after upload.
> - `https://www.googleapis.com/auth/yt-analytics.readonly`: read retention curves of the owner's own videos. Read-only.
> All scopes are used only on the channel owner's own account.

**Quota:** Default 10,000 units/day. Our planned usage is about 4 uploads per week plus ~10 Shorts/status checks and one daily trend scan (~600 units), so the default quota is enough; we are requesting the compliance audit, not a quota increase.

**How is user data stored, shared and deleted?**
> The only credential is the OAuth refresh token, stored as an encrypted GitHub Actions secret in the owner's private repository settings. Public trend data is kept in the repository for at most 90 days. Retention statistics are kept only while the video is published. Nothing is sold or shared with third parties. The owner can revoke access at any time at https://myaccount.google.com/permissions; deletion on request is described in the privacy policy.

**Do you comply with the YouTube API Services Terms of Service and Developer Policies, and the Google API Services User Data Policy (Limited Use)?** Yes. The privacy policy contains the Limited Use statement and links to the YouTube Terms of Service and Google Privacy Policy.

**Is the tool used by other people / does it have other users?** No. Single-owner, internal use.

## Vídeo de demostración (si lo piden)
Grabación de pantalla de 2-3 minutos, sin hace falta voz:
1. Pantalla de consentimiento OAuth con los tres scopes (ejecutar `auth/get_refresh_token.py` o enseñar la pantalla de permisos de la cuenta).
2. Actions > "Producir vídeo" > Run workflow con `upload` marcado.
3. YouTube Studio mostrando el vídeo subido y programado, con su miniatura.
4. Actions > "Radar de tendencias" y el JSON generado en `datos/tendencias/`.
5. Enseñar la política de privacidad publicada.

## Plazos y qué esperar
- Google responde por correo; suele tardar de 1 a 6 semanas y puede pedir más información: contesta en el mismo hilo.
- Mientras tanto los vídeos subidos por API pueden quedar en privado. Plan B temporal: subir/publicar a mano desde Studio (el vídeo ya procesado se cambia a público o programado en 10 segundos) o programar desde Studio.
- Esta tarde (11 dic, 18:00) se publica Valdivia: si queda en privado, confirma que la restricción está activa.
