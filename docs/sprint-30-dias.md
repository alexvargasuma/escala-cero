# Sprint de 30 días: Shorts (15-dic-2026 → 14-ene-2027)

**Meta:** acercarse a la monetización de YouTube. Requisitos (a verificar en Studio > Monetización): 1.000 suscriptores + 4.000 h públicas en 12 meses **o** 10 M de vistas de Shorts en 90 días; escalón intermedio: 500 suscriptores + 3 M de vistas de Shorts en 90 días.
**Sin atajos:** nada de comprar vistas o suscriptores, ni de técnicas que incumplan las normas de YouTube.

## Cuentas claras
10 M de vistas en 90 días son ~110.000 al día. Con 4 Shorts diarios (≈360 en 90 días) hace falta una media de ~28.000 por Short. Hoy: 302. Solo se llega con varios Shorts virales, así que la estrategia es **más tiros a portería, cada uno con mejor gancho, y duplicar lo que funcione**. Las metas semanales de `datos/sprint.json` son la rampa; `pipeline/sprint.py` las mide a diario.

## Qué cambia (aplicado)
1. **Más Shorts sin gastar voz.** Cada vídeo largo se corta en 7-9 Shorts con el audio ya generado (cuota de voz = 0): 4 curados + `videos/<id>/shorts_extra.json` + ventanas automáticas (`pipeline/shorts_plan.py`). Los Shorts son tramos distintos y sin solaparse (evita contenido repetido).
2. **Gancho en el primer segundo:** rótulo grande (Oswald) con la mejor frase del tramo (puntuada con `hookscore_es`) durante los 3 primeros segundos.
3. **Llamada a suscribirse** en los últimos 3 s del vídeo y en la descripción («un desastre real cada día»).
4. **Cola diaria de Shorts** (`shorts.yml`, 19:30 UTC): hasta 4 subidas al día (la API da ~10.000 unidades, una subida cuesta 1.600; el resto es para el largo). Cada Short se programa en el siguiente hueco libre: 08:30, 12:30, 16:00, 20:00 y 22:00 Madrid (los largos siguen a las 18:00 lun/mié/vie/sáb). Hay que pedir la ampliación de cuota (docs/auditoria-api-youtube.md) para subir de 4 a ~10 al día.
5. **Reciclaje** (`reciclar.yml`): rehace vídeos ya publicados solo desde las cachés (`GEMINI_SOLO_CACHE=1`: no llama a Gemini ni a Cloudflare) y encola Shorts nuevos. La prioridad de voz de los largos no se toca.
6. **Títulos y hashtags:** fórmula «Por qué…/¿…?» + cifra concreta + `#Shorts`; descripción con `#Shorts #historia #desastres #documental` y enlace al largo.
7. **Temas:** el radar diario (≥10× la media del nicho) decide qué Shorts sueltos entran con la cuota de voz sobrante; los listicles tipo «Los 16 terremotos más destructivos» y la fórmula «Why X HAD to…» de MapLore son prioridad.

## Metas por semana
| Semana | Shorts publicados | Vistas Shorts/semana | Media por Short | Suscriptores (acum.) |
| --- | --- | --- | --- | --- |
| 1 (hasta 21-dic) | 14 | 15.000 | 500 | 25 |
| 2 (hasta 28-dic) | 28 | 60.000 | 1.500 | 100 |
| 3 (hasta 4-ene) | 28 | 250.000 | 5.000 | 350 |
| 4 (hasta 14-ene) | 40 | 1.000.000 | 15.000 | 1.000 |

## Bucle diario (tarea «Mejora continua»)
- Ejecutar `python pipeline/sprint.py` y comparar con la meta de la semana.
- A las 48 h de cada Short: ≥2× la mediana → hacer 2 variantes (otro gancho, otra ventana de escenas) y subir ese tema; <0,5× la mediana tras 72 h → no repetir ese formato de título/tema.
- Añadir `shorts_extra.json` a cada vídeo nuevo con ganchos curados (se prefieren a los automáticos) y relanzar «Reciclar Shorts».
- Probar un horario por semana y quedarse con el de más vistas/hora.

## Voz (decisión de Alejandro, 16-dic)
Largos: siempre Iapetus. Shorts: se permiten voces distintas hasta tener veredicto; se queda la que más guste. Cada Short registra su voz (`datos/voces_shorts.json` y campo `voz` de `shorts_cola.json`) y `pipeline/sprint.py` saca `vistas_por_voz`. No se retira ni se rehace nada. Guardia en `run.py`: los largos solo salen con Gemini (Iapetus).
