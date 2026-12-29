# 2026-12-28 · La página no pierde el lugar de la persona, y se puede leer con letra grande y alto contraste

La vuelta del 25 de diciembre dejó 17 hallazgos confirmados sobre moverse por el sitio y sobre leerlo sin ratón, con la letra
grande o con un lector de pantalla. Casi todos los saltos venían de una sola causa: cada cambio de la dirección pintaba la
pestaña entera de nuevo y la llevaba al principio, o al Resumen.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | «Saltar al contenido», lo primero que encuentra quien usa el teclado, sacaba a la persona de la pestaña que leía y la dejaba en el Resumen. «Cómo se usan mis datos» hacía lo mismo y borraba el formulario. Atrás volvía siempre al principio de la página anterior | `test_saltar_al_contenido_no_cambia_de_pestana`, `test_un_enlace_a_una_parte_la_muestra_y_atras_vuelve` |
| R1 | Meta: la persona sigue donde estaba, salvo que pida otra pestaña; y todo lo que dice el color o el ratón se puede saber sin ellos. Puertas G3b, G4 y G6. Roles: UXA, QRE y DOM (los niveles en alto contraste) | Las de abajo |
| R2 | La cabecera mide de 50 a 164 píxeles y el sitio le dejaba siempre 76. En una pantalla de 640 × 400 (una computadora con el zoom al doble) ocupaba hasta el 46 %. En la versión A, tres pestañas quedaban fuera del menú en cualquier computadora: necesitaba 1 515 píxeles y tenía 1 240. Con un tema de contraste de Windows desaparecían los colores de los niveles, las leyendas y la pestaña actual. En la Memoria de Piura, 13 tablas anchas tenían 10 nombres para un lector de pantalla | `test_ruta.py` |
| R3 | Rutas: arreglar cada control por separado (así estaba: cada pestaña tenía su parche, y siempre faltaba el siguiente); usar la Navigation API del navegador (los teléfonos con un navegador de antes de 2026 no la tienen); o separar en un solo sitio qué pide una dirección y recordar el lugar de la persona. La tercera | `ruta.test.mjs` |
| R4 | Abajo | Abajo |
| R5 | `lib/ruta.js` (qué pide una dirección y dónde estaba la persona en cada paso del historial), `lib/lugar.js` (toma y repone el lugar: el título que tiene delante, lo abierto, lo escrito y el foco), `app.js` (una pestaña nueva, un estado, una vuelta), `sitio.js`, el recorrido de «Mi zona», y en `app.css` las medidas de la cabecera, el alto contraste y los textos en `rem` | `test_ruta.py`, `test_tour.py` |
| R6 | 60 mutaciones al azar (semilla 2816) de las 284 posibles en el JS de la rama: las pruebas atrapaban 19; con las pruebas nuevas, 34. **Quedan 26 sin atrapar**, la mayoría en `lib/lugar.js` (cómo reconoce un elemento sin id y sus guardas). La suite completa del navegador encontró además cinco fallos de verdad, corregidos | `test_lo_que_se_toma_de_una_vista_vuelve_a_su_sitio_aunque_no_tenga_id`, `test_atras_repone_lo_escrito_y_el_foco_sin_abrir_el_teclado_del_telefono`, `test_atras_repone_el_filtro_pulsado_y_lo_abierto`, `test_en_la_version_b_el_teclado_abre_la_seccion_plegada_y_su_boton_no`, `test_tocar_en_el_menu_la_pestana_en_que_se_esta_lleva_a_su_principio` |
| R7 | Atrás mientras la vista todavía baja sus datos; Atrás desde una parte de la página; dos avisos del navegador por el mismo cambio; recargar; una dirección mal escrita; lo guardado por otra versión del sitio; 45 pasos seguidos; un enlace abierto con Ctrl; un campo que la persona ya cambió; la letra al doble; una pantalla de 640 × 360; el teléfono de lado | `ruta.test.mjs`, `test_atras_devuelve_al_lugar_donde_estaba`, `test_en_una_pantalla_baja_la_cabecera_deja_leer`, `test_la_letra_grande_agranda_todo_el_texto_sin_salirse` |
| R8 | Informe en el PR. Para volver atrás: revertir el PR | Sin prueba: es un informe |

## Revisión independiente

**UXA, QRE, DOM, PRL y SEC, G4, sobre `ad7b34c7e`: VETO.** Pasar de la B a la A y volver escondía avisos; un enlace
inventado escribía su texto en el aviso de arriba. Cinco hallazgos más: el Asistente podía volver con «Buscando…» para
siempre, volvía marcada la aceptación, el nombre del distrito quedaba en el almacenamiento, el menú se salía con la letra
agrandada y una prueba afirmaba algo que no era cierto.

**Sobre `ab45c61b0`: APPROVE WITH CHANGES.** La misma revisión retiró el veto y dejó tres cambios menores: una respuesta
a medias guardada para volver, una frase de `maquinas-de-estado.md` y el menú con más espacio entre letras. Los tres se
hicieron después; **esos últimos no los ha vuelto a mirar la revisión**. Nadie ha probado el recorrido guiado, las páginas
de baja y preferencias, un lector de pantalla, un teléfono de verdad ni un tema de contraste de Windows.

## Decision red team

1. La página «sostiene» el lugar y pelea con la persona que ya está bajando. Fixed: suelta con el primer gesto (rueda, dedo, tecla o clic), y a los 1,2 segundos de terminar la vista, `lib/lugar.js` `sostiene`; `test_atras_devuelve_al_lugar_donde_estaba` baja con la rueda.
2. Un formulario vuelve con lo que otra persona escribió en el mismo equipo. Fixed: lo escrito vive solo en la memoria de la página; al recargar o al salir queda solo la altura, `ruta.test.mjs` («al recargar queda la altura y nunca lo que la persona escribió»).
3. Al volver, un filtro repuesto por el sitio no coincide con lo que dice la dirección. Fixed: si la dirección es otra, manda ella, y solo vuelve lo escrito en un formulario que sigue sin tocar, `test_elegir_en_las_listas_no_sube_la_pagina_y_atras_vuelve`.
4. En alto contraste, dos niveles se ven iguales. Fixed: cada nivel conserva su color sobre el fondo del tema, o su palabra, `test_con_un_tema_de_contraste_se_ve_lo_que_dice_el_color`.
5. Un enlace viejo muestra el Resumen y la persona cree que es lo que pidió. Fixed: un aviso dice que esa página no existe, `test_una_pagina_que_no_existe_lo_dice`.

## Lo que vio la prueba con la letra de GitHub

Con DejaVu, más ancha, y la letra al doble en un teléfono, el Boletín medía 391 píxeles de 390: la casilla «sin avisos» era más angosta que su palabra. Fixed en la página: la casilla no baja del ancho de su palabra, `test_la_letra_grande_agranda_todo_el_texto_sin_salirse[#/boletin]` con `FONTCONFIG_FILE` de DejaVu (falla sin el cambio).

## Dos hallazgos de la revisión automática de la 409

1. El reloj de 1,2 segundos de una vista anterior soltaba el alto de la vista que se estaba sosteniendo ahora. Fixed: cada sostén quita solo lo suyo, `test_el_reloj_de_una_vista_anterior_no_suelta_la_de_ahora` (falla sin el cambio).
2. Lo que la persona cambiaba mientras la vista se terminaba de cargar quedaba pisado por lo guardado. Fixed: lo tocado no se repone, `test_lo_que_la_persona_cambia_mientras_carga_no_lo_pisa_lo_guardado` (con datos sintéticos; falla sin el cambio).

Revisión independiente de este cambio: APPROVE WITH CHANGES. Lo tocado después de soltar el desplazamiento todavía se pisaba (medio) y dos casos no tenían prueba (bajo). Fixed: `test_lo_que_se_toca_despues_de_soltar_la_pagina_tampoco_se_pisa` y `test_una_seccion_que_la_persona_plego_y_una_opcion_que_cambio_se_quedan_asi`. Estos cambios no pasaron por una segunda revisión.

Hallazgo de la revisión automática de la 416: una vista que se dejaba antes de terminar de cargar seguía anotando toques. Fixed: `render()` la descarta, `test_una_vista_que_se_deja_antes_de_cargar_no_se_queda_escuchando` (falla sin el cambio).

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T267 | 2026-12-28 | Al recargar, o al volver de otro sitio, se repone la altura de la página y no lo escrito ni lo abierto | Quien recarga con la suscripción a medias la escribe otra vez | Guardar un correo en el navegador de un equipo compartido es peor que volver a escribirlo | Si la medición muestra formularios abandonados tras recargar |
| T268 | 2026-12-28 | Cambiar entre las versiones A y B deja a la persona delante del mismo título, aunque el resto de la página cambie de orden | La página puede moverse unos píxeles si el título no existe en la otra versión: entonces se usa la altura | Volver al principio perdía el lugar siempre | Cuando quede una sola versión |
| T269 | 2026-12-28 | En una pantalla baja (menos de 500 píxeles de alto) la fila con el nombre del sitio sube con la página, y en la versión B toda la cabecera | Hay que subir para cambiar de pestaña | Con el zoom al 200 % la cabecera ocupaba casi la mitad de lo que se veía | Si el menú cambia |
