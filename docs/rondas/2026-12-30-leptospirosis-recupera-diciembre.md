# 2026-12-30 · Leptospirosis no pierde su total desde noviembre en enero

**Pedido.** Que el total desde el 1 de noviembre no desaparezca a mediados de enero. La ronda del cambio de año dejaba sin número las semanas de diciembre
que nadie volvía a leer: era honesto, pero sin ellas no hay total.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Es lo que quedó abierto en la ronda del cambio de año. El cierre del año de dengue ya baja libros del mismo Observatorio: se usa su diálogo | `test_al_observatorio_se_le_pide_leptospirosis_y_dengue_sigue_igual` |
| R1 | Meta: el 25 de enero, las semanas de diciembre con su número y el total entero | `test_en_enero_leptospirosis_recupera_diciembre_y_su_total` |
| R2 | El Observatorio del CDC trae leptospirosis por departamento y semana. Edición del 16 de diciembre: en el país, de la semana 39 a la 46, 0,3 % de diferencia con la sala diaria | `test_la_hoja_se_lee_hasta_la_ultima_semana_publicada`, con la hoja de Loreto |
| R3 | Otras rutas: un total «al menos» (el CDC también corrige hacia abajo) o un total que termina el 12 de diciembre (en febrero ya no dice nada). Se eligió completar el dato | Sin prueba: es la comparación que decide |
| R4 | Equipo rojo: libro sin un departamento, sin una semana o sin un número; edición que no cuadra con lo leído; Observatorio caído | `test_un_hueco_no_es_un_cero`, `test_un_observatorio_que_no_cuadra_con_lo_leido_no_se_usa_y_se_avisa`, `test_si_no_responde_se_dice_y_la_memoria_del_boletin_queda` |
| R5 | `tools.lepto_cierre`, en la corrida lenta de cada día. Una edición se baja una vez, y con el año completo ni se mira la página | `test_solo_se_baja_una_edicion_que_haga_falta`, `test_una_edicion_rota_no_borra_la_anterior_ni_se_baja_dos_veces` |
| R6 | Once cambios a mano, uno por regla: cada uno hizo fallar una prueba | `test_tablero_lepto_cierre.py` |
| R6 | Contra el CDC, los 25 libros: solo 7 departamentos pasaban, porque una semana sin casos viene igual que una que no se publica. Con la hoja de Tacna se corrigió. Los 25 suman 22 274 casos, lo mismo que el libro del país | `test_una_semana_sin_casos_es_un_cero_y_no_un_hueco` |
| R6 | La revisión automática del PR halló dos fallas. Una edición de fines de enero sin las últimas semanas daba el año por completo y no se pedía otra: ahora se cuentan las semanas. Y una lectura que no cuadra solo quedaba en el registro: ahora es un evento con código, que abre una incidencia | `test_solo_se_baja_una_edicion_que_haga_falta`, `test_un_observatorio_que_no_cuadra_con_lo_leido_no_se_usa_y_se_avisa` |
| R6 | Al unir la cifra «del 1 de noviembre a hoy» de `ext_a_hoy`: también vuelve, pero sin cuántos están confirmados, que el Observatorio no da | `test_el_total_hasta_hoy_vuelve_pero_no_cuantos_estan_confirmados` |
| R7 | Si el Observatorio no se actualiza en enero, la semana sigue como «no se sabe» hasta que lo haga | `test_sin_el_observatorio_esa_semana_no_se_sabe` |
| R8 | Se actualizó `docs/tablero/externo.md` | Sin prueba: es documentación |

**Queda.** Hospitalizados y muertes, de dengue y de leptospirosis: el Observatorio solo da casos, y su total desde noviembre no se dirá desde mediados de enero. No se sabe cada
cuánto se actualiza el Observatorio: la última edición es del 16 de diciembre.
