# 2026-12-31 · De Pisco a Huancayo, con su advertencia

Pedido del propietario: insistir, buscar la causa y corregir. Una de las ocho rutas entre ciudades ya publicadas depende de una vía en emergencia, y la página no lo advertía. Guía: [desvíos](../tablero/desvios.md). Sigue a [los desvíos, en una sola versión](2026-12-31-desvios-version-unida.md).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Se comparó la lista publicada, ruta por ruta, con los puntos de Provías Nacional y del MTC leídos el 30 de diciembre a las 23:12: 367 puntos. Tres rutas tienen un paso restringido sobre su línea: `aqp-01` y `pun-02`, que ya llevaban advertencia, y `cen-05`, de Pisco a Huancayo, que no: km 170+200 de la PE-28A, erosión de una alcantarilla | Sin prueba: es una lectura |
| R1 | `cen-05` salía como «Solo si se cierra», sin advertencia, y dejaba la emergencia vial en una nota al final y sin su fuente. Papeles: DOM, UXA | «lo publicado no presenta como abierto lo que nadie confirmó», en `tablero-desvios.test.mjs` |
| R2 | Ninguna nota de prensa ni oficial del 29 de diciembre al 1 de enero dice dónde estaría cortada la vía. Un pie de foto de Gestión, del 30, la da por bloqueada en Huaytará; repite casi palabra por palabra el de Andina del 18 de febrero, no trae kilómetro y el texto no la nombra. No se usa | Sin prueba: es una lectura |
| R3 y R4 | Rutas y objeciones, abajo | Las que se nombran |
| R5 | Un cambio en `desvios.json` y sus dos fuentes. Nada en el código | `tablero-desvios.test.mjs` |
| R6 | Quitar la advertencia, su aviso corto o una de sus fuentes hace fallar la prueba | `tablero-desvios.test.mjs` |
| R7 y R8 | El recorrido sigue dibujado, a rayas, y su ventana dice primero la advertencia | `tablero-planos.test.mjs` |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Quitar la ruta | El MTC la publicó. Borrarla esconde que existe |
| Poner la PE-28A entre las vías cerradas | Ninguna fuente que se pueda citar da un cierre con lugar y fecha |
| **Dejarla «Solo si se cierra», con la emergencia y el paso restringido por delante** | Elegida |

1. La página presentaba el plan sin decir que su vía está en emergencia y con un paso restringido. Fixed: «lo publicado no presenta como abierto lo que nadie confirmó».
2. Quien solo mira la lista no abre la ventana. Fixed: el aviso corto va junto al nombre («lo publicado: cada advertencia va en la ventana y, corta, junto al nombre»).
3. Diez departamentos abrían su lista con «no se pudo leer»: una nota del proyecto, no un dato para quien viaja. Se quitó de la página y queda en la guía de [desvíos](../tablero/desvios.md). Fixed: «lo publicado: ningún texto cuenta qué no pudo leer el proyecto».
