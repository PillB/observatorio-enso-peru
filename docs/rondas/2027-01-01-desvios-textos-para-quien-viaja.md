# 2027-01-01 · Los textos de los desvíos, para quien viaja

Pedido del propietario: que ningún texto visible hable de límites, trabajo pendiente o comprobaciones del proyecto; eso va en un documento. Guía: [desvíos](../tablero/desvios.md). Sigue a [de Pisco a Huancayo, con su advertencia](2026-12-31-pisco-huancayo-con-advertencia.md).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Se leyeron todos los textos de la lista, de los trazos y del código que los muestra. Había frases como «deducción nuestra», «no se encontró» o «la fuente no dice», y otras que remitían a listas de Sutran | Sin prueba: es una lectura |
| R1 | Varias de esas frases llevaban dentro una advertencia: borrarlas haría parecer libre una ruta dudosa. Papeles: DOM, UXA | «lo publicado no presenta como abierto lo que nadie confirmó», en `tablero-desvios.test.mjs` |
| R2 | Se volvió a leer la prensa. El 29 de diciembre, Gestión todavía daba interrumpido el puente Crisnejas y restringido el km 373 de Nasca a Abancay: la página decía 22 y 28. Provías Nacional tenía un paso restringido en el km 440+600, antes de Nasca, que la ruta a Arequipa no nombraba | «lo publicado no presenta como abierto lo que nadie confirmó» |
| R3 y R4 | Rutas y objeciones, abajo | Las que se nombran |
| R5 | Textos de 18 rutas y 7 cierres, y los avisos fijos de `desvios-vista.js`, `desvios.js` y `desvios-cortes.js` | `tablero-desvios.test.mjs` y `tablero-desvios-cortes.test.mjs` |
| R6 | Devolver una frase de las quitadas, o quitar una advertencia, hace fallar las pruebas | `tablero-desvios.test.mjs` |
| R7 y R8 | Las pruebas del navegador buscan los textos nuevos | `test_tablero_desvios.py`, en GitHub |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Borrar las frases | Se pierde el aviso de que un puente o una vía puede seguir cerrada |
| Dejar solo «Sin confirmar» | No dice qué punto de la ruta hay que preguntar |
| **Decir el dato con su día y qué preguntar antes de ir** | Elegida. Lo que falta averiguar queda en la guía |

1. Lo deducido podía leerse como seguro al quitar «deducción nuestra». Fixed: se escribe «puede estar en esta ruta» y una prueba lo exige en `moq-01`, `tac-01` y `pun-02`.
2. Sin el motivo, una ruta que no se comparó con los cierres parecería libre. Fixed: dice «Puede haber otro cierre en esta ruta: pregunte antes de ir» («una ruta alterna que no se comparó lo dice, y la que está cortada lo dice en las tres listas»).
3. Una frase así puede volver con la próxima actualización de la lista. Fixed: «lo publicado: ningún texto cuenta qué no pudo leer el proyecto» revisa rutas, cierres, emisores y trazos.
