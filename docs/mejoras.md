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

## 2026-12-17
Datos (16-dic 18:10Z): Shorts 620 vistas de media (3hRGztx58Rw bomba 1165 en 21 h = 55/h; oiX Tenerife combustible 49,8/h en 11 h; Lituya 524 m 35/h; «748 giro» 19,6/h; «copilotos» 1 vista en 3 h; «padre e hijo» 16 en 6 h). Largos: media 8; Valdivia 16 vistas (0,13/h, 19 % visto), Lituya largo 0 vistas en 49 h, Tenerife largo 0 en 1 h. Retención: sin alerta del segundo 3 en los dos Shorts con datos (Short Valdivia 21 % final; «Por qué…» 5,7 % final). Radar 17-dic: solo Nat Geo en Español; «Megatsunami: el colapso que podría golpear EE.UU.» 1,38 M (tsunami/catástrofe sigue rindiendo).
**Evaluación exp. 3 (gancho del Short como título del largo Valdivia):** 0,13 vistas/h frente a 0,15 antes: sin efecto. **Exp. 4 (Lituya largo):** 0 vistas en 49 h: sin efecto. Conclusión: el título del largo no mueve nada porque el largo no recibe impresiones; el tráfico llega por Shorts. Se dejan los títulos como están (ya son los ganchos); no se tocan más títulos de largos hasta tener suscriptores.
**Patrón confirmado:** gancho de cifra/cosa concreta y dramática («bomba, cinco aviones», «524 metros») rinde 50/h; ganchos abstractos o moralejas («Por qué hoy los copilotos…», «¿Y si…?») rinden <1/h.
**Experimento 5 (lanzado, cambio de cola):** reordenado `shorts_cola.json` para que los 4 cupos diarios salgan primero con los ganchos de hora/cifra concreta de Armero (12-17 «21:09 a 23:30», 07-11 «La radio… 8 horas», 01-03 «Faltan 8 horas», 19-21) y las piezas abstractas («¿Y si…?» de Armero y de Lituya) al final. Hipótesis: media de vistas/h de los 4 primeros Armero > 25/h (mediana actual de Shorts ~20/h). Medir 18-19 dic. Si las abstractas se confirman <1/h, retirarlas de `shorts_extra.json` en vídeos nuevos (regla: todo Short abre con cifra o hecho concreto).
**Próximo (18-dic):** A/B de título en «copilotos» (Z6KSwUgrgZw) y «padre e hijo» (hLfKNn0UmOY) tras 48 h, con cifra concreta.

## 2026-12-18
Datos (17-dic 14:30Z): media Shorts 682 vistas, largos 8,5. Top: Lituya «524 metros» 62/h, bosque de Alaska 49/h, «copilotos» 39/h, Tenerife combustible 32/h, bomba 29/h. Peor: «padre e hijo» 1,7/h, Sunmore 0,7/h, largos 0-0,4/h (Tenerife largo 9 vistas en 22 h, Lituya largo 0 en 70 h). Cifra/hecho concreto sigue ganando.
**Evaluación exp. 5 (cola reordenada):** aún sin datos suficientes de los Shorts de Armero; evaluar con las métricas del 19-dic.
**Experimento 6 (lanzado, A/B de título en Shorts):** «copilotos» Z6KSwUgrgZw → «583 muertos en Tenerife porque nadie se atrevió a contradecir al capitán»; «padre e hijo» hLfKNn0UmOY → «Un niño de 7 años sobrevivió a la ola más alta de la historia». Hipótesis: cifra/sujeto concreto sube las vistas/h. Medir 19-dic.

## 2026-12-19
Datos (18-dic 14:10Z): media Shorts 726 vistas, largos 9,7; 11 suscriptores, 8.853 vistas de Shorts en total (meta S1: 25 subs, 500 de media). Top vistas/h acumuladas: Lituya «Tres barcos…7,8» 38/h, «524 metros» 29/h, bosque de Alaska 22/h, Tenerife 583 muertos 19,6/h. Peores: «padre e hijo» 1,2/h; largos 0,01-0,2/h (Lituya largo 1 vista en 93 h). Radar 19-dic: «Un terremoto en Chile mató gente en Japón» (Short, 12 k), «Los 16 terremotos más destructivos» 2 M, «Megatsunami» 1,4 M: tsunami/terremoto con cifra sigue mandando.
**Evaluación exp. 5 (cola reordenada, cifra primero):** Armero 21:09-23:30 y 07-11 aún con <10 h de vida (~10/h), sin veredicto; revisar el 20-dic.
**Evaluación exp. 6 (A/B título en Shorts viejos):** «583 muertos…» 923→926 vistas en 4 h (+3), «niño de 7 años» 61 vistas a 50 h (1,2/h, igual que antes). Conclusión: cambiar el título de un Short de más de 2 días no lo revive; los Shorts viven sus primeras 24-48 h. No repetir A/B en Shorts viejos; el título se decide ANTES de subir.
**Patrón de horario (nuevo análisis, confundido con el tema):** hueco 12:30 Madrid (11:30Z) es el peor (giro 9,5/h, Sunmore 10/h, Armero 01-03 pendiente); 08:30, 20:00 y 22:00 rinden 18-38/h.
**Experimento 7 (lanzado, horario + títulos de cola):** (a) `HUECOS` pasa de 08:30/12:30/16:00/20:00/22:00 a 08:30/16:00/20:00/22:00/23:30 (se elimina mediodía, se prueba noche tardía 23:30 Madrid). Hipótesis: 23:30 ≥ 15/h y mediodía deja de arrastrar la media. (b) Cola de Melaza/Krakatoa reordenada con cifra primero («12.000 toneladas», «8 metros», «4.800 km», «46 metros») y las abstractas al final; el Short de gancho «Tú estás en Boston…» se retitula «Una ola de melaza de 8 metros mató a 21 personas en Boston». Medir 21-22 dic: vistas/h de Melaza vs Armero/Lituya.

## 2026-12-20
Datos (19-dic 13:27Z, mejora.json): media Shorts 670 vistas, largos 9,7; 13 subs, 9.905 vistas de Shorts. Mejor Short nuevo: «21:09 a 23:30: así desapareció Armero» 34/h en 16 h (hora exacta + cifra), por encima de la mediana (~13/h) → confirma el patrón (exp. 5 y 7a). Peor: largos 0,01-0,13/h (sin impresiones) y Shorts con ganchos abstractos. Retención: sin alerta S3 (todo «sin datos suficientes»). Radar 20-dic: «Los 16 terremotos más destructivos» 2 M, «Costliest Natural Disaster: tsunami Japón 2011» 2 M, «Megatsunami» 1,4 M, tsunami 2004 «The Sea Pulled Back, Then It Came for 14 Countries» 744 k, Short Chile→Japón 34,6 k.
**Evaluación exp. 5 (Armero cifra primero):** parcial, positivo (34/h vs 5/h de «Al amanecer…» y 9/h de «9 segundos»); cerrar con datos del 21-dic. **Exp. 7 (23:30 y Melaza):** Melaza sale desde el 21-dic; sin datos aún.
**Experimento 8 (lanzado, cola nueva con tema del radar):** nuevo vídeo `tsunami-indico-2004` (23 escenas, gancho «El mar se retiró y la gente fue a mirar. Minutos después… 230.000 personas en 14 países»), 4 Shorts curados + 4 extra, todos con cifra o hecho concreto en el título («30 metros», «niña de 10 años», «tren con 1.500 personas», «230.000 muertos»). En cola para el mié 23-dic 18:00 (hueco libre). Hipótesis: el tsunami con cifra es el tema con más demanda en el radar (varios vídeos >0,7 M) y sus Shorts superarán los 20/h de mediana. Medir 25-26 dic: vistas/h de sus Shorts vs Melaza/Krakatoa.

## 2026-12-21
Datos (20-dic 13:36Z, mejora.json): media Shorts 586 vistas (baja por Shorts nuevos aún jóvenes), largos 7,5; mejores vistas/h: «¿Y si la próxima vez hay alguien dentro?» 52/h (6 h), «Al amanecer, Armero…» 34/h, «21:09 a 23:30» 19/h; los largos siguen en 0,01-0,1/h. Retención S3: sin alerta. Radar 21-dic: tsunami 2011 (2 M), Lituya inglés (1,3 M), tsunami 2004 (1 M), Short Júpiter 2,8 M; nada nuevo en el nicho.
**Cuello de botella detectado:** la cola de Shorts solo tenía 5 pendientes (Melaza, todos desde el 21-dic 19:00Z) y ningún vídeo largo hasta el 23-dic; tras Melaza no habría Short diario. Además «Cola de producción» del 21-dic 06:11Z falló en tsunami-indico-2004 por cuota 429 de Gemini TTS: NO se usa otra voz; se reintenta en la siguiente ejecución (la voz se pregenera con imágenes.yml).
**Experimento 9 (lanzado, reciclaje masivo sin cuota):** `shorts_extra.json` nuevo para Krakatoa y Armero (4 Shorts cada uno, tramos de escenas sin solapar con los curados) con ganchos de cifra/hecho concreto («3 explosiones en 5 horas», «Sebesi 3.000 habitantes, ninguno», «ola de lodo de 30 metros», «60 horas atrapada»). Se lanza «Reciclar Shorts» (cuota de voz = 0). Hipótesis: 8 Shorts más de temas ya probados (Armero 34/h) mantienen ≥1 Short/día hasta el 23-dic y alguno supera 20/h. Medir 23-24 dic por vistas/h vs mediana (~13/h).
**Pendiente de evaluar:** exp. 7 (23:30 y Melaza) y exp. 5, con datos del 22-dic.
