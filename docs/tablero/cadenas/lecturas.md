# «Cómo se conecta»: lo que la pantalla no dice y hay que saber

La pantalla muestra solo lo que está medido, con su fecha, su unidad, su fuente y qué es «lo usual». Lo que falta medir, lo que no pasó una prueba y lo que no se
puede concluir va aquí. Un test revisa que ninguno de esos textos vuelva a la pantalla (`tablero-cadenas-origen.test.mjs`, «ningún texto de la pantalla habla de
cómo se hizo»).

## «¿De dónde dejó de llegar?»

* **No dice por qué llegó menos.** Es una resta entre lo que mandó cada lugar y lo que suele mandar en esa época. Tampoco dice cuánto del precio se debe a lo que
  llegó: ese enlace todavía no está medido.
* **«Mientras tanto»** pone al lado el calor, las vías cortadas y el diésel de esas semanas. No llevan flecha, ni pregunta, ni entran por un tubo, porque su efecto
  en este alimento no está medido. Las hipótesis están en `enlaces[].motivo` del documento. La lluvia en los valles de origen no sale: su fuente no está conectada.
* **El lugar** es desde donde se despachó la carga. Casi siempre es donde se cosechó, no siempre.
* **El camino** de cada lugar a Lima es el más rápido en el mapa de carreteras. Nadie anotó por dónde va cada camión. Una vía cortada no es un camión detenido: puede
  haber pase por horas, o carga que salió antes. Por eso la compuerta dice qué parte de lo usual tiene una vía cortada, nunca cuánto dejó de llegar.
* **Un reporte de vías con más de tres días** no cierra ninguna compuerta. La pantalla dice solo de qué fecha es el último.
* **Lo usual** es un promedio en toneladas y una mediana en precios, de las mismas cinco semanas de los cinco años anteriores. Los precios de cada año
  se llevan a soles de la semana que se compara, con el índice de precios al consumidor de Lima (BCRP, PN38705PM; no el de alimentos, que tiene la papa adentro). Sin eso, la
  papa saldría en 3,8 veces lo usual y son 3. El índice sale un mes después: mientras tanto vale el último. El precio de hoy y la línea de dos años van en lo que se pagó.
* **Las toneladas usuales crecen con Lima.** El promedio de cinco años cubre la época y no la tendencia: de mayo de 2023 a junio de 2026 una semana cualquiera de los cinco salía 6,5 %
  por encima, y una escasez parecía menor. Se corrige con **un solo crecimiento para todos** (`crecimiento.py`): la mediana, entre 77 alimentos, de cuánto creció lo que llegó en
  las 52 semanas que terminan 26 antes contra esas mismas de los cinco años anteriores. El 21 de diciembre de 2026 es 4 %. Los lugares crecen igual y siguen sumando el total.
  * **Por qué no uno por alimento.** Toma por nuevo nivel un mal año del propio alimento: el limón de 2024, normal después del 2023, salía 16 % por encima. El error de los cinco:
    10,7 % sin corregir, 9,7 con el de cada uno y 9,2 con el de todos, que además gana en los cinco.
  * **Lo que cuesta.** La papa crece más que el resto: su escasez se ve 3 o 4 puntos menor de lo que puede ser. Para un alimento fuera de los cinco hay que volver a mirarlo.
  * **El piso.** Nunca menos que la tendencia de todos los años. Si la emergencia dura un año más, lo que llega de menos no se vuelve lo usual. Un cambio de más de dos años, sí.
  * **En los precios no se hace:** las dos correcciones que se probaron subían el error.
* **`atras`** son las mismas semanas de los años anteriores, en las toneladas que llegaron, sin corregir. Es para ver si un lugar manda cada año más o menos.
* **«Sin pronóstico»** sale cuando el del documento no es publicable. El motivo queda en `pronosticos[].motivo`.
* **La franja de lo que viene** no es de un modelo: su centro repite el último precio. Dice cuántas veces de cada cien acertó y cómo le va en las últimas semanas.

## Del mercado mayorista al puesto

* **S/ 1 al por mayor suele ser S/ 1,06 en el puesto a las tres semanas** ([efectos-resultados.md](efectos-resultados.md), E7). El rango de 0,72 a 1,40 es el del
  promedio de siete años y cinco alimentos, no el de un caso.
* **Un caso se aparta mucho más.** En las alzas de 15 % o más en cuatro semanas (2019-2025, cinco alimentos, visitas que se traslapan), el puesto había subido entre
  −0,26 y 1,95 soles por cada sol en 8 de cada 10 visitas.
* **Lo que falta pasar no avisa de lo que viene.** La diferencia entre lo que subió el mayorista y lo que subió el puesto explica cerca de 1 % de lo que hace el
  puesto en las tres semanas siguientes. Es una cuenta exploratoria del diseño, no un resultado firmado.
* **Los dos precios no se restan.** No son de la misma variedad ni de los mismos días, y la diferencia no es la ganancia de nadie.
