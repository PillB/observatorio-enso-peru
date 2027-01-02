# «Cómo se conecta», el pronóstico del lunes sin nadie delante

Sellar, repetir un lunes que ya pasó y comparar a los candidatos cada semana, sin preguntar nada y con la firma que se renueva sola. Cómo se usa está en [pronostico.md](../tablero/cadenas/pronostico.md).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Fallas pasadas que toca: una tarea que terminó con 0 sin haber hecho nada, y un archivo a medias que nadie notó | `test_si_se_niega_termina_con_cuatro_y_no_deja_nada`, `test_con_un_sello_que_alguien_toco_se_niega` |
| R1 | Hecho quiere decir: correrlo dos veces no cambia nada, repetir un lunes da lo mismo hasta la última cifra, y cada «no» dice por qué | `test_correrlo_otra_vez_no_cambia_el_sello_y_vuelve_a_dar_la_pantalla` |
| R2 | Con datos de verdad, el modelo del puesto calló en seis lunes de enero de 2025 y 2026: no hubo precios de los puestos | `test_en_la_pausa_de_enero_el_puesto_calla_y_sigue_lo_que_se_dijo_el_lunes_anterior` |
| R3 | Una sola lista de preguntas para la pantalla, el sello, la repetición y la competencia | `test_el_lunes_repetido_dice_lo_mismo_que_su_sello` |
| R4 | Abajo, en «Decision red team» | La de cada punto |
| R5 | `pronostico_cuestiones.py`, `pronostico_sello.py`, `pronostico_repite.py`, `pronostico_reentrena.py` | `test_repetir_un_tramo_es_igual_que_repetir_cada_lunes_y_no_mira_lo_que_vino_despues` |
| R6 | El 3 de junio de 2024, repetido con los archivos de hoy y con los que había ese día: las mismas 45 respuestas | `test_lo_sellado_recibe_la_misma_nota_que_ese_lunes_repetido` |
| R7 | Fuente atrasada, firma a medias, modelo bajado, firma retirada, índice empalmado otra vez y un día corregido | `test_un_archivo_de_firmas_roto_no_se_cambia_por_el_del_codigo`, `test_si_el_indice_cambia_de_nivel_o_la_fuente_corrige_un_dia_la_nota_del_sello_no_se_mueve` |
| R8 | En dos núcleos, un lunes entero y la competencia de 104 lunes caben en los 30 minutos del trabajo. Los tiempos, en [pronostico.md](../tablero/cadenas/pronostico.md) | `test_el_sello_trae_las_cuatro_del_puesto_que_cuenta_la_firma_que_se_renueva` |

### Decision red team

1. **Esperar a la pregunta que falta atrasaba a las otras sin ganar nada.** `Fixed:` un precio que se ve por primera vez el lunes no cuenta para ese lunes. Solo se espera por lo que se arregla en horas: un archivo o una biblioteca.
2. **Dejar en la pantalla lo del lunes pasado podría mostrar algo que ya se retiró.** `Fixed:` sigue solo si hoy vale la misma firma, con el mismo examen y ese alimento adentro
   (`test_lo_del_lunes_pasado_sigue_solo_si_hoy_calla_y_vale_la_misma_firma`).
3. **Con el archivo de firmas roto, usar la del código era más fácil.** `Accepted:` no: publicaría un retiro. Se pierde la pantalla de esa semana y se guardan los sellos.
4. **El primer lunes después de una pausa el modelo del puesto sigue callado,** porque mira dos semanas seguidas, aunque la regla simple ya podría responder. `Accepted:` es un lunes por pausa.
5. **Un alimento atrasado callaba a los cinco de su pregunta,** y a las tres semanas vencía la firma de los otros cuatro. `Fixed:` lo vio la validación. Calla solo el atrasado, y sigue una semana lo que se dijo de él.
   Las reglas simples de los otros cuatro tienen el mismo centro. El ancho lo corrigen los cinco juntos y el modelo del puesto aprende de los cinco, así que ahí cambian algo: menos de 5 % en la prueba
   (`test_a_los_otros_cuatro_solo_les_cambia_lo_que_se_aprende_de_los_cinco_juntos`). En los 287 lunes de julio de 2021 a diciembre de 2026 nunca faltó solo una parte: lo examinado y firmado no cambia.
6. **Si el robot no lee nada durante una semana, esa semana se pierde,** aunque el lunes ya tenga los precios. `Accepted:` contarlos obligaría a creerle a la fecha de la fuente y no a la de cuándo los vimos.
7. **Una regla que no va a la pantalla callaba a la que sí.** `Fixed:` falta ella sola en el sello, con su motivo (`test_una_regla_que_no_va_a_la_pantalla_y_calla_no_detiene_el_sello`).
