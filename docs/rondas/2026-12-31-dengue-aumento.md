# 2026-12-31 · En la tarjeta del dengue, el aumento en vez del reparto

**Pedido.** Que la tarjeta diga cuánto aumentó el dengue, en porcentaje y con una flecha, en el lugar del reparto de 63 % y 36 %. Que cada total diga hasta qué día
llega. Que las cifras se comprueben en la fuente oficial.

| Paso | Qué se hizo | Prueba |
|---|---|---|
| R0 | La sala diaria del CDC, corte del 30 de diciembre a las 08:00: 216 741 casos en 2026 (136 888 confirmados y 79 853 probables), 531 fallecidos, 130 612 casos desde el 1 de noviembre. Son 1,5 veces los de enero a octubre (86 129) | Sin prueba: es lectura de la fuente |
| R1 | Meta: sin abrir nada se lee hasta qué día llega cada total, cuánto aumentó y contra qué | `en la tarjeta, cada total lleva sus fechas y su aumento, y dice contra qué; al abrirlo, también` |
| R2 | Causa: 63 % y 36 % están bien calculados, pero junto a un total que crece se leían como un aumento. El reparto pasa a la ventana, donde ya estaba | `dengue: 2026 y desde noviembre, cada uno con sus confirmados, sus probables y sus fallecidos` |
| R3 | Otras rutas, en la revisión de abajo | Sin prueba: es la comparación que decide |
| R4 | `anterior`, que ya venía en cada fila, es lo que decía el Tablero ayer a las 07:00. La sala corta a las 08:00: por la tarde eso va dos cortes atrás, y el domingo es el mismo corte | `test_el_corte_anterior_es_el_ultimo_distinto_y_no_el_de_ayer_a_las_07`, `test_un_domingo_sin_corte_nuevo_se_compara_con_el_ultimo_distinto` |
| R5 | El lector agrega `dengue-casos-antes:PE`, con su propio corte. `aumento.js` calcula y escribe la frase | `test_el_documento_de_la_corrida_trae_el_corte_anterior`, `entre dos cortes: 5.249 casos más sobre 211.492 son 2,5 %, y dice que es lo informado` |
| R6 | La fuente cambia: el total baja, no se mueve, vuelve a empezar en enero, falta el corte, llega el mismo o uno posterior | `test_sin_un_corte_que_se_pueda_comparar_no_hay_fila`, `si el total bajó, no supone por qué; si no se movió, lo dice; si casi no se movió, no dice 0 %`, `sin corte anterior, con el mismo corte, con uno posterior o partiendo de cero no hay aumento` |
| R7 | Un total atrasado no presume un aumento. Las fechas también salen en leptospirosis, diarreas y respiratorias, que solo decían «desde el 1 de noviembre» | `un total atrasado no presume un aumento, y sin el corte anterior la tarjeta sigue`, `cada dengue dice de qué fechas es, y nada más` |
| R8 | 14 daños a propósito, uno por regla. Uno no se detectó: que nadie llamara a la cuenta. Se agregó su prueba | `test_el_documento_de_la_corrida_trae_el_corte_anterior` |
| R9 | Una revisión independiente halló que cualquier caída se anunciaba como «la fuente corrigió su total», y que al día siguiente salía un salto falso. Causa: la tabla omite al departamento sin casos, y uno que falta por error se ve igual. Ahora la frase no supone el motivo, una tabla sin un departamento que tenía casos no se usa, y si el total cae más de 2 % no hay aumento ese día ni el siguiente, con aviso | `test_una_tabla_sin_un_departamento_que_tenia_casos_no_se_usa`, `test_un_total_que_cae_no_da_un_aumento_y_se_avisa`, `test_la_vuelta_a_lo_normal_no_se_lee_como_un_salto_y_al_dia_siguiente_todo_sigue`, `test_la_corrida_avisa_que_el_total_cayo` |
| R10 | De la misma revisión: se mezclaban la sala diaria y la semanal, un aumento con el dato atrasado salía al elegir un periodo, y «– desde el 29 dic» no decía nada | `test_los_dos_cortes_son_de_la_misma_sala`, `una semana atrasada no presume un aumento, con «Hoy» ni con ningún periodo` |

## Decision red team

La decisión: el total del año se compara con el corte anterior de la sala, y el total desde noviembre lleva el aumento de su última semana completa.

Otras rutas:

- El total desde noviembre contra el corte anterior: un acumulado siempre sube, y diría lo mismo que el del año con otro porcentaje.
- La semana en curso contra la anterior: le faltan casos por llegar, y casi siempre «baja».
- El doble o el triple de enero a octubre: compara 2 meses con 10, y no dice qué pasa ahora.

Cómo podría estar mal:

1. «▲ 2,5 %» se lee como los que enfermaron en un día. Fixed: la tarjeta dice «desde el 29 dic», y la ventana, que es lo que se informó.
2. Los lunes el aumento junta tres días y parece un salto. Fixed: la frase da las dos fechas.
3. Un total acumulado sube siempre, así que la flecha casi nunca baja. Trade-off T920.
4. La última semana completa terminó de 14 a 20 días antes del corte: se espera que pasen 14 para darla por cerrada. Trade-off T921.
5. Con las fechas, la línea ocupa más y podría no entrar en la pantalla. Gap: aquí no hay navegador; lo miden las pruebas de GitHub.
6. Una diferencia chica señala a personas. Fixed: de 1 a 4 no se da.
7. El color rojo repite la alarma. Does not apply: es el mismo color que ya tenía la flecha cuando el dengue sube.
8. El total baja porque la tabla llegó a medias. Fixed: no se usa, o no se compara. Una caída de menos de 2 % sí se muestra. Trade-off T950.

| N.º | Qué se eligió | Qué cuesta | Por qué |
|---|---|---|---|
| T920 | Comparar el total del año entre dos cortes | Casi siempre sube, aunque la epidemia baje: mide lo que se informa | Es lo que se pidió ver, y la otra tarjeta sí puede bajar |
| T921 | El aumento desde noviembre usa la última semana completa | Llega de 14 a 20 días tarde | La semana en curso se queda corta y diría que baja |
| T922 | El reparto en confirmados y probables pierde su porcentaje en la tarjeta | Hay que abrir la tarjeta para verlo | Junto al total se leía como un aumento |
| T950 | Si el total cae más de 2 %, no hay aumento ese día ni el siguiente | Si el CDC de verdad corrige mucho, la tarjeta queda dos días sin aumento. El 2 % es un criterio nuestro: no hay caídas guardadas con que medirlo | La fuente no dice si corrigió o si la tabla llegó a medias, y un salto falso es peor que un día sin flecha |
| T951 | No usar una tabla sin un departamento que ya tenía 20 casos o más | Si el CDC lo quita a propósito, el total se queda en el corte anterior, con aviso, hasta que la sala semanal sea más nueva | Un acumulado del año no vuelve a cero, y publicar un total sin Piura sería falso |
| T952 | Comparar solo cortes de la misma sala | El día en que se pasa de una sala a la otra puede no haber aumento | Cuentan distinto: la diferencia no son casos nuevos |

**Queda.** Ver la tarjeta en la pantalla grande y en el teléfono con las capturas de GitHub.
