# 2026-12-30 · Los desvíos cuando la lista cambia, falla o envejece

Pedido del propietario: revisar a fondo la capa de desvíos, simular que sus fuentes cambian y arreglar la causa de cada falla. Sigue a [la primera revisión](2026-12-30-desvios-en-el-mapa.md). Cómo quedó: [desvíos](../tablero/desvios.md).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Se cambió la lista de 25 maneras y se miró qué hacía la página. 11 detenían el dibujo; otras 8 salían mal sin decirlo | `tablero-desvios.test.mjs` |
| R1 | Que nada viejo, ilegible o a medias parezca una ruta que se puede usar hoy. Papeles: QRE, SEC, UX | `tablero-desvios.test.mjs` |
| R2 | Se leyó cómo tratan un aviso vencido o roto quienes publican avisos de tránsito, abajo | Sin prueba: es una lectura |
| R3 | Rutas, abajo, comparadas con los mismos 25 cambios | `tablero-desvios.test.mjs` |
| R4 | Objeciones, abajo | Las que se nombran |
| R5 | `desvios-lee.js` revisa cada campo; `desvios.js` vuelve a pedir la lista y dice cuánto vale cada ruta | `tablero-desvios.test.mjs` |
| R6 | 43 cambios hechos a propósito en el código; las pruebas detienen los 43. En la primera vuelta pasaron 8: una condición sobraba y se quitó, y para 7 se escribió la prueba de los valores casi correctos | `tablero-desvios.test.mjs` |
| R7 | Cada campo de una ruta y de un cierre, con 15 valores que no le tocan: ninguno detiene la página ni pasa sin decirse | `tablero-desvios.test.mjs` |
| R8 | Informe en el PR | Sin prueba: es un informe |

## La causa

La página confiaba en una lista escrita a mano porque la prueba la revisaba antes de publicar. Pero la prueba y la página no usaban la misma regla: la página solo miraba que estuvieran las cuatro partes. Y el tiempo no entraba en ninguna prueba: la lista se pedía una vez al encender la capa, y la palabra «Indicada» era la misma el primer día y el tercero.

## Qué dicen quienes publican avisos de tránsito

- El [validador de Google](https://developers.google.com/transit/gtfs-realtime/guides/realtime-errors-warnings) descarta entero un aviso vencido o que no se puede leer, y descarta solo el registro malo, con su nombre, si el resto sirve. También marca las horas del futuro.
- En [DATEX II](https://docs.datex2.eu/v3.3/situation), un hecho previsto no se da por activo sin una actualización.
- El [manual de rutas alternas de la FHWA](https://rosap.ntl.bts.gov/view/dot/37815) pide vigilar la ruta alterna mientras se usa y decir para qué vehículos no sirve.
- Las [buenas prácticas de datos de la W3C](https://www.w3.org/TR/dwbp/) piden decir de cuándo es el dato y qué falta.

## Decision red team

| Ruta | Con los 25 cambios | Por qué |
|---|---|---|
| Dejarla como estaba | 11 detienen el dibujo y 8 salen mal sin decirlo | Descartada |
| Rechazar la lista entera si una ruta está mal | Ninguno detiene el dibujo, pero un error de tecleo apaga las 55 rutas | Descartada: se pierden 54 avisos buenos por uno malo |
| Corregir el valor (tomar «Indicada» por «indicada», una fecha rara por hoy) | Ninguno detiene el dibujo | Descartada: sería inventar un dato |
| **Apartar solo lo que no se entiende y nombrarlo; rechazar la lista si falta una parte** | Ninguno detiene el dibujo y se dicen, menos uno: un distrito que el mapa no conoce lleva su marca al centro del departamento. Ese lo detiene la prueba de lo publicado | Elegida |

1. Una ruta con un campo malo detiene todo el Tablero. Fixed: se aparta esa y se dice cuál (prueba «ningún campo cambiado por cualquier cosa»).
2. Una fecha que no llegó, o que no se entiende, dice «Indicada». Fixed: vale solo lo que se demuestra (prueba «un día que no llegó»).
3. Lo que se indicó ayer se lee como revisado hoy. Fixed: lleva su día y «falta confirmar hoy» (prueba ««Indicada» a secas»). Trade-off T965.
4. Un cierre viejo dice «Puede haber cambiado» y parece abierto. Fixed: dice qué día se vio cerrado (la misma prueba).
5. Un televisor encendido el lunes muestra el jueves la lista del lunes. Fixed: se vuelve a pedir cada 30 minutos (prueba «la lista se pide al encender»).
6. La lista nueva corrige un lugar y el mapa sigue con el anterior. Fixed: se vuelve a dibujar (prueba «si la lista nueva corrige una ruta»).
7. La red no contesta y «Cargando» no termina. Fixed: un minuto de plazo en `pideJson`, que también usan los límites y los ríos (prueba «una red que no contesta»).
8. Falla y nadie sabe por qué. Fixed: la consola nombra el campo, qué tenía que ser y qué trajo, una vez mientras no cambie (prueba «si la lista nueva no llega»).
9. Nadie revisa la lista y nada lo dice. Fixed: a los cuatro días lo dice y pide preguntar (prueba «la lista dice cuándo se revisó»).
10. Un error en la advertencia la borra y la ruta queda como libre. Fixed: sin su advertencia completa, la ruta se aparta (prueba «lo que casi está bien»).
11. El reporte del día no llega, el mapa se queda sin color y se lleva los desvíos, que vienen de otra parte. Fixed: el mapa sigue, sin color, y lo dice (prueba «sin dato para el color»).
12. La página de donde salió una ruta deja de existir. Fixed: se comprueba cada semana (`test_las_fuentes_de_los_desvios_tambien_se_comprueban`).
13. Apartar una ruta va contra la regla de rechazar la lista completa. Trade-off T964.
14. La fecha de la lista es verdadera y la ruta ya no sirve. Gap: solo lo ve quien vuelve a leer la fuente.

## Compensaciones

- **T964.** La regla general rechaza una lista si no se entiende uno de sus elementos. Aquí se aparta solo ese y se nombra en la página. Quien no lea esa línea puede creer que la ruta no existe.
- **T965.** Desde el segundo día, toda ruta indicada sale con el color de lo atrasado hasta que alguien la confirme. Se verá más de ese color; a cambio, nadie toma lo de ayer por revisado hoy.
- **T966.** La comprobación semanal de enlaces pide 73 páginas más. Las que no contestan a una red de fuera del Perú quedan como «no se sabe» y no cuentan como rotas.
