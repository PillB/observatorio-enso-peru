# 2026-12-29 · Una fila que cuenta lugares ya no los pone todos en el color del peor

**Pedido.** En «Detalle», la fila nacional de quebradas decía «Nivel 4 (rojo). 738 distritos». Se leía como 738 distritos en rojo.

**Causa.** `quebradas()` cuenta los distritos con aviso de cualquier color y les daba el texto del nivel más alto. La fila de estaciones de río
sobre su umbral (`_rios_en`) tenía la misma falla.

| Ronda | Qué se miró | Prueba |
|---|---|---|
| R1 | La capa del SENAMHI el 29 de diciembre a las 11:04 de Lima: 11 964 quebradas en 738 distritos | 152 en rojo, 271 en naranja y 315 en amarillo |
| R2 | El texto reparte los lugares por nivel; el color, el valor y el nivel de cada distrito no cambian | `test_la_fila_de_quebradas_no_pone_a_todos_en_el_color_del_peor` compara con una cuenta a mano de las filas archivadas |
| R3 | Lo mismo en ríos | `test_un_rio_en_nivel_0_con_dato_viejo_no_es_normal`: «1 en umbral naranja, 2 en umbral amarillo» |

**Mutación.** Con el texto del peor, como estaba antes, las dos pruebas caen.
