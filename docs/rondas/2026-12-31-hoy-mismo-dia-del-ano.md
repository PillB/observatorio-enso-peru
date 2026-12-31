# «Hoy» frente al año pasado es ese día, no el promedio de la semana

El 31 de diciembre se unió #569 sin su non-browser. Al correr esa suite apareció el registro de la unión, sin la tabla de R0 a R8. La misma lectura halló que «Hoy» promediaba tres días a cada lado del mismo día de la semana.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | La papa de Puno en «Hoy» decía +56 % en un año y el mismo día daba +65 %. La flecha, el combustible y el control por distrito pasaron sus pruebas | `test_hoy_en_un_ano_es_ese_dia_y_no_el_promedio_de_los_vecinos` |
| R1 | La columna «Año» de «Hoy» tiene que ser el mismo día de la semana, como el resto del Tablero (364 días) | `test_hoy_en_un_ano_es_ese_dia_y_no_el_promedio_de_los_vecinos` |
| R2 | [ILO CPI manual](https://ilostat.ilo.org/methods/concepts-and-definitions/description-consumer-price-index/) y la ronda del 29-12: un año antes es el mismo día, no una mezcla de domingo y martes. En la papa y el limón del 30-12, 20 de 46 ciudades cambiaban y ninguna se salvaba: el día exacto siempre estaba | `test_hoy_en_un_ano_es_ese_dia_y_no_el_promedio_de_los_vecinos` |
| R3 | La otra ruta, el día más cercano dentro de tres, también callaría un día distinto. Se rechazó: sin decirlo, es una cifra de otro día | `test_si_falta_ese_dia_del_ano_pasado_no_se_toma_el_de_al_lado` |
| R4 | Que falte el día y se lea como cero; que el periodo (no el año) deje de ser «el último precio frente al anterior»; que Lima en toneladas ya estuviera bien y se rompa; que el promedio de variedades se mueva; que otra comida quede con la cifra vieja | `test_hoy_es_el_ultimo_precio_frente_al_anterior_y_uno_de_hace_dias_no_es_hoy` |
| R5 | Se quitó la ventana de ±3 días. El comentario ya decía «el mismo día» y el código no lo hacía | `test_hoy_en_un_ano_es_ese_dia_y_no_el_promedio_de_los_vecinos` |
| R6 | Mutación: volver a abrir ±3 días hace fallar la prueba (10 frente a 5 deja de ser +100 % y pasa a −20 %). La foto publicada se rehízo con esta cuenta para la papa y el limón, que son los que tienen el año archivado | `test_lo_publicado_es_lo_que_da_este_calculo` |
| R7 | Si el SIEA deja de traer ese día, la columna queda en «sin dato» y no en el promedio de al lado | `test_si_falta_ese_dia_del_ano_pasado_no_se_toma_el_de_al_lado` |
| R8 | Los demás alimentos de la foto siguen con el promedio ancho hasta que corra `python -m tools.alimentos_periodos`: el archivo solo guarda papa y limón del año pasado | Sin prueba: no hay filas de 2025 de los otros alimentos en el repositorio |

## Revisión en contra

| Qué puede salir mal | Qué se hizo |
|---|---|
| Promediar la semana tapa un salto de un día | Fixed: `test_hoy_en_un_ano_es_ese_dia_y_no_el_promedio_de_los_vecinos` |
| Tomar el día de al lado cuando falta el exacto, sin decirlo | Fixed: `test_si_falta_ese_dia_del_ano_pasado_no_se_toma_el_de_al_lado` |
| Que «el último frente al anterior» deje de ser el cambio del periodo | Does not apply: ese cambio no usa la ventana del año. `test_hoy_es_el_ultimo_precio_frente_al_anterior_y_uno_de_hace_dias_no_es_hoy` |
| Que las toneladas de Lima, que ya comparaban el mismo día, se muevan | Does not apply: `a_lima` no usaba ±3. `test_lo_que_entra_a_lima_en_un_dia_se_compara_con_el_mismo_dia_de_la_semana` |
| Que la foto de los otros alimentos siga mal hasta la próxima bajada | Gap: solo papa y limón tienen 2025 en el archivo. El programa que baja el SIEA ya usa la cuenta nueva |
