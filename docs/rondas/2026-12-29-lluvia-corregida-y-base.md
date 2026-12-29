# La lluvia que daba de más, y la base que se llenaba

Encargo del dueño: revisar los puntos débiles del Tablero, probar las rutas alternativas antes de elegir y adelantarse a lo que puede fallar.

| Paso | Qué se hizo | La prueba |
|---|---|---|
| R0 | Se leyeron las rondas, los PR y las incidencias abiertas. La tabla de cortes de agua y la de luz las tocan los PR 389 y 338; la portada de «Lo que viene», el 380; las reglas de `AGENT.md`, el 351 y el 390: aquí no se repiten | Sin prueba: es lectura |
| R1 | Tres fallas: la probabilidad de más de 20 mm daba más del doble de lo que pasa; la base del tablero se llenaba en unos cinco meses; y la página de infraestructura callaba tres ramas y dos servicios porque su prueba tenía la lista escrita a mano | `test_tablero_prospectiva_correccion.py`, `tablero_ingesta.test.mjs`, `test_infraestructura.py` |
| R2 | Representatividad y ecPoint del ECMWF; límites de D1 ([tamaño](https://developers.cloudflare.com/d1/platform/limits/), [`size_after`](https://developers.cloudflare.com/d1/worker-api/return-object/)) | Direcciones en `docs/tablero/prospectiva.md` |
| R3 | Siete rutas para la lluvia y tres para la base, medidas. Hallazgo: la copia del ECMWF en Google Cloud conserva corridas viejas. Con ella hubo 15 días de Perú en vez de 6, y 81 de Colombia | `docs/tablero/prueba-lluvia.json` |
| R4 | Las cinco maneras de estar mal, en `docs/tablero/prospectiva.md` | Las que allí se nombran |
| R5 | `pro_correccion.py`, `tools/ajusta_lluvia.py`, la copia de respaldo en `pro_ecmwf.py`, la limpieza y `baseMB` en `tablero-ingesta.js`, dos avisos en `tablero-vigila.cjs` | Las de arriba |
| R6 | Corrida completa con los datos de verdad: cumple el contrato. Una mutación por prueba nueva | La lista va en el PR |
| R7 | Deriva simulada: 404, 503, una página anti-robots con 200 y un índice sin campos en el ECMWF; una curva dañada de cinco maneras; D1 que no dice su tamaño; el permiso del reloj vencido | `test_si_el_ecmwf_no_entrega_la_corrida_se_toma_de_su_copia`, `test_una_curva_danada_se_dice_y_sale_el_numero_del_modelo` |
| R7, otra vez | Otro hilo del proyecto avisó que el IDEAM había cambiado de reloj. Se comprobó con sus termómetros, se bajaron de nuevo los pluviómetros y se rehízo la prueba de Colombia: de 20, 16 y 11 % a 19, 15 y 10 % | `test_el_dia_del_ideam_se_pide_en_la_hora_de_su_epoca` |
| R8 | El PR | Sin prueba: es el informe |

**Causa común.** Las tres fallas venían de un número escrito una vez y no vuelto a medir: «sin comprobar» quedó como nota al pie del 76 %, «100 KB por documento» siguió
en la cuenta cuando ya pesaba 1,1 MB, y la lista de ramas era de noviembre. Lo que se mide ahora se mide en cada corrida.

## Para la base: lo que se comparó

| Ruta | A 180 días, solo documentos | Por qué |
|---|---|---|
| Como estaba: 7 días completos y un corte diario sin fin | 375 MB y creciendo | Con lo de las áreas pasa de 500 |
| Comprimir lo viejo | Unos 50 MB | Comprimir 1,1 MB gasta más que los 10 ms de proceso del plan gratuito, y nadie lee lo guardado |
| **2 días completos y 60 cortes diarios** | 146 MB, y ya no crece | Elegida |

## Lo que se cede

| N.º | Fecha | Qué se cede | A cambio de qué |
|---|---|---|---|
| T390 | 2026-12-29 | Las probabilidades de más de 50 y 100 mm siguen dando de más: con 40 % o más de pasar de 50 mm, pasó 23 de cada 100 veces. La pantalla lo dice | No bajar, sin prueba, el número con el que se decide actuar. A veces el de 20 y el de 50 mm salen iguales, porque el de 20 no puede quedar por debajo |
| T391 | 2026-12-29 | «Probable» casi no volverá a salir para más de 20 mm. «Lo que viene» cuenta las ciudades desde 40 % y ya no desde 60 %, y lo dice en el nombre. Una zona puede bajar en el orden de «Riesgo» frente a los modelos de ríos | Que un 40 % quiera decir 40 % |
| T392 | 2026-12-29 | «Acierto del pronóstico de lluvia» queda en «Aún son pocos días» hasta tener 5 días posteriores al 27 de diciembre y 30 casos altos | No presumir de un acierto medido con los días del ajuste |
| T393 | 2026-12-29 | Se borran los documentos de hace más de 60 días y las horas de hace más de 2. La primera limpieza después de publicar borra las horas del 24 al 26 de diciembre | Que la base no se llene. Ninguna pantalla los lee |
| T394 | 2026-12-29 | La fecha en que vence el permiso del reloj está escrita a mano en el código y en su documento | El reloj no puede avisar de sí mismo; una prueba exige que las dos digan lo mismo |
