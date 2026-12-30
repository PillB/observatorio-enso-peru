# El registro de uso se descarga entero

30 de diciembre de 2026. La descarga del registro se cortaba en 5000 filas y solo lo decía una cabecera que nadie leía. Lo halló Codex en la PR 467;
viene de la 458. Un registro de auditoría incompleto que parece completo es peor que no tenerlo.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Se buscó el mismo corte en las demás descargas del tablero: la de cuentas y la de cada tipo de registro no tienen tope. El historial de un dato muestra hasta 200 revisiones y no dice si hay más: queda anotado, sin cambiar | Sin prueba: es una lectura del código |
| R1 | Se reprodujo con 5001 eventos: el archivo traía 5000 y la pantalla no decía nada. Con 5000 justos, la cabecera decía «cortado» sin estarlo | `tablero_cuentas.test.mjs` |
| R2 | Tres caminos: subir el tope (vuelve a cortar más adelante, y el plan gratuito de Cloudflare limita el tiempo por solicitud), solo avisar (deja a quien audita sin las filas) o bajar por partes. Se eligió por partes | Sin prueba: es la comparación que decide |
| R3 | El servidor lee una fila más de las que da: así sabe si faltan. Cada parte empieza donde terminó la anterior, por `id`, y lo que se anota mientras baja no se mezcla | `tablero_cuentas.test.mjs`, con 5000, 5001 y 10001 eventos |
| R4 | Consola: junta las partes en un archivo, dice cuántas filas van y cuántas trajo | `test_el_registro_se_descarga_entero_o_no_se_descarga` |
| R5 | Equipo rojo: si se corta la red en la segunda parte, no queda un archivo a medias. Si cambia el filtro mientras baja, el nombre del archivo dice cuál tenía. Quien usa la dirección sin la consola lee el aviso en la última línea | `test_el_registro_se_descarga_entero_o_no_se_descarga` y `tablero_cuentas.test.mjs` |
| R6 | Mutaciones a mano: pedir 5000 en vez de 5001 filas, no seguir con la parte siguiente, repetir los títulos en cada parte y quitar el aviso. Cada una hace fallar una prueba | `tablero_cuentas.test.mjs` y `test_el_registro_se_descarga_entero_o_no_se_descarga` |
| R7 | Complejidad: ninguna función nueva pasa de 10 | `test_complexity.py` |
| R8 | Se corrigió la guía de la consola | `test_cada_ronda_de_docs_rondas_dice_con_que_se_probo` |

**Lo que se cede.** Una descarga de 12 000 filas queda anotada como tres, una por parte: así también se ve si alguien se llevó solo una. El archivo se
arma en la memoria del navegador, lo que alcanza de sobra para cientos de miles de filas.
