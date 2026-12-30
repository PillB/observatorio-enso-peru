# La historia de Chira y Piura desde noviembre (29 de diciembre de 2026)

**Qué se pidió.** Que los indicadores del PECHP digan también el mes, la semana y la temporada, y no solo el informe de hoy.

**Qué se hizo.** `ext_pechp_dias.py` pide los informes desde el 1 de noviembre y los recuerda. Los 9 caudales de las 07:00 y la entrada a Poechos llevan `serie`; los 9 máximos y las 12
lluvias, `periodos`. El volumen de Poechos no lleva historia: vale la última cifra.

**Decisiones**

| Decisión | Por qué | Lo que cuesta |
|---|---|---|
| 20 informes viejos por corrida, y se deja a la tercera falla | Son 59 pedidos a un servidor regional | La historia queda completa a la tercera corrida |
| Un periodo sin todos sus informes leídos no sale | Un máximo con un informe pendiente puede ser otro | Hasta la tercera corrida no hay temporada |
| Se piden primero los que menos fallaron | pillb1 halló que tres ilegibles seguidos tapaban para siempre a los más viejos: 19 de 59 después de 10 corridas | Ninguno |
| Tres corridas sin poder leer un informe, en dos días distintos, y cuenta como un día sin dato | Con un feriado sin informe desaparecían el mes y la temporada de todas las filas | La cifra sale como «al menos» hasta que el informe aparezca |
| Un máximo con casillas en blanco es un mínimo | Ñácara no se midió del 12 al 17 de noviembre | Ninguno |
| La lluvia siempre es un mínimo | Una casilla en blanco no dice si no llovió | «Al menos» también cuando la suma es exacta |
| 4200 m³/s en La Ardilla, «sin confirmar» | Ese día a las 04:00 el SENAMHI medía 1 864 y subía; nadie más publicó la cifra | La nota está escrita en el código y vale solo para ese día |

**Medido con los 59 informes reales** (1 de noviembre a 29 de diciembre): completo a la tercera corrida, con unos 20 segundos más en cada una; las 73 series
y totales coinciden con los valores sacados aparte. En la temporada, el mayor caudal en Sullana fue de 3150 m³/s y el de Ñácara, de 1389 al menos; en Sullana
llovieron al menos 488,6 mm. Suma 9,2 kB al documento y 53 kB a la memoria del robot.

**Pruebas.** Las de `test_tablero_pechp_dias.py`, con los informes reales del 23, 24, 28 y 29 de diciembre. Se cambiaron a mano 43 líneas del código y las
pruebas notaron todos los cambios. La pantalla dice el mayor caudal de cada estación con estas filas («4200 m³/s, 23–29 dic; sin confirmar»). **Falta:** la
pantalla todavía no usa las series ni la lluvia por periodo.
