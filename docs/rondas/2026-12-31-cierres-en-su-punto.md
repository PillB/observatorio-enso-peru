# 2026-12-31 · Cada vía cerrada, en su punto

Pedido del propietario: marcar los desvíos y los cierres sobre las calles reales. Las cruces de las vías cerradas iban en el centro de su distrito, a veces a decenas de kilómetros. Guía: [desvíos](../tablero/desvios.md). Sigue a [los desvíos, en una sola versión](2026-12-31-desvios-version-unida.md).

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Se leyó una copia del visor de Provías Nacional del 30 de diciembre: 204 emergencias con su punto. La tabla diaria del MTC que el robot ya lee trae también latitud y longitud, y no se usaban | Sin prueba: es una lectura |
| R1 | De 161 vías afectadas el 31 de diciembre, 155 tienen un punto que cae en su distrito, y las 22 cerradas lo tienen. Cuatro caen en otro lugar y dos no lo traen. Papeles: GEO, DOM, QRE | `test_el_punto_de_un_tramo_vale_solo_si_cae_en_su_distrito` |
| R2 | Contra la lista de Provías, por provincia y kilómetro: de 116 que están en las dos, 108 quedan a menos de 100 m y 112 a menos de 1 km | Sin prueba: la copia no se publica |
| R3 | Rutas, abajo | `test_el_punto_llega_al_documento_como_lo_pide_el_contrato` |
| R4 | Objeciones, abajo | Las que se nombran |
| R5 | `_punto` en `ext_mtc_tabla.py`, `touches` en `limites.py`, `ambito.punto` en el contrato, `crucesDe` en `desvios.js` | `test_tablero_vias_tabla.py`, `tablero-desvios-cortes.test.mjs` |
| R6 | 15 cambios hechos a propósito. Dos pasaban: uno mostró una condición que sobraba y se quitó; el otro, una prueba que faltaba | Prueba «la cruz va en el punto que da el MTC» |
| R7 | En el navegador, dos cruces a 14 km se tapaban y una no se podía tocar. Se juntan por distancia | La misma prueba |
| R8 | La cruz, su aro, su ventana y el pie, en el navegador | `test_la_cruz_con_punto_cae_ahi_y_la_que_no_lo_tiene_lleva_un_aro` |

## Después: provincia por provincia

Pedido del propietario: planes de cada departamento y provincia. La primera búsqueda fue por departamento.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Se buscó en las 52 provincias con vías afectadas y, por grupos, en las otras 144. No apareció ninguna ruta nueva y vigente. El resultado está en la [guía](../tablero/desvios.md) | Sin prueba: es una lectura |
| R4 | Los nueve cierres de Ocoña decían «No se encontró», aunque la ruta por Cusco es para ellos: llevaba solo el código de Atico | «cada cierre de la Panamericana entre Atico y Ocoña lleva a la ruta por Cusco» |
| R5 | `rodea`: los demás distritos de un corte largo | «un corte largo toca varios distritos», en `tablero-desvios-cortes.test.mjs` |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Publicar la lista de Provías del 30 de diciembre | Es de un día. Un cierre nuevo no estaría, y uno resuelto parecería vigente |
| Leer cada día el servicio de Provías | Corta la conexión a nuestro programa, y no se busca cómo evitarlo |
| Calcular el punto con el kilómetro sobre OpenStreetMap | Sus carreteras no traen la progresiva del MTC |
| **El punto que ya viene en la tabla diaria del MTC** | Elegida: es del mismo reporte que dice que la vía está cerrada |

1. El punto está mal escrito y la cruz cae en otra región. Fixed: tiene que caer en su distrito (`test_el_punto_de_un_tramo_vale_solo_si_cae_en_su_distrito`).
2. Una vía junto al mar o en el límite se descarta por el borde simplificado. Fixed: vale hasta 150 m (`test_un_punto_junto_al_borde_de_su_distrito_vale_y_uno_a_medio_kilometro_no`).
3. Una cruz en el centro del distrito pasa por el punto exacto. Fixed: lleva un aro, y el pie y la tabla lo dicen (`test_la_cruz_con_punto_cae_ahi_y_la_que_no_lo_tiene_lleva_un_aro`).
4. El punto está en el distrito correcto y aun así lejos del daño. Trade-off T1000.
5. El MTC corrige el punto y el mapa sigue con el viejo. Fixed: prueba «si el MTC corrige el punto, el mapa se dibuja de nuevo».
6. Un documento con el campo nuevo se rechaza entero. Fixed: el contrato lo admite y es opcional (`test_el_punto_llega_al_documento_como_lo_pide_el_contrato`).
7. Un punto que no son dos números, o fuera del país, rompe el dibujo. Fixed: va al centro (prueba «la cruz va en el punto que da el MTC»).
8. En el mapa del país varias cruces siguen juntas. Trade-off T1001.
9. Un corte que toca dos distritos deja a uno sin su ruta. Fixed: `rodea` (`tablero-desvios-cortes.test.mjs`).
10. Una nota local de una provincia sin vías afectadas no apareció en la búsqueda por grupos. Gap: la guía lo dice y la página pide preguntar antes de viajar.
11. El texto del aro suma dos líneas bajo el mapa y, con letra ancha y 600 px de alto, la página se corre. Lo encontró la CI. Fixed: el texto es más corto (`test_con_la_lista_publicada_nada_se_sale_ni_se_encima`, ahora también con letra ancha a 600 px). Al entrar #607 la leyenda de la suma creció y volvió a correrse: con los desvíos puestos el mapa cede 20 px en esa ventana.

## Compensaciones

- **T1000.** Cuatro de 116 puntos difieren en más de 1 km de los de Provías, y uno en 9 km, en un cierre que mide 9 km. No se sabe cuál es el bueno. La página da el del MTC, con su vía y su kilómetro.
- **T1001.** Solo se juntan las cruces de un mismo distrito. Las de distritos vecinos pueden tocarse en el mapa del país; al acercarse a su departamento se separan.
