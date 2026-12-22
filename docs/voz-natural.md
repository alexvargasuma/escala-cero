# Voz más natural (Gemini 3.8 Flash TTS, Iapetus)
Cambios 21-dic (petición de Alejandro: «la voz suena robot y es difícil de escuchar»):
- `pipeline/pronunciacion.py` (+ `.json`): el TTS recibe cifras, horas y años escritos como se dicen («9,1» → «nueve coma uno», «07:58» → «las siete cincuenta y ocho») y nombres con respelling (Maikhao → Maicao). Añadir ahí cada nombre que se lea mal. Subtítulos y guion no cambian.
- `tts._gemini_fit`: antes borraba todas las pausas >0,45 s y aceleraba hasta 1,6x (voz corrida). Ahora comprime las pausas largas a 0,35 s (conserva las naturales) y acelera máx. 1,12x.
- Guiones con frases cortas y habladas (docs/claridad.md).
- Prefijo de estilo en el prompt: medido el 21-dic. Con «Narra como un buen documental… Texto:» una escena de 42 palabras tarda 26,3 s en bruto frente a 17,2 s sin estilo (+53 %, ~96 ppm). Con el prefijo corto «Con tensión contenida:» + tempo máx. 1,25x la duración es igual que sin estilo (22-dic): ACTIVO por defecto en producción (GEMINI_TTS_STYLE vacío para quitarlo). El estilo largo alarga +12 % incluso acelerado.
- Muestra: workflow «Voz natural (muestra antes/después)» → demo/voz-natural/.
- Pendiente: generación por bloques (varias escenas por llamada) exige cortar el audio por escena sin poder escucharlo; no hecho.
