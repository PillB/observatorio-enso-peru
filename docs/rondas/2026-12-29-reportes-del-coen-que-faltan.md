# 2026-12-29 · Reportes del COEN que se perdían o faltaban sin decirlo

Hallazgos I2 e I4 de la auditoría de indicadores en el PR 234 (pillb2), confirmados por el otro equipo. Cuatro de los 71 reportes de lluvias
y huaicos no se contaban. Y si se perdía la memoria, la primera corrida leía 40 y daba 64 fallecidos por huaicos en vez de 90, sin decirlo en
la fila.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Falla anterior que toca: «ceros falsos y lecturas guardadas a medias» de la ronda del 28 de diciembre. Entonces se avisó en el registro, no en la cifra | `test_baja_por_partes_y_lo_dice` |
| R1 | Meta: que entren los 71 y que una cuenta a medias se note y no se compare. Roles: DOM, QRE y UXA | Las de R5 y R6 |
| R2 | Bajados los 71 de la rama `data-peru`. Dos títulos ocupan tres renglones y el lector tomaba desde el segundo; uno dice «LLUVAS» y otro «EROSIÓN». El título del archivo, que también pone el INDECI, sí dice el peligro en los cuatro | `test_un_titulo_partido_o_sin_el_peligro_no_pierde_el_reporte` |
| R3 | Rutas, abajo | Abajo |
| R4 | Objeciones, abajo | Abajo |
| R5 | `ext_coen.py`: el título entero y, si no dice el peligro, el de su dirección. `ext_corte.py`: una cuenta a medias no se guarda ni se compara | `test_una_cuenta_a_medias_no_se_compara_con_ayer_ni_sirve_para_comparar_manana` |
| R6 | Con los 71 reportes reales: de 63 a 67 emergencias. Las cifras no cambian (90 fallecidos, 44 desaparecidos, 110 viviendas), porque los cuatro solo traen daños a vías o ninguno; los otros 67 títulos se leen igual que antes | `test_cuenta_por_pais_departamento_y_distrito_cada_emergencia_una_vez` |
| R7 | Se empieza sin memoria, con parte de los reportes, y en la corrida siguiente se completa | `test_mientras_falten_reportes_cada_fila_lo_dice` y `test_leidos_todos_se_compara_otra_vez` |
| R8 | Informe en el PR | Sin prueba: es un informe |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Leer los 71 en una corrida | Son hasta 200 MB y la corrida tiene tiempo límite. No resuelve los que no llegan |
| No dar cifra mientras falten | Esconde 64 fallecidos que sí se conocen |
| Agregar «erosión» y «lluvas» a los peligros | Arregla estos dos y no el próximo error de tipeo |
| **Darla con lo que falta y sin comparar** | Elegida. Sigue siendo un mínimo cierto |

1. El peligro de la dirección puede no ser el del reporte. Fixed: manda el del reporte, y la dirección solo vale si el título no dice ninguno.
2. Al cambiar el lector se vuelven a leer los 71. Fixed: mientras tanto sigue contando la lectura anterior, y no se dice que falten.
3. La tarjeta grande muestra la cifra y «al menos», pero no cuántos faltan. Trade-off T512: el nombre de la fila sí lo dice.

| N.º | Decisión | Lo que se paga |
|---|---|---|
| T512 | Lo que falta va en el nombre de cada fila, y no en la tarjeta grande | Hay que abrir la lista para verlo. `temas.js` lo está cambiando hoy el otro equipo |
| T513 | Si a las 07:00 faltaban reportes, ese día no se guarda para comparar | Al día siguiente no hay «desde ayer» en los fallecidos |
