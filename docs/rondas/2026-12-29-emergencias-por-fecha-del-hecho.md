# 2026-12-29 · «43 emergencias en las últimas 72 horas» que no eran de esas horas

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El Boletín contaba los reportes del INDECI por la fecha en que se publicaron, y la frase decía que las emergencias eran de esas horas. En la edición del 29-12-2026 a las 02:01 UTC decía 43: 26 ocurrieron en las 72 horas, 15 antes (cinco de ellas entre el 14 de noviembre y el 1 de diciembre) y 2 eran de «peligro inminente», que no dan fecha porque el hecho no ha ocurrido. Antes de 768e4e98 la lista se recortaba a 60 y casi no se notaba | `test_an_emergency_counts_by_when_it_happened_and_not_by_when_it_was_published` |
| R1 | Que la cifra sea la que dice la frase, y que ningún reporte desaparezca. Papeles: ADV, DOM, UXA, PRL | Las de abajo |
| R2 | El COEN escribe «Ocurrió el …» en el reporte y `feed.json` ya lo trae (`occurred`): 41 de los 43. No hacía falta leer nada nuevo | La misma |
| R3 | 1: dejar la cuenta y escribir «reportes publicados» (la cifra sigue subiendo cuando el INDECI se pone al día, y desempata el orden de los departamentos). 2: contar por la fecha del hecho y no mostrar los demás (se pierden 17 reportes, dos de ellos de un peligro que viene). Elegida 3: contar por la fecha del hecho y poner los demás aparte, con su fecha | `test_old_reports_do_not_move_a_department_up` |
| R4 | Abajo | Las pruebas que se nombran |
| R5 | `boletin.py` (`_happened`, `_fact`, `_damage_text`), `boletin.js` (`otherReports`), la fila del Tablero (`indicadores-sitio.js`), la incidencia `reporte-sin-fecha` y `docs/boletin.md` | Las mismas |
| R6 | Con el `feed.json` de esa edición: 26 emergencias, 15 reportes de hechos anteriores y 2 de peligro inminente; ningún departamento cambia de puesto | Medido una vez, sin prueba fija |
| R7, revisión | Un revisor que no escribió el cambio halló ocho puntos. El más grave: sin fecha legible, la primera versión decía «ninguno de una emergencia ocurrida» y «Sin emergencias ocurridas», que se lee como calma. También: en enero, un año mal escrito escondía una emergencia de hoy; el Tablero seguía diciendo 43; y el peligro inminente quedaba entre los hechos pasados. Corregidos, y T310, abajo | `test_a_date_that_cannot_be_is_unread_and_never_told_as_old`, `test_a_report_without_a_readable_date_opens_an_incident_and_an_imminent_danger_does_not` |
| R7, segunda revisión | Solo de los arreglos: la regla del año equivocado dejaba pasar los reportes con dos o más días de demora; un «0» solo en la tabla, el correo y el Tablero se leía como calma; un peligro inminente con fecha contaba como emergencia; y las horas se cuentan desde el corte, no desde la edición. Corregidos | `test_only_a_date_a_year_back_is_taken_for_a_wrong_year`, `test_a_zero_never_stands_alone_when_a_report_has_no_readable_date`, `test_an_imminent_danger_is_not_an_emergency_even_with_a_date` |
| R8 | El mapa de alertas dice «reportes de daños» de 7 días y no dice que los hechos sean de esos días: no se tocó | Sin prueba: es un informe |

## Decision red team

1. Un peligro inminente deja de contarse y alguien no lo ve. Fixed: va primero en la tarjeta del departamento, a la vista, y la frase dice cuántos hay.
2. Baja la cifra de 43 a 26 y parece que la emergencia cede. Trade-off T310: la misma oración dice cuántos reportes son de otra cosa.
3. El COEN escribe la fecha de una forma que el sitio no lee, o con un año equivocado. Fixed: no se cuenta, pero se dice «sin fecha legible» y se abre
   una incidencia. Gap: un día o un mes equivocado que sí puede ser se toma como está escrito.
4. El reporte da el día y no la hora. Gap: se cuenta desde las 00:00, así que uno del borde puede salir del plazo unas horas antes. La página muestra
   solo el día.
5. La edición se lee días después, o el sitio deja de actualizarse. Fixed: la frase dice «anteriores al corte», y el corte lleva su hora arriba.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T310 | 2026-12-29 | «Daños 72 h», `reportes72h` y la columna `reportes_danos_72h` del CSV cuentan emergencias ocurridas, no reportes publicados. Una fecha de hace un año (de 365 a 396 días) se toma por un año mal escrito | Un reporte de verdad de hace un año sale «sin fecha legible». La cifra no se compara con la de ediciones anteriores | La anterior no era lo que decía su nombre | Si se abre `reporte-sin-fecha` |
