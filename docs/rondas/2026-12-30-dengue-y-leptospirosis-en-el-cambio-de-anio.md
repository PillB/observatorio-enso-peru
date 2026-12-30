# 2026-12-30 · Dengue y leptospirosis no se cortan ni se congelan en el cambio de año

**Pedido.** Que en enero las cifras de dengue y leptospirosis sigan diciendo de cuándo son, sin dar por completas semanas que no lo están.

**Causa.** La sala diaria del CDC solo muestra un año. Al pasar a 2027 deja de mostrar diciembre, y las últimas semanas de 2026 se quedaban con una
lectura a medio completar que la historia daba por completa a los 14 días. Además, la sala nueva no se usaba hasta tener dos semanas cerradas:
leptospirosis quedaba sin su dato semanal, y sin ninguno si tampoco respondía el PDF.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Dos rondas anteriores tocan lo mismo: la historia corta y cuánto se le pide al CDC. Lo que ya decía del cambio de año se conserva | `test_en_enero_diciembre_sigue_en_la_serie` |
| R1 | Meta: en enero ninguna cifra a medias pasa por completa, y cada una dice su fecha | `test_las_ultimas_semanas_de_2026_no_pasan_por_completas` |
| R2 | En la página del CDC, el 30 de diciembre: la diaria no deja elegir el año; la semanal de dengue trae de 2023 a 2026; una tabla sin casos llega como un error que lo dice | `test_una_tabla_sin_filas_llega_como_error_y_no_deja_esperando` |
| R3 | Una fecha de lectura por año daría por leída una semana que la edición nueva no trae: se guarda una por semana. Completar dengue con la sala semanal es mejor que dejarlo sin número | `test_la_sala_semanal_completa_diciembre_y_no_toca_lo_que_leyo_antes_que_la_diaria`, `test_una_semana_que_le_falta_a_un_departamento_no_cuenta_como_leida` |
| R4 | Equipo rojo: título de 2027 con la tabla de diciembre, tabla de enero vacía, edición semanal vieja, PDF caído | `test_diciembre_no_pasa_por_el_anio_nuevo`, `test_si_el_1_de_enero_la_tabla_nueva_viene_vacia_vale_la_de_diciembre`, `test_en_enero_una_semanal_atrasada_no_reemplaza_la_ultima_diaria_de_2026` |
| R5 | La última lectura de 2026 se guarda aparte y vale, con su corte, hasta que 2027 tenga una semana cerrada. A los 28 días, la semana que nadie completó va como «no se sabe» | `test_leptospirosis_no_se_queda_sin_dato_en_enero`, `test_a_los_28_dias_una_semana_que_nadie_completo_no_se_sabe` |
| R6 | Se rompió a mano cada regla nueva: 12 de 13 cambios hicieron fallar una prueba. El otro mostró que ordenar las lecturas sobraba, y se quitó | `test_tablero_serie.py`, `test_tablero_externo_salas.py` |
| R7 | Si el CDC no cambia de año a tiempo, o cambia el título, la lectura queda con su fecha y sale como atrasada a los 7 días | `test_si_en_enero_la_pagina_sigue_en_2026_vale_con_su_corte` |
| R7 | En GitHub fallaron 18 pruebas de pantalla: con la sala semanal sola, dengue estrenaba una historia que las otras enfermedades no tenían, y su cifra quedaba corrida. La semanal ahora solo completa la de la diaria | `test_la_semanal_sola_no_empieza_una_historia`, `test_las_cifras_van_a_plomo_y_nada_se_encima` |
| R8 | Se actualizó `docs/tablero/externo.md`; lo que se cede está abajo | Sin prueba: es documentación |

**Queda.** Hospitalizados y muertes por dengue, y leptospirosis, no tienen otra fuente de semanas de 2026: las que cierran desde el 19 de diciembre quedarán
sin número y el total desde noviembre no se dirá. Entre el 8 y el 16 de enero, más o menos, leptospirosis saldrá como atrasada. La página del CDC todavía no ha
cambiado de año: los casos de enero se probaron con la respuesta de diciembre recortada.
