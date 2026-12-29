# 2026-12-29 · Los topes del Tablero y la corrección de la lluvia, en los diagramas

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | La #399 cambió la ingesta y el pronóstico de lluvia; la #320 se unió después con parte de lo anterior | Sin prueba: `--check` comprueba que lo citado exista, no las cifras escritas |
| R1 | Corregir solo lo que ya no es cierto en A15, A16, A17 y `docs/tablero/interno.md` | `python -m tools.architecture --check` |
| R2 | Las cifras salen del código: `MAX_DOCUMENTO` (1,5 MB) en `functions/_lib/tablero-ingesta.js` y `TOPE_BYTES` (1,45 MB) en `externo.py`; la corrección y el acierto, en `pro_correccion.py` y `verificacion.py` | Sin prueba: lectura del código |
| R3 | Alternativa: quitar las cifras de los diagramas. No envejecerían, pero quien recibe un rechazo no sabría por qué | Sin prueba: decisión de redacción |
| R4 | Riesgos: un texto más largo que su caja y una versión en inglés distinta. Los seis dibujos se midieron en Chromium y ningún texto se sale; se cambiaron los dos idiomas | `test_architecture_explorer_navigates_from_the_diagrams_to_their_annexes` |
| R5 | Se cambiaron los textos del modelo y se generaron otra vez los dibujos | `test_architecture_diagrams_are_drawn_from_the_model` |
| R6 | Pasan las pruebas de documentos, registro, roles, higiene y arquitectura | Las mismas |
| R7 | Si un tope vuelve a cambiar, el texto queda viejo otra vez | Sin prueba: pendiente, comparar las cifras con el código |
| R8 | Sin revisar por QRE, SEC, DOM ni UXA | Sin prueba: informe |
