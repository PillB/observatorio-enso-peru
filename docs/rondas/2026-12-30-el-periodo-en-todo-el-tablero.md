# 2026-12-30 · El periodo elegido cambia todo lo que puede cambiar, y lo demás lo dice

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | El propietario vio que «Desde el 1 nov», «Último mes», «Última semana» y «Hoy» no cambian todos los indicadores. Pidió probar todas las combinaciones, con capturas, y arreglarlo | `tablero-periodo-lugares.test.mjs` |
| R1 | Que un número, su mapa y su lista hablen siempre de los mismos días. Papeles: UX, QRE, epidemiología y datos | `el mapa de los cortes de agua reparte los del periodo…` |
| R2 | Se tocaron, en los cuatro periodos, las tarjetas, las capas del mapa, cada número puesto en el mapa, cada «i», los temas, «Indicadores», la sala, el teléfono y las 83 medidas de «Personalizar». Lo peor: ningún mapa cambiaba. «2491 cortes de agua nuevos» encima de los 21 de hoy | `el número elegido lleva al mapa sus lugares del periodo` |
| R3 | 1: rotular todo «hoy» (cierto, y pobre). 2: esconder el mapa en un periodo. 3: guardar historia nueva de cada fuente. Elegida 4: contar lo que las tablas ya traen con fecha, y rotular solo lo que no | `test_cada_periodo_cuenta_las_emergencias_por_el_dia_en_que_ocurrieron` |
| R4 | Abajo | Las pruebas que se nombran |
| R5 | COEN y medicinas mandan `periodos`; agua, luz, vías y huaicos, `deptos`; `ext_dias.py` lleva los periodos en días para los dos lectores de notas. `capa-casos.js` y `mapa-vivo.js` reciben el periodo; `periodo-temas.js` arma los lugares y rotula | `test_por_departamento_cuenta_los_mismos_hechos_y_lo_que_solo_se_sabe_del_pais_no_se_reparte` |
| R6 | Con las tablas de verdad del 30 de diciembre: agua 2528, 1169, 247; fallecidos por huaicos 89, 89, 64 (con la memoria vacía falta el reporte 17814, que el robot sí recuerda: 90); medicinas 4, 3, 0. Un departamento con cero mostraba la lista de hoy, y «como mínimo, al menos» se repetía: corregidos. Después, una revisión automática de todos los números en los cuatro periodos halló cuatro contradicciones más (puntos 11 a 14) | `un departamento que tuvo cero en el periodo no trae la lista de hoy` |
| R7 | T790 a T797 | Ver abajo |
| R8 | Falta guardar cada día el nivel de los ríos y los avisos de huaico, para poder contarlos | `test_el_mapa_y_su_lista_siguen_al_periodo_y_lo_que_no_cambia_dice_hoy` |

## Compensaciones

- **T790.** Ríos, avisos de huaico y lagunas siguen iguales en los cuatro periodos: el robot solo lee lo vigente y nadie guardó lo de antes. Llevan «Hoy» delante.
- **T791.** Por departamento, los cortes de agua se saben desde el 1 de diciembre; el total del país, desde el 1 de noviembre. No suman igual, y la lista lo dice.
- **T792.** Lo del COEN va al día en que ocurrió la emergencia. Un herido que se contó una semana después entra en la semana de la emergencia, y no en la que se supo.
- **T793.** Un departamento con alguna semana de menos de 5 casos queda sin número en el mapa del periodo. Una suma sin esa semana saldría más baja de lo que fue.
- **T794.** Por habitante, los tonos de varias semanas son los de una multiplicados por cuántas son. Así el color dice cómo fue el promedio, y no que ocho semanas suman más que una.
- **T795.** De las camas se sabe el promedio del país en el periodo, y por departamento solo lo de hoy. Se ve lo de hoy, rotulado.
- **T796.** Las muertes por neumonía y por diarrea son las del año en todos los periodos: su fuente solo da ese total, y la tarjeta ya decía «en 2026».
- **T803.** El mapa de una enfermedad abre por cantidad de casos, que dice a dónde mandar gente; por cada 100 000 habitantes está a un toque. Una guía de vigilancia pondría primero la tasa.
- **T797.** El titular, la cinta de avisos y «Frente interno» no siguen al periodo: dicen qué pasa ahora. El titular lleva su fecha.

## Decision red team

1. El mapa y la lista no suman lo que dice el número y nadie lo nota. Fixed: se dice desde cuándo se sabe por departamento (`el mapa de los cortes de agua…`).
2. El documento viejo, sin `periodos`, deja la tarjeta del COEN vacía. Fixed: queda su total con su fecha (`si el documento todavía no trae los periodos del COEN…`).
3. Un hospital con dos notas cuenta dos veces, o el robot y la pantalla lo reconocen distinto. Fixed: es la misma regla, y una prueba las compara (`test_el_robot_y_la_pantalla_reconocen_el_establecimiento_con_la_misma_regla`).
4. «Hoy» delante de algo que no es de hoy, como lo del año o lo de 30 días. Fixed: no se rotula lo que ya dice su plazo (`si el documento todavía no trae…`).
5. Al cambiar de periodo sin datos nuevos, el mapa no se vuelve a dibujar. Fixed: el periodo cuenta como un cambio (`el mapa vivo se vuelve a leer al cambiar de periodo…`).
6. El documento pasa del máximo. Does not apply: con las tablas de verdad subió unos 45 kB y quedó en 1,37 MB de 1,45.
7. Ocho semanas pintan de rojo oscuro a todo el país. Fixed: los tonos se multiplican (`por habitante, los tonos de varias semanas…`).
8. Los avisos de huaico de noviembre no se pueden recuperar. Gap: habría que empezar a guardarlos hoy.
9. Una fila con un departamento que no se reconoce quita el total del país, o hace rechazar el documento entero. Fixed: lo vio la revisión del #508; esa fila cuenta en el país y no se ubica
   (`test_un_huaico_en_un_departamento_que_no_se_reconoce_cuenta_en_el_pais`, `test_un_corte_de_agua_con_un_distrito_que_no_existe_no_va_a_ningun_departamento`). Las dos fallan con el código de antes.
10. En la sala, con la letra de GitHub, «Hoy libres para dengue» pasa a otro renglón y la pantalla se sale 7 px. Fixed: ahí dice «Hoy para dengue», al lado de «camas libres»
   (`test_en_la_sala_el_panel_dice_el_periodo_y_un_boton_pasa_al_siguiente`, que falló en GitHub y no aquí, donde la letra es más angosta).
11. La misma cuenta dice dos cifras en la misma pantalla. Pasaba: los episodios de diarrea desde noviembre eran 232.904 en su tarjeta y 201.285 elegidos en «Personalizar», que no sumaba la semana en curso.
   Fixed: las dos salen de la misma medida (`la misma cuenta dice lo mismo en la tarjeta y elegida en Personalizar`).
12. La lista dice unas fechas y trae otras. Pasaba: «Suma lo del 1 nov al 19 dic» sobre departamentos que llegan al 12. Fixed: dice hasta cuándo se sabe por departamento y hasta cuándo llega el país
   (`ningún número del 30 de diciembre se contradice en ningún periodo…`).
13. Algo que no cambia con el periodo no dice de cuándo es. Pasaba con los conflictos sociales y el alza de precios, que son de noviembre. Fixed: llevan su mes (`un reporte mensual dice su mes…`).
14. Un texto que fue cierto deja de serlo. Pasaba: «desde el 24/12, no toda la temporada» en las cifras del COEN, que desde el 29 de diciembre cuentan desde el 1 de noviembre. Fixed: la nota ya no lleva fecha,
   porque la trae cada cifra (`lo que dice de más una nota: ninguna fija una fecha que la cifra ya trae`).
15. Una fuente deja de mandar su historia, sus departamentos o sus periodos, se atrasa o deja un hueco, y la pantalla se contradice. Fixed: se simulan esos siete cambios sobre el día entero, en una de cada cuatro filas,
   en la mitad, en tres de cada cuatro y en todas (`si una fuente cambia (…), los números siguen sin contradecirse`).
16. Un mapa de cantidades muestra dónde vive más gente. Las guías del ECDC y de los CDC piden tasas en un mapa por zonas, y aceptan cantidades cuando sirven para decidir a dónde llegar. Trade-off T803: abre por cantidad y
   por habitante queda a un toque.

## Lo que dicen las guías

- ECDC, [presentación de datos de vigilancia](https://ecdc.europa.eu/sites/portal/files/documents/Guidelines%20for%20presentation%20of%20surveillance%20data-final-with-cover-for-we....pdf): el mapa por zonas
  sirve más para tasas que para cantidades, con cuatro a ocho tonos, y todo título dice el periodo que cubre. CDC, [guía de mapas](https://www.cdc.gov/cove/data-visualization-types/general-map-guidance.html): de cuatro a
  cinco tonos, y lo que no se puede mostrar va en gris, explicado. Aquí: cuatro tonos, trama para el departamento sin número, y las fechas en la leyenda.
- OPS, [situación del dengue](https://www.paho.org/sites/default/files/2026/10/2026-cde-dengue-sitrep-americas-epi-week-39-oct.pdf): da la incidencia acumulada con las semanas que suma y avisa que lo publicado es
  preliminar. Aquí: el total desde noviembre dice «parcial» y su cambio usa solo semanas completas.

## Mutaciones

Cada una se hizo a mano en una copia, y se comprobó qué prueba falla.

| Mutación | Prueba que falla |
|---|---|
| El mapa de una enfermedad no mira el periodo | `el mapa de una enfermedad cuenta el periodo…` y tres más |
| La semana que falta cuenta como cero | `un departamento al que le falta una semana queda sin número…` |
| Los tonos no se multiplican | `por habitante, los tonos de varias semanas…` |
| El mapa lleva los lugares de hoy | `el mapa de los cortes de agua reparte los del periodo…` |
| Con cero en el periodo, la lista de hoy | `un departamento que tuvo cero…` |
| La lista de hoy no dice «hoy» | `sin el reparto del periodo…` |
| Lo del COEN no cambia en la pantalla | `lo del COEN cuenta las emergencias del periodo…` |
| Un documento viejo del COEN dice «hoy» | `si el documento todavía no trae los periodos del COEN…` |
| La lista trae todas las notas de medicinas | `las medicinas cuentan los lugares del periodo…` |
| La tarjeta no lleva «Hoy» | `un número que solo se sabe hoy lo dice…` |
| La leyenda no dice «hoy» | `debajo de los pines de un periodo…` |
| COEN por el día del reporte, o la semana con un día menos | `test_cada_periodo_cuenta_las_emergencias…`, `test_los_bordes_del_periodo_y_un_reporte_que_no_dice_que_dia_fue` |
| El robot reconoce el hospital con otra regla | `test_el_robot_y_la_pantalla_reconocen_el_establecimiento_con_la_misma_regla` |
| Cada nota de medicinas es un lugar | Ninguna al comienzo: por eso se agregó `test_dos_notas_del_mismo_hospital_son_un_lugar_y_sin_hospital_cada_una_es_el_suyo` |
| El mapa vivo no se vuelve a leer al cambiar de periodo | `el mapa vivo se vuelve a leer al cambiar de periodo…` |
| El robot no manda `deptos` | `test_por_departamento_cuenta_los_mismos_hechos…` |
| Un corte de luz cuenta en un solo departamento | `test_un_corte_de_luz_que_toca_dos_departamentos_cuenta_en_los_dos` |
| Sin la tabla de vías, se cae el total | `test_el_departamento_de_una_via_sale_de_la_otra_tabla…` |
| La diarrea elegida no suma la semana en curso | `la misma cuenta dice lo mismo…` |
| La nota lleva la fecha del país | `ningún número del 30 de diciembre se contradice…` y siete más |
| El reporte mensual no dice su mes | `un reporte mensual dice su mes…` |
| Los departamentos llevan siempre lo de noviembre | `ningún número del 30 de diciembre se contradice…` y siete más |
| «Última semana» son cinco | Ninguna de las nuevas al comienzo: se agregó la regla `un mes son cuatro semanas y una semana, siete días` |

Con el sitio de antes del cambio falla `test_el_mapa_y_su_lista_siguen_al_periodo_y_lo_que_no_cambia_dice_hoy`. La prueba del mapa del dengue abría «Desde el 1 nov» y esperaba los 6009 casos de una semana. Ahora los pide con «Hoy», y
`test_el_mapa_del_dengue_cuenta_el_periodo_elegido` pide 27.304, 15.155 y 6009.
