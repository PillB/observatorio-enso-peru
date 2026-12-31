# Integrar cambios en «Personalizar»

Guía para quien reciba este trabajo: qué hay en la ventana, en qué orden entran los cambios pendientes, cómo se unen y cómo se comprueban.
Cómo funciona cada opción está en [`preferencias.md`](preferencias.md). Las reglas generales del repositorio, en [`AGENT.md`](../../AGENT.md).

Estado al 29 de diciembre de 2026, 10:30 PM de Lima. Antes de actuar, mirar en GitHub cómo está cada PR.

## Qué entra y en qué orden

| Orden | PR | Qué trae | Rama | Va encima de |
|---|---|---|---|---|
| 1 | [471](https://github.com/PillB/observatorio-enso-peru/pull/471) | «Aspecto»: seis estilos, en claro, oscuro o según el equipo | `claude/project-thread-oarc9o` | `main` |
| 2 | [474](https://github.com/PillB/observatorio-enso-peru/pull/474) | «Lectura»: tamaño, contraste, letra, espacio y sin movimiento | `claude/project-thread-e03p8h` | 471, y ya lleva sus commits |
| 3 | [470](https://github.com/PillB/observatorio-enso-peru/pull/470) | «Efectos»: brillo, onda en el mapa, rojo nuevo, repaso y latido | `claude/project-thread-u2qsos` | `main`; hay que unirle las dos anteriores |

El orden importa: 474 usa los atributos de los estilos, y 470 tiene que respetar «Sin movimiento». Un estilo nunca le gana a una opción de lectura.

**Quién aprueba.** pillb1. Si pillb1 no está disponible, aprueba pillb2, con el sí del propietario para cada PR ([cómo](../process/INTEGRAR.md)). Nadie empuja a `main`
directamente, y una prueba en rojo no se une.

**Decidido por el propietario.** Los estilos se quedan en el menú; la reunión de diseño de la semana siguiente puede ajustarlos, no quitarlos. El
estilo de siempre es el que ve quien no elige nada. Los efectos nacen apagados.

## Quién decide qué en la página

| Grupo | Atributos en `<html>` | Decide | Hoja de estilo | Se guarda en |
|---|---|---|---|---|
| Aspecto | `data-estilo`, `data-theme` | `estilos.js` | `tablero-estilos.css` | `estilo`, `modo` |
| Lectura (474) | `data-contraste`, `data-letra`, `data-espacio`, `data-tamano`, `data-quieto`, `data-amplia` (la letra o el espacio piden más sitio) | `lectura.js` | `tablero-lectura.css` | `lectura` |
| Efectos (470) | Ninguno propio; obedece `data-quieto` | `efectos.js` | `tablero-efectos.css` | `efectos` |

Las hojas se cargan en este orden: `app.css`, `tablero.css`, `tablero-estilos.css`, `tablero-efectos.css` y, al final, `tablero-lectura.css`. En la ventana: «Aspecto»,
«Lectura», «Efectos» y después lo demás.

## Unir una rama con lo que ya entró

1. Traer lo último y unirlo a la rama. Nunca al revés, y sin reescribir una rama que otro usa.

   ```bash
   git fetch origin main
   git merge --no-edit origin/main
   ```

2. Resolver los choques. Para ver de antemano cuáles habrá, sin tocar nada:

   ```bash
   git merge-tree --write-tree --name-only origin/main HEAD | grep CONFLICT
   ```

   Entre 470 y 474 chocan estos archivos. En todos se conservan las dos partes:

   | Archivo | Cómo se resuelve |
   |---|---|
   | `preferencias.js` | Cada campo nuevo va en cuatro lugares: `DE_SIEMPRE`, `agregado` (lo que se acepta al leer), `seVeDeSiempre` o `esDeSiempre`, y la función que lo cambia. También en `original`, si «Volver a la vista original» no debe borrarlo |
   | `deshacer.js` | El campo nuevo va en la lista de lo que se junta entre dos pestañas |
   | `personalizar.js` | Un grupo por opción, en el orden de arriba |
   | `app.js` | Se llama a las dos partes. «Sin movimiento» se pregunta a `lectura.js` |
   | `public/tablero/index.html` | Las hojas, en el orden de arriba |
   | `test_tablero_personal.py`, `tablero-personal.test.mjs` | `BASE` lleva los campos de las dos |
   | `docs/tablero/preferencias.md` | Una fila por opción |
   | `docs/tablero/mapa/mapa-tablero.html` | No se resuelve a mano: se toma cualquiera y se regenera (paso 3) |

3. Rehacer el mapa del Tablero, que se genera desde el código:

   ```bash
   cd python && python -m tools.tablero_mapa --capturas
   ```

4. Pasar las comprobaciones de abajo, subir la rama y mirar que la PR muestre ese commit.

## Qué comprobar

Desde `python/`. Las que abren el navegador van con `-n 4`.

| Qué cambió | Qué se corre |
|---|---|
| Siempre | `node --test ../python/tests/js/tablero-*.test.mjs`<br>`python -m pytest -q tests/test_ci_gate.py tests/test_rondas_registradas.py tests/test_review_roles.py`<br>`python -m tools.complexity --report 10`<br>`python -m tools.architecture --check` |
| Un estilo, un color o una letra | `python -m pytest -q -n 4 -m browser tests/test_tablero_estilos.py tests/test_tablero_legible.py` |
| La ventana o lo que se guarda | `python -m pytest -q -n 4 -m browser tests/test_tablero_personal.py` |
| Anchos, listas que se deslizan o plegado | `python -m pytest -q -n 4 -m browser tests/test_tablero_anchos.py` |
| «Lectura» | `python -m pytest -q -n 4 -m browser tests/test_tablero_lectura.py` |
| «Efectos» | `python -m pytest -q -n 4 -m browser tests/test_tablero_efectos.py` |

**La letra de GitHub no es la de cada equipo.** Ahí un texto puede medir unos píxeles más, y ya falló así dos veces. Las pruebas de alto y de contraste se
repiten con esa letra. `fonts.conf` es un archivo que solo nombra la carpeta de DejaVu:

```xml
<?xml version="1.0"?><!DOCTYPE fontconfig SYSTEM "fonts.dtd">
<fontconfig><dir>/usr/share/fonts/truetype/dejavu</dir><cachedir>/tmp/letras-de-github</cachedir></fontconfig>
```

```bash
FONTCONFIG_FILE=/ruta/a/fonts.conf python -m pytest -q -n 4 -m browser tests/test_tablero_estilos.py
```

## Agregar o ajustar un estilo

1. Una línea en `ESTILOS`, en `estilos.js`: identificador, nombre y nota.
2. Dos bloques en `tablero-estilos.css`, claro y oscuro, copiando la forma de los que hay. Los colores del semáforo pueden variar de tono, nunca de significado.
3. La letra sale solo de `--font`, `--tb-titulo` y `--tb-cifra`, sin `!important` ni tamaños en px: así «Lectura» le gana.
4. Si trae una letra nueva: el `.woff2` en `public/assets/fuentes/estilos/`, su licencia en `OFL.txt` y su fila en [`atribucion-licencias.md`](../atribucion-licencias.md).
5. Correr `test_tablero_estilos.py`: lee la lista y prueba solo el estilo nuevo en las dos luces, en portátil, pantalla grande, teléfono y sala.

## Agregar una opción

1. Lo que decide va en un archivo propio, sin HTML, con su prueba en `python/tests/js/`.
2. Un campo en `preferencias.js` y en `deshacer.js`. Un valor guardado que no se entiende se deja, y lo demás queda.
3. De siempre, apagada: sin elegir nada, la pantalla no cambia.
4. Solo se guarda la elección. Nunca un dato, una cifra ni un nombre.
5. Decidir y escribir qué pasa en papel, en la sala, sin sesión y con «Volver a la vista original».
6. Una ronda en `docs/rondas/`, con sus filas R0 a R8 y lo que se paga, y su fila en `docs/process/REVIEW_ROLES.md` si hay archivos nuevos.

## Una pantalla nueva

Si es una subpestaña con sus propias secciones, se declaran y «Personalizar» funciona ahí: [cómo](subpestanas.md#una-subpestaña-con-personalizar). Para que sirva en todos los estilos:

- Usar las variables de color de la página, sin colores escritos a mano, y las piezas que ya existen: `.tb-panel`, `.tb-tema`, `.tb-kpi`, `.tb-num`, `.tb-btn`.
- Tamaños en `rem` y letra heredada.
- Agregar su dirección a `VISTAS`, en `test_tablero_estilos.py`: queda medida en los estilos, en claro y oscuro.
- Preguntar a quien la hizo dónde va. No se decide por esa persona.

## Después de unir

1. Esperar la publicación y comparar los archivos del sitio con `main`. Solo `content.js` cambia a propósito al publicar.
2. Abrir «Personalizar» en el Tablero, con sesión: elegir cada estilo en claro y oscuro, recargar y ver que queda; «Deshacer»; imprimir; Modo sala.
3. Sin elegir nada, la pantalla tiene que verse como antes.

**Si algo sale mal,** se revierte la unión con una PR nueva. No hace falta borrar lo guardado en los navegadores: un campo que el código no conoce se ignora.

## Qué falta

- 471: terminar sus pruebas en GitHub y comprobarla en el sitio. Se midió solo en Chromium.
- 474: esperar a 471, y volver a probar en Safari y Firefox lo último que cambió.
- 470: unirle 471 y 474, conectar «Sin movimiento» de `lectura.js`, y revisión de otra sesión.
- Alimentos: aplicar los estilos cuando exista la rama.
- Nadie probó estas opciones con personas con baja visión, con un lector de pantalla ni en un televisor de sala.
