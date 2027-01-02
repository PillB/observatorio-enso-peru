# 2027-01-02 · Los mapas se acercan hasta la ciudad, y cada ventana lleva el suyo

Pedido del propietario: revisar con Playwright todo lo que se puede tocar en los mapas. Que cada uno pase del país al departamento, al distrito y a la ciudad, y que cada ventana y cada detalle tenga un mapa con sus lugares, que se pueda elegir, filtrar y acercar. Después pidió inventariar todo lo que se abre desde «Frente externo» y desde «Mapa».

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Un programa apretó todo lo que se puede apretar. Solo se acercaba el mapa principal, y hasta el departamento; unas 25 ventanas no tenían ninguno | `test_cada_ventana_trae_un_mapa_que_llega_hasta_la_ciudad` |
| R1 | Qué hay para dibujar: límites del INDECI, capital de los 1891 distritos, ríos del IGN, manzanas en riesgo del CENEPRED y sitios de OpenStreetMap. Calles no: el Tablero solo tiene las de cada desvío, en su plano | `test_los_archivos_del_mapa_son_los_que_escriben_los_programas` |
| R2 | El mapa principal, el de Dengue y el de Tormentas ya tenían su propio estado: se quedan con él y comparten el paso de cerca | `test_el_mapa_de_como_amanecio_llega_a_la_ciudad_y_vuelve` |
| R3 | Rutas, abajo | `tablero-zoom.test.mjs` |
| R4 | Objeciones, abajo | Las que se nombran |
| R5 | `zoom.js` (lo que se toca), `zoom-niveles.js` (las cuentas), `zoom-dibujo.js`, `zoom-vista.js`, `zoom-datos.js` y `zoom-ventana.js` (qué mapa le toca a cada ventana) | `tablero-zoom.test.mjs` |
| R6 | 27 cambios hechos a propósito en las cuentas del mapa. Cuatro pasaban: faltaba probar un punto aproximado, una capital dudosa y que los sitios no se pidan antes de la ciudad; el cuarto da el mismo resultado de otra forma. Ahora los otros 26 hacen fallar su prueba | Las mismas |
| R7 | En el navegador, a 390, 1366 × 620, 1366 × 768 y 1920 × 1080. Un punto que solo decía «Piura» tapaba a Castilla y no dejaba tocarla; las cifras de los pines no se leían en una ventana; los límites a 440 m dejaban cuñas blancas entre distritos en la vista de la ciudad. Los tres se corrigieron | `test_el_mapa_de_cada_pagina_publica_llega_a_la_ciudad`, `test_se_lee_en_cada_estilo` |
| R8 | La segunda vuelta al inventario halló diez ventanas sin mapa: leptospirosis, neumonía, diarrea, camas, camas para dengue, avisos de huaico, lagunas, impacto humano, ENFEN y Enfermedades. Ahora lo llevan sin colores, y dice por qué | `test_lo_que_solo_se_sabe_del_pais_lo_dice_y_no_pinta_ningun_departamento` |

## Inventario

| Dónde se aprieta | Ventanas que salen | Con mapa hasta la ciudad |
|---|---|---|
| «Frente externo» | 20 | 20 |
| «Mapa» | 1, y las 25 de sus departamentos | todas |
| «Frente interno» | 5 | 5 |
| «Lo que viene» | 9 | 9 |
| «Indicadores» | 134 | 134 |
| «Datos públicos» | 11 páginas, con Dengue y Tormentas | 11 |

Tres ventanas no llevan mapa porque no hablan de un lugar: las fuentes, qué significa la probabilidad y la lista de medidas. Las de una ruta de desvío llevan su propio plano.

## Hasta dónde llega cada dato

| Llega hasta | Qué |
|---|---|
| El punto exacto | Hospitales, estaciones de río y de lluvia, sedes propias, la mayoría de rutas y los cierres que el MTC ubica |
| El distrito | Cortes de agua, avisos de lluvia y de huaico con mapa del SENAMHI, distritos en riesgo, dengue esperado |
| La provincia | Precio de los combustibles, avisos de lluvia sin mapa |
| El departamento | Casos de dengue, leptospirosis y diarrea, camas, medicinas, cortes de luz, precios de alimentos, protestas |
| Solo el país | Neumonía, damnificados y afectados, camas de clínicas y el estado de El Niño |

## Decision red team

| Ruta | Por qué se descarta o se elige |
|---|---|
| Una biblioteca de mapas con fondo de calles | Pide imágenes a un tercero en cada movimiento: la página no carga nada de afuera, y el tercero sabría qué mira cada quien |
| Agregar los pasos a cada mapa por separado | Once copias del mismo estado, cada una con sus defectos |
| **Un solo mapa que se acerca, con los dibujos que ya existen** | Elegida: cada pantalla entrega su dato y el resto es común |

1. Un dato del departamento se lee como del distrito al acercarse. Fixed: la ficha dice «Es el dato de todo el departamento: su fuente no lo da por distrito» (`un dato del departamento no se hace pasar por uno del distrito`).
2. Un punto en el centro del distrito se toma por el lugar exacto. Fixed: lo exacto va relleno y lo aproximado, en aro, y el texto dice «lugar aproximado» (`lo que solo dice su zona va a su centro y se sabe que es aproximado; una ciudad va en su capital`).
3. Un mapa sin colores se lee como «sin peligro». Fixed: dice que su fuente no da el lugar, o que no llegó (`una ventana sin lugares lleva su mapa sin colores y dice por qué`).
4. Una ciudad sin letras se lee como una ciudad sin hospitales. Fixed: dice que OpenStreetMap puede no tenerlos anotados.
5. Acercarse descarga demasiado en un teléfono. Trade-off T1980: cada archivo se pide recién en su paso (`cada archivo se pide una vez y recién en su paso; el que no llegó se vuelve a pedir`).
6. Mañana alguien agrega una ventana sin mapa. Fixed: la prueba aprieta todos los botones, sin lista que mantener (`test_cada_ventana_trae_un_mapa_que_llega_hasta_la_ciudad`).
7. Al acercarse, la lista esconde filas sin decirlo. Fixed: dice cuántas de cuántas quedan y cómo verlas todas (`test_al_acercarse_la_lista_deja_solo_lo_de_ese_lugar_y_dice_cuantas`).
8. En la vista de la ciudad se buscan calles y no hay. Gap: lo dice la pantalla. Traerlas pide descargar OpenStreetMap, y este entorno no llega a ese servidor.

## Compensaciones

- **T1980.** La ciudad descarga los sitios de todo su departamento: 2,6 MB en Lima, menos en los demás. Partirlos por ciudad ahorraría datos y multiplicaría los archivos.
- **T1981.** Los límites de cerca suman 2,6 MB en el repositorio, a 55 m. Solo baja el del departamento que se mira.
- **T1982.** Tocar un círculo de Dengue acerca el mapa y ya no lleva la página hasta la fila: la fila queda marcada, y el mapa no se va de la vista. Lo mismo en Camas, Alimentos y «Lo que viene»; ahí la ventana del departamento se abre con un botón.
- **T1983.** En 22 distritos la capital no cae dentro de su límite: el punto va igual y dice «aproximado».
- **T1984.** Una ventana de un dato nacional gana un mapa que no aporta ese dato. El propietario pidió que todas lo lleven, y sirve para ubicarse.
