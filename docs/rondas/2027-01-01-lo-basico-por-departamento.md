# «Cómo se conecta», ronda 3 de los pronósticos: en qué departamentos subiría más lo básico

Cuánto costarán los alimentos básicos de 19 departamentos en las cuatro semanas que siguen contra las cuatro que terminaron. El diseño y todas las cifras están en
[pronostico-canasta.md](../tablero/cadenas/pronostico-canasta.md).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Fallas pasadas que toca: cambiar la regla después de ver la nota, y prometer una alerta que nadie midió | La de R4 |
| R1 | Hecho quiere decir: el cambio con su rango, y decir con cifras si la alerta de 10 % sirve o no | `test_un_aviso_bueno_le_gana_a_decir_siempre_la_frecuencia_y_uno_ciego_no` |
| R2 | En 2019 a 2021 el costo pasó de 10 % en 4 casos de 2506, y de cada punto de alza de la última semana quedó 0,6 | Sin prueba: es lectura |
| R3 | Candidatos, pérdida y qué cuenta como ganar, en un commit anterior a la primera nota (`72ed04c2`). La segunda ronda, igual (`git log` de la receta) | El historial de git |
| R4 | Abajo, en «Decision red team» | La de cada punto |
| R5 | `pronostico_canasta.py`. El costo de cada departamento entra como una serie más, y sirven la misma corrida, las mismas notas y el mismo rango | `test_la_fila_de_una_semana_compara_sus_cuatro_con_las_cuatro_de_antes_y_se_conoce_con_el_ultimo_precio` |
| R6 | 31 cambios malos a propósito, los 31 detectados; cinco vivieron hasta que se agregó su prueba. **Un error lo encontró la validación y no mis pruebas:** la ciudad del medio cambiaba si una ciudad entraba o salía. Una prueba mía ya lo rozaba, con el precio de hoy, y no miré si pasaba lo mismo en los otros tramos | `test_una_ciudad_que_entra_o_sale_no_cambia_el_costo` |
| R7 | Un precio que llega tarde atrasa solo las ocho semanas que lo usan. Con poca historia, se calla y dice cuánta falta | `test_un_precio_que_llega_tarde_atrasa_las_ocho_semanas_que_lo_usan_y_ninguna_mas`, `test_con_poca_historia_lo_dice` |
| R8 | `arboles` falla 6,5 % menos que la regla que se podría publicar. En el examen de la validación, 9,9 % menos en 150 lunes, aprobada hasta el 25 de enero. La alerta de 10 % no sirve y no se publica. Corre y se sella sola (`pronostico_canasta_sello.py`) | `test_correrlo_dos_veces_no_cambia_nada_aunque_los_datos_cambien` |

### Decision red team

1. **En la primera ronda nadie cumplió y se hizo otra.** `Accepted:` van dos rondas, con 16 configuraciones anotadas. La segunda cambió solo el ancho del rango, que era lo que fallaba, y se escribió antes de correrla.
2. **«Gana 6,5 %» depende del rival.** `Fixed:` contra la regla de menos pérdida, que no cumple los rangos, es 3,7 % y el intervalo toca el cero. La validación escribió contra quién se mide antes de abrir el examen. Se dicen las dos cifras.
3. **El mayorista ayuda solo porque son más columnas.** `Fixed:` con los alimentos cambiados de lugar la ayuda baja de 5,0 a entre 0,6 y 1,4 % (`test_girada_cada_alimento_lleva_el_mayorista_de_otro_y_el_puesto_no_cambia`).
4. **La persona preguntó quién pasará de 10 %, y no se contesta.** `Accepted:` se dice cuánto cambiaría y hasta dónde llega el rango. Una probabilidad que acierta menos que la frecuencia de antes sería peor que no darla.
5. **Seis departamentos no están.** `Gap:` sin precio reciente o sin kilos no hay costo que pronosticar. La pantalla los nombra.
6. **Los kilos son de 2025 y las notas, de 2022 y 2023.** `Accepted:` son los de la pantalla, que es lo que se quiere pronosticar. El costo mide precios, no lo que la gente dejó de comer.
7. **Los datos del futuro podrían colarse.** `Fixed:` con 245 973 filas cambiadas desde el 13 de marzo de 2023, ningún pronóstico de ese lunes se movió (`test_lo_que_se_publica_desde_ese_lunes_no_cambia_el_pronostico`).
8. **El modelo pasó su examen con datos que la ronda no guardaba.** `Fixed:` de los puestos, la ronda solo se quedaba con los de Lima, y el lunes los otros 18 departamentos habrían callado. Se vio al conectarlo, no en una prueba. Ahora el modelo y
   la ronda filtran con la misma función, `del_puesto` (`test_de_los_departamentos_solo_lo_basico_y_del_origen_solo_los_cinco`). Lo que queda: un modelo se ensaya con la carpeta que deja la ronda, no con la del laboratorio.
