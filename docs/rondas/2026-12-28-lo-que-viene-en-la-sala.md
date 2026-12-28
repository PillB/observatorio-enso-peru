# 2026-12-28 · «Lo que viene» no entraba en el televisor con los textos de un día real

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Con los datos públicos del 28 de diciembre, la pantalla publicada medía 1098 px de alto en una sala de 1920 × 1080 (793 de 768 y 2163 de 2160 en los otros tamaños). Las pruebas pasaban porque sus textos eran más cortos que los reales: «10 de 440 centros de salud», sin las vías, y la corrida siempre al día | `/tablero/` publicado, con esos datos puestos en el navegador |
| R1 | Meta: entra entera a 1366 × 768, 1920 × 1080 y 3840 × 2160 en la sala, y a 1366 × 768 fuera de ella, sin letra más chica ni texto cortado | Las de R5 |
| R3 | Quitar una zona o las vías: esconde un dato. Achicar la letra: no se lee de lejos. Elegida: dar más ancho a la tabla de zonas, que se estiraba a cuatro líneas mientras al panel de medidas le sobraba espacio. La nota del orden dice «por lo que viene», el nombre de su columna | |
| R4 | ¿Y si las medidas ya no caben? En la sala su título se corta a dos líneas, como antes, y entran las dos | `test_en_la_sala_todo_se_lee_de_lejos_y_entra` |
| R5 | `tablero.css` y la nota de `pantalla2.js` | `test_lo_que_viene_entra_en_la_sala_con_los_textos_mas_largos`, `test_lo_que_viene_cabe_con_los_textos_mas_largos` |
| R6 | Volver al ancho anterior en la sala hace fallar una prueba. Volver la columna de la semana de 27 % a 25 % hace fallar la de fuera de la sala con letra ancha | Las mismas |
| R8 | La CI halló 20 px de más fuera de la sala, a 1366 × 768: con su letra, «entre 43 y 55 % cada día» se partía en dos líneas en cada fila. Aquí entraba porque la letra es otra. La columna de la semana pasa a 27 % y la prueba corre con las dos letras | `test_lo_que_viene_cabe_con_los_textos_mas_largos` |

## «Quebradas» contaba distritos como si fueran departamentos

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Desde el PR 332, la fila decía «Arequipa, Cajamarca y 131 más»: nombraba por separado cada distrito del aviso del SENAMHI. Antes decía «y 13 más», departamentos. El cambio era para un huaico escrito a mano, que sí es de su distrito | El documento del robot del 28 de diciembre, con 332 distritos |
| R3 | Nombrar siempre el departamento: el huaico de Lurigancho pasaría a ser de todo Lima. Elegida: el distrito se nombra solo si alguien lo escribió a mano | |
| R4 | ¿Y si el robot resume los distritos por provincia porque el documento no cabe? Llegan solo las provincias con aviso y «5 de 7 provincias» daría un total falso: esas no se cuentan | La de R5 |
| R5 | `parte` y `contable`, en `modelo1.js` | «un aviso de quebradas en muchos distritos nombra departamentos…» |
| R6 | Dos mutaciones, una por condición; las dos hacen fallar la prueba | La misma |

## «¿Qué significa 162 más?» y «¿nivel 4 rojo es que están activas?»

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Las dos preguntas las hizo quien usa el Tablero. La fila decía un color y una cuenta sin su unidad, y nada decía que fuera un aviso | |
| R2 | El SENAMHI define amarillo, naranja y rojo como «posibilidad de activación de quebradas» de severidad moderada, fuerte y extrema, y «activación» como flujos de agua y movimientos en masa rápidos. [Su página](https://www.senamhi.gob.pe/main.php?dp=amazonas&p=silvia) dice lo mismo que el boletín 074-2023 del INDECI. El nivel 1 no tiene texto en esa página: el Tablero lo muestra como «sin aviso» | |
| R3 | Solo explicarlo en el detalle: quien mira la pantalla de lejos no lo abre. Elegida: la fila y la cinta dicen «Aviso de posible huaico en…» y el detalle trae los cuatro niveles. Un huaico registrado a mano va aparte del aviso. «Huaico» y no «activación»: el SENAMHI los usa como lo mismo, y la palabra corta entra | La de R5 |
| R4 | ¿Y los otros «y N más» de «Afuera»? La cinta, combustible, medicinas, protestas y las instituciones ya dicen qué cuentan. En las filas de lluvia, agua, ríos y transporte, y en el titular y la cabecera, no entra: con la palabra, el día real del 24 de diciembre pasaba de 1080 a 1129 px de alto en la sala | Las de cada tema; `test_un_dia_real_cabe_con_cada_pliegue_y_con_todo_quitado` |
| R5 | `dondeRigeNivel`, `lugaresDichos` y `queSon` en `modelo1.js`; `leyenda.js` | «el aviso de quebradas no se lee como un huaico…» |
| R6 | Cuatro mutaciones: sin la frase del aviso, sin separar lo registrado, contando distritos a mano como departamentos y con la frase en el titular. Las cuatro hacen fallar una prueba | Las mismas |
| R7 | Queda pendiente decir «departamentos» en las demás filas: se pasa al rediseño de «Cómo amaneció», que les da más sitio | |
