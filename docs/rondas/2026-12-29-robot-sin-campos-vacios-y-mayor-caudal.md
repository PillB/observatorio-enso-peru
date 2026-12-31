# El robot deja de escribir los campos vacíos, y el mayor caudal de cada periodo (29 de diciembre de 2026)

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Segundo paso del documento corto: la pantalla y el servidor ya leen `tablero-externo/2` (PR #440). Y las estaciones del Chira y del Piura no decían su cifra de cada periodo | Sin prueba: pedido |
| R1 | Que el documento quepa con toda la historia, y que quien mira la semana sepa cuál fue el mayor caudal y dónde | Las de abajo |
| R2 | Con las respuestas archivadas del 24 de diciembre, el documento queda en 557 kB; el tope de su prueba baja de 660 a 580 | `test_documento_completo_cumple_el_contrato_y_cabe` |
| R3 | 1: una medida por estación (nueve líneas que nadie usa en una fórmula). 2: sumar o promediar estaciones (no quiere decir nada). Elegida 3: el mayor, con su estación, y al abrirlo todas | `del caudal, cada periodo dice el mayor y en qué estación…` |
| R4 | Abajo | Las que se nombran |
| R5 | `_sin_vacios` en `externo.py`, antes de medir el tope; `picosDe` en `periodo-filas.js` | `test_el_robot_no_escribe_los_campos_vacios_y_no_pierde_nada_mas` |
| R6 | Orden al revés en la lista de estaciones: la prueba lo nota | `del caudal, cada periodo dice el mayor…` |
| R6 | pillb2 halló que una falla que empieza antes de medianoche salía como dos: «66 de 2 fallas». Se une al día de al lado si alguno tiene menos de veinte | `una falla que empezó antes de medianoche es una sola…` |
| R6 | Dos textos: la nota del corte de agua repetido sale, porque desde el #451 cuenta una vez; y «las mismas fechas del año pasado» son «las mismas semanas», porque se compara con 364 días antes | Sin prueba: textos |
| R7 | T529 y T543 | Ver abajo |
| R8 | Falta que el lector del PECHP mande `periodos` | Ninguna |

## Compensaciones

- **T529.** «El mayor» compara ríos distintos: casi siempre saldrá el Chira. Por eso va con el nombre de su estación, y al abrirlo están todas.
- **T543.** Una falla con veinte o más a cada lado de medianoche sigue saliendo como dos. Los días no traen la hora, y dos fallas seguidas de verdad también se ven así.

## Decision red team

1. Al quitar vacíos se pierde un dato. Fixed: el documento es idéntico salvo los cinco campos en `null` (`test_el_robot_no_escribe_los_campos_vacios_y_no_pierde_nada_mas`).
2. Se quitan distritos que sí cabían, por medir la forma larga. Fixed: se mide la corta (`test_el_tope_se_mide_sin_los_campos_vacios`).
3. Una estación sin cifra del periodo sale con la de hoy. Fixed: no entra en la lista (`del caudal, cada periodo dice el mayor…`).
4. El mayor caudal se lee como un desborde. Trade-off T520 de #425: no lleva color ni umbral.
