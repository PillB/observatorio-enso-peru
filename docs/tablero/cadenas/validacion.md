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

**Nadie ve el futuro.** Todo lo publicado el día del pronóstico o después se cambia por ruido, y parte se borra. El pronóstico tiene que salir
igual hasta el último decimal (`mira_adelante`). Atrapa cinco trampas distintas: cortar por la fecha del dato y no por la de su publicación, mirar una
semana adelante, medir la variación con la serie entera, contar las filas que faltan y mover solo el último decimal.

## Efectos

Un pronóstico bueno no dice qué causa qué. Para escribir que algo «sube» o «baja» otra cosa hacen falta las siete primeras, y que la octava no falle:

1. **Ocho episodios separados o más.** De cuatro a siete, «suele ir con». Doce semanas de un mismo bloqueo son un caso.
2. **Antes de la causa no pasa nada.** El promedio de las seis semanas de antes es menos de un tercio del efecto, su rango deja fuera el efecto completo y
   ninguna sobresale. «No es significativo» no basta. Pasan entre 87 y 95 de cada 100 efectos verdaderos, y como mucho 21 de los que ya venían subiendo. La
   cuenta no puede llevar los rezagos del resultado de esas mismas semanas: las fija en cero y la prueba no falla nunca.
3. **Lo que no debe moverse no se mueve**, con la misma regla.
4. **Al azar no sale.** Se reparte la causa de otra forma, siempre con historias enteras: la lluvia de otras campañas con su mapa
   ([Cooperman 2017](https://www.cambridge.org/core/journals/political-analysis/article/randomization-inference-with-rainfall-data-using-historical-weather-patterns-for-variance-estimation/2F86BE9EB79FDFF9FF97C8C5CC4A2ED3)), o los cierres de otro origen. Barajar semanas sueltas encuentra efectos falsos entre 27 y 82 de cada 100 veces, en vez de 5.
5. **No depende de un caso.** Quitar un episodio, un año o un lugar no cambia el signo ni se lleva más de la mitad.
6. **Dos caminos, una respuesta.** Dos formas de calcularlo, y dos fuentes para la causa, dan rangos que se tocan.
7. **Se corrige por todos los enlaces probados**, también por los que se dejaron de lado (`holm`).
8. **2026 no lo desmiente.** Se calcula sin 2026 y se mira qué pasó ese año (`replica`). Si cae fuera del rango, no se llama efecto. Si cae dentro pero «no hay efecto»
   erraba menos, no dice nada: el efecto se queda y la pantalla dice que 2026 no lo confirma. Así se pierden 5 de cada 100 efectos verdaderos; pedir que siempre se confirme perdería entre 9 y 35.
   Solo detiene entre 13 y 84 de cada 100 falsos, más cuanto más grande parecía el efecto: por eso va al final y no reemplaza a las otras.

Aparte se publica qué tan fuerte tendría que ser una causa escondida para borrar el efecto. Eso informa y no aprueba.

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
