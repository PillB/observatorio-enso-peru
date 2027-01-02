# «Cómo se conecta», pronósticos: cómo saldrán las toneladas en la pantalla

El modelo de toneladas pasó su examen y todavía no lleva firma. Pide una biblioteca grande y 476 MB de pesos, que la ronda de cada tres horas no tiene. Aquí queda el camino de su sello a la pantalla, apagado. Cómo funciona está en
[pronostico.md](../tablero/cadenas/pronostico.md), «Los que todavía no salen».

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Falla pasada que toca: que una pieza que no siempre responde deje a la página sin lo que sí responde | `test_lo_que_dice_el_otro_sello_no_se_corre_ni_se_pone_en_la_pantalla_y_lo_demas_no_cambia` |
| R1 | Hecho quiere decir: con la firma sale lo sellado, cifra por cifra; sin ella no cambia nada de hoy | `test_sale_lo_que_dijo_el_modelo_y_no_la_regla_simple_que_va_a_su_lado` |
| R2 | El sello de los aspirantes ya trae los siete niveles, las cuatro semanas y de dónde parte: alcanza para la pantalla | `test_sale_lo_que_dijo_el_modelo_y_no_la_regla_simple_que_va_a_su_lado` |
| R3 | Se lee el sello en vez de correr el modelo otra vez: ocho rondas al día con 476 MB cada una no dirían nada nuevo | `test_hoy_esta_apagado_y_se_prende_con_el_archivo_de_la_regla_elegida` |
| R4 | Abajo, en «Decision red team» | La de cada punto |
| R5 | `pronostico_abasto.py`, el sello de los precios y la revisión de la página (K7) | `las toneladas no dicen cuánto se movieron, porque no llevan freno; un precio que no lo dice no se publica` |
| R6 | 12 cambios malos a propósito, los 12 detectados | `test_hasta_que_llegue_el_de_este_lunes_sigue_el_anterior_con_su_fecha` |
| R7 | Con el modelo nombrado en el archivo, el sello de los precios guarda lo mismo de antes y la pantalla solo pierde las toneladas de la regla simple | `test_lo_que_dice_el_otro_sello_no_se_corre_ni_se_pone_en_la_pantalla_y_lo_demas_no_cambia` |
| R8 | Falta el primer sello, el 4 de enero, y la firma. Prenderlo es cambiar el archivo de la regla elegida | `test_hoy_esta_apagado_y_se_prende_con_el_archivo_de_la_regla_elegida` |

### Decision red team

1. **Si no hay sello, lo viejo podría quedarse semanas.** `Fixed:` vale el del lunes anterior y no más; después sale vacío y el estado lo dice (`test_lo_de_hace_dos_lunes_no_se_queda_en_la_pantalla_y_se_dice`).
2. **Un sello que alguien tocó.** `Fixed:` no se publica ni se reemplaza por el anterior (`test_un_sello_roto_no_se_reemplaza_por_el_anterior`).
3. **Podrían salir dos pronósticos de lo mismo** si la validación baja el modelo a la regla simple. `Fixed:` en ese caso de aquí no sale nada (`test_si_la_validacion_lo_baja_a_la_simple_aqui_no_sale_nada`).
4. **Sin freno, un alimento agitado saldría igual.** `Accepted:` la validación lo miró por tramos y ninguno falla; el que quedó en 74 se vuelve a mirar con los sellos.
5. **El lunes, de 04:20 a 05:40, la pantalla mezcla dos lunes.** `Accepted:` cada pronóstico lleva su fecha.
