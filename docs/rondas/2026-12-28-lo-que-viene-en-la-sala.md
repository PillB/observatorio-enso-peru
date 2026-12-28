# 2026-12-28 · «Lo que viene» no entraba en el televisor con los textos de un día real

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Con los datos públicos del 28 de diciembre, la pantalla publicada medía 1098 px de alto en una sala de 1920 × 1080 (793 de 768 y 2163 de 2160 en los otros tamaños). Las pruebas pasaban porque sus textos eran más cortos que los reales: «10 de 440 centros de salud», sin las vías, y la corrida siempre al día | `/tablero/` publicado, con esos datos puestos en el navegador |
| R1 | Meta: entra entera a 1366 × 768, 1920 × 1080 y 3840 × 2160 en la sala, y a 1366 × 768 fuera de ella, sin letra más chica ni texto cortado | Las de R5 |
| R3 | Quitar una zona o las vías: esconde un dato. Achicar la letra: no se lee de lejos. Elegida: dar más ancho a la tabla de zonas, que se estiraba a cuatro líneas mientras al panel de medidas le sobraba espacio, y a la columna de la semana. La nota del orden dice «por lo que viene», el nombre de su columna | |
| R4 | ¿Y si las medidas ya no caben? En la sala su título se corta a dos líneas, como antes, y entran las dos | `test_en_la_sala_todo_se_lee_de_lejos_y_entra` |
| R5 | `tablero.css` y la nota de `pantalla2.js` | `test_lo_que_viene_entra_en_la_sala_con_los_textos_mas_largos`, `test_lo_que_viene_cabe_con_los_textos_mas_largos` |
| R6 | Dos mutaciones: volver al ancho anterior en la sala y fuera de ella. Las dos hacen fallar una prueba | Las mismas |
| R7 | Sin la letra del sitio y con la de reemplazo, más ancha, a 1366 × 768 fuera de la sala sobran unos 30 px y hay que bajar. Se acepta: fuera de la sala alguien puede hacerlo | Sin prueba: medido a mano |
