# «Cómo se conecta», ronda 2 de los pronósticos: qué modelo gana en el precio mayorista y en las toneladas

Precio en el mercado mayorista y toneladas que llegan a Lima, de cinco alimentos, de una a cuatro semanas. La lista de modelos, las reglas y las cifras están en
[pronostico.md](../tablero/cadenas/pronostico.md); las señales una por una, en [pronostico-senales.md](../tablero/cadenas/pronostico-senales.md).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Fallas pasadas que toca: elegir después de ver la nota, y dar por inútil una señal que la prueba no alcanzaba a ver | `test_no_se_dice_que_una_senal_no_ayuda_si_la_prueba_no_vio_a_la_que_si` |
| R1 | Hecho quiere decir: todos los modelos en los mismos 104 lunes, con lo que se sabía ese día, y una regla escrita que dice sola quién va al examen | `test_van_todos_ordenados_y_queda_anotado_cada_uno_con_los_lunes_que_llevan_nota` |
| R2 | Lo que dicen otros estudios y lo que se esperaba, en «Qué espero», antes de correr. Se esperaba poco en los precios de dos a cuatro semanas, y salió más | Sin prueba: es lectura |
| R3 | Lista cerrada, tres juegos de datos y qué cuenta como ganar, en commits anteriores a la primera nota | El historial de git |
| R4 | Abajo, en «Decision red team» | La de cada punto |
| R5 | 70 corridas, cada una en su archivo. Las notas se abrieron juntas cuando terminó la última. `pronostico_finalistas.py` corre el examen y no pone nota a nadie más | `test_cada_modelo_se_corre_solo_y_al_juntarlos_es_lo_mismo_que_correrlos_a_la_vez`, `test_dice_cuanto_gana_cada_finalista_y_no_pone_nota_a_nadie_mas` |
| R6 | 20 cambios malos a propósito en el programa del examen y en la `junta`, los 20 detectados; tres vivieron hasta que se agregó su prueba | `test_el_que_erra_casi_lo_mismo_que_la_regla_no_gana`, `test_calla_en_fin_de_anio_solo_si_ahi_su_rango_no_alcanza` |
| R7 | **Un error mío, visto después de abrir las notas:** la `junta` promediaba ocho modelos y no los cinco escritos. Se corrigió y se volvió a poner nota. Cambió el segundo finalista de los precios | `test_la_junta_es_de_los_cinco_propios_y_no_de_todo_lo_que_corrio` |
| R8 | En 2022 y 2023, `chronos-2-synth` falla 9,6 % menos que la regla simple en los precios y 7,2 en las toneladas; `toto-2`, 6,7 en los precios. Ninguna señal se ve en los precios, y en las toneladas no hay dato. Falta el examen, que corre la validación | `test_el_examen_son_los_150_lunes_que_nadie_miro_y_medio_anio_antes_sin_nota` |

### Decision red team

1. **Salió mejor de lo esperado, y eso suele ser una fuga del futuro.** `Fixed:` con 62 123 datos revueltos desde el 13 de marzo de 2023, los pronósticos de ese lunes salen idénticos en los tres finalistas. Ganan en los dos años, sin
   cualquiera de los cinco alimentos y sin sus cinco mejores lunes.
2. **Con 38 configuraciones, alguna gana por suerte.** `Accepted:` que la mejor de todas saque 9,6 % por azar pasa menos de 1 vez de 1000; 7,2 en las toneladas, 25 de 1000. Por eso van a un examen con lunes que nadie miró.
3. **Un modelo ya entrenado pudo haber visto estos precios.** `Accepted:` sus autores dicen que solo vio series inventadas, y eso no se puede comprobar desde aquí. A favor: su gemelo, que sí vio series públicas, pierde más que él.
4. **Nadie puede explicar en una línea lo que dice.** `Accepted:` se publica solo si aprueba, con su acierto al lado, y cada semana se compara con la regla simple, que lo reemplaza si deja de ganar.
5. **Las toneladas en fin de año.** `Gap:` su rango de 80 % contuvo 69 de cada 100, con 15 lunes. El calendario de feriados no alcanzó. La regla de la validación es no publicar esas semanas si en el examen no llega a 70.
6. **Corregir la `junta` después de ver las notas puede ser elegir con la respuesta.** `Accepted:` la definición estaba escrita el 31 de diciembre y la corrección le quita ventaja a un modelo nuestro. Quedan las dos cuentas en el registro.
7. **Depende de una página ajena para bajar los pesos.** `Gap:` la versión está fijada, pero si la página cae no hay modelo y sale la regla simple. Antes de publicarlo hay que guardar una copia donde la licencia lo permite.
