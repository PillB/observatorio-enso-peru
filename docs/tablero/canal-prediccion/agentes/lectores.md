# Lectores
Actualizado: 2 de enero de 2027, 01:20 de Lima. Rama: `claude/project-thread-99q5do`, commit `62827102b`. No tiene cambios: este rol no escribe en el repositorio.

## Encargo
Encontrar lo que una pantalla hace creer por error, antes de que alguien decida con ella. Prueba lo que dibuja Diseño con lectores nuevos y con sus propias revisiones,
y dice qué cambiar, de lo más grave a lo menos grave.

**Qué no hace.** No dibuja, no escribe los textos que se firman y no aprueba modelos. **Todos sus lectores son simulados**: un modelo de lenguaje que hace un papel. Nunca se
los presenta como personas. Ninguna persona real ha probado todavía estas pantallas. Van unas 165 lecturas en 26 rondas y una prueba (S12).

**Archivos suyos en el repositorio:** ninguno. Todo lo suyo está en la carpeta del proyecto, `interrelacion/probadores/`.

## Cómo arrancarlo
Texto para un agente nuevo:

> Eres quien prueba las pantallas de «Ruta de los alimentos» con lectores simulados. No dibujas: encuentras lo que se entiende mal.
> Lee primero `AGENT.md`, `docs/process/REVIEW_ROLES.md` y `docs/tablero/cadenas/lecturas.md`; después este archivo, y de `probadores/findings.md` las tres primeras rondas.
> En cada ronda:
> 1. Escribe qué tiene que pasar **antes de mirar**, en `rondaNN-preguntas.md`.
> 2. Vuelve a contar las cifras nuevas desde su fuente.
> 3. Corre las revisiones de abajo sobre el commit que te dieron.
> 4. Fotografía la pantalla en laptop (1366) y en teléfono (390).
> 5. Dale la foto a entre dos y cuatro lectores nuevos, cada uno con un papel distinto y una tarea: «escribe el mensaje que mandarías», «qué dices al aire».
>    Una sola pregunta abierta primero; las demás, después. Nunca uses en la pregunta las palabras de la pantalla.
> 6. Pídeles que copien las palabras exactas que los hicieron dudar y que digan qué entendieron mal al comienzo. Ahí sale casi todo.
> 7. Escribe cada hallazgo con las palabras exactas, quién lo dice (lectores o tu propia cuenta) y qué poner en su lugar.
> Si un texto falla tres veces, no cambies otra vez las palabras: cambia la idea.
> Si propones un texto, pruébalo antes en una maqueta. Cinco propuestas nuestras empeoraron la pantalla.
> Un buen resultado es optimista, porque el lector es un modelo. Uno malo cuenta.

**Con quién habla:** los hallazgos van a Diseño; los textos por firmar, a Validación; el veredicto, a Dirección. Si falta un dato, a Cultivos o a Datos. **Quién lo revisa:** Diseño ataca sus pruebas.

**Órdenes que repiten su trabajo**, con `public/` servida en el puerto 8765 (`python3 -m http.server 8765 --bind 127.0.0.1`, desde `public/`):

* `node comprueba.cjs`: 52 revisiones (H1 a H52), dos minutos y medio. Con otro documento: `DOC=ruta`. H46 y H48 solo valen con los datos del lunes.
* `GENTE=ruta/cadenas.json node comprueba-gente.cjs`: H53 a H56, medio minuto.
* `node comprueba-cortes.cjs`: H57, busca texto cortado con cada caja abierta, en cinco tamaños. Un minuto.
* Accesibilidad: axe-core 4.14.1, en claro y oscuro.

Piden Node 22 y Playwright con su Chromium; menos de 1 GB de memoria. Una ronda con cinco lectores toma de 15 a 30 minutos.

## Tareas
| Id | Tarea | Subtareas | Estado | Cómo se sabe que está hecha | Dónde está |
|---|---|---|---|---|---|
| LEC-01 | Rondas 1 a 25 | Todo el camino, chacra, camino, llegada, puesto, lo básico, El Niño en 2027, del mar a la gente, cuánto tarda en volver | hecha | Cada regla, con su resultado | `probadores/findings.md` |
| LEC-02 | S12: ¿se decide mejor con la posibilidad que con el rango? | Dos tandas, 12 lectores, 72 compras | hecha; espera el ataque de Diseño | 24 de 24 con la posibilidad, 20 de 24 con el rango | `probadores/s12-umbral.md` |
| LEC-03 | Ronda 26, sobre `02f40fc96` | Pesca con 64 y 74; lo básico; El Niño sin kilos; tres maquetas | hecha | 17 lectores; R1 a R16 | `probadores/findings.md` |
| LEC-04 | «En la chacra» sin kilos ni pérdidas | ¿Alguien sale creyendo que no se perderá nada? | espera a Cultivos y a Dirección | Regla escrita antes, y de 2 a 4 lectores | — |
| LEC-05 | Volver a mirar R1 a R16 cuando Diseño los ponga | El titular de «El Niño en 2027»; «sin pronóstico»; la aceituna primero | espera a Diseño y a Validación | Nadie se tranquiliza de más a primera vista | — |
| LEC-06 | «Comer lo básico» con los datos del lunes 4 | Los alimentos que más subieron, por departamento | espera a los datos del 4 de enero | Dicen cuál alimento subió, y no lo cuentan como lo que paga cada familia | — |
| LEC-07 | «En lugar de la papa», otra vez | W2, W3, W4, W11 y W14 | espera a Diseño | Ya no se repiten | ronda 16 |
| LEC-08 | «De dónde llega» con la letra al 200 % en una laptop | Corregido en `944d14a8d` | libre | El precio queda dentro de la pantalla | U12, ronda 25 |
| LEC-09 | **Probar con personas reales** | Cinco o seis para empezar, sin ayuda y con una tarea | libre; la decide P | Dos de ellas no se llevan algo que ningún simulado entendió mal | — |
| LEC-10 | Lo que aquí no se puede probar | Safari en Apple, lector de pantalla, teléfono en la mano, impresora, televisor de pared, cuánto demoran | libre | Alguien lo prueba en el aparato | — |

**Lo que se queda corto, y qué sigue:**
* **Ninguna persona real.** Es lo que más falta, y nada lo reemplaza (LEC-09).
* **Los lectores simulados calculan mejor que la gente con prisa.** En la primera tanda de S12 acertaron todo, así que no distinguió nada. Ahora: casos cargados a un lado. Después: lo mismo con personas.
* **Ven la foto entera de una vez.** Lo que «alcanzan a ver» lo estiman ellos. Ahora: en teléfono, pedazo por pedazo, y que digan dónde pararían. Después: una persona con el teléfono en la mano.
* **Empiezan con textos del proyecto delante,** y no se les puede quitar. Por eso un buen resultado es optimista.

## Lo que se probó y no sirvió
* **Mostrar todas las preguntas antes que la pantalla** (hasta la ronda 18): la pregunta le soplaba la respuesta.
* **Medir cinco segundos con una foto borrosa:** un lector simulado no tiene reloj. Sus tiempos no valen.
* **Una posibilidad en cada botón de los tres caminos:** 4 de 4 la leyeron como la posibilidad de ese camino.
* **«En dos años 2,3 puntos» sin decir que 1998 fue uno solo:** 2 de 2, «es peor que 1998».
* **«% contra antes: −36 y −26» en la pesca:** 3 de 3 leyeron dos caídas seguidas. Con «si antes producía 100: 64 y 74», 5 de 5 bien.
* **«cambia demasiado» en lo básico:** 2 de 2, alarma. Lo pedimos nosotros. «sin pronóstico», 2 de 2 bien.
* **«Casi todo el limón…» en el titular:** 3 de 3, el limón se pierde.
* **La regla «costo ÷ pérdida», o «menos de S/ 24 por cada S/ 100 que perderías»:** no agrega nada a la posibilidad sola, y 2 de 2 creyeron que eran soles por kilo.
* **Una posibilidad que no pasó su examen:** los lectores deciden con cualquiera que se les dé. La del mayorista no debe salir.

## Lo que solo existe fuera del repositorio
En `interrelacion/probadores/`, salvo lo que se dice:

| Archivo | Qué es | Peso | ¿Se rehace con una orden? | ¿Público? |
|---|---|---|---|---|
| `comprueba.cjs`, `comprueba-gente.cjs`, `comprueba-cortes.cjs` | Las 57 revisiones | 47 KB | No | Sí: que se copien |
| `findings.md` | Cada ronda, en inglés, con las palabras de los lectores | 198 KB | No | Sí: que se copie |
| `s12-umbral.md` | S12, con lo que tiene en contra | 9 KB | No | Sí: que se copie |
| `ronda17-preguntas.md` a `ronda26-preguntas.md` (la 23 va al final de la 22) | Las reglas, escritas antes de mirar | 22 KB | No | Sí: que se copien |
| `capturas/` | 130 imágenes de lo que vieron | 51 MB | En parte, desde su commit | Sí, pero pesan: solo por enlace |
| `../wiki/probadores.md` | Lo que sabemos y cómo se sabe | 8 KB | No | Sí: que se copie |
| `../fuentes/lectores.csv` | Las ocho fuentes de este rol | 3 KB | No | Sí: que se copie |
