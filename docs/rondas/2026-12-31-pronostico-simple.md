# «Cómo se conecta», ronda 1 de los pronósticos: la vara que hay que superar

El banco de pruebas, las reglas simples y el primer pronóstico de precios y toneladas de cinco alimentos en Lima, a cuatro semanas. Ningún modelo complejo tiene nota
todavía con datos reales. El diseño está en [pronostico.md](../tablero/cadenas/pronostico.md).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Fallas pasadas que toca: un rango que prometía más de lo que cumplía, y elegir un método después de ver cuál ganó | `test_el_ancho_no_usa_fallas_que_ese_lunes_no_se_conocian` |
| R1 | Hecho quiere decir: con lo sabido cada lunes y nada más, un pronóstico cuyo rango de 80 % contiene de 75 a 85 de cada 100 | `test_cambiar_todo_lo_publicado_desde_ese_lunes_no_mueve_el_pronostico` |
| R2 | En precios agrícolas de la India, los modelos entrenados perdieron contra repetir el último precio ([Charan y otros, 2026](https://arxiv.org/pdf/2612.05503)). Con medias, el último día es mejor referencia que la última media ([RBA, 2025](https://www.rba.gov.au/publications/rdp/2025/2025-09/introduction.html)). Un rango puede corregirse solo ([Gibbs y Candès, 2021](https://arxiv.org/abs/2106.00170)) | Sin prueba: es lectura |
| R3 | Tres formas de corregir el rango, escritas antes de correrlas. Gana la más simple, por la regla también escrita antes | `test_se_elige_el_de_menos_perdida_entre_los_que_cumplen` |
| R4 | Abajo, en «Decision red team» | La de cada punto |
| R5 | `series.py` y los módulos `pronostico_*.py`. De los archivos al JSON de la pantalla en 6 segundos | `test_lo_que_sale_pasa_la_revision_de_la_pagina` |
| R6 | 44 cambios malos a propósito, los 44 detectados. Seis vivieron al principio y uno destapó un error de verdad: de dos versiones de un mismo día valía la de mayor valor, no la última publicada. La validación desordenó el futuro con su propio ruido y el pronóstico salió idéntico | `test_una_correccion_a_la_baja_vale_aunque_venga_antes_en_el_archivo` |
| R7 | Otras columnas, un valor vacío, una fecha imposible, una fila repetida o un alimento que falta detienen la lectura y dicen dónde | `test_un_archivo_que_no_sirve_dice_por_que` |
| R8 | Examen de la validación: precio firmado (81,3 de cada 100), toneladas rechazadas (87,3). Falta la nota de los modelos y la corrida de cada lunes | `test_la_firma_trae_la_nota_del_examen_y_no_la_de_la_eleccion` |

**Dos correcciones fallidas antes de la buena.** La primera estiraba el rango con todos los errores anteriores por igual: pasó de 73,0 a 73,1. Los movimientos crecen con los años, y
promediar los de antes se queda corto. La segunda la hizo quien coordina, y cumple con más pérdida.

**Un rango para un alimento muy movido.** Cuatro formas escritas antes, elegidas con otros 23 alimentos. Una pasa (`reciente+corrige`), también el examen, y sirve hasta 2,5 veces; la mejor con los 23 se cae por medio punto en el limón.

### Decision red team

1. **El rango cumple por 1,3 puntos.** `Fixed:` en el examen contuvo 81,3, y una firma no salva a uno que no cumple (`test_sin_firma_o_sin_cumplir_no_se_publica_y_una_firma_no_lo_salva`).
2. **Un salto de un día para otro queda fuera de cualquier rango.** `Accepted:` el limón pasó de 2,01 a 5,54 soles entre el 29 y el 30 de diciembre de 2026, y el pronóstico del 28 partía de 1,46. Ninguna regla que solo mira
   el precio lo ve venir. La pantalla mostrará ese precio encima del pronóstico y dirá que cayó fuera.
3. **El índice cambia de nivel cada año con datos de después.** `Fixed:` multiplicar una serie por tres multiplica su pronóstico por tres (`test_una_serie_por_tres_da_el_pronostico_por_tres`).
4. **Dos que anotan a la vez pierden filas.** `Fixed:` un archivo nuevo por corrida (`test_ocho_que_anotan_a_la_vez_no_se_borran_entre_si_ni_tocan_lo_que_ya_estaba`).
5. **Aprobar en promedio no dice nada de un alimento que hoy se mueve más que nunca.** `Fixed:` la papa tenía firma y su rango llevaba 20 de cada 100. Ahora se frena sola
   (`test_con_firma_tampoco_va_un_alimento_que_se_mueve_mas_de_lo_probado`).
6. **La firma podría durar más que la regla.** `Fixed:` una prueba guarda lo que respondía el código firmado (`test_el_pronostico_firmado_sigue_siendo_el_que_se_firmo`).
7. **Un rango ancho podría tapar lo que no se probó.** `Fixed:` por encima de 2,5 veces no hay pronóstico (`test_el_limon_que_viene_saltando_sale_con_rango_ancho_o_sin_rango_y_los_demas_igual`).
8. **Todo se probó con semanas ya conocidas.** `Gap:` cada lunes se sella el pronóstico antes de que existan sus precios, desde el 4 de enero (`tests/test_cadenas_pronostico_sello.py`). Faltan esas semanas.
9. **El atraso de publicación es supuesto.** `Accepted:` la fuente parece ir un día más rápido, así que la prueba es algo más difícil que la vida real.
