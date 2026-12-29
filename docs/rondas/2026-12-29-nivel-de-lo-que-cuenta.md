# 2026-12-29 · Una fila que cuenta lugares ya no los pone todos en el color del peor

**Pedido.** En «Detalle», la fila nacional de quebradas decía «Nivel 4 (rojo). 738 distritos». Se leía como 738 distritos en rojo.

**Causa.** `quebradas()` cuenta los distritos con aviso de cualquier color y les daba el texto del nivel más alto. La fila de estaciones de río
sobre su umbral (`_rios_en`) tenía la misma falla.

| Ronda | Qué se miró | Prueba |
|---|---|---|
| R1 | La capa del SENAMHI el 29 de diciembre a las 11:04 de Lima: 11 964 quebradas en 738 distritos | 152 en rojo, 271 en naranja y 315 en amarillo |
| R2 | El texto reparte los lugares por nivel; el color, el valor y el nivel de cada distrito no cambian | `test_la_fila_de_quebradas_no_pone_a_todos_en_el_color_del_peor` compara con una cuenta a mano de las filas archivadas |
| R3 | Lo mismo en ríos | `test_un_rio_en_nivel_0_con_dato_viejo_no_es_normal`: «1 en umbral naranja, 2 en umbral amarillo» |

**Después: hasta cuándo vale.** La otra cuenta avisó que el aviso, fechado el 28 y vigente hasta la 1 de la tarde del 29, parecía vencido porque la
pantalla solo decía «ayer». La capa trae el día en que empieza y no la hora en que termina. La hora sale de la línea de vigencia que el SENAMHI escribe en
estos avisos (`docs/mapa-alertas.md`), la misma con que ya se vencía. La fila del país y las de los departamentos dicen «Vale hasta el 29/12 a las 13:00»;
vencido, ya no lo dicen.

**Y dos ajustes.** De 13:00 a 14:00, mientras se espera el aviso nuevo, dice «Valió hasta», no «Vale». Y «ANCO_HUALLO», como lo escribe el SENAMHI,
ya tiene su código: contaba en el total y el mapa no lo pintaba.

**Mutación.** Con el texto del peor, como estaba antes, las dos pruebas caen.
