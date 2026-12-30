# 2026-12-30 · «Lectura»: tamaño, contraste, letra, espacio y sin movimiento

Pedido del propietario: que «Personalizar» incluya opciones de accesibilidad «based on best research and science such as high contrast, dyslexic
friendly fonts and increase and decrease font point size». Los estilos y los efectos van en otros grupos de la misma ventana.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | En una pantalla ancha la letra se mide con la ventana: agrandar la página al 110 % en el navegador no agrandaba nada hasta que las secciones se apilaban. No había más contraste que el claro y el oscuro | `test_agrandada_no_se_corta…` |
| R1 | Cinco opciones en un grupo, arriba de la ventana: quien necesita la letra grande no tiene que buscarla. Papeles: UX, DSV, QRE | Las de abajo |
| R2 | Abajo, «Lo que dicen los estudios» | Ninguna |
| R3 | Tamaño. 1: `zoom` de CSS (las tres columnas quedaban aplastadas, porque las reglas de ancho no se enteran). 2: solo agrandar la letra (cortaba textos). 3: decirle a la gente que use el navegador (R0). Elegida 4: agrandar la letra y correr en la misma proporción las medidas de todas las reglas `@media`, que es lo que hace el navegador | `una consulta de ancho se mueve…` |
| R4 | Abajo | Las que se nombran |
| R5 | `lectura.js` decide y pone atributos en `<html>`; `tablero-lectura.css` los viste y va última; la elección queda en `preferencias.js`, en `lectura` | `tablero-lectura.test.mjs` |
| R6 | Cuatro pantallas, tres ventanas y siete opciones: nada cortado, ninguna palabra partida y nada de lado. Los otros cinco diseños, con las dos letras. El contraste lo mide axe, con su regla AAA, en claro y oscuro | `test_tablero_lectura.py` |
| R6b | Una revisión independiente halló nueve faltas que las pruebas no veían. Las ocho páginas públicas y el detalle de un tema no se miraban en el teléfono: «Agua», al doble, medía 51 613 px de alto con una letra por renglón, y una cifra salía partida en dos. La letra no volvía al salir de la sala, el papel sin cuenta salía agrandado, y la prueba de la sala pasaba con todo apagado. Con las pruebas nuevas aparecieron dos más: los estilos y los selectores se salían de «Personalizar» | `test_las_paginas_publicas…`, `test_el_detalle_agrandado…`, `test_al_salir_de_la_sala…`, `test_sin_ingresar_el_papel…`, `test_agrandar_y_despues_maximizar…` |
| R6c | En el motor de Safari y en Firefox, en una Mac, pasaron las 40 pruebas de navegador que había. A mano se vio otra falta: la «i» crecía y la flecha de al lado no bajaba, y le tapaba hasta un tercio. En un teléfono, además, la cifra quedaba corrida a la izquierda | `test_agrandada_la_flecha_no_tapa_la_i` |
| R6d | GitHub halló dos faltas con otra letra del sistema: en «Indicadores» la última pestaña de la cabecera salía cortada, también sin elegir nada, y un título al doble no entraba en la ventana. Las barras de desplazamiento, que las pruebas esconden, quitan 15 px más | `test_con_la_letra_ancha_y_el_periodo…`, `test_el_detalle_agrandado…` con letra ancha y con barras |
| R6e | En la segunda corrida de GitHub, con letra ancha y barras a la vez, el título todavía se partía: en el teléfono la ventana ocupa ahora todo el ancho. Y la medida de contraste contaba como fondo de un renglón la raya que va debajo: solo mira filas enteras de píxeles | `test_el_detalle_agrandado…[con_barras]`, `test_lo_que_toca_solo_el_borde…` |
| R7 | Una hoja de estilo nueva se ajusta sola, también si llega después. Un valor guardado que no se entiende se deja y lo demás queda | `lo que no se entiende se deja…`, `test_vale_en_el_ingreso…` |
| R8 | Falta probarlo con personas con baja visión o dislexia, y con un lector de pantalla | Ninguna |

## Lo que dicen los estudios

- **Las letras «para dislexia» no ayudaron.** OpenDyslexic: «no improvement in reading rate or accuracy», 12 estudiantes
  ([Wery y Diliberto](https://pmc.ncbi.nlm.nih.gov/articles/PMC5629233/)). Dyslexie: 170 y 147 niños, sin diferencia con Arial, y la mayoría prefirió
  Arial ([Kuster y otros](https://pmc.ncbi.nlm.nih.gov/articles/PMC5934461/)). Por eso no están.
- **El espacio es dudoso.** Un estudio encontró mejora ([Zorzi y otros](https://pubmed.ncbi.nlm.nih.gov/22665803/), leído solo el resumen). Otro, con 128 niños,
  que ensanchar solo las letras hace leer más lento ([Galliussi y otros](https://pmc.ncbi.nlm.nih.gov/articles/PMC7188700/)). Por eso crecen juntas letras, palabras y
  renglones, con las medidas de [WCAG 1.4.12](https://www.w3.org/WAI/WCAG22/Understanding/text-spacing.html), y la ventana dice que puede no servir.
- **La letra elegida es Atkinson Hyperlegible Next**, del Braille Institute, hecha con personas con baja visión. No se encontró un estudio controlado que la
  compare: se ofrece porque distingue I, l y 1, y no como una letra para dislexia. Licencia SIL OFL 1.1, al lado del archivo.
- **Contraste de 7 a 1** ([WCAG 1.4.6](https://www.w3.org/WAI/WCAG22/Understanding/contrast-enhanced.html)) y **letra hasta el doble**
  ([1.4.4](https://www.w3.org/WAI/WCAG22/Understanding/resize-text.html)).

## Compensaciones

- **T600.** Con la letra al 130 % o más en un portátil, o al 200 % en 1920 × 1080, las secciones van una debajo de otra y la página se desliza. Ya no se ve todo de una vez.
- **T601.** El modo sala solo sigue el contraste y el movimiento, y el papel ninguna: los dos tienen medidas propias, y con otra letra no entraban.
- **T602.** «Volver a la vista original» no quita estas opciones. Quien quiera quitarlas las desmarca. Quien no ve bien no pierde su letra por tocar un botón.
- **T603.** Se eligen solo con sesión, en «Personalizar». En el ingreso valen las que ya se eligieron en ese navegador.
- **T604.** Los números dibujados sobre el mapa no crecen: chocarían entre sí. La lista de al lado dice lo mismo y sí crece.
- **T605.** Con la letra al doble en un teléfono, las tablas anchas se corren de lado dentro de su región, y un selector cerrado puede cortar su texto; abierto se lee entero.

- **T629.** La letra no baja de 13 px, que es lo que todavía se lee: en un portátil, 90 % se ve casi igual que 100 %. La ventana lo dice.

## Decision red team

1. Correr las reglas `@media` a mano deja un ancho que no es de nadie entre 1099 y 1100. Fixed: el máximo termina donde empieza el mínimo (`una consulta de ancho se mueve…`).
2. «Más contraste» mide bien los colores y no lo que se ve. Fixed: axe sobre la página; encontró el blanco sobre rojo a 5,6 (`test_con_mas_contraste…`).
3. En un teléfono al doble cabe todo, pero con dos letras por renglón. Fixed: se cuentan las palabras partidas, y el número va arriba de su texto (`test_agrandada_no_se_corta…`).
4. El equipo ya pide menos movimiento o más contraste y la ventana dice que no. Fixed: la casilla sale marcada y dice que lo pide el equipo (`test_sin_movimiento…`).
5. Alguien deja la letra al doble en el televisor de la sala. Fixed: la sala no la sigue (`test_el_modo_sala_y_el_papel…`).
6. Las reglas se aplican solo donde hay una vista dibujada, y en el ingreso y en las páginas públicas no la hay. Fixed: una sola función decide según lo que se ve (`test_al_salir_de_la_sala…`, `test_sin_ingresar_el_papel…`).
