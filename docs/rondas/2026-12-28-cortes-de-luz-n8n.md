# 2026-12-28 · Propuesta: cortes de luz de Osinergmin con n8n

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | No hay otro lector de cortes de luz en `main`. De las propuestas de agua y vías (PR 314 y 315) se tomó lo que pidió su revisión: código en `n8n/lib` y `n8n/nodes`, un solo commit, estado de cada corrida y prueba con n8n real | `n8n/test/e2e-luz.mjs` |
| R1 | Dejar el flujo y su nota para que se revisen y pasen al n8n del proyecto. No cambia el sitio, los otros flujos ni la publicación | `n8n/test/cortes-luz.test.mjs` |
| R2 | [Monitoreo de Interrupciones](https://gisem.osinergmin.gob.pe/InterrupcionesxSE/), respuesta del 28 de diciembre a las 8:29: 1230 filas, 662 cortes | Extracto real en `n8n/test/fixtures/cortes-luz/` |
| R3 | Una fila por lugar, como la fuente (invita a sumar varias veces los mismos usuarios); solo la foto de 30 días (pierde la historia); elegido: una fila por corte, unida a lo ya publicado | `un corte con varios lugares es una sola fila y sus usuarios no se suman` |
| R4 | Trece objeciones abajo | Las pruebas de cada una |
| R5 | `n8n/cortes-luz.mjs`, `n8n/lib/luz*`, `n8n/nodes/luz-*` y la nota | `node n8n/build.mjs --check` |
| R6 | Veintitrés mutaciones de `n8n/lib/luz.js`. Tres sobrevivieron al inicio (el límite de los números de teléfono, contar los repetidos y un departamento que no existe) y tienen ahora su prueba | `n8n/test/cortes-luz.test.mjs` |
| R7 | Si cambian las columnas, las fechas o el tamaño de la respuesta, la corrida falla y lo publicado queda como estaba | `una respuesta vacía, vieja o con otro formato detiene la corrida` |
| R8 | Corrió dos veces con datos reales el 28 de diciembre y publicó en `data-cortes-luz`. Sin verificar: que Osinergmin responda desde AWS. Sin revisión de otros roles: la hace el dueño en el PR | Sin prueba: informe |

## Decision red team

Alternativas: sumarlo a `ext_*.py` (no está medido que Osinergmin responda fuera del Perú) o clasificar las causas con un modelo (la fuente ya da motivo y causa).

1. Un corte abierto podía darse por vigente. Fixed: `la hora de fin en blanco queda vacía, nunca en cero`, y la nota dice que no prueba que siga.
2. Una respuesta cortada podía marcar cortes como retirados. Fixed: `lo que sale de los 30 días se conserva y lo que la empresa retira se señala`.
3. El mismo corte anotado dos veces inflaba el conteo. Fixed: `el registro doble se señala y no se cuenta dos veces`.
4. El detalle podía llevar un dato personal a un repositorio público. Trade-off T160.
5. Dos equipos podían escribir a la vez. Fixed: caso «otra-corrida-publica» de `n8n/test/e2e-luz.mjs`.
6. Si faltaba el CSV en una rama que existe, se podía empezar de cero y perder la historia. Fixed: `solo se crea la rama si no existe; otra falla de GitHub detiene la corrida`.
7. Osinergmin puede no responder a AWS. Gap: se mide en ese n8n antes de publicar; un bloqueo no se evade.
8. Los 30 días se deducían de la respuesta: una fecha mal escrita los alargaba y una respuesta recortada los encogía. Fixed: `una fecha mal escrita no alarga los 30 días y una respuesta recortada no los encoge`. Lo halló la revisión automática.
9. «D.N.I.», «DNI Nro.» y un celular con puntos pasaban el filtro. Fixed: `el detalle sale sin correos, celulares ni DNI, y conserva los códigos de equipos`. Ninguno de los 702 detalles publicados cambia con el filtro nuevo. Lo halló la revisión automática.
10. Un número de usuarios, un ubigeo o una causa con otro formato se publicaba vacío o en cero. Fixed: `una respuesta vacía, vieja o con otro formato detiene la corrida`. Una palabra nueva de Osinergmin también detiene el flujo hasta que alguien la agregue. Lo halló la revisión automática.
11. «DNI12345678», pegado, pasaba el filtro. Fixed: `el detalle sale sin correos, celulares ni DNI, y conserva los códigos de equipos`. Lo halló la revisión automática.
12. De dos registros repetidos se contaba el de código menor aunque solo el otro trajera la hora de fin. Fixed: `el registro doble se señala y no se cuenta dos veces`. Lo halló la revisión automática.
13. Un inicio en el futuro contaba como de las últimas 24 horas. Fixed: `el resumen cuenta las últimas 24 horas`. Lo halló la revisión automática.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T160 | 2026-12-28 | El CSV de cortes de luz publica el detalle que escribe la empresa, sin correos, celulares ni DNI | Un nombre propio escrito en ese texto no se detectaría y quedaría en un repositorio público | Es lo único que explica el corte, Osinergmin ya lo publica, y en 662 cortes no se halló ningún nombre de persona con una búsqueda por palabras | Si aparece un nombre en `cortes_luz.csv` |
