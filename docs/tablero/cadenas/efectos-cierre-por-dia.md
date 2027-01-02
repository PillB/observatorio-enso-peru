# Cuando se cierra la vía, ¿cuánta comida deja de llegar esos días, y se recupera después?

Efectos, 2 de enero de 2027. **Esta parte se escribió y se subió antes de mirar ninguna tonelada alrededor de un cierre verdadero.** Lo que salga va abajo, y lo de arriba no se toca.

## Por qué otra vez, si ya se midió

Por semana no se ve: −12 % de lo que manda ese origen, entre −35 y +11 ([resultados](efectos-resultados.md)). Pero casi ningún cierre dura una semana. Si un camión llega dos días tarde, la semana no lo muestra. Lo que
llega al Gran Mercado Mayorista está **por día y por provincia**, y el cierre tiene su fecha. Es otra medida, más fina, y no la misma repetida hasta que salga.

**Lo que ya sabía al escribir esto:** por semana, lo de arriba; con derrumbes, de cada 100 toneladas llegan 102 (±6); y en las semanas de un cierre por protesta llegó 6,5 % menos a Lima, que era casi todo el
[bloqueo del sur](efectos-cierre-y-pronostico.md). Ninguna cifra por día.

## Qué se mide

* **El cierre:** una vía nacional interrumpida del todo, con su fecha, de Provías. Dos preguntas aparte: por **protesta** y por **la naturaleza** (derrumbe, huaico, río).
* **El caso:** una provincia que manda comida fresca a Lima y cuya ruta usual pasa por esa vía en esa provincia. Solo si en los 14 días de antes no hubo otro cierre en su ruta. Son 67 provincias y unos 38 alimentos, sumados.
* **Lo usual:** lo que esa provincia mandó ese mismo día de la semana, de dos a nueve semanas antes, por cómo le fue ese día a las provincias con la vía abierta. Así un feriado o un paro de todo el país no cuenta como cierre.
* **La cifra que decide:** de cada 100 toneladas usuales, cuántas faltan en los **días 1 a 3** después de empezar. El día 0 no entra: los camiones de esa madrugada ya habían pasado.
* **Lo que acompaña:** los días 4 a 13 (¿llega después lo que faltó?) y la suma de los 14 días, en días de lo que suele mandar.
* **Fechas falsas:** los cierres de otras campañas enteras, de julio a junio, con su mapa y su día de la semana. Mil veces. A la cifra se le resta la media de las falsas.
* **Años:** de mediados de marzo de 2019 a diciembre de 2023. De 2024 en adelante no se mira nada: eso es para Validación.

## Cuántos hay, y qué se alcanza a ver

Contado con fechas falsas, sin mirar las verdaderas.

| | Protesta | Naturaleza |
|---|---|---|
| Casos (provincia y fecha) | 355 | 245 |
| Fechas distintas | 69 | 74 |
| Episodios, separados por más de cuatro semanas | 17 | 18 |
| **Se vería 8 de cada 10 veces, en los días 1 a 3, desde** | **9 %** | **15 %** |
| En los días 4 a 13 | 9 % | 15 % |
| En la suma de 14 días | 1,1 días | 1,9 días |
| Casos desde 2024, para la prueba de Validación | 85, en 21 fechas | 227, en 71 fechas |

Por semana, con las mismas protestas, hacía falta cerca de 33 %. **La provincia de Arequipa pesa 36 de cada 100** en la cuenta de las protestas: por eso hay una condición para ella.

**El programa devuelve lo que se le pone.** Con fechas falsas y un golpe inventado de 60 % menos los días 1 y 2 y 30 % más los días 4 a 6, devuelve 37 a 39 % menos en los días 1 a 3, 0 en los de antes y 9 % más en los días 4 a 13.
Si todo el país manda la mitad un día, la cifra se mueve 1,5 puntos.

## Qué es pasar y qué es fallar

Cada una de las dos preguntas **pasa** si, en los días 1 a 3, supera a 97,5 de cada 100 fechas falsas (son dos preguntas) **y** cumple las cuatro:

1. En los siete días de antes falta menos de la mitad. Si no, ya venía bajando.
2. Sin ninguno de los episodios, uno por uno, conserva el signo.
3. Sin Arequipa, conserva el signo y es más de la mitad.
4. Sin los casos en que también hubo un cierre de la otra causa en esos 14 días, conserva el signo.

**Falla** si no las supera: se escribe el rango y desde cuánto se habría visto, nunca «no pasa nada».

Si pasa, los días 4 a 13 dicen cómo termina:

* **«Llega tarde»**, si en los días 4 a 13 llega de más y supera a 95 de cada 100 fechas falsas.
* **«No llega»**, si la suma de 14 días es menor que cero y supera a 95 de cada 100.
* **«No se sabe»**, en lo demás.

**No va a la página aunque pase.** Es un hallazgo de 2019 a 2023. Para decirlo hace falta que Validación lo repita **una vez**, con la misma cuenta, en los cierres de 2024 en adelante.

## Lo que no puede decir

* Nadie sabe cuántas horas duró cada cierre, ni si el camión dio la vuelta. La cifra es la de un cierre **como los que hubo**, no la de uno de una semana.
* Antes de febrero de 2023 Provías no trae las vías en concesión, que son casi toda la Panamericana y la Carretera Central. Un cierre que falta se cuenta como vía abierta, y eso acerca la cifra a cero.
* La ruta es la usual de un mapa, no la que alguien vio.

# Lo que salió

Pendiente.
