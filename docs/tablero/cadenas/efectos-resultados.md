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
| **Alzas** | 1,06 | 0,83 a 1,29 | 0,72 a 1,40 | 0,80 | −0,18; dos semanas sobresalen: **no pasa** | `asociacion` |
| **Bajas** | 1,13 | 0,79 a 1,48 | 0,59 a 1,67 | 0,59 | −0,16; ninguna sobresale | `asociacion`; candidata a `efecto` si pasa 2026 y Validación la firma |

* **No se ve que suba más de lo que baja.** La diferencia a 3 semanas es −0,07 (−0,66 a 0,52). Descarta que de un alza pase S/ 0,52 más que de una baja, o más; no descarta diferencias menores. A 1 y 6 semanas tampoco se ve.
* **Tarda poco.** Más de 80 % pasa dentro de la semana siguiente. Contado por visitas de lunes, miércoles y viernes, la mitad se ve el mismo día.
* **Por qué las alzas no llegan a `efecto`.** En las seis semanas antes de un alza del mayorista, el consumidor ya venía subiendo, cerca de S/ 0,20 por cada S/ 1. No es un defecto de la cuenta: con el precio mayorista verdadero y una tienda inventada que no se adelanta, sale cero. Algo mueve a los dos, o el consumidor se entera antes.
* **Lo que no debe moverse no se mueve:** fideos, azúcar, lenteja, aceite y arroz, +0,03 y −0,05. **En el Callao** sale 0,74 y 1,00, dentro del rango.
* **Una tienda que pasa más de S/ 1** no es un error: cobra también lo que se malogra. En el limón, 1,30 en alzas y 1,68 en bajas.

| Alimento | Alzas | Bajas |
|---|---|---|
| Papa | 0,94 (0,63 a 1,24) | 0,84 (0,60 a 1,08) |
| Cebolla | 0,91 (0,53 a 1,29), no pasa la prueba de antes | 0,64 (0,32 a 0,96) |
| Limón | 1,30 (1,05 a 1,56), no pasa la prueba de antes | 1,68 (1,40 a 1,97), no pasa la prueba de antes |
| Tomate | 1,16 (0,86 a 1,46) | 1,08 (0,82 a 1,34) |
| Zanahoria | 1,17 (0,63 a 1,71) | 1,46 (0,61 a 2,31), no pasa la prueba de antes |
