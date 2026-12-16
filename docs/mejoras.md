# Registro de mejora continua

Cada día: un experimento nuevo, evaluación de los anteriores. Datos en `datos/metricas.json`, `datos/mejora.json`, `datos/ab.json`.

## Regla fija: prioridad de la cuota de voz (aprobada por Alejandro, 15-dic)
La cuota diaria gratuita de Gemini TTS (voz Iapetus) se reserva primero para los **vídeos largos programados** y sus Shorts derivados. Los **Shorts sueltos** sobre temas en tendencia se mantienen, pero solo se producen con la cuota sobrante (`python pipeline/cola.py sueltos` devuelve la lista autorizada: vacía mientras haya un largo pendiente en los próximos 8 días) y nunca deben retrasar un estreno. Se registran en `shorts_sueltos` de `cola.json`. La tarea «Mejora continua del canal» debe respetarlo al proponer o producir Shorts nuevos.

## 2026-12-15
Datos (a 14-dic 18:25Z): Shorts 413 y 191 vistas (~8/h); largos 16 vistas Valdivia (0,22/h, 31 % visto) y 1 Lituya (1 h). Sin suscriptores. Cola de producción falla desde el 15-dic 02:36Z por cuota diaria de Gemini TTS (429); Tenerife (16-dic) sigue sin producir.

Radar 15-dic: «Los 16 TERREMOTOS más DESTRUCTIVOS de la HISTORIA» 2,0 M; «La Ola de 524 Metros…» (Global Archive) 480 k; Shorts de MapLore con fórmula «Why X HAD to…? #history #animation #didyouknow» hasta 1,6 M.

**Experimento 1 (A/B título largo Valdivia KVi_ElfQS5A):** A «El día que la Tierra tembló 8 minutos: el terremoto más fuerte de la historia» → B con cifra y curiosidad («9,5…»). Hipótesis: cifra concreta + gancho de curiosidad sube vistas/hora sobre 0,22. Medir 16-dic y 17-dic.
**Experimento 2 (título Short sRLh1ADjyco):** fórmula «Por qué…» + hashtags #history #animation #didyouknow (patrón MapLore). Hipótesis: supera las ~7,5 vistas/h previas.
**Pendiente:** Shorts de Lituya salen 15-dic 12:00Z y 16-dic 12:00Z (prueba de horario mediodía vs 17:00Z; comparar vistas/hora en 24 h).

## Sprint de 30 días (15-dic → 14-ene): ver docs/sprint-30-dias.md
Regla fija desde el 15-dic: cada día, tras «Métricas del canal», leer `datos/sprint_estado.json` (lo genera `pipeline/sprint.py`) y comparar con `datos/sprint.json`. Los Shorts ya no se suben en línea con el largo: van a `datos/shorts_cola.json` y `shorts.yml` sube hasta 4 al día. Para más Shorts: añadir `videos/<id>/shorts_extra.json` (escenas + gancho + título) y lanzar «Reciclar Shorts de un vídeo largo». No gastar nunca cuota de voz en esto.

## 2026-12-16
Datos (03:02Z): Shorts 3hRGztx58Rw (bomba/Tenerife) 1057 vistas en 6 h (175/h, programado 22:00 Madrid); Lituya L1IVXmVmnpQ 1038 en 15 h (69/h, mediodía); Valdivia Short 416 (5/h) y Short «Por qué…» 382 (6,6/h, 25 % visto). Largos: Valdivia 16 vistas, Lituya 1 vista en 34 h. 3 suscriptores. Media por voz: Iapetus 1.048 vs Álvaro 399 (muestra de 2 y 2; también cambia el tema).
**Evaluación exp. 1 (cifra 9,5 en título largo Valdivia):** 0,15 vistas/h frente a 0,22: no mejora, se revierte.
**Evaluación exp. 2 (fórmula «Por qué…» + hashtags en Short Valdivia):** 6,6 vistas/h frente a ~7,5: no mejora; se descarta la fórmula MapLore con hashtags largos.
**Lectura:** los Shorts con gancho de cifra/drama (bomba, 524 m) y publicados a mediodía o por la noche rinden 10-30 veces más que los de las 17:00Z; los largos no reciben impresiones.
**Experimento 3 y 4 (lanzados, workflow A/B):** título de los dos largos = gancho exacto del Short que funcionó (Valdivia «duró 8 minutos»; Lituya «El agua subió 524 metros y había tres barcos dentro»). Medir 17-dic: vistas/h frente a 0,15 y 0,03.
**Cola:** 7 Shorts pendientes (Armero, Lituya) y el límite es la cuota API (4/día), no la voz. Prioridad pedida: slots 12:30 y 22:00 Madrid primero (mejores vistas/h) y temas de aviación/cifra dramática; pendiente de ampliar cuota API.
