# Cola de vídeos largos: que no vuelva a vaciarse

**Qué pasó (23→26-dic-2026).** El último largo encolado fue tsunami-indico-2004 (mié 23). Nadie tenía el encargo de reponer la cola: los vídeos se añadían a mano, de uno en uno. Con la cola vacía, «Cola de producción» terminaba en verde sin producir nada, así que no saltó ningún aviso. Además, la voz gratuita de Gemini se gastaba a razón de una llamada por escena, y no daba para 4 vídeos por semana.

**Regla fija (cada día, tarea «Mejora continua»).** Leer `cola_largos` al principio de `datos/mejora.json` (lo escribe `cola.py vigilar`). Con `alerta: true` (menos de 4 largos por delante), lo primero del día es escribir y encolar los guiones que falten; va antes que los experimentos.

**Cómo encolar uno.**
1. Tema: radar de `datos/tendencias/` + lo que rinde (récord o superlativo con cifra). Comprobar que no está ya en `videos/`. Verificar los datos con fuentes.
2. Guion con Opus (`claude-opus-5-6`) según `docs/claridad.md`: 22-24 escenas, 25-45 palabras cada una, gancho en la primera frase. Pasar `python3 pipeline/claridad.py videos/<id>/video.json`.
3. `videos/<id>/video.json` (10 miniaturas, 4 `shorts`) y `shorts_extra.json`. Los Shorts numeran las escenas desde 1, sin solaparse. Ningún `prompt` repetido de otro vídeo (`registry.json`).
4. Entrada `pendiente` en `cola.json` y push a main. Las imágenes y la voz se generan solas; se produce y programa ≤4 días antes.

**Cuota de voz.** `voz_bloques.py` pide 3 escenas por llamada y corta el audio por el silencio entre escenas: unas 8 llamadas por vídeo en vez de 23. Si el corte no es seguro, esas escenas se generan una a una. `GEMINI_BLOQUES=0` lo desactiva. Nunca se usa otra voz.

**Paso fijo (29-dic): contrastar cifras.** Antes de encolar, contrastar cada cifra, fecha y nombre del guion, los títulos de Shorts y las miniaturas con al menos dos fuentes abiertas (Wikipedia + otra: museo, enciclopedia, USGS). Si difieren, rango o «según la fuente»; si no hay fuente, quitar la cifra. Prohibido en títulos: superlativos sin fuente y atribuir la cifra total de víctimas a un grupo (p. ej. «230.000 fueron a mirar»). Anotar las fuentes en docs/mejoras.md.

**Control de voz (29-dic).** Antes de montar, `voz_control.py` escucha cada escena. Si sobra algo (frase leída dos veces, instrucción de estilo en alto) lo recorta sin gastar cuota; si falta guion o la voz no es la de siempre, repite la escena, y si sigue mal el vídeo no se sube. Nació porque andes-1972 y ano-536 se subieron con esos fallos y la revisión de Gemini es solo informativa. Medir a mano: workflow «Control de voz».

**Rehacer un vídeo ya subido y aún sin publicar.** Workflow «Producir vídeo» con `upload`, `reemplaza` (id anterior), `publish_at` y `rehacer_shorts` (cambia los MP4 de los Shorts pendientes). Para cambiar la imagen de una escena no basta con otro `prompt` (la caché va por número de escena): añadir `"version": "b"`.

**Imágenes de época (31-dic).** En vídeos anteriores a 1900, escribir en cada `prompt` el siglo, la ropa y los edificios («sixth century», «hemp robes», «no minarets»). Sin eso, FLUX dibujó en el año 536 minaretes, barcos de vapor y un campesino con vaqueros.
