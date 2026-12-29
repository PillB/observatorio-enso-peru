# «Mi zona» volvía al lugar de antes

`test_los_avisos_y_las_listas_no_esperan_a_la_historia` falló en la CI del PR 399, que no toca esa página. No era azar de la prueba: con los archivos de
`main` falló 3 de 24 veces en un equipo cargado. Quien elegía un departamento mientras la página cargaba podía volver al de antes, sin que nada lo dijera.

| Paso | Qué se hizo | La prueba |
|---|---|---|
| Causa 1 | Tras «Reintentar», `lib/lugar.js` reponía los campos que había, también los que la persona cambió mientras tanto. `main` lo arregló por su lado el mismo día, y se queda esa versión: cubre también botones y secciones plegadas | `test_lo_que_se_elige_tras_reintentar_no_vuelve_al_lugar_de_antes`, que lo prueba en «Mi zona» |
| Causa 2 | Al llegar los nombres, `zona.js` volvía a armar las listas con el lugar de la dirección, aunque hubiera una elección esperando sus 400 ms | `test_lo_que_se_elige_mientras_llegan_los_nombres_no_se_pierde` |
| Causa 3 | Con el arreglo de `main` ya unido, la prueba aún falló 4 de 30 veces. Quien buscaba otro lugar tras «Reintentar» lo veía abrirse, y al terminar la carga volvían la provincia y el distrito de antes: las listas reabrían lo suyo encima. Ahora, si la persona tocó algo y la dirección cambió mientras cargaba, vale la regla que ya había para otra dirección: manda lo que sale de ella | `test_lo_que_se_busca_tras_reintentar_no_vuelve_al_lugar_de_antes`: sin el arreglo falla siempre |
| Comprobación | Las pruebas de estas tres causas, 36 veces en un equipo cargado: 36 pasan | Las mismas |

**Lo que se cede.** En ese caso tampoco vuelve lo que la persona había escrito antes de «Reintentar» en una casilla suelta, fuera de un formulario que
se envía. Con la dirección ya cambiada no se puede saber si aún le servía.

`lib/lugar.js` solo cuenta los toques reales de la persona. `select_option` de Playwright avisa desde un guion y no cuenta, así que la prueba que
fallaba podía seguir fallando con el arreglo de `main`. Ahora elige con el teclado.
