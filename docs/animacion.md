# Escenas animadas por código

Decisión de Alejandro (22-dic-2026): **casi todo animado por código; las personas de cerca siguen con imagen**. Primer vídeo: tsunami-indico-2004 (55 % visto de media frente al 28 % de Melaza, muestra pequeña). **Desde el 29-dic-2026, por decisión de Alejandro, todos los largos nuevos se animan así** (desde tangshan-1976 y halifax-1917): al escribir un guion, añade `anima` a 14-17 escenas y deja con imagen las de personas de cerca.

Una escena se anima añadiendo `"anima"` en `video.json`. Se dibuja en CPU con skia (gratis, sin cuota). El `prompt` se mantiene: si la animación falla, `run.py` usa la imagen de siempre.

- Los tiempos son un trozo literal de la narración (`"rompe": "se sueltan"`) o segundos. La acción ocurre cuando la voz llega ahí.
- Los rótulos admiten `"en": "texto"` en lugar de `"at"`.
- `"golpes": [["texto", "impact|whoosh", volumen]]` añade sonido sincronizado.
- Efectos de `sfx` disponibles: rumble, impact, whoosh, wind, water, crackle, siren, crumble, train, telegraph (uno desconocido se omite con aviso).
- `volcan` (`modo`: `nube`, `corte`, `lodo`, `vigilado`; `empieza`, `llega`, `cifra`): erupción sobre una ciudad costera. Cada modo es una escena distinta.
- Opciones para otras épocas y climas: `onda` con `nieve: false` y `nube: true` (nube ardiente); `derrumbe` con `piedra: true` (casas coloniales) y `fuego: true`; `lugar` con `islas: [[lon, lat, largo_km, ancho_km, giro]]` para islas pequeñas que el mapa no trae.
- **Antes de encolar, obligatorio:** `python pipeline/comprobar_anima.py videos/<id>/video.json` (debe decir «todo correcto»).
- Los Shorts numeran las escenas desde 1.
- **Reutilizar antes que escribir código.** Los mapas se deforman al norte de 63° de latitud: ajusta la vista. Una pieza nueva solo si ninguna sirve, y con parámetros. No usar la misma pieza dos veces en un vídeo salvo con otro lugar y aspecto (regla: ninguna escena repetida).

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

Ciudades, terremotos, puertos y explosiones (`pipeline/piezas_ciudad.py`):

| Pieza | Qué muestra | Parámetros |
|---|---|---|
| `derrumbe` | calle de edificios que se hunden, o ciudad nueva que crece | empieza, termina, noche, contador, unidad, parte, semilla; reconstruye, monumento |
| `lugar` | mapa que se acerca a un sitio; círculo de alcance | vista (dos), en, nombre, sub, marca, pais, radio_km, radio_en, tono |
| `ruta` | barcos, trenes o cajas de ayuda por un mapa | vista (dos), rutas (de, a, nombre, curva), destino, icono, n, tarda, rebota, nieve |
| `ladrillo` | fábricas y muro sin refuerzo que se cae | muro, rompe, texto |
| `pozo` | agua de un pozo que sube y baja | empieza |
| `luces` | destellos en el cielo y zumbido | destellos, zumbido |
| `hipocentro` | la rotura bajo tierra y las ondas hasta la ciudad | rompe, llega |
| `mina` | cae la superficie, los mineros suben | tiembla, salen, texto, texto_en |
| `servicios` | luz, agua, teléfono y carreteras se cortan | en (cuatro tiempos) |
| `replica` | registro sísmico con dos golpes | segundo, textos |
| `paracaidas` | aviones lanzan ayuda | empieza |
| `dos_edificios` | frágil contra reforzado | tiembla, cae, textos |
| `rejilla` | cifra en figuras (casa, vela, persona) | icono, cols, total, grupos (n, en, hasta, antes, texto, dura, color), clave, fondo, nieve |
| `barco` | carguero en puerto | choca, fuego, corte, cargas, muelle, reloj, estalla |
| `cruce` | dos barcos desde arriba que chocan (nombres fijos: Mont-Blanc e Imo) | senales, choca |
| `telegrafo` | aviso por el cable | envia, texto |
| `tren_para` | tren que frena en la nieve | para, senal, texto, texto_en |
| `explosion` | gran explosión con regla de altura | explota, altura_en, onda, km |
| `onda` | la onda de choque barre una calle; ventana rota | llega, pasa, cifra, cristales |
| `ancla` | ancla que vuela y cae lejos | sale, cae, texto |
| `arbol` | árbol de Navidad que se ilumina | enciende, texto, texto_en |

`muro` admite `nieve`: true (pinos y suelo nevado).

Coordenadas: `[longitud, latitud]`; las vistas de mapa son `[lon, lat, píxeles por grado]`. Países en inglés (Natural Earth), en `assets/geo/paises.json`. En `pipeline/animadas.py` hay dibujos sueltos (barco, palmera, persona, casas) para piezas nuevas.
