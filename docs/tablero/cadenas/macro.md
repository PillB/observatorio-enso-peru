# El Niño y la economía del país

**No se ve.** Con los datos del país desde 1994, ni el PBI, ni el campo, ni la pesca, ni la industria que procesa lo de los dos, ni el precio de la comida se apartan de lo que daría el azar cuando la costa se
calienta. Eso no dice que El Niño no haga daño: una pérdida de PBI del tamaño que cuenta el Banco Central casi nunca la vería esta prueba.
Con toda la historia, un PBI que se queda 5 % más abajo durante todo un segundo año no cuadra con estos datos. Uno que toca el 5 % solo en su peor momento no se puede descartar. Sin 1997-98, ninguno de los dos.

**La validación repitió con su propio programa el efecto y la potencia, y los firmó para documentos, no para la pantalla** (1 de enero de 2027, hora de Lima). Le da lo mismo: PBI de −0,2 [−2,1 a 1,6] ese año y −0,8 [−3,2 a 1,6] al terminar el segundo,
con p de 0,83. La frase sobre el 5 % es la suya; la mía decía de más. También firmó, como cuenta y solo para documentos, la tabla de insumo y producto. Y repitió lo de los El Niño de antes de 1994, que sigue parado, y lo que rompe, firmado como cuenta.

Código: `python/enso/cadenas/macro_*.py` y `python/tools/cadenas_macro.py`. Nada de esto está en la pantalla.

## Qué se pregunta

Dos cosas que no se mezclan:

* **Efecto.** Con un grado más en la costa, sostenido un año, ¿cuánto menos se produce y cuánto más cuesta la comida, ese año y el siguiente?
* **Pronóstico.** ¿Conocer el índice de la costa ayuda a decir cuánto crecerá el PBI o el campo, o cuánto subirá la comida, a 3, 6 y 12 meses? Tiene su propio examen, que se queda cerrado.

## Con qué

Producción de cada mes desde 1994 (PBI, agropecuario, pesca, manufactura primaria) y precios de Lima, del [Banco Central](https://estadisticas.bcrp.gob.pe/estadisticas/series/); el índice de la costa (ICEN), del IGP, desde 1950.
**Son las cifras de hoy:** el PBI se corrige y el banco no guarda lo que dijo antes.

## Cómo se mide el efecto

Lo producido en doce meses contra los doce anteriores. Así se cancela la estación y no estorban los meses de veda, que en la pesca dejan la cifra casi en cero. Se explica con el promedio del índice en esos doce meses, en los doce
anteriores y en los doce de más atrás. Los precios de la comida van sobre los de lo que no es comida. Se leen dos cifras: lo que falta ese año y lo que falta al terminar el segundo, porque hay daños que llegan tarde.

Se descuentan cuatro ondas lentas, de 15 a 62 años. El país creció más de 2003 a 2013, cuando casi no hubo calor en la costa: sin descontarlo, esa década sola inventa un El Niño que daña.

Hay 326 filas, pero se enciman, y desde 1994 solo hubo cuatro El Niño fuertes o más, contando este: 1997-98, 2015-16, 2023-24 y 2026. Por eso no decide el error usual. Decide repetir la cuenta 71 veces **con el índice de otros
años**, para los cinco resultados y las dos cifras a la vez. Algo «se ve» si su distancia del cero supera a la mayor de las diez en 97 de cada 100 historias.

Quedan fuera las filas que tocan de marzo de 2020 a diciembre de 2021.

## Qué se alcanzaría a ver

Se corre en el tiempo la producción de verdad, para que pierda su lazo con el mar y conserve sus vaivenes, y se le pone encima un daño conocido. De cada 100 veces, en cuántas lo ve la prueba. El daño va en puntos por cada grado sostenido un año.

| PBI | | Campo | | Pesca | | Manufactura primaria | | Comida | |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 12 | 2 | 38 | 10 | 17 | 3 | 17 | 2 | 38 |
| 1,5 | 42 | 3 | 72 | 20 | 65 | 5 | 43 | 3 | 83 |
| 2 | 72 | 5 | 95 | 30 | 93 | 8 | 82 | 4 | 93 |

La tabla es de un daño que llega ese año y vuelve. Sin ningún daño, la prueba «ve» algo de 0 a 2 veces de 100. Dos tamaños publicados, los dos del PBI:

* **El del Banco Central,** 2,3 puntos entre 2026 y 2027, cerca de medio punto por grado: **0 de 100.** La validación, con 0,39 y 0,14 por grado, lo ve 9 de 100, y 2 cuando no hay ningún daño.
* **El del [estudio BIS 1276](https://www.bis.org/publications/working-paper-1276-economic-activity-inflation-and-monetary-policy-after-extreme-weather-events-enso-and-its-economic.pdf),** si el 5 % durara todo el segundo año, unos 3,9 puntos por grado: **87 de 100** (la validación, 100).
  Pero el estudio da ese 5 % en el peor momento, no como promedio del año.

## Lo que salió

Puntos por cada grado de más sostenido un año. Entre corchetes, lo que no se puede descartar, contando que se miran diez cifras. **Cerca de 4 de cada 10 partes de lo que decide la cifra del PBI vienen de un solo El Niño, el de 1997-98.**

| | Ese año | Al terminar el segundo | p |
|---|---|---|---|
| PBI | −0,2 [−1,9 a 1,4] | −0,7 [−2,8 a 1,3] | 0,82 |
| Campo | −0,8 [−2,5 a 0,9] | −0,6 [−3,1 a 2,0] | 0,67 |
| Pesca | −6 [−21 a 9] | 4 [−17 a 25] | 0,78 |
| Manufactura primaria | −2,2 [−6,5 a 2,2] | −0,6 [−6,2 a 5,0] | 0,61 |
| Comida, sobre lo que no es comida | 0,7 [−1,2 a 2,6] | −0,2 [−2,6 a 2,1] | 0,79 |

Ese rango deja fuera de marzo de 2020 a diciembre de 2021. Sirve para medir El Niño, pero hace creer que un año como el de la pandemia no puede volver. Con esos meses adentro:

| Con la pandemia | Ese año | Al terminar el segundo |
|---|---|---|
| PBI | −0,2 [−3,0 a 2,5] | −0,9 [−4,2 a 2,4] |
| Campo | −0,9 [−2,7 a 0,8] | −0,7 [−2,8 a 1,5] |
| Pesca | −6 [−21 a 9] | 4 [−15 a 23] |
| Manufactura primaria | −1,6 [−5,9 a 2,7] | −0,1 [−5,5 a 5,4] |
| Comida, sobre lo que no es comida | 0,3 [−2,4 a 2,9] | −1,1 [−4,6 a 2,4] |

El rango crece mucho en el PBI y en la comida. En los otros tres casi no cambia, o se angosta un poco. El PBI y la comida se citan con los dos rangos. La validación repitió también este segundo, y tampoco ve nada: PBI de −0,9 [−4,7 a 2,8] al terminar el segundo año, con p de 0,93.

* **Ninguna se ve,** en la cuenta principal ni en ninguna de las doce que van a su lado. La más cerca es el campo, contando solo el calor: p de 0,14.
* **El primer año todos los signos son los que se esperan:** menos producción y comida más cara. Con estos rangos, el signo solo no prueba nada.
* **El calor del año que viene** no puede mover lo de este, y tenía que dar menos de un tercio de cada cifra. Pasan el PBI y la comida. No pasan el campo, la manufactura ni la pesca, donde da 6 [−2 a 15], tan grande como su cifra.
  Aunque alguna de esas tres se hubiera visto, se habría retirado.

### ¿Cabe una pérdida de 5 % del PBI?

Depende de cuánto dure. El estudio dice que el PBI «llega a su punto más bajo, casi 5 % por debajo»: es su peor momento, no el promedio de un año, y yo los comparé como si fueran lo mismo.

* **Si durara todo el segundo año,** serían 3,9 puntos por grado, y no cabe: el rango llega a −2,8, y el de la validación a −3,2.
* **Si el año promediara 4 %,** serían 3,1, justo donde terminan los dos rangos. No se puede descartar.

Y **aun lo primero depende de 1997-98:** sin ese El Niño el rango llega a −4,7. También cabe sin las ondas lentas (−4,6), desde 2002 (−5,3) y con la pandemia
adentro (−4,2). Con Chile o los términos de intercambio al lado, la cifra del PBI baja a casi cero.

[El FMI](https://www.imf.org/-/media/files/publications/wp/2025/english/wpiea2025144.pdf.md) da cerca de 5 % en el primer año. En grados son de 1,5 a 2,7, según el El Niño que se tome, y nuestro rango llega a −1,9: no alcanza para decidir.

### Por otros dos caminos

| Ese año | Cuenta principal | Mes por mes | VAR bayesiano |
|---|---|---|---|
| PBI | −0,2 | −0,3 | −0,1 |
| Campo | −0,8 | −1,4 | −0,2 |
| Pesca | −6 | −14 | −2 |
| Manufactura primaria | −2,2 | −3,7 | −0,8 |

El mismo signo y tamaños distintos. El VAR siempre da lo menor: con tan pocos casos, su punto de partida, que nada cambia, pesa más que los datos. En la pesca los caminos van de −2 a −14: otra razón para no dar una cifra.

## El pronóstico, hasta donde se ha abierto

Orígenes de 2005 a 2016, 144 meses. Cuánto menos falla el VAR con el índice de la costa, en %:

| | Que la mejor regla simple | Que el mismo VAR sin el índice |
|---|---|---|
| PBI | −8 [−25 a 9] | 2,7 [−1,3 a 5,4] |
| Campo | −11 [−30 a 3] | −0,1 [−0,9 a 0,9] |
| Comida | 8 [−0,4 a 14] | −1,0 [−3,7 a 2,5] |

**Conocer el mar no mejoró ningún pronóstico en esos años.** El VAR promete algo en el precio de la comida, con índice o sin él, y el intervalo toca el cero. **El examen, de 2017 en adelante, se queda cerrado,** por decisión
de la validación: se pide una mejora de 5 % y el mar dio 2,7 en el PBI y casi nada en lo demás. Hasta un modelo perfecto, con un daño del tamaño oficial, lo pasaría 15 veces de 100.
Abrirlo no contestaría la pregunta y gastaría diez años de datos que otra mejor puede necesitar. Ningún pronóstico de estos va a una pantalla.

## Combustible, luz y comida en un solo sistema de ecuaciones

**La regla, escrita antes de ver un resultado (2 de enero, 01:30 de Lima).**

El petróleo en soles pasa al grifo. El combustible, la luz, la cosecha, el dólar y los granos del mundo pasan a la comida. La cosecha responde al precio y al mar. Cada ecuación parte de lo que dicen la teoría y los estudios, y los meses la mueven. El petróleo, los granos y
el dólar se quedan en su último valor: nadie les gana a doce meses con regularidad. El sistema se resuelve mes a mes, hasta 12 adelante.

* **Compiten seis:** la mitad del sistema con la autorregresión, que es la principal; el sistema; el sistema que corrige lo que venía fallando; un VAR bayesiano; un VAR que conoce la cuerda que une los precios (VECM); y el promedio de los cuatro caminos.
* **Deciden el combustible y la comida.** La luz va aparte: la tarifa de la casa existe sola recién desde 2010; antes venía con el agua y el teléfono.
* **Qué es ganar:** 5 % menos pérdida que la autorregresión, menos también que la mejor de tres reglas simples, p ≤ 2/64 entre los que compiten juntos, en dos de tres tramos, sin su mejor año, y con un rango de 80 % que acierte de 70 a 90. Después, cada precio sigue solo si gana 5 % por sí mismo.
* **Al lado, sin decidir:** el sistema sin enlaces; con las teorías el doble de anchas; y sabiendo el petróleo que vino, que nunca se dice como acierto.
* Se elige con 2005-2016. De 2017 en adelante no se abre aquí.

**Lo que salió: por la regla pasan dos, y ninguno por unir los mercados.** 132 meses de origen, de 2005 a 2015. Cuánto menos pierde cada uno, en %:

| | Combustible y comida | Solo combustible | Solo comida | Contra el arrastre, las dos |
|---|---|---|---|---|
| **Mitad sistema, mitad autorregresión** | **14,1 [1,8 a 26,3], pasa** | 8,7 | 19,5 | 5,3; p 0,13 |
| **VAR con cuerda entre precios (VECM)** | **20,2 [2,3 a 38,1], pasa** | 20,6 | 19,8 | 12,2; p 0,05 |
| Promedio de cuatro | 15,6 [−2,4 a 33,6] | 13,1 | 18,1 | 7,2 |
| Sistema | 14,0 [−8,4 a 36,5] | 5,8 | 22,3 | 5,6 |
| VAR bayesiano | −2,2 [−25,9 a 21,6] | −0,2 | −4,2 | −12,2 |
| *Sistema sin enlaces* | *13,9* | *5,8* | *22,0* | |
| *Sistema, sabiendo el petróleo y el mar que vinieron* | *25,1* | *16,0* | *34,2* | |

* **Unir los mercados dio 0,1 punto.** Lo que sirve son buenas ecuaciones de cada mes, no que una responda a la otra. El sistema que corrige sus fallas da lo mismo que sin corregir: sus errores de un mes casi no se parecen al siguiente.
* **La regla simple era floja.** A tres meses, nueve de los doce del cambio de un año ya pasaron, y la autorregresión no lo usa. Una regla que suma lo que ya pasó con lo de siempre en esos meses, el *arrastre*, le gana 9,4 % sin modelo ninguno. Se agregó después de ver los resultados y no
  cambia lo que pasa, pero es la cifra honesta: queda un tercio de la ganancia de la mitad y seis décimos de la del VECM. Contra el arrastre solo la mitad en la comida llega al corte: 9,9 %, p 0,03.
* **La ganancia es a tres y a seis meses.** A doce, la comida baja de 25 a 7 %, y el combustible del sistema pierde 3. El VECM es el único que sigue ganando ahí, en el combustible: 17 %.
* **Con las teorías el doble de anchas** el sistema baja de 14,0 a 8,2 %: una parte viene de los estudios, que vieron algunos de estos años.
* **La luz, aparte:** la mejor regla simple es repetir el último valor. El VAR bayesiano le gana 19,9 %, con un intervalo que cruza el cero. No pasa nadie.
* Son las cifras de hoy. Las de precios no se corrigen; las de cosecha y PBI, sí.

**En el combustible basta una ecuación.** Lo que al grifo le falta por seguir al petróleo de ese mes y de los tres de antes, con el petróleo quieto desde hoy, pierde 21,4 % menos que la autorregresión; el VECM, 20,6. La escribió la validación después de ver los resultados, así que es una regla a la que hay que ganarle.
Con ella en el combustible y el arrastre en la comida, el VECM queda en 4,7 % (p 0,39) y la mitad en −3,2. **Lo que el VECM sabía era el petróleo que ya había subido y no había llegado al grifo.**

**Qué decidió la validación, que repitió las cifras con otro programa:** ningún modelo se abre en 2017-2026. Si la ganancia verdadera fuera dos tercios de la vista, ninguno pasaría 50 veces de 100. Siguen en otros países, con los mismos modelos y una regla escrita antes, y con un sello cada mes.
Lo que puede llegar a una pantalla son las dos reglas simples, `regla` en `sistema_mercados.py`, si su rango de 80 % acierta también de 2017 a 2026. En 2005-2016 acertó de 87 a 90.

## Nueve modelos más nuevos para PBI, campo y comida

Orígenes de 2005 a 2015, 132 meses. Cada pérdida se divide por la de la autorregresión; nueve candidatos, el promedio juzgado solo y los otros ocho juntos.

| | Gana a la autorregresión, en % | Pasa |
|---|---|---|
| **Promedio de la autorregresión y los otros ocho** | **8,3 [−0,7 a 17,4], p 0,031** | **sí, justo en el corte** |
| Por sectores | 1,7 [−0,4 a 3,9] | no |
| Rango que cambia | 1,6 [−4,5 a 7,7] | no |
| Chronos-2, que solo vio series inventadas | 0,6 [−19 a 20] | no |
| Bosque | −2,0 [−14 a 10] | no |
| VAR que vuelve a su promedio | −2,9 [−19 a 13] | no |
| Regresión cresta | −3,0 [−7 a 2] | no |
| Factores de 137 series | −7,1 [−25 a 11] | no |
| TabPFN, que solo vio tablas inventadas | −16,0 [−36 a 4] | no |

**Ningún modelo nuevo gana solo. Promediarlos sí,** como dice casi toda la literatura. Por serie, el promedio gana 12,6 % en el PBI, 3,8 en el campo y 8,6 en la comida. Contra el arrastre gana 10,5 % en las tres, pero **en la comida pierde 3,4:** ahí basta el arrastre. En 2013-16
ya no gana (−0,6). Conocer el mar sumó 4 puntos a la cresta, que aun así pierde. Ninguna cifra de PBI de aquí va a una pantalla.

## ¿Ayuda mirar varios mercados a la vez?

**No. Basta con un mercado a la vez.** 60 alimentos frescos del mayorista de Lima, de 2019 a 2025, por períodos de cuatro semanas. La regla se escribió antes y se escondió cada año por turno. Código: `mercados_juntos.py`.

| El cambio del precio se explica con | Falla menos que la fila de arriba | p | Años que gana, de 7 |
|---|---|---|---|
| La estación, más lo que llegó de ese alimento | 6,1 % que la estación sola | 0,016 | 7 |
| Y además, lo que llegó de los de su grupo | 0,2 % que con lo suyo solo | 0,27 | 6 |
| O lo que llegó de todos los demás, en un sistema | 0,3 % que con lo suyo solo | 0,27 | 5 |
| O cada alimento moviendo a cada otro | 0,0 % | 1 | 2 |

Se pedía 5 %. El limón no entra: tiene precio en 1 909 días y la regla pedía 2 200.

* **No es un pronóstico,** porque lo que llegó se da por conocido. Tampoco una causa: con el precio alto se manda más.
* **Una elasticidad publicada no sirve para pasar de toneladas a precio.** Con −0,93, 10 % menos de comida la haría 17 % más cara. Usada así falla casi el doble que no decir nada.
* **Un error mío, corregido después de mirar.** La primera vez el último renglón dio −87 %: el año con que se escogía cuánto encoger estaba dentro de su propia estación. Hay una prueba que falla con ese código. Las otras ganancias no cambiaron.

Un modelo de varios mercados queda para escenarios: «si llega tanto menos, ¿qué precios caben?». Su oferta tendría que salir de estudios, porque siete años son siete cosechas.

## ¿El mar dice algo del precio seis meses después?

**No se ve.** Precio en chacra de papa, cebolla, limón, tomate y camote, de 2001 a 2015 y de 2017 a 2025; 206 meses por alimento. La regla se escribió antes, con una sola señal: el índice de la costa. Código: `mar_precio.py`.

| Con el mar, falla menos que la regla simple | Papa | Cebolla | Limón | Tomate | Camote |
|---|---|---|---|---|---|
| % | −1,6 | 0,3 | 5,9 | 4,8 | 4,6 |

Se pedía 5 % en tres de cinco y una p de 0,031 o menos; salió uno de cinco y 0,22.

* **Si cada grado subiera el precio 10 %, se habría visto 50 veces de 71;** si lo subiera 5 %, 8 de 71. Sin ningún efecto, 0 de 71.
* Se aprende también de campañas posteriores, y eso favorece al mar. Ni así pasa.
* Son precios corregidos después, no los que se sabían ese mes. La zanahoria no tiene precio antes de 2017; por eso va el camote.

## Por dónde se va: la tabla de insumo y producto

**Firmado por la validación, que resolvió la tabla por otro camino y llegó a lo mismo.** Se cita así, siempre con sus dos años y nunca como lo que hizo El Niño: «En 2023 el campo, la pesca y la harina de pescado produjeron menos que en 2022, y eso quitó cerca de medio punto del PBI: 0,36 lo suyo y 0,09 lo que dejaron de comprar».

Otra cuenta, que no necesita muchos El Niño. Se toma lo que de verdad dejaron de producir los cultivos, lo pecuario, la pesca y la harina de pescado, y se busca en la [tabla del INEI de 2007](https://www.inei.gob.pe/estadisticas/indice-tematico/matriz-insumo-producto-13673/), de 101 actividades, cuánto
dejan de comprarles a los demás. Puntos de PBI:

| | Lo suyo | Más lo que dejan de comprar | Techo: más lo que dejan de entregar |
|---|---|---|---|
| 1998 contra 1997 | −0,32 | **−0,45** | −0,43 |
| 2023 contra 2022 | −0,36 | **−0,45** | −0,50 |
| Noviembre de 2025 a octubre de 2026, contra los doce meses de antes | −0,29 | **−0,38** | −0,40 |

Contra lo que esas actividades solían crecer de 2009 a 2019, la cifra del medio es −0,70 en 1998, −0,70 en 2023 y −0,64 en los últimos doce meses. Esta segunda comparación se agregó después de ver la primera: no se cita.

* **Por el campo y la pesca se va cerca de medio punto del PBI de un año.** Si un El Niño quita más, el resto tiene que venir de otra parte: caminos y casas perdidos, menos gasto de las familias, inversión que se detiene, o crisis que coincidieron.
* **Más de la mitad en 1998 y en 2026 es harina de pescado,** aunque pesa 0,4 % del PBI de 2007.
* **Es aritmética, no un efecto.** Cuenta toda la caída de esas actividades, la haya causado El Niño o no. En 2023 también hubo sequía, y los cultivos cayeron por las dos cosas.
* **En 1998 el techo sale menor que la cifra del medio** porque ese año los cultivos crecieron y entregaron más.
* La tabla tiene 19 años, supone que se compra siempre en las mismas proporciones, y no cuenta los sueldos que se dejan de gastar, los caminos y casas perdidos, ni el pescado congelado y en conserva, que pesa más de la mitad que la harina.

## ¿Y con los El Niño de antes de 1994?

**Tampoco alcanza.** El Banco Central publica el PBI de cada sector, un dato por año, desde 1922 y en soles de 2007. Los sectores suman el total con menos de 0,1 % de diferencia, pero lo de antes de 1994 es una serie empalmada. Con el índice de la costa, que empieza en
1950, entran 74 años, de 1952 a 2025, y con ellos 1957-58, 1965, 1972-73, 1982-83 y 1987.

La regla se escribió antes: probar doce maneras de limpiar los datos (con y sin ondas lentas, la hiperinflación y la pandemia), y si ni la mejor ve el daño del tamaño oficial 50 de cada 100 veces, parar.

| Daño por grado | De cada 100 veces, se ve |
|---|---|
| Ninguno | 0 a 7 |
| El del Banco Central, 0,4 y 0,1 | **4 a 12** |
| 1 punto, y vuelve | 13 a 24 |
| 2 puntos, y vuelve | 50 a 85 |
| 3 puntos, y vuelve | 90 a 100 |

**Se paró ahí, y no se estimó ningún efecto.** Más El Niño ayudan, pero también entran años en que el PBI subía y bajaba mucho más por otras causas: la deuda de 1983 y la hiperinflación.

## Lo que rompe: caminos, casas y escuelas

**Lo roto es mucho dinero, pero no es PBI.** El PBI cuenta lo que se produce en el año. Un puente caído es riqueza que se pierde: resta al PBI solo por lo que deja de servir, y rehacerlo hasta le suma. Por eso estas cifras no se suman con las de arriba.

| | 1997-98 | 2017 | 2023 |
|---|---|---|---|
| Lo roto, en % del PBI de su año | **2,9** | **1,4** | **0,1 a 0,3, y es un piso** |
| En miles de millones de soles de 2025 | 12,2 | 14,7 | 1,4 a 3,9 |
| Caminos, puentes y trenes, % del PBI | 1,1 | 0,7 | 0,1 |
| Viviendas | 0,4 | 0,5 | menos de 0,1 |
| Escuelas | 0,4 | 0,1 | menos de 0,1 |
| Quién lo contó | [CAF y CEPAL](https://dipecholac.net/docs/files/996-publicacion-caf-peru-nino-97-98.pdf), con cifras oficiales | [INDECI](https://sinia.minam.gob.pe/sites/default/files/archivos/public/docs/4965310-compendio-final-af-2023-indeci.pdf), que cita a la consultora Macroconsult | MEF, [en marzo](https://andina.pe/agencia/noticia-mef-impactos-la-economia-ciclon-yaku-han-sido-pequenos-934117.aspx) y [en abril](https://www.elperuano.pe/noticia/209868-costo-de-reactivacion-y-atencion-a-emergencia-suman-s-11840-mllns) |

* **La CAF da otra parte del PBI para 1997-98: 2,09 %, no 2,9.** Divide los mismos 1 612 millones de dólares por un PBI de cerca de 77 mil millones. Con el que hoy publica el Banco Central para 1998, cerca de 54 mil millones, sale 2,9.
* **La cuenta de 2023 quedó corta.** La de abril son daños en infraestructura, sin el campo. La de marzo anotó 1 666 casas destruidas y 216 puentes afectados. El [balance de INDECI](https://cdn.www.gob.pe/uploads/document/file/7175987/6151912-compendio-estadistico-2024.pdf) da 43 037 casas y 397 puentes destruidos. No encontré una cuenta oficial posterior en soles.
* **Los caminos son lo más caro en los dos El Niño que se contaron bien:** más de un tercio de lo roto en 1997-98 y cerca de la mitad en 2017.
* **Rehacer costó más de lo planeado, y tarda.** El [plan](https://sinia.minam.gob.pe/sites/default/files/sial-sialtrujillo/archivos/public/docs/pircc_ambiente.pdf) de 2017 pidió S/ 25,7 mil millones, de los que 5,4 mil eran prevención.
  En enero de 2023 [su costo iba por 50,8 mil](https://www3.congreso.gob.pe/Docs/comisiones2021/cems-reconstruccion-fenomeno-nino-c/files/10_sord_arcc.pdf), con viviendas y capacitación adentro, y en cinco años se habían gastado 21,4 mil. Son soles de varios años: no se comparan con lo roto.
  La Contraloría halló [32 obras que costaron 2,4 veces lo contratado y tardaron 4,3 veces el plazo](https://rpp.pe/economia/economia/el-nino-costero-contraloria-alerta-que-32-obras-de-reconstruccion-por-fenomeno-del-2017-costaron-mas-del-doble-y-demoraron-el-triple-de-tiempo-noticia-1698475).
* **El dinero de la emergencia llega tarde.** En 2023 se entregaron S/ 4,1 mil millones, y [a octubre se había gastado la quinta parte](https://www3.congreso.gob.pe/Docs/comisiones2023/Economia/files/descentralizada/primera_descentralizada/ppt_mef_27.10.2023.pdf).

### ¿Explica esto una caída grande del PBI?

«En 1997-98, lo que se dejó de ganar y lo que costó de más, sin el gasto del gobierno, sumó 2,7 % del PBI de un año. Lo que se rompió, otro 2,9 %. Lo segundo es riqueza que se pierde, no producción del año: no se suman para decir cuánto cae el PBI.» Es la frase
que firmó la validación.

El 2,7 % además exagera: cuenta ventas enteras, no lo que suman al PBI, y la harina de pescado de dos años. Ninguna de estas cuentas mide lo que las familias dejan de gastar, la inversión que se detiene ni la crisis de afuera de ese año.

**Para quien decide antes de la lluvia:** lo que más cuesta son los caminos y los puentes, y rehacer después salió más caro y más lento de lo planeado.

## Lo que se cede

* Son cuatro casos. Lo más que se podrá decir es «suele ir con», nunca «efecto».
* Se supone que cuatro grados dañan el doble que dos. No hay casos para comprobarlo, y octubre de 2026 (5,08) pasa todo lo visto desde 1994 (4,08, en 1997). **Por eso de aquí no sale ningún peor caso para 2027.**
* El mar caliente no es toda la lluvia ni toda la sequía: la de la Sierra en 2022 queda fuera.
* En 1998 también golpearon las crisis de Asia y Rusia, y en 2023, las protestas. Se repite la cuenta sin cada uno.
* Las veces de 100 salen de 60 corridas de una misma historia, que se parecen entre sí: valen como orden de tamaño.

## Cómo repetirlo

```
cd python
python -m tools.cadenas_macro baja CARPETA icen.txt
python -m tools.cadenas_macro potencia CARPETA
python -m tools.cadenas_macro vecino CARPETA
python -m tools.cadenas_macro efecto CARPETA
python -m tools.cadenas_macro elige CARPETA
python -m tools.cadenas_macro insumo CARPETA mip_basico_2007_corrientes_101_nac_prod_x_101_activ.xlsx
python -m tools.cadenas_macro_anual baja CARPETA
python -m tools.cadenas_macro_anual potencia CARPETA
python -m tools.cadenas_macro_anual danios CARPETA
python -m tools.cadenas_macro_concurso panel CARPETA metadatos-bcrp.csv
python -m tools.cadenas_macro_concurso corre CARPETA SALIDA numpy   # y bosque, chronos-sint, tabpfn
python -m tools.cadenas_macro_concurso juzga CARPETA SALIDA
python -m tools.cadenas_sistema baja CARPETA precios-del-mundo.xlsx
python -m tools.cadenas_sistema corre CARPETA
python -m tools.cadenas_sistema juzga CARPETA
```

`danios` lee `macro-danios-fuentes.csv`, con cada cifra copiada a mano de su documento y su enlace. Los soles de 2025 salen con los precios del PBI. En el cuadro de la CAF, lo roto en electricidad dice 11 millones de dólares, pero sus propias sumas piden 111: se usa 111.
