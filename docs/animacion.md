# Escenas animadas por código

Decisión de Alejandro (22-dic-2026): **casi todo animado por código; las personas de cerca siguen con imagen**. Primer vídeo: tsunami-indico-2004. No pasar el resto de vídeos hasta comparar su retención.

Una escena se anima añadiendo `"anima"` en `video.json`. Se dibuja en CPU con skia (gratis, sin cuota). El `prompt` se mantiene: si la animación falla, `run.py` usa la imagen de siempre.

- Los tiempos son un trozo literal de la narración (`"rompe": "se sueltan"`) o segundos. La acción ocurre cuando la voz llega ahí.
- Los rótulos admiten `"en": "texto"` en lugar de `"at"`.
- `"golpes": [["texto", "impact|whoosh", volumen]]` añade sonido sincronizado.
- Los Shorts numeran las escenas desde 1.
- **Reutilizar antes que escribir código.** Una pieza nueva solo si ninguna sirve, y con parámetros. No usar la misma pieza dos veces en un vídeo salvo con otro lugar y aspecto (regla: ninguna escena repetida).

| Pieza | Qué muestra | Parámetros |
|---|---|---|
| `retirada` | el mar se retira; gente; ola al fondo | empieza, termina, tropical, gente, ola |
| `muro` | ola a escala con edificio y palmeras | metros, pisos, llega, regla, edificio |
| `arrasada` | el agua borra un pueblo, queda la mezquita | ola, queda |
| `levantamiento` | el fondo sube y nace el tsunami | sube, empuja, nace |
| `mar_abierto` | ola en alta mar y avión | bajo, avion |
| `placas` | corte de dos placas que se sueltan | rompe, placa, tierra, nombres, nieve |
| `fractura_mapa` | fractura sobre mapa real y país a escala | linea, km, empieza, termina, compara, pais, pais_nombre, ciudades |
| `mapa_ondas` | la ola viaja hasta un destino, con reloj | origen, vista, km, dicho, horas, destino, acerca, final, tono (mar, crema, noche) |
| `mapa_paises` | países que se encienden | origen, vista, paises |
| `globo` | la Tierra con frentes de onda | origen, destino, sitios, radios, giro |
| `calendario` | hojas hasta el día clave y reloj | mes, anio, dias, hora, dia_en, reloj_en |
| `tren` | tren arrastrado por el agua | ola, arrastra |
| `sismografo` | sismógrafo y teléfono | detecta, llamar |
| `boya` | sistema de alerta | sensor, avisa |
| `a_lo_alto` | la gente sube a zona alta | retira, corre |

Coordenadas: `[longitud, latitud]`; las vistas de mapa son `[lon, lat, píxeles por grado]`. Países en inglés (Natural Earth), en `assets/geo/paises.json`. En `pipeline/animadas.py` hay dibujos sueltos (barco, palmera, persona, casas) para piezas nuevas.
