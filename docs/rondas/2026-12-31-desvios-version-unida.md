# 2026-12-31 · Los desvíos, en una sola versión

Pedido del propietario: revisar el trabajo propio, buscar la causa de cada error y no solo el error, y mejorar la pull request. Esta versión junta la capa (#524), sus líneas (#533) y el arreglo de los cierres en la propia ruta alterna, y corrige las líneas que estaban mal. Guía: [desvíos](../tablero/desvios.md). Sigue a [los desvíos, trazados sobre sus calles](2026-12-30-desvios-trazados.md).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | #524 sola no pasa el navegador y #533 sí: las dos tocan los mismos archivos. Se leyó cada línea de #533 contra las notas de la ATU y del MTC | Sin prueba: es una lectura |
| R1 | Tres líneas y cinco notas estaban mal. Una causa común: un punto puesto en la calzada de enfrente o lejos de la carretera obliga a dar una vuelta, y nada lo detenía. Papeles: DOM, GEO, QRE | `test_un_plano_con_un_punto_en_la_calzada_de_enfrente_no_se_arma` |
| R2 | Se rehicieron las 19 rutas de la ciudad y las ocho entre ciudades con otra copia de las calles, para separar el error de un punto del cambio de un mapa: 37 de 41 líneas idénticas | `test_lo_publicado_pasa_por_los_puntos_revisados_a_mano_y_en_su_orden` |
| R3 | Rutas, abajo | `test_no_pasa_dos_veces_por_el_mismo_tramo_ni_de_ida_ni_de_regreso` |
| R4 | Objeciones, abajo | Las que se nombran |
| R5 | `sin_vueltas` y un `radio` por punto en `trazado.py`; el distrito de cada punta en `build_trazos_desvios.py`; el distrito sin código en `desvios-cortes.js` | `test_trazado.py`, `tablero-desvios-cortes.test.mjs` |
| R6 | 17 cambios hechos a propósito, entre ellos volver a poner cada línea mala. Dos pasaban y se ajustó su prueba; ahora las pruebas detienen los 17 | `test_ninguna_linea_publicada_de_la_ciudad_da_una_vuelta_de_mas`, `test_la_medida_de_las_vueltas_ve_la_que_tenia_benavides` |
| R7 | El recorrido que llega con la ventana ya abierta no tenía prueba en el navegador | `test_si_el_recorrido_llega_con_la_ventana_abierta_el_cierre_sale_solo` |
| R8 | Cada botón de los 27 planos, otra vez, con las líneas nuevas | `test_cada_plano_publicado_se_dibuja_y_todos_sus_botones_hacen_algo` |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Corregir a mano las líneas malas | Arregla tres y deja pasar la próxima |
| Esperar a que responda Overpass y rehacer todo | Deja publicadas en la rama tres líneas que se sabe que están mal |
| Rehacer todo con la otra copia de las calles | Cambia 27 planos para corregir cuatro, y su copia es dos semanas más antigua |
| Prohibir los giros en U | Un retorno en una avenida es un giro en U y es correcto |
| **Detener el armado si un tramo se recorre dos veces, y cambiar solo las cuatro rutas con error** | Elegida |

1. Benavides hacia el norte daba una vuelta que sobraba, de 550 m. Fixed: su punto pasa a la calzada por donde va, y la línea baja de 2260 a 1710 m (`test_ninguna_linea_publicada_de_la_ciudad_da_una_vuelta_de_mas`).
2. Separadora con El Sol acababa en medio de la cuadra. Fixed: llega a la esquina de la auxiliar (`test_la_separadora_acaba_en_la_esquina_de_la_auxiliar_de_el_sol`).
3. De Cañete a Huancayo no pasaba por Pilcomayo, por donde la manda el MTC. Fixed: `test_canete_huancayo_pasa_por_pilcomayo_y_las_puntas_salen_como_posibles`.
4. De Lima a Arequipa entraba a Espinar y volvía por la misma vía, unos 350 m. Fixed: el mismo control la encontró; su punto lleva un radio más grande.
5. Un cierre en la ciudad de llegada se callaba, porque la línea acaba antes. Fixed: el distrito de cada punta va sin código y sale como posible (`test_el_distrito_de_cada_punta_va_aunque_la_linea_no_llegue`). La línea sigue sin llegar a la plaza: Trade-off T984.
6. Un cierre que solo dice la provincia se descartaba si uno de sus distritos traía el código de otra vía y otro no traía ninguno. Fixed: basta uno sin código para no descartarlo (prueba «una ruta alterna está cortada si el cierre es de su misma vía»).
7. Las líneas corregidas salen de otra copia de las calles. Trade-off T970.
8. La página afirma un sentido que la ATU no dibuja. Fixed: Separadora y el retorno de Próceres dicen que lo dedujimos y piden confirmarlo (`test_lo_publicado_pasa_por_los_puntos_revisados_a_mano_y_en_su_orden`, que compara también la nota).
9. La nota de Huancavelica decía que no se ubicó Pámpano, y la línea pasa por ahí. Fixed: solo falta Plazapata (`test_el_indice_publicado_es_el_del_reparto`, que ahora compara también las notas entre ciudades).
10. Con una conexión lenta, la ventana abierta decía «no ha cargado» para siempre. Fixed: `test_si_el_recorrido_llega_con_la_ventana_abierta_el_cierre_sale_solo`.
11. Un número de compensación ya usado por otra pull request. Fixed: se revisaron `main` y las 37 abiertas; las de los desvíos pasan a T960 a T970 y T984. Sin prueba: ese cruce no está automatizado.
12. El plano de todos los desvíos es otro archivo: se corrige uno y el otro queda con la línea mala. Fixed: se comparan los 19 (`test_el_plano_de_todas_dibuja_la_misma_linea_que_el_de_cada_una`).
13. La línea cruza un departamento que la lista no dice, o al revés. Fixed: se comparan (`test_una_carretera_pasa_por_los_departamentos_que_dice_la_lista`). Hoy coinciden las ocho.

## Compensaciones

- **T970.** Cuatro rutas se corrigieron con la copia de OpenStreetMap del 16 de diciembre, y las demás son del 30. Las líneas nuevas caen a menos de 2 m de las calles del 30. Al rehacer todo con una copia nueva, quedan parejas.
- **T984.** Entre ciudades, la línea acaba a la entrada, hasta 2,5 km antes del centro: entrar hasta la plaza obligaba a dibujar una ida y vuelta que nadie manda. Un cierre en el distrito de llegada sale como posible, no como seguro.
