# «Cómo se conecta», ronda 5 de los pronósticos: ¿saber cómo viene El Niño ayuda a pronosticar seis o nueve meses antes?

La persona preguntó qué pasa si este El Niño dura todo 2027. Aquí se contesta una parte: si con el pronóstico del ENFEN se puede decir cuánto se cosechará, llegará a Lima o costará. **No se puede.** El diseño, los límites y las cifras están en
[pronostico-nino.md](../tablero/cadenas/pronostico-nino.md).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Fallas pasadas que toca: decir «no ayuda» con una prueba que no habría visto nada, y dejar que un modelo mire lo que ese día no se sabía | `test_nada_de_lo_que_se_supo_despues_mueve_el_pronostico`, `test_se_ve_un_dano_grande_y_uno_que_no_existe_no_pasa` |
| R1 | Hecho quiere decir un sí con examen, o un no que diga también qué daño se habría alcanzado a ver | `test_los_cuatro_limites_son_los_que_se_escribieron` |
| R2 | El precio mayorista no sirve: no hay 2015 ni 2016. El BCRP da la cosecha por mes desde 2007 y el precio de la comida desde 1992 | `test_el_bcrp_se_lee_por_nombre_aunque_venga_en_otro_orden` |
| R3 | Primero con el índice que de verdad hubo, que es más de lo que puede saber el ENFEN. Si ni así gana, no se juntan los comunicados de diez años. Reglas en un commit anterior a los datos (`a71392a78`) | El historial de git |
| R4 | Abajo, en «Decision red team» | La de cada punto |
| R5 | `pronostico_nino.py`: tres modelos contra tres reglas simples, en 58 meses de tres El Niño | `test_si_el_calor_quita_cosecha_saberlo_gana_y_si_no_la_quita_no` |
| R6 | 24 cambios malos a propósito. Tres vivieron al principio: el mes parecido que aún no se conocía, la época del año, y un mes menos para aprender. Se agregó la prueba de cada uno | `test_el_mes_mas_parecido_no_se_usa_si_ese_dia_todavia_no_se_conocia`, `test_los_parecidos_son_de_esa_epoca_del_anio` |
| R7 | Las series se leen por su nombre y no por su orden, que el BCRP cambia. Si falta una, se detiene y dice cuál | `test_el_bcrp_se_lee_por_nombre_aunque_venga_en_otro_orden` |
| R8 | Ninguno de los 24 intentos llega a 5 %, y 21 fallan más que la regla simple. No se publica ningún pronóstico a seis ni a nueve meses | `test_el_examen_mira_las_tres_ventanas_y_cada_una_con_su_nombre` |

### Decision red team

1. **Con tan poca historia, «no gana» era lo esperable.** `Accepted:` se puso daño a propósito en las series de verdad. Solo uno de 30 % por grado se vería, y una de cada tres veces. El «no» es sobre el pronóstico, no sobre el daño, y así se dice.
2. **La primera versión del modelo no servía ni con el daño puesto a mano.** `Fixed:` antes de abrir los datos, las series inventadas mostraron que medía el calor sin descontar el de los años con que se dice lo usual
   (`test_si_el_calor_quita_cosecha_saberlo_gana_y_si_no_la_quita_no`).
3. **Tres modelos, cuatro preguntas y dos plazos: alguno gana por azar.** `Fixed:` tiene que ganar en los dos plazos, no perder en ninguna ventana y ganarle al índice de otros 70 años. Con daño cero no pasó ninguno en 14 veces.
4. **Se miró cultivo por cultivo después de ver el resultado.** `Accepted:` está dicho, y tampoco pasó ninguno.
5. **El mango se sabe que sufre con el calor de su floración, y aquí no sale.** `Gap:` se cuenta el calor de los cinco meses hasta la cosecha, y el mango florece antes. No es de los alimentos de la pantalla.
6. **En 2026 el índice llegó a 5,1 y desde 2007 no había pasado de 2,9.** `Accepted:` es justo el caso que se quería pronosticar, y es donde peor falla el precio de la comida.
