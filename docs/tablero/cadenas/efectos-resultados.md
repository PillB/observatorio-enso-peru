# Efectos entre indicadores: qué salió y qué se apartó del diseño

El diseño ([efectos.md](efectos.md)) se congeló en la versión 11, el 31 de diciembre de 2026, antes de estimar nada. Aquí va cada resultado y, con su hora de Lima y su motivo, cada cosa que se hizo distinto.

## Lo que se apartó del diseño

| # | Cuándo | Qué había visto | Qué cambió | Por qué |
|---|---|---|---|---|
| D1 | 31 dic, 19:10 | Ningún resultado | **E7 descuenta también lo que el precio mayorista hace en las semanas siguientes.** El diseño decía que no. La cifra principal es lo acumulado a las 3 semanas de una sola alza o baja; «suben igual que bajan» se prueba a 1, 3 y 6 semanas | Lo vio Métodos, con precios inventados. Un precio que sube de golpe y baja despacio inventa una diferencia entre alzas y bajas aunque la tienda traslade todo por igual. Lo repetí con mi programa: a las 3 semanas daba 0,55 en alzas y 1,06 en bajas donde la verdad era 1 y 1. Descontando lo que sigue da 0,99 y 1,04 |
| D2 | 31 dic, 19:10 | Cuántos días hay de cada variedad y cuánto varía el precio mayorista en una semana | E7 usa promedios por semana, como todo lo demás. Los lunes, miércoles y viernes quedan para medir la demora en días. Parejas de la misma variedad: papa yungay, cebolla roja, limón sutil en bolsa, tomate y zanahoria. Cada alimento pesa según lo poco que suele moverse, para que el limón no decida solo | El diseño no lo decía |
| D3 | 31 dic, 19:10 | Lo mismo | Un episodio de E7 es un cambio de 10 % o más en una semana, separado del siguiente por 4 semanas o más sin otro | Una causa que se mueve todos los días no tiene episodios si no se fija un tamaño |

## El efecto más chico que se podría ver en E7

Con las campañas de cada alimento en otro orden, 1 000 repartos, sin mirar el verdadero. Por cada S/ 1 que cambia el mayorista, lo acumulado a las 3 semanas: **S/ 0,56 en alzas y S/ 0,47 en bajas** (0,43 y 0,54 al revés). Lo esperado es de 0,7 a 1,1:
se puede ver. Es algo pesimista: con solo seis campañas enteras, el efecto verdadero se cuela en los repartos y ensancha su margen.
