# Cada tarjeta: el total a la izquierda y, a la derecha, qué parte es de los últimos 2 meses y de la última semana

Las tarjetas mezclaban un total, un cambio porcentual y una flecha junto al mismo número. «500 casos, +50 %» se leía como la mitad de los 500, y el cambio de inundaciones comparaba los avisos de hoy con los de otra semana. No decían si lo de ahora recién empieza o ya viene de antes.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Un porcentaje al lado de un total se lee como parte de él. Los avisos vigentes no dicen cuántas inundaciones hubo | `una enfermedad: el total del año, qué parte es de 2 meses y qué parte de esos 2 meses es de la última semana completa`, en `tablero-dos-columnas.test.mjs` |
| R1 | A la izquierda, un total fijo sin porcentaje ni flecha. A la derecha, dos renglones: qué parte del total es de los últimos 2 meses y qué parte de esos 2 meses es de la última semana, cada uno con su color | `la tarjeta escribe el total, las dos partes y las muertes del mismo plazo; a la izquierda no hay porcentaje ni flecha` |
| R2 | Una parte solo existe donde los sumandos son de lo mismo: los casos, las emergencias, los cortes y los cierres de vías. Un promedio de camas o una fórmula no se parten y quedan como estaban | `si su historia no llega a 2 meses, dice «s/d» y desde cuándo hay; un total de cero no se parte` |
| R3 | Otras tres rutas. Dos barras: piden leer una escala y no entran en una portátil. La cantidad y no la parte: obliga a dividir de cabeza. Solo el cambio frente al periodo anterior: es lo que se leía mal | `test_las_dos_columnas_se_ven_enteras_en_cada_pantalla` |
| R4 | Seis maneras de equivocarse, abajo | `recién empezado el año, el total de enero no tapa 2 meses de casos: va el de noviembre, sin color en los 2 meses` |
| R5 | `dos-columnas.js` hace la cuenta y el dibujo. Elegir «Último mes» o «Última semana» cambia la columna de la derecha, y el total no se mueve. Inundaciones y movimientos en masa cuentan emergencias del COEN, por el día en que ocurrieron (`ext_coen._cuantas`). Las estaciones de río cuentan lugares distintos (`ext_altos.py`) | `al elegir un mes o una semana el total no se mueve: cambia la columna de la derecha` |
| R5 | El mapa principal lleva los íconos del mapa de alimentos, con el mismo dibujo (`senales.js`), y se quitan con un botón. En alimentos, una vía cerrada dice qué la cerró | `cada departamento lleva un ícono por cada rojo, y la leyenda dice en cuántos; lo que no llegó dice «s/d», no cero`, en `tablero-senales.test.mjs` |
| R5 | La página de camas suma a EsSalud: el país arriba, cada zona y cada departamento. Es el promedio de un mes, así que lleva su mes, no tiene color y no se suma con las camas de hoy del MINSA | `EsSalud va aparte, con su mes, y no se suma con las camas del MINSA` |
| R6 | Treinta y seis mutaciones: el número de semanas, la parte contra el total equivocado, el año que recién empieza, la historia incompleta, el cero, lo de antes con días sin leer, los fallecidos del otro plazo, un naranja con ícono. Cada una hace fallar su prueba | `test_cuantas_emergencias_hubo_y_en_que_dia_ocurrio_cada_una` |
| R7 | Si EsSalud no llega, o llega sin su mes, la página queda como estaba; en la sala, el mapa dibuja los íconos que nombra su leyenda | `test_las_camas_de_essalud_van_con_su_mes_y_no_cambian_las_del_minsa` |
| R7 | De 390 a 1920 px, con letra normal y ancha, en cada periodo y en la sala. Nada se encima ni se sale | `test_las_dos_columnas_se_ven_enteras_en_cada_pantalla` |
| R7 | Con los temas en cinco tiras la tarjeta tiene 122 px, y el nombre salía de a una letra por renglón. En una tarjeta angosta las dos columnas suben al lado del número, o van debajo del nombre | `test_en_cinco_tiras_el_numero_el_nombre_y_sus_columnas_no_se_pisan` |
| R8 | La otra columna de los ríos necesita 56 días anotados, que se cumplen el 23 de febrero de 2027. Hasta entonces dice «s/d», y después sale sola | `test_lo_de_antes_sale_solo_con_todos_sus_dias_leidos_y_los_dos_meses_cuando_hay_tantos` |

## Revisión en contra

| Qué puede salir mal | Qué se hizo |
|---|---|
| El 1 de enero el total del año cae a unos pocos casos y 2 meses serían el 2000 % | Fixed: si el año no cubre los 2 meses, va el total desde noviembre. `recién empezado el año, el total de enero no tapa 2 meses de casos: va el de noviembre, sin color en los 2 meses` |
| Falta una semana en la historia y la parte sale más chica | Fixed: «s/d», y la semana se compara con el total y lo dice. `sin una de las 8 semanas no se inventa la parte de los 2 meses, y la semana se compara con el total y lo dice` |
| Las emergencias del COEN se toman por todas las que hubo | Fixed: la tarjeta dice «al menos». `una emergencia es un mínimo, y la tarjeta lo dice` |
| Al salir el aviso de lluvia de la tarjeta se pierde el rojo del tema | Fixed: pasa a la ventana y sigue dando su color. `las inundaciones se cuentan por las emergencias que hubo, y el aviso pasa a la ventana sin dejar de dar su color` |
| Una laguna glaciar en rojo no se ve porque salió de la tarjeta | Fixed: en rojo, vuelve. En naranja o amarillo queda en la ventana y en el mapa. `tablero-lagunas.test.mjs` |
| Los íconos tapan la cifra del mapa o se leen como un aviso propio | Fixed: van debajo de la cifra, solo donde la fuente da rojo, y no salen con los pines de un número. `se quitan con su botón, y no salen con un número encima` |
| Hubo eventos antes y ninguno en los 2 meses: la semana se dividía entre cero | Fixed: pasa a ser parte del total, y lo dice. `sin ninguno en los 2 meses, o en el mes, la semana es parte del total y no de un cero` |
| Faltan días por leer y menos ríos altos se ven como una baja | Fixed: dice «al menos» y no lleva color; si aun así son más que antes, sube. `con días sin leer, menos ríos altos que antes no es una baja; más que antes sí es un alza, y dice «al menos»` |
| El mes llega escrito «setiembre» y EsSalud desaparece | Fixed: `septiembre se lee con «p» o sin ella`, en `tablero-camas.test.mjs` |

## Lo que se cede

| Nº | Qué | Por qué se acepta |
|---|---|---|
| T1880 | El color de «2 meses» compara el ritmo por día con el del resto del año, y el de «1 semana», con la semana anterior: son dos preguntas distintas | La ventana dice contra qué se comparó cada uno |
| T1881 | El botón «Desde el 1 nov» pasa a llamarse «Total» | El total de una enfermedad es el del año, y el de un corte, desde noviembre. Cada tarjeta dice desde cuándo |
| T1882 | Con un mes o una semana elegidos, la cantidad de ese plazo se lee en la ventana y en el mapa, no en la tarjeta | La tarjeta tiene sitio para una cifra grande, y el total es la que no cambia |
| T1883 | Las viviendas destruidas salen de la línea de la tarjeta | Llegan con retraso y están en la ventana del tema |
| T1884 | Contar emergencias deja fuera las que no tienen reporte del COEN | Es la única cuenta nacional por día, y se dice que es un mínimo |
| T1885 | Un río que subió tres veces cuenta una vez | Cuenta lugares, no crecidas: sumar días contaría siete veces un río alto toda la semana |
