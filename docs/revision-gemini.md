# Revisión automática con Gemini (22-dic)

`pipeline/revision_gemini.py` manda el vídeo final (360p, audio íntegro) a Gemini, que lo **ve y lo oye** y devuelve: transcripción literal, nota 0-10 y problemas con minuto, gravedad, confianza y arreglo propuesto (palabras ininteligibles, voz robótica, música sobre la voz, imágenes que no cuadran, frases confusas).

- **Se ejecuta solo** en `run.py` justo antes de subir (paso 6b) y guarda `build/<id>/revision.json` (va en el artefacto de «Producir vídeo»).
- **Informativa, nunca bloquea**: 503, falta de cuota o error ⇒ aviso y sigue la subida. `REVISION_OFF=1` la desactiva.
- **No gasta la cuota de voz**: la cuota es por modelo; la voz usa `gemini-3.8-flash-tts`, la revisión `gemini-3.8-flash` → `gemini-3.5-flash` → `gemini-3.5-flash-lite` (`GEMINI_REVIEW_MODELS`). 3 reintentos por modelo si está saturado.
- **Fidelidad al guion** (`fidelidad_guion`): compara la transcripción de Gemini con el guion, ignorando cifras. Medida objetiva de «se entiende lo que dice el guion». Con `coincide` bajo ⇒ palabras mal dichas.
- Prueba a mano sobre un vídeo ya publicado: workflow «Revisar vídeo con Gemini» (URL pública de YouTube).
- Límite honesto: Gemini no sustituye al oído de Alejandro. En la primera prueba (Valdivia, voz Álvaro) acertó en lo visual (rótulos deformados «NACCA TECTIC LATE», «CHILLE»: el prompt FLUX pedía esos diagramas) y en que la voz es sintética; el modelo `flash-lite` daba 10/10 sin ver nada, así que no se usa primero.
