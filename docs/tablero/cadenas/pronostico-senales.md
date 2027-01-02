# Qué señal ayuda a pronosticar, cuándo y a cuántas semanas

**Estado, 1 de enero de 2027: corrida, y ninguna señal ayuda de forma clara** ([lo que salió](#lo-que-salió-en-2022-y-2023)). La receta se escribió antes de ver una sola nota de un modelo en el precio mayorista o en las toneladas, con o sin
estas señales. La validación pidió cinco cambios, y están puestos: el testigo, que sean dos, los cuatro giros, la
repetición y lo que esta prueba no puede decir. En [lo básico por departamento](#lo-mismo-para-lo-que-cuesta-comer-en-cada-departamento) las notas se vieron antes de tener testigo, y ahí se dice.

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

### El testigo: una señal que sí ayuda

Un «no ayuda» puede ser cierto, o puede ser que la prueba no alcance a ver nada. Por eso corre también una señal que hace trampa (`testigo`): lo que de verdad pasó en las cuatro semanas que siguen, con ruido. Entra por el mismo camino que la
lluvia o los cierres.

* **Son dos, y el ruido de cada uno se decidió antes,** con los lunes de febrero a diciembre de 2021, que no se califican, hasta que `lineal` mejorara lo que se buscaba:

| | `testigo`, cerca de 4 % | `testigo-fino`, cerca de 2 % |
|---|---|---|
| Precio mayorista | 3,5 veces lo que se mueve la respuesta: 3,7 % en promedio de tres sorteos (0,6, 5,2 y 5,2) | 5 veces: 2,1 % (de −0,2 a 3,3) |
| Toneladas | 0,7 veces: 4,2 % (de 3,3 a 5,2) | 1 vez: 2,4 % (de 1,5 a 3,6) |
| Lo básico por departamento | 1,9 veces: 4,1 % (de 1,9 a 5,4) | 2,5 veces, entre 2 (3,6 %) y 3 (1,5 %) |

* **Manda el de 4 %. Si las dos familias no lo ven, ningún «no ayuda» cuenta:** esa señal queda «sin dato». Lo pidió la validación: con rangos de ±2 puntos, las dos familias verían una señal de 2 % en 35 de 100 pruebas, y una de 4 %, en 96. Con el
  de 2 % solo, casi todo habría terminado «sin dato» por azar.
* **El fino no decide nada:** dice qué tan chica es la señal que esta prueba alcanza a ver.
* **Si lo ven, no se dice «no ayuda» sino cuánto podría ayudar:** «si ayuda, es menos de X %», con el borde de arriba del intervalo más alto de las dos.

### ¿Es su ruta, o es cualquier ruta?

Si una señal ayuda, se prueba con la de otro alimento. Cada uno de los cinco lleva la del que está a 1, 2, 3 y 4 lugares (`girada1` a `girada4`), y los que solo enseñan cambian entre ellos. Se compara la suya contra la media de los cuatro giros. Solo si
el intervalo deja fuera el cero en las dos familias se dice que lo que sirve es la ruta **de ese alimento**; si no, «cierres en las rutas a Lima».

Qué tan parecidas son entre los cinco, medido antes de la primera nota, en los 104 lunes y como las mira el modelo:

| Señal | Correlación de los 10 pares | Qué puede decir el giro |
|---|---|---|
| Cierres | De 0,80 a 0,95; media 0,86 | Casi nada: las rutas comparten los mismos tramos. Lo más que se dirá es «cierres en las rutas a Lima» |
| Lluvia | De −0,09 a 0,76; media 0,23 | Bastante |
| La otra mitad del mercado | Las toneladas, al pronosticar el precio: de 0,16 a 0,66; media 0,33. Los precios, al pronosticar las toneladas: de −0,58 a 0,25; media −0,11 | Bastante |
| Diésel | Es un solo precio | Nada. Si ayuda, se prueba corrido 26 semanas o más |

### Después de estas notas

* **Lo que pase en 2022 y 2023 se repite una vez en 2024 a 2026,** lo corre la validación, con la misma regla y las mismas funciones (`tabla_de`). Solo si pasa las dos veces se escribe «ayuda».
* **La lluvia es la versión rápida del satélite,** la que de verdad se conoce un lunes ([pronostico.md](pronostico.md)). Desde el 1 de enero de 2027 hay historia de ella, y se corrió antes de la primera nota.
* **Esta prueba puede agregar a una flecha «ayuda a pronosticar». No puede quitar una flecha ni cambiar su clase,** que es de [efectos.md](efectos.md): un cierre puede bajar lo que llega y no ayudar a pronosticarlo, porque el precio ya lo trae.

## Lo que salió en 2022 y 2023

Cuánto menos falla cada familia con la señal, en %, las cuatro semanas juntas:

| Señal | Precio: `lineal` | Precio: `arboles` | Qué se dice del precio | Toneladas: `lineal` | Toneladas: `arboles` |
|---|---|---|---|---|---|
| La otra mitad del mercado | +0,1 [−0,5 a 0,6] | +0,1 [−0,4 a 0,7] | No se ve; si ayuda, menos de 0,7 | −0,4 [−1,8 a 1,4] | −1,0 [−2,4 a 0,6] |
| Lluvia | −0,1 [−0,4 a 0,2] | +0,4 [−0,2 a 1,1] | No se ve; si ayuda, menos de 1,1 | −0,3 [−0,7 a 0,0] | −0,1 [−0,8 a 0,8] |
| Cierres totales | +0,1 [−0,2 a 0,5] | +0,6 [0,0 a 1,3] | No se ve; si ayuda, menos de 1,3 | −0,6 [−0,9 a −0,3] | −0,1 [−0,6 a 0,5] |
| Diésel | +0,8 [0,1 a 1,7] | +0,1 [−0,5 a 0,6] | No se ve; si ayuda, menos de 1,7 | −1,6 [−3,0 a −0,5] | −2,2 [−3,5 a −1,0] |
| `testigo` | +3,4 [1,1 a 5,4] | +3,2 [0,9 a 5,3] | La prueba lo vio | +2,6 [−2,8 a 8,6] | +4,8 [0,3 a 10,0] |
| `testigo-fino` | +1,1 [−0,3 a 2,6] | +1,1 [0,0 a 2,3] | No lo vio | +3,4 [−1,4 a 9,0] | +4,3 [0,0 a 9,3] |

* **El precio: ninguna se ve.** La prueba sí vio la ayuda de 3 %. No vio la de 1 %, así que de algo tan chico no dice nada.
* **Las toneladas: sin dato.** Una de las dos familias no vio al testigo, y por la regla de arriba ningún «no ayuda» cuenta. Ponerlas no mejoró ningún modelo, y con el diésel los dos fallaron más.
* **Tampoco en las semanas encendidas.** En las 81 con más cierres de lo usual, el precio falló igual (−0,5 y −0,4) y las toneladas, más (−1,9 y −1,3).
* **Una sola familia no basta.** El diésel en `lineal` y los cierres en `arboles` salen apenas sobre cero en el precio. Con ocho preguntas y dos familias, eso es lo que da el azar.
* **No hizo falta** la prueba con la ruta de otro alimento ni repetir nada en 2024 a 2026: eso era para lo que ayudara.
* **Esto no borra ninguna flecha.** Dice que, para pronosticar a cuatro semanas, el precio de hoy ya trae lo que estas señales sabrían decir, o que no alcanza para verlo.

**Contra lo que esperaba:** acerté en el precio. En las toneladas esperaba que los cierres ayudaran de 1 a 3 % a una semana, y salió al revés: −1,2 y −1,3.

## Lo mismo, para lo que cuesta comer en cada departamento

**Estas notas se vieron el 1 de enero de 2027, antes de que la validación pidiera el testigo.** La receta estaba escrita antes de correrlas (`22e60ffa`), y no decía qué hacer si la prueba no alcanzaba a ver.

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

Lo que salió en 2022 y 2023, en %, cuánto menos falla con la señal:

| Señal | `lineal` | `arboles` |
|---|---|---|
| El mayorista de Lima | **+2,6** [1,5 a 4,0] | **+4,9** [3,1 a 7,2] |
| Lluvia, la versión rápida | −2,1 [−3,5 a −1,0] | −0,6 [−2,6 a 1,3] |
| Cierres en el camino a Lima | −2,2 [−4,3 a −0,3] | −0,5 [−3,3 a 1,8] |
| Diésel | +0,5 [−2,8 a 4,2] | +0,9 [−3,8 a 6,1] |
| `testigo` | +12,7 [8,5 a 16,4] | +13,0 [10,3 a 15,3] |
| `testigo-fino` | +9,5 [7,0 a 11,7] | +8,8 [6,2 a 11,2] |

* **El mayorista ayuda,** y en el examen de 2024 a 2026 también: 4,4 % [2,1 a 6,7].
* **Las otras tres no se ven.** Si ayudan, es menos de 1,3 % la lluvia, 1,8 los cierres y 6,1 el diésel. Del diésel casi no se puede decir nada.
* **Los testigos salieron mucho más fuertes de lo que se buscaba:** 13 y 9 %, no 4 y 2. El ruido se puso con 2021, cuando los modelos tenían dos años de historia, y en 2022 y 2023 aprenden mejor a usar la señal. Así que la prueba **ve una ayuda de
  9 %, y no está demostrado que vea una de 4.** Lo que vale es el borde del intervalo de cada señal, que no depende del testigo.
* Con la versión final del satélite la lluvia daba −1,0 y −0,4. Cambia la cifra y no lo que se dice.

## Qué espero, escrito antes

* **El precio:** las toneladas ayudan de 0 a 2 %; la lluvia, el diésel y los cierres, nada que se distinga del cero en el promedio.
* **Las toneladas:** los cierres ayudan de 1 a 3 % en las semanas encendidas, a una semana, y casi nada en el promedio. El precio, de 0 a 2 %. La lluvia y el diésel, nada.
* **Qué se mueve primero:** el cierre, en las toneladas de la semana que sigue. En el precio ya se ve el mismo día, así que a una semana queda poco que avisar.
* **Los departamentos:** el mayorista ayuda en las dos familias, de 2 a 5 % (en `arboles` y `junta` ya se vio). Los cierres, de 1 a 3 %, casi todo en las semanas encendidas, porque lo que sale de Lima y lo que llega de otros lados pasa por
  esos caminos. La lluvia, de 0 a 1 %. El diésel, nada: es un solo precio que se mueve poco.
