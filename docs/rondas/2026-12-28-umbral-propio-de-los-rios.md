# 2026-12-28 · Un umbral de río que sale de cuándo se desbordó

El propietario pidió no quedarse con el rojo del SENAMHI: mirar cuándo se desbordó de verdad cada río y proponer un umbral mejor.
Método y cifras: [estaciones-y-rios.md](../estaciones-y-rios.md#una-propuesta-que-avisa-antes-que-el-rojo).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El documento ya comparaba cada rojo con sus desbordes, pero no proponía nada. En 8 de 19 estaciones el río se desbordó con menos agua que su rojo | `desbordes.json` del 28 de diciembre |
| R1 | Que cada estación con rojo en caudal lleve una propuesta con su origen y su confianza, sin tocar el rojo | `test_la_propuesta_siempre_es_mas_baja_que_el_rojo` |
| R2 | Tres formas de poner el umbral, comparadas a igual número de avisos y en años no vistos: parte fija del rojo, desbordes propios y caudal de retorno | `test_lo_que_se_elige_no_mira_los_anios_de_la_prueba` |
| R3 | Ninguna ganó con claridad a la parte fija. Elegida: el 90 %, que sale igual en los cuatro cortes | `test_a_igual_numero_de_avisos_ninguna_forma_le_gana_a_la_parte_fija` |
| R4 | Una revisión independiente (DOM, DSV y QRE) pidió cambios. Los seis valores por desborde visto no tenían margen y habrían avisado con el agua afuera. El total de desbordes dejaba fuera 45 que ningún umbral halla. No se decía lo que cuesta cada propuesta. Siete roturas a propósito no las veía ninguna prueba. Todo corregido | `test_la_propuesta_es_el_90_de_lo_que_desborda`, `test_un_desborde_sin_crecida_al_lado_cuenta_y_no_se_halla` |
| R5 | De 121 desbordes registrados en doce ríos, el rojo halla 34 con 197 avisos, y el 90 %, 48 con 288 | `test_las_cifras_publicadas_salen_del_estudio` |
| R6 | Contra los datos de hoy: 7 estaciones por un desborde visto, 35 por el rojo y 12 sin propuesta | `test_a_que_estaciones_les_pone_numero_un_desborde_visto` |
| R7 | T318. Con la media del día la ventaja sale mayor que con datos por hora, y no hay datos por hora con que medirlo | Sin prueba: falta el dato |
| R8 | Nadie lo ve todavía en el sitio. Volver atrás: revertir el commit | `test_el_documento_cumple_el_esquema_y_no_depende_de_la_hora` |

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T318 | 2026-12-28 | Se propone un umbral propio: el 90 % del rojo, o del menor desborde visto si fue con menos agua | 91 avisos más en doce ríos y 409 años de datos sumados. En La Capilla, 65 en vez de 23 sin hallar ningún desborde más. En 24 estaciones no se pudo comprobar, y en 5 no ayudó | Halla 14 desbordes más de 121, y el rojo oficial sigue a la vista | Con caudal por hora, cuando opinen los expertos, o si cambia un rojo |
