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
| E8 | 2026, cerrado: lo abre Validación una vez. Navidad de 2026 no entra, porque es la que se quiere leer. **Abierto el 1 de enero de 2027: no cambia nada** ([abajo](#2026-abierto-una-vez)) |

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
| E3 | La misma época sin feriado: +1,2 % (−5,5 a 7,9). Con ese rango no se vería ni un tercio de −3,1 | No dice nada ([D20](efectos-resultados.md#lo-que-se-apartó-del-diseño)) |
| E4 | p = 0,10 | No |
| E5 | Sin cada clase, año o alimento, entre −3,9 y −1,1 | Sí |
| E6 | Contra lo normal del mes, −3,5 % | Sí |
| E7 | Sin el paro de 2022 y 2023, −3,1 % | Sí |

* **Validación lo repitió con su propio programa** y le sale lo mismo: −3,2 en todos, −12,5 en fin de año, −7,2 en Fiestas Patrias y −0,2 en los demás.
* **El «no se ve» descansa en E2, que falla, y en E3, que no alcanza a decir nada; no en E4.** Los calendarios falsos de aquí se quedan con la mitad de los casos. Con todos, como los hizo Validación, el rango es de ±1,8 y p queda por debajo de 0,001. La regla se escribió antes, así que manda.
* **Por eso nunca se escribe «los feriados no bajan nada».** Se escribe que el promedio junta dos cosas: fin de año, con 13 % menos, y 42 semanas en cero.
* **Qué descarta:** que, en promedio, un feriado quite más de 7,4 % de la semana. Un día de mercado de siete son 14 %: lo que no entra ese día **entra casi todo en los otros**.
* La semana siguiente llega 2,4 % más, y las tres juntas dan −0,4 %. Uno o dos días de feriado, lo mismo (−3,2 y −2,9).

## Fin de año sí, y Fiestas Patrias quizá

La pregunta aprobada pedía publicar las clases aparte. El promedio junta dos cosas distintas:

| Clase de feriado | Semanas | Cifra (95 %) | De 999 sorteos con otros tantos falsos |
|---|---|---|---|
| **Fin de año** | 10 | **−12,8 %** (−17,5 a −8,1) | ninguno da algo así |
| Navidad / Año Nuevo | 5 / 5 | −12,3 / −13,3 | ninguno, en las dos |
| Fiestas Patrias | 7 | −7,3 % (−12,4 a −2,1) | 1 de cada 100 |
| **Todos los demás juntos** | 42 | **−0,1 %** (−4,4 a 4,3) | 81 de cada 100 |

* **Son 13 clases miradas a la vez.** Corrigiendo por eso, fin de año queda (1 de cada 100) y Fiestas Patrias no.
* **Fin de año se describe y no lleva palabra propia** (Validación, 1 de enero). Es grande y real, pero es la temporada. En la pantalla ya trabaja dentro de «lo usual». Fiestas Patrias queda solo en esta página.
* **No se puede llamar efecto del feriado.** En esas semanas siempre hay también fiestas, viajes y otra forma de comprar, y no hay una Navidad sin feriado. Lo que se puede decir es que **en esas semanas suele llegar menos**.
* Por alimento en fin de año: cebolla −23, tomate −12, papa −11, limón −10, zanahoria −7.

## Otra cuenta, por día, dice lo mismo

El hilo de Datos contó aparte, sin ver esta página, cuánto entra al Gran Mercado cada día de feriado contra ese mismo día de la semana sin feriado. Sus fechas y las de aquí coinciden una por una de 2019 a 2027.

| | El día antes | El día | El día después |
|---|---|---|---|
| Navidad | 96 % | **16 %** | 60 % |
| Año Nuevo | 92 % | **10 %** | 37 % |
| Viernes Santo | 97 % | 52 % | 85 % |
| Fiestas Patrias, 28 y 29 de julio | 99 % | 81 y 74 % | 84 % |
| Los demás, sin contar el Jueves Santo | 94 a 108 % | 92 a 104 % | 85 a 105 % |

* **Por eso fin de año baja y los demás no.** Con Navidad se pierde cerca de un día y cuarto de carga. En los demás el mercado trabaja casi igual.
* **Semana Santa no se ve en la semana** (−0,1 %): el miércoles entra 21 % más y el Viernes Santo, la mitad. Lo que cambia es el día, no cuánto llega.
* Mediana de ocho años, de todos los alimentos juntos y de un solo mercado; aquí son cinco alimentos y todos los mayoristas.

## 2026, abierto una vez

Lo abrió Validación el 1 de enero de 2027, con su programa. De las ocho semanas con feriado, seis tienen semanas libres a los dos lados; las del 29 de junio y el 3 de agosto, no. Promedio de los cinco alimentos contra las semanas libres de al lado:

| Semana del lunes | % | Qué feriado |
|---|---|---|
| 29 de diciembre de 2025 | −19,1 | Año Nuevo |
| 27 de julio | −12,5 | Fiestas Patrias |
| 27 de abril | −4,5 | 1 de mayo |
| 30 de marzo | −2,9 | Semana Santa |
| 5 de octubre | −0,9 | Combate de Angamos |
| 20 de julio | +0,7 | Día de la Fuerza Aérea, antes de Fiestas Patrias |

Lo que se escribió antes de abrirlo: solo un −8 o peor, o un +8 o más, en los feriados corrientes cambiaría algo. El 30 de marzo, el 27 de abril y el 5 de octubre dan **−2,8**; con el 20 de julio, −1,9. Sigue en «no se ve», fin de año y Fiestas Patrias siguen siendo los que bajan, y 2026 **ya está gastado**: no puede confirmar otra pregunta sobre feriados.

## Navidad de 2026

Se miró después de escribir la cifra principal. Contra las dos semanas libres de antes, que caen en la segunda mitad de noviembre:

| | 2026 | Las seis anteriores: la del medio | La que menos y la que más bajó |
|---|---|---|---|
| **Los cinco, en toneladas** | **−14,6 %** | −9,2 % | −5,0 a −12,2 |
| **Papa** | **−21,2 %** | −9,8 % | −4,5 a −11,9 |
| Cebolla | −25,1 % | −19,7 % | −12,9 a −49,6 |
| Tomate | −25,7 % | −10,8 % | +0,2 a −29,2 |
| Limón | +3,1 % | −4,3 % | +14,5 a −18,4 |
| Zanahoria | +23,7 % | +10,8 % | +34,4 a −2,1 |

* **La papa es lo que se sale.** Llegó 21 % menos, casi el doble que en la peor de las seis, y son 9 707 toneladas: la Navidad con menos papa desde 2019.
* **El total se sale por poco, y depende de contra qué se mire.** Contra las cuatro semanas anteriores da −17,0, y en 2023 fue −18,7: ahí cabe en lo de siempre. La papa se sale de las dos maneras (−20,8 contra −14,8 la peor).
* La cebolla bajó lo de otras Navidades. Su caso se sigue aparte, contra los mismos días de otros años.
* **Lo que falta de papa es la de los valles de Lima, y no es ni el feriado ni la Panamericana Sur.** Toneladas de la semana de Navidad, por origen:

| | Región Lima | Huánuco, Junín y Pasco | Los demás |
|---|---|---|---|
| Las seis anteriores | 3 212 a 4 199 | 6 179 a 8 234 | 347 a 1 907 |
| **2026** | **246** | 7 823 | 1 638 |

  La sierra central mandó lo de siempre. Los valles de Lima ya venían bajando desde mediados de noviembre: 2 741, 2 730, 2 215, 1 279, 522 y 246 por semana, cuando suelen estar cerca de 5 000. Esto ya se sabía al escribir
  [E10](efectos.md): de ahí salió esa pregunta, y por eso 2026 no puede confirmar su causa. Son envíos declarados por origen.
* Con seis Navidades, 2026 quedaría por debajo de todas 1 de cada 7 veces por puro azar, y se miran cinco alimentos.
* **Puede cambiar:** la fuente corrige toneladas hasta cuatro semanas después.

**Lo que la tabla de arriba no previó.** Decía qué escribir si «el feriado no se ve»: que lo de Navidad no se le puede cargar al feriado. Sería falso: el promedio no se ve, pero en fin de año sí llega menos.

## Qué se dice en la pantalla

Validación pidió **una sola vara**: la pantalla ya compara la Navidad con las cinco anteriores, llevadas al tamaño de ahora (`lecturas.md`). Con dos varas, la misma papa saldría −21 y −28. Las seis Navidades contra noviembre, desde 2019 y sin la de
2022, que cayó domingo, quedan aquí como apoyo.

| Contra lo usual en Navidad | 2026 | Quitando una de las cinco | ¿Menos que en todas desde 2019? |
|---|---|---|---|
| **Papa** | **−28 %** | −27 a −29 | Sí: 9 707 t; la que menos, 10 596 |
| **Tomate** | **−18 %** | −13 a −20 | Sí, por poco: 1 512 t contra 1 546 |
| Cebolla | −25 % | **−11** a −32 | **No**: en 2023 llegaron 2 247 t, y ahora 3 152 |
| Zanahoria | −11 % | −9 a −13 | No |
| Limón | +16 % | 8 a 20 | No |

* **El 25 % de la cebolla sale de un solo año.** En la Navidad de 2022 llegaron 6 464 t, después de 3 014 la semana anterior, cuando se levantaba un paro. Sin ese año es 11 %.
* **El récord va solo con la papa.** El del tomate cuelga de 34 toneladas, y la fuente corrige hasta cuatro semanas después.

**La frase, firmada por Validación el 1 de enero:** «En Navidad siempre llega menos. En la de 2026 faltó además papa: 28 % menos que en otras Navidades, y la menor cantidad desde 2019. De tomate llegó 18 % menos».
(Decía «este año»; en enero ya no es cierto. Solo cambió eso.) Se muestra hasta que Navidad sale de las cuatro semanas de la pantalla: con datos hasta el 17 de enero de 2027.

La escribe el programa con las cifras del día (`frase_de_navidad`), porque pueden moverse hasta el 24 de enero:

* Un alimento se nombra si ninguna Navidad desde 2019 trajo claramente menos: 3 %, que es lo que llega a corregir la fuente.
* Se dice «la menor cantidad» solo si queda 3 % o más por debajo de todas. La papa tiene 8 %.
* Si una corrección deja a la papa sin ese margen, **la frase no sale**: no hay otra firmada.
