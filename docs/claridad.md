# Revisión de claridad de guiones (paso obligatorio antes de encolar)

Problema (21-dic): hay frases que no se entienden al oírlas una vez: saltos sin contexto, datos sin explicar, frases demasiado comprimidas.

## Reglas para el guionista (Opus, `claude-opus-5-6`)
1. **Una idea por frase, 8-18 palabras.** Máximo 24. Se escribe para el oído, no para leer.
2. **Cada escena se entiende sola.** No empieza con «Pero/Y/Entonces» sin sujeto; repite el sujeto («La ola…», «Tilly…»).
3. **Cada cifra lleva unidad y comparación** («30 metros: como un edificio de 10 pisos»). Máximo 3 cifras por escena.
4. **Todo término técnico se explica la primera vez** con palabras de calle (magnitud, placas, epicentro, remaches…).
5. **Cada nombre propio se presenta** («Tilly Smith, una niña británica de 10 años»). Máximo 2 nuevos por escena.
6. **Saltos de tiempo y lugar avisados**: «Dos horas después del terremoto, en Tailandia…», nunca solo «Dos horas después».
7. **Sin frases telegráficas seguidas** («Magnitud 9,1. Minuto a minuto.»): unirlas en una frase hablada.
8. **Causa y consecuencia a la vista** («…porque…», «por eso…»), sin dar por sabido el paso intermedio.
9. Se mantiene el gancho y el nº de escenas (los índices de Shorts y las capturas dependen de ellos).

## Comprobación automática
`python3 pipeline/claridad.py videos/<id>/video.json [--estricto]` avisa de frases largas, telegráficas, cifras sueltas, términos y nombres sin presentar. `run.py` lo ejecuta al producir (informativo; con `CLARIDAD_ESTRICTO=1` bloquea si hay errores). Es heurístico: tras reescribir, leer el guion en voz alta (o con el TTS) y comprobar que se entiende sin ver imágenes.

## Voz (naturalidad)
Ver `docs/voz-natural.md`.

## Animación (desde 29-dic-2026)
Todo largo nuevo se anima por código: al terminar el guion, añade `anima` a 14-17 escenas siguiendo `docs/animacion.md` y pasa `python pipeline/comprobar_anima.py videos/<id>/video.json` antes de encolar (personas de cerca, con imagen). Decisión de Alejandro.
