# 2026-12-28 · Cortes de agua: la hora mal escrita y la ficha que no se volvía a pedir

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | La revisión automática del PR 314 dejó cinco hallazgos y el dueño pidió corregirlos antes de instalar el flujo. Los cinco son ciertos. El segundo no se había reproducido: ocurre si la ficha de un corte publicado falla el día que llega su duplicado | `una ficha que falló se vuelve a pedir con su grupo, aunque el registro no haya cambiado` |
| R1 | Corregir los cinco sin cambiar las columnas del CSV ni activar el flujo | `el CSV trae todas las columnas que exige el Tablero` |
| R2 | Las 1199 filas publicadas (`bbacfbd2`) contra el registro de la Sunass, leído el 28 de diciembre por la noche. Una tiene la hora mal: 079661 (Pacocha) sale con retorno el 4 de enero a las 12:00, 175 horas en rojo, y la otra columna dice 28 de diciembre a las 12:00, 7 horas. 079643 está bien en el CSV: su error está en la columna que no se leía | Comparación hecha a mano, una sola vez |
| R3 | Hora: marcar `horario_dudoso` y quitar el color (pierde un corte que sí tiene una hora creíble) o la regla de `_fin`. Elegida la segunda, para que el flujo y el sitio digan lo mismo. Relectura: leer `sin_ficha` del estado anterior o una lista aparte. Elegida la lista, `por_releer`, porque `sin_ficha` olvida lo pendiente cuando una corrida a mano pide otras fechas | `el flujo y el sitio eligen la misma hora de retorno`; `el estado anota las fichas por releer: las que fallaron ahora y las de otras fechas` |
| R4 | Siete objeciones abajo | Las de cada una |
| R5 | `n8n/lib/cortes.js`, `n8n/cortes-agua.mjs`, `n8n/nodes/cortes-elegir-fichas.js`, `n8n/nodes/cortes-armar-csv.js` y la nota | `n8n/test/cortes-agua.test.mjs` |
| R6 | Doce fallas puestas a propósito, dos o más por cada uno de los dos primeros hallazgos. Cada una hizo fallar una prueba | `n8n/test/cortes-agua.test.mjs` |
| R7 | Horas iguales al inicio, anteriores, separadas justo tres días y un corte real de un mes; estado que no existe, que no abre y con códigos de otras fechas; ficha caída con duplicado, en n8n real | `n8n/test/e2e-cortes.mjs` |
| R8 | Sin verificar: que la Sunass responda desde AWS. Falta la revisión de quien no lo escribió | Sin prueba: informe |

## Decision red team

Alternativa: dejar solo la marca de duda, sin elegir una hora.

1. La hora más tardía cambia filas que hoy usan la de restablecimiento. Does not apply: son 15 de 1199, 13 de ellas por dos horas o menos, y es la que ya usa el sitio para los cortes en curso. En 078755 suma 23,5 horas y puede ser un día mal escrito; no llega a tres días, así que la regla no lo nota.
2. Dos horas mal escritas e iguales no se notan. Gap: no hay otro dato con qué comparar; está en los límites de la nota.
3. Un corte real de un mes podía recortarse. Fixed: si las dos horas lo dicen, vale (079044), `una hora de retorno con el mes o el día mal escrito no se publica como un corte de cientos de horas`.
4. Un código que la Sunass borre quedaría en `por_releer` para siempre. Does not apply: es una línea en `estado.json`, no pide nada ni cambia el resultado.
5. Exigir contexto a «quebrada» perdía frases reales, como «la quebrada se ha activado». Fixed: la regla se invirtió. Cuenta siempre, salvo justo detrás de AA.HH., urbanización o una calle, `una quebrada explica el corte, salvo que sea claramente el nombre de un lugar`. Las 1101 fichas de diciembre revisadas conservan su causa, y diez nombran una quebrada: las dos versiones pasaban esa comparación, así que sola no bastaba. Una versión intermedia también quitaba «sector Quebrada X» y «en Quebrada X» y perdía otras frases reales; se descartó, y esos nombres quedan como límite en la nota. Lo halló la revisión automática.
6. Si `estado.json` no abre, seguir sin él repetiría el defecto. Fixed: la corrida se detiene, como con el CSV; que no exista todavía no es un error.
7. Una ficha pendiente que falla otra vez, sola o con su gemela, pasaba el límite de una de cada cinco y no se publicaba ni el estado. Fixed: el límite cuenta solo las que se piden por primera vez, `una ficha que ya había fallado puede fallar otra vez sin frenar la corrida ni tapar una caída nueva`. Lo halló la revisión automática.
