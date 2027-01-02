# «Cómo se conecta», pronósticos: el rango mayorista que se ensancha el mismo lunes del salto

Después de un salto, el rango de 80 % contenía 61 de cada 100 en los cinco alimentos, y por eso calla. Quien cuida los métodos ideó un ancho que mira el salto y pasó el examen de la validación. Aquí entra al programa, apagado hasta su
firma. Cómo funciona está en [pronostico.md](../tablero/cadenas/pronostico.md), «Cuando el precio saltó en los últimos días».

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Falla pasada que toca: lo que se publica no es lo que se examinó, porque al pasarlo a limpio cambió algo | `test_su_ancho_aprende_desde_diciembre_de_2019_y_el_de_siempre_no_cambia` |
| R1 | Hecho quiere decir: los mismos anchos que el programa examinado, lunes por lunes, y nada distinto en la pantalla hasta la firma | `test_un_lunes_de_2020_sin_respuesta_se_salta_como_en_el_examen` |
| R2 | Se leyó el programa examinado línea por línea: solo usa casos ya resueltos ese lunes | `test_no_usa_nada_que_ese_lunes_no_se_conocia` |
| R3 | Es una regla con su propio nombre, `ultimo-dia+salto`, y no un cambio dentro de la otra: la firma dice cuál vale | `test_la_regla_que_mira_el_salto_lleva_rango_hasta_cinco` |
| R4 | Abajo, en «Decision red team» | La de cada punto |
| R5 | `pronostico_rango_salto.py`; los límites de 2 y 5 van con la regla; el sello guarda las dos | `test_guarda_lo_que_respondio_cada_regla_en_cada_alimento_publicada_o_no` |
| R6 | 27 cambios malos a propósito: 26 detectados a la primera y el otro con una prueba más exigente | `test_un_lunes_de_2020_sin_respuesta_se_salta_como_en_el_examen` |
| R7 | De 2019 a 2023, los cinco alimentos dan el mismo ancho hasta la undécima cifra. En otros 23, un solo alimento se aparta: en 14 de sus lunes el último día sin precio cuenta distinto en la medida del salto | `test_despues_de_un_salto_contiene_lo_que_dice_y_el_de_siempre_no` |
| R8 | El 4 de enero, con la regla nueva, sale lo mismo que con la de hoy: callaría el limón y cambiarían poco tres rangos. Falta la firma de la validación | `test_en_la_pantalla_el_freno_sigue_midiendo_con_el_rango_de_siempre` |

### Decision red team

1. **Con el rango más ancho, el freno dejaría pasar más.** `Fixed:` el freno se mide con el ancho de siempre (`test_el_freno_se_mide_con_el_rango_que_no_mira_el_salto`).
2. **Un precio que falta en 2020 podría dejar sin pronóstico a una semana de 2027.** `Fixed:` ese lunes se salta, como en el examen.
3. **Un rango ancho puede no servirle a nadie.** `Accepted:` dice lo que no se sabe, y contiene 85 de cada 100. Por encima de 5 calla.
4. **En el puesto el mismo arreglo no alcanzó.** `Accepted:` contuvo 72 de cada 100, y ahí se sigue callando desde 2.
