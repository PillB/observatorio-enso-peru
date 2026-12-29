# 2026-12-29 · «43 emergencias en las últimas 72 horas» que no eran de esas horas

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El Boletín contaba los reportes del INDECI por la fecha en que se publicaron, y la frase decía que las emergencias eran de esas horas. En la edición del 29-12-2026 a las 02:01 UTC decía 43: 26 ocurrieron en las 72 horas, 15 antes (cinco de ellas entre el 14 de noviembre y el 1 de diciembre) y 2 eran de «peligro inminente», que no dan fecha porque el hecho no ha ocurrido. Antes de 768e4e98 la lista se recortaba a 60 y casi no se notaba | `test_an_emergency_counts_by_when_it_happened_and_not_by_when_it_was_published` |
| R1 | Que la cifra sea la que dice la frase, y que ningún reporte desaparezca. Papeles: ADV, DOM, UXA, PRL | Las de abajo |
| R2 | El COEN escribe «Ocurrió el …» en el reporte y `feed.json` ya lo trae (`occurred`): 41 de los 43. No hacía falta leer nada nuevo | La misma |
| R3 | 1: dejar la cuenta y escribir «reportes publicados» (la cifra sigue subiendo cuando el INDECI se pone al día, y desempata el orden de los departamentos). 2: contar por la fecha del hecho y no mostrar los demás (se pierden 17 reportes, dos de ellos de un peligro que viene). Elegida 3: contar por la fecha del hecho y poner los demás aparte, con su fecha | `test_old_reports_do_not_move_a_department_up` |
| R4 | Abajo | Las pruebas que se nombran |
| R5 | `boletin.py` (`_report`, `_damage_text`), `boletin.js` (`otherReports`) y `docs/boletin.md` | Las mismas |
| R6 | Con el `feed.json` de esa edición: 26 y 17, y ningún departamento cambia de puesto | Medido una vez, sin prueba fija |
| R7 | T310, abajo | `test_a_date_that_has_not_come_yet_is_a_typo_and_does_not_count_as_recent` |
| R8 | El mapa de alertas dice «reportes de daños» de 7 días y no dice que los hechos sean de esos días: no se tocó | Sin prueba: es un informe |

## Decision red team

1. Un peligro inminente deja de contarse y alguien no lo ve. Fixed: va en la tarjeta del departamento, bajo «Otros reportes recientes», y la frase dice cuántos hay.
2. Baja la cifra de 43 a 26 y parece que la emergencia cede. Trade-off T310: la frase dice en seguida cuántos reportes son de hechos anteriores.
3. El COEN escribe mal la fecha del hecho. Fixed si todavía no llega: cuenta como sin fecha. Gap si es una fecha pasada equivocada: se toma como la escribió.
4. El reporte da el día y no la hora. Gap: se cuenta desde las 00:00, así que uno del borde puede salir del plazo unas horas antes.
5. La emergencia ocurrió en las 72 horas y el INDECI la publica después. Gap: no hay forma de saberlo; por eso la frase dice «reportó».

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T310 | 2026-12-29 | «Daños 72 h», `reportes72h` y la columna `reportes_danos_72h` del CSV cuentan emergencias ocurridas, no reportes publicados | La cifra no se compara con la de ediciones anteriores | La anterior no era lo que decía su nombre | Si el INDECI deja de escribir «Ocurrió el …» |
