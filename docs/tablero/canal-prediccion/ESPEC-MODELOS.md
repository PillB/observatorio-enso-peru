# Especificación de los modelos

Dos familias, con varas distintas. Las cifras son de [pronostico.md](https://github.com/PillB/observatorio-enso-peru/blob/claude/project-thread-mu53k5/docs/tablero/cadenas/pronostico.md), [pronostico-consumo.md](https://github.com/PillB/observatorio-enso-peru/blob/claude/project-thread-mu53k5/docs/tablero/cadenas/pronostico-consumo.md), [pronostico-canasta.md](https://github.com/PillB/observatorio-enso-peru/blob/claude/project-thread-mu53k5/docs/tablero/cadenas/pronostico-canasta.md) y [validacion.md](https://github.com/PillB/observatorio-enso-peru/blob/claude/project-thread-mu53k5/docs/tablero/cadenas/validacion.md); si no coinciden, mandan ellos.

## Pronosticar (ŷ)

**Qué se pronostica:** papa, limón, cebolla, zanahoria y tomate en Lima, de una a cuatro semanas; y lo que cuesta comer lo básico en cada departamento, cuatro semanas contra las cuatro anteriores.

**Qué se sabe:** un lunes, solo filas con `publicado` antes de ese lunes. En los pronósticos, la lluvia del satélite es la versión rápida, la única que existe un lunes de verdad.

| Regla | Qué pide |
|---|---|
| Elegir | Lunes de 2022 y 2023. Todos los intentos se anotan |
| Examen | Lunes del 22 de enero de 2024 en adelante, **una sola vez**, por Validación, con tres finalistas como máximo |
| Ganar | 5 % menos de pérdida que la mejor regla simple, con un rango de 95 % sin el cero, y ninguna regla simple con menos |
| Rango | El de 80 % contiene entre 75 y 85 de cada 100; por alimento, entre 70 y 90; en crisis, 65 o más |
| Si nadie gana | Se publica la regla simple, con su margen de verdad |
| Modelos ya entrenados | Solo si no vieron series públicas de esos años, con su archivo y su huella |
| Callar | Después de un salto de más de 2 movimientos semanales usuales, o si la mitad de las ciudades repite su precio oficial |
| Sello | Cada lunes, antes de que exista un precio de la semana. No se reescribe |
| Cambiar de modelo | 26 semanas selladas o más; si empatan, se queda el que está |

**Qué publica hoy cada pregunta**

| Pregunta | Modelo | Examen, 150 lunes de 2024 a 2026 |
|---|---|---|
| Precio en el puesto | Promedio de tres modelos que miran también al mayorista (`junta+corrige`) | 8,0 % menos error (5,6 a 10,9); acierta 80 de cada 100 |
| Lo básico en 19 departamentos | Árboles (`arboles+propio`) | 9,9 % menos (5,8 a 13,5) |
| «Costará 5 % más esta semana» en el puesto | El mismo del puesto | Los que nombra subieron 31 de cada 100 veces; lo usual es 16 |
| Precio mayorista | Regla simple: el último día | Chronos-2-Synth quedó a un paso: 5,0 % (2,0 a 8,0), y se pedía 5 |
| Toneladas | Todavía no se publica | Chronos-2-Synth **pasa**: 10,4 % (5,4 a 15,3). Desde julio no se ve que gane. Se sellará los lunes al lado cuando entre la entrega del domingo 3 |

**Los 150 lunes de esas cuatro preguntas ya se usaron.** Nadie prueba otra variante sobre ellos. Lo nuevo se elige con 2022 y 2023 y se examina con semanas selladas desde el 4 de enero de 2027.

**Qué ayuda a pronosticar:** el mayorista ayuda un poco al puesto (3,6 %) y a lo básico (4,4 %). La lluvia, las vías cortadas, el diésel y El Niño a seis o nueve meses no muestran ganancia. Eso no dice que no hagan daño.

## Medir (β)

| Vínculo | Qué se sabe |
|---|---|
| Del mayorista al puesto | Cuando baja, la baja llega: efecto probado. Cuando sube, no se distingue |
| Vía cerrada y precio en Lima | No se ve. Con 17 cierres por protesta: 2,6 % (−1,1 a 6,7). Una subida de menos de 5 % no se vería |
| Vía cerrada y diésel, en el costo del viaje | Cuenta: de Arequipa, +63 % y +45 %, y +137 % las dos juntas |
| Llega menos esta semana, precio la siguiente | Van juntos, en promedio de otras 25 verduras |
| Calor de noche y cosecha de papa por hectárea | Estudio: de 4 a 13 % menos por cada grado. Con 2023 escondido acertó la hectárea; los kilos y los meses, no |
| Lluvia y papa sembrada | Van juntos en la cifra oficial. No sirve para pronosticar una campaña |
| El Niño y la economía del país | No se ve con los datos de cada mes, y casi no se vería |

## Un modelo que no alcanzó: cómo se sigue

La persona a cargo lo pidió para todos los modelos y de todas las clases: no darse por vencido. Se sigue así, para que insistir no acabe en una cifra que salió por suerte:

1. **Cada rol tiene su lista de lo que no alcanza**, en su archivo de `agentes/`: qué falta (en puntos de error, en ancho o en lo que no se puede ver), por qué se cree, qué se prueba ahora y qué se probará después.
2. **Cada intento dice antes qué cambia y qué espera ganar.** Se eligen con 2022 y 2023, o con alimentos y lugares que no se usaron. Todos se anotan, también los que pierden.
3. **Una semana de examen ya abierta no vuelve a servir de prueba.** Validación fija la prueba nueva de cada uno: semanas selladas desde el 4 de enero de 2027, otros alimentos, otros lugares u otros años. Dice también cuántas semanas hacen falta para ver una mejora de ese tamaño.
4. **«No se ve» se queda como está** mientras no haya datos nuevos o un método que vea más. Repetir la misma prueba hasta que salga no es insistir: es elegir el azar. Lo que sí se hace es buscar más episodios, más lugares o una medida más precisa, y decir qué tamaño se vería.
5. **Mientras tanto publica el que ya ganó su lugar**, o la regla simple con su margen.

**Todos los alimentos.** El mayorista de Lima trae unos 60. Se agregan por grupos: primero, los que más pesan en lo que se come; cada uno necesita su historia, su regla simple, su rango que acierte y su firma. El que no gana lleva la regla simple, y el que se repite o no tiene historia, calla. El plan y su orden son de Modelos (`agentes/modelos.md`).

**La canasta básica.** Lo básico por departamento sale desde el lunes 4 en los departamentos que pasaron. Falta cubrir los que callan y decir cuánto pone cada alimento.

## Lo que se está probando

Unir los modelos en un sistema: [PRUEBAS.md](PRUEBAS.md). Lo que se busca es que la pantalla pueda decir cómo se mueven juntos lo que llega, el mayorista y el puesto, sin decir que uno trae al otro.
