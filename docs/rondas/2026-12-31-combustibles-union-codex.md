# Unión del visor de precios de combustible con alimentos, desvíos y energía

Pedido del propietario 31/12: priorizar visor de combustible/energía. PR #501, SHA 96ec2494. Main 338b1e93. No se activa n8n, no se crea `data-combustibles` con datos de prueba y no se cambian reglas de precios.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | #234 identifica el conflicto de pantalla1.js; main ya tiene CAPAS para el mapa y #501 agrega vistaPrecios. | git merge-tree identifica el conflicto antes de resolverlo |
| R1 | Mantener los dos imports y la integración de energía, sin falsa disponibilidad. Gates DOM/PRL/QRE por separado. | test_tablero_combustibles.py |
| R2 | Fuente oficial OSINERGMIN https://www.osinergmin.gob.pe/empresas/hidrocarburos/scop/documentos-scop; acuerdo #234 para UA genérico y detener 403. No se descarga un archivo sin acceso. | test_tablero_combustibles.py |
| R3 | Elegir solo una versión perdería mapa o precios; conservar ambas y comprobar sus consumidores. | pruebas JS tablero-combustibles y combustibles-vigila |
| R4 | Cinco peligros: perder CAPAS, perder vistaPrecios, tratar falta como cero, mostrar precio viejo como actual, publicar precio de único grifo. | test_tablero_combustibles.py y test_tablero_abasto.py; pruebas JS de vigilancia |
| R5 | Resuelta importación; documentación refleja UA genérico acordado, no el contacto anterior. | 17 pruebas Node y 145 Python pasan en árbol integrado |
| R6 | Se mide complejidad, sin elevar techo. CI integral pendiente. | tools.complexity y test_complexity.py |
| R7 | La ausencia de la rama válida no se convierte en ejemplo publicado; datos incompletos, antiguos y válidos se prueban. | test_tablero_combustibles.py, combustibles-vigila.test.mjs |
| R8 | Sin afirmar primera lectura de producción: se requiere `data-combustibles` válido, autorización para encender envío y revisión del flujo externo; el navegador local no arranca. | Sin prueba: informe de evidencia |

Compensación: conservar el estado «Sin dato de precios» hasta tener la primera lectura válida, en vez de inventar o publicar la muestra. La corrección es de integración; no acredita la metodología externa de medianas ni disponibilidad de combustible.
