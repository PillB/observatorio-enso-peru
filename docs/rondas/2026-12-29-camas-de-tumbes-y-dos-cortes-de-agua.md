# 2026-12-29 · Camas de Tumbes y dos cortes de agua con dos fechas

**Pedido.** La otra cuenta comparó el Tablero con sus fuentes y encontró dos cosas por mirar.

| Ronda | Qué se miró | Resultado |
|---|---|---|
| R1 | Camas de Tumbes en el panel del MINSA, el 29 de diciembre | Declaró 30 ocupadas por dengue y ninguna fila de camas de hospital. El motivo decía «Ningún hospital de este departamento declaró sus camas»: falso |
| R2 | El motivo | Si falta una sola de las dos, dice cuál y que la otra sí se declaró, sin la cifra. `test_si_declaran_unas_camas_y_no_las_otras_no_dice_que_nadie_declaro` |
| R3 | Agua, corte 079661 de Ilo: retorno el 04/01/27 en una columna y el 28/12/26 en la otra | El 079662, anotado dos minutos después, es el mismo corte con el retorno corregido: 28/12/26 12:00 en las dos. Ya terminó |
| R4 | Agua, corte 079643 de Arequipa: 28/12/26 y 28/01/27 | El mismo día con un mes de diferencia: un mes mal escrito, no un corte de 32 días |

**Decisión sobre el agua.** No se cambia nada. En los 31 días leídos, solo esos dos cortes tienen dos fechas a más de tres días, y en los dos la más
temprana, que es la que usa `_fin`, es la que se sostiene. Un aviso de «podría seguir» sería falso en ambos.
