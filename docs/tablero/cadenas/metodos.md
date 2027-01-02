# Métodos: qué mueve lo que llega a Lima, y cómo se uniría la máquina completa

**Dónde estamos, 1 de enero de 2027.** Las secciones 1 a 4 se escribieron antes de abrir el resultado de la lluvia. Salió «no se ve» ([efectos-resultados.md](efectos-resultados.md)): **no hay nada que unir y la máquina no se corre.** Su prueba queda firmada por quien valida, con dos cambios que ya están aquí. La pregunta que sigue abierta es la de la [sección 5](#5-qué-mueve-lo-que-llega-a-lima).

**En corto.** Del clima al puesto se hace **un solo empalme**: lo que la lluvia mueve el precio mayorista, medido de frente, por lo que el puesto traslada. Se une alimento por alimento y después se promedia, porque el limón traslada tres veces lo que la cebolla. Las toneladas se muestran, pero no se multiplican. El resultado lleva la palabra del eslabón más débil, hoy `asociacion`. Se publica solo si, mirando campañas que no vio, falla al menos 5 % menos que decir «nada cambia». Dos problemas juntos **no** se dibujan como acelerador.

## 1. Cómo se unen

El cambio en el puesto a las *h* semanas es la suma, semana por semana, de lo que cambió el mayorista por lo que el puesto traslada en el tiempo que queda. Todo en soles por kilo. Es la cuenta de [Dufour y Wang 2026](https://arxiv.org/pdf/2509.05284): cuánto mueve el golpe al intermediario, por cuánto pasa de él al resultado.

Se probaron cuatro formas con precios y toneladas verdaderos de 2020 a 2025, lluvia de **otras** campañas y un efecto inventado: con toda la oferta bajo lluvia, 30 % menos toneladas dos semanas y S/ 18 más en el puesto por cada S/ 100 que vale el alimento al por mayor. Así se conoce la respuesta. Son 240 sorteos.

| Forma | Error típico, en S/ (la verdad es 18) | Si un supuesto falla | Queda |
|---|---|---|---|
| Medir de frente: lluvia y puesto | 19 | 19: no supone nada en medio | **Al lado**, como control |
| **Un empalme:** lluvia y mayorista, por el traslado al puesto | **10** | 10 a 14 | **La cifra** |
| Dos empalmes: lluvia y toneladas, toneladas y mayorista, traslado | 4 | 6 a 12, y su rango de 95 % contiene la verdad entre 8 y 70 de cada 100 veces | Solo dibujo |
| Un sistema conjunto (VAR con la lluvia afuera) | 16; 22 si se le ponen pocos rezagos de lluvia | No se aprovecha el traslado, que es lo que mejor se conoce | No |

* **La cadena larga es la trampa:** da el rango más angosto y es la que más engaña. De toneladas a precio hay una asociación simple, y el precio alto también atrae camiones.
* **Un modelo de estados con todo junto** tampoco: un módulo mal planteado contamina a los demás ([Frazier y Nott 2023](https://arxiv.org/pdf/2202.09968)). Con 11 episodios no se vería cuál falla.
* **El rango** se saca volviendo a estimar los dos eslabones en cada sorteo de campañas. Ningún rango incluye que un supuesto sea falso, y hay que escribirlo al lado.

**Cuando un eslabón es efecto y otro asociación.** El total solo es un efecto si se cumplen tres cosas ([Athey y otros](https://www.arxiv.org/pdf/1603.09326)): el primer eslabón es causal, la lluvia no llega al puesto por otro lado, y el puesto traslada un alza por lluvia igual que cualquier otra. Sin eso, hasta el signo puede salir al revés ([Pearl 2013](https://escholarship.org/uc/item/4rv3f37v.pdf)).
Las dos últimas pueden fallar: en el tipo de cambio, el traslado a los precios depende de qué lo movió ([Forbes y otros 2015](https://www.bankofengland.co.uk/-/media/boe/files/external-mpc-discussion-paper/2015/the-shocks-matter-improving-our-estimates-of-exchange.pdf)), y en las inundaciones de Pakistán de 2022 el consumidor subió **más rápido** que el mayorista ([Asad y otros 2026](https://www.aeaweb.org/conference/2026/program/paper/A94Sh669)). Con nuestros datos solo veríamos esa diferencia si llegara a S/ 1,10 por cada S/ 1, tanto como el traslado entero.

**Cómo se llama.** Una conclusión de varios pasos es tan firme como su eslabón menos seguro ([IPCC 2013, cap. 10](https://www.ipcc.ch/site/assets/uploads/2018/02/WG1AR5_Chapter10_FINAL.pdf)).

* Cada tubo lleva su propia palabra. El total, la más débil: «Cuando llueve así, en el puesto **suele** costar S/ X más».
* Nunca «la lluvia sube el precio en el puesto», salvo que lo medido de frente pase por sí solo las ocho condiciones de [validacion.md](validacion.md).
* Un eslabón `sin-dato` corta la cadena: ahí termina el dibujo y no hay total.

## 2. Cómo se prueba, y cuándo se bota

**Dos pruebas que parecen buenas y no sirven**

1. **«La cadena da lo mismo que medir de frente», si el precio por tonelada se saca con la misma lluvia.** Sale siempre igual, por álgebra. Con puro ruido da 0,0229884 por los dos lados. Solo vale si cada lado usa otros años, otra causa u otra fuente.
2. **Marzo de 2023 solo.** Hasta 2022 hay cuatro episodios de papa, uno de cebolla, uno de zanahoria y **ninguno de limón**, y en marzo de 2023 lo golpeado fue el limón. La máquina tendría que contestar «no se sabe», y eso sería lo correcto. Además, un caso no distingue: una banda de 80 % acierta 80 de cada 100 veces si el efecto existe, y entre 70 y 76 si es inventado (subidas de 5 a 10 %).

**La que sí distingue: mirar atrás en todas las campañas.** Se saca una campaña entera, se estiman los dos eslabones con las otras y se predice cada episodio de la que falta, con la lluvia que de verdad cayó ([Clark y McCracken 2014](https://webarchive.ucr.edu/economics.ucr.edu/wp-content/uploads/2019/10/conditforecasts_ALL_WPversion_Sept2014.pdf)). Compite contra «nada cambia» y contra medir de frente.

| De cada 100 veces, cuántas falla al menos 5 % menos que «nada cambia» | Máquina correcta | El puesto traslada la mitad | La lluvia no hace nada |
|---|---|---|---|
| En el mayorista | 68 | 68 | 0 |
| En el puesto, con un empalme | 50 | 10 | 2 |
| **En los dos a la vez (la regla)** | **46** | **10** | **0** |
| En el puesto, medido de frente | 18 | 0 | 0 |

96 sorteos: cada cifra puede moverse unos 10 puntos.

**Reglas, puestas antes de correrla.** La corre una vez quien valida.

* **Se publica el total** si en el mayorista **y** en el puesto falla al menos 5 % menos que «nada cambia», y ningún eslabón cambia de signo al sacar una campaña.
* **No se publica** si no llega. Se ven los tubos, cada uno con su número, y el texto «no se probó que la suma acierte». No se reintenta hasta tener otra campaña. Había además una regla para «botarla»: se quitó, porque botaba de 15 a 46 de cada 100 correctas y en la pantalla no cambiaba nada.
* **Lo que cuesta:** una máquina correcta queda sin publicar 54 de cada 100 veces. Si cada alimento traslada distinto, 73; si el efecto es la mitad, 92.
* **Pasar dice que acierta, no por dónde va el efecto.** Si el puesto se adelanta al mayorista la máquina está mal, y pasa 56 de cada 100 veces (Validación, 48 sorteos). Por eso su palabra nunca sube de `asociacion`.
* **No se cambian los alimentos después de ver.** Con doce en vez de cinco y una regla algo más dura, una correcta pasaría 85 de cada 100 veces y una a medias, 22; pero la lluvia ya se abrió con cinco. Queda para una pregunta nueva, con la campaña de 2026-27.
* La diferencia con lo medido de frente se publica siempre, pero **coincidir no prueba nada**: solo descubre entre 4 y 16 de cada 100 máquinas malas. Haría falta un error de 43 donde el efecto es 18.
* **Fuera de la lluvia ya vista no contesta.** Desde el 4 de enero de 2027, lo que diga cada lunes se guarda sellado.

**Una comprobación de afuera que ya existe.** El Banco Central, con hasta 41 variedades de Lima, encontró que de S/ 1 de alza mayorista pasa S/ 0,50 la misma semana y S/ 1 a las cuatro ([Gestión, 27 de diciembre de 2026](https://gestion.pe/economia/precios-al-alza-asi-demora-en-pasar-de-los-mayoristas-al-bolsillo-de-los-hogares-noticia/); el informe original no se pudo abrir). Lo nuestro: 0,80 y, a las tres semanas, 1,06. Coincide en cuánto, no en qué tan rápido.

## 3. ¿Dos problemas juntos pesan más que su suma?

**No se puede saber, y no se dibuja.** Se miró solo el calendario de bloqueos y de lluvias, y se midió el extra más chico que se vería con los bloqueos de otras campañas.

| Juntos | Extra más chico visible | Casos que de verdad pesan (se piden 8) | Por qué no |
|---|---|---|---|
| Vía bloqueada y alimento que se malogra | 12 % de una semana normal | 3,8 | Los paros de noviembre de 2022 a febrero de 2023 son 47 % de la información |
| Vía bloqueada y origen sin desvío | 22 % | 3,9 | Solo 4 semanas con bloqueo en los de sin desvío y no en los otros |
| Lluvia dañina y bloqueo en el mismo origen de papa | No se calculó | 3 episodios | No hay con qué |

El tamaño no es el problema: con 24 alimentos, un bloqueo solo se ve desde 13 %. Falta **repetición**. En China, para ver que lo que se malogra sufre más donde hay menos conexión, usaron 6,7 millones de precios de 234 mercados ([Zhao 2026](https://mpra.ub.uni-muenchen.de/128712/1/MPRA_paper_128712.pdf)). Aquí hay un mercado.

**Y con 26 ciudades tampoco alcanza (2 de enero de 2027; solo fechas de 2019 a 2025, ningún precio).** Un paro nacional golpea a muchas ciudades y sigue siendo un caso.

| En la ruta usual de la ciudad | Episodios | Casos que de verdad pesan (se piden 8) |
|---|---|---|
| Bloqueo de dos días o más y corte por lluvia, en dos semanas | 9 | 5,9 |
| Bloqueo en dos provincias a la vez | 8 | 4,3 |
| Bloqueo largo: en tres de cuatro semanas | 3 | 2,2 |
| Corte por lluvia o derrumbe en otro departamento, tras seis semanas sin ninguno | 19 | **8,5** |

Una forma de «juntos» sí se midió ahí: con la vía cortada y sin otra ruta sube 1,5 puntos más que con otra (−0,0 a 3,0), y no se ve ([efectos-resultados.md](efectos-resultados.md)). La última fila no es un acelerador: es una pregunta nueva, sin abrir.

**Qué se dibuja:** tubos que se juntan y **suman**, con la frase «No se sabe si juntos pesan más». Dos alzas de 10 % dan 21 %: eso es multiplicar, no acelerar. Toda esta emergencia contará como un caso.

## 4. Por qué un especialista lo rechazaría

| Diría | Respuesta |
|---|---|
| «Usa solo lo medido de frente: no supone nada» | Se equivoca el doble y casi nunca podría probarse (18 de 100). Va al lado, siempre |
| «En un desastre el puesto no espera al mayorista» | **Tiene razón**, y no lo podemos medir. Por eso el total no pasa de `asociacion` y calla fuera de lo ya visto, que es donde estamos hoy |
| «Promedia los dos caminos según su error» ([Chen y otros 2026](https://arxiv.org/pdf/2605.05456)) | Es la mejora que sigue. Hoy los pesos se sacarían de los mismos 11 episodios |

**Lo que no se sabe.** El efecto inventado es de un solo tamaño; con uno más chico todo se ve menos. Los bloqueos de la Defensoría no dicen cuánto duraron. Al armar las pruebas se vio la asociación simple entre toneladas y precio verdaderos; la lluvia verdadera no se cruzó con nada. Los programas pasan a quien construye, que los repite antes de empezar.

## 5. ¿Qué mueve lo que llega a Lima?

Pregunta nueva, con las definiciones escritas antes de contar. **Ninguna causa se cruzó con lo que llegó en sus fechas,** salvo una mirada de paso a los feriados, que la tabla dice. El ruido sale de poner sobre las toneladas verdaderas las causas de **otras** campañas: el tamaño de la tabla es el que se vería 8 de cada 10 veces, con una sola prueba. «Pesan como» dice cuántos casos iguales darían la misma información. Es de 2019 a 2025: de 2018 el SIEA solo tiene promedios por mes, y 2026 no se leyó.

**Primero, qué se mueve.** En una semana cualquiera, lo que llega de cada uno de los cinco alimentos se aparta entre 11 y 15 % de lo normal.

* De lo que cambia de una semana a otra, **cerca de la cuarta parte es común a todos** (27 % con cinco alimentos, 21 % con doce). Ese es el techo de lo que pueden explicar un feriado o un paro nacional.
* **Lo de un origen es casi todo suyo.** Lo que manda un departamento se mueve 40 % de una semana a otra, y los demás no lo acompañan. En tomate y zanahoria, cuando uno manda menos, otro manda más; en papa, cebolla y limón casi no se ve ese reemplazo. El origen lo declara el transportista: parte de eso puede ser un papel mal llenado.

| Causa | Casos separados 2019-2025 | Desde cuánto se vería | Qué se espera | ¿Ya se miró? |
|---|---|---|---|---|
| **Feriados** (la agrego yo) | 59 semanas; 32 separadas por 4 o más | **6 % de lo que llega a Lima.** Un solo feriado, 7 casos: 8 % | Un día de mercado de seis es 17 %, si no se recupera | **Sí, el 1 de enero:** 3 % menos, entre 7 menos y 1 más. «No se ve» en promedio; fin de año sí. Abajo |
| **Escasez que se arrastra:** una semana con 15 % menos de lo usual | 41 desde mayo de 2023, que es desde cuando hay «lo usual»; 24 fuera de feriado, la mitad de cebolla | Que dura más que el puro azar, si en una semana vuelven 4 de cada 10 o menos | Que siga a medias | **Sí, el 1 de enero:** no dura más que el azar. Abajo |
| Bloqueos por protesta | 15; pesan como 5,5, porque el paro de noviembre de 2022 a febrero de 2023 pone 9 de las 26 semanas | 23 % de lo que manda ese origen | En Cali, mayo de 2021, un mercado recibió 86 % menos que en abril y otro 26 %; en toda Colombia, 12 % ([DANE](https://www.dane.gov.co/files/investigaciones/agropecuario/bol_abas_may21.pdf)) | **Sí, mientras se escribía esta página:** 12 % menos, entre 35 menos y 11 más. «No se ve» |
| Precio en el origen contra el de Lima | 23 por origen, en el del medio | 1,6 % por cada 10 % de diferencia | No se sabe | No |
| Siembra de 3 a 5 meses antes | 78 por alimento y campaña, con 20 % más o menos (doce alimentos) | 1,1 % por cada 10 % menos | 10 %, si llegara en proporción | **Sí, hasta 2023: 0,05 sobre 1** ([cultivos.md](cultivos.md)) |
| Cosecha corrida de mes | 72, igual | 0,7 % por cada 10 % | Lo mismo | **Sí: 0,03** |
| Calor de noche en la costa | 6, y pesan 3 campañas | Papa de la región Lima: 22 % por cada °C | 7 %, entre 4 y 13 (estudios) | En parte: setiembre, octubre y diciembre de 2026 |

### Las dos primeras

**1. Feriados.** La corre Efectos. Es la que más casos tiene, su fecha no depende del mercado y se vería un efecto chico. Hace falta ahora: «lo usual» de la pantalla junta semanas con y sin feriado, así que una semana de Navidad puede parecer peor o mejor de lo que fue. (La cebolla de Arequipa no espera: [su caso](caso-panamericana-sur.md) ya se compara con otras Navidades.)

**El promedio junta cosas distintas: fin de año, con 13 % menos, y los feriados corrientes, en cero.** La pregunta era una sola: cuánto cambia lo que llega de los cinco alimentos la semana de un feriado que cae de lunes a sábado, contra las semanas libres de alrededor.

| | Semanas | Cuánto menos llega (95 %) |
|---|---|---|
| Todos los feriados | 59 | 3,1 % (de 7,4 menos a 1,2 más): «no se ve» |
| **Fin de año** | 10 | **12,8 %** (de 17,5 a 8,1) |
| Fiestas Patrias | 7 | 7,3 % (de 12,4 a 2,1). Corrigiendo por las 13 clases miradas a la vez, no alcanza |
| **Los otros, juntos** | 42 | **0,1 %** (de 4,4 menos a 4,3 más) |

* **Nunca se escribe «los feriados no bajan nada».** Tampoco «el feriado quita 13 %»: en esas dos semanas hay además fiestas y otra forma de comprar, y no existe una Navidad sin feriado. Se escribe que en fin de año **suele llegar menos**.
* **Lo que no entra el día del feriado entra casi todo en los otros.** Salvo en fin de año: el 25 de diciembre entra 16 % de un día igual, y el 1 de enero, 10 %.
* **Quien valida lo repitió** con su programa, y le sale lo mismo. Los feriados de 2026, abiertos una vez, tampoco cambian nada. Ya están gastados: no pueden confirmar otra pregunta.
* **Puede ser de ahí la pista de paso** (17 de 41 caídas empiezan en semana de feriado, y por azar serían 8): una caída es la que pasa de 15 %, y fin de año ya pone 13. No se contó cuántas de las 17 son de fin de año.

**2. Cuánto tarda en volver una escasez.** La corrió Métodos el 1 de enero, una vez (`python/enso/cadenas/escasez.py`). Una caída es la primera semana con 15 % menos de lo usual; volvió, cuando está a 5 % o menos de lo usual.

**Una semana con 15 % menos solía ser eso: una semana.** De 24 caídas fuera de feriado, de mayo de 2023 a diciembre de 2025, 16 ya habían vuelto a la semana siguiente y 21 a las tres. **No se distingue del azar:** es lo que pasaría si cada semana fuera por su cuenta.

| Habían vuelto, de cada 10 | 1 semana | 2 | 3 | 4 | 8 |
|---|---|---|---|---|---|
| 24 caídas | 6,7 (4,7 a 8,2) | 7,5 (5,5 a 8,8) | 8,8 (6,9 a 9,7) | 8,8 (6,9 a 9,7) | 9,6 (8,0 a 10) |
| Por puro azar | 5,5 (3,8 a 7,1) | | | | |
| Segundo camino, 2019 a 2025: 69 caídas | 7,1 (5,8 a 8,1) | 8,3 | 9,4 | 9,6 | |

* **Validación la repitió con otro programa:** 15 y 20 en vez de 16 y 21, por una caída de cebolla justo en el límite, y la misma respuesta. De enero a junio de 2026, que estaba cerrado, hubo 3 caídas: muy pocas para decir algo.
* **No se dice «vuelve en X semanas».** El rango de X va de 1 a más de 8, y la regla escrita antes lo prohíbe. Tampoco es un pronóstico: eso pide su propio examen.
* **La mitad es cebolla.** Sin ella, 8 de cada 10 vuelven en 1 semana y no en 3. En el segundo camino la cebolla no cambia nada.
* **Ahora es distinto.** Desde julio de 2026, una caída de cebolla y una de zanahoria duraron 11 semanas, y la de papa que empezó el 23 de noviembre lleva cinco sin volver. De las 41 de antes, contando las de feriado, solo 4 duraron 5 semanas o más, todas empezadas entre julio y noviembre de 2023. Es una pista vista después: no dice que El Niño las alargue.

### Dos que salieron de mirar el limón

El 30 de diciembre de 2026 el limón al por mayor pasó de S/ 1,94 a 5,47 en un día. De ahí salieron dos preguntas, escritas antes de abrir y repetidas por Validación con sus propios programas.

**3. El precio saltó: ¿compro hoy o espero una semana?** 142 alzas de golpe (50 % o más sobre lo normal, y tres días de mercado antes todavía cerca de lo normal) en 31 verduras que nadie había mirado, de 2019 a octubre de 2025.

| Una semana después, de cada 10 | De un alza de golpe | De un día cualquiera |
|---|---|---|
| **10 % más barato, o más** | **5** (4 a 6) | 2,4 |
| 10 % más caro, o más | 2 (1 a 3) | 2,2 |

* **La frase:** «En otras 31 verduras, una semana después de un alza de golpe el precio había bajado 10 % o más en 5 de cada 10 casos, y había subido 10 % o más en 2. En una semana cualquiera, había bajado en 2 y había subido en 2.» No dice nada del limón.
* **En 2026, abierto una vez,** hubo 9 alzas: más barato en 3,3 de 10 y más caro en 2,0, dentro de lo escrito antes.
* **Cuánto tarda en volver a lo normal no va a la pantalla.** Hasta 2025 habían vuelto 4,3 de 10 a las dos semanas; en 2026, 1 de 10.

**4. La lluvia en la costa de Piura y el limón de setiembre. `asociacion`.** En 2017 y 2023 el limón faltó dos veces: en marzo, por el camino, y otra vez en agosto y setiembre. Para ver si era casualidad se usó la cosecha mensual del país, que el Banco Central publica desde 2007, en dos años lluviosos sin mirar, 2008 y 2012: agosto y setiembre dieron 51 % menos que mayo a julio, contra 29 % menos en los 15 años secos. La regla pedía 20 puntos de diferencia y salieron 22.

* **La frase:** «Los años en que llovieron 400 mm o más en Sullana de enero a abril coinciden con menos cosecha de limón en agosto y setiembre que en los años secos de antes. Pasó las seis veces desde 2001: 2001, 2002, 2008, 2012, 2017 y 2023.» Y al lado: «En esos seis años faltó de 14 a 66 %. De los otros 20, solo en 2010 y 2019 faltó tanto: 14 %.»
* **Dejó de decir «suele» el 2 de enero de 2027, porque no anticipó 2023.** Cultivos escondió 2023 y lo pronosticó con los años de antes, con la regla escrita antes de abrirlo: dijo 38 % menos y fue 14 %. Falló por 24,5 puntos; decir «como siempre» fallaba por 13,7, y repetir el año anterior,
  por 11,4. Estaba escrito qué hacer si fallaba: la frase cuenta los años y no espera nada para otro. Falló el tamaño; que faltó, también pasó en 2023.
* **Lo usual son los tres años secos de antes.** Hasta ese día eran los de tres antes a tres después, y lo que faltó en 2023 salía 26 % porque en 2024 creció la cosecha: una cifra que en 2023 no se podía saber. Con los de antes, de 2001 a 2023: 28, 31, 33, 15, 66 y 14 %.
  Lo que esto cuesta: el menor de los seis ya no se separa de los secos, porque 2010 y 2019 empatan con 2023. Y 2001 y 2002 se comparan con un solo año, 2000, que también fue bajo: si algo, les resta.
* **Revisado el 2 de enero con otro programa:** salen las mismas seis cifras y los mismos dos secos. Por azar, seis de 26 años quedarían tan abajo menos de 1 vez en 1 000, se mire uno, dos, tres, cuatro, cinco u ocho años secos de antes. Por eso el empate no le quita lo de «asociación».
  Contra los tres secos de después, en 2001 y 2002 faltaría más: 45 y 47 %. El cambio de «lo usual» se decidió con las cifras ya vistas; se aceptó porque debilita la frase y no la refuerza.
* **Visto después, así que no cambia lo decidido:** escondiendo uno por uno los seis, la regla se aparta 13,5 puntos en promedio; «como siempre», 31,2, y el año anterior, 30,0. Pierde en 2012, por uno, y en 2023.
* **2001 y 2002 se agregaron el 1 de enero de 2027, con la regla escrita antes:** los dos tenían que caer más que todos los años secos. Cayeron 58 y 72 % contra mayo a julio; los 21 secos, de 13 a 51. La cifra de 2001 ya se había visto
  al buscar la fuente; **la prueba limpia fue 2002.** Salen de los informes mensuales del INEI, que traen la misma cosecha: en 2007, con las dos fuentes, se apartan 3 % o menos. Quien valida leyó los 84 meses por su cuenta.
* **2000 es lo usual de 2001 y 2002, y fue un año bajo.** No tiene uno antes con qué compararse y por eso no está entre los 20; con los de después, también faltó en él 27 %. La lluvia de la NASA empieza en junio de ese año, así que se sabe que fue seco por otra fuente, el PISCO del SENAMHI: 52 mm de enero a abril. Hasta el 1 de enero iba en la pantalla.
* **Lo que se decía entonces no nombra la lluvia:** en 2001, el INEI escribe de «bajas temperaturas» que tumbaban los frutos chicos; en 2002, de una mala floración en febrero y marzo. Por eso la frase no pone causa.
* **Son seis casos,** y los dos primeros se vieron con otra fuente. 2023 apenas se ve en la cosecha del país, aunque sí en lo que llegó a Lima. Entre los años secos, más lluvia no trae más caída: nunca «cuanto más llueve».
* **En 2017 el limón ya venía bajo antes de la lluvia:** 23 % menos en diciembre de 2016 y 19 % en enero, contra los tres años secos de antes. La cuenta no cambia, porque compara agosto y setiembre con mayo a julio del mismo año. Pero no todo lo que faltó en 2017 se lo llevó la lluvia.
* **¿Lluvia o calor? Apunta a la lluvia, y no alcanza a probarlo.** Con las dos puestas a la vez, de 2007 a 2023, la caída va con la lluvia (0,36; la regla pedía 0,4) y nada con el calor (0,02). Los tres años calientes y secos, 1997, 2014 y 2015, dieron más limón que los de al lado. Lo midió Cultivos. Sigue siendo una asociación.
* **La apuesta, escrita el 1 de enero de 2027.** Si de enero a abril de 2027 caen 400 mm o más en Sullana (satélite IMERG), en agosto y setiembre llegará a Lima 20 % menos limón por día, o más, que de mayo a julio. La señal se sabe a mediados de mayo. Si llueve menos, no corre; si llueve y no cae, falló y se dice.
* **Una segunda medida, escrita el mismo día y antes de cualquier dato de 2027.** En noviembre y diciembre de 2026 ya cayeron 593 mm en Sullana; de 2000 a 2025 esos dos meses no pasaron de 65. Si el limón falta antes, mayo a julio ya vendrá bajo
  y agosto parecerá normal a su lado. Por eso también se mira si dos meses seguidos, de mayo a agosto, traen a Lima 25 % menos que esos mismos meses de 2024 a 2026. Si solo se cumple esta, el limón
  faltó antes de lo que dice la frase, **no cuenta como otra vez** y no va a la pantalla. Solo corre si se pasan los 400 mm. Quien valida la firmó con un cambio, antes de cualquier dato de 2027:
  setiembre y octubre quedaron fuera, porque esa falta ya la mira la primera. Así, de 2020 a 2026 no la habría cumplido ningún año, y en la cosecha del país, de 2009 a 2026, la cumplen 2017 y uno seco, 2009.
* **Cuánto costó, y una tercera medida.** Firmado como asociación: «En 2012, 2017 y 2023 llovió mucho en Sullana de enero a abril, y el limón costó de 5 a 11 soles el kilo en agosto y setiembre, al por mayor en Lima.
  En otros diez años desde 2013 costó de 1,5 a 3,6» (limón sutil en bolsa, soles de noviembre de 2026; de 2015 y 2016 no hay precios). **Escrito el 1 de enero de 2027:** si caen los 400 mm, en agosto y setiembre de 2027 el kilo
  costará en promedio S/ 4 o más. Si no, falló y se dice. Lo encontró Datos y lo repitió Validación con su programa. No es una prueba nueva: la lluvia, la cosecha, lo que llega y el precio son los mismos pocos años vistos
  cuatro veces. Tampoco dice cuánto sube por milímetro. Las dos encuestas de precios, la de antes de 2019 y la de ahora, se apartan 37 % en limón; entre los dos grupos hay más que eso (3,56 y 5,06).
* **Las dos cuentas corren solas** en cada ronda ([`alzas.py`](../../../python/enso/cadenas/alzas.py), [`limon_lluvia.py`](../../../python/enso/cadenas/limon_lluvia.py)). La lluvia es la de los campos de limón, que es la que la ronda guarda: 632, 515, 510, 654, 1 085 y 835 mm en los seis años, y 328 en el año seco que más tuvo.
* **Toda la lluvia es de la versión rápida de la NASA, desde el 1 de enero de 2027.** Lo vio Cultivos: hasta setiembre de 2025 la historia venía de la definitiva (527, 574, 852 y 519 mm) y lo de después, de la rápida, que en los años de mucha
  lluvia da más. Salen los mismos cuatro años y las mismas frases. Cambió una, que Validación volvió a firmar: decía «desde 1998, esos dos meses no habían pasado de 30 mm», y en la rápida fueron 65 en 2000, y antes de junio de ese año no hay nada. También 2001 y 2002 pasan los 400 mm, en las dos versiones, y la cosecha por mes empieza en 2007: por eso la frase dice «desde 2007». Ahora dice «Desde 2000, esos
  dos meses no habían pasado de 70 mm». La raya de la apuesta no se mueve y se juzga con la rápida, que es la única que habrá en mayo.
  Revisado el 2 de enero, con la definitiva sobre todos los cultivos de Sullana: pasan los 400 mm los mismos seis años, de 409 a 854 mm, y el año seco con más lluvia llega a 327. Pero 2002 pasa solo por 9 mm. Por eso la raya de 400 vale para la versión rápida, y las dos no se mezclan.

### Las que quedan cerradas

No se reabren sin un dato nuevo, y la pregunta se escribe otra vez antes de mirar.

| Causa | Por qué | Qué la reabriría |
|---|---|---|
| Lluvia en el campo y en el camino | Medida: «no se ve». Las dos fuentes de lluvia coinciden en 31 de 85 semanas | Los aparatos del SENAMHI en cada provincia, o la campaña de 2026-27 |
| Bloqueos por protesta | Medida: 12 % menos, entre 35 menos y 11 más. Solo 3 casos tienen 5 días o más de bloqueo en la semana, y uno pone 9 de las 26 semanas | Casos nuevos de cierre largo, con fecha de inicio y de fin |
| Precio en el origen | **No es una causa, es una reacción.** En un mundo inventado donde el precio solo responde a lo que llegó, la cuenta «encuentra» entre −4,1 y +1,7 % por cada 10 %, y la verdad es cero | Algo que mueva el precio y no la cosecha ni la vía |
| Siembra y cosecha | Casos sobran; lo que falla es el dato. El boletín dice lo que informó cada oficina, y ya se vio que no acompaña a lo que llega | Otra fuente de hectáreas, como el satélite |
| Calor | Haría falta un efecto tres veces mayor que el de los estudios. No se intenta con llegadas; queda el rendimiento por campaña (E10) | Más años calientes: hoy pesan 3 |

**Por qué un especialista rechazaría la elección.** «Ninguna de las dos es una causa que se pueda evitar.» Cierto: las que lo son ya se midieron y no se ven. «Que en feriado llegue menos ya lo sabe cualquiera.» Salió al revés de lo que se cree: en los de una sola fecha no llega menos en la semana.

**La respuesta para la pantalla.** Lo que llega a Lima se mueve sobre todo porque cada origen sube y baja por su cuenta, y eso no tiene una causa que hoy se pueda medir. Lo que sí se repite cada año es fin de año, y ya está dentro de «lo usual».

**Lo que se paga.** Los tamaños valen para un efecto igual en todos los casos. La escasez se mide con la misma vara de la pantalla y eso deja fuera 2019 a 2022: se repite con esos años como segundo camino. Y 2026 no está del todo cerrado para ella: quien valida ya lo usó para juzgar pronósticos de toneladas.

## 6. Si llega menos, ¿cuánto sube el precio?

Es la unión que le falta al dibujo: de lo que manda cada origen al precio. Estaba cerrada porque, cuando el precio sube, también se manda más, y no hay una causa de afuera que separe las dos cosas.
Se reabre con otra pregunta: **cuánto sube, por lo menos**. Casi todo lo que enreda la cuenta la achica, así que da un piso. Programas: [`menos_llega.py`](../../../python/enso/cadenas/menos_llega.py) y
[`menos_llega_corrige.py`](../../../python/enso/cadenas/menos_llega_corrige.py).

**Escrito el 1 de enero de 2027, antes de juntar una sola tonelada con un precio.** El resultado irá debajo, salga lo que salga.

| Qué | Definición |
|---|---|
| La cifra | Cuánto sube el precio al por mayor en una semana en que llega 10 % menos. Promedio de papa, cebolla, limón, tomate y zanahoria, con el mismo peso |
| Lo que llega | Toneladas de la semana contra el promedio de las cuatro de antes, en logaritmo. Más de la mitad menos, o más del doble, cuenta como la mitad o el doble |
| El precio | Media de lunes a sábado contra la semana anterior, en logaritmo |
| Lo que se descuenta | Las cuatro semanas anteriores de las dos cosas, qué tan lejos está el precio de su promedio de 26 semanas, el mes de cada alimento, y lo que llegó de los otros cuatro |
| Semanas | De 2019 a 2025, sin la cuarentena de 2020, Navidad, Año Nuevo, Fiestas Patrias ni Semana Santa. **2026 queda cerrado:** lo abre quien valida, una vez |
| El rango | El más ancho entre sortear bloques de 4, 8 y 13 semanas, y sacar una campaña cada vez |

**Tres caminos.** Por semana; por día, porque la carga de esta noche salió ayer y no responde al precio de hoy; y por semana quitando lo que les pasó a los cinco a la vez.
**Y una corregida:** se busca cuánto responden los orígenes al precio, que es la respuesta con la que lo de un origen deja de tener que ver con lo de otro
([instrumentos granulares, versión robusta](https://arxiv.org/html/2304.01273v3)). Lo que se publica es **el más bajo** de los tres bordes de abajo y la corregida.

**Lo que la haría caer, decidido antes**

| | Qué se pide |
|---|---|
| Casos | 8 faltas separadas de 10 % o más, por alimento |
| El precio de antes | No sube la semana anterior: menos de un tercio de la cifra. Si falla, la palabra baja a `asociacion` |
| Lo que no debería moverse | El precio de los otros cuatro: menos de un tercio. Si falla, `asociacion` |
| El azar | Correr los precios medio año o más: p menor que 0,05 entre 11 preguntas |
| Sin cada cosa | No baja de la mitad sin cada alimento, sin cada campaña, con limón y tomate solos, sin las semanas de falta general, ni con el origen mayor aparte. Sin paros ni vías cortadas, no baja más de un tercio |
| El mínimo | 2 % o más. Con menos, una noticia que hace esperar a los que guardan basta para inventarlo |

**Probada en mundos inventados.** En 420 sin ningún efecto no publicó nada. En 480 con efecto nunca dijo más que la verdad: donde es 5,5 % dice «4 % o más».

**Lo que se paga: calla de más.** Si los orígenes responden rápido al precio, o el efecto es de 2 a 3 %, saldrá «no se ve» aunque exista. Y «no se ve» no es «no sube».
Tampoco es un valor del medio: no dibuja una curva ni se suma con otras causas.

**Por qué un especialista la rechazaría.** «Precio contra cantidad es el error de primer curso.» Lo es si se vende como la cifra exacta. Aquí va como piso, cada cosa que lo enreda se probó,
y las dos que lo exageran tienen su prueba: el que guarda, con limón y tomate solos y con la corregida; el anuncio de un paro, sin esas semanas y con los otros frescos.

### Qué salió: «no se ve»

Abierta una vez, el 1 de enero de 2027. Quien valida la repitió con otro programa.

| | Cuánto sube esa semana |
|---|---|
| La cuenta simple | 2,2 % (0,6 a 3,8), p 0,003 |
| Por día | 3,0 (1,5 a 4,6) |
| Sin lo de los cinco a la vez | 2,1 (0,6 a 3,6) |
| La corregida | 11,7 (−16,9 a 15,4): no dice nada |
| **El más bajo** | **0,6. Se pedía 2** |

Pasó todo lo demás, y por el mínimo escrito antes no se publica. La zanahoria sola da 5,7; sin ella, 1,3.

**Por qué, mirado después.** El precio tarda unos cinco días en subir, así que el promedio de esa misma semana agarra solo una parte. A la semana siguiente, en los cinco, está 6,8 % más arriba (4,1 a 9,5). Eso se vio
mirando: no prueba nada en estos cinco, y dio la pregunta que sigue.

## 7. Una semana después de que llega menos, ¿cuánto más arriba está el precio?

**Escrito el 1 de enero de 2027, antes de juntar las toneladas y los precios de estas verduras.** El resultado irá debajo, salga lo que salga. Programa: [`menos_llega_semana.py`](../../../python/enso/cadenas/menos_llega_semana.py).

| Qué | Definición |
|---|---|
| Cuáles | 25 verduras que no son los cinco: las de la cuenta de las alzas que llegan nueve de cada diez días o más. Todas pesan igual |
| La cifra | El precio al por mayor de la semana siguiente contra el de la semana anterior a la falta, por cada 10 % menos que llega |
| Lo que se descuenta | Lo de la sección 6, y cómo cerró la semana de antes |
| Lo que se publica | El más bajo de tres bordes de abajo: la simple; la que empuja solo lo que llegó lunes y martes, que salió sin saber el precio; y la simple sin lo que les pasó a todas |
| El rango | El más ancho entre bloques de semanas, quitar una campaña cada vez y las diferencias entre verduras |

**Lo que la haría caer, y con una basta.** El precio cambió en las dos semanas de antes, o cambió el de las otras 24: en los dos casos, menos de un tercio de la cifra y con un rango que dejaría ver ese tercio. Menos de la
mitad sin una campaña, sin las semanas de falta general, con la verdura del medio, pesando por toneladas, solo con las semanas de menos, con las 17 que no se guardan, o con las 6 que se pasan en la planta. Menos de dos
tercios sin paros ni vías cortadas. Un azar de más de 0,05 entre 12. O un piso de menos de 2 %.

**La palabra no pasa de `asociacion`.** Una noticia grande que suba el precio y haga esperar a los que mandan da lo mismo sin que falte nada: en mundos inventados, 34 de 36 veces. Con enredos más chicos, 0 de 108.
Y la lechuga no se guarda en un almacén, pero espera en la tierra. Haría falta una causa de afuera, como una vía cortada.

**Qué no se dirá.** Que el precio baja cuando vuelve la comida, salvo que se vea: se mide cuánto pesa la falta vieja a las cuatro semanas contra la primera, y todo su rango tiene que quedar debajo de la mitad. En los cinco
fue 0,54, y se sabía al poner esa raya. Y la cifra no se suma al pronóstico del precio, que ya parte del último.

**Los aceleradores.** Cuatro, y solo si la cifra pasa: que ya viniera faltando, lo que falta contra lo que sobra, que falten nueve o más a la vez, y lo que no se guarda contra lo que se guarda.

### Qué salió: suele subir

Abierta una vez, el 1 de enero de 2027. Pasó todo. Quien valida la repitió con otro programa y abrió 2026 una sola vez.

| | Cuánto más arriba a la semana siguiente |
|---|---|
| **La cuenta simple** | **4,6 % (3,2 a 6,0)**, p 0,003. Con el otro programa, 4,4 (3,0 a 5,8) |
| Solo con las semanas de menos | 3,5, la más baja de las que tenían que aguantar |
| Las dos semanas de antes | 0,5 (−0,5 a 1,6) |
| El precio de las otras 24 | −0,1 (−0,3 a 0,2) |
| El precio de otra verdura, al azar | de −0,4 a 0,4 en 20 vueltas |
| **Enero a octubre de 2026** | **4,3.** Se escribió antes que caería entre 1,1 y 8,1 |

**Las dos frases firmadas, y van juntas** ([`partes/menos-llega.json`](../../../python/enso/data/cadenas/partes/menos-llega.json)):

* «En promedio de otras 25 verduras, cuando una semana llega a Lima 10 % menos, a la semana siguiente el precio al por mayor suele estar 3 % o más por encima del de antes de la falta.» «Otras» importa: al lado de la papa o el
  limón, sin esa palabra se leería como si fuera de ellos.
* «Si después vuelve a llegar lo de siempre, a las cuatro semanas esa alza ya no se nota.» La falta vieja pesa 3,2, 2,3, 1,1 y 0,1 a una, dos, tres y cuatro semanas (con el otro programa, 3,1, 2,0, 0,9 y 0,0). Nunca sola, y nunca al lado del limón.
  Es de una falta de una sola semana. Si sigue faltando 10 % o más, el precio sigue subiendo: 10,8, 14,6, 17,1 y 17,6 % en esas semanas, en la cuenta de quien valida. Por eso la línea que baja no se dibuja al lado de algo que todavía falta.

**Dos cosas que no se dicen, porque 2026 cayó fuera de lo escrito antes:**

| | 2019 a 2025 | Tenía que caer entre | 2026 |
|---|---|---|---|
| Que sube más en lo que no se guarda (5,9 %) que en lo que se guarda (1,9 %) | 3,9 (1,7 a 6,2) de diferencia | 1,6 y 5,0 | 5,1 |
| La cifra de los cinco del tablero | 6,5 | 2,1 y 10,9 | 13,3 |

Las dos fallaron por arriba, y la primera por una décima. **El techo estaba mal puesto, y es culpa de cómo se escribió la pregunta:** una frase que dice «o más» no se cae porque suba más, y un año solo, sin que haya
nada, ya se mueve más que los siete de donde salió ese techo. Pero estaba escrito, y no se mueve después de ver. En los cinco, 2026 no se parece a ningún año de antes, sobre todo la papa y la zanahoria.

**Se repitió en años que nadie había mirado: 2013, 2014, 2017 y 2018.** La idea fue de Efectos. Son los precios y las toneladas que publicó el propio mercado antes del SIEA ([`menos_llega_otra_vez.py`](../../../python/enso/cadenas/menos_llega_otra_vez.py)),
y 18 de las 25 verduras: las que esa fuente trae y llegan nueve de cada diez días. Las reglas se escribieron y se subieron antes, y podían sacar la frase de la pantalla.

| Las mismas 18 | 2019 a 2025 | 2013 a 2018 |
|---|---|---|
| **La cuenta simple** | 5,4 % (3,7 a 7,1) | **4,9 % (3,2 a 6,7)**, p 0,01. Con el programa de quien valida, 5,2 (3,3 a 7,1) |
| Las dos semanas de antes | 0,8 (−0,3 a 1,9) | **1,5 (0,8 a 2,2).** Con el otro programa, 1,2 (0,5 a 1,9) |
| Sin las semanas de paros y de las lluvias de 2017 | | 4,8 |

* **Las 18 salieron para arriba,** de 0,3 (ajo y zapallo) a 12,0 (lechuga). Sin cada campaña queda entre 4,4 y 5,1; sin cada verdura, entre 4,5 y 5,2. Comparten las mismas
  semanas: no son 18 pruebas, y lo que vale es el rango.
* **La frase se queda igual, con su 3,** que podía bajar y no subir. Sigue siendo `asociacion`.
* **Lo que menos gusta: el precio ya venía subiendo.** El límite escrito antes era un tercio de la cifra, 1,6, y salió 1,5: pasó por poco. Quitándolo entero quedan 3,4, todavía más de lo que dice la frase. Es lo mismo que se ve abajo, día por día,
  en los años de después, y otra razón para no decir «efecto».
* **Los cinco alimentos principales no se abrieron.** Con esos años no se alcanzaría a ver si su precio ya venía subiendo, así que pasar no habría dicho nada. Quien valida sí vio esa cifra, antes de que se quitara la pregunta, y no la contó.
  Por eso otra pregunta de los cinco con esos años la tiene que juzgar Efectos.

**¿Y la causa de afuera que la volvería un efecto? Se buscó, sin abrir ningún precio, y no está.** Tendría que bajar lo que llega con una fuerza (F) de 10 o más, en ocho casos separados o más:

| Causa | Casos, de 2019 a 2025 | Por qué no sirve |
|---|---|---|
| Vía cortada por lluvia o derrumbe | 19 | No baja lo que llega: +2 por cada 100 t que venían por ahí (±6). F de 0,3 |
| Lo mismo, 7 días o más, todos los alimentos | 12 | +5 (±5). F de 3,3 |
| Bloqueo por protesta, 7 días o más, todos los alimentos | 7 | −11 (±13). F de 6,1 |
| El mismo mercado, parado por sus comerciantes contra una tarifa a los vehículos: [14 y 15 de julio](https://agraria.pe/noticias/comerciantes-del-mercado-mayorista-acatan-paro-de-48-horas-32531) y [3 y 4 de agosto de 2023](https://www.exitosanoticias.pe/actualidad/gran-mercado-mayorista-lima-comerciantes-acatan-paro-segundo-dia-consecutivo-n105203) | 2 | Es la más limpia: esos días entró de 55 a 100 % menos, y nada tiene que ver con una cosecha. Pero son dos, y se anunciaron días antes |

Mientras no haya más paros del mercado, la palabra se queda en `asociacion`.

**La apuesta de 2027, escrita el 1 de enero de 2027, antes de cualquier dato de ese año** ([`menos_llega_apuesta.py`](../../../python/enso/cadenas/menos_llega_apuesta.py)). De enero a octubre, por cada 10 % menos que llega:

| | Tiene que dar | Por qué esa raya | De 2019 a 2026 |
|---|---|---|---|
| Las 25 | 1,4 o más | Si no hay nada, un año solo la pasa 1 de cada 40 veces | de 3,4 a 6,7 |
| Lo que no se guarda menos lo que se guarda | 2,6 o más | Igual | de 2,8 a 5,1 |
| Los cinco | 3,7 o más | Igual | de 4,3 a 13,3 |

* **Solo piso, sin techo.** Los ocho años de antes la habrían pasado, y se sabía al escribirla: por eso solo vale 2027.
* **Si las 25 no pasan, su frase sale de la pantalla** y de las otras dos no se dice nada, haya El Niño o no. Si pasan, cada una de las otras se gana sola, siempre como `asociacion`.
* **Se abre una vez, el 8 de noviembre de 2027.** Antes, el programa no lee los datos, y nadie saca esta cifra con datos de ese año por otro lado. Se guarda la huella de los dos archivos.

Quien valida la firmó ese mismo día con su propio programa (42 corridas por ocho años) y pidió tres cosas más, que ya están en la cuenta:

* **Cada raya puede subir y nunca bajar.** Antes de ver la cifra se cruzan las toneladas de 2027 con los precios de los otros ocho años, en las mismas semanas del calendario y cuatro antes y después: 24 cruces donde no hay nada
  que encontrar. Si se mueven más de lo escrito, vale eso. Así un año raro no pasa por raro: con las toneladas de 2020 las rayas habrían sido 1,7, 2,8 y 3,4.
* **Un año cortado no contesta.** Hacen falta 35 de las 43 semanas, y 20 de las 25 verduras con 30 semanas cada una. Si la fuente se callara en junio, la raya se pasaría sin que haya nada 8 de cada 100 veces. Con menos, es `sin-dato` y la frase
  se queda como está.
* **El número de la frase puede bajar y nunca subir.** Si 2027 pasa con 2,0, decir «3 % o más» sería más de lo que ese año dio. Por eso se cuentan todos los años juntos y la frase toma el borde de abajo, redondeado, o 3 si sale más.
  Por debajo de 2, que es lo mínimo que se pidió siempre, no hay frase.

**Los otros tres aceleradores no se ven:** que ya viniera faltando (0,2, entre −1,6 y 1,9), lo que falta contra lo que sobra (−0,8, entre −2,2 y 0,5), y que falten muchas a la vez (−0,9, entre −1,7 y 0,0).

**Lo que no queda limpio.** Día por día, el precio sube 2,0 el día que falta y 0,7 el siguiente. Pero ya venía subiendo 0,4 tres días antes (0,1 a 0,7) y 0,7 el día anterior (−0,2 a 1,6): es lo que se vería si alguien ya sabía
que venía poco. Es otra razón para no decir «efecto».

**¿Se parece a lo que midieron otros?** Dos estudios, y ninguno es de Lima:

* **Derrumbes en Colombia, 2013 a 2020** ([Nino, 2026](https://doi.org/10.1016/j.foodpol.2026.103051), leído solo el resumen). En una semana, el mercado que queda detrás del derrumbe recibe 2 a 3 % menos y paga 0,5 a 0,9 % más. Por cada 10 % menos, son
  unos 2 a 4,5 %. Aquí, 3,2 a 6,0. Un derrumbe sí es una causa de afuera: eso dice que el tamaño es creíble, no que lo de Lima ya sea un efecto.
* **Tifones en Taiwán, 66 verduras día por día** ([Yu, McCarl y Zhu, 2022](https://jiandazhu.github.io/doc/Typhoon.pdf)). Con los tifones que se anunciaron y nunca llegaron, el precio subió 3,8 % y no faltó nada. Es el enredo que
  aquí no se puede separar, medido.

**Lo que se paga.** 2026 queda gastado para esta pregunta. Y es un promedio de 25: van de 0,1 (camote) a 12,4 (apio), y la cifra de una sola no se publica.

## 8. Lleva un mes al doble de lo usual: ¿cuánto dura?

Quien compra para un comedor o un hospital decide por meses, y el pronóstico llega a unas semanas. Desde la semana del 7 de diciembre de 2026 la papa promedia en cuatro semanas el doble de lo usual, y otras 17 verduras entraron en lo
mismo desde agosto. Programas: [`temporadas_caras.py`](../../../python/enso/cadenas/temporadas_caras.py), la cuenta, y [`caras_hoy.py`](../../../python/enso/cadenas/caras_hoy.py), lo que sale cada día.

**Las reglas se escribieron el 1 de enero de 2027, antes de mirar cuánto duró ninguna.**

| Qué | Definición |
|---|---|
| Lo usual | La mediana, entre los años de antes, del precio de esas mismas nueve semanas del año. Solo lo de antes del alza, para que no se cuente a sí misma |
| Temporada cara | La primera semana en que el promedio de cuatro semanas llega al doble, sin otra así en las trece de antes |
| Cuáles | 31 verduras más papa, cebolla, limón, tomate y zanahoria, al por mayor en Lima. SIEA desde 2019 y precios del propio mercado antes, en soles de hoy |
| Años | La cuenta, de 2017 a junio de 2025: 40 con precio a los seis meses. El examen, las 10 que empezaron de julio de 2025 a junio de 2026 |
| Con una que fallara, nada | Menos de 30 casos o de 12 trimestres; un rango de la del medio que fuera de «volvió» a «sigue al doble»; que un año, una verdura, la raya de 1,75, las dos encuestas o las que tardan en crecer la sacaran de ese rango |

### Qué salió: la mitad vuelve en seis meses, y una de cada siete no

Abierta una vez. Pasó las seis condiciones. Quien valida la repitió con otro programa.

| Cuántas veces lo usual costaba la del medio | Esta cuenta | La de quien valida |
|---|---|---|
| A los tres meses | 1,32 (0,97 a 1,71) | 1,41 |
| **A los seis** | **0,98 (0,80 a 1,29)** | **0,98 (0,84 a 1,17)** |
| Al año | 0,99 (0,79 a 1,35) | |
| A los seis, 8 de cada 10 estaban entre | 0,66 y 2,03 | |

* **El examen: 8 de 10 cayeron en esa banda,** en los dos programas. Con 5 o menos la frase no salía. Las dos de afuera son las últimas en empezar, el apio y la caigua, y sus seis meses terminaron dentro de este El Niño: 3,9 y 2,6 veces.
* **Con las 50 juntas,** 26 costaban lo usual o menos y 7 seguían al doble, otra vez en los dos.
* **Las que tardan en crecer vuelven más despacio.** Son 20 casos de las que necesitan 115 días o más de la siembra a la cosecha: a los tres meses, la del medio iba en 1,5; a los seis, en 1,15, y 13 costaban como mucho un cuarto más que lo usual.
* **No hay vaivén que se vea.** Un año después, 2,9 de cada 10 costaban 0,8 veces lo usual o menos, contra 2,4 en una semana cualquiera: no se dice que después de una temporada cara sobre.

**Las frases firmadas** ([`temporadas-caras.json`](../../../python/enso/data/cadenas/temporadas-caras.json)):

* «Otras 50 veces que una verdura costó el doble de lo usual durante un mes, seis meses después la mitad ya costaba lo de siempre o menos, y 7 seguían al doble.» Dice «la mitad» y no «la del medio», que nadie lee bien de apuro.
* Siempre al lado de la papa, la cebolla y el tomate: «De las 20 que tardan casi cuatro meses o más en crecer, 13 costaban como mucho un cuarto más que lo usual, y 3 seguían al doble. A los tres meses, la mitad costaba 1,5 veces lo usual o más.»
* «En 23 de las 50 había El Niño a los seis meses, y 11 ya costaban lo de siempre o menos. En casi todas era más débil que el de ahora.» **Siempre al lado de la primera.** Abajo, de dónde sale.
* «Las dos últimas, de abril y mayo de 2026, costaban más a los seis meses que al empezar: apio y caigua.» No «siguen caras»: la caigua había vuelto a 1,2 a los tres meses y subió otra vez.

**Nunca al lado del limón.** De sus cinco temporadas, las dos que empezaron en marzo de un año de lluvia, 2017 y 2023, estaban en 0,9 y 1,2 a los tres meses, y en 3,2 y 4,0 a los seis: la segunda falta, la de setiembre.

### ¿Y si El Niño sigue?

La regla se escribió el 1 de enero de 2027, ya con la lista de las 50 a la vista y antes de cruzarla con el mar. El Niño es el índice costero del ENFEN (ICEN) sobre 0,5 tres meses seguidos o más; noviembre y diciembre de 2026 no estaban publicados y se tomaron
como cálidos, igual que el ENFEN. Quien valida lo repitió: «no se ve que dure más».

| A los seis meses | Casos | La del medio | Lo usual o menos | Al doble |
|---|---|---|---|---|
| Había El Niño | 23 | 1,01 | 11 | 4 |
| No había o ya había terminado | 27 | entre 0,92 y 0,98 | 15 | 3 |

* **1,05 veces no es diferencia:** con los calendarios de El Niño de otros años sale eso o más en 30 de 63.
* **Y contesta solo la mitad de la pregunta.** De las 23, cuatro llegaron a los seis meses con el mar tan caliente como para llamarlo extraordinario, las cuatro en este El Niño: 0,9, 0,9, 2,6 y 3,9 veces. Y en 12 El Niño empezó después que el precio: por eso «había» y no «seguía». Por eso la frase dice que casi todas se contaron con uno más débil.
* **Al año es una pista y nada más:** 1,48 contra 0,95, pero sale en 12 de 62 calendarios. Se sabrá con las 18 que empezaron de agosto a diciembre de 2026, entre agosto y diciembre de 2027.

**1998, el que más se parece en fuerza.** El INEI trae los precios del Mercado Mayorista N.° 1 de Lima, por mes, desde 1995. Doce verduras y raíces contra el mismo mes de 1995 y 1996, sin la inflación:

| 1998 | ene | feb | mar | abr | may | jun | jul | ago | set | oct | nov | dic |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| La del medio, % sobre lo usual | 0 | 1 | 33 | 90 | 74 | 89 | 36 | 21 | −1 | −11 | −5 | −4 |
| **Papa blanca** | 11 | −1 | 45 | 63 | 82 | 97 | 126 | **134** | 132 | 55 | 1 | −9 |
| Un cuarto más o más, de 12 | 3 | 4 | 6 | 8 | 8 | 9 | 6 | 6 | 4 | 3 | 4 | 4 |

* **El mar llegó a lo más caliente en noviembre de 1997 y la comida, de cinco a diez meses después.** Firmado: «En 1998, en el mercado mayorista de Lima, lo más caro fue de abril a junio: cada mes, 8 o 9 de doce verduras y raíces costaron al menos un cuarto más que lo usual. En setiembre ya eran cuatro, y una era la papa, a más del doble. En noviembre la papa volvió a lo de siempre.»
* **Siempre con 2023 detrás:** «En 2023 fue distinto: en octubre, con El Niño todavía ahí, la mitad ya costaba lo de siempre o menos.» Son dos casos con dos formas: se cuentan y no se promete. Por eso no dice «suele».
* **Lo usual son dos años.** Con uno solo de los dos, de abril a junio sale de 51 a 105 % más. En todo el país ([cuadro 12.25](https://proyectos.inei.gob.pe/web/biblioineipub/bancopub/Est/Lib0172/cap12/cap12025.htm)) empieza el mismo mes, sube menos (de 25 a 40 %) y dura hasta setiembre: no se ponen juntos.
* **De afuera, el mismo momento:** en cuatro El Niño costeros fuertes, los alimentos frescos llegan a lo más alto al terminar el primer año ([FMI 2025/144](https://www.imf.org/en/publications/wp/issues/2025/07/25/building-macroeconomic-resilience-to-natural-disasters-and-persistent-temperature-changes-568891)).

**¿Por qué costó el doble, si el país cosechó más papa?** Lo preguntaron cuatro de cuatro lectores. El total del año esconde los meses ([INEI, 24 informes mensuales](https://proyectos.inei.gob.pe/web/biblioineipub/bancopub/Est/Lib0129/C1-202.htm),
cuadro 1.202; la regla se escribió antes de abrirlos):

| Papa, todo el país, miles de t | 1996 | 1997 | 1998 | 1998 contra 1997 |
|---|---|---|---|---|
| Todo el año | | 2 397 | 2 589 | +8 % |
| Enero a abril | | 862 | 1 251 | **+45 %** |
| Mayo y junio | 930 | 905 | 676 | −25 % |
| **Julio a setiembre, cuando costó más** | 240 | 274 | 201 | **−27 %** |
| Octubre a diciembre | 385 | 356 | 462 | +30 % |

* **La cosecha vino antes.** Con las hectáreas sale igual: 48 % más de enero a abril y 26 % menos de julio a setiembre. Eso quita la contradicción.
* **Firmado, y va debajo de lo que costó la papa en 1998:** «En 1998 el país cosechó algo más de papa que en 1997, pero vino antes: de enero a abril, 45 % más; de julio a setiembre, 27 % menos. La cosecha sola no lo explica: en Lima ya estaba cara
  desde marzo.» K22 saca cada cifra de sus toneladas, y «desde marzo», de la tira de precios.
* **No prueba que por eso costara el doble.** En marzo y abril ya costaba 1,45 y 1,63 veces lo usual, con 44 % más de cosecha. A ese mercado entró solo 6,5 % menos de julio a setiembre que en 1995 a 1997: ni con la cifra más alta de los
  estudios alcanza para más de un tercio. Y en once años de ahora (2013, 2014 y 2018 a 2026) cosechar menos en esos meses no va con papa más cara.
* **Lo de más fue lejos de Lima:** en el año, La Libertad 93 % más y Cajamarca 30 % más; Huánuco 14 % menos y Junín 6 % menos. Los departamentos que hoy dan la papa de Lima, pesados por lo que mandan, quedan iguales (−0,5 %).
* **La Libertad se duplica y nadie lo explica.** Si todo lo suyo de más (164 mil t) fuera de enero a abril y no fuera cierto, esos meses quedarían en 26 % más y no en 45 %. La cosecha vino antes de todos modos, y de julio a setiembre no cambia.
* **No venía cara:** de julio a setiembre de 1997 costaba de 1,19 a 1,27 veces lo usual. Pero 1995 fue muy barato, y el «más del doble» se apoya en él: contra 1997 solo es casi el doble (1,9).
* **Sin dato:** la cosecha por mes de cada departamento, así que no se puede decir si falló la costa. En junio y julio el INEI nombra lugares de la sierra.

### Cómo se va sola

**Este año puede ser distinto, y hay señales.** De las 10 del examen, seis ya cumplieron un año, y ese día las seis estaban sobre lo usual: de 1,5 a 3,9 veces. Nunca hubo 18 comienzos en cinco meses. Por eso la frase no espera a que alguien la saque:

* Cada una de las que empezaron desde julio de 2026 se mira al cumplir 13 y 26 semanas, contra la banda de las 40 primeras (de 0,83 a 2,05, y de 0,66 a 2,03). Si caben tan pocas que por azar pasaría menos de una de cada cien veces, no sale
  nada, y el estado de la ronda dice por qué.
* **Una de cada cien y no de cada veinte,** que era lo escrito: mirando cada vez que otra cumple, con veinte se iría una frase cierta de 20 a 39 veces de cada 100; con cien, de 4 a 23. Una en que de verdad solo cupiera la mitad se iría de 83 a 90.
  La cuenta y el cambio son de quien valida.
* El 1 de enero de 2027, cinco habían cumplido 13 semanas y cuatro cabían. La de afuera es el poro: 4,6 veces.

**La prueba con fecha:** las 18, a los seis meses de cada una, hasta junio de 2027. **La papa, el 7 de junio.** Si no cabe, se dice.

### Por qué un especialista lo rechazaría

1. **«Escoges lo que está carísimo: por fuerza baja.»** `Trade-off:` cierto, y quien compra está mirando eso mismo. Por eso se cuenta lo que pasó y no se dice por qué.
2. **«Cincuenta casos no son cincuenta.»** `Fixed:` cuentan juntos los del mismo trimestre, 18 en las primeras 40, y el rango sale de ahí (`test_cadenas_temporadas_caras.py`).
3. **«La mitad consuela, y este año no se parece a ninguno.»** `Fixed:` van al lado las 7 que siguieron al doble, las dos últimas y que casi todas se contaron con un El Niño más débil, y la frase se va sola si este año deja de caber (`test_cadenas_caras_hoy.py`, `test_cadenas_ronda.py`).
4. **«Un culantro no es una papa.»** `Fixed:` la cuenta de las que tardan en crecer va siempre al lado, y la página rechaza una sin la otra (`cadenas-documento.test.mjs`).
5. **«Las 18 de este año comparten una misma causa.»** `Gap:` la regla que saca la frase las cuenta como sueltas, así que se iría antes de lo debido. Se prefiere ese error al otro.
