# 2026-12-29 · El pronóstico vencido de la capa no tapa al del COEN

Lo halló la revisión automática del PR 372. Si la capa nueva del SENAMHI llegaba sin nivel y el feed aún traía la anterior, el Boletín
no miraba el boletín del COEN del día nuevo: seguía en rojo, contaba el departamento en «falta el pronóstico» y callaba la baja, mientras
la página mostraba amarillo.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | `_layer_forecasts` elegía la capa si había algo de ella, vigente o vencido. El error iba hacia el lado prudente: un nivel más alto | `test_el_pronostico_vencido_de_la_capa_no_tapa_los_niveles_vigentes_del_coen`, que fallaba antes del cambio |
| R1 y R2 | Meta: el mismo nivel en la página y en el Boletín. Sin investigación nueva: las horas de cada pronóstico ya estaban medidas (#368, #372) | `test_pronostico_24h.py` |
| R3 | Abajo | Abajo |
| R4 | Lo que no es el día siguiente: el del COEN que rige una hora más, y el que llega sin lugares | `test_si_unos_bajan_a_las_12_y_otros_a_la_1_los_dos_reciben_la_linea` y `test_el_boletin_del_coen_del_dia_nuevo_no_es_el_pronostico_siguiente` |
| R5 y R6 | `_next_day`. 867 pruebas del Boletín, del pronóstico, de las correcciones y de los avisos pasan | Las de arriba |
| R7 | Si el COEN deja de mandar la hora de inicio, no cuenta como el siguiente y queda «falta el pronóstico», que es lo prudente | `test_un_boletin_del_coen_sin_hora_de_inicio_no_dice_que_bajo` |
| R8 | Informe en la PR | Sin prueba: es un informe |

## Rutas (R3)

1. **Mirar el respaldo cuando la capa no tiene ninguno vigente, sin más.** Se probó y rompió dos pruebas: entre las 12:00 y la 1:00 el
   boletín del COEN del día anterior contaba como el siguiente, y salía «baja de rojo a sin avisos» sin que nadie lo hubiera dicho.
2. **Pedir que empiece cuando el anterior ya terminó y que nombre departamentos.** Elegida.
