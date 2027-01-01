# ¿Saber cómo viene El Niño ayuda a pronosticar seis o nueve meses antes?

Escrito el 1 de enero de 2027, **antes de correrlo con datos de verdad**. El código es `python/enso/cadenas/pronostico_nino.py`.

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

## Lo que se cede

* **Son tres El Niño.** Ninguno fue tan fuerte como este: el índice llegó a 5,1 en octubre de 2026 y lo más alto desde 2007 había sido la mitad. Aunque gane, para 2027 estaría diciendo algo de un calor que nunca vio.
* **Son series del país entero.** El daño de una provincia puede perderse en la suma.
