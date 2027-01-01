# «Ruta de los alimentos», ronda 4: dos causas que se refuerzan, y fuentes que se reemplazan

Una vista nueva, «En el camino»: con la Panamericana Sur cerrada y el diésel más caro, un camión de Arequipa gasta 137 % más en diésel que el 4 de febrero. El camino largo solo suma 63; el diésel caro
solo, 45; y por ir juntos, 29 más, porque son más kilómetros y cada uno cuesta más. Es la primera vez que la página muestra dos causas que juntas pesan más que por separado.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Lo que ya falló tres veces: una parte del documento hecha con una regla vieja queda al lado de otras hechas con la nueva, porque la fuente no trajo nada y nadie vuelve a calcular. Pasó con las provincias, con la lista del calor y con el documento guardado | `test_si_cambia_el_programa_que_calcula_una_parte_se_calcula_otra_vez`, `test_un_lugar_nuevo_en_la_receta_se_lee_en_la_misma_ronda` |
| R1 | Hecho quiere decir: cada causa que se dibuja junto a otra suma exactamente el total, sale de kilómetros y precios publicados, y solo aparece con esa vía cerrada y otra abierta | `cadenas-documento.test.mjs` (K11) |
| R2 | El diésel no tiene un efecto medido en el precio de la comida: los precios no lo siguen. Sí tiene un costo que se puede contar. Decirlo como estudio habría dejado que moviera un precio en la página | `test_cadenas_flete.py` |
| R3 | Una clase propia, `cuenta`: dice un costo, con su dato y su firma, y la revisión rechaza que reparta un cambio o dé una curva. La alternativa era callarlo, y se pierde lo único que hoy se sabe del diésel | `cadenas-documento.test.mjs` (K3 y K5) |
| R4 | El Banco Central responde unas veces y otras pide comprobar que no es un programa. No se rodea: el índice de precios se pide al INEI, que es quien lo calcula. Con las dos calladas queda la falla con la causa de la primera, y si el Banco cambió de forma no se tapa con la otra | `test_si_el_bcrp_no_contesta_el_indice_va_del_inei_y_se_avisa`, `test_si_callan_los_dos_se_dice_la_causa_del_primero_y_un_cambio_de_forma_no_se_tapa_con_el_segundo` |
| R5 | `flete.py`, `alzas.py` y `limon_lluvia.py` entran a cada ronda, cada uno por su lado: si uno falla, la página sigue sin él. Ya son siete fuentes | `test_si_una_de_las_dos_falla_la_otra_y_la_pagina_siguen`, `test_sin_el_diesel_no_hay_vuelta_y_la_pagina_sigue` |
| R6 | El lunes 28 de diciembre, con la vía cortada, repetido por la validación con el reporte de esa mañana y otro programa: los mismos 48 orígenes, abiertos o cerrados. El lunes 4 de enero, ensayado dos veces: 50 respuestas selladas en diez minutos. Al unir el trabajo de seis equipos, dos revisiones con el mismo nombre no dejaban abrir la página y git no lo avisó: lo vieron las pruebas | `cadenas-documento.test.mjs`, `test_cadenas_ronda.py` |
| R7 | Doce lectores simulados: la vista del puesto está lista. En la de la chacra nadie podía decir de qué noches hablaba: ahora cada cosecha lleva las fechas de sus noches, e Islay va aparte de la provincia de Arequipa | `tablero-cadenas-chacra.test.mjs` |
| R8 | Lo que no se ha probado: ninguna persona ha leído estas vistas, solo lectores simulados, y el trabajo de cada tres horas no ha corrido todavía en GitHub | Sin prueba: es el informe de la ronda |

## Lo que se descartó

* **Cuánto menos llega a Lima por cada hectárea perdida.** Hay registro desde 2003, pero en el peor mes se perdió 11 % de lo sembrado y lo que manda un departamento cambia 25 % de un año a otro por su cuenta: no se vería ni
  perdiéndose entera cada hectárea. La página no dice que no importe: no dice nada.
* **Una regla nacional de lluvia y papa en la sierra.** En siete departamentos falla más que decir «lo de siempre». Solo Puno, en sus cuatro campañas más secas, perdió de 31 a 82 % por hectárea, y casi no manda a Lima.
* **Repartir la Navidad por provincia solo con navidades.** Las toneladas sí se comparan así; la parte de cada provincia se equivoca más (18,8 puntos contra 17,0) y salta de una semana a otra.
* **Decir «menos lluvia, menos limón» con un porcentaje por milímetro.** Son cuatro años. Se dicen los cuatro.

## Lo que se paga

* El extra de «ir juntos» es una multiplicación, no un descubrimiento: sirve para ver por qué dos problemas a la vez duelen más. De 6 a 23 céntimos por kilo es costo del camión; cuánto llega al precio no se ha visto.
* El aviso de un alza de golpe espera al segundo día de mercado: un precio mal escrito dura uno. El día del salto no hay aviso.
* Con noches más frescas que lo usual la página dirá que no se pierde nada, y no que se gana.
* Si cambia el programa de una fuente, se vuelve a leer entera en la ronda siguiente aunque no haya dato nuevo: unos segundos más.
