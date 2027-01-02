# Efectos entre indicadores: qué salió y qué se apartó del diseño

El diseño ([efectos.md](efectos.md)) se congeló en la versión 11, el 31 de diciembre de 2026, antes de estimar nada. Aquí va cada resultado y, con su hora de Lima y su motivo, cada cosa que se hizo distinto.

## Lo que se apartó del diseño

| # | Cuándo | Qué había visto | Qué cambió | Por qué |
|---|---|---|---|---|
| D1 | 31 dic, 19:10 | Ningún resultado | **E7 descuenta también lo que el precio mayorista hace en las semanas siguientes.** El diseño decía que no. La cifra principal es lo acumulado a las 3 semanas de una sola alza o baja; «suben igual que bajan» se prueba a 1, 3 y 6 semanas | Lo vio Métodos, con precios inventados. Un precio que sube de golpe y baja despacio inventa una diferencia entre alzas y bajas aunque la tienda traslade todo por igual. Lo repetí con mi programa: a las 3 semanas daba 0,55 en alzas y 1,06 en bajas donde la verdad era 1 y 1. Descontando lo que sigue da 0,99 y 1,04 |
| D2 | 31 dic, 19:10 | Cuántos días hay de cada variedad y cuánto varía el precio mayorista en una semana | E7 usa promedios por semana, como todo lo demás. Los lunes, miércoles y viernes quedan para medir la demora en días. Parejas de la misma variedad: papa yungay, cebolla roja, limón sutil en bolsa, tomate y zanahoria. Cada alimento pesa según lo poco que suele moverse, para que el limón no decida solo | El diseño no lo decía |
| D3 | 31 dic, 19:10 | Lo mismo | Un episodio de E7 es un cambio de 10 % o más en una semana, separado del siguiente por 4 semanas o más sin otro | Una causa que se mueve todos los días no tiene episodios si no se fija un tamaño |
| D4 | 31 dic, 19:18 | **El resultado de E7** | Los episodios de E7 se cuentan por alimento, y los cinco juntos valen los del que menos tiene. Como estaba escrito, juntando los cinco, salían 5 alzas y 7 bajas | En cinco mercados que se mueven tanto, casi todas las semanas hay alguno con 10 %: se encadenan en «episodios» de meses. Validación cuenta juntos los que tienen el mismo motivo, y cada mercado es el suyo. **Se decidió viendo el resultado:** sin este cambio, ninguno de los dos pasaría la prueba E1 |
| D5 | 31 dic, 19:18 | El resultado de E7. Nada de E1 ni de E2 | **Manda la prueba de azar.** El rango por grupos se publica al lado, y el que se muestra es el más ancho de los dos, pero la corrección por ocho hipótesis se pide solo al azar | Lo vio Validación: con 5 departamentos, pedirla también a los errores por grupo exige caídas de 33 %, y un remuestreo con 5 grupos nunca baja de p = 0,06. Ningún efecto podría pasar |
| D6 | 31 dic, 19:18 | Lo mismo | En los precios se publica también la semana −1 en niveles | Validación: si el precio sube la semana antes de la lluvia, el efecto medido desde ahí sale más chico |
| D7 | 31 dic, 19:18 | Lo mismo | E10 mira tres cosas que se multiplican: hectáreas sembradas, parte que se cosecha y toneladas por hectárea cosechada | Lo pidió Métodos: lo que se aró sin cosechar no entra en ningún rendimiento |
| D8 | 31 dic, 19:31 | El resultado de E7. Nada de E1 ni de E2 | Lo que no debe moverse en E2 son cinco alimentos de fábrica o de afuera (fideos, azúcar, lenteja, aceite y arroz), uno por alimento medido, y no dos. El 2019 lleva sus propias partes por origen, solo para descontar las semanas de antes de enero de 2020. En IMERG, los percentiles son de 1998 a 2020, que es lo que hay | El diseño necesita un placebo por alimento; lo demás no lo decía |
| D9 | 31 dic, 19:33 | El resultado de E7 y el de E2. Nada de E1 ni de E9 | En E1, la lluvia que no debe mover nada es la de una provincia que no manda papa, de un departamento sin ninguno de los orígenes, con las horas de viaje a Lima más parecidas (`rutas-a-lima.csv`); una por origen, sin repetir | El diseño decía «a la misma distancia» sin decir cómo se elige |
| D10 | 31 dic, 19:33 | Lo mismo | E9 junta los cinco alimentos: 2 % o más de lo que llega, cada alimento con el mismo peso. «Lluvia en la ruta» es lluvia dañina en alguna provincia que cruza la ruta usual, con el campo de origen sin lluvia dañina. La del campo se descuenta. Aquí entran los valles secos de la costa: lo que se mide es su camino | El diseño no decía qué alimentos ni qué ruta: las rutas llegaron hoy |
| D11 | 31 dic, 23:31 | Los resultados de E7, E2 y E1. Nada de E9 | En E9, lo que no debe mover nada es la lluvia dañina en el camino de otro origen, que no comparte ninguna provincia con el suyo y dura lo más parecido. La lluvia del camino propio y la del campo se siguen descontando | El diseño no le daba a E9 su prueba de lo que no debe moverse |
| D12 | 31 dic, 23:31 | Lo mismo | Un vínculo cuyo rango de 95 % incluye el cero se entrega como `no-se-ve`, con lo más grande que todavía podría ser | El documento de la pantalla ganó esa palabra después del diseño. Antes salía como `asociacion` y eso decía de más |
| D13 | 31 dic, 23:36 | Los resultados de E7, E2, E1 y E9 | Una causa que nunca ocurre, o una semana de lluvia sin dato, detienen la cuenta. La última semana de una serie que trae un solo día por semana se lee entera | En E9 la segunda fuente de lluvia daba **cero exacto, con un rango de cero a cero**, y eso pasaba la prueba de «dos caminos dan lo mismo». Una regla compartida, nueva, borraba la última semana del satélite y con ella la cantidad de daño. Lo ya abierto (E1, E2 y E7) se calculó antes de esa regla y vuelve a salir igual |
| D14 | 31 dic, 23:45 | Lo mismo, y 2026 en E7 | E7 no se repite usando la lluvia como empujón del precio mayorista, que es lo que prometía el diseño | En E2 la lluvia no mueve el mayorista (0,1, con un error de 6,4): es un empujón que no empuja, y dividir por él da cualquier número. En su lugar, Validación miró las 179 bajas que llegaron con más toneladas: 1,23 (0,61 a 1,85) |
| D15 | 1 ene, 00:02 | Los resultados de E7, E2, E1 y E9. Nada de E4; solo cuántos cortes hay y dónde | **E4 se mide por semana y solo con protestas.** Causa: un corte total por protesta que empezó esa semana en la misma vía y la misma provincia que cruza la ruta usual de ese origen (Provías, 2018 a 2026). Las 36 salidas, la comparación y la medida (esa semana y la siguiente) son las de E9. Se descuentan los cortes por lluvia o derrumbe y la lluvia dañina en el campo y en el camino. La prueba de azar mueve campañas enteras de protestas. Segunda fuente: 2 días o más de bloqueo de la Defensoría en una provincia que cruza. No debe moverse: cortes en el camino de un origen que no comparte provincias | El diseño pedía cierres de 24 horas, día por día, y nadie anota cuándo volvió a pasar el primer camión. Por lluvia no alcanzan los casos ([abajo](#los-cierres-de-vía-por-lluvia-por-qué-no-se-intentan)) |
| D16 | 1 ene, 00:12 | Todo lo anterior y E4 | **Comprobar la cadena E1, E3, E7 contra E2 no prueba nada.** Si E3 usa la misma exposición y las mismas semanas que E2, el producto da E2 por álgebra, salga lo que salga. No se presenta como comprobación, y la cadena no se arma hasta que Validación apruebe con qué | Lo encontró Métodos. El diseño decía «se comprueba que dé parecido», y esa prueba no puede fallar |
| D17 | 1 ene, 00:12 | Lo mismo | **Desde hoy E7 se mide con todo lo que haya, también 2026**, cada vez que se vuelven a medir los vínculos. Las demás preguntas siguen en 2025: 2026 está cerrado para ellas. Ninguna palabra sube sola; una firma vale si pasan todas las pruebas y la cifra de hoy cae dentro del rango que se firmó (0,58 a 1,66 en las bajas) | La prueba de E7 con 2026 ya se gastó. Lo pide quien dirige, para que la pantalla se mantenga al día. El margen lo fijó Validación: con 0,05, el azar le quitaría la palabra la mitad de las veces en un año |
| D18 | 1 ene, 01:00 | Todo lo anterior y los feriados | **E3, E5, E8 y E10 no se corren.** E6 queda en la cuenta del costo ([flete.md](flete.md)) | La tabla de abajo dice qué falta en cada una. Correrlas igual daría un número que no se podría creer |
| D19 | 1 ene, 04:40 | Cuántas hectáreas se perdieron y cuánto varía lo que manda cada departamento en meses **sin** pérdidas. No se miró qué llegó después de una pérdida | **E8 sigue sin correrse, ahora por otro motivo.** Datos consiguió hectáreas perdidas desde 2003, con un cero que es un cero. Ya no faltan datos: las pérdidas fueron chicas frente a lo que se siembra | Antes de correr se contó si alcanzaba. Detalle [abajo](#hectáreas-perdidas-por-qué-no-alcanza) |
| D20 | 1 ene, 05:10 | Todo lo anterior | **Una prueba que no puede fallar no cuenta.** Lo que no debe moverse en E7 pasa a ser el puesto de los otros cuatro alimentos. Y en todos los vínculos, si la prueba es tan imprecisa que no vería ni un tercio del efecto, no dice nada: ni pasa ni falla | Efectos lo encontró al objetar una pregunta de Métodos; Validación lo repitió y lo pidió para todos. **Ninguna cifra ni ninguna palabra cambió** ([tabla](#qué-pruebas-podían-fallar)) |
| D21 | 1 ene, 06:05 | Nada del resultado: se escribió antes de abrirlo | **La parte de E5 que faltaba, la brecha con la ciudad cortada, se corre con otro diseño:** doce alimentos frescos en 26 ciudades, solo cortes en otro departamento, y contra las vecinas con la vía abierta | El diseño pedía tres alimentos al por mayor. Con doce en el puesto se ve desde 1,4 %. Lo demás lo pidieron Métodos y Validación al atacarla ([detalle](#e5-en-las-ciudades--de-un-corte-por-protesta-a-la-comida-de-la-ciudad-que-queda-detrás)) |
| D22 | 1 ene, 09:42 | De 2020 a 2025, todo E2. De 2013 a 2019, nada: la regla y el programa se escribieron antes (`abd4c43bb`) | **E2 se vuelve a preguntar con las toneladas de 2013 a 2019, con el promedio de las dos fuentes de lluvia** y sin la campaña de 2016-17. Y de la lluvia ya no se dice hasta cuánto podría ser | Datos consiguió esas toneladas. Lo de las dos fuentes y 2016-17 lo pidió Validación; quitar los paros, Métodos. Con una sola fuente, «menos de 13 %» podía esconder una caída casi cuatro veces mayor |

## Lo que no se pudo contestar, y qué lo permitiría

| Pregunta | Por qué no | Qué la reabriría |
|---|---|---|
| **E3** · Cuánto sube el precio si llega menos | La única causa de afuera que mueve lo que llega era la lluvia dañina, y no lo mueve (−0,6 %, entre −12,2 y 10,9). Una causa así necesita una fuerza (F) de 10 o más; aquí es casi cero. Comparar sin más lo que llega con el precio mezcla las dos direcciones: cuando el precio sube, también se manda más | Una causa que quite mucho de golpe y no dependa del precio: un cierre largo de una vía con fecha de inicio y de fin |
| **E5** · Cuánto sube el precio **en Lima** si se cierra una vía | Los bloqueos quitan 12 % a los orígenes de atrás, sin distinguirse de cero. En el total de Lima es todavía menos, y en los precios de Lima la prueba de la lluvia solo vería alzas de 26 % o más | Lo mismo. El corte de la Panamericana Sur es un caso, y se cuenta como caso |
| **E6** · Cuánto sube el precio si sube el diésel | Son céntimos por kilo: ningún método los vería en precios que se mueven de a soles | Nada razonable. Queda la cuenta del costo |
| **E8** · Cuánto menos llega por cada hectárea perdida | Solo se vería una caída de 24 % o más, y la pérdida del medio fue de 5 % de lo sembrado ([detalle](#hectáreas-perdidas-por-qué-no-alcanza)) | Hectáreas perdidas **por cultivo y distrito**, de las agencias agrarias; o una pérdida mucho mayor que las de 2019 a 2025 |
| **E10** · Cuánto rinde menos la papa de la costa con calor | La cosecha por departamento va de 2017 a 2025, y en ese tiempo los valles de Lima tuvieron **una** temporada con noches calientes, 2023 (+2,4 a +2,6 °C de junio a noviembre; los demás años, menos de 0,7). Lo de 2026 (+4,6) no sirve: de ahí salió la idea. Queda lo que dicen los estudios ([cultivos.md](cultivos.md)) | Cosechas por valle de 1983, 1997 y 2015, las otras tres temporadas calientes desde 1981 |
| Cuánto cambia la cosecha o el precio si sube el fertilizante | La urea casi triplicó su precio entre 2019 y 2022, pero desde 2019 son **tres** movimientos de 15 % o más en un trimestre: la subida de 2021-22, la bajada de 2022-23 y la subida de marzo a mayo de 2026. Hacen falta cuatro para `asociacion` y ocho para `efecto`. Y 83 % de lo que cambia en un año les pasa a todos los departamentos a la vez: no queda con quién comparar | Cuánto fertilizante usó cada departamento y cada campaña. Mientras tanto se cuenta como historia, con fechas |
| Si se corta la vía a Lima, ¿le pagan menos al agricultor? | El precio en chacra es de un mes entero, y un paro puede empezar porque el precio cayó ese mismo mes. Con cortes al azar, la prueba de que no venía bajando solo diría algo si la baja fuera de 29 % o más. No se abrió | El precio en chacra por semana o por día |

## Hectáreas perdidas: por qué no alcanza

Hectáreas perdidas que registró el INDECI en cada departamento (`cultivo-perdido`), contra lo que ese departamento sembró en los doce meses anteriores, de junio de 2019 a octubre de 2025. Solo los diez departamentos que mandan 5 % o más de la papa, la
cebolla, el tomate, la zanahoria o el limón de Lima.

| Lo perdido en un mes | Meses y departamentos | Episodios, separados por más de tres meses |
|---|---|---|
| 2 % o más de lo sembrado | 21 | 6 |
| 5 % o más | 9 | 4: febrero de 2021, agosto de 2021, noviembre de 2022 y marzo de 2023 |
| 10 % o más | 4 | 3 |
| 20 % o más | Ninguno | 0 |

* **El peor mes quitó 11 %** de lo sembrado. Sumando toda una campaña, el peor caso es Lambayeque en 2022-23, 19 %; pasan de 10 % seis casos, en tres campañas.
* **Lo que varía solo.** Sin ninguna pérdida, lo que manda un departamento en seis meses cambia cerca de 25 % de un año a otro. Con seis episodios, la caída más chica que se vería es de 24 %; con los cuatro grandes, 28 %. La pérdida del medio es de 5 %.
* **Ni en el peor caso se vería.** Si cada hectárea perdida faltara entera en Lima, y todos los cultivos perdieran por igual, el peor mes daría una caída de 11 %: menos de la mitad de lo que se puede ver. Con la mitad de ruido se vería desde 13 %, y tampoco alcanza (Validación lo repitió y está de acuerdo).
* **Hacen falta ocho episodios** para la palabra `efecto`, y hay seis contando los chicos.
* **Lo que no dice.** El 5 y el 11 % son de todo lo sembrado en el departamento, no de cada alimento: 11 % puede ser casi toda la cosecha de uno solo. Y el registro cuenta emergencias: lo que se pierde de a pocos por calor o plaga no está.
* **«No alcanza para medirlo» no es «no importa».** Si se pierde la mitad de un valle, llega menos. Lo que no se puede es decir cuánto por cada hectárea.

Se repite con `revision/e8_alcance.py`, en la carpeta del proyecto.

## Qué pruebas podían fallar

La pregunta la puso Validación: si lo que no debe moverse se hubiera movido un tercio del efecto, ¿se habría visto? Donde no se ve ningún efecto, el tercio es del más chico que se podría ver.

| Vínculo | Lo que no debe moverse | Su rango, más o menos | Un tercio del efecto | ¿Cuenta? |
|---|---|---|---|---|
| **Del mayorista al puesto** (E7), alzas y bajas | El puesto de los otros cuatro alimentos | 0,22 | 0,35 y 0,38 | **Sí, y pasa** |
| Lluvia → toneladas en Lima (E2) | Alimentos de fábrica | 62 | 4 | No: salían toneladas de otro tamaño cada semana |
| Lluvia → precio en Lima (E2) | Alimentos de fábrica | 3 | 9 | No: cambian de 1 a 2 % por semana, pase lo que pase. Los frescos, de 9 a 18 % |
| Lluvia → papa de cada provincia (E1) | Lluvia donde no hay papa | 17 | 5 | No |
| Lluvia en el camino (E9) | Lluvia en el camino de otros | 7 | 5 | No, por poco |
| Cortes por protesta (E4) | Cortes en el camino de otros | 11 | 5 | No |
| Feriados (E11) | La misma época sin feriado | 7 | 1; en fin de año, 4 | No |

* **Solo E7 dice más que «no se ve», y es el único que tiene esta prueba.** A los demás no les quita nada: «no se ve» no se apoya en ella. Pero si alguno diera un efecto con más datos, **le faltaría una prueba** y no podría llamarse `efecto`.
* Las semanas de antes de la causa (la prueba E2) tienen ahora la misma regla. En E7 cuenta. En la lluvia y en los cortes, no: los cortes la daban por pasada con un rango de ±10.
* En E2 se quitaron los alimentos de fábrica y no se puso nada en su lugar. Lechuga, betarraga y apio vienen de los valles de Lima y no pasan por esa lluvia, pero con ellos solo se vería un 15 % (Validación): tampoco dice nada.
* **Que otro camino dé lo mismo (E6) pedía poco:** que los dos rangos se tocaran. Desde las 05:30 del 1 de enero el otro camino también tiene que dejar fuera el cero y quedar entre la mitad y el doble. En E7 los tres pasan, en alzas y en bajas; en el Callao, 0,92 (0,43 a 1,40) y 1,01 (0,44 a 1,58). En lluvia y en vías no dice nada o falla, y ahí la palabra ya era «no se ve».

## El efecto más chico que se podría ver, con todas las pruebas

La tabla del diseño dice qué caída pasaría **una** prueba. Para la palabra `efecto` hace falta más. Lo calculó Validación con otro programa y 2 000 repartos, sin cruzar la lluvia verdadera; el suyo repite mis cifras de una sola prueba (−15, −13 y +26 %).

| Hipótesis | Una sola prueba | Con la corrección por ocho | Si además las semanas previas tienen que salir quietas |
|---|---|---|---|
| E1, papa, semanas 0 y 1, % de una semana normal | −15 | −19,5 | **−23,5** |
| E2, toneladas, si toda la oferta estuviera bajo lluvia dañina | −13 | −18 | **−20** |
| E2, precio, igual | +26 % | +38 % | **+55 %** |
| E9, lluvia en el camino con el campo seco (36 salidas, 19 episodios; 1 000 repartos, sin el verdadero) | −16 | −21 | sin calcular |

Lo esperado era de −10 a −40 %: solo la mitad más fuerte puede llegar a llamarse `efecto`.

## El efecto más chico que se podría ver en E7

Con las campañas de cada alimento en otro orden, 1 000 repartos, sin mirar el verdadero. Por cada S/ 1 que cambia el mayorista, lo acumulado a las 3 semanas: **S/ 0,56 en alzas y S/ 0,47 en bajas** (0,43 y 0,54 al revés). Lo esperado es de 0,7 a 1,1:
se puede ver. Es algo pesimista: con solo seis campañas enteras, el efecto verdadero se cuela en los repartos y ensancha su margen.

## E7 · Del precio al por mayor al precio al consumidor, en Lima

Papa yungay, cebolla roja, limón, tomate y zanahoria, de enero de 2019 a diciembre de 2025. Por cada S/ 1 por kilo que cambia el mayorista **en una semana**, cuánto cambió el consumidor tres semanas después, sin contar lo que el mayorista hizo luego:

| | S/ por cada S/ 1 | Rango de 80 % | Rango de 95 % | Esa misma semana | Antes de la causa | Palabra |
|---|---|---|---|---|---|---|
| **Alzas:** soles que sube el puesto | 1,06 | 0,83 a 1,29 | 0,72 a 1,40 | 0,80 | El puesto ya venía subiendo, 0,18; dos semanas sobresalen: **no pasa** | `asociacion` |
| **Bajas:** soles que baja el puesto | 1,13 | 0,79 a 1,48 | 0,59 a 1,67 | 0,59 | El puesto venía **subiendo**, 0,16; ninguna semana sobresale | **`efecto`**, firmado por Validación el 1 de enero de 2027 hasta el 30 de junio |
| Bajas, con 2026 dentro: la cifra que se publica | **1,12** | 0,82 a 1,42 | 0,58 a 1,66 | | | |

**En 2026**, que no se había mirado, Validación midió 0,82 en bajas (podía salir de 0,27 a 1,99) y 1,08 en alzas (de 0,49 a 1,64). Las dos pasan. Con las campañas de los cinco alimentos
barajadas juntas, en 265 repartos las bajas nunca dieron más de 0,31. Ese año ya se gastó: ninguna versión nueva de E7 puede usarlo como prueba.

* **No se ve que suba más de lo que baja, ni al revés.** La diferencia a 3 semanas es −0,07 (−0,66 a 0,52). Una es `efecto` y la otra no por **una** prueba, no porque la tienda pase mejor las bajas.
* **Tarda poco.** Más de 80 % pasa dentro de la semana siguiente. Contado por visitas de lunes, miércoles y viernes, la mitad se ve el mismo día.
* **El 1,12 puede estar algo alto.** El puesto venía subiendo antes de una baja: parte de lo que baja después puede ser un pico que se deshace.
* **Por qué las alzas no llegan a `efecto`.** El consumidor ya venía subiendo antes del alza, cerca de S/ 0,20 por cada S/ 1. No es un defecto de la cuenta: con el precio mayorista
  verdadero y una tienda inventada que no se adelanta, sale cero. Algo mueve a los dos, o el consumidor se entera antes.
* **Lo que no debe moverse no se mueve.** Cuando cambia S/ 1 el mayorista de un alimento, el puesto de **los otros cuatro** cambia −0,02 en alzas (−0,24 a 0,20) y 0,03 en bajas (−0,20 a 0,25). Validación, con su programa: −0,04 (−0,20 a 0,12) y 0,04 (−0,12 a 0,21).
  * **La prueba se cambió el 1 de enero, después de ver los datos** ([D20](#lo-que-se-apartó-del-diseño)). Antes eran fideos, azúcar, lenteja, aceite y arroz (0,03 y 0,05), que cambian de S/ 0,03 a 0,17 por semana en el puesto; los cinco de aquí, de 0,10 a 0,69. Casi no podía fallar.
  * **Esta sí puede fallar:** si los otros cuatro se movieran un tercio de lo que se mueve el verdadero, se vería (0,33 y 0,41, con rangos que dejan fuera el cero; lo comprobó Validación).
  * **Por qué sin comparar dentro de la misma semana.** Con esa comparación, el promedio de los otros cuatro da menos un cuarto de la cifra verdadera, por pura álgebra.
  * **También se probó con ajo, arveja, yuca, choclo y pollo, y no dice nada:** 0,35 (−1,06 a 1,76) en alzas y −0,34 (−1,21 a 0,53) en bajas. El rango es demasiado ancho.
  * **En el Callao** sale 0,74 y 1,00, dentro del rango.
* **Otra cuenta, del BCRP, da algo parecido en las alzas:** cerca de S/ 0,50 esa semana y S/ 1 a las cuatro, con 41 variedades en mercados de Lima
  ([Gestión](https://gestion.pe/economia/precios-al-alza-asi-demora-en-pasar-de-los-mayoristas-al-bolsillo-de-los-hogares-noticia/)). La nota no dice a qué llama semana, qué años usó ni cuánto pasa de una baja: sirve para ver que el tamaño es creíble, no como prueba.
* **Una tienda que pasa más de S/ 1** no es un error: cobra también lo que se malogra.

### Intentos de romperlo

Con datos hasta la semana del 21 de diciembre de 2026 (D17). Si la cifra saliera de unos pocos saltos, de una época o del alimento más raro, aquí se caería:

| | Bajas | Alzas |
|---|---|---|
| Todo, hasta hoy | 1,14 (0,59 a 1,68) | 1,08 (0,75 a 1,40) |
| Sin el 5 % de los cambios más grandes, de S/ 0,52 a más | 1,03 (0,52 a 1,54) | 1,06 (0,71 a 1,41) |
| Solo cambios de hasta S/ 1 | 1,15 (0,60 a 1,70) | 1,05 (0,70 a 1,41) |
| 2019 a 2022 | 1,12 (0,41 a 1,83) | 0,83 (0,24 a 1,42) |
| 2023 a 2026 | 1,14 (0,51 a 1,77) | 1,15 (0,77 a 1,54) |
| Sin 2020 | 1,14 (0,58 a 1,69) | 1,08 (0,76 a 1,41) |
| Sin diciembre ni enero | 1,19 (0,58 a 1,79) | 1,08 (0,66 a 1,49) |
| Sin el limón | 0,97 (0,46 a 1,48) | 1,00 (0,63 a 1,38) |

Ninguno la tumba: las bajas quedan entre 0,97 y 1,19, y ningún rango toca el cero. **El limón la empuja hacia arriba:** sin él, las dos quedan en cerca de S/ 1 por cada S/ 1. Estos rangos son los de la cuenta, sin el azar: no reemplazan a los publicados.

### Una cifra no sirve para los cinco

Las diferencias entre alimentos no son azar (Validación: menos de una vez en 10 000). Por eso lo probado es **el promedio de los cinco**, y nunca va en la línea de uno solo.

| Alimento | Alzas, misma semana | Alzas, solo | Bajas, misma semana | Bajas, solo |
|---|---|---|---|---|
| Papa | 0,87 | 0,94 | **0,78** | 0,84 |
| Cebolla | 0,85 | 0,91 * | 0,64 | 0,64 |
| Limón | 1,29 | 1,30 * | 1,65 | 1,68 * |
| Tomate | 1,15 | 1,16 | 1,06 | 1,08 |
| Zanahoria | 1,17 | 1,17 | 1,42 | 1,46 * |

«Misma semana» compara el alimento con los otros cuatro en esa semana, descontando lo que hizo el mayorista de los otros. «Solo» lo compara consigo mismo en otras semanas. * No pasa la prueba de antes.

**En las bajas de la papa defiendo 0,78 y no 0,84.** Es la misma comparación que la cifra principal, y descuenta lo que esa semana movió a todos a la vez (un feriado, un paro). Validación obtiene 0,58 con
la misma semana y 0,73 sin ella; su cuenta no descuenta el mayorista de los otros cuatro. Dicho con honestidad: **entre 0,6 y 0,8, según la cuenta**, y ninguna está probada aparte.

### Un episodio suelto se aparta mucho del promedio

De 2019 a 2025, 111 alzas de 15 % o más en cuatro semanas, una fila por episodio, en su semana más alta. Lo que había subido el puesto por cada S/ 1: **la mitad, menos de 0,71; 8 de cada 10, entre −0,26 y 1,59**.
En bajas (103): 0,53, entre −0,03 y 1,06. Y lo que «falta» por pasar casi no dice qué hará el puesto en las tres semanas siguientes: explica 5 de cada 100 partes de lo que cambia (10 en las alzas).
Por eso la pantalla no puede decir «todavía falta tanto» de un alimento. Es una descripción hecha después de ver el resultado, a pedido de quien diseña la pantalla.

## E2 · De la lluvia dañina en los campos a lo que llega y cuesta en Lima

**No se ve, y no se puede decir hasta cuánto podría ser.** Papa, cebolla, limón, tomate y zanahoria. Promedio de la semana de la lluvia y la siguiente, **si todos los campos de ese alimento estuvieran bajo esa lluvia**:

| | Años | Episodios | Cifra | Rango de 80 % | Rango de 95 % | Al azar sale algo así | Palabra |
|---|---|---|---|---|---|---|---|
| Toneladas, % de una semana normal | 2013 a 2025 | 23 | −2,2 | −8,9 a 4,5 | −14,4 a 9,9 | 55 de cada 100 | `no-se-ve` |
| Precio al por mayor, % | 2020 a 2025 | 11 | 0,1 | −9,3 a 10,4 | −16,3 a 19,6 | 99 de cada 100 | `no-se-ve` |

* **Por qué no se dice «menos de tanto».** Las dos fuentes de lluvia coinciden poco en qué semana fue dañina: correlación 0,36, y no mejora si se promedian dos semanas (limón 0,79; zanahoria 0,21; papa 0,20). Si acierta la que no se usa, la cifra recoge solo la cuarta parte del efecto. Hasta
  las 09:42 del 1 de enero la pantalla decía «si hay una caída, lo más probable es que sea de menos de 13 %», con una sola fuente. **Era prometer de más.** Ahora dice «puede haber una caída y no notarse».
* **El tomate no entra en la respuesta.** Llega de valles donde casi nunca cae lluvia dañina: lo más fue 0,2 % de su oferta. Para él no es «no se ve», es que no se puede medir.
* **El precio de antes.** Comparado con la semana anterior a la lluvia, en las cinco previas estaba 7 % más alto (−17 a 32): la base sobre la que se mide también se mueve.

### Otra vez, en años que nadie había mirado

La primera vez (2020 a 2025, con PISCO) las toneladas dieron −0,6 % (−12,2 a 10,9). Y dejaron una pista, vista después de abrir: la semana de la lluvia −12 y la siguiente +11, como si la carga llegara una semana tarde. Las dos cosas se preguntaron en **2013 a 2019**, con las toneladas de EMMSA:

| | Episodios | Cifra | Rango de 95 % | Al azar sale algo así | Se habría visto desde |
|---|---|---|---|---|---|
| ¿Llega menos? Con el promedio de las dos fuentes | 16 | −1,6 % | −16,5 a 13,3 | 77 de cada 100 | 12 % |
| ¿Llega tarde? La semana de la lluvia menos la siguiente, con PISCO | 18 | −3,8 puntos | −17,6 a 9,9 | 43 de cada 100 | 16 puntos (la pista daba 23) |

* **La pista no se repitió, y tampoco se puede descartar.** Estaba escrito que se enterraba solo si su rango dejaba fuera 12, la mitad de lo que dio. Llega a 17,6. Con los trece años juntos da −18 (−38 a 2), pero la mitad de eso es la pista misma. **No va a la pantalla.**
* **La campaña de 2016-17 va aparte,** porque ya se sabía que en marzo de 2017 casi no entró limón. Con ella, «llega menos» pasa de −2,2 a −6,6 % (−19,2 a 6,0): un solo año la triplica y sigue sin verse.
* **Fuera, las semanas de paro** que cerraron la Carretera Central: agosto de 2013, agosto de 2015 y del 8 de enero al 11 de febrero de 2018. En una llovió fuerte donde está el 73 % de la zanahoria mientras Huancayo estaba cerrado: el paro habría pasado por lluvia.
* **Hasta 2019 no se sabe de qué provincia venía cada carga.** Se usó lo usual de 2020 a 2025.
* **Qué lo resolvería:** la lluvia de las estaciones del SENAMHI en las provincias que mandan, día por día. Con más años de la misma lluvia no se arregla.

* **Con el satélite en una sola versión da lo mismo.** La NASA corrige su lluvia con pluviómetros solo hasta el 30 de setiembre de 2025; desde entonces la serie que se usó seguía con la versión rápida, que en la costa marca más. Con la rápida en toda la historia, los trece años dan **0,0 (−9,5 a 9,5)** en vez de −2,2 (−14,4 a 9,9), y 2013 a 2019, 3,8 (−9,3 a 16,9). Se miró después, para comprobar: la cifra que vale sigue siendo la escrita de antemano. Las dos fuentes se parecen poco también así (0,41 en vez de 0,37, de dos en dos semanas).

* **Una pista nueva, que no va a la pantalla.** Contando también las semanas solo lluviosas, y no las más raras de su fecha, esa semana llega menos (−6) y la siguiente más (+5). **No se sabe si es la misma carga, atrasada.** De 2020 a 2025, la semana siguiente la provincia donde llovió no muestra que reponga, pero con PISCO tampoco se puede descartar que reponga todo: +0,7 % (3,5) en la cuenta de Validación, y reponer sería +4,7. Que lo de más venga de las otras provincias solo lo da el satélite: con PISCO sale −0,2 % (4,1), y va de −2 a +12 según cómo se cuente lo usual. Entre paréntesis, cuánto se mueve la cifra con la lluvia de otros años. Se vio después de abrir. Se pregunta una sola vez, en mayo de 2027, con las lluvias de este verano: 2026 solo contestaría 28 de cada 100 veces, por 2 kilos de cada 100. La regla ya está escrita, en `revision/que-mueve-pregunta-una-semana-tarde.md`.

La regla está en `revision/que-mueve-pregunta-lluvia-larga.md`, en la carpeta del proyecto. Programa: `python -m enso.cadenas.efectos_lluvia_larga DATOS SALIDA.json`; con una sola versión, `revision/lluvia_larga_rapida.py`, ahí mismo.

## E1 · De la lluvia dañina a la papa que sale de cada provincia

Ocho provincias, de 2018 a 2025, 18 episodios. **−5,2 % de una semana normal** (80 %: −11,4 a 1,0; 95 %: −16,5 a 6,1); al azar sale algo así 19 de cada 100 veces: `no-se-ve`.

* **Qué descarta:** que la provincia mande más de 17 % menos en esas dos semanas.
* Antes de la lluvia sale 0,1, y con la lluvia de provincias que no mandan papa, 1,0 (−15,8 a 17,8): un rango así no permite decir que no pasa nada.
* **Con el satélite sale −22,7 (−44,4 a −1,0)**, con solo 11 semanas de lluvia dañina. Con otras cantidades de daño, −4,9 y −5,5. Quitando de a un episodio, año o lugar, entre −8,5 y −1,1.

### En todos los alimentos hay casos de sobra, pero el corte no baja lo que llega

Se volvió a mirar el 1 de enero de 2027 con 37 alimentos, no solo los cinco. Validación ya firmó que, cuando llega 10 % menos de una verdura, la semana siguiente su precio suele estar 3 % o más arriba. Un corte por lluvia o derrumbe sería la causa de afuera que lo
convertiría en `efecto`. **No sirve, y no se abrió ningún precio.**

| Qué se contó, de 2019 a 2025 | Episodios con 10 % o más de algún alimento detrás | Por cada 100 toneladas que venían por ahí, llegan | Fuerza (F); hace falta 10 |
|---|---|---|---|
| Cortes totales naturales, en 23 de las 25 verduras (haba y pimiento no traen origen) | 19 | +2 (±6) | 0,3 |
| Lo mismo, con papa, cebolla, limón, tomate, zanahoria y las frutas | 19 | +1 (±3) | 0,5 |
| Solo los de 3 días o más | 21 | +2 (±4) | 0,8 |
| Solo los de 7 días o más | 12 | +5 (±5) | 3,3 |
| Solo los de 30 días o más | 8 | +13 (±5) | 17,6, pero **al revés** |
| Por protesta, de 7 días o más | 7 | −11 (±13) | 6,1 |

* **Un corte que no quita comida no puede probar qué hace la falta de comida.** La mitad de las vías queda como antes en dos días o menos. Puede que el camión espere o dé la vuelta: los datos no lo dicen.
* **El de 30 días o más no es una causa:** nadie manda más porque se le cerró la vía. Son ocho casos, y lo más probable es que sea la temporada; no se averiguó.
* **Faltan los que más cargan.** La Panamericana y la Carretera Central son de concesión y casi no están en Provías antes de 2023.
* **Qué lo permitiría:** ocho cierres largos de una vía que carga, con el registro diario del MTC, que sí las trae y se guarda desde el 20 de diciembre de 2026. El de la Panamericana Sur es el primero, y se cuenta como caso ([regla](caso-panamericana-sur.md)).

Programas: `corte_natural_cuenta.py`, `corte_natural_llega.py` y `corte_natural_largos.py`, en `interrelacion/revision/`.

## E9 · Lluvia dañina en el camino, con el campo seco

36 salidas (un alimento desde una provincia), 439 semanas de una salida con lluvia dañina en alguna provincia del camino y nada en el campo, 17 episodios con toneladas. **−6,0 % de lo que suele mandar**
(80 %: −12,0 a 0,0; 95 %: −15,7 a 3,7); al azar sale algo así 18 de cada 100 veces: `no-se-ve`.

* **Qué descarta:** que ese origen mande más de 16 % menos en esas dos semanas.
* Con la lluvia en el camino de otros sale 0,5 (−7,0 a 8,0), un rango muy ancho para contar como prueba. En las semanas previas, −3,2 (−10,7 a 4,2). Quitando de a uno, entre −8,2 y −3,6. Con otras cantidades de daño, −7,0 y −2,6.
* Con el satélite sale −15,2 (−26,9 a −3,5). No es una confirmación: ver lo que sigue.

## Las dos lluvias no se parecen

La fuente principal es PISCO y se eligió antes de mirar. Con el satélite IMERG, E1 y E9 daban caídas fuertes (−22,7 y −15,2), y antes de creerlas se buscó por qué. **Todo esto se hizo después de ver esos resultados.**

| Semanas de lluvia dañina, 8 provincias de papa | PISCO | IMERG | En las dos |
|---|---|---|---|
| 1998 a 2004 | 64 | 170 | 35 |
| 2005 a 2011 | 71 | 39 | 11 |
| 2012 a 2017 | 74 | 39 | 14 |
| 2018 a 2025, la muestra | 94 | **26** | 11 |

El satélite ve cada vez menos lluvia ahí (14, 12 y 9 mm por semana en los tres tramos); PISCO no cambia. Un corte calculado con toda la historia le deja en la muestra solo las semanas más extremas. Dándole **tantas semanas dañinas
por provincia como a PISCO**, las más lluviosas suyas de esos mismos años:

| | PISCO | IMERG, con las mismas semanas | Solo donde las dos coinciden |
|---|---|---|---|
| E1, papa | −5,2 (−16,5 a 6,1) | −2,5 (−17,9 a 12,8) | −6,9 (−22,7 a 8,9) |
| E9, camino | −6,0 (−15,7 a 3,7) | **+2,7** (−7,8 a 13,2) | −7,4 (−25,0 a 10,3) |

* **La caída del satélite no se sostiene.** Salía de pocas semanas muy extremas, elegidas por una fuente que cambió con los años.
* Aun así, coinciden en 31 de 85 semanas de E1. Si ninguna ve bien la lluvia dañina, **ningún «no se ve» de aquí quiere decir «no hay»**. Los aparatos del SENAMHI en cada provincia serían una tercera fuente.

## Los cierres de vía por lluvia: por qué no se intentan

Datos contó, con el registro de Provías de 2018 a 2026, los cortes totales por lluvia, derrumbe o erosión en el camino usual a Lima de cada origen, separados por 4 semanas o más: **Arequipa 3, Huánuco 4,
Huamanga 2, Zarumilla 3, Sullana 1, Chiclayo 1, Huancayo y Tarma ninguno.** Para `efecto` hacen falta 8. La cebolla, la papa y el limón no pueden pasar de `asociacion` por esta vía, con ningún método: **no lo vuelva a intentar hasta que
haya más episodios.** Por departamento son muchos más (Huánuco 28, La Libertad 26), pero casi todos en caminos locales que no llevan carga a Lima.

* Solo llegan a 8 Moyobamba (16) y Pucallpa (14): plátano y arroz de la selva, que no están entre los cinco.
* En ese registro faltan las vías concesionadas antes de 2023, que son casi toda la Panamericana cerca de Lima y la Carretera Central. `fin` es cuando la vía quedó como antes, no cuando volvieron a pasar los camiones: no sirve de duración.
* Los cortes por protesta en esos mismos caminos sí alcanzan: Moyobamba 17, Arequipa 13, Zarumilla 12, Huánuco 11, Huamanga 8. Son los de E4.

## E4 · Cortes por protesta en el camino de cada origen

**Escrito antes de abrirlo** (1 de enero, 00:08 de Lima). Con mil repartos al azar de las protestas, 217 semanas de una salida con corte y toneladas y 20 episodios separados, una caída se vería 8 de cada 10 veces si fuera de **15 % o más**
de lo que suele mandar ese origen en esas dos semanas; para pasar también la corrección por ocho hipótesis, de 20 % o más. Un efecto más chico no se vería, y si sale `no-se-ve` solo descarta uno más grande.

**Qué salió, abierto a las 00:09.** 36 salidas, 20 episodios. **−12,1 % de lo que suele mandar ese origen** en la semana del corte y la siguiente (80 %: −26,3 a 2,0; 95 %: −35,0 a 10,7); con protestas de otras campañas sale algo así
22 de cada 100 veces: `no-se-ve`.

* **Qué descarta:** que, en promedio, un origen mande más de 35 % menos en esas dos semanas. Es mucho lo que queda sin descartar.
* Casi todo está en la semana del corte (−19,9; −45,2 a 5,4). En las previas sale −0,4 (−10,7 a 9,9), y con los cortes en el camino de otros, −2,3 (−13,5 a 9,0): rangos muy anchos para contar como prueba.
* **Se apoya en poco.** Sin 2022 queda en −4,8, y sin el tomate de Arequipa, en −2,7. Contando también los pasos restringidos, −7,6; sin comparar con los demás en la misma semana, −5,9.
* Es lo que le pasa a **ese** origen. A Lima llega de varios: la cifra no es lo que pierde la ciudad.

### Con bloqueos de dos días o más sí cae, y por qué no se publica como resultado

La segunda fuente, los bloqueos de la Defensoría, da **−29,2 %** (−45,0 a −13,3). **Todo lo que sigue se hizo después de verlo.**

| Bloqueos de dos días o más, 16 episodios, 147 semanas de una salida | Cifra (95 %) |
|---|---|
| Todo | −29,2 (−45,0 a −13,3) |
| Desde julio de 2019, contra bloqueos de otras campañas | −28,7; ninguno de 192 repartos da algo así |
| Quitando un año | entre −33,9 y −22,1 |
| **Sin el tomate de Arequipa** | **−10,9 (−33,2 a 11,3)** |
| Sin nada de Arequipa | −16,7 (−50,9 a 17,5) |
| De 2 o 3 días / de 4 días o más | −29,1 / −25,9 (−77,3 a 25,5) |

* No es azar, pero **es un solo lugar**: sin el tomate de Arequipa pierde más de la mitad. No pasa la prueba que se le pide a todos (que no dependa de uno), y se eligió mirando.
* No se sabe si uno más largo quita más: los de 4 días o más son muy pocos.
* **Lo que sí se puede decir:** es una pista para Arequipa, no una regla para el país. La pregunta nueva sería «bloqueos de dos días o más entre Arequipa y Lima», con semanas que nadie vio. En 2026 solo hay dos: no alcanza.

## E5, en las ciudades · De un corte por protesta a la comida de la ciudad que queda detrás

**Un corte de pocos días no se ve. Uno de semanas, sí, y mucho.** Validación repitió las dos cosas con su propio programa, y las frases van **siempre juntas**:

> «Cuando una protesta cierra la vía por pocos días, no se ve que suba la comida fresca en la ciudad que queda detrás.» (`no-se-ve`)
>
> «De octubre de 2022 a enero de 2023, con el sur bloqueado por semanas, el precio oficial de la comida fresca subió más de 30 % por encima de lo que subió en el norte y el centro en tres de diez ciudades: Puerto Maldonado, Puno y Abancay. En Cusco ese precio casi no se actualizó, pero lo que pagaron las familias sí subió más que en el norte y el centro. En las otras seis, el precio oficial quedó de −5 a +9 %. Juliaca dejó de informar.» (`cuenta`: un caso, no un promedio)

La primera versión de esta sección decía solo «si sube, es menos de 2 %». Quien la leyera así habría creído que los cortes no importan. Lo vio Validación.

### El corte corto: 0,9 % (−0,4 a 2,1)

**Desde el 1 de enero de 2027 a las 21:03 se publica sin siete ciudades que repiten su precio** ([por qué](#cuando-el-precio-oficial-no-se-mueve)). Lo que sigue en esta parte es la cuenta original, con las 26: 0,3 % (−0,6 a 1,3).

En las dos semanas que empiezan con el corte, contra las ciudades sin corte. Sin restar a las demás, 0,8 % (−0,2 a 1,8). Validación obtiene 0,2 % (−0,7 a 0,9).

* **Qué se mide:** papa, cebolla, limón, tomate, zanahoria, ajo, arveja verde, camote, choclo, plátano, yuca y zapallo, en el puesto de 26 ciudades, de 2019 a 2025. Fuera, lo que cada ciudad manda a Lima.
* **Qué corte cuenta:** paso cerrado por protesta en la ruta usual a Lima, **en otro departamento** y tras seis semanas sin ninguno. Así el precio de la ciudad no pudo causar la protesta. Son 89 comienzos en 23 episodios; la mitad dura dos días o menos.
* **Se habría visto desde 1,4 %.**

| La misma cuenta, de otra manera | Cuánto más sube |
|---|---|
| Con todos los cortes, también los del propio departamento | 0,2 % (−0,6 a 1,1) |
| Con los bloqueos de la Defensoría, de dos días o más | −0,1 % (−1,0 a 0,8) |
| Contra las vecinas a menos de 400 km con la vía abierta | 1,0 % (−0,3 a 2,4) |
| Contra las seis ciudades más cercanas | 0,5 % (−0,4 a 1,4) |
| Con cada episodio pesando igual | 0,0 % |
| Sin otra ruta, menos con otra ruta | 1,5 puntos (−0,0 a 3,0): tampoco se ve |
| Semana a semana, hasta la sexta después | Entre −0,7 y 0,5 %, siempre con el cero dentro |

* **Concuerda con lo de afuera.** En Colombia, con 1 200 derrumbes, el precio sube [0,5 a 0,9 %](https://doi.org/10.1016/j.foodpol.2026.103051) en el mercado que queda detrás.
* **La palabra «protesta» es menos segura antes de diciembre de 2022.** Hasta entonces Provías anotaba esos cierres como «por acción de terceros». Son 271 de 666 desde 2019. Del 72 % hay un bloqueo en la Defensoría, en el mismo departamento y a tres días o menos; de los que ya dicen «disturbio social», 88 %; en una fecha cualquiera, 16 %. Así que cerca de uno de cada cinco puede no ser una protesta, y eso también acerca la cifra a cero. El bloqueo del sur no depende de esto.
* **A Provías le faltan** las vías en concesión antes de 2023, y eso acerca la cifra a cero. La Defensoría no tiene ese hueco y da lo mismo.
* **2026 no se abre:** con 8 comienzos en 3 semanas solo contestaría si la cifra fuera de 9 % o más.

### Las dos crisis que la regla deja fuera

La regla buscaba una causa limpia, y las dos más grandes no lo son. **No es una excusa: son justo las que importan.**

| Crisis | Por qué queda fuera |
|---|---|
| Bloqueo del sur, diciembre de 2022 a febrero de 2023 | Pide seis semanas sin cortes, y uno corto de noviembre vino justo antes |
| Paro de transportistas, marzo y abril de 2022 | Pide ocho ciudades sin corte, y quedaron cinco |

**El bloqueo del sur.** De octubre de 2022 al 9 a 29 de enero de 2023, cada ciudad con cinco semanas de cortes o más, menos las del norte y el centro. **Van todas, también las que no subieron.** «Se publica» va contra seis ciudades, sin Chota ni Jaén, que repiten su precio. Las demás columnas son de la primera vuelta, contra ocho:

| Ciudad | Se publica | Enero de 2023, contra ocho | Alimentos que suben | Sin el que más subió | Los mismos meses, otros años |
|---|---|---|---|---|---|
| Puerto Maldonado | **+37 %** | **+35 %** | 10 de 12 | +26 % | −7 a −1 |
| Puno | **+35 %** | **+32 %** | 10 de 11 | +29 % | −3 a 3 |
| Abancay | **+32 %** | **+31 %** | 11 de 12 | +27 % | −15 a 9 |
| Pucallpa | +9 % | +8 % | 8 de 12 | +5 % | −7 a 6 |
| Moquegua | +6 % | +5 % | 7 de 10 | +1 % | −10 a 1 |
| Arequipa | +4 % | +2 % | 5 de 7 | −1 % | −11 a 7 |
| Cusco | **No sirve** | +1 % | 7 de 12 | −2 % | −7 a 2 |
| Tacna | −1 % | −3 % | 6 de 11 | −5 % | −11 a 13 |
| Ica | 0 % | −3 % | 2 de 7 | −6 % | −4 a 8 |
| Andahuaylas | −5 % | −6 % | 5 de 12 | −9 % | −26 a −5 |
| Juliaca | | **Dejó de informar** el 19 de diciembre, por más de tres meses | | | |

* **Tres de diez suben más de 30 %, seis quedan entre −5 y 9, y de Cusco el precio oficial no dice nada.** No se sabe qué separó a Puerto Maldonado, Puno y Abancay de las seis.
* **Puerto Maldonado llegó al doble** la semana del 30 de enero, y volvió a lo usual a fines de febrero.
* **Lo peor puede faltar:** en Juliaca nadie anotó precios.
* **Siete de las ocho con que se compara también tuvieron una semana de cortes.** Solo Cerro de Pasco no tuvo ninguno. Eso achica la cifra, no la agranda.
* **En Abancay, enero de 2025** dio +58 % con solo seis alimentos informados. No entra en la tabla, que pide siete, pero avisa que esa ciudad se mueve mucho.

**El paro de 2022 no se puede separar.** Del 28 de marzo al 10 de abril, contra las cuatro semanas de antes, la comida fresca subió 16 % en las ciudades con corte y 18 % en las cinco sin corte; en los otros años, entre 0 y 8 %. Subió en todo el país a la vez. El diésel venía subiendo hasta marzo y la urea siguió hasta mayo: tampoco se sabe cuánto es del paro.

### Cuando el precio oficial no se mueve

**Mirado el 1 de enero de 2027, después de conocer los resultados,** porque el hilo de Hogares encontró que, cuando el SIEA dice que un alimento subió 1 % en una sola ciudad, las familias de ahí pagan solo de 0,04 a 0,29 % más. Es cierto (aquí, de 0,10 a 0,13 con doce
alimentos, Enaho de 2022 a 2024). Pero en su cuenta el SIEA es la causa, y el ruido de una causa achica la respuesta. Aquí es el resultado: su ruido ensancha el rango, y ese rango ya salía de precios verdaderos. **Lo que faltaba contar es otra cosa:**

* **El SIEA sigue solo una parte.** Cuando lo que pagan las familias de una ciudad sube 1 %, el SIEA sube ahí **0,67 %** (0,41 a 0,93). Se mide con dos mitades de los hogares, de grupos de manzanas distintos, una como instrumento de la otra.
* **Siete ciudades repiten el precio de la semana anterior** entre 62 y 82 de cada 100 semanas: Huaraz, Chota, Jaén, **Cusco**, Juliaca, Moyobamba y Tumbes. Las otras diecinueve, entre 5 y 50. Ahí «no cambió» puede ser «nadie lo volvió a preguntar». Se detecta con
  `python -m enso.cadenas.precio_quieto DATOS`, solo en los frescos: la leche o los fideos repiten su precio en casi todo el país.

| Lo que se dijo | Con las 26 ciudades | Sin las siete | Desde cuánto se vería, en lo que pagan las familias | Qué queda |
|---|---|---|---|---|
| Corte corto | 0,3 % (−0,6 a 1,3) | **0,9 % (−0,4 a 2,1)**, 55 comienzos en 18 episodios | 2,7 %; en el peor caso, 4,3 | «No se ve» sigue siendo justo. No descarta una subida de hasta 3 % |
| Corte corto sin otra ruta | 1,5 puntos (−0,0 a 3,0) | 1,5 (−0,4 a 3,5) | 4,3 % | **No se sabe** |
| Bloqueo del sur: Puerto Maldonado, Puno y Abancay | 35, 32 y 31 % | Igual | Las familias pagaron 16 (0 a 53), 3 (−12 a 49) y 18 % más (12 a 25) | Vale **como precio oficial** |
| Bloqueo del sur: Cusco | 1 % | No sirve | Las familias pagaron **27 % más** (13 a 42) | **Lo dicho de Cusco estaba mal** |

Con la lista de ciudades hecha año por año, el corte corto da 0,8 % (−0,3 a 1,9).

**Cusco.** En enero de 2023 el SIEA trajo cinco días de precios, y hasta el 20 repitió los de diciembre (tomate, S/ 4,65). El 25 saltó a S/ 8,35. Las familias encuestadas, 26 en octubre y 30 en enero, pagaron más por los once alimentos que se pueden comparar, y en los cinco grupos de manzanas de
enero. Sin el tomate, 20 %. En otros 675 meses y ciudades sin el bloqueo, solo 1 de cada 100 pasa de 21 %. En contra: se miraron diez ciudades y esta fue la que resaltó, y son pocos hogares.

**Validación lo repitió con su propio programa** (45 variedades, 17 ciudades del norte y el centro): 18 % más (10 a 28), y 14 sin el tomate. Las dos cuentas dicen que subió; no dicen lo mismo de cuánto. Por eso la pantalla no da cifra de Cusco. También repitió el 0,67, que le da 0,63 (0,37 a 0,96),
y las ciudades quietas. Con el año de antes del bloqueo, la regla saca a Cusco (91 %) y a Juliaca (68 %) entre las once bloqueadas, sin mirar lo que pagaron las familias.

En las otras seis, lo que pagaron las familias se parece al SIEA: Pucallpa 11 y 8 %, Moquegua 7 y 5, Arequipa 5 y 2, Ica 2 y −3, Tacna −3 y −3. En Andahuaylas no hubo encuestas ese enero.

Lo que pagaron las familias sale de `python -m enso.cadenas.efectos_lo_pagado DATOS ENAHO SALIDA.json`: 28 % (14 a 42), con la misma cuenta un poco más ordenada que la de la tabla. Si una ciudad quieta no muestra ahí una subida, `efectos_bloqueos` se detiene, porque la frase ya no valdría.
Lo demás: `revision/ciudades/`, en la carpeta del proyecto. La Enaho de 2025 sigue cerrada.

Programa: `python -m enso.cadenas.efectos_ciudad DATOS SALIDA.json`. La regla del corte corto se publicó en el código (`6721f2cce`, 06:06 de Lima) antes de abrir el resultado. El caso del sur se miró después, porque Validación lo encontró: por eso es una `cuenta`.
