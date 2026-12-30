# Alimentos: que lo que falta y lo que cambió se note

Arreglos sobre `dc23b842`, para la rama de «Alimentos y cosechas». No cambia el diseño, el menú ni la vista con que abre el mapa. Reglas y fuentes:
`docs/tablero/alimentos.md`.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Ya pasó aquí que un silencio se leyera como calma (sección 6 de `AGENT.md`). En esta pantalla, Tumbes, Amazonas y San Martín no tienen precio desde fines de noviembre y la tarjeta decía «Todas las ciudades con precios de diciembre reportan sus alimentos básicos» | `los departamentos sin dato se nombran arriba…`, en `tablero-alimentos.test.mjs` |
| R1 | Que se lea de cuáles no se sabe, cuánto depende la cifra de un solo alimento y qué cambió en el archivo si ya no cuadra. Papeles: dominio, datos y UXA | `test_los_departamentos_sin_dato_se_leen_al_abrir_sin_desplazarse` |
| R2 | PMA ([ALPS](https://documents.wfp.org/stellent/groups/public/documents/manual_guide_proced/wfp264186.pdf)) y FAO ([IFPA](https://unstats.un.org/sdgs/metadata/files/Metadata-02-0C-01.pdf)): un alza se juzga contra lo usual de ese mes, con 3 años de historia o más. FMI ([manual del IPC, cap. 8](https://imf.org/~/media/Files/Data/CPI/chapter-8-calculating-cpis-in-practice.ashx)): se comparan los mismos productos, y repetir el último precio sesga hacia «no cambió». El 10 % de un mes a otro es el corte «alto» del [Global Market Monitor](https://docs.humdata.org/about/hdx-signals/datasets/market-monitoring.md), que mira países y no departamentos | `la foto publicada cuadra…`, en `tablero-alimentos.test.mjs` |
| R3 | Tres maneras de decir si el nivel crítico es firme, medidas abajo. Elegida la incidencia | `se dice cuánto depende el nivel crítico de un solo alimento…`, en `tablero-alimentos.test.mjs` |
| R4 | Cinco maneras de equivocarse, abajo | `test_la_tarjeta_de_los_criticos_no_se_puede_quitar_y_dice_por_que` |
| R5 | `alimentos-costo.js` hace la cuenta y la usan la revisión del archivo y la tarjeta. `cambio()` se partió: tenía complejidad 11 y el techo es 10 | `la semana es siempre un porcentaje…`, en `tablero-alimentos.test.mjs` |
| R6 | 11 mutaciones, y cada una hace fallar una prueba. Las 7 pruebas de Node nuevas o cambiadas fallan con el código de `dc23b842`. Los 41 botones, las 28 vistas y los 25 departamentos hacen lo que dicen | `test_cada_boton_y_cada_vista_hace_lo_que_dice` |
| R7 | 18 cambios simulados en el archivo. Antes: 1 avisaba bien, 5 rompían la página con un error de programación y 12 pasaban callados. Ahora avisan los 18 y dicen dónde | `un archivo que cambió por dentro no se dibuja…`, en `tablero-alimentos.test.mjs`; `test_un_archivo_que_ya_no_cuadra_se_dice_y_no_se_dibuja` |
| R8 | Falta el lector, la historia de 3 a 5 años y decidir con qué vista abre el mapa | Sin prueba: es trabajo siguiente |

## Tres rutas para decir si es firme

Se midieron con la foto del 28 de diciembre, en los 19 departamentos con dato.

| Ruta | Críticos | Qué objetaría quien sabe de precios |
|---|---|---|
| Dejar solo la cifra del mes | 8 | Un alimento decide el nivel y la pantalla no lo dice: es una alerta de papa con nombre de canasta |
| Promedio geométrico, que supone que se cambia de alimento cuando uno sube | 8, con cifras 0,6 a 2,6 puntos menores | Supone un cambio de dieta que nadie midió en una emergencia, y no separa la papa del resto |
| **Incidencia: la misma suma con la papa quieta** | 8, y dice que sin la papa queda 1 (Piura) | No quita la estación. Es la que se eligió: no cambia ninguna cifra publicada y se explica en una línea |

## Qué se halló y no se cambió aquí

**La vista con que abre el mapa contradice al titular por cómo se calcula.** «Presión» usa la mediana del cambio de un año de todos los alimentos con el
mismo peso, la papa igual que el ajo, que es lo que T760 había descartado para el mes. Entre los 18 departamentos con las dos cifras, el orden de uno no dice
nada del otro (correlación de rangos: −0,03). Apurímac es el primero en costo del mes y tiene 9 puntos de 100. Con los kilos de cada departamento su alza de un
año no es 2,4 % sino 27,8 %. Pesarla así tampoco arregla la escala: 14 de los 18 pasarían el tope de 50 puntos, que se alcanza con 20 %. Lo mejor es abrir en un
alimento o en el costo, y eso es del diseño.

## Cinco maneras de equivocarse

1. Que la revisión sea tan estricta que un redondeo tire la página. Fixed: el margen es 0,1 puntos y S/ 0,6, y la foto publicada pasa (`la foto publicada pasa la misma revisión`).
2. Que el titular crezca y saque las tres secciones de la pantalla a 1366 × 768. Fixed: «Sin dato» entra en lugar del arroz que entra a Lima, que ya tiene su tarjeta (`test_lo_de_arriba_entra_en_la_pantalla_y_nada_se_sale`).
3. Que «Personalizar» diga «está en rojo» de algo que no es rojo. Fixed: va con `fijo` y su motivo, y no con `gravedad: 2`.
4. Que quitar los condimentos deje la suma de la producción sin cuadrar con la lista. Trade-off T853: el total sigue siendo el del MIDAGRI, con ellos dentro.
5. Que alguien lea «sin el alza en papa» como que la papa no importa. Does not apply: la tarjeta dice primero la cifra completa y el nivel.

## Decisiones

| Nº | Se decidió | En vez de | Costo |
|---|---|---|---|
| T850 | Si una cifra no sale de sus precios, no se dibuja nada | Esconder solo ese departamento | Un error en uno deja sin página a los 25 hasta corregirlo |
| T851 | El titular nombra los departamentos sin dato | El arroz que entra a Lima, que sigue en su tarjeta | Quien solo lee el titular ya no ve el arroz |
| T852 | Con precios de otro mes la página falla y lo dice | Escribir el mes en los 43 sitios que hoy dicen diciembre o noviembre | Quien haga el lector tiene que cambiar los textos en la misma PR |
| T853 | Ají, rocoto, pimiento y páprika no salen en la lista de producción | Quitarlos del archivo | El total del departamento los sigue contando, y puede quedar una lista con dos cultivos |
| T854 | Un cultivo que sube 200 % o más lleva «salto atípico, por verificar» | Esconderlo | El corte es criterio nuestro; sin las toneladas no se sabe si la base era chica |
