# Alimentos: que lo que falta y lo que cambió se note

Arreglos sobre `dc23b842`, unidos después con `3433bb36`, para la rama de «Alimentos y cosechas». No cambia el diseño, el menú ni la vista con que abre el mapa. Reglas y fuentes:
`docs/tablero/alimentos.md`.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Ya pasó aquí que un silencio se leyera como calma (sección 6 de `AGENT.md`). En esta pantalla, Tumbes, Amazonas y San Martín no tienen precio desde fines de noviembre y la tarjeta decía «Todas las ciudades con precios de diciembre reportan sus alimentos básicos». Mirloct ya quitó esa frase en `3433bb36`; arriba seguían sin nombrarse | `los departamentos sin dato se nombran arriba…`, en `tablero-alimentos.test.mjs` |
| R1 | Que se lea de cuáles no se sabe, cuánto depende la cifra de un solo alimento y qué cambió en el archivo si ya no cuadra. Papeles: dominio, datos y UXA | `test_los_departamentos_sin_dato_se_leen_al_abrir_sin_desplazarse` |
| R2 | PMA ([ALPS](https://documents.wfp.org/stellent/groups/public/documents/manual_guide_proced/wfp264186.pdf)) y FAO ([IFPA](https://unstats.un.org/sdgs/metadata/files/Metadata-02-0C-01.pdf)): un alza se juzga contra lo usual de ese mes, con 3 años de historia o más. FMI ([manual del IPC, cap. 8](https://imf.org/~/media/Files/Data/CPI/chapter-8-calculating-cpis-in-practice.ashx)): se comparan los mismos productos, y repetir el último precio sesga hacia «no cambió». El 10 % de un mes a otro es el corte «alto» del [Global Market Monitor](https://docs.humdata.org/about/hdx-signals/datasets/market-monitoring.md), que mira países y no departamentos | `la foto publicada cuadra…`, en `tablero-alimentos.test.mjs` |
| R3 | Tres maneras de decir si el nivel crítico es firme, medidas abajo. Elegida la incidencia | `se dice cuánto depende el nivel crítico de un solo alimento…`, en `tablero-alimentos.test.mjs` |
| R4 | Cinco maneras de equivocarse, abajo | `test_la_tarjeta_de_los_criticos_no_se_puede_quitar_y_dice_por_que` |
| R5 | `alimentos-costo.js` hace la cuenta y la usan la revisión del archivo y la tarjeta | `la semana es siempre un porcentaje…`, en `tablero-alimentos.test.mjs` |
| R6 | 11 mutaciones, y cada una hace fallar una prueba. Las 7 pruebas de Node nuevas o cambiadas fallan con el código de `dc23b842`. Los 41 botones, las 28 vistas y los 25 departamentos hacen lo que dicen | `test_cada_boton_y_cada_vista_hace_lo_que_dice` |
| R6, cifras | Se rehicieron aparte 5576 cifras, colores, unidades y nombres de los mapas, las tarjetas, las listas, los detalles y las notas. Lo que no cuadraba, abajo | `tablero-alimentos-cifras.test.mjs` |
| R7 | 18 cambios simulados en el archivo. Antes: 1 avisaba bien, 5 rompían la página con un error de programación y 12 pasaban callados. Ahora avisan los 18 y dicen dónde | `un archivo que cambió por dentro no se dibuja…`, en `tablero-alimentos.test.mjs`; `test_un_archivo_que_ya_no_cuadra_se_dice_y_no_se_dibuja` |
| R7, otra lectura | Una sesión que no lo escribió rehízo las cuentas y probó 20 mutaciones: 9 pasaban. Se cerraron las del texto visible: precios de antes y de ahora, mayorista, frente a noviembre y las listas de cultivos | `tablero-alimentos-cifras.test.mjs`, en `una alza que sale en una tarjeta…` |
| R7, tercera lectura | Otra sesión leyó `64fa04cd`: el texto del método decía que todo sale del SIEA, y las carnes son del SISAP. Corregido, y se cerraron cuatro huecos de la revisión del archivo | `a una tarjeta no le puede faltar una de las cifras que escribe`, en `tablero-alimentos.test.mjs` |
| R8 | Falta el lector, la historia de 3 a 5 años y decidir con qué vista abre el mapa | Sin prueba: es trabajo siguiente |

## Tres rutas para decir si es firme

Se midieron con la foto del 28 de diciembre, en los 19 departamentos con dato.

| Ruta | Críticos | Qué objetaría quien sabe de precios |
|---|---|---|
| Dejar solo la cifra del mes | 8 | Un alimento decide el nivel y la pantalla no lo dice: es una alerta de papa con nombre de canasta |
| Promedio geométrico, que supone que se cambia de alimento cuando uno sube | 8, con cifras 0,6 a 2,6 puntos menores | Supone un cambio de dieta que nadie midió en una emergencia, y no separa la papa del resto |
| **Incidencia: la misma suma con la papa quieta** | 8, y dice que sin la papa queda 1 (Piura) | No quita la estación. Es la que se eligió: no cambia ninguna cifra publicada y se explica en una línea |

## Cada cifra contra el archivo

La cuenta va aparte, en `tablero-alimentos-cifras.test.mjs`: lee `precios.json`, no usa las funciones de la página y compara lo que se ve. No se pudo ir a
las fuentes del MIDAGRI y del INEI: esto dice que la página muestra lo que trae el archivo, no que el archivo sea cierto.

| Qué no cuadraba en `3433bb36` | Causa | Aquí |
|---|---|---|
| La leche decía «el kilo» y «S/ por kg» en 41 sitios. Es el precio de una lata de 395 g: el kilo sale a más del doble | La cuenta del costo convierte la lata y los textos no | Fixed: dice «la lata de 395 g» y «(lata)» |
| «Menor envío de arroz desde San Martín y La Libertad» dejaba fuera a Loreto, que pasó de 1985 t a 0: quitó más que La Libertad | El archivo traía dos nombres escritos aparte de los envíos | Fixed: los nombres salen de los envíos |
| En 6 mapas de alimentos había 18 departamentos sin color que nadie nombraba. El de res no decía por qué falta Lima | La lista de los que faltan era la misma para todos los alimentos | Fixed: cada mapa nombra los suyos y su motivo |
| «También sube 20 % o más en La Libertad y Cajamarca» dejaba fuera a Ayacucho, con +20,35 % en pollo | Otra lista escrita aparte en el archivo | Fixed: sale de los precios de cada departamento |
| «Sin los de exportación o industria», pero la producción cuenta uva, palta, mango y caña de azúcar | El texto decía más de lo que se hizo | Fixed: el texto nombra qué se sacó y qué se quedó |
| Pollo en la lista del país: +6,08 %. La mediana de sus 19 ciudades da +7,30 % | Los otros 24 alimentos sí dan la mediana de sus ciudades, que es lo que la página dice mostrar. De dónde salió el 6,08 no se sabe | Fixed: 7,30, como los demás (T857). Si Mirloct tiene otra cuenta, se cambia en el archivo |

**Con qué vista abre el mapa.** En `dc23b842` abría con una mediana sin peso que contradecía al titular (correlación de rangos de −0,03 en 18 departamentos).
Mirloct lo corrigió en `3433bb36`: abre con el costo, y el titular, el mapa y el detalle dicen lo mismo.

**La fuente cambia quién es crítico.** `alimentos.md` dice que con los precios diarios del SISAP Pasco y Lambayeque dan +9,5 %, debajo del corte. En la pantalla
salían críticos sin ese aviso. Fixed: siguen críticos y dicen «en el límite», con la otra cifra (T856). Qué fuente manda lo deciden los expertos.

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
| T856 | Con dos fuentes que no coinciden manda la completa y se avisa «en el límite» | Bajar a esos dos a vigilancia, o esperar | Dos de los ocho críticos pueden no serlo; quien lee solo el titular no ve el aviso |
| T857 | Pollo en la lista del país pasa de +6,08 % a +7,30 % | Dejar una cifra que no sale de sus ciudades | Se corrige sin saber de dónde salió la otra |
| T858 | La nota de la papa dice «cerca de 2 %» y nombra el documento | «2,4 % (MIDAGRI, 2018)», sin enlace | Se pierde un decimal: es lo que se pudo confirmar en la Nota Técnica 2, de mayo de 2018, y no se leyó en el sitio del ministerio |
| T855 | El arroz nombra a todos los del archivo que enviaron menos, del que más toneladas dejó de enviar al que menos | Solo los tres primeros | Con muchos departamentos la línea sería larga; hoy son cuatro |
| T860 | Lo primero que se lee es «Precios al 28 dic; hoy pueden ser otros», y cada mapa y cada columna del mes lleva ese día | Decirlo solo en la nota de abajo | El titular es más largo. Un precio puede cambiar mucho en dos días, y el promedio del mes no lo muestra |
| T859 | Un departamento que pasó a cero toneladas dice «sin registro este año» | «−100 %» | No se lee cuánto enviaba: está en el mapa |
