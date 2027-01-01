# Camas de hospital: una pestaña por zona del país

La tarjeta dice «Tacna 95 %» y no cuántas camas quedan en el país ni en qué zona se están llenando.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El MINSA ya se lee cada noche: camas libres y totales por departamento, de hospitalización, cuidados intensivos y solo para dengue. No hay otra lectura que agregar | `test_una_cifra_del_pais_y_las_mismas_por_departamento_que_trae_la_fuente` |
| R1 | Una pestaña con una cifra del país, cinco zonas, el mapa y los 25 departamentos, del más lleno al menos | `test_una_cifra_del_pais_y_las_mismas_por_departamento_que_trae_la_fuente` |
| R2 | Un porcentaje de zona se calcula sumando camas. Promediar departamentos daría el mismo peso a 20 camas que a 5900 | `una zona suma camas, no promedia porcentajes, y nombra a quien no informó` |
| R3 | Otras dos rutas. Ponerlo en el detalle de Salud: compite con las enfermedades y pide cuenta. Usar las macrorregiones de otra institución: no hay una sola oficial, así que cada zona nombra sus departamentos | `las cinco zonas reparten los 25 departamentos, sin repetir ni olvidar` |
| R4 | Cinco maneras de equivocarse, abajo | `cero camas o más libres que camas no es un dato` |
| R5 | Usa las capas y los cortes de «Camas ocupadas» (`capas.js`): la tarjeta, el mapa principal y esta página dan la misma cifra | `test_una_cifra_del_pais_y_las_mismas_por_departamento_que_trae_la_fuente` |
| R6 | Ocho mutaciones, cada una hizo fallar una prueba: la suma, quién falta, el dato imposible, el plazo del robot, el de la fuente, el orden, los decimales del mapa y una zona sin un departamento | `un dato viejo se dice, sea porque el robot se detuvo o porque la fuente no publicó` |
| R6 | La cifra vencida conservaba su color. Ahora dice lo último que se supo, sin color ni alerta | `una cifra vencida dice lo último que se supo, sin color ni alerta` |
| R7 | Se tocan los 25 departamentos en los tres tipos de cama, a 1366 y a 390 px | `test_cada_tipo_de_cama_y_cada_departamento_responde` |
| R8 | Faltan EsSalud y las clínicas: no se encontró una publicación diaria que se pueda leer | `arriba va una sola cifra, la del país como la da la fuente, y qué hospitales faltan` |

## Revisión en contra

| Qué puede salir mal | Qué se hizo |
|---|---|
| Se lee como todas las camas del Perú | Fixed: junto a la cifra dice de qué hospitales es y cuáles faltan. `arriba va una sola cifra, la del país como la da la fuente, y qué hospitales faltan` |
| Una zona se ve bien porque un departamento no informó | Fixed: «Sin dato» con su nombre, en la zona. `una zona suma camas, no promedia porcentajes, y nombra a quien no informó` |
| La cifra de ayer se toma por la de hoy | Fixed: lleva su fecha y, pasado el plazo, «Dato atrasado». `test_un_dia_despues_sin_datos_nuevos_dice_que_esta_atrasado` |
| Alguien quita una zona y olvida que la quitó | Fixed: queda nombrada debajo y vuelve si se pone en rojo. `test_plegar_y_quitar_se_anuncia_y_vuelve` |
| Otra pestaña más empuja el menú a dos renglones | Fixed: se mide de 1366 a 1920. `test_todo_entra_en_la_pantalla` |

## Lo que se cede

| Nº | Qué | Por qué se acepta |
|---|---|---|
| T1487 | Las cinco zonas son del equipo, no una división oficial | Se nombra cada departamento, y la tabla los da uno por uno |
| T1488 | Una cama libre en la zona puede estar a un día de camino | Es capacidad, no una derivación. La tabla dice en qué departamento está |
| T1489 | El porcentaje de la zona cuenta solo a los departamentos que informaron | Inventar el que falta sería peor, y se dice cuál falta |
