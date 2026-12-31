# Flechas por umbral: verde al mejorar y unión con main

Pedido del propietario del 31/12: priorizar el visor y que una mejora conserve verde. Base #544 (3dd7fc81), que conserva el arreglo de numeración de #511; main 255a7338. No se cambian los colores de nivel oficial ni los cortes de gravedad.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | #544 chocaba en pantallas.md y app.js después de ampliar luz; la prueba existente exigía gris en mejoras. | `test('lo que mejora va en verde'...)` en tablero-umbrales-propuestos.test.mjs falla antes del cambio |
| R1 | Mantener los dos juegos de cambios y los umbrales de la página de expertos. Revisiones DOM, UXA y QRE pendientes. | tablero-cinco-temas.test.mjs, subida, bajada y estabilidad |
| R2 | Se extrajo la página real `docs/tablero/auditoria/umbrales-del-semaforo.html` de `claude/project-thread-jo4znn`; los 134 registros de `loQuePide` coinciden con datos.json. | tablero-umbrales-propuestos.test.mjs, generación y 134 fichas |
| R3 | Alternativa A: gris para cualquier mejora, contradice el pedido. B: conservar verde y magnitud graduada de deterioro, elegida. No se modifica un umbral oficial. | tablero-umbrales-propuestos.test.mjs, mejora de camas y agua |
| R4 | Cinco riesgos: mejora de número descendente, mejora de camas creciente, empate gris, degradación cerca del corte, pérdida del detalle `diceMas` al unir. Se conserva el helper de main y se prueban datos con base independiente. | tablero-cinco-temas.test.mjs, tablero-umbrales-propuestos.test.mjs |
| R5 | Se une `diceMas` con detalle de umbrales, se mantiene el bloque de cortes de luz; se aplica verde a flechas de mejora, incluidas las de tema. La magnitud usada para el umbral queda en texto accesible. | 149 pruebas de Node específicas pasan |
| R6 | Prueba de mejora reprodujo fallo antes de implementar; las expectativas de texto comprueban 4/20 = 20 % y 5/95 = 5,26 %. | tablero-cinco-temas.test.mjs; tools.complexity; CI integral pendiente |
| R7 | Simulación: cero no cuenta como empeoramiento de un indicador cuyo aumento es bueno; los cambios no comparables conservan la lógica preexistente. | test de estabilidad en tablero-umbrales-propuestos.test.mjs |
| R8 | Se documentan alcance y límites. El navegador local no arranca (falta ejecutable), CI es indispensable. No se afirma aprobación de expertos ni publicación. | Sin prueba: informe de evidencia |

**Compensación:** T818, previamente gris para mejora, se revisa por el pedido expreso del dueño. Una flecha verde es una mejora comparada, jamás «sin peligro»; el semáforo sigue separado. No se cuenta como porcentaje real una magnitud ajustada por mínimo de comparación: se identifica como magnitud para el umbral. No se cambian las cifras recomendadas ni se presentan como tomadas por una entidad oficial.
