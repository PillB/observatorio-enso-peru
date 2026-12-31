# 2026-12-29 · Un reporte del COEN que nunca llega

Observación del otro equipo al revisar el PR 435: si un PDF nunca se puede bajar, «falta 1 reporte por leer» se queda mientras siga en el
índice, y todo ese tiempo los fallecidos no se comparan con ayer.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Es un efecto de la ronda de los reportes que faltan: allí lo que falta quita la comparación, sin límite de días | `test_una_cuenta_a_medias_no_se_compara_con_ayer_ni_sirve_para_comparar_manana` |
| R1 | Meta: que un archivo roto se diga y no apague lo demás. Roles: DOM y QRE | Las de R5 |
| R2 | El índice de la rama guarda 30 días: un solo PDF roto quitaría la comparación un mes | Leído en `ext_coen.py` |
| R3 | Rutas: contar los días desde la fecha del reporte (al perderse la memoria daría por perdidos los viejos que aún no se pidieron), dejar de pedirlo, o contar desde que se pidió y no llegó. **Elegida:** la última | Abajo |
| R4 | Objeciones, abajo | Abajo |
| R5 | `ext_coen.py`: tras 2 días sin llegar, el nombre dice «falta 1 reporte que no llegó» y se vuelve a comparar | `test_un_reporte_que_nunca_llega_no_quita_la_comparacion_para_siempre` |
| R6 | El borde: un segundo antes de los dos días sigue a medias. Si además falta otro por leer, también | La de R5 y `test_uno_perdido_y_otro_por_leer_siguen_siendo_una_cuenta_a_medias` |
| R7 | Se sigue pidiendo en cada corrida. Si llega, se cuenta y el aviso se va | La de R5 |
| R8 | Informe en el PR | Sin prueba: es un informe |

## Decision red team

1. Lo perdido podría traer fallecidos. Fixed: el nombre lo sigue diciendo, y el registro da la falla de la descarga.
2. Si llega días después, sus daños parecerían de un día. Trade-off T518.

| N.º | Decisión | Lo que se paga |
|---|---|---|
| T518 | A los 2 días se vuelve a comparar | Si el reporte llega después, ese día «desde ayer» sube por algo que ya había pasado |
