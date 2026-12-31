# 2026-12-30 · Lluvia y ríos, y proyección y daños, cada uno en su bloque

**Pedido.** «En pluvial solo debes considerar lo que es alertas de lluvia y un separador de fluvial para hablar de las alertas de desbordes de ríos». Y en
movimientos en masa, separar lo que proyectan las entidades técnico-científicas de los daños que reportan el COEN, los COER y el INDECI.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | El tema se llamaba «Inundación pluvial» y su primer número era de ríos. En «Movimiento en masa» un aviso y un daño iban uno al lado del otro sin decir cuál era cuál | Sin prueba: es lectura del código |
| R1 | Meta: en Pluvial solo lluvia, en Fluvial solo ríos, y ningún número compartido entre proyección y daños | `en Pluvial solo sale la lluvia y en Fluvial solo los ríos…`, `en Movimiento en masa la proyección y los daños no comparten ningún número` |
| R2 | Definiciones del CENEPRED: pluvial es la lluvia que se acumula donde cae; fluvial, el agua que sale del río; el huaico es un movimiento en masa | Sin prueba: es la fuente, enlazada en `docs/tablero/pantallas.md` |
| R3 | Otra ruta: un sexto tema. Cambia la escala de «Dónde coinciden» (de 15 a 18), le da a la lluvia doble peso y mueve lo que cada persona guardó. Se eligió partir la tarjeta en bloques | Sin prueba: es la comparación que decide |
| R4 | Equipo rojo: un número que se pierde o sale dos veces; un río en rojo que pinta la lluvia; un número que eligió la persona; el COEN callado, que parecería «sin daños» | `cada número de la tarjeta se dibuja una sola vez…`, `cada bloque lleva su color…`, `un número que eligió la persona va en el bloque de su medida…`, `si del COEN o del INAIGEM no llegó nada…` |
| R5 | `partes.js` reparte lo que ya trae el tema. No cuenta nada nuevo: los números, «Dónde coinciden» y los colores del tema no cambian | las de arriba, en `tablero-partes.test.mjs` |
| R6 | Los mismos bloques en el mapa, en la ventana del tema, en la del departamento, en la tabla por departamento y en «Lo que viene» | `cada capa de los dos mapas está en un solo bloque`, `la ventana del tema, la del departamento y la tabla dicen de cuál de las dos es` |
| R7 | Con los datos del 24 de diciembre y con víctimas del COEN, «Cómo amaneció» sigue entrando en 1366 × 768 y en 1920 × 1080, también con la letra ancha | `test_con_el_aviso_de_que_el_robot_callo_la_pantalla_entra`, `test_con_los_temas_arriba_la_pagina_no_crece_ni_deja_un_hueco_al_plegar` |
| R8 | `docs/tablero/pantallas.md` y la copia del mapa del Tablero | Sin prueba: es documentación |

**Después, el mismo día.** A pedido, los fallecidos por lluvias y por huaicos salieron de las dos tarjetas (se ven al abrir el tema) y las lagunas glaciares
pasaron a número grande. En «Daños» quedan las viviendas destruidas del COEN y los tramos de vía del MTC. Pruebas: `las tarjetas no llevan fallecidos por lluvias
ni por huaicos…`, `en su tarjeta dice cuántas no están en verde…` y `sin lectura de hoy va lo último que se supo…`.

**Avisos de huaico: solo los rojos.** A pedido, el número cuenta solo los distritos en nivel rojo. Los naranjas se dicen debajo y siguen en la lista y en el mapa;
el color del tema no cambia. El 30 de diciembre a las 18:26 había 141 en rojo, 524 en naranja y 408 en amarillo. Prueba: `el número de avisos de huaico cuenta solo
los rojos…`. El número de lluvia sigue contando naranja y rojo.

**Qué colores cuenta cada número.** Huaicos cuenta solo el rojo; lluvia y ríos, naranja y rojo. La revisión pidió una sola regla o decirlo al lado: ahora lo dice el
nombre, en la tarjeta y en sala, haya o no avisos altos. Prueba: `cada número de avisos dice en su nombre qué colores cuenta…`.

**Lo que encontró la revisión.** Los departamentos de la tarjeta sumaban naranjas bajo un número que cuenta rojos: ahora suman lo mismo. Una laguna atrasada salía con la hora
de otra: lleva la suya y dice «dato atrasado». Si el COEN da damnificados y no viviendas, al abrir salen sus lugares. Y «1 laguna glaciar» va en singular. Pruebas en
`tablero-partes.test.mjs` y `tablero-lagunas.test.mjs`.

**El titular.** A pedido, tampoco abre con los fallecidos. Abre con las vías nacionales cerradas en 3 lugares o más y, si no hay, con el aviso más alto. Prueba:
`los fallecidos por huaicos o por lluvias no abren la página, sean cuantos sean`.

**Lo que se resigna (T870).** Las víctimas del COEN por «lluvias e inundaciones» no se reparten entre pluvial y fluvial: el Tablero las cuenta juntas. Repartirlas
pide leer de nuevo el peligro de cada reporte. Se vuelve a mirar si alguien pide la cifra de cada uno.

**Lo que encontraron las pruebas de alto.** Con los nombres de los bloques, la pantalla se pasaba en modo sala (hasta 83 px) y con «Números arriba» en 1280 × 600
(17 px). En sala, de quién es cada bloque queda en su ventana, y los textos de lejos se acortan («días con aviso rojo», «o más vías»): el bloque ya dice de qué son. Con la sección angosta la lista mide más que antes: la prueba del renglón «Fuera de la vista» pasa de
1500 a 1800 px de alto para que todo entre; lo que comprueba, que el renglón se va y vuelve, es lo mismo.

**Queda.** Los COER, el INGEMMET y el IGP no se leen todavía para este tema.
