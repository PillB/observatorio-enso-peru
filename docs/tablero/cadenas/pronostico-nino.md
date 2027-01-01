# ¿Saber cómo viene El Niño ayuda a pronosticar seis o nueve meses antes?

**No.** Ni dándole a cada modelo el índice de la costa que de verdad hubo le gana a lo usual, en la cosecha, en lo que llega a Lima ni en lo que cuesta la comida. Con la tabla del ENFEN, que sabe menos, tampoco se publica ningún pronóstico a seis o
nueve meses. [Las cifras](#cómo-salió) están abajo.

**Esto no dice que El Niño no haga daño.** Dice que con tres El Niño de historia estos modelos no pueden decir cuánto, tantos meses antes, mejor que una regla simple.

**Las dos frases firmadas por la validación, siempre juntas** (si no caben las dos, ninguna): «Seis o nueve meses antes, ni sabiendo cómo venía El Niño se pudo decir la cosecha o el precio de la comida mejor que con lo usual de cada mes y lo que ya venía
pasando. Eso no quiere decir que El Niño no haga daño.» Repitió las cifras con otro programa y le dan lo mismo hasta el decimal; lo que llega a Lima no lo repitió.

Las reglas se escribieron el 1 de enero de 2027, antes de correrlo con datos de verdad (`a71392a78`). El código es `python/enso/cadenas/pronostico_nino.py`.

## Por qué se pregunta

Este El Niño puede durar hasta mediados de 2027 o más. El ENFEN publica, mes por mes y hasta setiembre, qué tan probable es cada magnitud. Si con esa tabla se pudiera decir cuánto se cosechará, cuánto llegará a Lima o cuánto costará la
comida, habría que mostrarlo. Si no, hay que decir que no.

## Cómo se contesta: primero, con la respuesta en la mano

A cada modelo se le da el índice de la costa (ICEN) **que de verdad hubo** en los meses que siguen. Ninguna tabla del ENFEN puede saber más que eso. Si ni así le gana a lo usual, la tabla tampoco, y no hace falta buscar los comunicados
de hace diez años. **Si alguno gana**, se buscan las tablas que existían cada mes y se repite con ellas, con los mismos límites. Hasta entonces no se publica nada.

Aparte se informa qué pasa sin ningún pronóstico, si el índice se quedara en el último que se conocía.

## Las cuatro preguntas

| Pregunta | Serie | Desde |
|---|---|---|
| Cuánto cuesta la comida fresca en Lima, contra los demás precios | «No subyacente, alimentos» y «sin alimentos», INEI por el BCRP | 1992 |
| Cuánto se cosecha de papa, cebolla, tomate y limón en el país | BCRP, toneladas por mes | 2007 |
| Lo mismo, de los otros 17 cultivos que da el BCRP, **todos, sin escoger** (arroz, mango, uva, plátano, café…) | BCRP | 2007 |
| Cuánto llega a Lima de los cinco alimentos | EMMSA y SIEA | noviembre de 2012 |

**El precio mayorista no se puede preguntar.** No hay precios de 2015 ni de 2016, y los de antes son otra encuesta: no quedaría ningún El Niño del que aprender antes de 2023.

Al primer día de un mes se conocen los precios y lo que llegó hasta el mes anterior, y la cosecha hasta tres meses antes. A **6 y 9 meses** desde enero son junio y setiembre, hasta donde llega la tabla del ENFEN. Cuenta el calor de los cinco meses
que terminan en el que se pronostica. Las cifras son las corregidas después, no las que se leyeron ese día: eso ayuda a los modelos, no a lo usual.

## Contra quién, y con qué

* **Lo usual** es la mediana de ese mes en los cinco años anteriores. Las otras dos reglas simples: lo que se apartaba en los últimos tres meses **sigue** igual, o queda una parte que se aprende (**arrastra**).
* **`recta`**: a lo que arrastra le suma algo por cada grado. **`calido`**: lo mismo, pero el frío no cuenta. **`parecidos`**: le suma lo que pasó en los cinco meses más parecidos en calor, que es como se habla de esto en la calle («va a ser
  como el 98»).
* El calor se mide contra el de los años con que se dice lo usual, y pesa según cuánto suele haber ese mes.

## Qué cuenta como ganar

Se examinan los meses de **2016 y 2017, 2023 y 2024, y 2026 hasta octubre**: 58. Cada mes se aprende solo con lo anterior. No hay nada que escoger antes, así que corre una vez. Un modelo gana una pregunta si, **a los seis meses y también a los nueve**:

1. falla al menos 5 % menos que la regla simple que menos falla en esos mismos meses, y el intervalo de 95 % no toca el cero;
2. no falla más que ella en ninguna de las tres ventanas: un solo El Niño no alcanza;
3. falla menos que con el índice de otros años (70 giros de la serie desde 1950) en 95 de cada 100.

## Qué se alcanzaría a ver

Un «no» puede ser que no haya nada o que no se vea. Por eso se pone a propósito un daño de 2, 5 y 10 % por cada grado en las series de verdad, con el índice de otros años, y se cuenta cuántas veces pasaría. Con daño cero, cuántas pasaría uno que
no sirve.

Ya se sabe, por series inventadas, que es una prueba difícil: con cuatro cultivos, 5 % de ruido y 20 % de daño por grado, `calido` falla la mitad que lo usual, y `parecidos` apenas 15 % menos.

## Cómo salió

Con el índice que de verdad hubo. Un número negativo es que falla **más** que la regla simple. Entre corchetes, el intervalo de 95 %.

| Pregunta | Meses | `recta`, a 6 | a 9 | `calido`, a 6 | a 9 | `parecidos`, a 6 | a 9 |
|---|---|---|---|---|---|---|---|
| Lo que cuesta la comida fresca | 58 | 0,4 [−24 a 14] | 2,8 [−31 a 17] | −3,0 | 0,6 | −0,4 | −2,0 |
| Cosecha de papa, cebolla, tomate y limón | 58 | −5,1 [−12 a 1] | −3,6 [−9 a 2] | −7,7 | −6,7 | −8,2 | −8,0 |
| Cosecha de los otros 17 | 58 | −1,5 [−8 a 4] | −3,4 [−19 a 9] | −7,1 | −6,7 | −7,4 | −10,8 |
| Lo que llega a Lima | 49 | −5,8 [−15 a −1] | −8,7 [−22 a −1] | −11,8 | −14,4 | −2,9 | −3,8 |

* **Ninguno de los 24 llega a 5 %**, y 21 fallan más que la regla simple. Cultivo por cultivo tampoco pasa ninguno de los 21, ni de los cinco que llegan a Lima (esto se miró después).
* **En 2026 el precio de la comida es donde peor les va:** fallan entre 52 y 149 % más que la regla simple. El índice llegó a 5,1 y lo más alto que habían visto era 4,1, en 1997: la recta se dispara.
* **«Va a ser como el 98» tampoco ayuda:** mirar los meses más parecidos falla más que lo usual en las cuatro preguntas.
* **Sin ningún pronóstico**, con el último índice conocido, tampoco gana nadie: lo mejor es 3,9 % en los otros 17, a seis meses [−4 a 11].
* **Lo que llega a Lima empieza en octubre de 2016:** antes no hay tres años con que decir lo usual. De ese El Niño queda poco que aprender.

### Qué se habría visto

De cada 100 veces, en cuántas pasaría algún modelo si cada grado en la costa hiciera este daño en todas las series:

| Daño por grado | Comida | Los cuatro | Los otros 17 | A Lima |
|---|---|---|---|---|
| 0 (uno que no sirve) | 0 | 0 | 0 | 0 |
| 2 % y 5 % | 0 | 0 | 0 | 0 |
| 10 % | 14 | 0 | 0 | 14 |
| 20 % | 43 | 0 | 0 | 21 |
| 30 % | 57 | 36 | 14 | 29 |

**Con esta historia solo se vería un daño enorme, y a veces.** Por eso el «no» es sobre el pronóstico y no sobre el daño. Las filas de 20 y 30 % se agregaron después de ver que con 10 no alcanzaba.

## Lo que se cede

* **Son tres El Niño.** Ninguno fue tan fuerte como este: el índice llegó a 5,1 en octubre de 2026, y desde 2007, cuando empiezan las cosechas, no había pasado de 2,9. Aunque gane, para 2027 estaría diciendo algo de un calor que nunca vio.
* **Son series del país entero.** El daño de una provincia puede perderse en la suma.
* **Cuenta el calor de los cinco meses hasta la cosecha.** Le queda bien a la papa, la cebolla, el tomate y el limón. El mango florece de mayo a agosto y se cosecha de diciembre a marzo: el calor de su floración queda fuera.
  Con el calor de siete a once meses antes, la validación vio que el pronóstico de la **aceituna** falla 27 % menos. Es una de 17 y se miró después: una pista para Agricultura, no un resultado.
* **Solo el calor de la costa.** La lluvia y los cierres de caminos no están: a seis meses nadie los anuncia.
