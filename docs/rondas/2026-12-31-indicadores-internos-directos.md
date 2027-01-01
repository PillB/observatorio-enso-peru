# 2026-12-31 · Los totales del frente interno se escriben directamente

**Pedido.** En «Frente interno», las cifras de verdad en vez de las de ejemplo, y escribirlas en la consola como totales: tema, indicador o uno nuevo, valor, unidad, fecha y
comentario. También agregar un valor pasado que falte. El último valor queda a la vista aunque pase el tiempo. Las cifras no van en el repositorio.

**Lo que se halló.** El tablero solo sabía sumar reportes de cada agencia, y todo lo interno era de ejemplo: `TABLERO_MODO` rechaza lo que no lo sea. Un total no tenía dónde
guardarse, y un reporte vencido se convertía en «Sin dato».

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Se siguió un dato desde el formulario hasta la pantalla y se revisó quién lee cada tipo. Sin tablas nuevas | Sin prueba: es lectura |
| R1 | Meta: un total escrito en la consola se ve en el tablero, con su fecha, y quien no ve el frente interno no lo recibe por ninguna ruta | `test_tablero_directos.py`, `tablero_directos.test.mjs` |
| R2 | Se midió con el día más cargado del ejemplo y los ocho indicadores: caben en 1366 × 650, 1366 × 768 y 1920 × 1080 | `test_tablero_directos_pantalla.py` |
| R3 | Tres rutas, en la tabla de abajo | Sin prueba: es una comparación |
| R4 | Equipo rojo, en la otra tabla | `tablero_directos.test.mjs` |
| R5 | Un tipo de registro nuevo, `indicador`, su pieza en `estado`, la pestaña de la consola y su dibujo | `tablero_directos.test.mjs`, `test_tablero_directos.py` |
| R6 | Cambios hechos a propósito en el código: las pruebas detienen los 18 | `tablero_directos.test.mjs` |
| R7 | La tabla de permisos copiada a mano pasa de 180 a 200 celdas. Una fecha imposible, 31 de febrero, se leía como 3 de marzo: ahora se marca | `tablero_api.test.mjs`, `tablero_cuentas.test.mjs`, `tablero_directos.test.mjs` |
| R8 | Informe en la PR. Las cifras las escribe en la consola quien administra | Sin prueba: es un informe |

**Después de la revisión de #589.** Al crear un indicador, reintentar tras un corte de red lo guardaba dos veces: la clave se pedía en cada envío y ahora es una por
formulario, `test_tablero_directos.py`. Un valor corregido con una hora de pocos minutos antes volvía a salir al día siguiente: ya no, `tablero_directos.test.mjs`.
Retocar lo pegado a mitad del envío volvía a empezar por la primera tanda: el cuadro queda bloqueado mientras se envía, `test_tablero_directos.py`.

## Rutas

| Ruta | Qué pasa |
|---|---|
| Pasar `TABLERO_MODO` a `real` | Cambia el tablero entero, cierra cuentas que leen salud y obliga a cargar agencia por agencia |
| Una tabla nueva en la base para los totales | Otra migración, y otra copia de las revisiones, el historial, los permisos y el choque entre dos personas |
| **Un tipo de registro más, siempre de verdad** | Usa lo que ya está probado. Es una excepción al modo, escrita en un solo lugar (`SIEMPRE_DE_VERDAD`) |

## Equipo rojo

| Cómo podría fallar | Qué pasa |
|---|---|
| 1. Un visitante o una cuenta sin el frente interno recibe una cifra | Fixed: `estado`, `ayer`, la lista, el CSV, el historial y las rutas públicas, una por una, `tablero_directos.test.mjs` |
| 2. Un valor viejo se lee como de hoy | Trade-off T1480 |
| 3. Agregar un valor pasado tapa el último, o corregirlo deja dos | Fixed: entra en su lugar y a la misma hora reemplaza, `tablero_directos.test.mjs` |
| 4. Lo inventado queda al lado de lo real y se lee como real | Fixed: no se dibuja, `test_tablero_directos_pantalla.py` |
| 5. Alguien escribe un nombre o un DNI en el comentario | Trade-off T1481 |

## Lo que se cede

| N.º | Fecha | Decisión | Qué se pierde | Por qué | Cuándo revisarla |
|---|---|---|---|---|---|
| T1480 | 2026-12-31 | El último valor no vence: queda con su fecha | Una cifra de hace semanas sigue en grande; hay que mirar la fecha | Se pidió no borrar un dato por su edad | Si alguien toma una cifra vieja por la de hoy |
| T1481 | 2026-12-31 | Se guardan totales de verdad antes de que conste la aprobación de Seguridad de la Información | Ese control llega después | Lo decidió el dueño del Tablero, con el riesgo a la vista. Son totales, sin nombres; el comentario rechaza lo que parece un DNI o un celular, no un nombre | Cuando Seguridad responda |
| T1482 | 2026-12-31 | Un total de 1 a 4 personas se escribe tal cual | En un grupo muy chico un total puede señalar a alguien; por eso los reportes por departamento sí dicen «menos de 5» | Es un total del país, y se pidió la cifra | Si se escriben totales por sede o por departamento |
| T1483 | 2026-12-31 | `admin` lee y escribe estos totales, también los de salud | Hasta hoy `admin` no veía nada de salud | Es quien los escribe | Si se separa a quien administra de quien carga |
| T1484 | 2026-12-31 | Un tema con totales escritos no muestra la cuenta agencia por agencia | Si las dos cosas se cargan, la segunda queda en la consola | Dos números de lo mismo se contradicen | Cuando las áreas carguen de verdad |
| T1485 | 2026-12-31 | Se leen las 60 revisiones más nuevas de cada indicador | Los valores más viejos quedan en el historial, no en la ventana | Se leen en cada consulta de cada pantalla | Si se escribe más de una vez al día |
| T1486 | 2026-12-31 | Las medidas y los bloques de ejemplo desaparecen del tablero publicado | Quien mostraba la demostración ya no la ve ahí | Se pidió no dejar datos inventados | Si hace falta una demostración aparte |
| T1487 | 2026-12-31 | Las 60 revisiones se cuentan por cuándo se guardaron, no por la fecha del dato | Si se agregan de golpe más de 60 valores viejos, la comparación con la semana anterior toma otro valor | Elegirlas por fecha obliga a leer todo el historial en cada consulta | Si alguien carga más de 60 valores pasados de un indicador |
| T1488 | 2026-12-31 | «Contagiados» y «Hospitalizados» se guardan en `registros`, no en `registros_salud` | No se borran a los 90 días ni se pueden borrar después, tampoco un comentario; y en modo `real` una cuenta los ve sin la segunda aprobación que pide la salud del personal | Lo decidió el dueño del Tablero, con las dos consecuencias a la vista. Son totales del país, sin nombres | Antes de pasar a `real`, o si alguien pide borrar uno |
