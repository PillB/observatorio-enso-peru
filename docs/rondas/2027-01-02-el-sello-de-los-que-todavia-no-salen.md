# «Cómo se conecta», pronósticos: el sello de los modelos que todavía no salen

Las toneladas tienen un modelo que pasó su examen y el precio mayorista ninguno. Los dos necesitan semanas selladas: uno antes de salir y el otro para poder entrar.
Cómo funciona está en [pronostico.md](../tablero/cadenas/pronostico.md), «Los que todavía no salen».

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Falla pasada que toca: una pieza nueva que al fallar se lleva lo que ya funcionaba | `test_el_que_no_responde_ese_lunes_no_se_sella_con_la_cifra_de_la_regla` |
| R1 | Hecho quiere decir: cada lunes queda un archivo que nadie reescribe, con cada aspirante al lado de la regla a la que tiene que ganarle | `test_cada_aspirante_queda_al_lado_de_la_regla_a_la_que_tiene_que_ganarle` |
| R2 | Se copió de los dos sellos que ya había: la hora, la huella, el martes como último día y el código sin cambios | `test_correrlo_dos_veces_no_cambia_nada_y_uno_tocado_no_vale` |
| R3 | En otro trabajo de GitHub y no en la ronda: pide 476 MB de pesos y una biblioteca grande | `test_every_workflow_is_listed_with_its_schedule_in_utc_and_lima` |
| R4 | Abajo, en «Decision red team» | La de cada punto |
| R5 | `pronostico_aspirantes.py`, su programa de cada lunes y su lista de versiones | `test_con_la_historia_que_guardo_la_ronda_sella_este_lunes` |
| R6 | 21 cambios malos a propósito: 17 detectados a la primera y los otros cuatro con una prueba nueva cada uno | `test_haber_callado_un_lunes_de_antes_no_le_quita_el_de_hoy`, `test_el_lunes_es_el_de_lima_y_no_el_de_la_maquina` |
| R7 | En el ensayo, las causas del precio llevaban la fecha de la semana que empieza, y el sello se negaba como si ya hubiera precios de esa semana. Ahora mira solo lo que se pronostica | `test_con_un_dia_de_esa_semana_se_niega` |
| R8 | Con los datos del 1 de enero responden todos, en 225 segundos y 1 GB por proceso. La validación corrió el lunes 30 de noviembre de 2026 y lo comparó con su examen: 176 lunes, diferencia 0 | `test_con_otros_pesos_u_otra_forma_se_niega` |
| R9 | En el mayorista queda un solo aspirante, el que mira solo el precio. El otro pedía cuatro archivos que la ronda no guarda y nunca habría empezado | `test_cada_aspirante_queda_al_lado_de_la_regla_a_la_que_tiene_que_ganarle` |

### Decision red team

1. **Un modelo ajeno puede cambiar sin avisar.** `Fixed:` la versión y la huella de los dos archivos están en el código, se revisan antes de cargar nada y con otra se niega (`test_con_otros_pesos_u_otra_forma_se_niega`).
2. **Los pesos dependen de una página que puede caer.** `Accepted:` cuatro intentos entre lunes y martes, y si no, falla con su motivo y no usa otros (`test_si_la_pagina_de_los_pesos_ya_no_los_tiene_falla_con_el_motivo_y_no_sella_con_otros`). Hay una copia guardada; su licencia, Apache 2.0, lo permite.
3. **El trabajo que baja 476 MB de afuera también puede escribir en la rama.** `Accepted:` la llave existe solo en el último paso, y el archivo de pesos no trae código.
4. **El que fue al examen mira lluvia, cierres y diésel, y el que compite no.** `Accepted:` en el examen esas señales no se notaron, y el que compite cuenta desde cero con su propio nombre.
5. **Sellar varios y quedarse con el que salga mejor es elegir por suerte.** `Fixed:` compite uno por pregunta, elegido antes del primer sello. La regla de entrada es de la validación: 26 semanas selladas y un intervalo sin el cero.
