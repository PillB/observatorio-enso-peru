# Cuando se cierra la vía, ¿cuánta comida deja de llegar esos días, y se recupera después?

Efectos, 2 de enero de 2027. **Esta parte se escribió y se subió antes de mirar ninguna tonelada alrededor de un cierre verdadero.** Lo que salga va abajo, y lo de arriba no se toca.

## Por qué otra vez, si ya se midió

Por semana no se ve: −12 % de lo que manda ese origen, entre −35 y +11 ([resultados](efectos-resultados.md)). Pero casi ningún cierre dura una semana. Si un camión llega dos días tarde, la semana no lo muestra. Lo que
llega al Gran Mercado Mayorista está **por día y por provincia**, y el cierre tiene su fecha. Es otra medida, más fina, y no la misma repetida hasta que salga.

**Lo que ya sabía al escribir esto:** por semana, lo de arriba; con derrumbes, de cada 100 toneladas llegan 102 (±6); y en las semanas de un cierre por protesta llegó 6,5 % menos a Lima, que era casi todo el
[bloqueo del sur](efectos-cierre-y-pronostico.md). Ninguna cifra por día.

## Qué se mide

* **El cierre:** una vía nacional interrumpida del todo, con su fecha, de Provías. Dos preguntas aparte: por **protesta** y por **la naturaleza** (derrumbe, huaico, río).
* **El caso:** una provincia que manda comida fresca a Lima y cuya ruta usual pasa por esa vía en esa provincia. Solo si en los 14 días de antes no hubo otro cierre en su ruta. Son 67 provincias y 49 verduras, raíces y frutas frescas, sumadas.
* **La clase de vía:** solo las que no están en concesión. Las otras aparecen en Provías recién en febrero de 2023; juntas harían de dos clases de cierre una sola. Van aparte.
* **Lo usual:** lo que esa provincia mandó ese mismo día de la semana, de dos a nueve semanas antes, por cómo les fue ese día a las provincias con la vía abierta. Así un feriado o un paro de todo el país no cuenta como cierre.
  Una provincia no sirve para eso desde una semana antes de su cierre hasta 13 días después.
* **La cifra que decide:** de cada 100 toneladas usuales, cuántas faltan en los **días 1 a 3** después de empezar. El día 0 no entra: los camiones de esa madrugada ya habían pasado.
* **Lo que acompaña:** los días 4 a 13 (¿llega después lo que faltó?) y la suma de los 14 días, en días de lo que suele mandar.
* **Fechas falsas:** los cierres de otras campañas enteras, de julio a junio, con su mapa y su día de la semana. Mil veces. A la cifra se le resta la media de las falsas.
* **Años:** de mediados de marzo de 2019 a diciembre de 2023. De 2024 en adelante no se mira nada: eso es para Validación.

## Cuántos hay, y qué se alcanza a ver

Contado con fechas falsas, sin mirar las verdaderas.

| | Protesta | Naturaleza |
|---|---|---|
| Casos (provincia y fecha) | 357 | 207 |
| Fechas distintas | 69 | 72 |
| Episodios, separados por más de cuatro semanas | 17 | 17 |
| **Se vería 8 de cada 10 veces, en los días 1 a 3, desde** | **10 %** | **9 %** |
| En los días 4 a 13 | 9 % | 7 % |
| En la suma de 14 días | 1,1 días | 1 día |

Por semana, con las mismas protestas, hacía falta cerca de 33 %. **La provincia de Arequipa pesa 35 de cada 100** en la cuenta de las protestas: por eso hay una condición para ella.

**Las fechas falsas.** Con seis campañas que llenar y ocho de donde sacar, sin que ninguna quede en su lugar, hay 9 403 repartos distintos. Ojo: salen de solo ocho campañas, así que se parecen entre sí.

**Los 17 episodios no pesan igual:** equivalen a 6,8 en protestas y 6,1 en la naturaleza, porque el mayor pone 24 y 31 de cada 100.

**El programa devuelve lo que se le pone.** Con fechas falsas y un golpe inventado de 60 % menos los días 1 y 2 y 30 % más los días 4 a 6, devuelve 37 a 39 % menos en los días 1 a 3, 0 en los de antes y 9 % más en los días 4 a 13.
Si todo el país manda la mitad un día, la cifra se mueve cerca de 1 punto.

## Qué es pasar y qué es fallar

Cada una de las dos preguntas **pasa** si, en los días 1 a 3, supera a 97,5 de cada 100 fechas falsas (son dos preguntas) **y** cumple las cinco:

1. En los siete días de antes falta menos de la mitad. Si no, ya venía bajando.
2. Sin cada uno de los episodios, uno por uno, conserva el signo y es más de la mitad. Un solo episodio que pesa mucho, como el bloqueo del sur, no basta.
3. Sin Arequipa, conserva el signo y es más de la mitad.
4. Sin los casos en que también hubo cerca un cierre de la otra causa o en una vía en concesión, conserva el signo. Cerca es de dos semanas antes a 13 días después.
5. Sin dividir por las demás provincias, conserva el signo y es más de la mitad. Si se cierra una vía, Lima compra más de las otras, y dividir por ellas haría ver la falta más grande de lo que es.

**Falla** si no las supera: se escribe el rango y desde cuánto se habría visto, nunca «no pasa nada».

Si pasa, los días 4 a 13 dicen cómo termina:

* **«Llega tarde»**, si en los días 4 a 13 llega de más y supera a 95 de cada 100 fechas falsas.
* **«No llega»**, si la suma de 14 días es menor que cero y supera a 95 de cada 100.
* **«No se sabe»**, en lo demás.

**No va a la página aunque pase.** Es un hallazgo de 2019 a 2023.

## La prueba de Validación, escrita también antes

Validación guarda los cierres de enero de 2024 a agosto de 2026 y los abre **una vez, con su propio programa**, y solo la pregunta que pase aquí. Lo que pide: el mismo signo, superar a 95 de cada 100 fechas falsas y
cumplir las condiciones 1, 3 y 5. Los días 4 a 13 se leen solo si pasan los días 1 a 3. Si aquí no pasa, esos años siguen cerrados.

| De 2024 a agosto de 2026, solo fechas | Protesta | Naturaleza |
|---|---|---|
| Sin concesión, los que deciden | 69 casos, 20 fechas | 219 casos, 64 fechas |
| En concesión, aparte y como algo nuevo | 16 casos, 1 fecha | 48 casos, 13 fechas |

**Lo que esa prueba alcanza a ver:** con 20 fechas de protesta y no 69, cerca de 18 %; en la naturaleza, cerca de 10 %. Un «no se ve» allí no querrá decir que lo de aquí era falso.

Si pasa las dos veces, es un `efecto` de los cierres como los que hubo, en los días que siguen, sobre lo que manda una provincia. **No dice nada del precio en Lima.**

## Lo que no puede decir

* Nadie sabe cuántas horas duró cada cierre, ni si el camión dio la vuelta. La cifra es la de un cierre **como los que hubo**, no la de uno de una semana.
* Casi toda la Panamericana y la Carretera Central están en concesión. Sus cierres de antes de febrero de 2023 no están en Provías y se cuentan como vía abierta: eso acerca la cifra a cero.
* La ruta es la usual de un mapa, no la que alguien vio.

## Qué cambió antes de abrir

* **Lo pidió Métodos, con golpes inventados:** la condición 2 solo miraba el signo, y un único episodio fuerte la pasaba de 52 a 60 veces de 100. Ahora pasa de 2 a 17. Un golpe parejo de 10 % pasa todo de 81 a 83 veces
  de 100.
* **También lo pidió Métodos:** escribir al lado, sin que decida, la cifra de los cierres en **otra** provincia (292 de 357 casos en protestas, 165 de 207 en la naturaleza). Si el cierre es donde se siembra, quien protesta
  puede ser el mismo agricultor, y la misma lluvia no deja cosechar. Si ahí no queda más de la mitad, se dirá «en los días de una protesta» y no «por el cierre».
* **Lo pidió Validación:** la condición 5, las vías en concesión aparte, el número de repartos y su propia prueba.
* **Lo encontraron las pruebas del programa:** la provincia que está por cerrarse contaba entre las abiertas, y eso achicaba la caída «de antes». Y tres alimentos de la lista no se llaman así en el archivo del mercado.

Programa: `python -m enso.cadenas.efectos_por_dia DATOS`. Sin más, dice qué se vería y no mira ningún cierre verdadero.

# Lo que salió

Abierto una vez, el 2 de enero de 2027, a las 01:37 de Lima, después de subir lo de arriba (`37462918e`) y de contestar los dos ataques.

| En los días 1 a 3 después del cierre | Protesta | Naturaleza |
|---|---|---|
| **Falta, de cada 100 toneladas usuales** | **20** (13 a 25) | 2 (−4 a 8) |
| Supera a, de cada 100 fechas falsas | 100 | 46 |
| En los siete días de antes | 2 (−3 a 7) | 0 |
| Sin cada episodio, uno por uno | 14 a 23 | −2 a 4 |
| Sin Arequipa | 16 | 2 |
| Sin otros cierres cerca | 20 | 1 |
| Sin dividir por las demás provincias | 30 | 2 |
| Solo cierres en otra provincia (no decide) | 26, con 277 casos | 7, con 160 casos |
| En los días 4 a 13 | faltan 5 (−1 a 10) | nada |
| En los 14 días | **falta lo de 1,2 días** (0,4 a 1,7) | nada |
| **Con la regla** | **Pasa. «No llega»** | **No pasa** |

**Protesta: pasa las cinco.** De cada 100 toneladas que esas provincias suelen mandar, en los tres días siguientes dejan de llegar 20, y después no llegan de más. Como queda más de la mitad cuando el cierre es en otra provincia,
se puede decir «por el cierre» y no solo «en los días de una protesta».

**Derrumbes, huaicos y ríos: no se ve, y una falta de más de 9 de cada 100 se habría visto.** No quiere decir que un huaico no importe: los de las vías en concesión, como la Carretera Central en 2017, no están aquí.

## Lo que se atacó después, sin que la regla lo pidiera

Es exploración: no cambia el veredicto.

| Ataque | Qué sale |
|---|---|
| ¿Es parejo? | **No.** Baja en 12 de 17 episodios. Lo hacen los paros grandes: noviembre de 2020, 48 menos; marzo de 2022, 35; noviembre de 2022, 18. El episodio del medio, 6 |
| ¿Y por año? | 2020 y 2022, mucho; 2019, 6; 2021 y 2023, nada |
| ¿Es el bloqueo del sur? | No. Sin diciembre de 2022 a marzo de 2023 quedan 21 |
| ¿Son pocas provincias? | La del medio, entre 302 casos que suelen mandar algo, pierde 21. Una de cada cinco no manda nada en los tres días |
| Paso restringido y no cerrado | 3. A medio cierre, casi nada |
| Provincias del mismo departamento cuya ruta **no** pasa por el cierre | No bajan (8 más) |
| ¿Cuánto es para Lima entera? | En esos días faltó, de cada 100 toneladas que Lima suele recibir de las provincias, 5 en noviembre de 2020 y 4 en marzo y abril de 2022. En los demás episodios, 1 o menos |
| La otra fuente, la Defensoría, que solo dice la provincia | 2. En la mayoría de sus bloqueos la vía que va a Lima sigue abierta |

**Cómo se dice:** «Cuando una protesta cerró del todo la vía, en los tres días siguientes dejó de llegar a Lima cerca de la quinta parte de lo que mandan las provincias que quedan detrás, y no llegó después». Con dos avisos: es un
promedio de paros muy distintos, y **no es cuánto menos llega a Lima en total**, porque las demás provincias siguen mandando.

**Estado:** hallazgo de 2019 a 2023, sin firma. Espera la prueba única de Validación con 2024 a 2026. No va a la página.
