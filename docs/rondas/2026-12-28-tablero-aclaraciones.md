# 2026-12-28 · Las aclaraciones del Tablero: una cifra donde se pueda medir, y las demás una sola vez

Pedido del propietario del 28 de diciembre: arreglar todas las aclaraciones del Tablero, como las de electricidad y la proyección de lluvias.
Aquí van «Indicadores» y el acierto de la lluvia. Las de electricidad, fallecidos por lluvias y camas salen con los cambios de «Cómo amaneció» y
de los lectores del «Frente externo», que van en otros PR.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | «Aún sin comprobar contra lo que llovió» estaba desde el primer día porque nadie guardaba la lluvia medida. La rama `data-estaciones` del #283 ya la guarda: no hace falta otra captura | La de R5 |
| R1 | Meta: cada aclaración se resuelve con un dato, se dice una vez por panel o pasa a la ventana. Se queda a la vista la que cambia lo que alguien haría con el número | «que no es un aviso oficial lo dice el título del panel, no cada fila» |
| R2 | Causa de la repetición: cada fila armaba su propio rótulo («Fila de «Cómo amaneció» (criterio del tablero, no aviso)», «datos de ejemplo») aunque el panel ya lo decía | «lo de ejemplo se dice una vez por panel…» |
| R3 | Para la lluvia: publicar el puntaje de Brier (nadie lo lee sin explicación), solo «ya se comparó» (no dice si acierta) o cuántas veces pasó lo que dio por probable (elegida) | `test_la_cifra_de_lo_probable_a_mano` |
| R4 | Un pluviómetro es un punto y la celda, 28 km: la frase dice «en el pluviómetro». Una sola tormenta no es una medición: pide 5 días distintos y dice cuántos son | `test_una_sola_tormenta_no_da_la_cifra` |
| R5 | `medidas`, `comprueba` y `altas` en `verificacion.py`; `--estaciones` en `prospectiva.py`; `acierto.js`; `dias` y `altas`, opcionales, en el contrato | `test_la_corrida_guardada_se_compara_con_lo_que_midio_el_pluviometro` |
| R6 | Con los datos del 28 de diciembre, «Indicadores» baja de 3228 a 2953 px a 1440 de ancho y de 15485 a 14124 a 390, sin desborde a lo ancho | Medido a mano en Chromium |
| R7 | Se simuló: sin la rama, con otras columnas, con un texto en vez de milímetros y con otro `pluviometros.json`. El pronóstico sale igual y el registro lo avisa | `test_sin_lluvia_medida_o_con_otra_forma_el_pronostico_sale_igual` |
| R8 | Falta: ver la primera corrida de verdad cuando el #283 esté en `main`. El dengue tampoco dice en «Indicadores» cuánto acierta | — |

**Lo que se midió.** Del 22 al 27 de diciembre, cuando el modelo dio 60 % o más de pasar de 20 mm en los días 1 a 3 (76 % en promedio), pasó en el
pluviómetro 36 de cada 100 veces, en 1553 casos. El detalle y sus límites: [la prospectiva](../tablero/prospectiva.md).

**Lo que se queda, y por qué.** «Datos de ejemplo», porque son inventados. «No son avisos oficiales», una vez por panel, y «Modelo propio»,
«Criterio del tablero» y «Borrador» en la fila, porque sin eso un rojo parece del SENAMHI. «Atrasado», con su fecha.

## Decision red team

1. Con el rótulo solo en el título, alguien en un teléfono puede leer una fila sin haberlo visto. Trade-off T350: la fila conserva «Modelo propio» o «Criterio del tablero», y su ventana lo dice entero.
2. «36 de cada 100» puede leerse como que el modelo es malo, cuando parte es la diferencia entre una celda y un punto. Trade-off T351: la frase nombra el pluviómetro y los días medidos; el límite entero está en el documento.
3. Un pluviómetro trabado en cero contaría como un pronóstico errado. Fixed: `test_un_pluviometro_que_marca_cero_en_duda_no_cuenta_como_pronostico_errado`.
4. Seis días de una misma racha no representan la temporada. Trade-off T351: se dice cuántos días son y se recalcula en cada corrida con los últimos 30.
5. Si el archivo de estaciones cambia de forma, podría detener el pronóstico. Fixed: `test_sin_lluvia_medida_o_con_otra_forma_el_pronostico_sale_igual`.
6. Al quitar «Todavía no hay predicción con radar», alguien puede creer que la línea del satélite es la del radar. Does not apply: la fila se llama «Satélite, próximas horas» y su ventana dice que no es del radar.
7. En una fila atrasada ya no se lee el motivo. Does not apply: sigue la palabra «Atrasado» con su fecha, y el motivo está en la ventana («un dato atrasado lleva su etiqueta y su fecha…»).

## Costos

| T | Fecha | Decisión | Qué se pierde | Qué lo cambiaría |
|---|---|---|---|---|
| T350 | 2026-12-28 | Que no es un aviso oficial y que algo es de ejemplo se dice una vez por panel de «Indicadores», no en cada fila | En un teléfono, con el título fuera de la vista, la fila dice de quién es el criterio pero no que no es oficial | Si en la prueba con personas alguien toma una fila por un aviso |
| T351 | 2026-12-28 | El acierto de la lluvia se dice como cuántas veces pasó lo que el modelo dio por probable, desde 30 casos y 5 días | Mezcla el error del modelo con la diferencia entre una celda de 28 km y un punto, y al comienzo sale de una sola racha | Una lluvia medida por área, o una temporada entera de casos |
