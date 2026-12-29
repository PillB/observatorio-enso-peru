# 2026-12-29 · Cortes de agua: cada tres horas, sin que una ficha caída lo frene

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Quien mantiene el flujo pidió más corridas al día. Con más corridas hay pocas fichas nuevas en cada una, y ahí una sola que no abre pasa de una de cada cinco: la corrida se detiene, no la anota en `por_releer` y la siguiente choca con la misma | `una o dos fichas caídas no detienen la corrida; tres o más, si pasan de una de cada cinco, sí` |
| R1 | Correr a las 7, 10, 13, 16, 19 y 22, pedir a la Sunass lo mínimo y no dejar el CSV parado por una o dos fichas. Sin tocar las columnas ni encender el flujo | `el CSV trae todas las columnas que exige el Tablero` |
| R2 | La corrida del 28 de diciembre pidió 185 fichas y anotó 45 cortes nuevos: casi todo era relectura de los últimos días | Una sola corrida, leída en `estado.json` de `data-cortes-agua` |
| R3 | Relectura: en cada corrida (seis veces las mismas fichas) o una vez al día. Elegida la segunda, con `revision` en `estado.json`. Límite: quitarlo en corridas chicas o exigir además más de dos fichas. Elegida la segunda, que sigue parando si caen tres de tres | `n8n/test/cortes-agua.test.mjs` |
| R4 | Cinco objeciones abajo | Las de cada una |
| R5 | `n8n/cortes-agua.mjs`, `n8n/lib/cortes.js`, `n8n/nodes/cortes-elegir-fichas.js`, `n8n/nodes/cortes-armar-csv.js` y la nota. `n8n.yml` corre también si cambian los dos lectores del Tablero que estas pruebas usan | `n8n/test/cortes-agua.test.mjs` |
| R6 | Fallas puestas a propósito en el límite y en la relectura diaria. Cada una hizo fallar una prueba | `n8n/test/cortes-agua.test.mjs` |
| R7 | Una de una, dos de dos, dos de tres, tres de tres, tres de nueve y tres de quince fichas caídas; y el flujo entero en n8n real | `n8n/test/e2e-cortes.mjs` |
| R8 | Sin verificar: que la Sunass responda desde AWS. Falta la revisión de quien no lo escribió | Sin prueba: informe |

## Decision red team

Alternativa: dejarlo una vez al día.

1. Seis corridas cargan más a la Sunass. Fixed: lo reciente se relee solo en la primera corrida del día que termina bien; las demás piden lo nuevo, lo cambiado y lo pendiente, `n8n/test/cortes-agua.test.mjs`.
2. Si la Sunass deja de dar fichas y ese día solo hay una o dos nuevas, la corrida sale `parcial` y no en error. Gap: quedan nombradas en `sin_ficha` y `por_releer`, y al día siguiente la relectura pide muchas más y sí se detiene.
3. Una corrección del PDF hecha a mediodía se ve al día siguiente. Gap: el registro no da la versión de la ficha; si cambia el registro, se relee en la corrida siguiente.
4. Una corrida a mano con otras fechas podría dar por hecha la relectura del día. Fixed: solo cuenta si cubre los últimos días, `n8n/test/cortes-agua.test.mjs`.
5. El Tablero avisa cuando la tabla pasa de 36 horas (`HORAS_TABLA`), pensado para una lectura diaria. Does not apply: con más lecturas el aviso sigue siendo cierto, y la noche y un día con el equipo apagado caben en ese plazo.
