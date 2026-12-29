# 2026-12-29 · Lo que halló la batería completa con la edición publicada

Desde el PR 347 la batería entera corre después de publicar, con los datos del día. Cuatro corridas de esta madrugada fallaron
(52435629701, 52443921074, 52445782765 y 52452271012). Eran dos fallas del sitio y una de una prueba.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Boletín: los cuadros vencidos bajaban la opacidad con el texto y sus letras quedaban en 2,98 a 1 (el mínimo es 4,5). «Mi zona»: los focos de calor de un satélite decían «hasta ayer», como un aviso vencido | `test_axe_con_avisos` con un departamento vencido de cada nivel: 12 casos fallaban antes del cambio |
| R1 y R2 | Meta: que lo vencido se distinga y se lea, y que una detección no parezca un aviso. Sin investigación nueva: es la regla 1.4.3 de WCAG que ya se mide | `test_accesibilidad_axe.py` |
| R3 | Abajo | Abajo |
| R4 | Un aviso que sí venció no debe decir «detectado», y una detección que aún corre tampoco | `lo que un satélite ya detectó no se lee como un aviso vencido` |
| R5 y R6 | En el mosaico se aclara el fondo y no el texto. La tabla y la ficha dejan de aclararse: ya dicen «Venció…» | `test_axe_con_avisos` en mapa, mosaico y ficha, claro y oscuro, 390 y 1280 px |
| R7 | Un nivel nuevo sin su color aclarado queda con el fondo lleno y el texto del tema; la misma prueba lo mide | `test_axe_con_avisos` |
| R8 | Informe en la PR | Sin prueba: es un informe |

## Rutas (R3)

1. **Subir la opacidad hasta que el texto cumpla.** Con la opacidad necesaria, lo vencido casi no se distingue de lo vigente.
2. **Mezclar el color del nivel con el fondo y poner el texto en el color del tema.** Elegida.

## La prueba intermitente de Noticias

`test_a_filter_of_a_list_painted_before_the_map_keeps_the_view_in_the_address` falló en 3 de unas 8 corridas. La captura de la falla
muestra «Cargando el mapa de alertas…»: el mapa seguía armándose a los 5 segundos. El mapa se pide una sola vez, y con el procesador
16 veces más lento la dirección llega en 2 segundos en una máquina libre, así que no se reprodujo aquí. La causa probable es la carga de
la máquina, no la página. Se le dan 20 segundos a esa espera; lo que se comprueba no cambia. Si vuelve a fallar con ese plazo, la causa
es otra.

## Costo

En la tabla y en la ficha del Boletín, lo vencido se reconoce por su texto y ya no por verse más tenue.

## Después: una prueba del SINADEF que dependía de la red

En la corrida 52514563210 falló `test_la_segunda_corrida_del_dia_no_baja_otra_vez_el_mismo_archivo`, sin que el cambio probado tocara el
recolector: esperaba 1 682 026 bytes bajados y hubo 1 681 920. El lector cuenta las muertes mientras baja el ZIP y no pide su índice, que va
al final (189 bytes en ese archivo). Si la red entrega aparte los últimos 106, no se cuentan. La cuenta de muertes no cambia. La prueba nueva
corta el archivo en ese punto y falla con la condición anterior; las tres que pedían el peso exacto exigen ahora todos los archivos del ZIP,
con su índice como único margen.

## Después: el primer enlace de Noticias

La corrida 52525811250 falló en `test_items_link_to_live_source_and_archived_copy`: buscaba «Nota original» en la primera entrada, y ese día
la primera era un aviso hidrológico del SENAMHI, que solo existe como datos y enlaza bien a «Página del SENAMHI» y a sus datos. La página
estaba bien. La prueba mira ahora todas las entradas a la vista: cada una enlaza a su nota, o a la página de la institución y al archivo de
datos. Falla si a un aviso así le falta su archivo de datos o su página.
