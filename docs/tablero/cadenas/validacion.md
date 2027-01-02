# Interrelación: qué hace falta para publicar un pronóstico o un efecto

Las reglas se escribieron el 31 de diciembre de 2026, antes de puntuar ningún modelo y de estimar ningún efecto. Están como código en
`python/tools/cadenas_valida.py`, y quien valida no hace los modelos. **Las cifras de las reglas salen de datos inventados (sintéticos)**,
donde se conoce la respuesta: dicen cuánto se equivoca cada regla, no cuánto acierta un modelo.

## Pronósticos

| Regla | Por qué |
|---|---|
| Se elige con las semanas de 2022 y 2023. El examen va del 22 de enero de 2024 al final de 2026, sin ninguna semana de las que sirvieron para elegir; se corre una vez y entran tres finalistas como mucho | Con un examen que empezara en julio de 2026 habría 26 semanas: un modelo que de verdad es mejor se aprobaría 8 de cada 100 veces |
| Mejor es fallar 5 % menos que el mejor pronóstico simple, con un intervalo de 95 % que deje fuera el cero y cuente cuántos se compararon | Quedarse con el de mejor promedio entre 20 modelos inútiles aprueba uno 95 de cada 100 veces |
| Si un modelo no responde un lunes, lleva ahí el pronóstico simple y se cuenta. Con más de 5 % de lunes así no se aprueba (`completa`) | Quitar ese lunes lo quitaría para todos, y los difíciles saldrían primero |
| Siempre compite el mismo modelo sin los demás indicadores | Es el que dice si mirar las conexiones ayuda |
| La banda de 80 % contiene entre 75 y 85 % de lo que pasó; en un solo alimento, entre 70 y 90 % | Con 156 semanas, una banda perfecta pasa 94 de cada 100 veces y una que cubre 70 %, 4 |
| En semanas de crisis falla con menos de 65 %. Con más no se dice que pasa: se dice en cuántas se comprobó | Con 24 semanas, hasta una banda perfecta sale de «75 a 85 %» 4 de cada 10 veces |
| Del 29 de noviembre al 23 de enero la banda de 80 % contiene 70 % o más, o no se publica en esas semanas | La temporada se conoce de antemano. Esta regla es del 1 de enero de 2027 y se escribió **después** de ver que las toneladas fallaban ahí: solo hace más difícil aprobar |
| Si en las últimas cuatro semanas un alimento se movió, en promedio, más de 1,6 veces la mitad de su banda de una semana, ese lunes no lleva ese pronóstico | Ahí la banda de 80 % contuvo 66 de cada 100 (44 casos); en el resto, 80. Escrita el 1 de enero de 2027, **después** de ver la papa. Una mala racha sola no basta: después de una, la banda contuvo 79 |
| Si un precio ya se salió de la banda de 90 %, ese pronóstico se retira hasta rehacerlo con ese dato | El limón pasó de S/ 2,01 a S/ 5,54 el kilo de un día para otro (30 de diciembre de 2026) |
| La emergencia de ahora puede frenar un modelo, no aprobarlo | Son pocas semanas y todos ya saben qué pasó |
| Si nadie le gana, se publica el simple con el margen con que suele fallar. Ese margen pasa la misma prueba de la banda | Ayuda más que un espacio vacío. Sin ajustar, la banda de 80 % de repetir el último precio contuvo 73 de cada 100 en 2022 y 2023 (datos reales, cinco alimentos) |

### Lo que ya pasó por el examen

Con datos reales de papa, limón, cebolla, zanahoria y tomate, 150 lunes del 22 de enero de 2024 al 30 de noviembre de 2026. Corrido el 1 de enero de 2027. Los dos son pronósticos simples, no modelos.

| De cada 100 veces, cuántas quedó dentro de la banda de 80 % | Precio (`ultimo-dia+corrige`) | Toneladas (`arima`, con el ancho ajustado) |
|---|---|---|
| Todo | 81 | 85 |
| En semanas de crisis (5 episodios) | 74 | 82 |
| Fin de año | 83 | **64** |
| Por alimento | de 77 a 85 | de 80 a **91** (zanahoria) |
| Resultado | **Aprobado** | **Todavía no** |

* **El precio** supone que mañana será como hoy. Dice cuánto podría moverse, no hacia dónde. A una semana, lo más alto de la banda es 1,4 veces lo más bajo; a cuatro, el doble.
* **Ahora le va peor:** del 30 de noviembre al 27 de diciembre de 2026 acertó 60 de cada 100 (50 casos): papa 20, zanahoria 30, cebolla 70, limón 80, tomate 100. Se revisa el 25 de enero de 2027, y se retira si este fin de año termina debajo de 70.
* **Papa no lleva rango por ahora.** Su precio cambió 36 % por semana en el último mes, más que en cualquier otro desde 2022: 2,9 veces la mitad de su banda.
* **Para un alimento que se mueve mucho hay otro rango, más ancho** (`reciente+corrige`), aprobado solo entre 1,6 y 2,5 veces. Los límites se escribieron antes de correr su único examen. En otros 23 alimentos del mismo mercado, 2024 a 2026, su banda de 80 % contuvo 77 de cada 100 (72 casos; entre 67 y 88), y en los cinco, 83 (16 casos). Por encima de 2,5 hay 14 casos en cinco años y se piden 20: ahí no hay rango.
* **Las toneladas** sin ajustar tampoco pasaron: su banda contuvo 87, demasiado ancha. Queda un solo intento de los tres.

### El precio en el puesto: aprobado para los cinco alimentos

Es otra pregunta, con su propio examen: los mismos 150 lunes, 2 920 casos, abierto una vez. `junta+corrige` se equivoca **8,0 % menos** que la mejor regla simple (entre 5,6 y 10,9), y gana los tres años (7,8, 9,5 y 6,8).

**Estas cifras se rehicieron el mismo 1 de enero, con la misma regla y los mismos límites.** El examen se había corrido con fechas de publicación adelantadas dos días: un lunes ya usaba el precio del viernes, que recién sale ese lunes.
Con el día de verdad el resultado es el mismo, aprobado; antes decía 6,8 % (entre 4,3 y 9,8). Al por mayor solo cambian los feriados: su banda pasa de contener 81,3 a 81,2 de cada 100, y ahí no se tocó la firma.

| Su banda de 80 % contuvo | De cada 100 |
|---|---|
| Todo | 80 |
| Por alimento | de 74 (tomate) a 89 (limón) |
| En crisis, y a fin de año | 78 y 81 |
| **Desde el 6 de julio de 2026** | **72**, y ahí se equivoca 4,2 % menos |

* **Saber el mayorista ayuda:** 3,6 % menos error (entre 2,2 y 5,1), y 3,2 en 2026 solo. Con el precio de otro alimento, 0,1. En cebolla y zanahoria no se nota. Antes decía «ayuda poco», 1,4 %: con el precio del viernes ya en la mano, el mayorista tenía
  menos que contar. Las cinco condiciones para decir «ayuda» se escribieron antes del examen y se cumplen las cinco.
* Cuando falla, falla más hacia arriba: 12 de cada 100 veces el precio sube más de lo que dice la banda, y 7 u 8 baja más.
* **Papa no lleva rango por ahora**, por el mismo freno que al por mayor.

Las reglas se escribieron el 1 de enero de 2027, sin haber visto ninguna nota.

* **Saber el mayorista ayuda** solo si se cumplen cinco cosas: el modelo se equivoca menos que él mismo sin ese precio, con un intervalo de 95 % sin el cero; también le gana al mejor pronóstico simple; la ventaja desaparece con el mayorista **de otro alimento**;
  sigue en 2026 solo, porque la idea salió de mirar 2019 a 2025; y sigue al quitar cada alimento.
* **Ese par va al examen salga como salga en 2022 y 2023.** Si fuera solo cuando gana, la cifra estaría escogida.
* **Sin el mayorista es sin el mayorista:** con ruido en su lugar, el pronóstico tiene que salir igual hasta el último decimal.
* El mismo freno, 1,6. Una semana con menos de dos visitas no se puntúa.

**Nadie ve el futuro.** Todo lo publicado el día del pronóstico o después se cambia por ruido, y parte se borra. El pronóstico tiene que salir
igual hasta el último decimal (`mira_adelante`). Atrapa cinco trampas distintas: cortar por la fecha del dato y no por la de su publicación, mirar una
semana adelante, medir la variación con la serie entera, contar las filas que faltan y mover solo el último decimal.

## La firma que se renueva sola

Un pronóstico no se aprueba para siempre, y nadie tiene que venir a revisarlo. Cada lunes, antes de pronosticar, `python -m enso.cadenas.firma_viva` compara lo sellado con lo que pasó y deja `firma.json` con su motivo
en palabras. La primera firma de cada pregunta la sigue poniendo quien valida, con su examen.

| Qué encuentra | Qué hace |
|---|---|
| El rango de 80 % contuvo 65 o más de cada 100 valores en las últimas 26 semanas, y 50 o más en las últimas 8 | Renueva por 14 días |
| Menos que eso en cualquiera de las dos, o en el año salió de 70 a 90 | Retira. Vuelve sola cuando, desde que se retiró y en sus últimas 26 semanas, contuvo de 75 a 90 en 8 o más |
| Quedan uno o dos alimentos, o el freno dejó salir menos de 40 casos | No se juzgan juntas las 26 ni las 8 semanas: por azar se retiraría uno bueno 21 o 59 de cada 100 años. Queda el 45 de cada uno, y el año |
| En las últimas 52 semanas el modelo no perdió menos que la regla simple, y el rango de ella sí es cierto (se mira cada 13) | Baja a la regla simple, y ahí sigue aunque se retire y vuelva. Para volver a ser el modelo, compite |
| Un rango, de 50, 80 o 90 %, salió en el año de sus límites por más de 5 puntos | Ese rango no se dibuja. Irse y volver no se lo perdona a los de 50 y 90 |
| Un alimento contuvo menos de 45 en sus últimas 26 semanas, o solo se sabe qué pasó con él en menos de 4 de las últimas 8 | Ese alimento se queda sin pronóstico y deja de contar contra los otros |
| El rango más ancho contuvo menos de 60 en 20 o más de los casos agitados en que se usa | Se quita ese rango. El resto sigue |
| Faltan 3 de los últimos 4 sellos, o no se sabe qué pasó con ningún alimento | No renueva. La firma anterior vence sola |

**No guarda memoria.** Cada lunes vuelve a contar desde el primero, con los sellos y con lo que hoy se sabe que pasó. Si el archivo se pierde o queda a medias, si un lunes no corrió o si la fuente corrige un dato, el lunes siguiente sale
lo que tenía que salir. Y nunca escribe encima de la primera firma: una retirada guardada ahí sería para siempre.

Lo que el freno no dejó publicar no cuenta: nadie lo vio, y un alimento en plena crisis les quitaría el pronóstico a los otros cuatro. Tampoco lo que calla porque el precio acababa de saltar más de 2 veces lo usual (desde el 2 de enero de 2027, y antes del primer sello): son 9 a 13 de cada 100 casos del último año, y el examen guardado se hizo otra vez sin ellos. Con lo que sí se vio, el rango de 80 % contuvo 80,7 de cada 100 al por mayor (antes, 78,9) y 80,9 en el puesto (78,9). Lo que eso cuesta: la firma ya no dice nada de los lunes de salto. La regla que se ensancha con el salto (`ultimo-dia+salto`) lleva rango hasta 5, y cuenta hasta 5; sus lunes del último año ya están en el examen guardado, para cuando se encienda. Cómo le va ahí queda en el sello. Un sello que falta, que se hizo después del martes, que dice otra fecha, que no coincide con su huella o que no dice cuánto se movía cada precio no cuenta. Si la fuente corrige un solo día, lo sellado no se mueve; si cambia toda la serie, se lleva al nivel nuevo. Hasta que haya bastantes sellados, la lista se completa con los lunes del examen, y la firma dice cuántas semanas hay de
cada uno.

**Cuántas veces se equivoca.** El código de verdad, lunes a lunes, sobre notas verdaderas de 2022 a 2026 puestas en otro orden por bloques de ocho semanas:

| Si de verdad contiene | La retira alguna vez en un año | Está a la vista, de cada 100 semanas en tres años |
|---|---|---|
| 80 (como en el examen) | 1 de 100 (0 a 11) | 100 |
| 75 | 20 | 96 |
| 70 | 86 | 58 |
| 65 | 100 | 9 |
| 95, demasiado ancho | 100 | 0 |

* Entre paréntesis, lo que cambia si la historia hubiera sido otra: lo midió Métodos con precios inventados. Con su programa, uno que contiene 80 se retira 3 de cada 100 años; uno de 75, 28; uno de 70, 98.
* **Retirar uno malo toma medio año.** Si uno bueno pasa a contener 65, la mitad de las veces sale antes de 23 lunes, y 1 de cada 10 tarda más de 39.
* Con 20 de cada 100 sellos perdidos al azar, uno bueno sigue a la vista 99 de cada 100 semanas.
* Si un solo alimento contiene 30, se queda aparte 99 de cada 100 semanas y los otros cuatro siguen.
* Un modelo que gana 7 % de verdad no baja nunca en tres años; uno que no gana nada baja siempre.
* **Ajustar otra vez el mismo modelo cada lunes no es un modelo nuevo:** el examen se corrió así. Nuevo es otro código, otras entradas u otra lista de alimentos.
* **Firmar otra vez el mismo modelo no borra una mala racha:** lo que hizo antes sigue contando.
* **No es automático:** la primera firma de una pregunta, un vínculo que sube a `efecto`, ni un cambio de estos límites.

**Lo que se descartó.** «Ocho semanas bajo 65 retiran la firma» era mi regla: apagaría un pronóstico bueno 43 de cada 100 años, y después de una racha así el rango volvió a contener 77. «No fue peor en las últimas 26 semanas» cambiaría dos veces
al año entre dos modelos iguales. Volver con 65 dejaría que uno malo entrara y saliera tres veces en dos años. Contar, para volver, todo lo de después de retirarse: tras una crisis de veinte semanas, uno ya curado seguía
apagado seis semanas más (veinte, según Métodos). Lo que se paga por mirar solo 26: uno que contiene 65 está a la vista 9 de cada 100 semanas, y no 4; uno que contiene 70, 58 y no 50.

**Por qué un alimento solo no sale por una mala racha.** De 2022 a 2026, cuando un alimento había contenido menos de 45 en 8 semanas, su pronóstico **siguiente** contuvo 82 de cada 100 (32 lunes), igual que los demás lunes (80). El ancho se corrige
solo. Lo que sí avisa es que el precio se mueva rápido, y para eso está el freno.

**Lo que se paga.** Uno que pasa a contener 75 puede seguir años a la vista. Uno bueno retirado por azar tarda ocho semanas o más en volver; después de doce semanas malas seguidas queda apagado unas 18 en total, y después de veinte, 29 (con el programa de Métodos, 24 y 36). En 5 de cada 100 semanas algún alimento queda aparte sin merecerlo.

**Quién la atacó.** Métodos y Modelos buscaron cómo romperla: lo que encontraron está corregido, con una prueba por falla. Métodos la escribió otra vez desde estas palabras, sin usar el código: las dos dijeron lo mismo en 40 400 lunes inventados. Quedan dos cosas a propósito: un rango que falla siempre por el mismo lado cuenta igual que uno que falla parejo, y dos alimentos en 50
quedan tapados por tres en 90, aunque la pantalla da la cifra de cada uno.

### Lo básico por departamento, con las mismas reglas

Un caso es un departamento y un lunes, y se conoce cuatro semanas después (`firma_canasta.py`, sellos en `sellos-canasta/`). Los límites son los mismos; lo que cambia es cuánto se equivocan, porque los 19 departamentos se
mueven juntos. El código de verdad sobre las notas de 2022 a 2026, puestas en otro orden por bloques de 13 semanas:

| El rango de 80 % | La retira alguna vez en dos años | Semanas hasta retirarla (la del medio) |
|---|---|---|
| Como en el examen | 25 de 100, dos semanas en promedio | No se retira |
| Un cuarto más angosto | 92 | 42 |
| Dos quintos más angosto | 100 | 20 |

* En el orden en que pasó, de enero de 2024 a noviembre de 2026, se renueva los 152 lunes y nunca aparta a más de tres departamentos.
* **Lo que se paga:** en dos años, una de cada cuatro veces un pronóstico bueno se apaga unas semanas por una mala racha de todo el país. Pedir 40 en vez de 50 en las últimas 8 semanas casi no lo cambia (21 de 100), así que se
  dejó el mismo límite de las otras preguntas.
* **Un rango de más de 40 puntos no se publica ni cuenta.** De 2022 a 2026 solo 5 casos de 4 665 fueron más anchos. Los 92 de 20 puntos o más contuvieron 93 de cada 100. En las semanas agitadas el rango sale ancho de sobra, y no al revés.
* **Cuando el rango queda entero de un lado del cero, la frase usa el de 90 %.** El de 80 contuvo ahí 70 de cada 100 cuando todo era subida y 54 cuando todo era bajada. Con el de 90, las subidas contienen 71 (58 a 83) y siguen siendo
  subidas 83 de cada 100. Si aun así todo es bajada, ese departamento no sale: pasó 22 veces en cinco años y el costo bajó en 16.
* **En las semanas tranquilas el rango es angosto de más.** Los de menos de 5 puntos contuvieron 67 de cada 100. Un piso de 4 puntos lo sube a 73 y pierde 0,5 % menos; se prueba sellado al lado antes de usarlo.
* **Los cuatro lunes de diciembre de 2026** quedaron fuera del examen porque sus cuatro semanas no habían terminado. Se contestaron el 1 de enero de 2027 con lo que se sabía cada lunes (`firma_canasta_diciembre.json`). Sin ellos, en febrero
  se sabría justo la mitad de las últimas ocho semanas, y un solo lunes perdido dejaría la pantalla vacía. La cuenta los pone del lado del examen, no de los sellos.

### Cuándo un modelo nuevo reemplaza al que está

Los dos se sellan los mismos lunes, 26 semanas o más. Se mira cada 13 con todas las que comparten: entra si pierde menos y el intervalo, por bloques de ocho semanas, deja fuera el cero (99 % en las semanas 26 y 39; 95 % desde la 52),
si sus rangos cumplen y si no pierde más en los lunes de crisis. Con un empate se queda el que está. Dos modelos iguales cambian así 6 a 9 de cada 100 veces en dos años; uno que gana 5 % de verdad entra 24 a 61 de cada 100 en el primero.
El que sale se sigue sellando 52 semanas. Tres candidatos a la vez, como mucho.

## Efectos

Un pronóstico bueno no dice qué causa qué. Para escribir que algo «sube» o «baja» otra cosa hacen falta las siete primeras, y que la octava no falle:

1. **Ocho episodios separados o más.** De cuatro a siete, «suele ir con». Doce semanas de un mismo bloqueo son un caso.
2. **Antes de la causa no pasa nada.** El promedio de las seis semanas de antes es menos de un tercio del efecto, su rango deja fuera el efecto completo y
   ninguna sobresale. «No es significativo» no basta. Pasan 94 de cada 100 efectos verdaderos que son cinco veces su error, 71 de los que son cuatro y 9 de los que son tres. De los que ya venían subiendo, 7 como mucho. La
   cuenta no puede llevar los rezagos del resultado de esas mismas semanas: las fija en cero y la prueba no falla nunca.
3. **Lo que no debe moverse no se mueve**, con la misma regla. Desde el 1 de enero de 2027, en esta y en la anterior: si el rango es tan ancho que moverse un tercio del efecto tampoco se vería, la prueba no dice nada y **no cuenta como pasada** (`efectos.quieto`).
4. **Al azar no sale.** Se reparte la causa de otra forma, siempre con historias enteras: la lluvia de otras campañas con su mapa
   ([Cooperman 2017](https://www.cambridge.org/core/journals/political-analysis/article/randomization-inference-with-rainfall-data-using-historical-weather-patterns-for-variance-estimation/2F86BE9EB79FDFF9FF97C8C5CC4A2ED3)), o los cierres de otro origen. Barajar semanas sueltas encuentra efectos falsos entre 27 y 82 de cada 100 veces, en vez de 5.
5. **No depende de un caso.** Quitar un episodio, un año o un lugar no cambia el signo ni se lleva más de la mitad.
6. **Dos caminos, una respuesta.** Dos formas de calcularlo, y dos fuentes para la causa. La otra también deja fuera el cero y queda entre la mitad y el doble (`efectos.coincide`). Que los rangos se toquen no basta.
7. **Se corrige por todos los enlaces probados**, también por los que se dejaron de lado (`holm`).
8. **2026 no lo desmiente.** Se calcula sin 2026 y se mira qué pasó ese año (`replica`). Si cae fuera del rango, no se llama efecto. Si cae dentro pero «no hay efecto»
   erraba menos, no dice nada: el efecto se queda y la pantalla dice que 2026 no lo confirma. Así se pierden 5 de cada 100 efectos verdaderos; pedir que siempre se confirme perdería entre 9 y 35.
   Solo detiene entre 13 y 84 de cada 100 falsos, más cuanto más grande parecía el efecto: por eso va al final y no reemplaza a las otras.

Aparte se publica qué tan fuerte tendría que ser una causa escondida para borrar el efecto. Eso informa y no aprueba.

### El primero que pasó: del mayorista al puesto, cuando baja

Por cada S/ 1 que baja el precio al por mayor en una semana, el del puesto baja S/ 1,12 en tres semanas (95 %: de 0,58 a 1,66). Es el promedio de papa, cebolla, limón, tomate y zanahoria en Lima, de 2019 a 2026.

| Prueba | Qué salió |
|---|---|
| Otro programa, hecho aparte | 1,13 con 2019 a 2025, lo mismo que Efectos |
| 2026, abierto una sola vez y con las reglas ya escritas | 0,82. Tenía que caer entre 0,27 y 1,99: **pasa** |
| Las campañas en otro orden, los cinco alimentos a la vez | En 265 órdenes, nunca más de 0,31 |
| ¿Y si solo bajó la compra? | En las 179 bajas con **más** toneladas que en las cuatro semanas anteriores sale 1,23 (de 0,61 a 1,85) |
| ¿Los cinco son casos distintos? | Dos o más bajan la misma semana 81 veces; por azar serían 78 |

* **La cifra no sirve para un alimento suelto.** En cebolla y papa baja cerca de la mitad; en zanahoria y limón, más de S/ 1,40. En papa, además, cambia según cómo se calcule (de 0,58 a 0,84).
* **Las alzas se quedan en «suele ir con»**: el puesto ya venía subiendo antes. No quiere decir que las bajas pasen mejor. Comparadas entre sí no se ve diferencia, y 2026 también las acompaña (1,08).
* **Puede ser algo alta.** Antes de una baja el puesto venía subiendo S/ 0,16: parte de lo que baja después puede ser un pico que se deshace.
* **Falta** repetirlo con la lluvia como empujón, que el diseño prometía. La cuenta con toneladas ocupa su lugar y es más débil.

### La lluvia: «no se ve», que no es «no hay»

Que llueva de más en el campo no mueve, a la vista, lo que cada provincia manda a Lima, ni lo que Lima recibe, ni el precio al por mayor. Otro programa da lo mismo que Efectos (−5,4 contra −5,2 % en la papa). Pero solo se habría
visto algo muy grande: 23 % menos de papa o 20 % menos de toneladas. La pantalla no puede decir que la lluvia no importa.

### Por qué «lo usual» de un precio es una mediana, y sin inflación

En la última semana de diciembre la papa blanca costó S/ 1,07, 2,31, 1,36, 0,92 y 0,74 de 2021 a 2025. Un año caro levanta el promedio, así que va la mediana. Y desde diciembre de 2021 todo subió 23 % en Lima (IPC del BCRP, hasta noviembre de 2026):
en soles de cada año la papa cuesta 3,8 veces lo usual; en soles de hoy, unas 3. En el limón cambia la noticia: «18 % más que lo usual» pasa a ser «lo usual».

### Por qué «lo usual» de las toneladas lleva el crecimiento, y uno solo para todos

A Lima llega cada año más comida: de mayo de 2023 a junio de 2026 los cinco alimentos llegaron 6,5 % por encima del promedio de los cinco años anteriores, y una escasez se veía más chica de lo que era. Con un solo crecimiento, el de
la mitad de 77 alimentos, el error baja de 10,7 a 9,2 %, y en los cinco. Uno por alimento parecía mejor y se descartó: tras la caída del limón en 2023, al limón normal de 2024 lo mostraba «16 % sobre lo usual». **Lo que se paga:** la
papa crece más que el resto, así que su escasez se ve 3 o 4 puntos más chica de lo que puede ser.

## Fuentes rotas y años extremos

Cada fuente se rompe de nueve formas: se detiene, repite, llega tarde, cambia de unidad, pierde lugares, cambia de nombre o vuelve revisada. El modelo tiene que avisar o casi no cambiar
(`aguanta`). Y lo de hoy se compara con lo que el ajuste vio, también acumulado en 4, 8 y 12 semanas: fuera de eso no hay escenario (`fuera_de_lo_visto`).

## Lo que esto no resuelve

* **Todos conocen diciembre de 2026.** La única prueba a ciegas son los pronósticos que se guardan cada lunes desde el 4 de enero de 2027.
* **Partir los años tiene un costo.** Una mejora chica se ve algo menos que usando todas las semanas ([Diebold](https://www.nber.org/papers/w18391.pdf)). Se prefiere porque lo otro solo vale si se cuenta cada intento.
* **Dos crisis, una a cada lado.** Nadie puede demostrar cómo irá en la próxima.
* **El 5 %, el tercio y los ocho episodios son criterio**, fijado antes de ver resultados.
* **La regla de la ventaja aprueba de más** hasta 6 de cada 100 veces, en el peor caso que se probó (un solo finalista y errores que duran semanas); lo prometido eran 5.

Las pruebas están en `python/tests/test_cadenas_validacion.py` y necesitan `numpy`: sin él se saltan, y una prueba saltada no es una prueba que pasó.
