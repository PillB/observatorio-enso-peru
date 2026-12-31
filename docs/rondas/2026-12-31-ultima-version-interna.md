# 2026-12-31 · De lo interno se ve solo la última versión

**Pedido.** De lo que se carga a mano se ve solo lo más nuevo, con su hora. Está hecho cuando una versión de antes nunca pasa por la de ahora.

**Lo que se halló.** Valía lo último que se guardaba, aunque el dato fuera de una hora anterior: el reporte de la mañana, pasado en limpio después
del de la tarde, lo tapaba. Y un formulario abierto en la mañana y enviado en la tarde tomaba la hora de la tarde sin decirlo.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Se siguió un reporte desde el formulario hasta la pantalla. Las solicitudes abiertas 307, 309 y 323 tocan `tablero-base.js` o `tablero-registros.js`: con este cambio chocan en los mismos archivos que ya chocaban con la rama principal, y en ninguno más | Sin prueba: es lectura |
| R1 | Meta: vale el dato más nuevo por su hora, no el último que se escribió. Lo de antes no se pierde: va al historial | `tablero_ultima_version.test.mjs` |
| R2 | El navegador y el servidor ya admitían 5 minutos de reloj adelantado. Se usa la misma medida para uno atrasado | `tablero_documento.test.mjs`, `tablero_ultima_version.test.mjs` |
| R3 | Tres rutas, en la tabla de abajo | Sin prueba: es una comparación |
| R4 | Equipo rojo, en la otra tabla | `tablero_ultima_version.test.mjs`, `tablero_recorridos.test.mjs` |
| R5 | El servidor compara las horas. La consola avisa antes de enviar y dice al guardar que quedó solo en el historial | `tablero_ultima_version.test.mjs` |
| R6 | De las siete pruebas nuevas del servidor que guardan, ninguna pasa con el código de antes. 19 cambios hechos a propósito: las pruebas detienen los 19 | `tablero_ultima_version.test.mjs` |
| R7 | Una prueba de antes daba por bueno que una corrección con hora de tres días atrás quedara a la vista. Ahora corrige con cuatro minutos de diferencia y sigue exigiendo lo mismo: que la salud vieja se borre entera | `tablero_documento.test.mjs` |
| R8 | Informe en la PR. Queda por decidir dónde va la hora de la última actualización | Sin prueba: es un informe |

## Rutas

| Ruta | Qué pasa |
|---|---|
| Rechazar lo que llega con una hora de antes | Se pierde el reporte de la mañana, que hace falta para comparar con ayer |
| Que la pantalla elija el más nuevo entre todas las revisiones | Lee el historial completo en cada consulta y cada pantalla tendría que hacerlo igual |
| **Que el servidor decida al guardar qué versión vale** | Una lectura más por cada envío |

## Equipo rojo

| Cómo podría fallar | Qué pasa |
|---|---|
| 1. El dato que vale quedó con una hora equivocada y ya nadie lo puede corregir hacia atrás | Trade-off T950 |
| 2. El reporte viejo gasta un número de revisión y el siguiente choca, o repetir el envío agrega otra fila | Fixed: el que sigue entra y el repetido no se duplica, `tablero_ultima_version.test.mjs` |
| 3. La persona guarda, no ve su dato en el Tablero y lo escribe otra vez | Fixed: se avisa antes y se dice al guardar, `tablero_ultima_version.test.mjs` |
| 4. Un reloj atrasado manda al historial una corrección de ahora | Trade-off T951 |
| 5. Otra persona guarda algo más nuevo mientras se escribe | Fixed: «Guardar la mía» vuelve a comparar las horas, `tablero_ultima_version.test.mjs` |

Lo demás que se probó ya estaba bien: una fecha futura se rechaza, un lote con una fila mala no guarda ninguna, lo vencido dice «Sin dato» y lo último
con su día, y a la medianoche de Lima «07:00» pasa a «ayer 07:00» sin volver a pedir los datos.

## Lo que se cede

| N.º | Fecha | Decisión | Qué se pierde | Por qué | Cuándo revisarla |
|---|---|---|---|---|---|
| T950 | 2026-12-31 | Un dato con hora de antes nunca reemplaza a uno más nuevo, sin excepciones | Si el nuevo tenía mal la hora, hay que guardarlo otra vez con la de ahora | Una excepción deja otra vez que lo viejo pase por lo de ahora | Si alguien tiene que corregir una hora hacia atrás más de una vez al mes |
| T951 | 2026-12-31 | Hasta 5 minutos antes se toma como el mismo reporte y vale el último que se guardó | Dos reportes distintos con menos de 5 minutos entre sí pueden quedar al revés | Es la medida que ya se admite para un reloj adelantado | Si se empieza a reportar cada pocos minutos |
| T952 | 2026-12-31 | Se pregunta por la hora si el formulario pasó más de una hora abierto. El plazo es provisional | Uno abierto 50 minutos no pregunta, y el servidor no puede saber que el texto era de antes | Preguntar siempre enseña a aceptar sin leer | Con el uso real |
| T953 | 2026-12-31 | «Ayer» sigue tomando, de lo que ya se sabía a esa hora, lo último que se escribió | Un reporte aún más viejo, escrito después, puede cambiar la comparación con ayer. Nunca lo que se ve ahora | Así se corrige hoy lo de ayer, que ya estaba decidido; ordenar por hora obliga a leer el historial completo | Si la comparación con ayer se usa para decidir |
| T954 | 2026-12-31 | En el historial, el que llegó tarde aparece arriba, con la hora del dato y la de guardado, sin una marca | Hay que mirar las dos horas para entenderlo | Una marca es algo nuevo en pantalla, y su lugar se acuerda antes | Cuando se acuerde dónde va la hora de la última actualización |
