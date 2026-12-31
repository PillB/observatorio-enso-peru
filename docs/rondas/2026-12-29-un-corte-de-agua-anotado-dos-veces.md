# 2026-12-29 · Un corte de agua anotado dos veces

SEDAPAL anotó el 27 de diciembre el corte 079644, incompleto y «desde el 25/12», y ocho minutos después el 079645, completo, igual y «desde el
27/12». El tablero contaba los dos: 86 586 conexiones de más y un corte de menos de dos horas en rojo, con 49,75. En las fichas de la
SUNASS coinciden la esquina, los sectores, las conexiones, el motivo y el retorno. La SUNASS no ha dicho que sea uno solo.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Pedido del otro equipo tras la revisión del PR 437: una regla estricta, y la misma en las dos cuentas | El registro de la SUNASS y la tabla de fichas |
| R1 | Meta: no contar dos veces un corte sin perder ninguno. Roles: DOM (la regla), QRE (las pruebas) | Las de R5 |
| R2 | De septiembre de 2025 a diciembre de 2026 hay 137 registros incompletos de 17 977 sin anular. 33 tienen otro completo e igual entre los 12 códigos siguientes; el que sigue, 33 después. Al revés (completo y luego incompleto) hay 2 | Conteo sobre el registro completo, bajado el 29/12/2026 |
| R3 | Rutas: unir por horas, comparar las conexiones, o el par incompleto y completo. **Elegida:** el par, con la misma empresa y zonal, retorno, tipo, servicio y motivo, y hasta 20 códigos después | Abajo |
| R4 | Objeciones, abajo | Abajo |
| R5 | `ext_sunass_detalle.py`: `repetidos`. La usan el registro (`ext_sunass.py`) y la tabla de fichas. El detalle de la fuente dice cuántos no se cuentan | `test_en_el_total_del_pais_el_repetido_no_suma_y_se_dice`, `test_la_tabla_de_fichas_usa_la_misma_regla` |
| R5 | La cuenta desde noviembre (`ext_acumulado.agua`) usa la misma regla, y lo guardado del año pasado se volvió a contar: 20 días, abajo | `test_el_corte_que_su_empresa_volvio_a_anotar_cuenta_una_vez_desde_noviembre` |
| R6 | Dos reservorios de Comas a la misma hora siguen siendo dos. Si no coincide la empresa, el retorno, el motivo, el estado o el orden, también | `test_de_dos_registros_del_mismo_corte_queda_el_completo`, `test_si_algo_no_coincide_se_cuentan_los_dos` |
| R7 | Los códigos siguen el orden en que se anota, sin ninguna excepción en 17 977: bastan para saber cuál vino después | El mismo conteo |
| R8 | Informe en el PR | Sin prueba: es un informe |

## Decision red team

1. ¿Y si son dos cortes de verdad? Fixed en lo posible: tienen que coincidir cinco datos y estar uno incompleto. Lo que queda es T532.
2. El distrito no está en el registro. Fixed: en la tabla de fichas, que sí lo trae, también tiene que coincidir.
3. La memoria anterior no guarda el estado. Fixed: se rehace en la primera corrida (12 MB más, una vez).
4. La historia de los cortes en curso (`agua-cortes:PE`, un número por día) no se volvió a contar: guarda solo el total de cada día. Un repetido suma ahí
   uno, hasta que vence.

Días de `series-referencia.json` que cambian (24 cortes menos en 16 meses):

| Día | Antes | Ahora |
|---|---|---|
| 2025-09-08 | 36 | 35 |
| 2025-09-29 | 67 | 66 |
| 2025-10-04 | 35 | 34 |
| 2025-10-09 | 61 | 60 |
| 2025-11-13 | 59 | 58 |
| 2025-11-27 | 51 | 50 |
| 2025-12-19 | 46 | 44 |
| 2025-12-24 | 29 | 28 |
| 2026-01-02 | 25 | 24 |
| 2026-01-04 | 17 | 16 |
| 2026-01-28 | 42 | 41 |
| 2026-02-03 | 37 | 36 |
| 2026-02-19 | 61 | 59 |
| 2026-04-01 | 48 | 47 |
| 2026-11-12 | 58 | 57 |
| 2026-11-19 | 62 | 61 |
| 2026-11-25 | 46 | 45 |
| 2026-12-02 | 55 | 52 |
| 2026-12-17 | 56 | 55 |
| 2026-12-25 | 26 | 25 |

| N.º | Decisión | Lo que se paga |
|---|---|---|
| T532 | Se deduce de los datos que el registro incompleto es el mismo corte | Si una empresa deja incompleto un corte y anota otro distinto con los mismos cinco datos, se cuenta uno solo |
