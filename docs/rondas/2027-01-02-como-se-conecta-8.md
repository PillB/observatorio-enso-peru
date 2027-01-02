# «Ruta de los alimentos», ronda 8: esconder 2023 y preguntarle a la cadena

La página estaba lista y con el sí para publicarse. Antes de salir, se escondió 2023 de la cadena del clima a la cosecha y se le pidió que lo dijera. Acertó lo que rendiría la hectárea y no los kilos, ni los meses, ni el peor caso. Se detuvo
la publicación y salió de la pantalla todo lo que se apoyaba en eso.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Lo que ya falló: una prueba en verde no dice si una frase acierta. Las 11 mil pruebas pasaban con «dejarían de mandar menos de 1 de cada 100 kg», que en abril de 2023 habría dicho lo mismo, y faltaron 5 | Sin prueba: es lo que se aprendió |
| R1 | Hecho quiere decir: en la página no queda una cifra que se apoye en algo que 2023 desmiente | `test_ni_kilos_que_faltarian_ni_perdidas_por_mes_vuelven_al_calendario` (`test_cadenas_calendario.py`), `test_todos_van_por_mes_y_ninguno_dice_cuanto_se_perderia` (`test_cadenas_casos.py`), `de una cosecha, cada fila dice cuánto más o menos calor…` (`tablero-cadenas-chacra.test.mjs`) |
| R2 | Las reglas de qué es fallar se escribieron, las leyó Métodos y se subieron antes de abrir una sola cosecha. Las predicciones van con su huella | Sin prueba: [la pregunta, lo sellado y el resultado](../tablero/cadenas/cultivos-2023.md) |
| R3 | ¿Aprender de otra manera ayuda cuando algo se quiebra, como en la pandemia? Olvidar lo viejo, corregir con los últimos errores o sacar 2020: nada mejoró, tampoco con ocho años de toneladas. Solo cambia una cosa: después de un salto de días, el rango de 80 acertaba 61 de cada 100. Ese alimento calla | `test_con_un_salto_calla_con_su_motivo_y_sin_la_firma_y_con_uno_usual_no_cambia_nada` (`test_cadenas_pronostico_salto.py`), `test_lo_que_calla_por_un_salto_tampoco_cuenta_ni_para_la_firmada_ni_para_la_simple` (`test_cadenas_firma_viva.py`) |
| R3 | Donde el SIEA repite el precio semana tras semana, «sin cambio» acierta porque nadie midió. Si la mitad o más de las ciudades de un departamento lo repite, calla y dice por qué | `test_con_la_mitad_justa_calla_y_solo_nombra_a_la_que_repite` (`test_cadenas_pronostico_canasta_quieto.py`) |
| R4 | Abajo, en «Decision red team» | La de cada punto |
| R5 | «Comer lo básico» habla de los mercados de cada departamento y no de lo que pagan sus familias: cuando un departamento se aparta, sus mercados cambian unas tres veces lo que mide el INEI en la ciudad | `lo que ya pasó es de los mercados, y nada dice que sea lo que pagan o sienten las familias` (`tablero-cadenas-basico.test.mjs`) |
| R5 | En el bloqueo de 2022-23, el precio oficial de Cusco repetía el de diciembre. La frase decía que ahí no subió, y las familias sí pagaron más | `test_no_se_dice_que_las_familias_pagaron_mas_si_la_encuesta_no_lo_muestra`, `test_lo_que_se_publica_son_las_nueve_que_sirven_la_que_repetia_y_la_que_callo` (`test_cadenas_efectos_bloqueos.py`) |
| R5 | La pesca decía −0,1 puntos del país, y nadie lo leía como algo serio. Con «−36 % y −26 %», tres de tres leyeron dos caídas seguidas. Ahora parte de 100: lo que se pescaba el año antes de cada El Niño | `la pesca contra el año antes de cada El Niño: en la caja, en corto; al abrirla y para quien escucha, qué cuenta` (`tablero-cadenas-arrastre.test.mjs`) |
| R5 | La aceituna entra en «¿Qué pasó en otros años?»: cada cosecha con el mar de su invierno, sin renglón para la que viene | `la aceituna: cada cosecha con el mar del invierno de antes y cuánto fue de lo usual, sin renglón para la que viene, y se va el día que vence` (`tablero-cadenas-dura.test.mjs`) |
| R5 | El limón: con 2023 escondido, la raya de la lluvia dijo 38 % menos y fue 14. La frase cuenta los seis años y no espera nada para 2027 | `test_2023_se_compara_con_lo_que_se_sabia_en_2023`, `test_lo_usual_son_los_tres_secos_de_antes_y_nada_de_lo_que_vino_despues` (`test_cadenas_limon.py`) |
| R5 | La papa sembrada con menos lluvia: al lado del 4 % de siempre va la campaña más seca, en que bajó 7 % y se esperaba 2 | `test_de_la_campana_mas_seca_se_dice_lo_que_se_esperaba_sin_haberla_visto` (`test_cadenas_efectos_siembra.py`) |
| R6 | ¿Cuánto pierde el país con El Niño? Con los datos de cada mes desde 1994 no se ve, y casi no se vería aunque la pérdida fuera la que dice el Banco Central. Queda en los documentos y no en la pantalla | `test_cadenas_macro.py` |
| R6 | GitHub corrió todo sobre la versión anterior: una prueba mal, la de «Tormentas». El aviso para quien no ve la pantalla se borraba si la sesión contestaba después. #638 lo arregló para quien no entró; aquí, para quien sí | `test_lo_anunciado_sigue_ahi_cuando_lo_interno_llega_despues` (`test_tormentas_pagina.py`) |
| R6 | Juntas las partes, la ronda de verdad dejó la página sin el calendario entero: el limón ya no trae el año, y el programa lo buscaba. Cada parte pasaba sola. Solo se vio al correr la ronda con las fuentes de hoy | `test_el_limon_que_solo_trae_aquellas_cosechas_sale_al_lado_de_la_tabla_aunque_los_demas_callen` (`test_cadenas_documento.py`) |
| R7 | «El Niño en 2027» tranquilizaba: el titular no decía que de lo que se cosecha este año casi todo está por saberse. Lo dice mientras dos de cada tres casillas no tengan respuesta. Lo que no se sabe va a rayas, y sin calor de más, en gris y no en verde | `test_el_nino_en_2027_se_abre_con_lo_que_se_espera_y_otro_camino_no_lo_quita` (`test_tablero_publico.py`), `tablero-cadenas-dura.test.mjs` |
| R7 | Nueve lectores simulados, antes del corte: entienden la aceituna y los botones del teléfono. Tres de tres leyeron mal la pesca, y «en cuatro semanas» se tomaba como de hace un mes a hoy: las dos frases cambiaron | Sin prueba: son lectores simulados, y cada frase nueva lleva la suya arriba |
| R8 | Lo que no se ha probado: ninguna persona ha leído la vista, no se abrió en un iPhone, en Safari ni con un lector de pantalla de verdad, y el trabajo de cada tres horas no ha corrido en GitHub | Sin prueba: es el informe de la ronda |

## Decision red team

1. **Detener algo que ya tenía el sí.** `Trade-off T1:` sale un día tarde. Publicarlo y corregirlo el domingo dejaba dos días a la vista una cifra que tranquiliza y que 2023 desmiente.
2. **Un solo año no prueba nada, y se quita por un solo año.** `Accepted:` esconder 2023 solo podía hacer caer la cadena. Lo que pasó no gana una prueba: la misma cuenta también le gana a «un año usual» en 3 de los 6 años sin esas noches.
3. **Quitar los kilos deja la pregunta sin cifra.** `Trade-off T2:` la única cifra de kilos para 2027 se va. Un rango más ancho habría acertado, y también acierta en años sin calor: no diría nada.
4. **Después de un salto, callar es lo que menos ayuda a quien compra.** `Trade-off T3:` pasa en unos 9 de cada 100 casos de 2020 a 2023, y en 9 de 25 desde el 7 de diciembre. Un rango que dice 80 y acierta 61 ayuda menos.
5. **«No se ve» se lee como «no hace daño».** `Fixed:` la frase de la economía lleva siempre con qué fuerza se habría visto, y no sale en la pantalla.

## Lo que se descartó

* **Que un alimento 10 % más caro que los demás baje 2 % los kilos que se compran.** Queda al borde de lo que se pidió, y otro año de encuesta lo confirmaría solo de 10 a 16 veces de cada 100. No sale en la pantalla.
* **Los modelos que vienen ya entrenados.** Se abrió su examen, con los lunes de enero de 2024 a noviembre de 2026. En las toneladas pasa: 10,4 % menos de error que la regla simple (5,4 a 15,3). En el precio mayorista no: 5,0 %, y el rango baja hasta 2. Las toneladas esperan a tener su trabajo de cada lunes, y desde julio no se ve que ganen.
* **Un rango que se ensancha con el salto.** Pasó su examen (85 de cada 100). No entra con esta ronda: se firmó de madrugada y nadie lo ha leído en el programa. Mientras tanto, silencio.

## Lo que se paga

* **T1.** Sale un día tarde.
* **T2.** La página dice de dónde vendría la comida con más calor del que le conviene, y no cuánto faltaría. También se van «Próximos meses», lo que mandaron los valles la temporada pasada y desde qué mes 1983 se apartó de 1998: vivían en el mismo bloque y ningún alimento tiene esa firma.
* **Un documento de antes se acepta, y sus pérdidas no se leen.** La frase nueva de 2023 sale desde la primera ronda que corra con este programa.
* **T3.** El lunes, el limón no lleva rango al por mayor: saltó de S/ 2,01 a 5,54 el 30 de diciembre. Lleva lo que ya pasó.

## Cómo se probó todo junto

Fuera de GitHub, con todo unido y el documento de esa madrugada: 3 270 pruebas de la página, 2 783 de los programas de la ruta y de sus pronósticos, 58 de las páginas públicas y 52 de «Tormentas», todas bien. A la vista, las seis
pantallas en una computadora de 1366 puntos y en un teléfono de 390: nada se sale ni queda vacío.
