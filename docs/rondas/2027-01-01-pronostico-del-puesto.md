# «Cómo se conecta», ronda 2 de los pronósticos: lo que costará en el puesto

El precio al consumidor de cinco alimentos en Lima, de una a cuatro semanas, con y sin el precio mayorista. El diseño y todas las cifras están en [pronostico-consumo.md](../tablero/cadenas/pronostico-consumo.md).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Fallas pasadas que toca: elegir después de ver quién ganó, y un modelo «sin» algo que igual lo miraba | `test_sin_mayorista_es_sin_mayorista_ni_una_cifra_cambia_si_ahi_hay_ruido` |
| R1 | Hecho quiere decir dos cifras, siempre las dos: contra el mejor simple y contra sí mismo sin la conexión | `test_la_corrida_entera_pone_nota_deja_constancia_y_dice_cuanto_sirve_la_conexion` |
| R2 | El puesto sigue al mayorista con demora: 0,80 la misma semana y 1,06 a las tres ([efectos.md](../tablero/cadenas/efectos.md), E7) | Sin prueba: es lectura |
| R3 | La lista de candidatos, la pérdida y qué cuenta como ganar, en un commit anterior a la primera nota (`59f80f9b`) | El historial de git |
| R4 | Abajo, en «Decision red team» | La de cada punto |
| R5 | `pronostico_consumo.py`. Cada modelo va con y sin el mayorista | `test_si_el_puesto_sigue_al_mayorista_saberlo_ayuda_y_si_no_lo_sigue_no` |
| R6 | 15 cambios malos a propósito, los 15 detectados. Tres vivieron al principio: el margen del puesto no se usaba, contaba la semana a medias, y la regla de las dos visitas podía caer sobre el mayorista | `test_la_brecha_es_cero_cuando_el_puesto_cobra_su_margen_de_siempre_sea_cual_sea` |
| R7 | Si al mayorista le cambian el nombre de una variedad o falta una semana, se detiene y dice cuál | `test_cada_puesto_se_junta_con_el_mayorista_de_su_variedad_y_solo_el_de_lima`, `test_sin_los_dos_precios_de_la_ultima_semana_se_calla_y_dice_de_quien` |
| R8 | `junta` pierde 7,6 % menos que el mejor simple y va al examen. Examen de la validación: 6,8 % menos en 150 lunes, aprobada hasta el 25 de enero. La conexión ayuda 1,4 % | `test_la_junta_firmada_sigue_siendo_la_que_se_firmo` |

### Decision red team

1. **Salió mejor de lo escrito antes, y eso huele a fuga.** `Fixed:` con el futuro revuelto el pronóstico no cambia una cifra, y con precios al azar ningún modelo le gana a repetir el último día
   (`test_cambiar_lo_publicado_desde_ese_lunes_no_mueve_el_pronostico`).
2. **Diez modelos probados: alguno gana por azar.** `Fixed:` el examen usó otros años, lo corrió la validación una vez y fue uno solo.
3. **El que menos pierde no va.** `Accepted:` `arboles` queda fuera porque su rango en la cebolla contiene 69,4 y el límite escrito es 70. Mover un límite por seis décimas después de verlo lo vuelve inútil.
4. **«La conexión ayuda» podría ser solo que hay dos columnas más.** `Fixed:` con el mayorista de otro alimento la ventaja baja de 1,4 a 0,1 % (`test_girado_cada_alimento_lleva_el_mayorista_de_otro_y_el_puesto_no_cambia`).
5. **La ventaja era casi toda de 2023 y del limón.** `Fixed:` en el examen ganó cada año y en los cinco alimentos.
6. **El mayorista se supone conocido un día más tarde que el puesto.** `Accepted:` va en contra de la conexión, así que la ayuda real puede ser mayor.
7. **En la emergencia de ahora casi no gana.** `Gap:` 1,4 % desde julio, y el rango contuvo 72 de 100. Va escrito al lado del pronóstico, y los sellos desde el 4 de enero dirán si sigue.
