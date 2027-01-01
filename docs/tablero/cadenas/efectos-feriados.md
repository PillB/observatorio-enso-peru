# E11 · Cuánto menos llega a Lima en la semana de un feriado

**La pregunta la escribió Métodos y la aprobó Validación** (1 de enero de 2027, 00:31 de Lima, con cuatro cambios que ya están aquí). Esta página se guardó **antes de cruzar un solo feriado con lo que llegó**.

**Para qué sirve.** La Panamericana Sur se cortó en la semana de Navidad. Sin esta cifra no se puede decir cuánto de lo que faltó es por la vía y cuánto por el feriado, y cada fin de año parecerá una emergencia.

**Lo que ya se sabía al escribirla:** de 42 caídas de 15 % o más, 17 empiezan en semana de feriado, y por azar serían unas 8. El signo no es una sorpresa; el tamaño no se vio. Por eso la prueba es de dos lados.

## La pregunta

**Una cifra:** cuánto cambia, en %, lo que llega de papa, cebolla, limón, tomate y zanahoria la semana de un feriado, contra las semanas libres de alrededor. Cada alimento pesa lo mismo, y después cada feriado.

| | Se decide así |
|---|---|
| Feriados | Los 16 nacionales, cada uno desde su ley. Sin los «días no laborables», que obligan solo al Estado |
| Semana de feriado | La que trae uno o más **de lunes a sábado** |
| Feriado en domingo | No entra en ningún lado, ni en la vara: el domingo también es día de mercado |
| Semana libre | Sin feriado ningún día, y sin feriado de lunes a sábado en la de antes ni en la de después |
| La vara | Las 2 semanas libres más cercanas de antes y las 2 de después, a 6 o menos. Si falta un lado, ese feriado no entra |
| Años | Del 7 de enero de 2019 al 28 de diciembre de 2025, sin la cuarentena de 2020 |
| Cuántos | 66 semanas de feriado, 59 con vara, 32 separadas por 4 semanas o más. Se vería desde cerca de 6 % |

## Las pruebas

| | Qué se pide |
|---|---|
| E1 | 8 casos separados o más |
| E2 | Las semanas libres de antes y las de después se parecen: su diferencia es menos de un tercio del efecto. La semana anterior **puede** moverse, porque un feriado se sabe de antemano |
| E3 | La misma época sin feriado, 14 semanas, se mueve menos de un tercio, y su rango deja fuera el efecto: 7 de junio de 2019, 2021, 2022 y 2023 y 9 de diciembre de 2019, antes de sus leyes, y las 9 semanas libres en que Semana Santa cayó otro año |
| E4 | 9 999 calendarios falsos en semanas libres. Con las dos preguntas nuevas decide «se ve»; para `efecto` tiene que pasar también contando las ocho de antes |
| E5 | Nunca cambia de signo sin una clase de feriado, un año o un alimento |
| E6 | Contra lo normal del mes, calculado sin semanas de feriado, sale algo dentro del rango |
| E7 | Igual sin el paro de noviembre de 2022 a febrero de 2023 |
| E8 | 2026, cerrado: lo abre Validación una vez. Navidad de 2026 no entra, porque es la que se quiere leer |

**El rango** es el más ancho entre el sorteo y el remuestreo de casos. Manda el sorteo: varios feriados comparten vara, y remuestrear diría «hay efecto» 16 de cada 100 veces donde no hay nada.
Cada calendario falso se queda con cerca de la mitad de los casos, así que el rango sale más ancho de lo justo.

## Lo que no alcanza a separar

* **Fin de año.** Navidad y Año Nuevo caen siempre en las mismas semanas, y no hay una Navidad sin feriado. Si en diciembre llega más por la fiesta, la cifra se corre hasta 3 puntos. Por eso va aparte, y la principal también sin él.
* En los feriados **el mercado sí informa**: de 59 con fecha fija entre lunes y sábado no falta el dato de ninguno. Una caída no sale de un día sin informar.

## Navidad de 2026: qué se dirá en cada caso

Se mira después de cerrar la cifra principal, **solo contra las dos semanas libres de antes**, como las seis Navidades que cayeron de lunes a sábado: 2019, 2020, 2021, 2023, 2024 y 2025.

| Qué salga | Qué se dice |
|---|---|
| El feriado no se ve | «Lo que llegó de menos en Navidad no se le puede cargar al feriado», y que uno de menos de 6 % se nos escaparía |
| Se ve, y 2026 cae dentro de las seis | «En la semana de Navidad suele llegar X % menos. Este año, Y %: cabe en lo de siempre» |
| Se ve, y 2026 cae por debajo de las seis | «Este año faltó más que en cualquiera de las seis Navidades anteriores». **No se dice que sea la vía** |
| 2026 cae por encima | «Llegó más que en las seis Navidades anteriores» |

Por puro azar, 2026 quedaría por debajo de las seis 1 de cada 7 veces: la frase va siempre con «de las seis».

La cuenta: `python/enso/cadenas/efectos_feriados.py`. Las fechas se compararon una por una con el programa de Métodos: los mismos 66, 59 y 32.

---

# Qué salió

**Abierto una vez, el 1 de enero a las 00:37.** La semana de un feriado llega **3,1 % menos** (80 %: −5,8 a −0,3; 95 %: **−7,4 a 1,2**), en 59 semanas de feriado, 32 separadas. De 9 999 calendarios falsos, 10 de cada 100 dan algo así: **no se ve**.

| Prueba | Qué salió | ¿Pasa? |
|---|---|---|
| E1 | 32 casos separados | Sí |
| E2 | Las libres de antes traen 1,1 % menos que las de después: más de un tercio de 3,1 | No |
| E3 | La misma época sin feriado: +1,2 % (−5,5 a 7,9), y ese rango no deja fuera el −3,1 | No |
| E4 | p = 0,10 | No |
| E5 | Sin cada clase, año o alimento, entre −3,9 y −1,1 | Sí |
| E6 | Contra lo normal del mes, −3,5 % | Sí |
| E7 | Sin el paro de 2022 y 2023, −3,1 % | Sí |

* **Qué descarta:** que, en promedio, un feriado quite más de 7,4 % de la semana. Un día de mercado de siete son 14 %: lo que no entra ese día **entra casi todo en los otros**.
* La semana siguiente llega 2,4 % más, y las tres juntas dan −0,4 %. Uno o dos días de feriado, lo mismo (−3,2 y −2,9).
