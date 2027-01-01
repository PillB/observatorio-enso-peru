# 2026-12-31 · El Chira en Sullana lleva un color provisional

**Pedido.** El dueño aprobó usar 1800 y 2500 m³/s como cortes del Chira, rotulados como provisionales.

**Qué pasaba.** El informe del PECHP llegaba sin color. El 30 de diciembre el río marcó un máximo de 3060 m³/s en Sullana y en la tabla se leía «Conteo».

**Qué cambia.** El máximo de 24 horas en la presa Sullana va en ámbar desde 1800 y en rojo desde 2500: en el color del tema, en la ventana de su número y en su fila del
detalle. En los tres sitios dice que es un corte provisional del equipo. El nivel del SENAMHI no cambia.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Se leyó cómo se pinta hoy un río: el color oficial sale de `nivel`, el del equipo de `cortes-gravedad.js`, y el PECHP no tenía ninguno de los dos | Sin prueba: es la lectura, y la de R1 la fija |
| R1 | Meta: ver el color justo desde 1800 y 2500, y que se lea «provisional» sin abrir otra página. Roles: DOM, UXA, DSV y QRE | `tablero-chira.test.mjs`, «ámbar justo desde 1800 y rojo justo desde 2500…» |
| R2 | 1836 informes diarios del [PECHP](https://servicios.regionpiura.gob.pe/datosh) desde 2016 contra las noticias de desbordes: de 1300 a 1799, 0 en 11 crecidas; de 1800 a 2499, 1 en 3; desde 2500, 4 en 6 | Sin prueba: es la evidencia, y su sustento va en la ventana del número |
| R3 | Otras rutas, en la revisión de abajo | Sin prueba: es la comparación que decide |
| R4 | Siete formas de fallar, en la revisión de abajo | `tablero-chira.test.mjs`, «no vale para otro punto…» y «un informe atrasado o sin la cifra…» |
| R5 | Una medida nueva y su corte con `estado: 'provisional'`; la fila del detalle lee el mismo corte, para que no haya dos números que cuidar | `tablero-formulas.test.mjs`, «cada medida con corte lee la familia, la unidad y la historia que le tocan» |
| R6 | Ocho daños a propósito: leer el caudal de las 07:00, mover cada límite, quitar «provisional», leer otro punto, decir «en el país», perder el mayor de las estaciones y rotular un dato atrasado. Cada uno hace fallar una prueba; el último no lo hacía y se agregó | `tablero-chira.test.mjs` |
| R7 | En pantalla, con el día archivado, en 390 y 1280 px. Ahí se vio que la ventana decía «la fuente solo da el total del país», que aquí es falso: se corrigió | `test_el_detalle_de_rios_pinta_sullana_y_dice_que_es_provisional` |
| R8 | Lo que no se resuelve aquí, en Queda | Sin prueba: es lo que falta |

## Decision red team

La decisión: pintar el máximo de 24 horas en Sullana con el semáforo del equipo, y no como un nivel.

Otras rutas:

- Que el robot mande un `nivel`: quedaría junto a los oficiales, en la franja de avisos y en el titular, como si lo dijera una institución.
- Pintar el caudal de las 07:00: fue la primera versión, y era un error (punto 1).
- Pintar también Poechos, La Ardilla y El Ciruelo: no hay evidencia de ninguno.

Cómo podría estar mal:

1. Los cortes se comparan con otra cifra. Fixed: salieron de máximos de 24 horas. En 25 de los 58 días con 1800 o más, el de las 07:00 daba un color más bajo. Lo avisó la revisión de
   la página de los expertos; «no vale para otro punto, ni para el caudal de las 07:00, que es menor».
2. Pasa por un aviso oficial. Fixed: no entra en la franja, ni en el titular, ni en la cuenta de estaciones; «el nivel del SENAMHI sigue mandando…».
3. Nuestro verde tapa un rojo del SENAMHI. Fixed: manda el peor; la misma prueba.
4. Falta el informe y el tema queda en verde. Fixed: cuenta como dato que falta; «un informe atrasado o sin la cifra no pinta ni da verde».
5. El río ya bajó y sigue en rojo. Trade-off T1900.
6. Con menos de 1800 también se inunda. Trade-off T1901.
7. Son 9 crecidas desde 1800: un caso más mueve el corte. Trade-off T1902.

| N.º | Qué se eligió | Qué cuesta | Por qué |
|---|---|---|---|
| T1900 | El color es el del máximo de las 24 horas antes de las 07:00 | Puede seguir en rojo hasta un día después de que el río bajó | Es la cifra con que se hizo el estudio, y avisar de menos cuesta más que avisar de más |
| T1901 | Bajo 1800, el número va en verde y su fila sin color | En 2023 hubo desbordes aguas abajo con unos 1325 a 1495 m³/s, y el verde podría leerse como «no pasa nada» | En todo el semáforo verde es «no llega a su corte»; la ventana dice que puede haber terrenos con agua y que manda el SENAMHI |
| T1902 | Se publica con pocos casos | El corte puede cambiar | Lo pidió el dueño, rotulado; cambiarlo es una línea en `cortes-gravedad.js` |
| T1903 | Si el PECHP no publica su informe, al tema le falta un dato | Sin ninguna alerta, el tema dice «Incompleto» y no verde | Un río que nadie midió no es un río tranquilo |
| T1904 | La prueba de textos visibles deja pasar «corte provisional», y ninguna otra forma | Otro corte podría usar esa frase sin que la prueba lo note | El dueño pidió que el Chira lo diga; no dice que falte aprobarlo |

**Queda.** Que un ingeniero del río confirme o cambie los dos cortes.
