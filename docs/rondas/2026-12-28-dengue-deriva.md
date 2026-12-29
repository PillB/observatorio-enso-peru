# 2026-12-28 · Dengue: qué pasa con la lista si la fuente cambia

El propietario pidió simular cómo pueden cambiar las fuentes y corregir lo que aparezca. La revisión de la página del dengue había dejado anotado que el
simulador del tablero no incluía este lector. Con enero cerca, además, la sala del CDC empieza de cero y no hay un corte del mismo año con qué compararla.

| Paso | Qué se hizo y qué se concluyó | Prueba |
|---|---|---|
| R0 | Falla pasada que toca (`AGENT.md`, sección 6): una fuente que cambia de forma en silencio. Dos avisos que ya estaban tenían el mismo hueco: solo miraban la última semana, o solo un corte del mismo año | `test_deriva_dengue.py` |
| R1 | Meta: que ningún cambio de la fuente publique otra lista sin que nadie se entere. Puertas: G1 y G2 (lo que se cree de la fuente), G5 y G6; no cambia la pantalla ni el contrato. Roles: QRE, DOM, DSV y SEC | `test_ningun_cambio_pasa_callado` |
| R2 | La historia de 2018 a 2026 del Observatorio, para saber cuánto cambia el país de una semana a otra sin que haya nada malo, y una lectura de la sala contra el Observatorio en las mismas semanas: se apartan entre el 0,2 y el 14 % de los casos, según el tramo. Es una sola pareja de lecturas | `python -m tools.deriva_dengue --umbrales` |
| R3 | Las rutas que se compararon, abajo | Las mismas |
| R4 | Diecisiete formas de fallar, abajo | Abajo |
| R5 | El simulador; guardas en la lectura, en la comparación y en el cierre del año; cuatro avisos nuevos (`den-pais-salta`, `den-doble`, `den-semana-futura`, `den-corte-repetido`), y `den-silencio` mientras dure | Las del PR |
| R6 | 501 errores puestos a propósito en las guardas nuevas y en el simulador, en diez vueltas. Al principio 12, 14, 16, 3, 2, 4, ninguno, 2, 1 y 1 pasaron sin que nada fallara; cada uno tiene ahora su prueba, menos cuatro que no cambiaban nada y uno de una ruta que se descartó. Al escribir una apareció una falla: el aviso de un departamento sin casos duraba más de cuatro semanas y decía mal desde cuándo | Las mismas |
| R7 | Nueve vueltas con revisores aparte (QRE, DOM con DSV y, en las cinco primeras, ARC con SEC), abajo. Las dos primeras, sin veto y con cambios; en la tercera **los tres vetaron, por la misma falla**, y se cambió la forma de decidir si un lugar volvió; en la cuarta levantaron el veto y hallaron otras dos. La quinta, corta, aprobó con cambios y corrigió una medida mía; con la cifra buena, se cambió la regla de enero. La sexta, solo sobre esa regla, aprobó con cambios y halló que un departamento grande la torcía; se cambió la suma del país por el departamento del medio. La séptima comprobó eso y pidió cambios menores. La octava miró solo lo nuevo de la primera semana de enero, aprobó con cambios y halló que la segunda corrida del día podía avisar de más lugares que la primera, con la misma lectura. La novena leyó esos arreglos y pidió una prueba y un texto. Después: de 324 cambios, 164 pasaban callados con el código anterior; quedan 22, escritos en `ALLOWLIST` con su motivo y con cuántos distritos pueden mover | `test_ningun_cambio_pasa_callado` |
| R8 | Informe en el PR. Sin verificar: una lectura de enero de verdad, que recién llega en la primera semana de 2027 | Sin prueba: es un informe |

**Rutas de R3**

| Ruta | Qué dio |
|---|---|
| Comparar el país de una semana a la siguiente, con el límite en lo más que cambió desde 2018 | Elegida. No habría avisado en ninguna de 456 semanas, que son las mismas con que se escogió; con el límite sacado de los demás años, cada año habría avisado en 1 de 439 semanas seguidas, 0 de 438 con una sin leer en medio y 2 de 437 con dos. Entre dos semanas seguidas ve el triple 438 de 439 veces; los acumulados, 392; el doble, 284. Si en medio hay una semana que no se leyó, como se espera a mediados de enero, el triple 342 de 438 y el doble 102 |
| Comparar cada semana con el promedio de las cuatro anteriores | Peor: para no avisar sin motivo hay que subir el límite, y entonces casi no ve el doble |
| Para el doble, ver si todas las casillas son múltiplos de un mismo número | Elegida, para el país, cada departamento y cada provincia. Con ocho casillas o más de 5 casos, desde 2018 ninguna tabla lo cumple, y el doble y el triple lo cumplen siempre |
| Para saber si volvió un lugar que faltaba, el promedio del año por semana | Era la primera versión, y falló (tercera vuelta de R7): con el brote creciendo, la quinta parte de los casos de hoy le gana al promedio del año, y pasado el brote no lo alcanzan ni todos |
| El promedio de las mismas doce semanas que el corte anterior | Corrige esas dos, y era el arreglo más corto. No sirve si entre un corte y otro cambia el año, ni para el departamento que perdió los casos de comienzos de año |
| Lo que ese lugar traía en cada una de esas semanas, en el último corte que lo tenía | Elegida. Se compara la misma semana con la misma semana, con lo que a cada una le faltaba por llegar; si cambió el año, con el paso de las cuatro últimas |
| Si cambió el año, el paso que llevaba ese lugar en sus cuatro últimas semanas, solo | Era la elegida hasta la quinta vuelta, con una medida mal hecha: un quinto de cada casilla deja en cero las de 1 a 4, y quedaba un octavo de los casos. Con un quinto de verdad, en ocho cambios de año y con una, dos, cuatro y ocho semanas de enero, perdía de vista a 16, 20, 24 y 39 de 104 departamentos, y si a la primera semana le llegara la mitad de los casos, 35 completos seguirían saliendo |
| Ese paso, por lo que cambió desde entonces la suma del resto del país | Era la elegida hasta la sexta vuelta. Pierde de vista a 14, 15, 17 y 23, y si llega la mitad, 9 completos seguirían saliendo. Cuesta avisos de más: con todos sus casos seguirían saliendo 16, 7, 7 y 6 departamentos, en vez de 10, 5, 4 y 3. Pero la suma la manda el departamento más grande: si trae la cuarta parte sin que nadie lo note, pierde de vista a 23, 28, 31 y 38; si faltaban los dos más grandes y vuelven, 56 completos seguirían saliendo |
| Ese paso, por lo que cambió desde entonces el departamento del medio de los demás | Elegida. Sin nada raro da lo mismo: pierde de vista a 14, 15, 17 y 24, y seguirían saliendo 15, 7, 6 y 6 completos; 8, si llega la mitad. En las provincias pierde algo más (61 de 243 con ocho semanas, en vez de 56) y avisa de más algo menos (42, 25, 23 y 19, en vez de 44, 28, 24 y 22). Con el más grande a la cuarta parte pierde a 18, 21, 23 y 30, y si vuelven los dos más grandes seguirían saliendo 17. Un aviso que falta cuesta más que uno de sobra (T7) |
| La misma, exigiendo que haya tres o cinco departamentos con quién comparar, o contando a los de 20 o de 80 casos | Cambia una o dos cuentas, y con ocho cambios de año no se puede saber cuál es mejor. Se dejó el límite de 40 casos que ya se usa para notar que falta uno |
| La misma, y olvidar un lugar solo si dos cortes seguidos lo dan por vuelto | Propuesta en la séptima vuelta. Aguantaría una lectura mala, y obliga a guardar un estado más y a avisar un corte de más. No se hizo (punto 16) |
| Decir que falta mientras cualquiera de las dos lo diga | Con la suma del país, pierde dos o tres menos, y vuelve a depender de cuánto se atrasan los feriados: si llega la mitad, 35 completos seguirían saliendo. Contado aparte, no lo imprime ninguna orden |
| Para la primera lectura de enero, mirar solo si a un departamento con 100 casos o más le queda menos de la mitad de los de diciembre | Era lo que había (`den-silencio`). En ocho cambios de año nota un tercio en 14 de los 48 departamentos que esperaban 40 casos o más, y en 15 si la última semana de diciembre no se leyó: con el brote creciendo, un tercio sigue siendo más de la mitad. En la muestra pasaba con Lima |
| Lo mismo desde 40 casos | Nota 32 y 31, con un departamento completo avisado sin motivo |
| Compararlo con su parte de siempre: lo que ese departamento cambió en los mismos días de otros años | Peor: nota 33 y 35, con 3 y 5 avisos sin motivo. Cada enero el brote va en otro punto |
| Con su parte del país en diciembre, o sea, por lo que cambió la suma de los demás | Casi igual que el del medio: 40 y 38 de 48, con 2 y 4 avisos sin motivo; en las provincias, 50 y 45 de 53, con 4 y 6. Un departamento grande que falta la tuerce, como en la sexta vuelta de R7 |
| Con lo que cambió el departamento del medio de los demás, desde 40 casos y menos de la mitad | Elegida. Nota 41 y 37 de 48, con 1 y 5 avisos sin motivo; en las provincias, 52 y 48 de 53, con 4 y 6. Son los dos límites que ya se usaban. Con la muestra puesta en enero, los que traen un tercio sin que se note bajan de 12 de 23 a 7, y el peor mueve 6 distritos y no 20 |
| La misma, con los de su región, con su propio impulso, con lo de otros años o con el promedio de cuatro semanas | Ninguna mejora: en las 375 semanas que están lejos del cambio de año, la diferencia típica entre lo que toca y lo que llega baja menos de 3 % en el mejor caso, y en enero sube en siete de ocho. Contado aparte, no lo imprime ninguna orden |
| La misma, con todas las semanas del año que haya y no solo la primera, o pidiendo las dos cosas | Con todas, al llegar a tres semanas serían 16 los avisos sin motivo, y no 11: diciembre queda más lejos. Con las dos, el aviso se iría antes si solo tardó la primera semana, pero en la muestra del 22 de enero pasan callados 5 departamentos que traen un tercio, y no 3, y vuelve a pasar el cambio del 28 de enero que movía 64 distritos. Se dejó la primera, y el aviso dice cuál es |
| La misma, desde 20 casos, o con un límite de cuatro décimas | Desde 20, en la muestra salen siete provincias sin motivo, y no dos. Con cuatro décimas, el tercio de Lima no se nota en la primera lectura |
| Para quitar un aviso ya comprobado, borrar el lugar de lo guardado, y no volver a decir el que no estuviera | Era la cuarta versión, y falló: que un lugar no esté dicho también pasa cuando nadie lo miró. Lo que alguien decide se escribe aparte, en `comprobados.json`, y no se adivina |
| Para las semanas corridas, un límite a cuánto cambian los casos | No alcanza sola: correr una semana mueve entre el 24 y el 111 % de los casos, y la diferencia normal entre las dos fuentes llega al 14 %, sin contar los casos que faltan por llegar. Se compara si los casos encajan mejor un lugar al lado |

## Decision red team

1. El aviso del país sale sin motivo en enero, por los feriados. Gap: el límite se midió con semanas completas, y no hay lecturas de enero guardadas. Si llegara la mitad de lo que se supone, habría salido en 3 de 8 cambios de año. Por eso avisa, dice que puede ser eso y no detiene la lista (T280).
2. Una corrección de verdad del CDC se rechaza para siempre. Fixed: la que corre las semanas o mueve los casos espera a tres cortes, como las demás, `test_una_correccion_grande_del_cdc_se_acepta_cuando_tres_cortes_la_repiten`. Lo que no se acepta nunca es lo que no puede ser, y solo si no se puede estimar.
3. Un descarte de casos con el brote creciendo se parece a la semana de antes, y se rechaza por corrido. Fixed: tiene que encajar el doble de bien, `test_que_suban_o_bajen_todos_no_es_estar_en_otra_semana`.
4. Un brote que termina de golpe se lee como silencio cuatro semanas. Gap: con la historia, `den-silencio` habría salido en 43 de 456 semanas, no en 16. No abre incidencia, y su texto dice que puede faltar notificación, sin asegurarlo.
5. El simulador prueba lo que a su autor se le ocurrió. Gap: se tomaron los cambios del simulador del tablero y los errores comunes al armar una tabla (filas repetidas, acumulados, un año a medias). Uno que nadie imaginó puede pasar.
6. En enero, las semanas corridas un lugar y sin la última pasan sin aviso, y de «puede empezar» sale la mitad de los distritos. Gap: está en `ALLOWLIST` y en [dengue](../tablero/dengue.md#si-la-fuente-cambia-y-sigue-cuadrando).
7. La prueba tarda. Fixed: cada escena corre por su cuenta, unos ocho segundos; los cambios de forma repetidos por tabla se prueban en una, y los vecinos de cada distrito se calculan una vez.
8. Un Observatorio bueno se rechaza porque el errado es el archivo. Gap: hay que aceptarlo a mano (T281), y los pasos están probados, `test_si_el_errado_es_el_archivo_se_acepta_al_observatorio_a_mano`.
9. Falta o cuenta doble un departamento con pocos casos. Gap: 21 de los 22 cambios que pasan callados son eso, en siete departamentos. Siete se veían mirando las casillas de 1 a 4; se dejaron de ver a propósito (punto 12).
10. Un departamento trae solo una parte de sus casos. Fixed en parte: en enero, con una semana sin leer en medio, `den-silencio` pedía que bajara a la cuarta parte y ahora pide la mitad, que no pasó en ninguno de los ocho cambios de año desde 2019. Antes, 21 de 23 podían bajar a un tercio sin que nadie se enterara. Fixed, después: también se compara con lo que cambiaron los demás departamentos, `test_en_enero_se_nota_un_tercio_aunque_el_brote_crezca`. Gap: en la primera lectura de enero quedan 7, y el peor mueve seis distritos; y el que cuenta doble no se distingue de uno que creció (15 de 23, hasta 12 distritos). `--a-medias` lo mide.
11. El aviso de que un lugar falta se queda pegado cuando de verdad ya no hay casos. Gap: dura hasta 84 días; se calla anotándolo en `comprobados.json`, con los pasos de [operaciones](../operaciones.md#dengue-por-distrito), y lo que falta se sigue guardando, `test_el_que_alguien_ya_comprobo_no_se_dice_y_se_sigue_sabiendo`.
12. El aviso de que un departamento viene contado varias veces dice cuánto vale cada casilla tapada: si todas son múltiplos de 3, la de 1 a 4 es un 3. Fixed: solo se miran las de 5 casos o más, que ya se publican, `test_un_departamento_o_una_provincia_que_se_cuenta_varias_veces_se_avisa`.
13. Un aviso que sale en la primera corrida del día se pierde en la segunda, que ya compara con lo que guardó la primera. Fixed: el simulador corre las dos y se queda con la que menos avisa, `test_de_las_dos_corridas_del_dia_cuenta_la_que_menos_avisa`.
14. Cada revisión halla otra secuencia de días que nadie había escrito. Fixed: se sortean, y se exigen reglas en vez de casos: el que falta se dice, el que volvió no, el texto no cambia entre tanto, y nada que no sea un rechazo detiene la corrida, `test_ninguna_secuencia_de_dias_pierde_pega_o_cambia_el_aviso`. Gap: la fuente es inventada, los departamentos pierden todo, cuatro quintas partes o dos tercios, no otra cosa, y nunca son más de tres a la vez.
15. Alguien anota un lugar como comprobado, el lugar vuelve y meses después falta de verdad. Fixed: la marca lleva la fecha que da el aviso y solo responde a esa falta; con otra fecha no calla nada, y la corrida dice cuál es, `test_si_volvio_y_se_pierde_otra_vez_se_dice_aunque_este_comprobado`. Si está mal escrita no se usa, y la corrida dice por qué; si el código es de otro lugar, dice de cuál.
16. En enero, a la mitad de los demás departamentos también les falta algo y nadie lo nota. Gap: entonces no hay con quién comparar, y el que falta puede callarse; si se calla, no vuelve a salir aunque los demás se completen. Que sea uno solo, aunque sea Lima, ya no basta, `test_que_un_departamento_grande_traiga_poco_no_da_por_vuelto_a_otro`. Al revés también: si a la mitad les faltaba algo en diciembre y vuelve, a uno completo se le pide de más.
17. La primera lectura de enero avisa de lugares a los que no les falta nada, y quien la usa deja de creerle. Gap: en ocho cambios de año habría pasado con 5 departamentos y 6 provincias, de ninguno a cuatro por enero, y la muestra dice que serán algunas más, porque los casos no llegan igual de rápido en todas partes (T283). El aviso dice con qué se compara, y `docs/operaciones.md`, que se espere una semana si el lugar trae algún caso.

**Revisión de R7**

| Hallazgo | Qué se hizo |
|---|---|
| Tres tablas revueltas de tres formas se confirmaban entre sí: se comparaba solo el total del país | Se comparan por distrito, `test_tres_tablas_revueltas_de_tres_formas_no_se_confirman` |
| 87 de los 140 cambios del simulador no cambiaban nada, y solo se quitaba Piura | Los que no cambian la lectura no se cuentan; se quita y se duplica cada departamento, y se agregó un 22 de enero con un corte del año ya guardado |
| Un departamento contado dos veces, una tabla repetida con otra fecha y un caso en la semana siguiente pasaban callados o detenían la lista | `den-doble`, `den-corte-repetido` y `den-semana-futura` |
| Límites sin prueba en el borde | Una prueba por límite, y los errores de R6 |
| Porcentajes de detección más altos que los reales: se multiplicaba después de tapar las casillas | `--umbrales` los calcula antes de tapar y los da con su total |
| «Lo más probable es que falte notificación», sin sustento: de 15 caídas desde 2018, 8 se recuperaron en cuatro semanas y 7 no | Se quitó |
| La diferencia entre la sala y el Observatorio se midió con la lectura de muestra, que lleva un 5 en cada casilla de 1 a 4 | Se midió con la lectura tal como llegó; de ahí el límite de 30 % en vez de 50 % |
| Una guarda detenía la lista por una semana de hace meses | Solo miran las doce que usa el modelo |

La segunda vuelta miró la versión ya corregida:

| Hallazgo | Qué se hizo |
|---|---|
| `pendiente.json` guardaba las semanas de cada distrito de una lectura dudosa. Si la fuente publicara acumulados, restarlas daría las casillas de 1 a 4 que se tapan, y la historia de la rama no se borra | Guarda solo los totales del país, cuáles son los 50 distritos con más casos y un resumen de la tabla, `test_lo_que_espera_no_trae_ningun_numero_por_distrito` |
| Una semana vacía o repetida de hace dos meses detenía la lista hasta que saliera de las doce | Solo la última la detiene; las otras esperan a tres cortes y se estiman |
| La misma tabla mala con tres fechas distintas se confirmaba sola | El resumen de la tabla dice que es la misma, `test_la_misma_tabla_con_tres_fechas_no_se_confirma_sola` |
| En los primeros días de enero, sin semanas cerradas, no se notaba que la tabla era la de antes | Se compara el resumen de toda la tabla, `test_a_comienzos_de_enero_tambien_se_nota_la_misma_tabla_con_otra_fecha` |
| El aviso de un departamento que falta se callaba a los siete días, con el departamento todavía en blanco | Sigue hasta que vuelve, también si cambia el año |
| Una provincia entera que falta o cuenta doble no se notaba, ni un departamento que falta desde el primer corte de enero | Se miran las dos cosas. En enero se compara con las cuatro últimas semanas del año anterior: en los ocho cambios de año desde 2019 no habría avisado sin motivo |
| La excepción de las semanas corridas movía a la mitad de «puede empezar», y no estaba escrito | Está escrito, y cada excepción tiene un tope de distritos |
| «0 avisos en 456 semanas» y «44 tramos» parecían más prueba de la que hay | Se dice que son las mismas semanas con que se escogió el límite, y que es una sola pareja de lecturas |
| Cinco límites sin prueba en el borde | Una prueba para cada uno |

En la tercera, los tres revisores vetaron:

| Hallazgo | Quién | Qué se hizo |
|---|---|---|
| **Veto.** Un departamento que perdía cuatro quintas partes de sus casos se avisaba en la primera corrida, y en la segunda del mismo día ya no | QRE, DSV y SEC | Se compara con lo que traía en las mismas semanas, `test_un_departamento_que_trae_la_quinta_parte_se_avisa_todas_las_corridas` |
| El mismo aviso seguía hasta 84 días con el lugar ya completo, si su brote había pasado | DSV | Lo mismo, `test_un_lugar_que_vuelve_completo_despues_del_brote_deja_de_decirse` |
| Ninguna prueba corría dos veces el mismo día, que es lo que hace el robot | QRE | Una prueba, y el simulador entero |
| `den-doble` dejaba deducir las casillas de 1 a 4 | SEC | Punto 12, arriba |
| Si volvía el departamento sin una de sus provincias, ya nadie la recordaba | QRE | Se guardan las dos cosas y se dice una |
| Quitado a mano en enero, el aviso volvía en la corrida siguiente | ARC | Lo que ya se vio en el corte anterior no se decía otra vez; en la cuarta vuelta se cambió |
| `den-silencio` con una semana sin leer se midió solo con semanas completas, y no se decía | DSV | Está escrito, y `--umbrales` lo cuenta: con el 80 % de los casos de enero saldría en 3 de 21 |
| Una cifra de T282 pedía una condición que no se decía | DSV | Se quitó: no medía esta regla, y para medirla faltan cortes |
| Dos avisos para lo mismo, y dos que se contradecían | DSV y ARC | Uno solo, y se corrigió el texto |
| Veinte mil nombres que no existen, o un archivo anidado mil veces, llegaban al aviso o tumbaban la corrida sin decir por qué | SEC | Se nombran diez, y es una lectura con otra forma |
| Cuatro límites sin prueba en el borde, y una falla sin su fila en operaciones | QRE y ARC | Una prueba para cada uno, y la fila |

El simulador no lo vio porque miraba una sola corrida, y el texto lo decía sin que nadie sacara la conclusión. Lo que se aprende: si una guarda depende de lo guardado, su
prueba tiene que pasar por lo guardado dos veces.

En la cuarta, los tres levantaron el veto, con cambios:

| Hallazgo | Quién | Qué se hizo |
|---|---|---|
| Con un lugar en falta, si la sala retrocedía unos días la corrida se caía con un `KeyError`, sin decir qué pasó | Los tres | Se rechaza por vieja, `test_si_la_sala_retrocede_con_un_lugar_en_falta_se_rechaza_y_no_tropieza` |
| En enero, un lugar que nunca se dijo se tomaba por «alguien lo quitó»: si el Observatorio cerraba el año entre dos cortes, o si el primero lo guardó la versión de `main`, no salía nunca | QRE y ARC | Se dejó de adivinar: lo que alguien quita se escribe en `comprobados.json`, `test_en_enero_se_dice_aunque_el_primer_corte_no_lo_dijera` |
| Un solo día de la tabla de 2026 en enero borraba lo que faltaba en 2027 | QRE | Se lee el último corte de cada año, `test_un_dia_de_la_tabla_vieja_en_enero_no_borra_lo_que_falta` |
| Se decía que no había con qué medir cuándo se da por vuelto un lugar; al cambiar el año, sí hay | DSV | Medido en ocho cambios de año, con sus dos errores escritos en [dengue](../tablero/dengue.md#si-la-fuente-cambia-y-sigue-cuadrando) y en T282 |
| Quitar un aviso a mano pedía hacerlo dos veces en enero, y `den-silencio` quedaba | ARC | Una marca, una vez |
| Qué tramo manda si un departamento pierde el año y también las doce últimas no tenía prueba | QRE | `test_el_que_pierde_todo_el_anio_no_vuelve_sin_sus_doce_ultimas` |
| Las pruebas eran casos sueltos, y las fallas, secuencias | QRE | Punto 14, arriba |

Al escribir la prueba de las secuencias, y antes de otra revisión, salió una más: la sala muestra un corte de 2026 cuando 2027 aún no tiene una semana que mirar, ahí se ve que
falta un lugar, y al día siguiente se olvidaba. Pasó en 6 de 600 secuencias. La prueba falla con las dos versiones anteriores. Es lo que pide `AGENT.md` tras tres vueltas fallidas:
no otro arreglo, sino otra forma de buscar.

Al escribir a mano la cuenta de lo que ve el salto del país apareció otro error, de esta misma ronda: con menos de cinco semanas leídas, cada una se comparaba consigo misma y nunca avisaba. `test_con_menos_de_cinco_semanas_leidas_tambien_se_compara`.

En la quinta, los tres aprobaron, con cambios:

| Hallazgo | Quién | Qué se hizo |
|---|---|---|
| La marca de `comprobados.json` también callaba una falta nueva del mismo lugar, hasta 84 días | Los tres | Punto 15, arriba. Así sobra el plazo de la marca: acaba con la falta que responde |
| «La quinta parte» de la medida de enero no era un quinto | DSV | `test_un_quinto_de_los_casos_es_un_quinto`. Se corrigió también en `--a-medias`, donde nadie lo había visto: en diciembre no se notan 5 departamentos, y no 3. Con la cifra buena cambió la regla (rutas de R3) |
| La medida miraba un solo día, y el programa olvida un lugar la primera vez que pasa el límite | DSV | Se cuenta como lo hace el programa |
| «El que no trae ningún caso se dice siempre» no era verdad si tampoco tenía ninguno en las cuatro últimas semanas | DSV | Está escrito, `test_al_que_no_se_le_espera_ninguno_ya_no_se_le_echa_de_menos` |
| Faltaba decir qué pasa con esa regla si los casos llegan tarde por los feriados | DSV | Se midió: es una de las razones del cambio |
| Un código válido de otro lugar callaba al que no era, sin dejar rastro: el RENIEC y el INEI numeran distinto los departamentos | ARC | La corrida dice el nombre de cada lugar anotado y si calla algo, y el paso a paso dice cuál código es |
| `comprobados.json` anidado miles de veces detenía la corrida | SEC | Se trata como mal escrito |
| Las horas del robot que daba el paso a paso no son las de verdad: GitHub lo corre horas después | ARC | Dice que se mire en Actions |
| Ninguna prueba impedía que la marca de una provincia callara a su departamento | QRE | `test_la_marca_calla_solo_lo_que_faltaba_cuando_se_anoto` |
| La prueba de las secuencias perdonaba silencios que no hacía falta perdonar, y no miraba provincias, ni marcas, ni un brote que baja | QRE | Mira todo eso, y falla si se dice de un lugar que nadie quitó |
| Cuatro límites sin prueba en el borde | QRE | Una prueba para cada uno |

La sexta miró solo la regla nueva de enero, con dos revisores, y los dos aprobaron, con cambios:

| Hallazgo | Quién | Qué se hizo |
|---|---|---|
| Un departamento grande que falta por primera vez en la misma lectura bajaba «el resto del país», y se dejaba de decir otro que faltaba desde antes | Los dos | Se compara con el departamento del medio, y no cuenta ninguno al que le falte algo, `test_el_que_falta_por_primera_vez_no_sirve_para_comparar_a_otro` |
| Si dos grandes faltaban en diciembre y uno volvía antes, parecía que el país había crecido, y el segundo se seguía diciendo ya completo | QRE | Lo mismo, `test_el_que_faltaba_en_diciembre_y_volvio_no_sirve_para_comparar_a_otro` |
| Uno grande que trae la cuarta parte, sin que nadie lo note, hacía lo mismo | DSV | La mediana, que proponían los dos; en los departamentos da casi las mismas cifras y aguanta mejor ese caso |
| El aviso decía «menos de la mitad de los casos que traía», y en enero podía no ser verdad | DSV | Dice con qué se compara, `test_en_enero_el_aviso_dice_con_que_se_compara` |
| Si la página se atrasa dos días o más, una marca con la fecha del día podía callar una falta nueva | QRE | Se anota la fecha que da el aviso; desde la séptima, con otra no calla nada |
| La prueba de las secuencias no podía ver nada de esto: Lima nunca faltaba y el corte era siempre del día | QRE | Falta también Lima, y la página se atrasa hasta tres días. Con la versión de antes falla |
| No se decía que la regla se escogió con los mismos ocho años, ni que 10 de los 15 que se dejan de perder son de 2024 | DSV | Está escrito, en T282 y en [dengue](../tablero/dengue.md#si-la-fuente-cambia-y-sigue-cuadrando) |
| «Más o menos lo que haya cambiado» se leía como «aproximadamente», y una ruta de R3 daba 39 donde son 35 | DSV | Corregido |

La séptima miró la mediana, con los mismos dos roles; los dos aprobaron, con cambios:

| Hallazgo | Quién | Qué se hizo |
|---|---|---|
| Al rehacer la prueba de las secuencias, la comprobación de los avisos que sobran quedó sin poder fallar: solo miraba a Ucayali | QRE | Vuelve a mirar cualquier provincia que nadie tocó |
| Dos casos sin prueba: ningún caso en los demás departamentos, y un departamento al que le falta una provincia ya dicha | QRE | `test_si_en_los_demas_no_hay_ningun_caso_se_mira_solo_a_ese_lugar` y `test_el_que_se_perdio_en_enero_tampoco_sirve_para_comparar_a_otro` |
| Una marca con fecha posterior a la del aviso podía callar una falta nueva, y poner la de hoy es el error más fácil | QRE | Con otra fecha no calla nada, y la corrida dice cuál es, `test_la_corrida_dice_por_que_una_marca_no_calla_nada` |
| Hasta que cierra la primera semana del año, el aviso decía que se había comparado, y nadie comparó nada | DSV | Dice que todavía no hay con qué saberlo, `test_en_enero_el_aviso_dice_con_que_se_compara` |
| Con la mediana se pierden más provincias, y no se decía | DSV | Está en las rutas de R3 |
| «Casi toda la mejora» eran 10 de 15, y «unos 18» no tenía rango | DSV | Corregido |
| El aviso de enero era difícil de leer | DSV | Son dos frases |

La octava miró lo nuevo de la primera semana de enero, con los mismos dos roles; los dos aprobaron, con cambios:

| Hallazgo | Quién | Qué se hizo |
|---|---|---|
| Con la misma lectura, la segunda corrida del día podía avisar de otros lugares: los que se acababan de decir salían de la cuenta y subía el departamento del medio. Pasaba en 35 de 416 pruebas con los ocho cambios de año | QRE | Solo salen de esa cuenta los que ya faltaban en diciembre, `test_la_misma_lectura_de_enero_otra_vez_dice_lo_mismo` |
| La prueba de las secuencias no podía verlo: los casos cambiaban igual en todos los departamentos | QRE | Otra prueba, en que cada uno cambia a su paso y las dos corridas de un día tienen que decir lo mismo, `test_con_la_misma_lectura_la_segunda_corrida_dice_lo_mismo` |
| Un lugar que faltaba desde octubre se decía con esa fecha más de 84 días, y luego se callaba con el lugar todavía sin casos | QRE | A los 84 días sale con la fecha nueva, `test_en_enero_tampoco_se_dice_mas_de_doce_semanas_desde_el_mismo_corte` |
| Cuatro errores puestos a propósito que ninguna prueba veía | QRE | Una prueba para cada uno |
| Con dos o tres semanas del año, el aviso decía «menos de la mitad de los que se esperaban» y podía ser solo de la primera | DSV | Dice que es la primera semana, o todas las que van, `test_en_enero_el_aviso_dice_con_que_se_compara` |
| El paso a paso mandaba avisar al CDC si un lugar trae muchos menos casos que hace unos días, y en enero eso pasa en todos | DOM | Tiene su parte para enero |
| No se decía que se escogió con los mismos ocho años con que se mide, ni con qué intervalo | DSV | Está escrito, con lo que sale al escoger con siete y probar en el octavo |
| Ni cuántos avisos sin motivo esperar cada enero | DSV | De ninguno a cuatro, en `docs/operaciones.md` y en [dengue](../tablero/dengue.md#si-la-fuente-cambia-y-sigue-cuadrando) |

Esa prueba nueva halló otras dos formas en que la misma lectura decía otra cosa en la segunda corrida. Si un lugar volvía, recién en la siguiente servía para comparar a los demás,
`test_el_que_vuelve_ya_sirve_para_comparar_en_esa_misma_lectura`. Y si el día en que la sala pasa al año nuevo mostraba las dos tablas con la misma fecha, de la primera no quedaba nada,
`test_las_tablas_de_dos_anios_con_la_misma_fecha_se_recuerdan_las_dos`.

La novena, de QRE, miró solo esos arreglos y aprobó con dos cambios menores: faltaba una prueba de que la tabla que queda en segundo lugar también se compara,
`test_la_tabla_del_anio_que_quedo_en_segundo_lugar_tambien_sirve_para_comparar`, y no estaba escrito que a los 84 días, en enero, un lugar ya anotado puede salir otra vez con fecha nueva.

## Compensaciones

| N.º | Fecha | Qué se decidió | Qué se pierde | Por qué se acepta | Cuándo se revisa |
|---|---|---|---|---|---|
| T280 | 2026-12-28 | En enero, si el total del país salta entre dos semanas más de lo que saltó nunca, la lista de dengue sale igual, con un aviso | Una lista armada con cifras malas se ve hasta que alguien las compruebe. El resto del año, un cambio así dentro de las semanas ya leídas espera a que tres cortes lo repitan | El límite se midió con semanas que ya tenían todos sus casos. Las primeras de enero llegan con el atraso de los feriados y nadie lo ha medido: si llegara la mitad de lo que se supone, habría avisado sin motivo en 3 de 8 cambios de año. Detener la lista por eso dejaría la de diciembre justo cuando cambia el año. Lo que no puede ser sí la detiene: todo contado dos veces, casos en semanas que no han empezado, o la última semana en cero o igual a la anterior. Si la semana en cero o repetida es otra, se espera a que tres cortes la repitan y se estima con las de los lados: detener la lista hasta que saliera de las doce la habría dejado hasta once semanas sin cambiar | Después de enero de 2027, con esos cortes guardados, o si el aviso sale y la fuente estaba mal |
| T281 | 2026-12-28 | El Observatorio del CDC no cierra el año del dengue si no se parece a lo que ya se había leído de la sala: otro total, otros distritos, las semanas corridas o un departamento que falta | Si el errado es el archivo, el libro bueno se rechaza y alguien tiene que aceptarlo a mano, con los pasos de [operaciones](../operaciones.md#dengue-por-distrito). Mientras tanto no se comprueban las listas de diciembre | Aceptarlo sin comparar guardaría un diciembre errado, con el que se arman las listas de enero y se miden los aciertos. Las dos fuentes se parecen: en la única pareja de lecturas que hay, de diciembre de 2026, se apartan entre el 0,2 y el 14 % de los casos, y el límite es 30 % | Si se rechaza un Observatorio que estaba bien, o después del primer cierre, en enero de 2027 |
| T282 | 2026-12-28 | Si un departamento o una provincia baja a menos de la cuarta parte de los casos de dengue que traía, se avisa hasta que traiga la mitad, 84 días a lo más | Si de verdad ya no hay casos, el aviso y la incidencia quedan abiertos hasta que alguien lo anote a mano en `comprobados.json`. Al cambiar el año se le pide la mitad de lo que traía en diciembre, multiplicado por lo que cambió el departamento del medio de los demás, y se equivoca hacia los dos lados: de 104 departamentos desde 2019, con una semana de enero 15 ya completos seguirían saliendo, y con ocho semanas 24 que traen la quinta parte habrían dejado de salir. Dentro de un mismo año, ninguno de los dos límites, la cuarta parte y la mitad, se midió: harían falta meses de cortes guardados, y hay uno | A los siete días, el aviso de antes se callaba con el departamento todavía en blanco. Se compara con lo que ese lugar traía en las mismas semanas: con un promedio, el aviso se iba el mismo día si quedaban unos pocos casos, o seguía cuando ya habían vuelto todos. Son dos límites, y no uno, para que no se encienda y se apague de un corte a otro. Al cambiar el año, mirar solo a ese lugar daba menos avisos de más (10 en vez de 15), pero perdía de vista a 39 en vez de 24, y confundía un atraso de todos por los feriados con un lugar que no volvió. Se escogió con esos mismos ocho cambios de año: 10 de los 15 que se dejan de perder son de enero de 2024, y en 2019 y 2020, con pocos departamentos con casos, mirar solo a ese lugar perdía menos | En marzo de 2027, con esos cortes guardados, o si el aviso sale y el lugar no faltaba |
| T283 | 2026-12-28 | En las tres primeras semanas del año, si un departamento o una provincia trae en la primera menos de la mitad de los casos de dengue que se esperaban, y eran 40 o más, se avisa | Avisos de lugares a los que no les falta nada: en los ocho cambios de año desde 2019, 5 departamentos y 6 provincias si la última semana de diciembre no se alcanzó a leer, y 1 y 4 si se leyó: de ninguno a cuatro por enero, contados con los mismos años con que se escogió la regla. En la primera lectura serán algunos más, porque los casos no llegan igual de rápido en todas partes. Y no lo ve todo: en la muestra, 7 de 23 departamentos podrían traer un tercio sin que nadie se entere, y el peor movería seis distritos | Antes eran 12 de 23, Lima entre ellos, y el peor movía veinte. Un aviso de sobra se comprueba en unos minutos; una lista a la que le falta media Lima no se nota (T7) | En marzo de 2027, con las primeras lecturas de enero guardadas |
