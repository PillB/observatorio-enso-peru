# Qué alimentos van a costar más en el puesto esta semana

**Pasó su examen el 1 de enero de 2027** y sale desde el lunes 4 ([cómo le fue](#el-examen)). Todo lo demás se escribió antes de abrirlo (`ef6d371da`). El código es `python/enso/cadenas/pronostico_alza.py`.

## Qué responde

Cada lunes, de papa, cebolla, limón, tomate y zanahoria: **cuántas de cada 100 veces costará 5 % o más que el último precio conocido, en la semana que empieza ese lunes**, y al lado cuántas suele pasar. Solo en el puesto y solo a una
semana. En el mayorista no se puede: a una semana falla lo mismo que decir lo usual (`pronostico-consumo.md`).

No hay un modelo nuevo. Sale de los rangos de `junta+corrige`, los mismos que ya se sellan y se publican, con la cuenta que ya los acompaña (`pronostico_publica.pasa`).

## A quién se nombra

* **Lo usual** es la parte de los lunes anteriores, desde julio de 2021, en que ese alimento subió 5 % o más. Cuentan solo los que ese lunes ya se sabían: la semana recién terminada viene a medias y entra al lunes siguiente.
* **Se nombra** al que tiene 10 puntos más que lo usual. Los demás no salen.
* **No se nombra** al que está frenado (se movió en el último mes más de 1,6 veces la mitad de su rango): ese día no lleva pronóstico, y tampoco esto.
* Si no hay ninguno: «Esta semana ningún alimento tiene más probabilidad de subir que lo usual».

La frase: **«El limón tiene 40 de 100 probabilidades de costar 5 % más que el miércoles, en la semana del 4 al 10 de enero. En una semana cualquiera, 17»**. Son cifras de ejemplo.

## Qué se pide en el examen

Los 150 lunes del 22 de enero de 2024 al 30 de noviembre de 2026, **una sola vez y por quien valida**:

    python -m enso.cadenas.pronostico_alza CARPETA examen

Pasa si cumple las cuatro; si falta una, no hay lista en la página:

1. Falla (Brier) al menos 5 % menos que decir siempre lo usual, y el intervalo de 95 % no toca el cero.
2. Los nombrados suben al menos 1,5 veces lo usual, y el intervalo queda por encima de una vez. Se sortean tramos de ocho semanas seguidas, con los cinco alimentos juntos.
3. En cada tramo de diez (dijo 0 a 10, 10 a 20, 20 a 30, 30 a 40, 40 o más) con 40 casos o más, lo que se dijo y lo que pasó no se apartan más de 10 puntos.
4. En 2026 solo, no falla más que lo usual. Aparte se informa cada año.

**Esas semanas no son del todo nuevas.** Los rangos de `junta+corrige` ya se examinaron en ellas una vez (fila 19 de los veredictos) y pasaron. Nadie miró ahí esta pregunta ni esta lista, y los 10 puntos, el 5 % y los límites de arriba
salieron de 2022 y 2023. Las primeras semanas intactas son las que empiezan el 4 de enero de 2027: cada lunes sellado la sigue midiendo.

## Cada lunes, sola

Va dentro del pronóstico del puesto que ya se sella (`alza`, en [contrato.md](contrato.md)), así que se renueva, caduca y se calla con él. Además se apaga sola: cada lunes se vuelve a mirar cómo le fue en los últimos 104 que ya se saben,
con lo que se conocía en cada uno, y sale solo si falló al menos 3 % menos que lo usual y los nombrados subieron 1,25 veces o más. Si no alcanza, el sello dice por qué y los pronósticos salen igual.

Se probó con 1.000 historias de 104 semanas armadas con tramos de 2022 y 2023. La de verdad queda prendida en 99 de 100. Una que reparte al azar lo que dijo, en 15. Si fuera siempre como 2022, en 54: un año así la apagaría la mitad de las veces.

La firma de quien valida está en `pronostico_alza_firma.json` (`firma`, y en `acierto`, `lunes`, `casos`, `paso` y `usual`). Sin ese archivo no sale en ninguna parte.

## El examen

Lo corrió la validación una sola vez, con su propio programa y con este, en los 150 lunes de enero de 2024 a noviembre de 2026. Las dos cuentas pasan las cuatro condiciones:

| | La suya | Esta | Se pedía |
|---|---|---|---|
| Falla menos que lo usual | 7,5 % [3,4 a 12,0] | 7,3 % [3,4 a 11,9] | 5 % o más, sin el cero |
| Nombrados: 62, en 48 lunes | se dijo 35 de 100, pasó **31**, lo usual **16** | | |
| Veces lo usual | 1,9 [1,2 a 2,6] | | 1,5 o más, y el intervalo sobre 1 |
| 2026 solo | 8,9 % | | No menos de cero |

* **Lo que más convence:** de los nombrados, solo 6 de cada 100 bajaron 5 % o más. Nombrar a los que ya subieron en el mes da 150 nombres, y suben 21 y bajan 17.
* **Dos de cada tres nombrados no suben 5 %.** Va siempre con lo usual al lado.
* **Arriba de 40 exagera:** dijo 46 y pasó 31, en 13 casos. La página dice «unas 40 de cada 100» como mucho.
* **2024 solo no agrega nada claro:** 3,9 % [−3,9 a 10,6]. Como se temía, un año tranquilo vale poco.
* Se apaga con la firma del precio en el puesto.

## Cómo salió en los años de elegir

104 lunes de 2022 y 2023, 495 casos. Subió 19 de cada 100.

| | Falla menos que lo usual | Nombrados | Se dijo | Pasó | Lo usual | Veces |
|---|---|---|---|---|---|---|
| Los dos años | **10,2 %** [5,1 a 16,1] | 69, en 55 lunes | 34 | 44 | 17 | **2,5** [1,6 a 3,4] |
| 2022 | 3,5 % [−0,2 a 6,6] | 24 | 30 | 25 | 16 | 1,5 [0,0 a 3,3] |
| 2023 | 17,7 % [10,4 a 23,7] | 45 | 36 | 53 | 18 | 3,0 [2,2 a 3,6] |

| Dijo | Casos | En promedio | Pasó |
|---|---|---|---|
| 0 a 10 | 83 | 7,5 | 9,6 |
| 10 a 20 | 200 | 14,0 | 13,0 |
| 20 a 30 | 151 | 23,8 | 25,2 |
| 30 a 40 | 45 | 34,2 | 26,7 |
| 40 o más | 16 | 45,4 | 75,0 |

**2022 fue un año tranquilo para estos precios y ahí la lista vale poco**: casi toda la ganancia es de 2023. Si 2024 a 2026 se parece a 2022, no pasa, y está bien que no pase.

## Lo que se cede

* **Más de la mitad de los nombrados no sube 5 %.** Es una probabilidad, no un aviso: por eso va siempre con lo usual al lado, y nunca como «va a subir».
* **Cinco alimentos.** Los demás del puesto no tienen un pronóstico aprobado.
* **Se pierde a los frenados,** que son justo los que más se movieron. Ese día no hay con qué decir cuánto.
* **Los 10 puntos se escogieron mirando 2022 y 2023** entre tres (10, 15 y 1,5 veces). Con 15 salía la mitad de nombres y acertaba poco más (46 de cada 100).
