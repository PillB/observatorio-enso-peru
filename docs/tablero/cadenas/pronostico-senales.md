# Qué señal ayuda a pronosticar, cuándo y a cuántas semanas

**Estado, 1 de enero de 2027: receta escrita antes de ver una sola nota** de un modelo en el precio mayorista o en las toneladas, con o sin estas señales.

## La pregunta

La pantalla «Cómo se conecta» dibuja flechas: la lluvia, los caminos y el diésel hacia lo que llega a Lima, lo que llega hacia el precio. Aquí se mide una cosa de cada flecha: **si saber de dónde viene ayuda a decir lo que
pasará donde llega**, de una a cuatro semanas. Es un problema de predicción. Cuánto sube el precio si se cierra un camino, y si es por eso, lo dice [efectos.md](efectos.md).

[pronostico.md](pronostico.md) prueba las tres causas juntas, que es como irían a un pronóstico. Aquí van de una en una, para saber cuál pone algo.

## Cómo se mide

| Señal | El modelo que la ve | Contra |
|---|---|---|
| La otra mitad del mercado: las toneladas si se pronostica el precio, y el precio si se pronostican las toneladas | `PI` | `P` |
| Lluvia en los campos, del satélite | `PI` más la lluvia | `PI` |
| Cierres totales en la ruta de cada alimento | `PI` más los cierres | `PI` |
| Diésel en Lima | `PI` más el diésel | `PI` |

* **El mismo modelo con y sin la señal,** en los mismos 104 lunes de 2022 y 2023, con los mismos cinco alimentos y el mismo ancho. Lo que mejora es lo que puso la señal.
* **Dos familias que miran distinto,** `lineal` y `arboles`. Son rápidas: una red o un modelo grande por cada señal serían días de cálculo.
* **«Ayuda» quiere decir que mejora en las dos,** con el intervalo de 95 % fuera del cero en las dos, y las cuatro semanas juntas. Son ocho preguntas (cuatro señales, dos destinos): con una sola familia, alguna saldría por azar una de cada
  cinco veces.
* **A cuántas semanas,** de 1 a 4, y **cuándo:** en las semanas en que la señal está encendida y en las demás. Encendida quiere decir que su última semana se aparta de su media del año más que en cuatro de cada cinco
  semanas de ese año. Una causa que solo importa en las crisis no se ve en el promedio. Esto describe; no decide.
* **Si una señal ayuda, se prueba con la de otro alimento** (`girada`). Si con la ruta de la cebolla el limón mejora igual, lo que servía no era su ruta. Con el diésel no se puede: hay un solo precio.

**A favor de la lluvia:** hasta setiembre de 2026 se usa la versión final del satélite, que llega tres meses y medio después. Un lunes de verdad solo está la rápida. Si ayuda por poco, no decide.

## Lo mismo, para lo que cuesta comer en cada departamento

Es la pregunta de [pronostico-canasta.md](pronostico-canasta.md): cuánto costarán los básicos de un departamento en las cuatro semanas que siguen contra las cuatro que terminaron. Cuatro señales, una por una, con las mismas dos familias y la misma
regla de «ayuda». Ya se conocen sus notas de 2022 y 2023 sin lluvia, cierres ni diésel; con ellos, ninguna.

| Señal | Qué número entra, por departamento y semana |
|---|---|
| El mayorista de Lima | El que ya mira el modelo. Se compara con `-sin-mayorista` |
| Lluvia en el departamento | Milímetros sobre lo usual de esa semana del año, media de sus provincias (satélite) |
| Cierres totales en el camino a Lima | Los nuevos, de lunes a sábado, en los departamentos que cruza la ruta usual desde su capital. Lima, el Callao y Loreto no tienen: van vacíos |
| Diésel en Lima | El del último mes publicado |

Cada una entra como la última semana, la media de 4 y la de 12, contra su propio año. La prueba con la señal de otro departamento se hace solo con las que ayuden. **Estas señales solo informan:** los modelos que van al examen de los
departamentos ya están elegidos y no las miran.

## Qué espero, escrito antes

* **El precio:** las toneladas ayudan de 0 a 2 %; la lluvia, el diésel y los cierres, nada que se distinga del cero en el promedio.
* **Las toneladas:** los cierres ayudan de 1 a 3 % en las semanas encendidas, a una semana, y casi nada en el promedio. El precio, de 0 a 2 %. La lluvia y el diésel, nada.
* **Qué se mueve primero:** el cierre, en las toneladas de la semana que sigue. En el precio ya se ve el mismo día, así que a una semana queda poco que avisar.
* **Los departamentos:** el mayorista ayuda en las dos familias, de 2 a 5 % (en `arboles` y `junta` ya se vio). Los cierres, de 1 a 3 %, casi todo en las semanas encendidas, porque lo que sale de Lima y lo que llega de otros lados pasa por
  esos caminos. La lluvia, de 0 a 1 %. El diésel, nada: es un solo precio que se mueve poco.
