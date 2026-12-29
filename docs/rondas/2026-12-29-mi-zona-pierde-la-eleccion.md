# «Mi zona» volvía al lugar de antes

`test_los_avisos_y_las_listas_no_esperan_a_la_historia` falló en la CI del PR 399, que no toca esa página. No era azar de la prueba: con los archivos de
`main` falló 3 de 24 veces en un equipo cargado. Quien elegía un departamento mientras la página cargaba podía volver al de antes, sin que nada lo dijera.

| Paso | Qué se hizo | La prueba |
|---|---|---|
| Causa 1 | Tras «Reintentar», `lib/lugar.js` repone al final los campos que había, también los que la persona cambió mientras tanto. Ahora lo que ella tocó manda | `test_lo_que_se_elige_tras_reintentar_no_vuelve_al_lugar_de_antes` |
| Causa 2 | Al llegar los nombres, `zona.js` volvía a armar las listas con el lugar de la dirección, aunque hubiera una elección esperando sus 400 ms | `test_lo_que_se_elige_mientras_llegan_los_nombres_no_se_pierde` |
| Comprobación | La prueba que falló, 60 veces seguidas con el arreglo: 60 pasan | La misma |

La causa 1 vale para toda vista del sitio que se repinta con «Reintentar», no solo para «Mi zona».
