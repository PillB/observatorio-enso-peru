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

## Qué espero, escrito antes

* **El precio:** las toneladas ayudan de 0 a 2 %; la lluvia, el diésel y los cierres, nada que se distinga del cero en el promedio.
* **Las toneladas:** los cierres ayudan de 1 a 3 % en las semanas encendidas, a una semana, y casi nada en el promedio. El precio, de 0 a 2 %. La lluvia y el diésel, nada.
* **Qué se mueve primero:** el cierre, en las toneladas de la semana que sigue. En el precio ya se ve el mismo día, así que a una semana queda poco que avisar.
