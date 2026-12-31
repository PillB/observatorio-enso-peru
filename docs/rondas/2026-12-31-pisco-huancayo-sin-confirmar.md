# 2026-12-31 · De Pisco a Huancayo, sin confirmar

Pedido del propietario: insistir, buscar la causa y corregir. Una revisión nueva del mapa de Sutran, del 30 de diciembre a las 22:30, contradice una de las ocho rutas entre ciudades ya publicadas. Guía: [desvíos](../tablero/desvios.md). Sigue a [los desvíos, en una sola versión](2026-12-31-desvios-version-unida.md).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Se comparó la lista publicada, ruta por ruta, con la revisión nueva: 23 rutas y 22 cierres. Solo una puede mandar a alguien a una vía cortada: `cen-05`, de Pisco a Huancayo | Sin prueba: es una lectura |
| R1 | `cen-05` salía como «Solo si se cierra», sin advertencia. Sutran marca interrumpida la PE-28A de San Clemente a Ayacucho, y la ruta la usa hasta Rumichaca. Papeles: DOM, UXA | «lo publicado no presenta como abierto lo que nadie confirmó», en `tablero-desvios.test.mjs` |
| R2 | El mapa de Sutran puede ir atrasado: seguía marcando la Carretera Central, que el ministro dio por abierta el 26. Por eso no se afirma el corte: se dice quién lo marca, cuándo y que no hay otra fuente | «lo publicado: cada advertencia va en la ventana y, corta, junto al nombre» |
| R3 y R4 | Rutas y objeciones, abajo | Las que se nombran |
| R5 | Un cambio en `desvios.json` y su fuente. Nada en el código | `tablero-desvios.test.mjs` |
| R6 | Devolver el estado a `previsto`, o quitar la advertencia, hace fallar la prueba | `tablero-desvios.test.mjs` |
| R7 y R8 | El recorrido sigue dibujado, a rayas, y su ventana dice primero la advertencia | `tablero-planos.test.mjs` |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Quitar la ruta | El MTC la publicó. Borrarla esconde que existe y que hay una duda |
| Poner la PE-28A entre las vías cerradas | Una sola fuente, que a la misma hora marcaba cortada una vía ya abierta |
| **Pasarla a «Sin confirmar», con el tramo y la hora** | Elegida |

1. La página presentaba como plan listo una vía que Sutran marca cortada. Fixed: «lo publicado no presenta como abierto lo que nadie confirmó».
2. Quien solo mira la lista no abre la ventana. Fixed: el aviso corto va junto al nombre («lo publicado: cada advertencia va en la ventana y, corta, junto al nombre»).
