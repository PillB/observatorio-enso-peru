# Las semanas de noviembre y diciembre, cuando la sala diaria del CDC empiece 2027

La sala diaria de dengue y leptospirosis solo muestra el año en curso. De los hospitalizados, las muertes y los confirmados por semana no hay otra fuente, y lo ya
leído solo estaba en la caché de la corrida. Además, en enero una tabla vacía salía como «0 hospitalizados».

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Se simuló el 4, 11 y 18 de enero y el 1 de febrero con solo filas de 2027, con y sin memoria. Con la tabla de hospitalizados vacía, el país daba 0, «vigente». Con una lista de ocho departamentos, el país bajaba sin aviso. Sin memoria, noviembre y diciembre no volvían | `test_si_en_enero_la_tabla_de_hospitalizados_viene_vacia_no_se_sabe_y_los_casos_siguen` |
| R1 | Se miró qué salas pierden semanas: solo la diaria. Las de diarreas, respiratorias y la semanal de dengue traen años anteriores, y los casos de leptospirosis los completa el Observatorio | `test_en_enero_leptospirosis_recupera_diciembre_y_su_total` |
| R2 | El CDC omite en la tabla al que no tiene casos: un cero y una falta se ven igual. Se midió en 2026 cuándo un cero es creíble: de 2 128 veces en que un departamento o el país tuvo 20 o más en cuatro semanas, en ninguna pasó las dos siguientes en cero. Con 10 o más, en 6 de 2 575 | `test_una_lista_corta_de_departamentos_en_enero_no_baja_el_total_del_pais` |
| R3 | Se comparó la copia con la lectura de la noche anterior, tabla por tabla: los mismos totales. La herramienta usa el lector y las comprobaciones de la corrida, no otros | `test_la_herramienta_escribe_lo_que_dijo_la_sala_y_nada_mas` |
| R4 | Que la copia tape una lectura más nueva, o que entre mientras la sala sigue en 2026 | `test_una_lectura_mas_nueva_que_la_copia_manda_y_en_2026_la_copia_no_entra` |
| R5 | Que la copia muestre a menos de 5 personas, o que se sepan restando | `test_en_la_copia_no_hay_un_departamento_con_menos_de_5_ni_sale_restando` |
| R6 | Mutación: 20 cambios en las reglas nuevas, y cada uno hace fallar una prueba. Cuatro sobrevivieron a la primera vuelta y se agregó lo que faltaba | `test_se_compara_con_las_cuatro_ultimas_semanas_completas_y_no_con_las_que_todavia_subian` |
| R7 | 2025 tuvo semana 53, del 28 de diciembre al 3 de enero; 2026 tiene 52. Una 53 por una fecha mal escrita caería en el domingo de la semana 1 de 2027 | `test_una_semana_53_en_2026_que_solo_tuvo_52_no_cuenta_ni_pisa_la_1_de_2027` |
| R8 | El mismo error estaba dentro del año: solo la tabla de casos cuidaba al que falta. Se corrigió junto | `test_en_el_mismo_anio_un_departamento_que_deja_la_tabla_de_hospitalizados_tampoco_pasa_a_cero` |
| R9 | El 1 de enero, a las 14:01, la sala seguía en 2026, con corte del 31 de diciembre. Se renovó la copia: dengue pasó de 216 741 a 221 281 casos en el año y leptospirosis de 25 468 a 25 632. Subieron sobre todo las semanas 50 a 52; algunas de octubre a diciembre bajaron, porque el CDC corrige lo ya notificado | `test_en_la_copia_no_hay_un_departamento_con_menos_de_5_ni_sale_restando` |

Las pruebas de enero usaban los números de enero de 2026, de otra época del brote. Ahora la semana 1 de 2027 lleva los de la 46 de 2026.

## Decision red team

La decisión: una copia pequeña en el repositorio, que solo llena lo que falta, y «no se sabe» cuando falta quien venía teniendo.

Otras rutas:

- Confiar en la caché de la corrida: se borra sola si nadie la usa o si se llena el espacio, y en enero no hay de dónde rehacerla.
- Una rama de datos que se escriba sola, como `data-dengue`: sirve para algo que cambia cada día. Esto se congela en unos días.
- Tomar cualquier tabla vacía de enero como «no se sabe»: en leptospirosis hay semanas sin ninguna muerte, y ese cero es cierto.
- Pedir que estén los 25 departamentos: varios pasan semanas sin ningún caso, y la lectura no se usaría casi nunca.

| N.º | Qué se eligió | Qué cuesta | Por qué |
|---|---|---|---|
| T1051 | Las semanas 50 a 52 de la copia se leyeron antes de completarse | Si la sala pasa a 2027 sin otra lectura, sus hospitalizados y muertes quedan sin dato a los 28 días de cerradas. Los casos se completan con la sala semanal y el Observatorio | Un número a medias parecería una baja |
| T1052 | Al que falta se le busca desde que la semana 1 lleva siete días cerrada, el 16 de enero | Del 4 al 15, una lista corta deja bajo el total desde noviembre, que ya dice «puede subir». En la simulación, de 2 a 4 % | El 30 de diciembre la 51 llevaba cuatro días cerrada, y Callao (leptospirosis) y Cusco (hospitalizados de dengue) seguían en cero con más de 20 en las cuatro anteriores |
| T1053 | Si a los casos les falta un departamento, no se usa toda la lectura | Los demás departamentos siguen con la fecha anterior hasta que vuelva | El total del país estaría mal, y es lo que más se lee |
| T1054 | El límite de 20 sale de un solo año | Un departamento que de verdad pase a cero en enero dejaría su tabla «no se sabe» hasta su primer caso | Se prefiere decir que falta a dar un cero falso; el aviso nombra a cuál le falta |

**Lo que no se sabe.** Qué mostrará la página los primeros días de enero: puede seguir con 2026 unos días, y entonces conviene renovar la copia.
