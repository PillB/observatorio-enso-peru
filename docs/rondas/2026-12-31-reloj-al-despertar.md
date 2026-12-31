# 2026-12-31 · Una página que durmió con un pedido en camino ya no muestra lo de ayer como de hoy

**Pedido.** En el PR 547, que solo cambia el nombre del programa, falló una prueba del navegador: después de 24 horas, la lluvia seguía diciendo «79» y no «s/d».
Hallar la causa, no repetir la prueba hasta que pase.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Se leyó la corrida que falló y las 15 últimas corridas fallidas de `ci.yml` desde el 30 de diciembre: ninguna otra falla en esta prueba. El PR 553 arregla otras dos pruebas que fallan a veces, no esta | `test_una_pagina_abierta_desde_ayer_vuelve_sola_y_mientras_tanto_dice_que_decia` |
| R1 | Meta: lo que llega después de su plazo no cambia la hora de la página ni pasa por recién llegado | `tablero-vivo.test.mjs` |
| R2 | Causa, abajo. Es de la página, no de la prueba: le puede pasar a una computadora que se cierra con un pedido en camino | `tablero-vivo.test.mjs` |
| R3 | Otras rutas, abajo | Sin prueba: es la comparación que decide |
| R4 | El plazo de 20 segundos se mide también con la hora. Que la sesión se cerró vale aunque llegue tarde; los datos y la hora, no | `tablero-vivo.test.mjs` |
| R5 | El reloj de prueba aprendió a dormir: salta el tiempo y corre una sola vez lo vencido, que es lo que hace un navegador al despertar | `tablero-vivo.test.mjs` |
| R6 | Sin el arreglo, las dos pruebas nuevas fallan, y la primera con el mismo síntoma: 24 horas de desfase | `tablero-vivo.test.mjs` |
| R7 | Se buscó el mismo error en otras partes: solo `consulta.js` lee la hora del servidor | Sin prueba: es una búsqueda en `public/assets/js` |
| R8 | Lo que no se sabe, al final | Sin prueba: es un informe |

## Causa

La página compara la hora del servidor con la del equipo, por si el televisor de una sala la tiene mal. Mide esa diferencia al recibir cada respuesta.

1. La página pide el estado y el equipo se duerme.
2. Despierta 24 horas después. Primero corre el turno del minuto: la sesión venció, se borra lo interno y deja de preguntar.
3. Después entra la respuesta de ayer, con la hora de ayer, antes de que corra el temporizador que la iba a cortar.
4. La página concluye que el equipo adelanta 24 horas, vuelve a dibujar con la hora de ayer y el «79» de ayer sale como de hoy.
5. Como ya no pregunta por datos, nada lo corrige hasta que alguien ingrese.

En la prueba pasa lo mismo cuando la máquina está cargada y la respuesta tarda más que el salto del reloj.

## Decision red team

La decisión: una respuesta que tardó más que su plazo se trata como «El servidor no responde», aunque su temporizador no haya corrido.

Otras rutas:

- Repetir la prueba, o esperar en ella a que llegue la respuesta: la deja en verde y la página sigue con el error.
- No medir la hora con un 401: queda el mismo error con un 200 o un 304, que además pasarían por recién llegados.
- Quitar el ajuste de la hora: un televisor con mal la hora volvería a mostrar edades falsas.

Cómo podría estar mal:

1. La respuesta tardía dice que la sesión se cerró. Fixed: se hace caso igual, porque ocultar lo interno es lo seguro.
2. El equipo corrige su reloj justo durante un pedido. Trade-off T986.
3. Un servidor lento de verdad. Ya se cortaba a los 20 segundos: no cambia.

| N.º | Qué se eligió | Qué cuesta | Por qué |
|---|---|---|---|
| T986 | Medir el plazo con la hora del equipo además del temporizador | Si el equipo adelanta su reloj más de 20 segundos durante un pedido, esa respuesta se descarta y la página dice «El servidor no responde» hasta el minuto siguiente | Un minuto sin datos nuevos se dice solo; lo de ayer como si fuera de hoy, no |

**Lo que no se sabe.** La corrida que falló no guardó en qué orden llegó la respuesta. Que ese orden da el mismo síntoma está probado con el reloj simulado; que fue
ese el de aquella corrida es una inferencia.
