# 2026-12-30 · Las vías cuadran: dos cifras, la lista entera y la suma por provincia

**Pedido.** El equipo de FEN, mirando el mapa de «Servicios > Vías»: la lista desplegada de las carreteras cerradas ahora, una cifra de tránsito interrumpido y otra de
tránsito restringido, y validar las sumas, «porque no están cuadrando».

**Lo que se encontró**, con el reporte del MTC de la mañana del 30 de diciembre (14 interrumpidos y 134 restringidos en su hoja «Resumen» y en sus 148 filas):

| Lo que se veía | La causa |
|---|---|
| El país dice 14 y la lista de al lado suma 13 | La lista mostraba solo los primeros cinco departamentos. Quedaba fuera Tacna, con uno. El mapa, con 14, estaba bien |
| Piura dice «48 tramos de vía» y sus provincias suman 9 | Tres causas juntas: 48 mezclaba 2 interrumpidos y 46 restringidos; de cada provincia se mostraba solo su peor distrito, sin sumar los demás; y las demoras de más de una semana, que no se listan, no llegaban por provincia |
| Cinco filas sin distrito reconocido (Piura y Ucayali) | El reporte escribe «Morrropón» o «Querotillo»: se quedaban en el departamento |

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Se comparó el libro del MTC, lo publicado y lo que pinta la pantalla | Sin prueba: es lectura |
| R1 | Meta: el total, los departamentos, las provincias, la lista, los puntos y las dos cifras dan lo mismo, o la diferencia está escrita | `tablero-vias-cuentas.test.mjs` |
| R2 | Ya existían el conteo por departamento y la lectura de cada tramo (`tramoDe`). Faltaba el conteo por provincia | Sin prueba: es lectura |
| R3 | Tres rutas, en la tabla de abajo | `test_el_pais_sus_departamentos_sus_provincias_y_la_lista_dan_lo_mismo` |
| R4 | Equipo rojo, en la otra tabla | Las de su fila |
| R5 | `vias-provincia` en el robot; `capa-vias.js` y `vias-panel.js` en la pantalla | Las dos anteriores |
| R6 | Con los datos publicados el 30 de diciembre, en 1440 × 900, 1280 × 680 y 390 × 844. La tabla cortaba la segunda columna: se corrigió | `test_el_panel_de_vias_muestra_todo_sin_salirse_de_lado` |
| R7 | Si el robot nuevo todavía no corrió, las provincias salen de la lista y el resto se dice | `cada departamento: sus dos cifras, sus provincias y su lista dan lo mismo` |
| R8 | Informe en la PR | Sin prueba: es un informe |

## Rutas

| Ruta | Por qué no |
|---|---|
| Sumar los distritos en la pantalla | Seguiría sin las demoras de más de una semana, que el robot no lista: Piura daría menos de 48 |
| Listar todas las restringidas, una por una | Son más de cien con su texto, y el 26 de diciembre se decidió no hacerlo |
| **Que el robot cuente por provincia** | Son unas 48 filas más en los datos |

## Equipo rojo

| Cómo podría fallar | Qué pasa |
|---|---|
| El reporte escribe mal la provincia y se cuenta en otra | Fixed: solo vale el nombre exacto o un distrito único en el departamento, `test_con_un_nombre_mal_escrito_la_provincia_sale_del_otro_y_sin_ninguno_no_se_adivina` |
| Un reporte guardado antes de este cambio no trae la provincia | Fixed: sale de su distrito, `test_un_reporte_guardado_sin_la_provincia_la_da_por_su_distrito` |
| Un cierre cuyo texto no se entiende desaparece de la lista | Fixed: va con su texto, `si la lista trae menos cierres que el reporte se dice` |
| Sin reporte de hoy, un 0 se lee como «todo abierto» | Fixed: dice «Sin dato», `sin reporte de hoy no se pone un cero` |
| Los conteos por provincia se repiten en el detalle común | Fixed: `los conteos por provincia no repiten filas en el detalle común` |
| Un número armado por la persona sobre la capa de vías pierde su lista | Fixed: conserva la suya, `otro número sobre la misma capa conserva su lista` |
| Al tocar un departamento desde el final de la lista, la suya queda a media altura | Fixed: lo halló la revisión de otra sesión. `test_el_panel_de_vias_muestra_todo_sin_salirse_de_lado` |
| Al actualizarse, la lista salta mientras alguien la lee | Fixed: `test_al_actualizarse_la_lista_de_vias_no_se_mueve` |

## Lo que se cede

| N.º | Fecha | Decisión | Qué se pierde | Por qué | Cuándo revisarla |
|---|---|---|---|---|---|
| T810 | 2026-12-30 | La lista y la cuenta se corren por dentro del panel | No todas las vías cerradas se ven sin deslizar | Con 14 cierres no caben al lado del mapa, y cortarla fue el error que se corrige | Si se pide la lista en un lugar más ancho |
| T811 | 2026-12-30 | La cuenta por provincia lleva la forma y el color de cada cifra en vez de su nombre | Hay que mirar las dos cifras de arriba para leerla | Con los nombres enteros la segunda columna no cabía | Si el panel del mapa se ensancha |
