# 2027-01-01 · La carretera al sur sale junto a la señal de GLP vehicular

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Lo que ya falló aquí y vuelve a tocar: una tabla de vías a medias leída como si no hubiera cierres, «restringido» contado como cerrado, un dato viejo dicho como de hoy, y una fuente caída que se llevaba a las demás | `test_glp_via.py`: cada una se simula |
| R1 | La señal depende de una sola lista, la de OSINERGMIN, y el 1 de enero esa lista llegó vacía. El propietario pidió buscar otras fuentes para no depender de ella. Papeles: DOM, DSV, UXA, PRL, QRE | Sin prueba: es el pedido |
| R2 | Se compararon 17 fuentes. Primera, los cierres de la Panamericana Sur en los reportes del MTC, que el proyecto ya guarda dos veces al día: no miden los grifos, así que no fallan con la lista. Segunda, la prensa del sur, que no entra aquí. Con los 19 reportes del 20 al 31 de diciembre de 2026, el cierre se podía saber el 24; la señal de los grifos salió el 28 en Arequipa y el 29 en Tacna | `test_glp_via.py`: los 19 reportes de verdad, uno por uno |
| R3 | Dónde ponerlo: (a) una clave más en el documento de la señal; (b) un documento aparte; (c) leer en la pantalla las vías que el Tablero ya tiene. Se eligió (a), abajo | `test_glp_flujo.py` |
| R4 | Las objeciones, abajo | Las pruebas que se nombran |
| R5 | Un módulo que lee las tres tablas y aplica la regla, otro que lo dibuja, un paso propio en la publicación, una clave opcional en el contrato y su interruptor, `carretera` | `test_glp_via.py`, `senal-glp-via.test.mjs`, `test_glp_flujo.py` |
| R6 | Se rompió el programa de 36 maneras, una por vez: 35 las vio alguna prueba y una no, la de un reporte con un cierre sin kilómetro en medio de dos sin cierres. Con un caso nuevo se ven las 36. También apareció un estado con nombre de función de JavaScript que salía como «[object Object]»: ahora es «s/d». Contrato, 115 de 115 comprobaciones. Las pruebas del navegador y las que usan `httpx` no corrieron aquí: corren en GitHub | `test_glp_via.py`, `senal-glp-via.test.mjs` |
| R7 | Se simuló: rama que no llega, tabla que falta, columna renombrada, fecha o departamento que no se entiende, tablas de corridas distintas, cuenta que no cuadra con el resumen del MTC, cierre sin kilómetro, kilómetros al revés, días sin reporte, reporte viejo, interruptor sin la clave y un estado desconocido. En todas, la cuenta de los grifos sale igual | `test_glp_via.py`, `test_glp_flujo.py`, `senal-glp-via.test.mjs` |
| R8 | Falta: la primera publicación de verdad con la rama, otro cierre con el que medir la regla y avisar a quien lleva la pantalla del Tablero antes de fusionar. Volver atrás: `"carretera": false` en `config/senal-glp.json` | Sin prueba: es el informe |

## Decision red team

**La decisión:** decir en el documento de la señal, como un hecho aparte, si la Panamericana Sur figura cerrada entre los km 440 y 980.

Las otras dos:

* **Un documento aparte.** A favor: una falla de uno no toca al otro. En contra: otro pedido de la pantalla y cambios en cuatro archivos comunes del
  Tablero que varios PR abiertos también tocan. La separación que importa ya se tiene: módulo, paso e interruptor propios, y la pantalla dibuja
  los grifos aunque la carretera venga mal.
* **Leer en la pantalla las vías que ya tiene el Tablero.** A favor: nada nuevo que bajar. En contra: ese documento trae solo los cierres de ahora,
  sin los reportes anteriores, y sin ellos no hay «dos seguidos».

Cómo podría estar mal:

1. «Figura cerrada» se lee como «falta GLP». Fixed: el renglón dice que es el estado de la vía y no cuánto GLP queda, y se prueba que ningún estado diga «sin gas», «falta», «desabastecimiento» ni «alerta» (`senal-glp-via.test.mjs`).
2. «No figura cerrada» se lee como «hay gas». Fixed: se dice «no figura cerrada», nunca «abierta», «abastecido» ni «normal» (`senal-glp-via.test.mjs`).
3. Una lectura a medias sale como vía sin cierres. Fixed: la cuenta de los dos últimos reportes se compara con la del resumen del MTC, y las tres tablas tienen que ser de la misma corrida; si no, «s/d» (`test_glp_via.py`).
4. Una falla de las vías se lleva la señal de los grifos. Fixed: van en pasos distintos, el módulo no lanza errores y la pantalla los dibuja por separado (`test_glp_flujo.py`, `senal-glp-via.test.mjs`).
5. Da falsas alarmas a menudo. Gap: con doce días de reportes no se puede medir. En 2026 hubo al menos tres cierres sin desabastecimiento, según la prensa. Trade-off T1980.
6. Un bloqueo por protesta no aparece en el reporte del MTC. Gap: en los doce días no salió ninguno. Trade-off T1982.
7. Un tramo mal escrito por el MTC, con la ruta PE-1N en un departamento del sur o los kilómetros al revés, se pierde. Fixed: se lee como PE-1S y se ordenan (`test_glp_via.py`).
8. Se suma a la señal de los grifos y la infla. Does not apply: no entra en ninguna cuenta. El documento de los grifos es el mismo con y sin ella (`test_glp_flujo.py`), y su dibujo también (`senal-glp-via.test.mjs`).

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T1980 | 2027-01-01 | Se propone con un solo caso medido | No se sabe cuántas veces al año diría «cerrada» sin que después falte GLP | Dice un hecho de la vía, con su fuente y su fecha, y no un pronóstico. No avisa a nadie ni cambia la cuenta de los grifos | Con el siguiente cierre de dos reportes, y en julio de 2027 con seis meses de reportes |
| T1981 | 2027-01-01 | «Restringido» no cuenta como cierre | Un paso restringido muchos días puede frenar camiones y no se dice | En diciembre y en los bloqueos con paso por horas no faltó GLP; contarlo daría avisos casi todo el verano | Con el siguiente desabastecimiento en el sur |
| T1982 | 2027-01-01 | Solo el reporte del MTC | Los bloqueos por protestas pueden no salir | La otra fuente, la SUTRAN, rechazó los pedidos del proyecto y no se insiste | Si la SUTRAN publica datos abiertos, o si falta GLP por un bloqueo que aquí no salió |
| T1983 | 2027-01-01 | El tramo termina en el km 980, en la entrada a Arequipa | Un cierre más al sur, que aísla a Moquegua y Tacna, no se dice | La regla se escribió y se midió con ese tramo; cambiarlo sin un caso sería adivinar | Con un cierre al sur de Arequipa |

Not reviewed by DOM, DSV, UXA, PRL, QRE.
