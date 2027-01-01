# El Tablero se llama siempre igual, la cinta va al pie y todos los mapas usan el mismo semáforo

El título cambiaba con la noticia del día y se leía como una clasificación. Los mapas de tasas iban en azul y los de avisos en amarillo, ámbar y rojo: el 15 de Piura, el peor posible, salía azul oscuro.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El título cambiaba solo y no decía qué página es; el 15 no decía de cuánto ni cómo se suma. La cinta, arriba y chica, no se veía; su única opción era detenerla | `test_el_nombre_y_la_etiqueta_mas_larga_van_en_un_renglon_y_lo_grave_en_la_cinta` |
| R1 | El título es un nombre. La noticia no se pierde: va primero en la cinta, con quien la informa y su hora. La cinta pasa al pie, más grande, y se puede ocultar. En los mapas, gris es normal, y siguen amarillo, ámbar y rojo; los cortes no se tocan, porque los deciden los especialistas | `test_los_tonos_del_mapa_van_en_escalera` |
| R2 | WCAG 2.2, 1.4.1 y 2.2.2: el color no va solo y lo que se mueve se puede detener. El semáforo lo usan el SENAMHI y el resto del Tablero | `test_los_niveles_no_se_confunden_con_daltonismo` |
| R3 | Otras dos rutas. Dejar el azul y pintar de rojo solo las cifras altas: el mapa y su número dirían cosas distintas. Un degradado continuo de gris a rojo: se vería más fino, y dos departamentos con tonos casi iguales no se podrían leer en la leyenda | `test_el_mapa_y_el_foco_se_distinguen_en_cada_estilo` |
| R4 | Cinco maneras de equivocarse, abajo | `test_oculta_dice_cuantos_rojos_hay_y_un_toque_la_devuelve` |
| R5 | `hechosEnCinta` separa cada hecho con su tema. La opción `cinta` es de la persona y nace encendida. Los tonos son seis variables; los mapas de cinco cortes llevan `tb-de-5`, que agrega un amarillo. La leyenda dice cómo se llega al 15 | `test_una_vista_guardada_antes_de_que_existiera_la_opcion_la_muestra` |
| R6 | Se miraron las 24 capas del mapa en claro y en oscuro. Mutaciones, cada una hizo fallar su prueba: la cinta otra vez arriba, el foco perdido al volver a mostrarla, oculta sin decir cuántos rojos hay, oculta también en la sala, y el gris cambiado por el azul | `test_la_cinta_va_al_pie_se_ve_sin_bajar_y_no_tapa_lo_ultimo` |
| R7 | Si nada llega al corte, la cinta lleva solo los avisos, y si no hay ninguno lo dice como antes. En papel no hay cinta: la noticia sigue encabezando la hoja | `en la cinta, lo grave que ya pasó va por separado` |
| R8 | Falta ver en la pestaña de combustibles, cuando se una, que su mapa use la escala de cinco si tiene seis tonos | sin prueba: esa pestaña no está en `main` |

## Revisión en contra

| Qué puede salir mal | Qué se hizo |
|---|---|
| Quien oculta la cinta cree que no hay rojos | Fixed: arriba queda «Temas en rojo» con su número, «o más» si falta una fuente y «s/d» si no llegó ninguna. `test_oculta_dice_cuantos_rojos_hay_y_un_toque_la_devuelve` |
| El rojo de un mapa de tasas se toma por un aviso oficial | Accepted: T1870. La leyenda dice qué se mide y la ventana de cada capa, quién pone el color |
| La cinta pegada al pie tapa lo último de la página o lo enfocado | Fixed: `test_la_cinta_va_al_pie_se_ve_sin_bajar_y_no_tapa_lo_ultimo` |
| Sin color, el amarillo claro y el gris se confunden | Fixed: 1,12 a 1 entre cada par de tonos, en los cuatro estilos. `test_los_tonos_del_mapa_van_en_escalera` |
| En el televisor de la sala alguien la dejó oculta | Fixed: ahí se ve siempre. `test_en_la_sala_se_ve_aunque_este_oculta` |

## Lo que se cede

| Nº | Qué | Por qué se acepta |
|---|---|---|
| T1870 | Un mapa de tasas (dengue, camas) usa los colores de los avisos, y el rojo puede parecer una alerta oficial | Un solo semáforo en todo el Tablero. Quien mira de lejos entiende antes el rojo que un azul oscuro, y la leyenda y la ventana dicen de quién es el nivel |
| T1871 | En modo oscuro los tonos no van siempre de más oscuro a más claro: el amarillo brilla más que el rojo | Un rojo más claro que el amarillo sería rosado. Dos tonos seguidos se distinguen igual sin color, y la cifra o la lista van al lado |
| T1872 | En el mapa de totales, el departamento con más casos sale en rojo aunque los casos sean pocos en el país | Ya era el tono más alto. El corte no cambia aquí: lo revisan los especialistas |
| T1873 | En el teléfono, la cinta pegada al pie ocupa dos renglones de la pantalla | Se puede ocultar, y el aviso de lo que falta tiene que leerse entero |
