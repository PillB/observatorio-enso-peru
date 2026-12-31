# Números que decían otra cosa que su dato

30 de diciembre de 2026. El dueño pidió comprobar que cada mapa, gráfico y tarjeta muestre los números de sus datos. Se guardó lo que dibujaba un navegador a
las 16:30 en unas 300 pantallas y ventanas, y se volvió a calcular cada número con programas aparte: unos 9 000, y otra revisión repitió 2 400 sin ver las
conclusiones de la primera. Casi todos eran el del dato. Lo que fallaba no era la cuenta, sino lo que el texto daba a entender. Lo que tocaba un peligro en
una página pública va en `2026-12-30-peligro-que-no-se-ve.md`.

| Pantalla | Qué daba a entender | Qué dice el dato | Causa |
|---|---|---|---|
| Lo que viene, mapa de ríos | «Sin dato» en departamentos leídos sin crecida | Sin crecida prevista | El modelo empieza siempre el día anterior, y a las 36 horas se daba por viejo: cada mediodía |
| Lo que viene, por departamento | Piura, «ríos en rojo hoy» y «709 de 709 centros de salud» | Hoy, 310. Los 709 son del 3 de enero y los 1196 km, del 4 | El mayor de todos los días, sin decir de cuál |
| Lo que viene, centros y vías junto a ríos en rojo | «el sáb 2, el peor día»: 1659 y 2305 km | El lunes 4: 2414 y 3926 km | «El peor» era el peor de cuatro días de seis |
| Lo que viene, lluvia | «Días 8 a 14» junto a «mié 6» | Del 7 al 13 de enero | Contaba días desde hoy y se leía como fecha |
| Lo que viene, tormentas | «919 distritos, ahora» | 672 ahora; 919 sumando hasta las 22:30 | La cuenta era de todas las ventanas y la hora, de la primera |
| Lo que viene, quebradas | 1073 distritos, y 665 en «Cómo amaneció» | 1073 con los amarillos; 141 en rojo | No decía que sumaba los amarillos |
| Lo que viene, explicación del color | En ríos, «una de cada diez cuencas» | Basta un centro de salud o un tramo de vía | Se explicaba la regla de los deslizamientos para los dos |
| Cómo amaneció, camas libres | «Bajó 688: empeoró» | De 28,1 % a 27,3 %: informaron 51 hospitales menos | Comparaba la cuenta y no la parte |
| Cómo amaneció, cortes de agua | «Subió 12 frente a ayer: empeoró» | Ayer a esa hora había unos 25 | Los de las 16:08 contra los de las 06:18 |
| Cómo amaneció, respiratorias | Huánuco «100», pintado de 80 a 100 | 99,6 | Se redondeaba hacia arriba |
| Cómo amaneció, tabla de lugares | Lima, sistema sanitario: «2 notas» | 80 % de camas ocupadas | Una nota llevaba un tramo fijo, más alto que las camas |
| Cómo amaneció, agua y luz | «Cusco: sin aviso, 1 corte», y en la leyenda «Sin reporte» | Un corte sin alerta | Un solo texto para dos cosas |
| Cómo amaneció, lluvia | Callao e Ica «sin aviso», y el Boletín en amarillo | Son dos productos del SENAMHI | No decía cuál lee |
| Mapa de quebradas | Un distrito sin nombre legible, en calma | No se sabe cuál es | El total no se comparaba con la lista |
| Detalle e Indicadores | «los otros 327 lugares» | 327 datos de 104 lugares | Contaba filas |
| Vías | La Brea (km 1082) y Olmos (km 103), «con demora» | Un solo carril, y paso por turnos | Dos formas de escribirlo que el lector no conocía |
| Vías | Chala, «Panamericana Norte» | Panamericana Sur | El MTC escribió PE-1N en Arequipa |
| Protestas | 183 conflictos, y los departamentos suman 169 | 14 abarcan varias regiones o todo el país | No se decía |
| Sitio, IMARPE | Chicama «sobre los 30 m»; Paita, «estación fija» | De 30 a 100 m; medido lejos de la costa | Tomaba la capa del otro lugar y el instrumento de la frase anterior |
| Sitio, mapa del Pacífico | El color de Niño 3.4 no estaba en la leyenda | El de su valor | Iba al 55 % sobre otras dos cajas |

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | Se leyó lo que tocan las PR abiertas. Las medicinas y el periodo del mapa son de la #508, y las camas en porcentaje, de la #518: aquí no se repiten | Sin prueba: es lectura |
| R1 | Que cada cifra diga de qué día, de qué hora y de qué es, y que dos vistas de lo mismo no se contradigan | Las trece de `tablero-numeros-iguales.test.mjs` |
| R2 | Se releyó la respuesta de cada institución guardada ese día. Con menos hospitales informando, lo que se compara es la parte ocupada, que es como la publica el MINSA | «las camas libres se comparan por su parte del total: con menos hospitales informando, la cuenta baja sola» |
| R3 | Para «el peor día»: contar los seis días (el número dejaría de ser de los mismos cuatro que sus vecinos), quitar la frase (nadie sabría que sube) o decir cuándo y cuánto sube. Se eligió lo último | ««el peor día» es el peor de todos los que trae el modelo; si es más lejos, se dice cuál y cuánto» |
| R4 | Abajo | Las pruebas que se nombran |
| R5 | Cada causa en el lugar de donde sale el texto. No cambia ningún dato publicado, salvo el nivel de dos vías, el nombre de una y dos celdas del IMARPE | `test_un_carril_o_por_turnos_es_paso_limitado_y_no_solo_demora`, `test_chala_no_queda_en_la_panamericana_norte` |
| R6 | Las pruebas nuevas fallan con el código anterior, y lo esperado se escribió a mano. Se dibujaron 192 mapas con los datos del día antes y después: solo cambian los textos y, en Huánuco, los distritos que no se sabe | «si el total de quebradas pasa de los distritos que llegaron con nombre, los demás van como «sin dato» y no en calma» |
| R7 | Deriva: los 44 boletines archivados del IMARPE dan lo mismo que antes, y de las 134 vías restringidas de ese día solo cambian las dos | `test_each_site_keeps_its_own_layer_and_instrument` |
| R8 | Este documento. Volver atrás: revertir el commit | `test_cada_ronda_de_docs_rondas_dice_con_que_se_probo` |

## Decision red team

1. La guarda de los distritos sin nombre no veía el caso que la motivó: contaba también los distritos nuevos, que no están en el total. Fixed: con uno de esos en la prueba.
2. El modelo de deslizamientos empieza hoy y no ayer: con 48 horas pasaba por fresco uno viejo. Fixed: solo el de ríos («la corrida que el SENAMHI empieza ayer, como siempre, no es vieja a la tarde; la de anteayer sí»).
3. Con la corrida de ayer, la semana nombraba un día sin dato. Fixed: las fechas salen de lo que llegó («los días 8 a 14 del pronóstico van con su fecha, que no es del 8 al 14 de enero»).
4. «El personal labora por turnos» no es paso por turnos. Fixed: `test_un_carril_o_por_turnos_es_paso_limitado_y_no_solo_demora`.
5. Una capa dicha para los dos lugares se perdía. Fixed: `test_a_shared_layer_reaches_both_sites_and_the_other_ones_does_not`.
6. Sin el total de camas de hace una semana no hay parte. Accepted: ese día se compara la cuenta, como antes.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T833 | 2026-12-30 | Los cortes de agua a otra hora del día llevan flecha y no «empeoró» | En la tarde no hay veredicto | Los cortes tienen un ciclo diario; el robot solo guarda el corte de la mañana | Cuando se guarde el de cada hora |
| T834 | 2026-12-30 | El aviso de lluvia de 24 horas se nombra, y no entra en el mapa | Callao e Ica siguen «sin aviso» en esa capa, con la nota al pie | Son dos productos con otro plazo: mezclarlos cambia el nivel de todo el Tablero | Si el dueño quiere uno solo |
| T835 | 2026-12-30 | Con un distrito sin nombre legible, los demás de su departamento sin aviso van con la trama | Se ve menos verde del que hay | No se sabe cuál es, y el verde se lee como calma | Al entrar la lectura nueva de nombres |
| T836 | 2026-12-30 | La PE-1N en Ica, Arequipa, Moquegua o Tacna se nombra Panamericana Sur | Se corrige al MTC sin que lo diga | La 1N no pasa por ahí | Si el MTC cambia la numeración |

## Sin comprobar

- El Tablero con cuenta no se abrió: se dibujó con su código y los datos del día. Los datos internos no se vieron.
- Los modelos del ECMWF y del SENAMHI, el informe de la Defensoría y dos resoluciones se compararon con lo que leyó el robot, no con su original.
- SEDAPAL da 18 697 conexiones en un corte de Comas y en otro de Lima: puede ser el mismo número dos veces, y no hay cómo saberlo.
