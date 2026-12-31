# 2026-12-30 · Los desvíos, trazados sobre sus calles

Pedido del propietario: marcar cada ruta del plan de Lima y Callao sobre las calles reales, revisarlo dos y tres veces, completar los demás departamentos, probar cada botón y comprobar que todo encaja con el resto. Después se sumó: líneas como las de un navegador, las vías cerradas junto a las rutas, avisar si la ruta alterna está cortada y un visor que se pueda mudar. Guía: [desvíos](../tablero/desvios.md). Sigue a [desvíos en el mapa](2026-12-30-desvios-en-el-mapa.md).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | La capa ya decía las calles, sin línea. OpenStreetMap respondió en otra copia de Overpass | Sin prueba: es una lectura |
| R1 | Una línea que cae en otra calle es peor que ninguna: cada una sale de un camino que respeta los sentidos. Papeles: DOM, GEO, UX, QRE | `test_trazado.py`: `test_rodea_el_paso_que_se_inunda_lo_cerrado_y_la_contramano` |
| R2 | Se leyeron el plan, las notas de la ATU y las notas de octubre a diciembre de gob.pe. Entraron Tumbes por aire y por mar, e Inkawasi | `tablero-desvios.test.mjs` |
| R3 | Rutas, abajo | `test_lo_publicado_pasa_por_los_puntos_revisados_a_mano_y_en_su_orden` |
| R4 | Objeciones, abajo | Las que se nombran |
| R5 | `trazado.py` busca el camino, `build_trazos_desvios.py` arma los planos, `planos.js` lleva el visor y `desvios-cortes.js` cruza cierres y rutas | `tablero-planos.test.mjs`, `tablero-desvios-cortes.test.mjs` |
| R6 | 33 cambios hechos a propósito en el código. Dos pasaban y se ajustó su prueba; ahora las pruebas detienen los 33 | `tablero-planos.test.mjs`, `tablero-desvios-cortes.test.mjs`, `test_encuentra_la_vuelta_en_u_y_no_la_esquina` |
| R7 | Un plano que no llega lo dice, deja las calles escritas y se vuelve a pedir con un botón | `test_si_el_plano_no_llega_se_dice_y_el_boton_lo_vuelve_a_pedir` |
| R8 | Cada botón de los 27 planos, en computadora y teléfono | `test_cada_plano_publicado_se_dibuja_y_todos_sus_botones_hacen_algo` |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Calcar el dibujo de la ATU | Tiene hasta 270 m de corrimiento: la línea caería en otra calle |
| Pedir la ruta a un servicio al abrir la ventana | Un tercero sabría qué mira cada persona, y daría su mejor camino, no el del plan |
| Un mapa con teselas | El sitio no pide nada a terceros. El plano propio pesa entre 3 y 50 KB |
| Copiar las líneas de Sutran | Su servicio niega el acceso |
| **Puntos revisados a mano y camino calculado sobre OpenStreetMap** | Elegida |

1. La línea va contra el tránsito. Fixed: el camino respeta el sentido de cada calle (`test_una_via_de_un_sentido_no_se_recorre_al_reves`).
2. La línea entra al paso que se inunda. Fixed: en la ciudad no usa túneles ni niveles bajo tierra (`test_rodea_el_paso_que_se_inunda_lo_cerrado_y_la_contramano`).
3. La línea va por una calle que el plan no nombra. Fixed: se revisa calle por calle contra el texto (prueba «la línea pasa por cada calle que nombra la ATU»). Las diferencias de nombre están en la guía.
4. El plan se contradice y la página elige sin decirlo. Fixed: La Marina lo dice en su nota y Gambetta lleva los dos sentidos (prueba «donde el mapa y el texto de la ATU no coinciden»).
5. OpenStreetMap está mal o desactualizado en un punto. Trade-off T890.
6. Se dibuja una ruta que la fuente no aclara. Fixed: Ilo a Tacna y los corredores no llevan línea (prueba «Ilo a Tacna no lleva línea»).
7. La ruta alterna está cortada y se ve abierta. Fixed: se cruza por distrito y código de vía (prueba «una ruta alterna está cortada si el cierre es de su misma vía»).
8. Un cierre de otra carretera del mismo distrito alarma de más. Fixed: si dice otra vía, no cuenta; si no dice cuál, se avisa sin afirmarlo (la misma prueba).
9. Una ruta sin línea también puede estar cortada. Trade-off T891.
10. Una cruz sobre el mapa parece el punto exacto. Trade-off T892.
11. Un plan para la próxima lluvia parece una ruta en uso. Fixed: la carretera que no está en uso va a rayas y el pie lo dice (prueba «la carretera sale en cada departamento que cruza»). También va a rayas la que nadie confirmó hoy (prueba «una ruta vista ayer ya no va como en uso»).
12. «Acercar» no hacía nada: una regla común limitaba el ancho de todo SVG. Fixed: se mide el ancho antes y después (`test_cada_plano_publicado_se_dibuja_y_todos_sus_botones_hacen_algo`).
13. Un archivo que falla se pide sin parar. Fixed: una vez, y luego con el botón (prueba «si un archivo falla se avisa una vez»).
14. Las cuatro líneas se confunden sin color. Fixed: cambian también los trazos y cada una tiene su botón (`test_las_lineas_del_plano_se_ven_y_se_distinguen_sin_el_color`).
15. Los botes entre Talara y Lobitos parecen recomendados. Fixed: dice «no oficial», que nadie confirmó que sean seguros y que no es una recomendación (prueba «cada advertencia va en la ventana»).
16. Las 196 provincias no se buscaron una por una. Gap: se buscó por departamento y en las notas de gob.pe, que incluyen a las municipalidades; la página dice la fecha y no afirma que no haya rutas.
17. El reporte del MTC llega con una hora que no se entiende y detiene todo el mapa. Fixed: sale sin día y no cuenta como reciente (prueba «lo cerrado sale del reporte del MTC», con cuatro horas rotas).
18. A un plano le falta una parte y se cae la ventana. Fixed: cuenta como que no cargó (prueba «un índice o un plano al que le falta una parte cuenta como que no cargó»).

## Compensaciones

- **T890.** El trazo depende de OpenStreetMap y es de una fecha. Cada plano la dice y pide seguir la señalización. Rehacerlo es a mano.
- **T891.** Solo se sabe si está cortada una ruta con línea entre ciudades. Las de Lima no: ninguna fuente publica los cierres por calle.
- **T892.** La cruz va en el centro del distrito, como las demás marcas: el MTC da la vía y el kilómetro.
