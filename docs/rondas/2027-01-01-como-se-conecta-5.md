# «Ruta de los alimentos», ronda 5: todo en una pantalla, y que dure

La página abre ahora con «Todo el camino»: cinco alimentos, de la chacra al puesto, en una sola vista. Dice dónde está el problema hoy y de qué alimento, y cada tramo abre su detalle. También son nuevas «En lugar
de la papa» y cuánta papa faltaría en Lima de setiembre a diciembre: con noches como las de 1983, de 2 a 7 de cada 100 kilos; con las de 1998, menos de 1.

Y una herramienta adelanta el calendario: corre la ronda de verdad en fechas que no han llegado, para encontrar hoy lo que se detendría en agosto.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Lo que ya falló: una cifra cierta que se lee mal. «72 % viene de provincias con calor de más» se leyó como tomate malogrado; «las que rendirían menos, juntas: 23 a 41 kg», como lo que faltará en Lima. Desde aquí, cada cifra de la primera vista dice de qué habla sin abrir nada | `tablero-cadenas-todo.test.mjs` |
| R1 | Hecho quiere decir: en una laptop entra sin bajar, el titular sale de la cuenta y no de una persona, y quien la mira por primera vez nombra la papa y la vía de la cebolla | `test_todo_el_camino_abre_la_ruta`, `test_cada_estacion_de_todo_el_camino_lleva_a_su_detalle` |
| R2 | El calor nombraba lugares que casi no mandan a Lima (Chiclayo, 1 de cada 200 kilos de tomate). Nombrar al que más manda lo arreglaba a medias: quedaban los grados, que no dicen cuánto importa. Ahora va qué parte de lo que llega sale de donde hace calor de más, con la misma medida que la vía cerrada | `tablero-cadenas-todo.test.mjs` |
| R3 | Una sola parte rota no se lleva la página: sale sola, su renglón dice por qué, y vuelve cuando se arregla. Lo mismo si una provincia calla | `test_una_parte_que_la_revision_rechaza_sale_sola_y_vuelve_cuando_se_arregla`, `test_un_lugar_que_calla_sale_de_la_lista_y_los_demas_siguen_al_dia` |
| R4 | El calendario adelantado hasta febrero de 2028. Encontró que una provincia sin temperatura detenía todo y que en agosto la lista del calor se quedaba sin el verano de 1997. Corregido, todas las fechas salen al día | `test_la_ronda_de_verdad_sigue_al_dia_en_cada_fecha`, `test_un_programa_que_se_detiene_en_un_mes_nuevo_se_ve_con_su_fecha_y_su_nombre` |
| R5 | Lo que va en lugar de la papa se dice con las dos mitades o no se dice: más barato, y no alcanza. Lo básico por departamento entra con su propio sello de los lunes, y calla si su rango pasa de 40 puntos | `test_nunca_que_es_mas_barato_sin_decir_que_no_alcanza`, `cadenas-documento.test.mjs` (K16 y K17) |
| R6 | La serie completa en GitHub: 10 187 pruebas bien y 5 mal sin navegador; 2 915 bien y 2 mal con navegador. Eran tres causas nuestras, ya corregidas. La última, que una entrada más en el menú público hizo el mapa del tablero 16 píxeles más alto que una laptop, solo se veía con la letra de GitHub: la prueba ahora mide también con esa | `test_accesible_y_sin_desbordar` |
| R6, después | El calendario adelantado al lunes 4 de enero encontró lo que habría fallado ese día: «Comer lo básico» pide años de precios de cada departamento, y la rama que ya existía solo tenía cinco semanas. Ahora, cuando se empieza a guardar algo más, la fuente se lee entera una vez: unos ocho minutos, y luego otra vez solo lo último | `test_con_la_misma_huella_se_pide_solo_lo_ultimo`, `test_el_ensayo_de_un_lunes_sella_con_la_hora_de_ese_lunes` |
| R6, después | La ruta se abre desde cada alimento de «Alimentos» y el menú principal queda como estaba. Lo decidió P | `cadenas-entrada.test.mjs`, `tablero-publico.test.mjs` |
| R6, después | Las pruebas de navegador de esta pantalla ponían una fecha fija al documento de cada ronda: cuando el canal venció un día antes de esa fecha, la revisión rechazó el documento y falló la vista del viaje. Ahora usan la hora del propio documento | `test_la_vista_del_viaje_cumple_la_misma_vara` |
| R6, después | Con la historia entera, el ensayo del lunes sella los dos pronósticos en quince minutos: 50 respuestas de precios y 18 departamentos, de los que 16 se publican; Ayacucho y Huancavelica callan porque cambian demasiado. Leer la historia toma ocho minutos más y la tarea tenía 30: ahora tiene 45. El ensayo también decía que el canal fallaría, y era cosa suya: no miraba la historia que viene con el código | `test_el_canal_sigue_dia_a_dia_aunque_la_rama_no_lo_traiga` |
| R7 | Dos grupos más de lectores simulados. Los cuatro salen con la papa a 4,3 veces y la vía de la cebolla, y ninguno da una causa que la pantalla no diga | Sin prueba: es lectura, y quedó en las notas de quien prueba |
| R8 | Lo que no se ha probado: ninguna persona ha leído estas vistas, no se abrió en un iPhone ni con un lector de pantalla de verdad, y el trabajo de cada tres horas no ha corrido en GitHub | Sin prueba: es el informe de la ronda |

## Lo que se descartó

* **Decir a qué año se parecerá este.** Con las dos historias, 1983 y 1998, iban iguales hasta marzo y se separaron en abril. Van una al lado de la otra, del mismo tamaño y ninguna marcada.
* **Recomendar un mes de siembra.** Con noches como las de 1983, sembrar en julio pierde menos que en mayo; con las de 2026, las dos habrían perdido lo mismo. Se dicen juntas o no se dicen.
* **Cuántas hectáreas se perdieron con estas lluvias.** Los reportes de emergencia suman 643 y el ministro dijo 30 000: no es una cifra.
* **Que el precio del operador del mercado avisa un día antes que el del ministerio.** Con el limón pasó el 29 de diciembre; en 2024, no. Su sistema pisa lo anterior, así que desde hoy se anota cada día: con sesenta
  días de mercado se sabrá.
* **Que un corte de vías baje lo que llega a Lima.** Con los cortes que causa la naturaleza no se ve. Lo de los paros va aparte, con sus dos mitades: el corte de pocos días no se ve en el precio; el bloqueo de semanas
  de 2022 y 2023, sí (35 % más en Puerto Maldonado). Solo sale si el corte de hoy es por una protesta.
* **Un rango de más de 40 puntos.** Es cierto y no sirve para decidir: ese departamento calla, y dice por qué.

## Lo que se paga

* La primera pantalla pone los tramos uno al lado del otro y no dice que uno cause el siguiente. Quien busca una sola causa no la encuentra, porque no se sabe.
* De la cebolla, de 87 de cada 100 kilos no hay dato de calor: salen de provincias que juntan valle y sierra, y el promedio de las dos no es el de ninguna. Se dice en el cuadro.
* Cuánta papa faltaría en Lima cuenta solo las noches. La lluvia, las plagas y la menor siembra no están, y pueden quitar más.
* Un pronóstico que se revisa solo cada lunes se apaga a veces sin haberse dañado: en uno de cada cuatro periodos de dos años, un buen pronóstico de lo básico calla unas semanas.
* El calendario adelantado repite el año anterior: encuentra un programa que se detiene, no un año distinto de todos.
