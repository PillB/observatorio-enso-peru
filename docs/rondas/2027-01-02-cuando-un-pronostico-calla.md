# «Cómo se conecta», pronósticos: cuándo callar porque el precio no se actualizó o porque saltó ayer

Dos reglas que quitan cifras y no agregan ninguna. Las cuentas están en [pronostico-canasta.md](../tablero/cadenas/pronostico-canasta.md), «Cuando el precio oficial no se actualiza», y en
[pronostico.md](../tablero/cadenas/pronostico.md), «Cuando el precio saltó en los últimos días».

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Falla pasada que toca: un dato que no cambia puede querer decir que nadie lo midió | `test_con_dos_de_tres_ciudades_que_repiten_calla_y_con_una_no` |
| R1 | Hecho quiere decir: el lunes 4 sale sin cifra quien no debe llevarla, con su motivo, y nadie más; y el examen se cuenta otra vez sin esos casos | `test_donde_el_precio_oficial_no_se_actualiza_no_hay_pronostico_ni_lo_que_ya_subio` |
| R2 | Quien mide los efectos encontró siete ciudades que repiten su precio; quien cuida los métodos, que tras un salto el rango de 80 % contiene 61 | Sin prueba: es lectura |
| R3 | La primera regla se escribió y se subió antes de ver una nota. Después se cambió por la de todo el proyecto, y las dos cuentas quedan escritas | El historial de git |
| R4 | Abajo, en «Decision red team» | La de cada punto |
| R5 | `pronostico_canasta_quieto.py` pasa de ciudades a departamento; `pronostico_salto.py` mide el salto. La ronda guarda los frescos que le faltaban | `test_se_guardan_los_frescos_que_dicen_si_una_ciudad_actualiza_su_precio_y_cambian_la_huella` |
| R6 | 25 cambios malos a propósito: 22 detectados a la primera. Dos pasaban y se agregó su prueba; el otro no cambia nada, porque ningún departamento tiene más de tres ciudades | `test_el_arroz_y_la_leche_no_cuentan_porque_repiten_en_todas_partes`, `test_se_compara_con_la_media_de_la_semana_anterior_y_no_con_su_ultimo_dia` |
| R7 | Con los datos del 1 de enero callan Apurímac, Cajamarca y Ucayali, y el limón. Los números que ve el modelo en los demás son idénticos a los de antes | `test_el_que_salto_solo_el_ultimo_dia_pasa_el_freno_y_aun_asi_calla` |
| R8 | En el examen, sin los casos que callan, falla 10,5 % menos que la regla simple (7,1 a 13,8) y su rango contiene 80. Falta la firma de la validación | `test_con_un_salto_calla_con_su_motivo_y_sin_la_firma_y_con_uno_usual_no_cambia_nada` |

### Decision red team

1. **Cambiar de regla después de ver las notas puede ser elegir con la respuesta.** `Accepted:` las dos aprueban, callan a los mismos tres el lunes 4, y la que queda no se eligió por su nota: es la que ya usa el resto del proyecto.
2. **La regla pedía datos que la ronda no guarda.** `Fixed:` con los ocho frescos que había, Pucallpa daba 53 de cada 100 y Ucayali salía con pronóstico. Ahora la ronda guarda los doce, y su primera corrida lee otra vez la historia entera.
3. **El salto se midió para el mercado mayorista y se aplica también al puesto.** `Accepted:` en el puesto el rango contuvo 63 de cada 100 tras un salto, con 72 casos, y su margen no llega a 80. Publicarlo con «8 de cada 10» sería decir algo que no se cumple.
4. **Se calla justo cuando más se quiere saber.** `Accepted:` es el costo de no prometer de más. Un rango que se ensancha con el salto espera el examen de la validación.
5. **La firma que se renueva sola cuenta los casos que callan por un salto.** `Gap:` el sello ya trae `salto` para separarlos. Lo decide la validación.
6. **Una ciudad cerca de 60 entra y sale de una semana a otra.** `Accepted:` Jaén está en 65 y Andahuaylas en 62. Si las dos mejoran, sus departamentos vuelven solos.
