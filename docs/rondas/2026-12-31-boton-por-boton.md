# El Tablero, botón por botón

Un recorrido automático tocó todo lo que se puede tocar en cada pantalla, a 1366 y a 390 px, con el documento del 29 de diciembre: botones, menús, selectores, pliegues, ventanas y departamentos. En cada paso miró cinco cosas: errores de la página, textos como «undefined», algo que se sale a lo ancho, una ventana vacía y un botón tapado.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Las pruebas de cada pantalla tocan lo suyo. Ninguna tocaba una pantalla después de otra elección, y ahí estaban las dos fallas | `con la semana elegida, una capa que solo trae un día lejano no lo da por el elegido` |
| R1 | En «Lo que viene», con «días 8 a 14» elegidos, la ventana de un departamento decía «undefined 0, elegido en el mapa» | `con la semana elegida, una capa que solo trae un día lejano no lo da por el elegido` |
| R2 | En la sala, la cinta al pie tapaba «Pausar» y el menú, que van fijos abajo. Con ocho pestañas, además, los botones tapaban «Datos públicos»: ahora el menú va encima | `test_en_la_sala_no_tapa_los_botones_ni_el_menu` |
| R3 | Dejar el recorrido como prueba de cada cambio: tarda más de media hora y casi todo lo repiten las pruebas de cada pantalla. Quedan solo las pruebas de lo que encontró | `test_en_la_sala_no_tapa_los_botones_ni_el_menu` |
| R4 | Se vio fallar cada prueba nueva sin su arreglo | `test_en_la_sala_no_tapa_los_botones_ni_el_menu` |
| R5 | «por 100 000 habitantes» estaba solo en la leyenda, que en un teléfono queda fuera de la pantalla. Va junto al título del mapa | `test_el_mapa_del_dengue_deja_ver_que_departamento_tiene_mas` |
| R6 | axe marcaba «área tocable tapada» en lo que quedaba detrás de la cinta al abrir. Se alcanza al deslizar: ahora mide con la cinta suelta | `test_los_disenos_y_el_armador_cumplen_wcag_segun_axe` |
| R7 | WCAG 2.4.11: en un teléfono, lo que se enfoca con el teclado no queda detrás de la cinta | `test_en_un_telefono_lo_que_se_enfoca_con_el_teclado_no_queda_debajo` |
| R8 | El recorrido se repite en el sitio publicado, con los datos de ese día | sin prueba: es una revisión a mano |

## Revisión en contra

| Qué puede salir mal | Qué se hizo |
|---|---|
| Soltar la cinta al medir esconde un botón que de verdad no se alcanza | Fixed: aparte se comprueba que lo enfocado no queda debajo (`test_en_un_telefono_lo_que_se_enfoca_con_el_teclado_no_queda_debajo`) y, en la sala, que nada queda tapado. `test_en_la_sala_no_tapa_los_botones_ni_el_menu` |
| El recorrido da por bueno un botón que no hace nada | Accepted: mira que nada se rompa, no que cada botón haga lo suyo; eso lo cuidan las pruebas de cada pantalla |
