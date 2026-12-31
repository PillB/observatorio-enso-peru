# PR 525: unión y reparación del techo de complejidad

Alcance: corregir el choque con main (PR #538, ext_abasto) y el fallo de lint del SHA cbab63b7. No se cambia el cálculo de filas ni de abastecimiento. No se sube ningún dato nuevo.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Se leyó la coordinación #234 y el registro de CI 52857200031: la función de prueba tenía complejidad 11; el otro fallo era la misma causa en test_complexity. | Reproducción: el job lint 163629382559 identifica la función. |
| R1 | Conservar las dos importaciones en externo.py, no elevar el techo ni eliminar aserciones. G1, G6, G7; revisión de dominio del PR original sigue pendiente. | test_si_la_capa_llega_entera_con_una_fila_menos_se_dice_cual |
| R2 | Se mantuvo el estándar de AGENT.md y NIST SP 500-235, sección 2.5; se comprobaron los seis identificadores en los GeoJSON archivados directamente, no con el lector. | test_si_la_capa_llega_entera_con_una_fila_menos_se_dice_cual |
| R3 | Alternativa 1: suprimir una aserción o ampliar baseline; rechazada porque debilita el control. Alternativa 2: separar la comprobación y mantener una sola prueba parametrizada con la verdad independiente de cada fila; elegida. | tools.complexity, seis casos de retirada con total corregido. |
| R4 | Cinco riesgos: (1) perder ext_abasto; (2) perder ext_censo; (3) detectar otra fila de la misma familia; (4) presentar el valor antiguo como actual; (5) perder el evento o el hueco. | test_tablero_abasto.py, test_tablero_censo.py y test_tablero_externo.py; se comprueba id exacto, valor nulo, ids conservados y evento. |
| R5 | Resuelta una línea de importación; helper separado; se especificaron seis ids extraídos manualmente de las copias. | 154 pruebas de los tres archivos aprobadas. |
| R6 | Se ejecutó el techo Python+JS, sin cambiar baseline ni límite; se vuelve a ejecutar sobre la revisión final. | tools.complexity y test_complexity.py; CI integral pendiente del SHA final. |
| R7 | Simulación: desaparece una fila y también se corrigen los totales declarados. Cada variante exige el id exacto y un hueco; caída completa y capa antigua se cubren con los casos preexistentes. | test_si_la_capa_llega_entera_con_una_fila_menos_se_dice_cual |
| R8 | Se registran resultados y límites: no se verifican nuevos datos reales, ni aprobación humana; no modificar ni desplegar hasta CI y revisiones aplicables. | Sin prueba: informe de evidencia; los controles anteriores siguen vigentes. |

Sin cambio de umbral, contrato, periodicidad ni compensación de dominio. El PR conserva sus trade-offs originales. La prueba de integración no acredita que el lector de censo esté aprobado para producción.

Segunda integración, con main e308bf48 (Alimentos y Desvíos): la prueba real del registro de compensaciones falló por T850–T854 duplicados. Se conservan los identificadores históricos de Alimentos y se renumeran solo los del censo como T1011–T1015, incluida la referencia a la fila que solo entra en una cuenta. No se cambia el criterio científico.
