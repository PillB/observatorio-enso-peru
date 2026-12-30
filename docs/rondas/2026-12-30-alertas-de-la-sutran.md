# 2026-12-30 · Las alertas viales de la SUTRAN, aparte de los tramos del MTC

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | La API de la SUTRAN responde 403 a los programas y el Tablero no la lee. Un colaborador tiene la lista en su computadora y pidió verla en las alertas y el mapa | `test_salen_las_47_con_su_lugar_su_corte_y_como_se_leyeron` |
| R1 | Mostrar la última lista con su hora de corte y cómo se leyó, sin mezclarla con la del MTC. Papeles: DOM, DSV, PRL y UXA | `test_dice_de_que_hora_es_y_como_se_leyo` |
| R2 | La entrega del 29 de diciembre, 23:40: 83 alertas visibles, 22 interrumpidas, 25 restringidas y 36 normales. Las 47 que afectan el paso tienen distrito, vía, kilómetro y fecha. Frente al reporte del MTC de esa mañana, 8 de las 22 estaban cerradas en los dos | El fixture `tablero/sutran` |
| R3 | 1: que el robot lea la página (la rechaza). 2: sumar las alertas a los tramos (contaría dos veces). 3: anotar cada una a mano (47 por entrega). Elegida 4: una rama de datos que llena una persona, y una familia aparte sin valor ni nivel | `no cambia la cifra, el color ni los huecos de «Transporte»…` |
| R3b | El lugar. Quien mantiene esos datos pidió verlos «en las alertas y mapa»: es la única respuesta que hay sobre dónde van. No se acordó en el PR 234 ni respondió las otras preguntas de `AGENT.md`, sección 8. La página pública sale así porque usa la misma vista, y eso no lo pidió nadie. Queda para quien aprueba. El mapa del Tablero sigue al día y no tiene marcas | `python -m tools.tablero_mapa --check` |
| R4 | Abajo | Las pruebas que se nombran |
| R5 | `ext_sutran.py`, `sutran.js`, `sutran-vista.js`, un rombo en el mapa y una línea en la cinta | `tablero-sutran.test.mjs` |
| R6 | Visto en 1366×768 y 390×844: el rombo rodea el punto del MTC y se ven los dos. La cinta dice de quién es cada rojo | `test_las_alertas_de_la_sutran_van_aparte_en_el_resumen_en_el_mapa_y_en_la_cinta` |
| R7 | T650 a T652 | Las de abajo |
| R8 | `docs/tablero/externo.md`. Volver atrás: revertir el commit; la rama de datos queda sin lector. Falta la primera entrega real a la rama | Sin prueba: la rama se crea después de aceptar este cambio |

## Decision red team

1. El mismo cierre se cuenta dos veces. Fixed: no entra en ninguna cifra ni color, y la pantalla lo dice.
2. Una lista vieja se ve como de hoy, porque la entrega depende de una persona. Fixed: vence a las 24 y a las 72 horas, también con el robot detenido.
3. Un texto con el nombre o el teléfono de alguien llega a la pantalla. Fixed: cada campo tiene una forma cerrada y uno distinto detiene la entrega (`test_una_entrega_a_medias_o_con_texto_libre_no_publica_ninguna_alerta`).
4. La tabla es de una entrega y el corte de otra. Fixed: si no cuentan lo mismo, no sale ninguna.
5. Los datos se leyeron con un programa en una página que los rechaza. Gap: se dice en la pantalla y en la ficha; publicarlos o pedir solo capturas a mano lo decide quien aprueba este cambio.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T650 | 2026-12-30 | Se aceptan entregas leídas por un programa o por una persona, y la pantalla dice cuál fue | La página rechaza a los programas: el sitio puede cortar el acceso o pedir que no se haga | Lo decide quien aprueba. Para aceptar solo las hechas a mano, se quita una línea de `METODOS` | Si la SUTRAN da acceso o pide no leerla |
| T651 | 2026-12-30 | Las alertas no se cruzan con los tramos del MTC | Quien mira ve dos listas y tiene que compararlas | El kilometraje de las dos no coincide y un cruce equivocado borraría un cierre | Si la SUTRAN y el MTC usan un mismo código |
| T652 | 2026-12-30 | El rombo va en el centro del distrito, aunque la entrega trae coordenadas | No se ve el punto exacto de la vía | El documento del Tablero no lleva coordenadas y los tramos del MTC van en el mismo centro | Si el documento pasa a llevarlas |
