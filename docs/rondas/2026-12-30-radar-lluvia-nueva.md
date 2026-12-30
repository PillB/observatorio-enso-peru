# 2026-12-30 · Anunciar la lluvia nueva en Piura

El primer día del radar mostró su punto débil: de 555 veces que llegó lluvia a un lugar seco, moverla había anunciado 71. El propietario eligió dos semanas más mientras se trabaja en eso.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Mover la lluvia no puede anunciar la que todavía no existe. En el radar no hay nada que mirar antes: el satélite ve crecer la nube antes de que llueva, y su pronóstico ya se publica con un porcentaje comprobado | Sin prueba: razonamiento |
| R1 | Primero, si el pronóstico por satélite avisa lo que el radar no, contado con el propio satélite, en cinco días que el modelo no había visto (25 al 29 de diciembre) y en los 71 lugares que alcanza el radar de Piura. Abajo | Sin prueba: medición |
| R2 | Contarlo solo con el satélite le da ventaja al satélite. Lo que decide es la cuenta contra el radar, que es otro instrumento, con la regla de abajo escrita antes de correrla | Abajo |
| R3 | Otras rutas: ajustar un porcentaje propio con el radar, que con pocos días de lluvia aprendería esos días, y un modelo de imágenes entrenado, que necesita años de radar que no hay. Quedan fuera por ahora | Sin prueba: razonamiento |
| R4 | Cada pronóstico se compara con el que ya había salido a esa hora: el del satélite tarda 10 minutos más. Los días que el modelo ya vio se rechazan, y los lugares sin dato no cuentan como «no llueve» | `test_solo_se_usa_el_pronostico_que_ya_habia_salido`, `test_un_dia_que_el_modelo_ya_vio_no_se_usa`, `test_ni_lo_que_llega_enseguida_ni_los_lugares_sin_dato_entran` |
| R4, en la Mac | La primera versión decidía qué es cerro con los días de antes, y la Mac guarda imágenes desde el 25 de diciembre: no hay días de antes. Se decide para cada día con los demás. Un cerro está todos los días; una lluvia larga de uno solo no se borra a sí misma | `test_una_lluvia_de_un_dia_entero_no_pasa_por_cerro_ese_dia_y_un_cerro_si`, `test_la_cuenta_con_imagenes_de_un_solo_dia_se_niega` |
| R5 y R6 | `radar_nueva.py`, en dos partes: el pronóstico por satélite se rehace en cualquier computadora y pesa 11 KB; la cuenta corre donde están las imágenes del SENAMHI, que no salen de ahí | `test_radar_nueva.py` |
| R7 | Una tormenta inventada que nace donde no llovía: moverla no avisa ninguna llegada, y un pronóstico que la anuncia acierta solo si después llueve. Con quince cambios a propósito en el código falla al menos una prueba, y sin cambiar nada pasan todas. Dos pasaban al principio y se corrigieron las pruebas. El porcentaje con los dos se probó aparte con otros quince: cuatro pasaban (entre ellos, contar como día con lluvia uno seco, que habría completado los ocho días de la regla antes de tiempo) y ahora también hacen fallar una prueba | `test_la_lluvia_que_todavia_no_existe_la_avisa_el_satelite_y_no_moverla`, `test_un_satelite_que_dice_que_si_en_todas_partes_no_acierta_mas_seguido` |
| R8 | La cuenta contra el radar, en la Mac del propietario: 215 segundos. Con 6 días de lluvia, dos menos de los que pide la regla. El corte de 30 % avisa mucho más que mover la lluvia, y se equivoca demasiado: no se agrega así. Abajo | Sin prueba: medición |
| R5, otra vez | El satélite solo exagera contra el radar, y el radar solo no ve lo que nace. Un porcentaje que mire los dos y aprenda cuánto creerle a cada uno, examinado siempre con días que no usó | `test_el_porcentaje_con_los_dos_aprende_de_cual_fiarse`, `test_un_satelite_que_exagera_tres_veces_queda_corregido` |
| R7, en GitHub | Falló 1 de 2 534 pruebas, una del barrido del sitio, que este cambio no toca. El barrido seguía un enlace a otra página y se iba a los 0,65 s: con el equipo cargado la dejaba a medio cargar y no veía lo que fallaba ahí. Ahora espera a que termine, 15 s como mucho. Con el Tablero tardando dos segundos, falla siempre sin el arreglo y pasa con él | `test_the_sweep_waits_for_a_slow_page_before_leaving_it` |

## Contado con el satélite, cinco días nuevos (R1)

Lluvia fuerte (5 mm/h o más) que llega a un lugar seco entre 30 minutos y 2 horas y cuarto después: 594 veces en 7 344 lugares y horas.

| Forma de avisar | Avisos | Acierta | De las llegadas, avisó |
|---|---|---|---|
| Mover la lluvia | 230 | 44 % | 17 % |
| Satélite, con la misma cantidad de avisos | 230 | 67 % | 26 % |
| Satélite, 30 % o más | 592 | 48 % | 48 % |
| Satélite, 20 % o más | 965 | 39 % | 64 % |

Con toda la lluvia (1 mm/h o más), que no es lo que el modelo aprendió a anunciar, la ventaja es menor: con 297 avisos cada uno, 22 % contra 17 %.

## La regla, escrita antes de contar contra el radar (R2)

Se cuenta la lluvia fuerte en Piura con 8 días de lluvia o más. El pronóstico por satélite se agrega a la sección del radar, dicho como lo que es, si:

1. con el corte de 30 %, avisa más llegadas que mover la lluvia, y con 9 de cada 10 sorteos de días también;
2. de lo que avisa con ese corte, llueve al menos en 1 de cada 3.

Si falla la primera, no hay forma mejor de avisar lluvia nueva y la página lo sigue diciendo. Si falla solo la segunda, se busca otro corte con otros días, no con los mismos.

## Contado con el radar, los mismos cinco días (R8)

| Lluvia que llega a un lugar seco | Forma de avisar | Avisos | Acierta | De las llegadas, avisó |
|---|---|---|---|---|
| Fuerte, 5 mm/h o más: 823 llegadas | Mover la lluvia | 114 | 50 % | 7 % |
| | Satélite, 30 % o más | 1 060 | 23 % | 30 % |
| | Satélite, 50 % o más | 634 | 27 % | 21 % |
| Toda, 1 mm/h o más: 1 337 llegadas | Mover la lluvia | 215 | 75 % | 12 % |
| | Satélite, 30 % o más | 489 | 48 % | 18 % |
| | Cualquiera de los dos | 633 | 53 % | 25 % |

- **La primera condición se cumple y la segunda no.** El satélite avisó más llegadas fuertes que mover la lluvia en cada uno de los 6 días. De lo que avisó llovió en 1 de cada 4, y hacía falta 1 de cada 3.
- **Su porcentaje no vale para el radar tal como sale.** Cuando decía 90 % o más, el radar vio lluvia fuerte en 37 de cada 100. Contado con el mismo satélite parecía mucho mejor: por eso la cuenta que
  decide es esta.
- Con las dos cosas todavía quedan sin aviso 3 de cada 4 llegadas. La página lo tiene que seguir diciendo.
- Los días 26 y 27 tienen pocas imágenes, y una misma tormenta entra en muchas filas. Es una medición para saber por dónde seguir.

## Lo que sigue: un porcentaje con los dos

Escrito antes de correrlo contra el radar. `radar_nueva.py cuenta` ya lo calcula. Sale en la página, como «probabilidad de que llegue lluvia en las próximas 2 horas» y por intensidad, si con 8 días de lluvia o más:

1. se equivoca menos que decir siempre el promedio, y también menos que mirar el radar solo, con todo el intervalo del 90 % encima de cero;
2. cuando dice 50 % o más, lo que pasa no se aparta más de 10 puntos de lo que dijo.

Si no, se dice que no alcanzó y sigue la cuenta hasta el 13 de enero.

Ninguna compensación nueva.
