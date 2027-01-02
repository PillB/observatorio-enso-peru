# Un caso: la Panamericana Sur cortada y la cebolla de Arequipa

Escrito el 31 de diciembre de 2026 (hora de Lima), con datos de abasto hasta el 30. **Las reglas de abajo están puestas antes de que existan los datos de enero.** No
se cambian: si algo hay que corregir, va al final, con su fecha y su razón.

Es **un** caso. Lo que salga se cuenta como una historia con fechas; no es un `efecto` ni una `asociacion`, y no da un número para otros cortes.

## Qué pasó hasta el 30 de diciembre

- **El camino.** La Panamericana Sur (PE-1S) está cortada entre Atico y Ocoña, en Arequipa. La prensa da el cierre desde el 23. Los reportes del MTC traen tránsito
  interrumpido ahí desde el 25, y en el del 31 por la mañana hay cuatro puntos sin paso. El desvío que da el MTC va por Nazca, Abancay, Urcos y Patahuasi: cerca de 1,8 veces las horas.
- **Lo que entró.** Arequipa (la provincia) manda la mayor parte de la cebolla de Lima. Del 23 al 30 entraron **1 761 t** de ahí. En los mismos días de la semana de otros seis años, entre
  2 360 y 3 627 t (el del medio, 2 838). Faltan unas 1 100 t: menos de lo que entra en tres días corrientes.
- **Los otros orígenes, con el camino abierto, no bajaron.** Del 23 al 30 mandaron 915 t. Ica mandó 413, más que en cualquiera de esos años (el mayor, 248).
- **Otros productos del mismo origen también faltaron:** ajo 163 t (otros años, 288 o más) y zapallo 166 (377 o más). **La papa no:** 1 193 t, más que en cualquier otro año. Parte del
  camión pasa o ya estaba en Lima, y eso va contra la explicación simple.
- **Antes del corte había entrado de más:** 12 652 t del 2 al 22 de diciembre, contra un máximo de 11 007 en otros años. El 21, solo ese día, 1 824.
- **El precio no muestra escasez.** La cebolla ya estaba cara: S/ 3,40 por kilo al por mayor antes del corte, contra S/ 0,72 a 1,32 en otros años. Con el corte **bajó** a S/ 2,69 (24 al 28) y
  volvió a S/ 3,14 el 30.

## Con qué se compara

Los mismos 19 días de 2019, 2020, 2021, 2023, 2024 y 2025, empezando el miércoles más cercano al 23 de diciembre, porque la cebolla entra los lunes y los jueves. **2022 queda fuera:**
hubo bloqueos en Arequipa o Ica en unos 20 de los 40 días que se miran, y su Navidad fue la cebolla de un paro que se levantaba.

## Las reglas, del 23 de diciembre al 10 de enero

| Lectura del camino | Qué tiene que pasar |
|---|---|
| **Llegó tarde** | Del 31 de diciembre al 10 de enero entran **5 143 t o más**. Con las 1 761 de antes se llega a 6 904, el año que menos recibió. |
| **Dejó de llegar** | Entran de 4 544 a 5 142 t: lo de siempre volvió, lo que faltó no. |
| **Siguió sin llegar** | Entran menos de 4 544 t, menos que en los seis años. |

La segunda lectura es para Lima, no para el camino: si del 2 de diciembre al 10 de enero entran 16 654 t o más (ya van 14 413), **en Lima no faltó**, porque había entrado antes. Las dos
pueden ser ciertas a la vez: el camino quitó cebolla y Lima casi no lo notó.

Día por día, lo acumulado desde Arequipa (t). Para ir camino de «llegó tarde» hay que alcanzar la primera columna; por debajo de la última, sigue sin llegar.

| Hasta el | Desde el 23: el año que menos | Desde el 23: el del medio | Desde el 31: el año que menos |
|---|---|---|---|
| jue. 31 dic. | 2 736 | 3 332 | 185 |
| vie. 1 ene. | 2 943 | 3 446 | 392 |
| sáb. 2 | 3 135 | 3 530 | 584 |
| dom. 3 | 3 523 | 4 084 | 830 |
| lun. 4 | 4 036 | 5 365 | 1 676 |
| mar. 5 | 4 538 | 5 528 | 1 958 |
| mié. 6 | 4 630 | 5 714 | 2 105 |
| jue. 7 | 5 658 | 7 078 | 3 298 |
| vie. 8 | 5 872 | 7 288 | 3 512 |
| sáb. 9 | 5 922 | 7 486 | 3 562 |
| dom. 10 | **6 904** | 8 002 | **4 544** |

La palabra se pone una sola vez, con el dato del 10 de enero. Antes de eso la tabla solo dice por dónde va.

## Cuánto se puede equivocar

Con los seis años como prueba: si desde el 31 entrara lo de siempre sin recuperar nada, la regla diría «llegó tarde» en uno de los seis (2024, con 6 299 t). Si se recuperaran las 1 100 t, lo
diría en los seis. Son solo seis años, y las de fin de año cambian mucho de uno a otro.

## Por qué no es un efecto

1. Es un corte. Con uno no se separa el camino de lo demás que pasó esa semana.
2. Había entrado de más justo antes. Parte de lo que falta puede ser cebolla que se adelantó a la Navidad, con o sin corte.
3. La misma lluvia pudo parar la cosecha y cortar el camino. Aquí no se separan.
4. La cebolla de 2026 es más cara que la de otros años. Con más precio se manda más, y eso empuja hacia «llegó tarde».

## Cómo se repite

Desde `python/`: `python -m tools.cadenas_caso_sur CARPETA`, con la carpeta que trae `siea-origen.csv.gz`. Mientras no estén los días hasta el 10 de enero, contesta que no hay respuesta todavía.
