# «Cómo se conecta»: qué trae su documento y qué no puede decir

Una pantalla nueva del Tablero, en construcción, que muestra cómo se empujan la lluvia, las vías, el combustible, las cosechas, lo que llega a Lima y los
precios. Esta página fija el documento que une los modelos con la pantalla, `tablero-cadenas/1`. Lo revisa
`public/assets/js/tablero/cadenas/documento.js`, con cada regla en su archivo (`reglas-….js`): la misma revisión para la página, las pruebas y quien publica.

## Dos preguntas que no se mezclan

* **¿Qué va a pasar?** Un pronóstico. Vale por cuánto acierta en semanas que nunca vio.
* **¿Cuánto mueve una cosa a otra?** Un efecto. Vale por cómo se separó de otras causas.

Lo que más ayuda a pronosticar no es por eso una causa ([Mullainathan y Spiess, 2017](https://www.aeaweb.org/articles?id=10.1257/jep.31.2.87)). Por eso van en listas
distintas del documento, y los aportes explican un cambio **que ya pasó**, nunca el pronóstico.

## Las listas

| Lista | Qué es |
|---|---|
| `nodos` | Cada cosa que se mide: valor de hoy con su fecha, lo usual y cómo se calculó, su historia, su fuente y a los cuántos días vence. Un precio trae además `reciente`: lo que costó el último día, cuatro semanas antes, de qué variedad y lo usual de esa variedad en la época de ese día (`reciente.normal`): es lo que se pone al lado de ese precio, porque lo usual de la semana anterior no habla de él. `precio` es al por mayor y `consumo`, lo que paga quien compra en el puesto: no son la misma variedad ni los mismos días, y la pantalla no resta uno de otro como si fuera la ganancia de alguien. `usuales` es lo usual de cada una de las últimas 26 semanas; `sueltos`, los días que siguen a la última semana entera, cada uno contra ese mismo día de las cinco anteriores. Lo usual de un precio va en soles de la semana que se compara: cada año se lleva con el índice de precios al consumidor de Lima (BCRP, PN38705PM). Lo usual de unas toneladas lleva lo que creció lo que llega a Lima (`crecimiento.py`): un mismo factor para todos los alimentos, para el total y para cada lugar, y `normal.como` dice de cuánto es. `normal.anos` es el primero y el último de los años con que se compara. `usualesQueVienen`, en los precios, es lo que suelen costar las cuatro semanas del pronóstico: en el nodo, el índice de todas las variedades; en `reciente`, la variedad de ese precio. `suele`, en los precios, dice entre cuántas veces y cuántas veces lo usual quedan 8 de cada 10 semanas corrientes (`[0.69, 1.67]`), con el mismo corte que `origenes.suele`: una de cada diez queda debajo y una de cada diez, encima. Sirve para la semana y para un día suelto, que no se aparta más. Se compara con `hoy.valor / normal.valor`, o con `reciente.valor / reciente.normal.valor`; `reciente.indice` no va sobre `reciente.normal`, que es de una variedad. Es `null` si no hay 104 semanas con que decirlo. Cada `consumo` trae `visitas`: las últimas nueve semanas día por día, de una misma variedad al por mayor y en el puesto. `precio-cinco` y `consumo-cinco` son el promedio simple de los cinco alimentos en esas variedades: es para lo único que vale lo medido del mayorista al puesto |
| `origenes` | De dónde salió lo que llegó: cada semana, las toneladas de cada departamento y provincia, y lo que suelen mandar en esa época. Es una cuenta, no un efecto: puede decir «dejó de llegar de», nunca «por». `suele` es cuánto se aparta ese alimento de lo usual 8 de cada 10 veces, en %, juntando una y cuatro semanas: dentro de ahí no es noticia. `atras`, en el total y en cada departamento, son las mismas semanas de uno, dos… años antes, tal como llegaron: `atras[0][k]` es de 52 semanas antes de `semanas[k]`, y va en blanco (`null`) si esa semana vino incompleta. `suele` se mide hasta el 28 de junio de 2026: con la emergencia adentro la vara se estira |
| `caminos` | Qué parte de lo usual de cada alimento tiene hoy una vía nacional cortada en su camino a Lima, dónde, desde cuándo y si hay otro camino. `parte` es lo que ese origen suele pesar y `ahora`, lo que pesó en las últimas cuatro semanas: para decir cuánto hay en juego vale la mayor de las dos, porque quien cubre un faltante pesa más que de costumbre. Es una cuenta: dice «tiene una vía cortada», nunca «dejó de llegar». `viaje`, solo en un origen con la vía cortada y otra abierta: cuánto más combustible gasta un camión que da la vuelta, contra el de antes por la vía de siempre, en % (`pct`: `via` la vuelta sola, `diesel` el precio solo, `extra` lo que agregan por ir juntos, `juntos` el total) y en céntimos por kilo (`centimos`, del camión que gasta poco y vuelve cargado al que gasta mucho y vuelve vacío), los kilómetros de cada ruta y los dos precios con su día (`antes`, `hoy`). Un diésel más barato que el de antes da `diesel` y `extra` bajo cero. Es el costo del viaje, no el precio de la comida ([flete.md](flete.md)) |
| `enlaces` | Qué se sabe del vínculo entre dos nodos, con su signo, su tamaño con rangos de 80 y 95 %, cuánto tarda y sus pruebas. `sentido` (`alza` o `baja`) va cuando lo medido vale en una sola dirección: así dos nodos pueden tener dos vínculos, uno por sentido. Uno de esos no reparte un cambio (`aportes`) ni da una curva (`respuestas`) |
| `juntos` | Pares que podrían potenciarse: cuánto más pesan juntos que por separado |
| `aportes` | De un cambio que ya pasó, cuánto puso cada causa probada y cuánto queda sin explicar. Si dos se potencian, su extra es una parte más, con `de` y `con` |
| `pronosticos` | Las semanas que vienen, con rangos, la referencia simple y cuánto acertó en la prueba. `paso` es lo que ya ocurrió después de hacerse, y si quedó dentro del rango que se dibuja, el de 8 de cada 10 (`dentro`), y del de 9 de cada 10 (`dentro90`). Salirse del primero pasa 2 de cada 10 veces; salirse del segundo lo desmiente |
| `limites` | Cuánto aguanta cada cultivo: el límite, en qué etapa, de qué estudio sale, en qué provincias se pasa (`lugares`, con el promedio de las últimas cuatro semanas enteras, hasta el domingo `hasta`; `serie`, `usuales` y `etapas` dicen lo mismo que `valor`, `usual` y `enEtapa` en cada domingo de `semanas26`, y el último es el de hoy) y, solo para la papa de la costa, en qué mes se vería en la cosecha (`cosechas`; `desde` y `hasta` son el primer y el último día de las semanas que entran en su temperatura, no los de hoy). Puede faltar. `cuenta` dice si hay campos en esa etapa: pasar el límite fuera de ella no daña nada. La temperatura es una estimación ([cultivos.md](cultivos.md)) |
| `limites[].frescas`, `limites[].sinDecir` | Las provincias que mandan ese alimento a Lima y no están en `lugares`. `frescas`: se miden, y en medio año ni la parte más baja de sus campos se acercó al límite; `valor` es lo de las últimas cuatro semanas. `sinDecir`: los nombres de las demás, porque tienen campos tibios y fríos, porque el censo casi no les vio ese cultivo o porque falta su temperatura. «Fresca» es que el calor no pasa el límite, **no que la cosecha vaya bien**. Las que mandan menos de 0,5 % no se nombran. Pueden faltar |
| `limites[].casos` | Lo que todavía puede cambiar, con tres calores: el de un año usual, el de 1998 y el de 1983. Solo con la firma de quien valida (`firma`). Ver [los tres casos](#los-tres-casos). Puede faltar |
| `avisos` | El precio al por mayor de uno de los cinco saltó: en dos días de mercado seguidos costó 1,5 veces lo usual o más. Casi siempre viene vacía. `frase` cuenta qué pasó otras veces **con otras 31 verduras** y se imprime tal cual; `despues` y `cualquiera` son las dos cifras de cada 10, la de después de un alza y la de una semana cualquiera. `salto` y `ahora` dicen cuántas veces lo usual llegó a costar en los dos primeros días y cuánto cuesta hoy, del índice: no hay soles, porque nadie paga un índice. En `cuenta`, `mitad` es a cuántas veces lo usual llegó la del medio de las otras, y `asi`, cuántas fueron como esta o más; las tres, `salto.veces` también, por el más alto de los dos primeros días. Vale hasta `hasta`, una semana desde el segundo día. Puede faltar ([`alzas.py`](../../../python/enso/cadenas/alzas.py)) |
| `repeticiones` | Algo que pasó varias veces igual, año por año, y cómo va este. Hoy, una: la lluvia de Sullana y el limón de setiembre. `anos` son los que pasaron la raya (`umbral`, en mm de enero a abril), elegidos por la cuenta. `lluvia` va por mes, de noviembre del año anterior a diciembre, y `semanas`, sumando desde enero; `cosecha` y `usual`, por mes, en miles de toneladas; `secos.semanas` es lo más que llevaba un año seco en cada semana; `secos.cosechas`, lo que dio cada año seco en agosto y setiembre juntos contra lo usual sin él mismo; y `secos.frase`, lo firmado de ellos, o `null` si el Banco Central corrigió un mes y ya no es cierto. En `ahora`, `antes` es lo más que había llovido en noviembre y diciembre desde 1998, con su frase, o sin ella si ya no es cierta; un mes en `null` no ha empezado o le falta una semana: no es un cero. `precio` es cuánto costó el kilo en agosto y setiembre de cada año, en soles del mes `soles`, con su frase firmada; va en `null` cuando se cierra un año que nadie ha vuelto a contar. `ahora.apuesta` va si este año pasó la raya, y dice cómo salió lo que se escribió antes, también si falló: `primera` y `segunda`, de lo que llega, en % (`cumple` si sale eso o menos), y `precio`, en soles (`cumple` si sale eso o más). Puede faltar ([`limon_lluvia.py`](../../../python/enso/cadenas/limon_lluvia.py)) |
| `sustitutos` | Lo que se come en lugar de un alimento que falta. Hoy, solo la papa, y casi siempre va vacía. Sale si las dos mitades son ciertas: falta 10 % o más de papa y las mismas calorías cuestan con camote y con yuca menos de la mitad; y los dos no alcanzan para cubrirla. `comidas` trae, en las últimas cuatro semanas enteras (`desde`, `hasta`), soles por kilo (`kilo`), soles por 1 000 kcal (`energia`), lo que se bota al pelar (`bota`, en %; `null` es que nadie lo midió y se dice «sin pelar») y toneladas por semana (`null` en el arroz: lo del Gran Mercado no es todo lo que come Lima). `falta` es lo que falta por semana contra `usual`; `bastaria`, lo que tendrían que traer entre los dos contando sus calorías; y `record`, lo más que trajeron en cuatro semanas. `frases` se imprimen tal cual, y `kilo`, `olluco` y `arroz` van en `null` cuando dejan de ser ciertas. La de `falta` dice, a la centena, lo que faltó, lo que llegó de los dos, lo que bastaría contando sus calorías y lo más que ha llegado. `recomienda` dice quién lo aconsejó y qué día: la página no aconseja. Puede faltar ([sustitutos.md](sustitutos.md)) |
| `basicos` | Cuánto costará comer lo básico en cada departamento, las cuatro semanas de `desde` a `hasta` contra las cuatro anteriores, en %. `cambio` son sus rangos; la pantalla usa el que da `rango` y la frase firmada, que arma `costaria` (los dos en `reglas-canasta.js`): el de 8 de cada 10 (`p10`, `p90`) o, si queda todo de un lado del cero, el de 9 (`p05`, `p95`). `acierto` es su examen: `cobertura80` de ese departamento, y `mejora` y `li95` de todos juntos. Vale hasta `vale`, el martes que sigue. Van los 19, también el que calla: `cambio` en `null` y por qué en `motivo`. `yaCambio`, que puede faltar, es lo que **ya pasó**: una cuenta, no un pronóstico. Dice cuánto más costaron (`pct`, en %) las cuatro semanas de `desde` a `hasta`, que terminan el domingo de antes, que las cuatro anteriores, y entre qué cifras cayeron 8 de cada 10 de esos cambios desde 2019 (`usual`). No se suma con el rango. **No dice quién pasará de 10 %: eso se probó y no se sabe.** Puede faltar ([pronostico-canasta.md](pronostico-canasta.md)) |
| `menosLlega` | Una sola cosa, no una lista. Cuando una semana llega menos, cuánto más arriba suele estar el precio a la siguiente, **en promedio de otras 25 verduras**. `frase` y `vuelve.frase` van siempre juntas y tal cual. `sube` es la cifra de donde sale el «3 % o más»: su borde de abajo. `semanas` es cuánto más arriba queda a una, dos, tres y cuatro semanas si la falta dura una sola: sirve para dibujar cómo se apaga. Sus números no se imprimen, y **esa línea no va al lado de un alimento al que todavía le falta 10 % o más**: mientras la falta sigue, el precio sigue subiendo (10,8, 14,6, 17,1 y 17,6 % en esas cuatro semanas, en la cuenta de quien valida). Va al lado de un alimento que llegó con menos de lo usual, nunca del limón. Puede faltar ([metodos.md](metodos.md), sección 7) |
| `bloqueos` | Qué pasó con la comida fresca de la ciudad que queda detrás de un cierre por protesta. Una sola entrada, con dos frases firmadas que van **siempre juntas**: `dias`, el cierre corto (`no-se-ve`, con su `rango` de 95 %, sus `episodios` y cuántas `ciudades`), y `semanas`, el bloqueo del sur (`cuenta`: un caso, con las diez ciudades que informaron, de la que más subió a la que menos, y en `sinInformar` la que dejó de hacerlo). Viene con el código, en `partes/bloqueos.json`; la hace `efectos_bloqueos.py`. Se muestra solo si un corte de `caminos` lleva `protesta: true`. Puede faltar |
| `caras` | Un alimento que lleva un mes o más al doble de lo usual, y qué pasó las otras 50 veces que una verdura estuvo así. Hoy puede salir para papa, cebolla, tomate y zanahoria; **nunca para el limón**, que en los años de lluvia volvió y a los seis meses estaba a 3 o 4 veces lo usual. `desde` es el lunes de la semana en que su promedio de cuatro semanas llegó al doble, y `seisMeses`, hasta cuándo vale lo que se cuenta. Las `frases` van tal cual. `lentas` es la cuenta de las que tardan en crecer como la papa, que vuelven más despacio: viene solo con papa, cebolla y tomate, y ahí va **siempre** junto a `todas`. `ultimas` son las dos que terminaron dentro de este El Niño y salieron peor: se puede poner debajo, no quitar sin ver. Sale sola cuando el precio vuelve (1,25 veces lo usual o menos), a los seis meses, o si lo que empezó desde julio de 2026 deja de parecerse a lo de antes ([metodos.md](metodos.md), sección 8). Puede faltar |
| `respuestas` | Para «qué pasaría si»: la curva por semana en cinco niveles o más, y si sale de un efecto medido aquí o de un estudio |

### Los tres casos

`limites[].casos` dice qué pasaría con lo que **todavía no se decide**, si las noches que faltan fueran como las usuales, como las de 1998 o como las de 1983. Las cosechas que ya pasaron su etapa no están aquí: su
cifra está en `cosechas`.

| Campo | Qué es |
|---|---|
| `evidencia` | `"cuenta"`. El límite sigue siendo `estudio` |
| `nombres` | `"usual"` y los dos años, y en ese orden van las tres cifras de cada `da` |
| `fuente` | De quién es la temperatura de esos dos años |
| `ahora` | Cuántos °C sobre lo usual van las últimas cuatro semanas (`desde`, `hasta`), y cuántos iban esas mismas semanas en torno al verano de 1998 y al de 1983 (`entonces`: de agosto a diciembre son las del año anterior). Por lugar, en `da`. Es para que nadie tome 1983 por lo peor que puede pasar. Puede faltar |
| `cosechas` | Solo la papa de la costa: por lugar y mes de siembra, las semanas que entran (`desde`, `hasta`), qué parte de lo que su región siembra de abril a setiembre, la campaña de la costa, va en ese mes (`parte`: no es del año; en la región Lima, el 14 % se siembra en los otros seis meses, casi todo en la sierra), y en `da`, los grados, cuánto pasan el límite y cuánto se pierde contra un año normal. Si unas semanas ya pasaron, pesan igual en los tres |
| `juntas` | Todas las `cosechas` de un lugar como una sola. Cada una pesa su `parte`; la `parte` de aquí es la suma |
| `anos` | Por lugar, cuántos °C sobre lo usual fue cada mes de 1998 y de 1983 (`sobre`, de enero a diciembre), y en `separan`, desde qué mes 1983 le llevó más de 0,9 °C a 1998. Hasta ahí, mirar las noches no dice a cuál se parece este año: dice cuándo volver a mirar. `null` si antes 1998 ya le llevaba más que eso a 1983: los dos años se distinguían. Puede faltar |
| `abasto` | De la papa que llegó a Lima en los meses de esas cosechas, qué parte salió de los lugares que pierden algo en alguno de los casos (`pct`), una cifra por cada una de las cuatro últimas temporadas que ya terminaron, y de cada lugar. Dice de dónde viene, **no cuánto faltará**. Cuenta la provincia entera, también su sierra. `sinPerder` son los que no pierden en ninguno, y no suman. `sinNombrar` son los lugares que el mercado nunca nombra: su papa llega a nombre de otro (la de Islay, al de Arequipa). Puede faltar |
| `lima` | De cada 100 kg de ese alimento que entran a Lima en `meses`, entre cuántos y cuántos faltarían en cada caso (`da`, en el orden de `nombres`): lo que cada lugar perdería en su chacra, por lo que ese lugar mandó a Lima en esos meses en cada una de las cuatro temporadas de `abasto`. Supone que nadie manda más para cubrirlo y que se siembra lo de siempre. Va `null` donde ningún lugar que el mercado nombra pierde: no es un cero. Puede faltar |
| `meses` | Los demás límites, que no tienen cifra de pérdida: los grados de cada mes que no ha empezado, de aquí a un año y solo de abril a diciembre, si hay cultivo en esa etapa, y en `pasa`, en cuáles se pasa el límite en cada caso |

- **No son un pronóstico.** La página no dice cuál de los tres es más probable, ni que 1983 sea lo peor que puede pasar. `ahora` se dibuja al lado de los casos. Las cosechas juntas se rotulan con sus meses («lo que se siembre de abril a julio»), nunca «toda la papa».
- **El rango (`menos`, `mas`) es solo el del estudio:** de 4 a 13 % por grado.
- **«Un grado más»** no es un caso: se dice con `pierde`.
- **`alMenos: true`** quiere decir que el calor pasa lo más alto que se probó, 21,7 °C. `pct` se queda en la pérdida de ese tope y se imprime «más de».
- **Lo usual de aquí es de esos mismos días**, y el de `lugares` y `cosechas` es del mes. Pueden diferir hasta 0,35 °C.
- **Sin `firma` no sale, y solo sale lo que la firma cubre:** en `cultivos-casos.json`, `alimentos`. Hoy, la papa. La pone quien valida, no quien lo hizo.

## Qué se sabe de cada vínculo

| `evidencia` | Qué pide | Qué puede decir su frase |
|---|---|---|
| `efecto` | 8 episodios separados o más, un rango de 95 % que deja fuera el cero, [sus nueve pruebas](#las-pruebas-de-un-efecto) y la firma de quien lo revisó aparte | «sube», «baja», «empuja» |
| `asociacion` | 4 episodios o más y un rango de 95 % que deja fuera el cero, del mismo signo | Tiene que decir «suele», «van juntos», «coinciden» o «a la vez». Un verbo de causa detiene el dibujo |
| `no-se-ve` | 4 episodios o más y un rango de 95 % que incluye el cero. Se midió y no se nota: es un resultado, y la pantalla dice qué tan grande podría ser | Tiene que decir «no se ve» |
| `estudio` | La cita y su enlace | «según…» |
| `cuenta` | Una cuenta del **costo** con datos publicados, no un efecto: sus céntimos en orden (`centimos.por10`), de dónde salen los datos (`fuente`) y la firma de quien la repitió. No reparte un cambio ni da una curva | Tiene que decir «costo». Un verbo de causa detiene el dibujo |
| `sin-dato` | Nada, y no trae cifra | No trae frase ni sale en la pantalla. Lo que se cree y por qué falta va en `motivo`, que es para quien trabaja en esto |

### Las pruebas de un efecto

Cada una va con su número en [la validación](validacion.md), qué se miró y si pasó (`true`, `false`, o `null` si no dice nada). Un efecto con una prueba inventada, repetida o
que falta no se dibuja.

Una prueba tan imprecisa que no vería ni un tercio del efecto va con `null`: quedar quieto en ella no es pasar.

| Tienen que pasar | Tienen que estar |
|---|---|
| `E1` episodios separados · `E2` antes de la causa no pasa nada · `E3` lo que no debe moverse no se mueve · `E4` al azar no sale · `E5` no depende de un caso · `E6` dos caminos dan lo mismo · `E9` corregido por todos los vínculos probados | `E7` qué tan fuerte tendría que ser una causa escondida: solo informa · `E8` lo calculado sin 2026 contra lo que pasó en 2026: si falla (`false`) ya no es un efecto; si no dice nada (`null`) la pantalla lo dice |

## Las reglas

| Regla | Qué detiene |
|---|---|
| K1 | Otro esquema, una lista que falta, o un documento que no dice si sus cifras son de ejemplo |
| K2 | Un hueco sin motivo, una fecha que no existe, una serie desordenada o con días posteriores a cuando se hizo el documento, un último precio que no dice de qué variedad es, un día suelto sin con qué compararse, o precios día por día que no dicen de qué variedad son |
| K3 | Un vínculo que dice más de lo que probó, une algo que no está, o dos que unen lo mismo sin decir cada uno su sentido |
| K4 | Rangos en desorden, un efecto que no se distingue de cero, o un signo que su cifra contradice |
| K5 | Una frase de causa sobre algo que solo va junto, una que no dice que solo va junto, o un estudio que no se dice, o una cuenta del costo que promete un cambio |
| K6 | Aportes que no suman el cambio, o de una causa no probada hacia ese mismo nodo |
| K7 | Un pronóstico dado por publicable sin haber ganado su lugar ([abajo](#cuándo-se-publica-un-pronóstico)) o sin firma, o hecho con datos de más de 14 días antes que los de la página. Y uno que calla lo que se vio después, o que se da por publicable cuando eso ya lo desmintió |
| K8 | Un «qué pasaría» de un vínculo no probado ni publicado, que no dice de cuál de los dos sale, o con valores que nunca se vieron |
| K9 | «Se potencian» si el extra no se distingue de cero en unidades **y** en porcentaje, con menos de 8 episodios, sin las pruebas o sin firma. Y también callarlo sin decir por qué cuando el rango lo distingue |
| K10 | Lugares que no suman lo que llegó, más de 10 % sin lugar, una provincia sin su departamento, una provincia que pasa a su departamento, o un lugar repetido, sin nombre o fuera del mapa |
| K11 | Caminos que no suman 100, un corte sin vía, provincia, motivo o fecha, un mismo cierre contado varias veces, o un corte colgado de «otros», que junta caminos distintos. Una vuelta (`viaje`) donde no hay que darla, con un diésel de hace más de dos semanas, cuyas partes no dan el total, o cuyos céntimos no son esos porcentajes |
| K12 | Un texto para la pantalla que habla del trabajo: qué falta medir, qué está en prueba, qué se cree o qué falta aprobar. Eso va en `motivo` y en [lecturas.md](lecturas.md) |
| K13 | Un límite sin estudio, sin unidad o sin etapa; un lugar cuyo «pasa», «en el límite» o «dentro» no es lo que dicen sus grados, o que dice contar sin campos en esa etapa (o al revés); unas semanas de atrás que no son 26 domingos seguidos hasta hoy; una temperatura de hace más de dos semanas; cuánto se pierde donde eso no se sostuvo, o sin decir hasta dónde se probó; y una cosecha repetida, de otro año, de un lugar que no está en la lista, cuya pérdida no sale de sus grados o cuyos días no son semanas ya pasadas entre la siembra y la cosecha. De los tres casos: sin firma, sin decir de quién es la temperatura, o con un año que no ha terminado; una cosecha ya decidida, o de dentro de más de un año; una pérdida que no sale de sus grados; «lo usual» que no es lo usual; las cosechas juntas de un lugar que no salen de las suyas; un mes que ya empezó; un mes en que se pasa el límite, o no, contra lo que dicen sus grados; un mes en que 1998 y 1983 «se separan» que no sale de sus grados; y una parte de lo que llega a Lima que no es de los meses de esas cosechas, que no ha terminado, que no suma o que cuenta a quien no pierde |
| K14 | Un aviso de alza que nombra al alimento que saltó, que no dice de cuántas otras verduras habla o qué pasa en una semana cualquiera, sin firma, pasada su semana, o de un alza que el precio de la página no muestra |
| K15 | Años que no pasaron la raya o que la frase no nombra, menos de cuatro, lluvia de un mes que no ha empezado, meses y semanas que no suman lo mismo, un año que pasó la raya y calla cómo salió lo escrito antes, o precios que no separan los años de lluvia de los demás. Su frase sigue además K5 |
| K16 | Lo que se come en lugar de lo que falta: si falta menos de 10 %, si no cuesta menos de la mitad, si los otros alguna vez trajeron lo que se pide, o si dice que es más barato sin decir que no alcanza. La página vuelve a hacer las cuatro cuentas con las cifras que trae |
| K17 | Lo básico de un departamento que trae algo más que su rango, como una probabilidad de pasar un corte; que no compara cuatro semanas enteras desde un lunes; de una semana que ya pasó o no ha empezado; con los rangos en desorden; sin decir por qué calla; o dado por publicable sin firma o sin su examen: 104 lunes o más, su rango de 80 % entre 70 y 90 en ese departamento y, si es un modelo, 5 % menos de pérdida que la regla simple, con el intervalo sobre cero. Y el publicable con un rango más ancho que los que se probaron (`acierto.anchoMayor`), o que solo dice «menos». Y lo que ya cambió (`yaCambio`) sin las cuatro semanas que terminan el día antes del pronóstico, sin lo usual, o en un departamento que calla porque le faltan precios |
| K18 | `menosLlega` con una sola de sus dos frases, sin decir que solo va junto, que nombra a un alimento de la página, con números que no son los medidos o más arriba que el borde de abajo, que a la cuarta semana todavía se nota, o de una cuenta de hace más de 400 días |
| K19 | Lo que pasa detrás de un cierre por protesta: una frase sin la otra, algo más que lo firmado, un rango del cierre corto que deja fuera el cero, menos ciudades que las que estuvieron bloqueadas, un 35 que no es el de la lista, o una frase que da el peor caso y calla que otra ciudad casi no subió |
| K20 | `caras` del limón, que no empezó un lunes, pasados sus seis meses o de hace más de dos semanas; cuando el precio de la página ya no está sobre lo usual; que nombra al que está caro, cuenta una causa o dice qué pasará; con números que no son los de la cuenta; o de un cultivo que tarda en crecer sin la cuenta de los suyos |

**Un aviso que llega antes que el precio de la página no se entrega.** Si el último precio que se muestra es de antes del salto, `documento.py` lo guarda hasta que coincidan. A la pantalla le queda una sola cosa:
esconderlo cuando pasa `hasta` con la página abierta.

## Cuándo se publica un pronóstico

Los cortes se fijaron el 31 de diciembre de 2026, **antes de probar ningún modelo**. Los modelos se eligen con las semanas de 2022 y 2023 y se examinan una sola
vez, por alguien que no los hizo, con las que van del 22 de enero de 2024 al final de 2026.

| Clase | Qué pide |
|---|---|
| `modelo` | En el examen de todos los alimentos juntos: 104 fechas o más (dos años enteros), 5 % menos de error que la referencia simple elegida de antemano, con un rango de 95 % que deja fuera el cero; menos error que **cada** referencia simple, por su nombre (`ultimo`, `ultimo-dia`, `estacional`, `ets`, `arima`, `promedio-4`) y, si mira otros indicadores, que él mismo sin ellos (`sin-otros`); una banda de 80 % que contiene de 75 a 85 de cada 100 valores; y no estar frenado por la emergencia de ahora (25 % más de error, o seguro que más). En ese alimento: menos error, y de 70 a 90. En semanas de crisis: 65 o más |
| `simple` | Repetir el último precio, u otra regla de una línea. No promete mejora: pide que su margen sea cierto. Va cuando ningún modelo le gana |

**A los dos se les pide además:**

* **Fin de año** (lunes del 29 de noviembre al 23 de enero): que el rango de 80 % contenga 70 o más en esas semanas. Es una época que se conoce de antemano, y la pantalla dice «8 de cada 10».
  Con esta regla el pronóstico simple de toneladas espera hasta el 25 de enero: en esas semanas contiene 64.
* **Cómo le va ahora** (`acierto.ahora`), de ese alimento y con cuántos casos. No decide: se dice al lado. Un margen cierto en dos años puede estar fallando este mes.
* **Cuánto se está moviendo** (`movido`): cuántas veces la mitad de su rango de una semana cambió, en promedio, en las últimas cuatro. Hasta 1,6 va el rango de siempre. Por encima y hasta 2,5,
  el ancho (`rangoAncho: true`), que tiene su propio examen: 20 casos o más de semanas agitadas y de 75 a 85 dentro; la pantalla dice que es más ancho y por qué. Más de 2,5, ninguno. El ancho no trae `ahora`: todavía nadie midió
  cómo le fue en las últimas semanas. Las toneladas no tienen este freno definido, y por eso tampoco se pueden publicar.
* **Qué rangos se dibujan** (`rangos`): de 50, 80 y 90 %, los que pasaron. El de 80 va siempre.
* **Una firma con fecha de término** (`pronostico_firma.json`). La escribe quien valida, para una regla concreta; vencida o de otra regla, no vale.

**Por qué dos años.** Con 26 fechas, una banda perfecta de 80 % cae entre 75 y 85 solo 54 de cada 100 veces; con 156, 89 (cuenta binomial, con semanas independientes). Un examen corto rechaza lo bueno y deja pasar lo malo.

**Un examen por pregunta.** `examen.precio` y `examen.abasto`, cada uno con el modelo que se examinó. Aprobar en precios no dice nada de las toneladas, y otro modelo no hereda la nota.

## Lo que se paga

* La regla de los verbos (K5) mira palabras, no el sentido: una frase de causa escrita con otras palabras pasa. Las frases las revisa además una persona o un agente aparte.
* `E8` detiene un efecto que 2026 desmiente. Con datos inventados, la validación midió el costo: se pierden de 4 a 6 de cada 100 efectos verdaderos y se frenan de 13 a 84 de cada 100 falsos.
  Pedir además que 2026 lo confirme costaría de 9 a 35 verdaderos.
* Un vínculo probado solo hacia un nodo no aporta a otro, aunque esté más adelante en la cadena. La parte sin explicar sale más grande; se prefiere a sumar un camino que nadie midió.
* El origen es desde dónde se despachó la carga. Casi siempre es donde se cosechó, pero no siempre, y la fuente a veces conoce el departamento y no la provincia (hasta 11 % de una semana):
  por eso las provincias pueden sumar menos que su departamento.
* El precio que se pronostica es un índice de todas las variedades, y nadie lo pagó. En la pantalla va el de una variedad con nombre, la que más toneladas trajo en 2025: la papa blanca,
  el limón sutil en bolsa, la cebolla roja. Las dos cifras no coinciden, y el documento trae las dos (`valor` e `indice`).
* `paso` compara el precio de un día con el rango del promedio de su semana. Un salto que se deshace en dos días saldrá «fuera» aunque la semana termine dentro; se prefiere avisar.
* El calor de las noches en los valles de Lima es una estimación: la malla del SENAMHI termina en 2025. En un año caliente se queda corta ([`calor.py`](../../../python/enso/cadenas/calor.py)).
* Una vía cortada en el camino no es un camión detenido: puede haber pase por horas, otra vía local o carga que salió antes. `caminos` dice dónde mirar hoy y no cuánto va a faltar.
* Los puntos dañados de una misma vía a 50 km o menos uno de otro son **un** cierre (`km`, `hasta`, `puntos`). «11 cortes» por 11 puntos entre Atico y Ocoña lo haría ver once veces peor.
* `protesta: true` va en un corte solo si el reporte del MTC nombra una protesta, una huelga o un paro. «Acción humana» no alcanza: los ocho que había el 1 de enero de 2027 eran choques, derrames y daños. **Si no está, no quiere decir que no lo sea.** Todavía no hubo ninguno: las palabras salen del registro de Provías («disturbio social / huelga / paro»), y cuando llegue el primero hay que mirar si el reporte usa otras.
* `restringida` es la misma lista para las vías con paso a medias: por horas, un carril o por un desvío. No es un corte.
* `desvio: abierto` quiere decir que hay otra ruta **sin cortes en el reporte**. Nadie comprobó que se pueda pasar: la pantalla lo dice así.
* Un aviso de alza espera el segundo día de mercado. El 30 de diciembre de 2026 el limón pasó de S/ 2,01 a 5,54 en el índice y ese día no salió nada: un precio mal escrito dura uno. Lo que pasó ese día se ve en el precio.
* La raya de 400 mm se cuenta con la versión rápida de la lluvia de la NASA, la misma que llega cada día. Desde 2007 ningún año tuvo de 329 a 509 mm: cerca de la raya no hay con qué comparar.
* Un «qué pasaría» no pasa de lo ya visto. Si esta temporada supera lo visto desde 2019, la pantalla dirá que no lo sabe.

### Decision red team

1. **Una segunda revisión en Python daría dos reglas que se separan.** `Fixed:` quien publica llama a la misma de la página (`cadenas-documento.test.mjs`).
2. **Un pronóstico bueno en promedio puede fallar justo en las semanas malas.** `Fixed:` esas semanas llevan su propia cobertura y en cuántos episodios se vio (`cadenas-documento.test.mjs`).
3. **Con 100 fechas seguidas, las semanas vecinas repiten información.** `Gap:` el rango de la mejora viene de remuestrear bloques de ocho semanas o más; el documento no lo declara y se confía en la firma.
4. **Un efecto con rango que incluye el cero podría dibujarse como flecha fuerte.** `Fixed:` ya no puede llamarse efecto (`cadenas-documento.test.mjs`).
5. **Quien arma el documento podría escribir «pasa» sin haber corrido nada.** `Gap:` el documento no lo puede saber. La firma la pone quien valida, con el programa que la produjo.
6. **Un pronóstico recién publicado puede estar ya desmentido.** El 30 de diciembre el limón pasó de 1,94 a 5,47 soles de un día al otro, con el pronóstico hecho el 27. `Fixed:` `paso` va al lado y K7 no deja callarlo (`cadenas-documento.test.mjs`).
7. **Un vínculo real y sin datos desaparecería.** `Fixed:` `sin-dato` existe para dibujarlo sin cifra (`cadenas-documento.test.mjs`).
