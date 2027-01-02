# «Ruta de los alimentos», ronda 7: cuánto tarda en volver cada cosa

La ronda 6 dejó dicho qué golpea El Niño y cuánto puede durar. Faltaba lo que sigue: cuándo se recupera cada cosa. «El Niño en 2027» tiene ahora una tercera parte, «Cuánto tarda en volver», con lo que tardó en otros El Niño. No dice cuánto
tardará en este.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Lo que ya falló: lo que pasó en 1998 se lee como lo que pasará en 2027. «Volvió en un año» tiene el mismo riesgo | `cuánto tarda en volver: lo que ya pasó, de lo que volvió primero a lo que no vuelve, y sin fecha para lo que viene` (`cadenas-documento.test.mjs`) |
| R1 | Hecho quiere decir: quien la mira sabe qué volvió pronto, qué tardó y qué no vuelve, y nadie sale con una fecha para esta vez | `test_cuanto_tarda_en_volver_cumple_la_vara_y_lleva_las_dos_pescas_seguidas_con_sus_anos` (`test_tablero_publico.py`) |
| R2 | Ocho renglones, cada uno con su fuente abierta y leída. Los que nadie volvió a medir dicen «a los dos años seguía así», y no que duran dos años | `cada vara mide sus meses con la misma regla, dice desde cuándo se cuentan y cómo terminó` (`tablero-cadenas-vuelta.test.mjs`) |
| R3 | ¿Algo nuestro acierta a un año? De lo que se miró, solo la aceituna: 21 % menos de error que sin mirar el invierno. Se escribió antes de saber, con otros cuatro que se abren en 2027 y 2028. Ninguno sale en la página | Sin prueba: [se sabrá en noviembre](../tablero/cadenas/pronosticos-2027.md) |
| R4 | Abajo, en «Decision red team» | La de cada punto |
| R5 | Una parte nueva con su regla (K28), que vence el 30 de abril. Si su texto cambia sin otra firma, una prueba falla | `test_la_firma_vale_solo_para_el_texto_que_se_firmo` (`test_cadenas_vuelta.py`) |
| R5, después | «El país crece» y «pierde 1,1 puntos» parecían contradecirse: ahora una frase junta las dos, y solo sale mientras el país crezca. Los empleos de la pesca llevan 2026 y 2027, y la mejora de la economía, su condición: «si el clima vuelve a lo normal» | `cadenas-documento.test.mjs` (K25) |
| R6 | GitHub corrió todo sobre la ronda 6: 11 187 pruebas bien y 3 mal, las tres por lo mismo. La prueba de los hilos necesita numpy, y el trabajo que corre todo no la instala. Ahora se salta ahí y corre donde está. De paso: cambiar solo un texto firmado no disparaba esas pruebas, y ahora sí | `test_hilos_de_calculo.py`, en `tablero-cadenas.yml` |
| R6, después | Cuando cambia el programa que lee un informe del INEI, el informe se vuelve a leer, y las frases de empleo y de calorías salen del último | `test_si_cambia_el_programa_se_vuelve_a_leer_el_mismo_informe` (`test_cadenas_refresca.py`) |
| R7 | Cuatro lectores simulados: ninguno la tomó como pronóstico («para esta vez, no lo dice») y los cuatro entienden que «seguía así» es que nadie miró después. Dos restaron y hallaron un error: los hogares inundados decían tres años, y de 2017 a 2019 van dos. El estudio contaba también el año de la inundación. Se corrigió y se firmó otra vez | `lo primero que se lee no deja creer que en un año vuelve todo…` (`tablero-cadenas-vuelta.test.mjs`) |
| R8 | Lo que no se ha probado: ninguna persona ha leído la vista, no se abrió en un iPhone, en Safari ni con un lector de pantalla de verdad, y el trabajo de cada tres horas no ha corrido en GitHub | Sin prueba: es el informe de la ronda |

## Decision red team

1. **«Volvió en un año» se lee como «en 2028 todo habrá vuelto».** `Fixed:` la frase grande lleva lo que más rápido volvió y lo que más tardó, y cada renglón, el año de su El Niño.
2. **La anchoveta sale dos veces, con un año y con cuatro.** `Accepted:` son dos El Niño distintos, y quedarse con uno sería escoger el resultado. Van juntas y con el mismo nombre. Los cuatro lectores lo entienden, pero leyeron dos veces.
3. **«Volvió» puede sonar a que volvió el trabajo o el ingreso.** `Fixed:` el grupo dice «en toneladas».
4. **Lo que volvió pudo volver por otra razón.** `Trade-off T1:` abajo.
5. **Ocho cosas no son el país.** `Gap:` no hay cifra publicada de cuánto tardaron en volver el empleo, las escuelas o los caminos. No se dice.

## Lo que se descartó

* **El PBI.** El estudio da el punto más bajo a los seis trimestres con un método, y casi nada con el otro.
* **La exportación de todo el agro como algo que volvió.** En 2025 subió 18 %, y aun así seguía debajo de su tendencia, con los números de la misma fuente.
* **«En el campo la pobreza no subió».** El INEI escribió que en 2017 sí subió, 0,6 puntos. Y en las ciudades también subió en 2022, sin El Niño.
* **«Ningún año sería tan malo como 1998».** Una de las cuentas para 2027 da 1,7, igual que 1998, y está en la misma pantalla.
* **«Nunca se pescó lo usual con dos temporadas cálidas seguidas».** Con otros cortes de lo que es cálido, a veces sí. Queda lo medido: de 15 a 61 de cada 100 toneladas.

## Lo que se paga

* **T1.** Cada renglón dice cuándo volvió, no por qué. Una vuelta rápida puede deberse a una cuota, a un precio o a más siembra.
* La fecha es la del año entero: si algo volvió a los siete meses, aquí dice un año.
* La frase de las calorías usa ahora dos listas del INEI. Si la de precios no se puede leer, queda como estaba hasta que vence, el 31 de marzo.
* La cosecha de papa de 1998 tiene una duda: la cifra de La Libertad se duplicó ese año. Si es un error, el 45 % más de enero a abril sería 26 %.
