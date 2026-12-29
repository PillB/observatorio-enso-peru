# 2026-12-29 · Los enlaces de dengue y leptospirosis

**Pedido del equipo.** Que cada cifra de dengue enlace la sala diaria de dengue, y las de leptospirosis, la suya. Y comprobar las cifras contra la página.

**Qué pasaba.** Desde que el Tablero prefiere la sala diaria, las cifras de dengue salían de ella con el enlace de la semanal, que tiene otro corte.
Leptospirosis ya enlazaba bien en su tabla. Su hoja no tenía «Para mirar».

**Qué se hizo.** La ficha de dengue enlaza la sala de donde salió la edición: casi siempre la diaria, y la semanal si la diaria no responde. Lo que sale
de la otra, como el pico de 2023 a 2025, lleva su propio enlace. En «Para mirar», cada enfermedad abre su sala diaria.

| Ronda | Qué se miró | Prueba |
|---|---|---|
| R1 | De qué sala sale cada cifra y a cuál enlaza | `test_cada_cifra_enlaza_la_sala_de_donde_salio` |
| R2 | «Para mirar» de cada enfermedad | `tablero-mirar.test.mjs` |
| R3 | Cuatro descargas aparte, sin el código del repositorio, de lo que muestra la sala con corte del 28 de diciembre a las 08:00 | Medición: 177 comparaciones de casos, muertes, semanas y cambios, iguales |
| R4 | Las filas del detalle en pantalla contra la página del CDC, con Playwright | Medición: 156 filas (año, semana 50 y muertes, por departamento), iguales; 28 dicen «Menos de 5 personas» |

**Qué queda por decidir.** La sala ya no muestra la pestaña «Hospitalizados» de dengue: su tabla está oculta, y el lector la recibe porque la pide. El
Tablero publica de ahí los hospitalizados por dengue. En leptospirosis sí se ve. Este cambio no lo toca.
