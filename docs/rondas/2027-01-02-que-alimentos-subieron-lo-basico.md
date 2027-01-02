# «Cómo se conecta», comer lo básico: qué alimentos lo subieron más

Al lado de «de cada 100 soles, 118» faltaba decir qué lo subió. Lo pidió quien diseña y lo aceptó la validación, como suma y no como causa. La cuenta está en [pronostico-canasta.md](../tablero/cadenas/pronostico-canasta.md), «Lo que ya pasó va al lado».

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Falla pasada que toca: una cifra al lado de otra que no suman, porque salieron de dos cuentas | `test_nombra_a_los_tres_que_mas_agregaron_en_soles_y_no_a_los_que_mas_subieron_en_por_ciento` |
| R1 | Hecho quiere decir: de uno a tres nombres con sus soles, y con todos los alimentos da el `pct` que ya salía | `test_nombra_a_los_tres_que_mas_agregaron_en_soles_y_no_a_los_que_mas_subieron_en_por_ciento` |
| R2 | En soles y no en por ciento: el ajo puede subir el triple y casi no cambiar lo que se gasta | `test_los_soles_son_de_cada_100_de_las_cuatro_semanas_de_antes` |
| R3 | Se parte la misma cuenta por alimento, en vez de escribir otra | `test_el_que_no_tuvo_precio_antes_no_cuenta_como_que_subio` |
| R4 | Abajo, en «Decision red team» | La de cada punto |
| R5 | `pronostico_canasta_ya.py` y la revisión de la página (K17) | `los alimentos que más subieron lo básico van de uno a tres, en soles y de más a menos, y solo donde subió más de lo usual` |
| R6 | 21 cambios malos a propósito: 16 detectados a la primera, cuatro con una prueba nueva o en la de al lado, y uno mostró una condición que sobraba | `test_si_solo_subio_uno_nombra_a_uno`, `test_una_ciudad_que_entra_o_sale_no_cambia_el_costo` |
| R7 | Con los datos del 1 de enero salen en 13 de los 15 departamentos que hablan. La papa es la primera en 12; en Loreto, el plátano | `test_donde_no_subio_mas_de_lo_usual_no_nombra_a_nadie` |
| R8 | El campo es opcional: sin él la pantalla queda como estaba. La validación lo repitió con los precios crudos en los 13 departamentos y lo firmó como cuenta, con un cambio: nombrar solo al que agregó un sol o más | `test_si_antes_ya_subia_asi_tampoco_los_nombra` |

### Después de la revisión

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R9 | El tercer lugar cambiaba por céntimos: en el Callao, cebolla 0,3 o limón 0,6 según si ya estaba el precio del 30 de diciembre. Solo se nombra al que agregó un sol o más; si ninguno llega, no se nombra a nadie | `test_el_que_agrego_menos_de_un_sol_no_se_nombra` |

### Decision red team

1. **«Lo que más lo subió» puede leerse como una causa.** `Accepted:` dice qué alimento, no por qué subió. La frase es de quien diseña y la revisa la validación.
2. **Los tres nombrados no suman la cifra grande.** `Accepted:` en Piura suman 10 de 18. Decir «lo que más» no promete que sea todo.
3. **La papa saldría casi siempre primera.** `Accepted:` es la que más pesa en lo que se come y la que más subió este mes. Donde nada subió más de lo usual no se nombra a nadie.
