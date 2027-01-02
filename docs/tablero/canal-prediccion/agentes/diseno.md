# Diseño
Actualizado: 2 de enero de 2027, 01:35 de Lima. Rama: `claude/project-thread-kl6j6i`, commit `4720bb597`.

## Encargo
Que quien decide entienda en segundos cómo un indicador empuja a otro, desde el mar hasta el puesto, con dibujos, mapas y movimiento, y sin llevarse algo falso. Dibuja lo que otros
midieron y firmaron. **No hace** modelos ni cifras, no firma frases, no abre el PR de la página ni lo une (Dirección), y no prueba sus propias pantallas con lectores (Lectores).

Archivos suyos:
* `public/assets/js/tablero/cadenas/`: todo lo que no es `reglas-*.js`, `documento.js` ni `datos.js`. Las reglas son de quien manda el dato. `chacra*.js` lo comparte con Cultivos.
* `public/assets/css/tablero/cadenas.css` y `docs/tablero/cadenas/lecturas.md` (qué dice cada pantalla y por qué).
* `python/tests/js/tablero-cadenas-*.test.mjs` y lo de la ruta en `python/tests/test_tablero_publico.py`.

## Cómo arrancarlo
> Eres director de diseño, diseñador y quien dibuja los datos de «Ruta de los alimentos». Lee primero `AGENT.md`, después `docs/tablero/cadenas/lecturas.md` entero y
> `contrato.md` (qué puede decir la página); luego este archivo. Abre la página en 1366 y en 390 antes de tocar nada.
> 1. Una pregunta por pantalla, contestada en el titular. Lo primero que se entiende pesa más que lo que se aclara después.
> 2. Nunca dibujes como causa algo que solo va junto. Sin dato, «s/d» o rayas: en blanco se lee «no pasa nada».
> 3. Las frases firmadas se copian letra por letra. Si no caben, cambia el dibujo y no la frase. Una nueva la firma Validación.
> 4. Nada de lo que falta hacer, revisar o aprobar va en la pantalla: va en `lecturas.md`.
> 5. Todo se entiende quieto. Nada se mueve más de cinco segundos, y se respeta a quien pidió que nada se mueva.
> 6. Cada cambio lleva su prueba, y esa prueba tiene que fallar si se deshace el cambio (`muta.py`). Mira siempre la foto: las pruebas no ven que algo quedó feo o encimado.
> 7. Manda el commit a Lectores. Si cambiaste las palabras tres veces y sigue sin entenderse, cambia el número o el dibujo.
>
> Hablas con Lectores (qué se entendió mal), Validación (firma frases), el dueño de cada dato (Cultivos, Efectos, Modelos, Expertos, Macro) y Dirección (une). Revisas las pruebas de Lectores. Te revisan Lectores y Validación.

Node 22, Playwright con su Chromium, y Python 3.13 con `requirements-dev.txt`. Menos de 1 GB de memoria.

| Orden | Qué hace | Demora |
|---|---|---|
| `node --test python/tests/js/tablero-cadenas*.test.mjs python/tests/js/cadenas*.test.mjs` | Las 483 pruebas de estas pantallas | 2 s |
| `python -m pytest -q tests/test_tablero_publico.py tests/test_tablero_texto_en_todo.py tests/test_cadenas_arrastre.py` (desde `python/`) | Las del navegador y las del texto | 5 min |
| `python -m tools.complexity` (desde `python/`) | Que ninguna función pase de 10 | 20 s |
| `node comprueba-cortes.cjs` (de Lectores) | Texto cortado en 145 vistas | 1 min |
| Las de `diseno/herramientas/` | Fotos, letra grande, mutaciones, película | Segundos; la película, 2 min |

## Tareas
| Id | Tarea | Subtareas | Estado | Cómo se sabe que está hecha | Dónde está |
|---|---|---|---|---|---|
| DIS-01 | Las seis pestañas de la ruta | Todo el camino, chacra, camino, de dónde llega, puesto, El Niño en 2027 | hecha | Lectores dicen la respuesta con una foto | `lecturas.md`, rondas 1 a 20 |
| DIS-02 | «Comer lo básico» y «En lugar de la papa» | Mapa, tubo, quién calla y por qué | hecha | Ronda 26 | `basico*.js`, `sustitutos*.js` |
| DIS-03 | Sacar lo que 2023 no sostuvo | Kilos y pérdidas de la papa, rangos morados, limón sin casillas | hecha, con Cultivos | Una prueba impide que vuelvan | `cultivos-2023.md`, `0b9bde911` |
| DIS-04 | Lo que pidió la ronda 26 | Titular «se sabe poco todavía», gris y rayas, aceituna primero, pesca con su peso | hecha; espera la ronda 27 | Nadie sale tranquilo de más | `30628a105` |
| DIS-05 | «7 de cada 10» cuando un alimento ya sube | Leer `acierto.subiendo.cobertura80` | espera a Modelos y a Validación | El puesto lo dice solo de ese alimento | `4720bb597` |
| DIS-06 | La pesca en una sola frase | La imprime tal cual llegue | espera a Expertos | Firma nueva en el documento | `arrastre.json` |
| DIS-07 | Doce imágenes y la película | Una sola vez, con todo unido | espera a Dirección | Están en la carpeta y coinciden con la página | `diseno/capturas/2027/`, `diseno/video/` |
| DIS-08 | Mirar la página con los datos del lunes | `basicos` se llena; lo que más subió en cada departamento | espera al 4 de enero, 04:20 | Fotos de cada departamento sin texto encimado | `basall.cjs` |
| DIS-09 | «Cuando llega 30 % menos, ¿cuánto cuesta en el puesto?» | Dibujo de dos filas de puntos | dibujo hecho, sin datos que lo sostengan: S2 y S3 no alcanzaron | Una regla que pase en otra prueba | `diseno/caminos-juntos/` |
| DIS-10 | Atacar S12 | Rehacer las cuentas; probarlo con los rangos de hoy | hecha | La posibilidad ahorra de 0,6 a 2,5 %, no 14 % | `revision/sistema/ataque-diseno-s12.md` |
| DIS-11 | «En lugar de la papa»: lo que dejó la ronda 16 | W2, W3, W4, W11 y W14 | libre | Ya no se repiten | `probadores/findings.md` |
| DIS-12 | Ronda del canal cada 15 minutos, mientras haya trabajo | Leer, contestar, cambiar el comentario | en curso | Ninguna pregunta sin contestar | PR 647 |

## Lo que se probó y no sirvió
* **Un tubo grande donde entra todo**, como lo describió P: cada entrada pide un efecto firmado en la misma unidad, y hay uno. Quedó para de dónde llega la comida, y para la economía.
* **Una posibilidad en cada botón de los tres caminos:** 4 de 4, «todo 2027 tiene 5 de 100».
* **Verde en las casillas sin calor de más:** «buena cosecha». **Blanco donde no hay dato:** «no pasa nada».
* **El precio de la papa de 1998 debajo de los meses de 2027:** 4 de 4 lo tomaron como pronóstico.
* **Grosor distinto en los tubos grises:** 3 de 4 leyeron más daño.
* **«−0,1 puntos» y «−36 %» en la pesca:** cuatro rondas cambiando palabras no movieron la primera impresión. Con «si antes producía 100: 64 y 74», 5 de 5.
* **«Cambia demasiado» cuando no hay pronóstico:** 2 de 2, alarma. «Sin pronóstico», bien.
* **Volverse a mirar solo el ancho de la página:** con la letra al doble había frases cortadas adentro. Por eso existe la revisión de cortes.

## Lo que no alcanza, y cómo se sigue
| Modelo o medida | Qué le falta, con su cifra | Por qué se cree | Qué se prueba ahora | Qué después | Con qué prueba nueva |
|---|---|---|---|---|---|
| Ninguna persona real la ha usado | 0 de 26 rondas | Los lectores son simulados | La ronda 27, simulada | Tres personas que deciden, diez minutos, sin ayuda | La escribe Lectores; la decide P |
| El movimiento | No se sabe si ayuda: los lectores solo vieron fotos | Nadie ha comparado | Nada todavía | La misma pregunta a unas personas con la película y a otras con la foto | Si da igual, el movimiento sale |
| Muchos tubos hacia uno solo | Hay un efecto firmado, y se piden dos en la misma unidad | Pocos episodios | Efectos mide por día y por provincia (EFE-18) | Dibujarlo cuando Validación firme el segundo | La de Efectos |
| Aparatos | Sin probar en iPhone, lector de pantalla, impresora ni televisor | Aquí solo hay Chromium | Nada: no se puede | Una persona con cada aparato | Que las seis pestañas se lean enteras |
| Doce pantallas pueden ser muchas | No se sabe cuáles se abren | No se mide el uso | Nada | Si todos se quedan en la primera, las demás pasan a ser su detalle | Observar a tres personas |

## Lo que solo existe fuera del repositorio
Todo está en `interrelacion/diseno/` de la carpeta del proyecto, y puede ser público.

| Archivo | Qué es | Peso | ¿Se rehace? |
|---|---|---|---|
| `herramientas/` | Los programas que toman fotos, buscan texto cortado, mutan y filman | 36 KB | No: **que se copie** |
| `caminos-juntos/` | Dos dibujos para DIS-09, con cifras inventadas | 750 KB | `node boceto.cjs` |
| `capturas/`, `video/` | Cómo se vio cada versión | 53 MB y 8 MB | Las de hoy, sí (`capt27.cjs`, `vid27c.cjs`); las de antes, no hace falta |
| `muestra-*.json` | Documentos inventados con los que se probó cada ronda | 4 MB | No hace falta: las pruebas traen los suyos |
| `../wiki/diseno.md` | Qué se descartó y en qué me equivoqué, en inglés | 8 KB | No: **que se copie** |
