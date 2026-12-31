# 2026-12-31 · Cuántos casos de dengue habría en el próximo mes, con un rango probado

**Pedido.** Una proyección de los casos del país para el próximo mes y el siguiente, a partir del crecimiento de noviembre y diciembre, con su rango. Comparar las ventanas de
crecimiento con lo que ya pasó, elegir por esa comparación, y decir si los datos no alcanzan para dos meses.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | El modelo por distrito ya pronostica las semanas 2 a 5 después de la última cerrada, y el registro ya sella y comprueba cada lista. Se reusan los dos. La historia por semana desde 2000 sale de OpenDengue, y 2026 de la sala del CDC | `test_de_opendengue_se_suman_los_distritos_y_no_la_fila_del_pais`, `test_una_historia_con_huecos_o_corrida_no_se_acepta` |
| R1 | Meta: un número con un rango que acierte 7 de cada 10 veces o más y que gane a «sigue igual» por 10 % o más. Si no, no se publica | `test_cada_regla_para_publicar_basta_para_frenar` |
| R2 | El primer rango salía de la curva de una sola temporada y era angosto en las demás. Pasó a salir del tamaño de los errores de temporadas ya terminadas, con cada una pesando igual | `test_el_rango_se_calcula_con_temporadas_que_ya_terminaron`, `test_cada_temporada_pesa_igual` |
| R3 | Ocho reglas en 331 fechas de 10 temporadas. Prolongar el ritmo de 8 semanas falla 21 % más que suponer que nada cambia; la elegida falla 17 % menos | `test_lo_guardado_es_lo_que_da_la_prueba` |
| R4 | Equipo rojo: mirar el futuro, elegir la regla con las notas a la vista, el azar del atraso simulado, una temporada que manda sobre las demás | `test_la_epoca_no_mira_hacia_adelante`, `test_se_publica_un_mes_y_no_dos_con_cualquier_atraso`, `test_la_epoca_es_la_mediana_y_no_deja_que_un_anio_mande` |
| R5 | La corrida diaria la publica en `pais.proyeccion`, la sella y la comprueba dos semanas después de que termina su periodo | `test_la_corrida_la_publica_la_sella_igual_y_lleva_sus_avisos`, `test_la_proyeccion_se_sella_y_se_comprueba` |
| R6 | La fuente cambia: falta una semana cerrada, sale en cero, hay pocos casos, enero sin la semana 52. `tools.deriva_dengue` ya mira `pais`: ningún cambio de la sala mueve la proyección sin un aviso | `test_sin_con_que_no_hay_proyeccion_y_dice_por_que`, `test_en_enero_la_semana_52_sin_leer_no_quita_la_proyeccion` |
| R7 | El validador del contrato rechaza una proyección fuera de su rango y una que falta sin decir por qué | `test_lo_publicado_cumple_el_contrato_y_lo_que_se_contradice_no` |
| R8 | 15 daños a propósito, en copias aparte y con una copia sana de control. Tres no se detectaron: nadie probaba la corrida entera. Se agregó su prueba, y los 15 se detectan | `test_la_corrida_la_publica_la_sella_igual_y_lleva_sus_avisos` |
| R9 | La revisión de otra tarjeta halló que a la tabla del CDC le puede faltar un departamento. Aquí el aviso ya salía, pero la proyección también: sin Lima bajaba de 100 000 casos a 65 000, y así se sellaba. Ahora no se da | `test_si_a_la_sala_le_falta_lima_no_se_proyecta_un_pais_sin_lima_salvo_que_alguien_lo_compruebe`, `test_sin_un_lugar_que_pesa_no_hay_proyeccion` |

## Decision red team

La decisión: un mes, con la mitad del cambio habitual de la época y la mitad del ritmo reciente apagándose.

Otras rutas:

- Prolongar noviembre y diciembre, que es lo pedido: su error es 21 % mayor que el de «sigue igual», y su rango, de 12,8 veces.
- Sumar los distritos del modelo: con el brote creciendo se quedó corto, y sumar no da el rango del país.
- Un modelo de transmisión o de aprendizaje automático: con diez temporadas no hay con qué probar que gane, y nadie podría revisar la cuenta a mano.
- No dar ninguna: deja a quien planifica prolongando la curva a ojo, que es la peor de las reglas probadas.

Cómo podría estar mal:

1. El rango se lee como el mínimo y el máximo posibles. Trade-off T923.
2. El nivel actual no tiene precedente en la historia. Fixed: `sinPrecedente` lo marca, y quien lo muestra tiene que decirlo.
3. La regla se quedó corta en octubre y noviembre de 2026. Trade-off T924.
4. Las reglas para publicar se fijaron después de un primer ensayo. Trade-off T925.
5. La historia mezcla dos fuentes: OpenDengue hasta 2025 y la sala en 2026. Fixed: se comparan cambios de una semana a otra, no niveles de dos fuentes.
6. En Navidad se notifica más tarde que lo que simula la prueba. Gap: la semana 52 se cierra en enero; el registro lo dirá.
7. Alguien cambia la regla y no rehace la prueba. Fixed: `test_lo_guardado_es_lo_que_da_la_prueba` recalcula el archivo entero.
8. Se confunde con un pronóstico oficial. Fixed: el contrato la describe como una estimación de este sitio.
9. A la fuente le falta un departamento y el país «baja». Fixed: no se da si lo que falta es 5 % o más. Trade-off T953.

| N.º | Qué se eligió | Qué cuesta | Por qué |
|---|---|---|---|
| T923 | Un rango que acierta unas 8 de cada 10 veces | 2 de cada 10 veces los casos caen fuera, y suele ser cuando más importa | Uno de 95 % sería tan ancho que no sirve |
| T924 | Una regla corta y revisable | Se queda corta si la epidemia acelera más que lo habitual | Ganó en las temporadas que no vio, y se comprueba cada semana |
| T925 | Publicar solo con 10 % de mejora, 70 % de acierto y 5 veces de ancho | Son un juicio nuestro, fijado después de mirar un primer ensayo | Sin un límite escrito, el segundo mes habría salido con 9,6 veces de ancho |
| T926 | Un mes y no dos | No cumple entero lo pedido | El segundo gana a «sigue igual» en promedio, pero su rango no deja decidir nada |
| T927 | Guardar la historia de OpenDengue en el repositorio | Ese archivo sigue con CC BY-SA 4.0, aparte de la licencia del resto | La prueba se puede repetir sin red. La página de sus datos dice CC BY 4.0 y su artículo, CC BY-SA: se cumple la más exigente |
| T953 | Sin lugares que sumaban 5 % o más del país no hay proyección | Puede faltar varios días, hasta que vuelvan o alguien compruebe que es cierto. Con menos de 5 % sale algo más baja | Una cifra un tercio más baja se leería como una mejora. Con 5 % menos, el rango casi no cambia |

**Queda.** Mostrarla en el Tablero: su lugar se acuerda antes de escribir la vista. La primera comprobación con casos reales será en febrero de 2027.
