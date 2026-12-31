# Interrelación: qué hace falta para publicar un pronóstico o un efecto

Las reglas se escribieron el 31 de diciembre de 2026, antes de puntuar ningún modelo y de estimar ningún efecto. Están como código en
`python/tools/cadenas_valida.py`, y quien valida no hace los modelos. **Las cifras de esta página salen de datos inventados (sintéticos)**,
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
| La emergencia de ahora puede frenar un modelo, no aprobarlo | Son pocas semanas y todos ya saben qué pasó |
| Si nadie le gana, se publica el simple con el margen con que suele fallar. Ese margen pasa la misma prueba de la banda | Ayuda más que un espacio vacío. Sin ajustar, la banda de 80 % de repetir el último precio contuvo 73 de cada 100 en 2022 y 2023 (datos reales, cinco alimentos) |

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
