# 2026-12-29 · El Tablero publicado, mirado en portátil, teléfono y sala

El PR 407 se publicó en la mañana del 29 de diciembre. Los 128 archivos de la página publicada son iguales a los de `main`. Se miró esa página
con los datos públicos de ese día y datos internos de ejemplo. Sin una cuenta, las respuestas que la piden se simularon.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Se leyeron las rondas del 28 y 29 de diciembre y los PR abiertos: ninguno toca estas cinco fallas | Las de abajo, que fallaban con la página publicada |
| R1 y R2 | Meta: lo que ya se había pedido (nada tapado ni cortado, el color con su fuente, el teléfono legible). Sin investigación nueva | `test_tablero_en_vivo_29dic.py` |
| R3 y R4 | Abajo | Abajo |
| R5 y R6 | Cinco arreglos, con las pruebas del Tablero | `test_tablero_en_vivo_29dic.py` |
| R7 | Si una institución agrega un nivel, su ventana usa la misma explicación que el globo: no hay un segundo texto que mantener | `test_la_ventana_de_un_numero_con_aviso_oficial_dice_de_quien_es_el_color` |
| R8 | Informe en la PR | Sin prueba: es un informe |

## Qué pasaba

| Falla | Arreglo | Prueba |
|---|---|---|
| Un número con luz roja oficial abría una ventana que decía «El equipo no tiene un corte para este número» | Dice «Aviso oficial», qué quiere decir ese color y quién lo dice | `test_la_ventana_de_un_numero_con_aviso_oficial_dice_de_quien_es_el_color` |
| Con el mouse en la «i», la explicación del número seguía abierta y tapaba las «i» de abajo | Sobre la «i» se cierra | `test_la_explicacion_de_un_numero_no_tapa_las_listas_de_los_demas` |
| En la sala, «Lo que viene» mostraba el título «Agravantes» sin nada debajo, y la otra pantalla los callaba porque «aquí van con su cifra» | Un renglón los nombra | `test_en_la_sala_los_agravantes_se_nombran_y_no_queda_un_titulo_solo` |
| Con el aviso «no se actualizan desde hace…», la página medía de 7 a 29 px más que la pantalla. En la sala nadie puede bajar | El aviso ocupa menos, y los cortos comparten renglón | `test_con_el_aviso_de_que_el_robot_callo_la_pantalla_entra` |
| En el teléfono, en Detalle, «Qué dice» medía 55 px de ancho y la fuente quedaba fuera de la pantalla | Cada lugar es una ficha | `test_en_el_telefono_cada_lugar_del_detalle_entra_con_su_fuente` |

## Rutas (R3)

1. **Agravantes en la sala, con su cifra, en la tercera columna.** Hay sitio hoy, pero no con dos medidas de texto largo.
2. **Nombrarlos en un renglón.** Elegida. Trade-off T460: de lejos no se lee la cifra; sigue en la portátil y en el teléfono.

En el teléfono, bajar la letra o dejar que la tabla se corra a un lado esconde la fuente o la hace ilegible; por eso van fichas.

## Lo que queda

- **T461:** las tablas de «Frente interno» en Detalle todavía se corren a un lado en el teléfono: tienen otras columnas y otro dibujo.
- La prueba del minuto medía que la tabla de lugares no volviera al comienzo al correrla a un lado. Esa tabla ya no se corre; ahora lo mide
  `test_el_minuto_no_devuelve_al_comienzo_una_tabla_que_se_corrio_a_un_lado`, en una que sí.
- Sin probar: una cuenta de verdad, Safari, Firefox, un televisor y un lector de pantalla.
