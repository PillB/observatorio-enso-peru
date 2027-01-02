# Cuánto costará y cuánto llegará en las próximas cuatro semanas

**Estado, 1 de enero de 2027: ya hay finalistas, y falta su examen.** En el precio mayorista y en las toneladas, un modelo entrenado solo con datos inventados le ganó a la mejor regla simple en 2022 y 2023
([lo que salió](#lo-que-salió-en-2022-y-2023)). Nada de eso está en la pantalla. Todo lo de arriba de esa sección es el diseño, escrito antes de la primera nota; lo que cambió después va al final, con su motivo.

## La pregunta

Cada lunes: el precio mayorista y las toneladas que entran a Lima de papa, limón, cebolla, zanahoria y tomate, en cada una de las cuatro semanas que
siguen, con su rango. Se contestan siempre dos cosas:

1. ¿Le gana al mejor pronóstico simple?
2. ¿Sirven de algo los otros indicadores (toneladas, lluvia, caminos, diésel), o basta la historia del precio?

El precio en el puesto del mercado es otra pregunta, con su propio diseño: [pronostico-consumo.md](pronostico-consumo.md).
Y en qué departamentos subiría más lo básico, otra: [pronostico-canasta.md](pronostico-canasta.md).

Es un problema de **predicción**. Que un dato ayude a pronosticar no dice que sea la causa: eso va en `efectos.md`.

## Qué se sabe un lunes

* Precio de la semana: media de lunes a sábado de la serie que junta las variedades por su peso en toneladas. Toneladas: la suma de la semana. Las dos definiciones están
  solo en `python/enso/cadenas/series.py`.
* Se usa lo **publicado antes** de ese lunes. Con los atrasos que hoy se suponen, el precio llega hasta el jueves y las toneladas hasta el miércoles. Las
  semanas de la historia se recortan igual, para que un modelo aprenda con lo mismo que después recibe.
* Se elige con los 104 lunes de 2022 y 2023. El examen empieza el 22 de enero de 2024, cuando ya terminó la última semana pronosticada para elegir: el
  programa no lo lee ni deja pronosticar ahí. Lo abre solo la validación, una vez.

## A quién hay que ganarle

| Regla | Qué dice |
|---|---|
| `ultimo` | Seguirá como la última semana |
| `ultimo-dia` | Seguirá como el último día con precio |
| `estacional` | Lo último, más lo que cambió el año pasado en esas semanas |
| `epoca` | Igual, con el cambio medio de todos los años anteriores |
| `suaviza` | Nivel y tendencia que se van apagando |
| `ets`, `arima` | Elegidos y ajustados de nuevo cada lunes |
| `promedio-4` | La media de `ultimo`, `estacional`, `ets` y `arima` |

`ultimo-dia` está porque una media semanal llega tarde. Con el tipo de cambio, repetir el último día le gana a repetir la última media
([Banco de la Reserva de Australia, 2025](https://www.rba.gov.au/publications/rdp/2025/2025-09/introduction.html)). Sin esa regla, cualquier modelo que lea precios
diarios parecería bueno sin haber aprendido nada.

## Qué se va a probar

La lista queda cerrada aquí. Cada uno se prueba con tres juegos de datos: **P** solo la propia historia; **PI** precios y toneladas; **PIC** además las causas
que de verdad tengan historia desde 2019, las tres de «Con qué entran las causas y el calendario».

| Modelo | Por qué | Cómo se ajusta |
|---|---|---|
| `lineal` | Regresión con penalidad, una por horizonte, con todos los alimentos juntos. Es la vara honesta de lo «multivariado» | La penalidad se elige dentro del pasado de cada lunes |
| `var` | Vector autorregresivo bayesiano: precio y toneladas de los cinco, juntos. El clásico cuando unas series empujan a otras | Los encogimientos usuales de Minnesota; el general, dentro del pasado |
| `arboles` | Árboles con gradiente (LightGBM), un ajuste por cuantil. Ve quiebres y combinaciones, como lluvia **y** camino cerrado | Ajustes fijos desde ahora, prudentes |
| `tabpfn` | Red ya entrenada **solo con datos inventados** (TabPFN 2): no pudo haber visto estos precios | Ninguno. Aprende solo de los cinco alimentos, sus últimas 200 semanas: sin tarjeta gráfica no admite más de unas mil filas |
| `red` | Red pequeña propia, una para todos los alimentos, con diez semillas promediadas | Forma, tamaño y cuándo se detiene están fijos en `pronostico_red.py` desde antes de la primera nota |
| `toto-2`, `chronos-2-synth` | Modelos grandes de series, ya entrenados sin ninguna serie pública: medidas internas de computadoras y datos inventados | Ninguno |
| `chronos-2`, `tirex-2`, `timesfm-2.5` | Modelos grandes de series, entrenados con series públicas. Solo de referencia | Ninguno |
| `junta` | La media de los cinco propios (`lineal`, `var`, `arboles`, `tabpfn`, `red`) y `promedio-4`, con el mismo peso, haya sacado cada uno la nota que haya sacado | Ninguno |

**Aprenden de unos noventa alimentos y se les pone nota en cinco.** El mercado mayorista tiene noventa alimentos con precio casi todos los días. Un modelo
común puede ser más complejo que uno por serie sin aprenderse el ruido ([Montero-Manso y Hyndman, 2021](https://arxiv.org/pdf/2008.00444)). Advertencia de los mismos autores: si las series se mueven
juntas, la ventaja teórica se debilita, y aquí se mueven juntas.

**La lluvia, como se sabía ese lunes.** Del satélite (IMERG) hay dos versiones: una rápida, a los dos días, y una final, tres meses y medio después, que no miden igual: en la costa, de un año a otro, la rápida da de 0,7 a 2,2 veces
la final. Un lunes de verdad solo está la rápida, así que toda la historia es la rápida, desde junio de 2000. Hasta el 1 de enero de 2027 este documento usaba la final hasta setiembre de 2025 y la rápida después: se aprendía con una y se
pronosticaba con otra. Quien ve el clima encontró ese día el archivo de la rápida, y **los modelos con causas se corrieron de nuevo antes de la primera nota.** Si no ayuda, se dirá «no se ve mejora» y no «la lluvia no sirve»: 104 lunes
pueden no alcanzar para ver una ventaja que aparece en pocas semanas.

**Los tres de referencia no se pueden elegir con 2022 y 2023**: se entrenaron con datos de esos años. Su nota se escribe con la palabra «contaminado» y no
decide nada. Si uno va al examen, va elegido por estudios ajenos y solo cuenta en los lunes posteriores a su publicación.

**Descartados antes de empezar.** TabPFN 3: su [licencia](https://huggingface.co/Prior-Labs/tabpfn_3) prohíbe el uso en producción. Entrenar una red grande: hay unas 150 semanas al empezar.

### Con qué entran las causas y el calendario

Escrito el 1 de enero de 2027, **antes de poner una sola nota a un modelo** en el precio mayorista o en las toneladas.

| Causa | Qué número entra, por alimento y semana | Desde cuándo se supone conocida |
|---|---|---|
| Lluvia en los campos | Milímetros por encima o por debajo de lo usual de esa semana del año (junio de 2000 a 2018), en las provincias que mandan 2 % o más, cada una con su parte de las toneladas de 2019 a 2021 (satélite, IMERG, versión rápida) | Dos días después de terminar la semana |
| Caminos | Cierres totales nuevos, de lunes a sábado, en los departamentos que cruza la ruta usual de cada una de esas provincias, con la misma parte (Provías Nacional) | El día siguiente. No incluye las vías en concesión: ni la Panamericana ni la Carretera Central |
| Diésel | El precio de Lima del último mes publicado (BCRP). No hay uno semanal antes de mayo de 2024 | Siete días después de terminar el mes |

* Cada una entra como la última semana, la media de las 4 últimas y la de las 12 últimas, contra su propio año.
* **El satélite y no las estaciones,** aunque las estaciones (PISCO) miden mejor: su archivo termina en diciembre de 2025 y no serviría un lunes de verdad. Lo que se paga: de las semanas más lluviosas según las estaciones, el
  satélite marca también solo el 30 %, y en la costa central es donde peor anda. Por eso el mismo modelo corre aparte con las estaciones (`ESTACIONES`), solo para saber cuánto se pierde. No se juntan las dos en una serie. Lo
  propuso la validación antes de la primera nota.
* **Una causa que dejó de llegar detiene al modelo que la pide:** si en cuatro semanas no hay nada, no contesta y cuenta como falla. Vacía pasaría por «llovió lo de siempre», y diríamos que no ayuda cuando no estaba.
* **Los bloqueos de la Defensoría no entran:** se publican unos 13 días después de terminar el mes. Para avisar llegan tarde.
* **«PIC» solo se compara con «PI» del mismo modelo.** La diferencia es lo que aportan las tres causas juntas. Hay una por familia, y elegir después daría varias
  oportunidades: **la respuesta es la de la familia que vaya al examen**. Las otras se informan.
* **Solo en las toneladas, y en los tres juegos, entra el calendario:** cuántos feriados tiene la semana que se pronostica y si trae Navidad o Año Nuevo. Se sabe más de cuatro semanas antes, así que
  no es una causa que adivinar. Es el trato a propósito del fin de año que pidió la validación.
* **En las toneladas el ancho se corrige por alimento** (`+propio`), con el mismo paso de 0,10: la zanahoria tenía el rango demasiado ancho porque compartía el de los otros. Lo que se paga: cada ancho aprende de la
  quinta parte de los casos y se mueve más al azar.
* **Un cambio antes de ver ninguna nota:** en la primera corrida `var` no contestó 14 de 130 lunes en los precios y 100 en las toneladas. Recortadas a los días que se conocen un lunes, casi la mitad de las semanas
  del limón no llega al mínimo. Ahora mira enteras las toneladas de las semanas ya terminadas, y si de la última se sabe muy poco, parte de la anterior. El `var` del puesto sigue como se firmó.
* `var` no ve el calendario: solo admite lo que pasa cada semana. En las toneladas corre con esa desventaja, y se dice.
* **Los que vienen entrenados** (`pronostico_previos.py`): Toto 2.0 en su versión de 313 millones, la mayor que corre sin tarjeta gráfica en un segundo, y los Chronos reciben lo mismo que `var`, los cinco alimentos juntos. Chronos
  acepta los feriados de las semanas que vienen; Toto, no. Toto no da el 5 ni el 95 %: se completan como en una normal. TabPFN recibe los rasgos de los árboles. Versiones exactas, en `PESOS`.
* **`tirex-2` y `timesfm-2.5` no se corren.** Como `chronos-2`, vieron series públicas de esos años y no pueden elegirse: uno de los tres basta de referencia.
* **Agregado el mismo 1 de enero, también antes de la primera nota: tres que ven las toneladas desde 2012.** El SIEA empieza en 2019, y al pronosticar 2022 un modelo solo vio tres fines de año, que es justo donde falló `arima`.
  El operador del mercado, EMMSA, las publica desde antes, y en los 96 días que dan las dos fuentes suman lo mismo. Van del 29 de octubre de 2012, primer lunes entero en Santa Anita, a 2018, en 25 alimentos (`pronostico_largo.py`).
  * Son `lineal-largo`, `arboles-largo` y **`arima-largo`, que cuenta como regla simple:** si los años de más le sirven también a ella, a ella hay que ganarle. Lo que ayudan se dice contra el mismo modelo sin ellos (`largo` contra `P`).
  * Solo ven su propia historia: los precios de entonces son otra encuesta y no se pegan, y de las causas no hay todo desde 2012. Los feriados de esos años son los doce de la ley, calculados.
  * Lo que se paga: dos oportunidades más de que uno gane por azar. La regla no cambia: pasa uno, el de menos pérdida entre los que cumplen sus rangos, y tiene que ganarle a la mejor regla simple por 5 %.
* **Cuántos pasan:** dos al examen de los precios y uno al de las toneladas. En cada pregunta, el de menos pérdida entre los que cumplen sus rangos; el segundo de los precios, el mejor de otra familia.

**Lo que esperamos, para no acomodarlo después.** En los precios, poco: unos puntos menos que `ultimo-dia`, y nada claro por las causas. En las toneladas, que el calendario ayude en las semanas de feriado y
que `arima` sea difícil de superar en las demás. Si sale otra cosa, se publica igual y se busca primero el error propio.

## Los rangos

Un rango de 80 % tiene que contener entre 75 y 85 de cada 100 precios. El primer intento no lo logró: `ultimo-dia` contuvo 73,0 sin corregir y 73,1 corregido con
todos sus errores anteriores por igual. El motivo que vio la validación es que el tamaño de los movimientos cambia con los años: el limón se movía 11 % por semana en
2021 y 25 % en 2023.

**Tres formas de corregirlo, escritas el 31 de diciembre de 2026 antes de correr ninguna.** Se eligen con 2022 y 2023 y no se prueba una cuarta:

| Forma | Qué hace | Lo que queda fijo |
|---|---|---|
| `reciente` | Mide cada error anterior en veces lo que ese alimento se movía entonces, y lo estira a lo que se mueve hoy. Junta los cinco alimentos ([Barone-Adesi y otros, 1999](https://econpapers.repec.org/RePEc:wly:jfutmk:v:19:y:1999:i:5:p:583-602), para carteras) | Lo de hace 13 semanas pesa la mitad |
| `+corrige` | Cada lunes se ensancha si falló de más y se angosta si falló de menos, por horizonte ([Gibbs y Candès, 2021](https://arxiv.org/abs/2106.00170)) | Paso de 0,10 sobre el logaritmo del ancho, hacia 20 de cada 100 afuera |
| `reciente+corrige` | Las dos: la primera pone el ancho y la segunda lo que le falte | Lo mismo |

**Cómo se elige:** la de menos pérdida entre las que cumplan, con los cinco juntos, 75 a 85 en el rango de 80 %, 43 a 57 en el de 50 y 85 a 95 en el de 90, y de 70 a
90 por alimento. Si ninguna cumple, no se publica y se dice. Un modelo con el rango corregido se compara con el rival corregido igual.

Las toneladas no lo necesitan: `arima` sin corregir contuvo 80.

**Lo que salió**, con los 104 lunes de 2022 y 2023, cinco alimentos y cuatro semanas (2 080 casos):

| Precio | Pérdida | Contuvo el de 50 | El de 80 | El de 90 |
|---|---|---|---|---|
| `ultimo-dia`, sin corregir | 0,05713 | 42,8 | 73,0 | 84,9 |
| **`ultimo-dia+corrige`** | **0,05701** | 47,2 | **76,3** | 87,2 |
| `reciente` | 0,05784 | 44,2 | 75,2 | 86,3 |
| `reciente+corrige` | 0,05830 | 47,4 | 78,1 | 87,5 |
| Otra forma, hecha por quien coordina | 0,05859 | 47,9 | 77,7 | 88,1 |

Queda `ultimo-dia+corrige`: el centro es el último precio y el ancho se corrige cada lunes. Cumple por alimento (limón 71,6, papa 74,8, cebolla 75,0, zanahoria 76,2, tomate 83,9).

* **Lo que se paga: cumple por poco.** Uno de 80 % perfecto contendría 80 y este contiene 76, porque al empezar sale corto: 69 en el primer medio año y 80, 80 y 76 en los
  otros tres. `reciente+corrige` contiene más, con 2,3 % más pérdida. La regla estaba escrita antes y no se cambia al ver el resultado.
* Las toneladas iban con `arima` sin corregir: contuvo 50,8, 80,1 y 88,6.

**El examen**, que corrió la validación una sola vez con 150 lunes, del 22 de enero de 2024 al 30 de noviembre de 2026:

* **Precio, `ultimo-dia+corrige`: firmado** hasta el 25 de enero de 2027. Contuvo 51,3, 81,3 y 90,6. El de 80, en semanas de crisis, 74,1; en fin de año, 83,1.
* **Toneladas, `arima`: rechazado.** El de 80 contuvo 87,3, muy ancho, y en zanahoria 93,8.
* **La firma es de esta regla con este paso.** Si cambia, falla `test_el_pronostico_firmado_sigue_siendo_el_que_se_firmo` y hay que pedir otra.
* **Un alimento que se mueve más de lo probado no lleva pronóstico ese lunes.** El freno es de la validación: si en las cuatro últimas semanas cambió en promedio más de 1,6 veces la mitad de su
  rango de una semana. Ahí el de 80 % contuvo 66 de cada 100. El 28 de diciembre de 2026 la papa iba en 2,9, con 36 % de cambio por semana.
* **Toneladas: queda un lugar de tres en el examen, y se guarda para los modelos.** Quien lo use tiene que tratar el fin de año a propósito (otro rango o el calendario de feriados) y dar a la zanahoria
  su propio ancho, elegido con 2023 y antes. Hasta entonces las toneladas no llevan pronóstico.
* **Una semana sin terminar no pone nota**: completar los días que faltan es estimar, no medir.

### Cuando un alimento se mueve mucho

Escrito el 1 de enero de 2027, **antes de correr nada**. La pregunta es si alguna regla acierta en las semanas en que hoy se frena un alimento. En los cinco alimentos esas semanas
son pocas, y elegir con ellas sería elegir al más suertudo. Por eso se elige con **otros** alimentos del mismo mercado, y los cinco solo confirman.

* **Con cuáles:** los demás alimentos con precio en nueve de cada diez semanas de 2019 a 2023 y que hasta 2021 se movían tanto como alguno de los cinco, del más quieto al más movido.
* **Cuándo:** los lunes de 2022 y 2023. «Movida» es la semana en que el freno detendría a la regla firmada.

| Candidata (todas parten del último precio y se corrigen cada lunes) | Con qué calcula el ancho |
|---|---|
| `ultimo-dia+corrige` | La firmada: uno solo para todas las semanas |
| `reciente+corrige` | Lo que se movió, con 13 semanas de vida media |
| `reciente-corto+corrige` | Lo mismo, con 6,6 semanas: lo de una semana pesa 0,9 de la siguiente |
| `saltos+corrige` | Lo que se movió la última semana, las 4 últimas, las 13 últimas y siempre, cada cosa con el peso que tuvo antes ([Corsi, 2009](https://doi.org/10.1093/jjfinec/nbp001)) |

**Cómo se elige:** el rango de 80 % contiene de 75 a 85 en las movidas y también en las demás. Entre las que cumplen, la de menos pérdida. Después tiene que cumplir con los cinco lo mismo que la
firmada. Si ninguna pasa, el alimento frenado se queda sin pronóstico. No se prueba una quinta.

**Lo que salió.** Otros 23 alimentos, con 80 casos movidos (un alimento en un lunes) de 2 392; los cinco, con 29 de 520. Cuánto contuvo el rango de 80 %:

| Candidata | Los 23, movidas | Los 23, las demás | Los cinco, movidas | Los cinco, las demás | Limón | Pérdida de los cinco |
|---|---|---|---|---|---|---|
| `ultimo-dia+corrige` | 70,6 | 79,7 | 56,9 | 77,4 | 71,6 | 0,05701 |
| `reciente+corrige` | 84,4 | 80,4 | 67,2 | 78,7 | 74,3 | 0,05830 |
| `reciente-corto+corrige` | 89,7 | 80,6 | 75,9 | 78,7 | 73,8 | 0,05876 |
| `saltos+corrige` | 80,6 | 79,6 | 70,7 | 77,5 | 69,5 | 0,05744 |

* **Pasa `reciente+corrige`**, y va al examen solo para los alimentos frenados. Donde no hay freno sigue la firmada, que pierde menos.
* **`saltos+corrige` era la mejor con los 23 y no pasa por medio punto:** en el limón contiene 69,5 y se piden 70. El corte estaba escrito antes y no se mueve. Queda como idea para el ancho de los modelos.
* **`reciente-corto+corrige` no pasa:** con los 23 sale demasiado ancho.
* **La duda que queda.** En los cinco y en semanas movidas, la que pasa contiene 67 (entre 52 y 86, con 29 casos). Falla sobre todo por abajo: el precio que subió de golpe vuelve a bajar, y repetir
  el último no lo ve.

**El examen**, una sola vez, con los límites escritos antes: en los 23 alimentos y en semanas movidas contuvo 77,4 (entre 67 y 88, con 72 casos), y en los cinco 82,8 (16 casos). Firmado, hasta 2,5 veces.
Por encima hay 14 casos probados y la validación pide 20. Cada lunes, cada alimento va así:

| Lo que se mueve (`movido`, en veces la mitad de su rango de siempre) | Qué lleva |
|---|---|
| Hasta 1,6 | `ultimo-dia+corrige` |
| De 1,6 a 2,5 | `reciente+corrige`, con `rangoAncho: true` y el acierto de su propio examen |
| Más de 2,5 | Ningún pronóstico, con el motivo. Es el caso de la papa el 28 de diciembre de 2026: 2,86 |

No se prueba otro ancho hasta que haya datos nuevos.

### Cuando el precio saltó en los últimos días

El freno de arriba mira cuatro semanas, así que un salto de tres días se le pasa. Quien cuida los métodos lo encontró el 1 de enero de 2027, en semanas anteriores a 2024: entre los casos que el freno deja pasar, estos son los que tienen el último día a más de
2 movimientos usuales de la media de la semana anterior.

| Dónde | Casos | El rango de 80 % contuvo | En los demás casos |
|---|---|---|---|
| Mayorista, los cinco alimentos, 2020 a 2023 | 83 | 61 (54 a 67) | 82 |
| Mayorista, otros 23 alimentos, mirados una sola vez | 451 | 70 (66 a 73) | 82 |
| Puesto, los cinco, 2022 y 2023 | 72 | 63 (51 a 75) | 81 |

* **La regla, desde el lunes 4 de enero de 2027:** con más de 2, ese alimento no lleva pronóstico, ni del mercado mayorista ni del puesto, y dice por qué. La pantalla promete «8 de cada 10», y ahí son 6.
* **Cómo se cuenta** (`pronostico_salto.py`): entre el último día con precio y la media de la última semana anterior a la de ese día, dividido entre lo que ese precio se mueve de una semana a la otra. Solo con lo publicado antes de ese lunes.
* **El sello lo guarda igual,** con su `salto` al lado de `movido`. Así esas semanas sirven después para ponerle nota.
* **El 4 de enero calla solo el limón.** El miércoles 30 pasó de 2,0 a 5,5 soles el kilo en el mercado mayorista: más de 15 veces lo usual.
* **Lo que se paga:** calla de 8 a 10 de cada 100 casos en años corrientes, y más ahora: entre el 7 de diciembre y el 4 de enero, 9 de 25 en el mercado mayorista. Es justo cuando más se quiere saber. En el puesto, un rango que
  crece con el salto contuvo 72: no alcanza, y ahí sigue callando.

**Para el mercado mayorista ya hay un rango que se ensancha el mismo lunes del salto:** `ultimo-dia+salto`, en `pronostico_rango_salto.py`. Pasó el examen de la validación el 2 de enero de 2027, con 28 alimentos y los 150 lunes de siempre:

| Tras un salto de más de 2 | El rango de 80 % contuvo |
|---|---|
| Con el ancho de hoy | 75,4 (73 a 78) |
| Con el que mira el salto | **85,1** (83 a 88) |
| Con el que mira el salto, en todos los casos | 80,6 |

* **Cómo funciona:** cada lunes mira, en todos los casos ya resueltos, cuántas veces su propio rango hizo falta según cuánto había saltado el precio. Con eso multiplica el ancho de ese día. El medio no cambia y un salto nunca lo angosta.
* **Hasta 5 movimientos usuales.** Más allá hubo 18 casos en siete años: sigue callando. El limón del 4 de enero, con 15, calla con las dos reglas.
* **El freno se sigue midiendo con el ancho de hoy.** Con el rango ya ensanchado, el que saltó parecería tranquilo. Un alimento entre 1,6 y 2,5 sigue llevando la regla del rango ancho, y esa calla desde 2.
* **Desde cuándo sale:** cuando la validación compare este programa con el que examinó y su firma lo nombre. Mientras, sigue la regla de 2. Se sella cada lunes desde el 4 de enero, al lado de la de hoy. Sobre los cinco alimentos da los mismos anchos que el
  programa examinado, de diciembre de 2019 a 2023.
* **Lo que se paga:** aprende desde el 9 de diciembre de 2019, como en su examen, y corre la regla simple en 82 lunes más: unos segundos.

## El sello de cada lunes

Todo lo anterior se probó con semanas que alguien ya conocía. La única prueba a ciegas es la que empieza el lunes 4 de enero de 2027: guardar cada pronóstico antes de que existan sus precios.

```
python -m enso.cadenas.pronostico_sello CARPETA CARPETA_DE_SELLOS salida.json 2027-01-04 firma.json
```

`CARPETA` tiene los archivos del SIEA recién leídos. Escribe el pronóstico de la pantalla y `2027-01-04.json`, que no se vuelve a escribir. Corre solo, sin preguntar nada, y termina con un número que dice qué pasó:

| Termina con | Quiere decir | Qué deja |
|---|---|---|
| 0 | Selló | El sello y la pantalla |
| 3 | Ese lunes ya tenía sello | La pantalla, sacada del sello que está. Correrlo dos veces no cambia nada |
| 4 | Se negó, y dice por qué | Nada. Sigue valiendo el pronóstico anterior |
| Otro | Una falla del programa | Nada |

* **Qué guarda:** lo que respondió cada regla en cada alimento, publicada o no, el precio y el día de que parte, la hora, el commit y las huellas de los datos y del propio sello. Las que compiten y no se publican
  también van, para que sus semanas cuenten como semanas que nadie vio.
* **Si falta un archivo o una biblioteca, o un archivo está roto,** se niega entero y se intenta otra vez en la ronda que sigue. Desde las seis de la tarde del lunes ya no espera: sella las que pueden y dice en `calla` por qué
  falta la otra. Lo que se paga: una falla nuestra en una atrasa a las tres unas horas; a cambio, no se pierde su semana.
* **Si a una pregunta le faltan los precios de la semana que terminó,** las otras salen sin esperarla. Esperar no sirve: un precio que se ve por primera vez el lunes ya no cuenta para ese lunes.
* **Si falta solo un alimento,** callan él y nadie más, y `calla` lo dice con su nombre (`precio-mayor.limon`). Del puesto también calla si falta su precio mayorista, que el modelo mira. Una regla que no responde y no va a la pantalla
  falta ella sola; si es la de la pantalla, calla la pregunta.
* **Pasó con los puestos en tres de los cuatro últimos eneros.** Entre el 31 de diciembre de 2022 y el 22 de enero de 2023 solo hay precio de dos días; del 28 de diciembre de 2024 al 14 de enero de 2025 y del 1 al 20 de enero de
  2026, de ninguno. En 2024 y de 2020 a 2022 no pasó. En la pantalla sigue una semana más lo que se dijo el lunes anterior, si su firma es la misma: son cuatro semanas y no hay un precio nuevo que lo cambie. Después, nada, hasta que vuelvan los precios.
* **Con qué firma:** la de `firma.json`, que `firma_viva.py` renueva, baja o retira antes de cada sello. De la pregunta que no esté ahí, la que viene con el código, que vence sola. Con el archivo roto se espera igual, y al final se sella sin
  publicar nada: usar la del código podría publicar lo que ya se retiró.
* **Cuánto se mueve cada alimento** va en cada respuesta de un precio (`movido`), y cuánto saltó en los últimos días también (`salto`). Por encima del freno o del salto nadie vio ese pronóstico. La firma que se renueva sola no los cuenta.
* **En la ronda que corre sola** lo llama `ronda.py` con `en_la_rama(datos, rama, lunes)`. Deja `sellos/<lunes>.json` y `partes/pronosticos.json` en la rama de datos.
* **Cuándo se niega:** si en Lima todavía no es ese lunes o ya pasó el martes, si los datos ya traen un día de esa semana, si la fuente viene atrasada, si el código tiene cambios sin guardar o si alguien tocó el sello que está.
* **Hasta el martes, y no más.** El precio de un día sale al día siguiente por la tarde. El miércoles el del lunes ya es público aunque el archivo no lo traiga. Lo que se paga: si el robot falla lunes y martes, esa semana
  no tiene pronóstico nuevo. El sello dice cuántos días tarde fue.
* **Lo que se paga:** la hora la pone la máquina que corre, y eso no prueba nada. Lo prueba subir el archivo a GitHub ese mismo día.
* **Por qué el día de partida:** si el índice se vuelve a empalmar, cambia de nivel. Para poner la nota, el precio de partida y el que llegó se toman de una misma edición.

### Repetir un lunes que ya pasó

```
python -m enso.cadenas.pronostico_repite CARPETA CARPETA_DE_SALIDA 2025-01-06 2026-12-28
```

Un archivo por lunes, con el pronóstico que habría salido ese día: las mismas reglas, los mismos pasos y solo lo publicado hasta entonces. Un lunes en que se habría negado deja el motivo.

* **Para qué sirve:** probar que lo que corre cada semana funciona en cualquier semana. El lunes del sello, repetido, dice lo mismo que el sello.
* **Para qué no sirve:** decir si el método es bueno. Las reglas de hoy se eligieron después de muchos de esos lunes; eso lo dice el examen.
* **En qué no es igual a lo que se habría visto:** antes de 2027 el día de publicación es un atraso supuesto, y los valores traen las correcciones que la fuente hizo después.

### Cuando el alimento viene subiendo

La validación miró cada pronóstico en calma, subiendo y bajando, con la definición escrita antes. Solo falla uno: **el del puesto, cuando ese alimento viene subiendo.** Ahí su rango de 80 % contuvo 71 de cada 100 (63 a 79; 95 casos, 32
episodios, de enero de 2024 a noviembre de 2026).

* **Qué es «viene subiendo»:** la última semana con precio contra la de cuatro antes, en veces el tamaño del medio de todos sus cambios de cuatro semanas anteriores. Más de 1. Está en `pronostico_fase.py`.
* **Qué se hace hoy:** el rango es el mismo, y la pantalla dice 7 de cada 10 en vez de 8. Las cifras están en `pronostico_fase.json`, con el nombre del modelo que se midió: a otro no se le ponen.
* **Lo que se paga:** el rango sigue siendo angosto donde más importa. Uno que se ensanche con la subida se elige con datos hasta 2023 y se sella al lado desde el 11 de enero.
* **Si ese modelo se baja a la regla simple,** el aviso no sale: a ella no se la midió así.

### Los que todavía no salen

```
python -m tools.cadenas_aspirantes --rama CARPETA_DE_LA_RAMA
```

Los modelos que aprobaron y esperan su firma, y los que solo pueden entrar por las semanas selladas, dicen lo suyo cada lunes y queda en `sellos-aspirantes/<lunes>.json`. No va a la pantalla. Lo corre
`.github/workflows/cadenas-aspirantes.yml`, el lunes a las 05:40 de Lima, y si no pudo, tres veces más hasta el martes. Está en `pronostico_aspirantes.py`.

| Pregunta | Quién | Contra quién | Qué mira |
|---|---|---|---|
| Toneladas | `chronos-2-synth-P+propio`, que pasó el examen | `arima+propio` | Las toneladas de los cinco y los feriados |
| Precio mayorista | `chronos-2-synth-P+corrige`. Ninguno pasó el examen: este cuenta desde cero | `ultimo-dia+corrige` | Los cinco precios |

* **De dónde salen los pesos:** de la página de sus autores en Hugging Face, [`autogluon/chronos-2-synth`](https://huggingface.co/autogluon/chronos-2-synth), en la versión exacta `3607918a`. Su licencia, Apache 2.0, deja usarlos, copiarlos y publicar lo que salga.
  Se corren con `chronos-forecasting` 3.0.0 y `torch` 2.16.0, sin tarjeta gráfica. Todo eso queda dentro del sello.
* **Antes de cargar nada se revisa la huella** de los dos archivos que se bajan: los pesos (`920a3344…`) y la forma del modelo (`01fd2b16…`). Son los que usó la validación en el examen, y están escritas en el código.
* **Leerlos no puede correr un programa.** Los pesos vienen en `safetensors`, un formato que solo guarda números, y la forma en un texto JSON. El código que los usa es el de la biblioteca, con su versión fija.
* **Si la página los cambia, los borra o no responde,** el trabajo termina en rojo con su motivo y no sella nada. No hay otro lugar de donde los baje solo ni un modelo que tome su puesto. Hay una copia guardada fuera del repositorio, con las mismas huellas.
* **Cuánto cuesta:** menos de cuatro minutos en cuatro procesos y cerca de 1 GB de memoria en cada uno, más la descarga de 476 MB. En el ensayo del 4 de enero de 2027, con los datos del 1, respondieron los dos.
* **El ancho de cada rango aprende desde el 24 de julio de 2023,** el mismo lunes que en el examen. Así lo sellado es lo que se examinó.
* **Va aparte de los otros sellos,** en otro trabajo. Si falla la biblioteca o la descarga, lo que sí se publica no se entera. Comparten el turno, porque guardan en la misma rama.
* **Por qué compite el que mira solo el precio** y no `chronos-2-synth-PIC`, el que fue al examen: mirar además toneladas, lluvia, cierres de vías y diésel no se notó (0,6 % menos pérdida, de −1,6 a 2,8) y pide cuatro fuentes más cada lunes. Se decidió el 2 de enero
  de 2027, antes del primer sello. Lo que se paga: si esas cuatro cosas ayudaban un poco, no se sabrá.
* **Cuándo puede entrar:** con 26 lunes sellados, y después cada 13, si falla menos que la mejor regla simple y el intervalo no incluye el cero. La cuenta la hace la validación. Si para entonces la regla en uso es `ultimo-dia+salto`, se compara con ella.
* **Lo que se paga:** los pesos viven en una página ajena. Si la página cae un lunes y un martes, esa semana no cuenta para nadie. En la pantalla queda entonces lo del lunes anterior, una semana más.

**Cómo saldrán las toneladas en la pantalla** (`pronostico_abasto.py`, apagado):

* La ronda no corre ese modelo: lee lo que selló el lunes y lo pone con su firma. Lo que se ve es lo mismo que después se compara con lo que pasó.
* **Se prende** cuando `pronostico_acierto.json` nombra a `chronos-2-synth-P+propio`, y se publica con la firma de la validación. Mientras tanto no sale ni en el estado.
* El lunes, hasta que llega el sello de las 05:40, sigue lo que se dijo el anterior, con su fecha. Sin sello de este lunes ni del anterior no hay pronóstico de toneladas, y el estado dice por qué.
* **No lleva freno:** la validación miró si alguna manera de moverse lo pedía, con la regla escrita antes, y ninguna lo pide. Por eso tampoco trae `movido`.
* **Nadie toma su puesto solo.** Las dos versiones de la regla simple fallaron su examen: la que se ponga en su lugar tendrá que llevar su propia firma.

## La competencia de cada semana

```
python -m enso.cadenas.pronostico_reentrena CARPETA CARPETA_DE_SALIDA 2027-01-11 CARPETA_DE_LA_RAMA
```

* **Ningún modelo guarda lo que aprendió.** Cada lunes aprende otra vez desde cero con todo lo publicado hasta ese día. No hay un archivo de pesos que envejezca o se pierda, y el pronóstico se puede repetir con los datos y el commit.
  Lo que se paga son minutos: con el precio en el puesto, el pronóstico del 28 de diciembre, con las tres preguntas, tardó once en dos núcleos, y la competencia de 104 lunes, siete. El trabajo se corta a los 30.
* **Quiénes compiten:** el que está en uso, repetir el último precio y los candidatos, en los mismos lunes, 104 como máximo.
* **Con qué semanas:** la nota de un lunes sale de semanas que ese modelo no conocía. Además, cada pregunta cuenta desde un lunes posterior a los datos con que se escribieron sus recetas. Si el examen está pendiente, cuenta desde
  el 4 de enero de 2027: poner notas antes sería abrirlo.
* **No decide.** Deja `notas.json`, con la pérdida de cada lunes y cuánto contuvo cada rango, y `detalle-*.csv`, con cada pronóstico y lo que pasó. Con eso la validación decide.
* **Caso por caso.** `preguntas.*.casos` trae un renglón por lunes, alimento, semana y regla: lo que pasó, la pérdida y si cayó dentro de los rangos de 50, 80 y 90. Son pronósticos repetidos hoy.
* **Lo que de verdad se dijo.** `sellados.*` trae los mismos renglones para los sellos que ya tienen respuesta. Un sello que alguien tocó detiene la competencia.
* **Si el índice cambia de nivel** después de sellar, el sello se lleva al nivel nuevo con la mediana de los diez días que guardó en `parteDe.ultimos`. Una corrección de la fuente en un solo día no lo mueve.
  Lo que se paga: si la fuente corrige más de la mitad de esos diez días, se toma por otro nivel y la nota perdona ese error.
* **Si falla** (fuente atrasada, falta una biblioteca), no escribe nada, termina con 4 y sigue el que estaba.

## Qué espero, escrito antes

* A una semana, 5 a 15 % menos error que `ultimo`, casi todo por usar el último día.
* De dos a cuatro semanas, poco: 0 a 5 %. En precios agrícolas diarios de la India, los modelos entrenados con ellos tuvieron más error absoluto que repetir
  el último precio ([Charan y otros, 2026](https://arxiv.org/pdf/2612.05503)).
* Las toneladas se pronostican mejor que el precio, porque vuelven a su nivel de siempre.
* La lluvia y los caminos agregan poco en el promedio. Si ayudan, será en pocas semanas.

Si sale mucho mejor que esto, lo primero es buscar una fuga de datos del futuro.

## Cuándo entra un modelo

Las reglas son de la validación: 5 % menos pérdida que el mejor simple, un intervalo que no incluye el cero contando todos los que se probaron, y rangos que
aciertan lo que prometen. Van tres finalistas como máximo. **Si ninguno gana, se publica el pronóstico simple con su margen real.**

Además tiene que correr sin tarjeta gráfica, en pocos minutos, una vez por semana. Entre dos que empatan, gana el más simple.

## Lo que salió en 2022 y 2023

Las notas se abrieron juntas, el 1 de enero de 2027, cuando terminó la última de las 71 corridas. Cuánto menos pierde cada familia que la mejor regla simple, en %, con el mejor de sus juegos de datos:

| | Precio mayorista, contra `ultimo-dia` | A 1, 2, 3 y 4 semanas | Toneladas, contra `arima` | A 1, 2, 3 y 4 semanas |
|---|---|---|---|---|
| `chronos-2-synth` | **+9,6** [5,6 a 13,3] con `PIC` | 7, 9, 10, 11 | **+7,2** [1,9 a 12,1] con `P` | 9, 7, 6, 7 |
| `toto-2` | **+6,7** [3,2 a 9,9] con `P` | 6, 7, 6, 7 | +4,9 [1,6 a 8,3] con `PIC` | 6, 5, 5, 4 |
| `junta` | **+5,2** [2,2 a 7,8] con `PI` | 5, 5, 5, 6 | +3,6 [−0,5 a 7,4] con `PI` | 4, 3, 3, 4 |
| `red` | +3,2 [−1,0 a 6,8] con `PI` | 3, 2, 3, 4 | +3,7 [−1,0 a 8,3] con `P` | 5, 3, 4, 3 |
| `arboles` | +2,3 [−2,3 a 6,3] con `PIC` | 4, 1, 2, 3 | −2,9 [−10,8 a 3,4] con `largo` | 0, −5, −5, −2 |
| `lineal` | +2,1 [−2,3 a 5,7] con `PIC` | 2, 1, 1, 3 | −5,4 [−13,5 a 0,9] con `largo` | −3, −8, −7, −4 |
| `var` | +1,0 [−3,8 a 5,1] con `P` | 3, 1, 0, 0 | −3,6 [−6,8 a −0,7] con `P` | −4, −3, −3, −4 |
| `tabpfn` | +0,4 [−4,6 a 4,9] con `PI` | 1, 1, 0, 0 | −2,7 [−10,1 a 3,6] con `PI` | 0, −3, −4, −3 |
| `ets`, `arima` | −2,6 y −2,7 | | −3,7 `ets`; `arima-largo`, −3,6 | |
| `chronos-2`, contaminado, de referencia | +6,1 [2,6 a 9,1] con `PI` | | +4,8 [0,7 a 8,8] con `PI` | |

En negrita, los que cumplen todo: 5 % o más, intervalo sin el cero y rangos que aciertan lo que prometen.

* **Al examen van, por la regla escrita antes:** en los precios, `chronos-2-synth-PIC` y `toto-2-P`; en las toneladas, `chronos-2-synth-P`. Los corre `python -m enso.cadenas.pronostico_finalistas`.
* **En palabras, el precio:** a una semana el centro se aleja lo mismo que con la regla simple (8,3 % contra 8,4) y a cuatro, menos (15,8 contra 17,9). El rango de 80 %, a cuatro semanas, es 12 % más angosto y acierta
  igual; a una semana es 12 % más ancho. **Las toneladas:** se alejan 6,6 % contra 7,8 a una semana, y 7,6 contra 8,5 a cuatro.
* **Lo que aportan los otros indicadores, en la familia que va al examen: no se ve.** En los precios, las toneladas ponen 1,5 % [−1,0 a 4,4], y la lluvia, los cierres y el diésel juntos, 1,1 % más [−1,4 a 3,5]. En las toneladas, el
  precio quita 1,8 % [0,3 a 3,7]. Una por una, en [pronostico-senales.md](pronostico-senales.md). Seis años más de historia tampoco ayudan: +0,3 % en `arboles` y +0,1 en `lineal`.
* **En fin de año las toneladas siguen fallando.** Los 15 lunes del 29 de noviembre al 23 de enero, su rango de 80 % contuvo 69. El calendario de feriados no alcanzó: la semana antes de Navidad llega bastante más de lo que dice, y
  la de Año Nuevo, menos. La validación pide 70 o no publicar nada en esas semanas. En los precios contuvo 87.

**Salió mejor de lo que esperábamos, así que lo primero fue buscar el error propio:**

| Qué se probó | Qué dio |
|---|---|
| Cambiar por ruido los 62 123 datos publicados desde el 13 de marzo de 2023 | Ningún pronóstico de ese lunes cambió, en los tres finalistas |
| Cada año por separado | Precio: 8,5 en 2022 y 10,4 en 2023. Toneladas: 5,1 [−2,1 a 11,9] y 9,0 |
| Sin un alimento, el que sea | Precio, de 7,8 a 10,5. Toneladas, de 5,4 a 8,3. Sin la zanahoria es cuando menos ganan |
| Sin sus cinco mejores lunes | Precio, 7,5 [4,1 a 10,9]. Toneladas, 5,0 [0,4 a 9,4] |
| Que el mejor de todos los probados saque eso por azar | Precio, menos de 1 vez de 1000. Toneladas, 25 de 1000 |
| Que los haya visto antes | Se entrenó solo con series inventadas ([Ansari y otros, 2025](https://arxiv.org/abs/2510.15821)). Y el que sí vio series públicas de esos años, `chronos-2`, pierde más que él |

**Las toneladas están más flojas que el precio:** en 2022 solas el intervalo toca el cero. El examen decide.

**Un error mío, encontrado después de abrir las notas.** El programa metía en `junta` todo lo que hubiera corrido, también los modelos grandes y el contaminado. Así daba 7,3 % en los precios y 6,5 en las toneladas, y habría ido al
examen de los precios en lugar de `toto-2`. Con los cinco propios, como estaba escrito, da 5,2 y 3,6. Las dos cuentas están en el registro.

**Lo que cuesta correrlo:** contesta en unos segundos por lunes, sin tarjeta gráfica, con 480 MB de pesos que hay que bajar y una biblioteca más. Licencia Apache 2.0. Lo que se paga: nadie puede decir en una línea por qué dice
lo que dice, y depende de que la página de los pesos siga en pie. Si no baja, sale la regla simple.

### Lo que dijo el examen

Lo corrió la validación el 2 de enero de 2027, una sola vez, con los 150 lunes del 22 de enero de 2024 al 30 de noviembre de 2026 y con las condiciones escritas antes.

| Pregunta | Finalista | Cuánto menos falla que la regla simple | El rango de 80 % contuvo | Veredicto |
|---|---|---|---|---|
| Precio mayorista | `chronos-2-synth-PIC+corrige` | 4,98 % (2,0 a 8,0); se pedía 5 | 80 | No pasa |
| Precio mayorista | `toto-2-P+corrige` | 4,4 % (0,4 a 8,4) | 80 | No pasa |
| Toneladas | `chronos-2-synth-P+propio` | 10,4 % (5,4 a 15,3) | 80,5; en fin de año, 81 | **Pasa** |

* **En los precios sigue la regla simple,** `ultimo-dia+corrige`. El mejor falló 4,98 % menos, pero su intervalo va de 2,0 a 8,0 y la vara, escrita antes, era 5. Desde julio de 2026 no le gana a la regla: −0,3 y −6,9 %. Solo puede entrar por la competencia de cada semana.
* **En las toneladas, es el primer modelo que le gana a la regla simple.** También a un ARIMA con ondas de un año, que nadie había corrido: 6,0 % menos (2,2 a 9,7). Sin sus diez mejores lunes, 6,8. En el limón y el tomate, cada uno solo, no se ve ventaja, y
  desde julio de 2026 gana 0,5 %. No sale en la pantalla hasta que la validación firme su archivo.
* **Nadie prueba otra variante con esos 150 lunes:** para estas dos preguntas ya se gastaron.

## Lo que se paga con cada decisión

| Decisión | Lo que se paga |
|---|---|
| Cuatro semanas, y no más | No sirve para planear una campaña |
| Pesos de las variedades del año anterior | El índice sigue lo que llega, con un año de atraso |
| Completar las toneladas de una semana a medias | Trae casi tanto ruido como el cambio normal de una semana. La alternativa es partir de una semana más vieja |
| Cinco alimentos con nota | Lo que se concluya vale para esos cinco |
| Elegir con dos años | Una crisis cayó ahí: los bloqueos de diciembre de 2022 a marzo de 2023 y el ciclón Yaku. La próxima será distinta |
| Lista cerrada de modelos | Quizá quede fuera uno mejor. A cambio, el ganador no es el más suertudo de cien |

## Cómo se rompería esto, y qué lo evita

* **Un dato del futuro se cuela.** El banco corta por fecha de publicación; una prueba reemplaza por ruido todo lo publicado desde ese lunes y el
  pronóstico tiene que salir idéntico.
* **Se elige por suerte.** Todo lo que recibió nota queda en el registro, también lo que perdió.
* **El modelo calla cuando es difícil.** Ese lunes lleva el pronóstico del rival, como pasaría en la vida real, y la falla se cuenta. Con más de 5 % de
  fallas no se aprueba.
* **La fuente cambia o se atrasa.** Otras columnas, un valor vacío, una fecha imposible o una fila repetida detienen la lectura con un mensaje que dice
  dónde. Una semana atrasada alarga el salto y ensancha el rango.

## Qué cambió después del diseño

* **31 de diciembre de 2026, antes de la primera nota de un modelo.** Ya se conocían las notas de las reglas simples, puestas por la validación. De la revisión
  aparte del diseño: se define `junta`, la red usa diez semillas, `tabpfn` aprende de cinco alimentos, entran dos modelos grandes que no vieron series públicas,
  los rangos se corrigen siempre y la lluvia ya no se puede «descartar». De la validación: quien calla lleva el pronóstico del rival, y el examen empieza el
  22 de enero de 2024.
