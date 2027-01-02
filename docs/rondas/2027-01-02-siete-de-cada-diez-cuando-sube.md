# «Cómo se conecta», el puesto: 7 de cada 10 cuando el alimento viene subiendo

El rango del puesto promete 8 de cada 10. La validación midió que, en los alimentos que llevaban cuatro semanas subiendo, contuvo 71 de cada 100. La dirección decidió decir la cifra de verdad mientras no haya un rango mejor. Cómo funciona está en
[pronostico.md](../tablero/cadenas/pronostico.md), «Cuando el alimento viene subiendo».

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Falla pasada que toca: un promedio que cumple y esconde el caso en que no | `test_solo_el_que_viene_subiendo_y_con_el_modelo_que_se_midio` |
| R1 | Hecho quiere decir: el documento trae la cifra solo en el que viene subiendo, y los demás no cambian | `test_el_que_viene_subiendo_dice_cuanto_contuvo_ahi_su_rango_y_el_que_calla_no` |
| R2 | La definición es la que escribió la validación antes de mirar, no otra parecida | `test_cuanto_viene_en_veces_lo_que_suele_cambiar_y_con_signo` |
| R3 | La cifra vive en un archivo aparte de la firma, con el nombre del modelo: la firma se renueva sola y no mide fases | `test_solo_el_que_viene_subiendo_y_con_el_modelo_que_se_midio` |
| R4 | Abajo, en «Decision red team» | La de cada punto |
| R5 | `pronostico_fase.py`, `pronostico_fase.json` y la revisión de la página (K7) | `el que viene subiendo dice cuánto contuvo su rango en ese caso, en cuántos y desde cuándo` |
| R6 | 10 cambios malos a propósito: 8 detectados a la primera y 2 con pruebas más exigentes | `test_lo_usual_no_cuenta_el_cambio_de_hoy` |
| R7 | En 1 040 casos de 2022 y 2023, del puesto y del mayorista, da lo mismo que el programa de la validación, sin diferencia. Con los datos del 1 de enero, de los del puesto que salen el lunes solo lo llevaría la cebolla | `test_si_la_ultima_semana_no_tiene_precio_se_mira_la_ultima_que_tuvo` |
| R8 | Falta que quien diseña lo escriba en la pantalla y que la validación firme la frase | `el que viene subiendo dice cuánto contuvo su rango en ese caso, en cuántos y desde cuándo` |

### Decision red team

1. **Decir «7 de cada 10» puede sonar a que el pronóstico empeoró.** `Accepted:` es la misma cuenta, dicha donde falla. Callarlo sería prometer de más.
2. **Podría salir por azar.** `Accepted:` con 12 miradas se espera una así por suerte. La validación le cree porque en 2022 y 2023 dice lo mismo y falla siempre hacia arriba.
3. **Entre 75 y 80 nadie avisa.** `Accepted:` la regla de aprobar es de 75 a 85; avisar por menos sería avisar del ruido.
4. **Si el modelo se baja a la regla simple, el aviso desaparece.** `Accepted:` a la simple no se la midió por fase. Queda dicho en la página de métodos.
