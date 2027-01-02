# En qué departamentos subiría más lo básico en las próximas cuatro semanas

**Estado, 1 de enero de 2027: `arboles+propio` pasó su examen.** En 150 lunes de 2024 a 2026 falló 9,9 % menos que la regla simple que se podría publicar, y su rango de 80 % contuvo 79,5. Da el cambio con su rango. **Una alerta de
«pasará de 10 %» no se puede dar:** ningún modelo acertó más que decir siempre la frecuencia de antes. La receta se escribió antes de la primera nota, con solo las semanas de 2019 a 2021.

## La pregunta

Cada lunes, por departamento: cuánto costarán los alimentos básicos en las cuatro semanas que siguen contra las cuatro que terminaron, con su rango, y qué tan probable es que pase de 5 y de 10 %. Son los
cortes de [Alimentos](../alimentos.md): en vigilancia desde 5 %, crítico desde 10 %.

* **Lo básico y sus kilos** son los de esa pantalla: lo que come al menos la mitad de los hogares del departamento, con los kilos de la Enaho 2025 (`canasta-kilos.csv`). Los kilos no cambian.
* **El precio** es el del puesto (SIEA), por semana. Con varias ciudades, la del medio **entre las que tienen precio de los dos lados**, alimento por alimento. Entra un alimento si tuvo precio en dos de las cuatro semanas de cada lado, y el departamento si entran 4 de cada 5 básicos.
* **Dieciocho departamentos y el Callao.** Amazonas, Áncash, Cusco, Puno, San Martín y Tumbes no están: la pantalla no tiene su precio de diciembre de 2026 y su archivo no trae sus kilos.

**No es el cambio de un mes del calendario,** que es lo que dice Alimentos. Es de cuatro semanas contra cuatro, para poder decirlo cualquier lunes.

## Lo que se vio de 2019 a 2021

2506 casos. El costo pasó de 5 % en 5,8 de cada 100, y **de 10 % en 4 casos en tres años**. Por eso la probabilidad de 10 % no se puede comprobar: sale, pero se dice con qué se cuenta. Lo que sí se puede
comprobar es el cambio, su rango y la probabilidad de 5 %.

## Los candidatos

| Nombre | Qué dice |
|---|---|
| `nada` | Las cuatro semanas que siguen costarán lo mismo que las cuatro que terminaron |
| `ultimo` | Cada precio se queda donde está hoy. Si la papa subió en la última semana, eso ya es un alza contra el mes |
| `lineal` | Regresión con penalidad, una para todos los departamentos |
| `arboles` | Árboles con gradiente, con los ajustes de [pronostico.md](pronostico.md) |
| `junta` | La media de `ultimo`, `lineal` y `arboles` |

`lineal` y `arboles` miran, de cada departamento: cuánto está hoy sobre su mes, cuánto cambió ese mes contra el anterior y a qué distancia está de su año; lo que suele pasar en esas semanas; y lo mismo
de hoy en la media de los demás departamentos. Van dos veces, **con y sin el precio mayorista de Lima** de cada básico (`-sin-mayorista`).

* Todo se divide entre lo que ese departamento suele moverse. El rango sale de los errores anteriores de todos juntos y se corrige cada lunes, como en los demás (`+corrige`).
* Lunes de 2022 y 2023 para elegir; del 22 de enero de 2024 en adelante, el examen, que corre la validación.

## Qué cuenta como ganar

Lo mismo que en el [precio del puesto](pronostico-consumo.md): 5 % menos pérdida que el mejor simple, con un intervalo de 95 % que deja fuera el cero; el rango de 80 % contiene de 75 a 85 con todos juntos y de 70 a
90 en cada departamento, y los de 50 y 90 cumplen. Si nadie gana, va la regla simple. Además, **la probabilidad de pasar de 5 %** tiene que fallar menos (Brier) que decir siempre la frecuencia de antes.

## Qué espero, escrito antes

* `ultimo` le gana a `nada` por 5 a 15 %: el impulso de la última semana ya dice algo (en 2019 a 2021, de cada punto quedó 0,6).
* `lineal` y `junta`, de 2 a 8 % mejor que `ultimo`, porque aprenden cuánto de ese impulso se queda. `arboles`, igual o peor.
* El mayorista de Lima ayuda poco: la mayor parte pasa la misma semana.
* En la crisis de 2022 y 2023 (bloqueos, lluvias) el rango quedará corto en algunas semanas.

## Primera ronda: 104 lunes de 2022 y 2023, 1918 casos

Estas cifras son de antes de la corrección de las ciudades, que está más abajo. Con ellas se decidió la segunda ronda.

Pérdida contra `ultimo`, que es la mejor regla simple, con su intervalo de 95 %. Lo que contuvo el rango de 80 % se da con todos juntos y en el peor departamento.

| | Menos pérdida | Contuvo 80 % | Peor departamento |
|---|---|---|---|
| `arboles` | **6,9 %** [2,4 a 12,1] | 76,3 | Piura, 63,5 |
| `junta` | **6,4 %** [3,5 a 9,7] | 76,6 | Piura, 67,3 |
| `junta-sin-mayorista` | 3,4 % [0,1 a 6,5] | 76,1 | Cajamarca, 66,3 |
| `arboles-sin-mayorista` | 1,9 % [−3,1 a 7,1] | 75,1 | Piura, 66,3 |
| `lineal` | 1,5 % [−5,5 a 8,2] | 75,6 | Cajamarca, 65,4 |
| `ultimo` | la regla | 77,2 | Cajamarca, 67,3 |
| `lineal-sin-mayorista` | −1,6 % [−9,0 a 5,0] | 75,4 | Cajamarca, 65,4 |
| `nada` | −6,1 % [−12,3 a −0,3] | 77,5 | Callao, 71,1 |

* **Por la regla escrita, no gana nadie.** `arboles` y `junta` aciertan más, pero en algún departamento su rango contiene menos de 70 de cada 100. `ultimo` tampoco cumple; solo `nada`.
* **El mayorista de Lima sí ayuda,** y se esperaba que casi no: con él, `arboles` y `junta` fallan menos que sin él.
* **La probabilidad de pasar de 5 % no sirve todavía.** Pasó en 233 casos de 1918, 12 de cada 100, contra 6 en 2019 a 2021. Contra decir siempre la frecuencia conocida, `junta` mejora 1,6 %
  [−16,4 a 11,5]: no se distingue de cero. La de 10 % (40 casos) sale peor que la frecuencia.

## Segunda ronda, escrita antes de correrla

Dos cambios, y nada más. Los modelos y lo que miran quedan igual.

1. **Un ancho por departamento** (`+propio`), como en las toneladas. El ancho común deja corto a Piura, que se mueve distinto, y largo a otros. Van los dos, `+corrige` y `+propio`.
2. **La probabilidad no se detiene en 5 %.** Más allá del último cuantil seguía diciendo 5 %, aunque el corte quedara lejísimos. Ahora se apaga a la mitad cada vez que avanza lo que hay entre los
   dos últimos cuantiles.

**Qué espero.** El peor departamento sube a 72 o más. La pérdida casi no cambia, o empeora hasta 1 %, porque cada ancho aprende de pocos casos. La probabilidad de 10 % mejora y queda cerca de la frecuencia; la de
5 % casi no cambia, y lo más probable es que siga sin ganar.

**Lo que puede salir mal por azar.** Las ventanas de cuatro semanas se pisan: 104 lunes valen por unos 26. Un rango perfecto de 80 %, medido así, se mueve unos 8 puntos en cada departamento, y con 19
departamentos es casi seguro que alguno caiga fuera de 70 a 90. La regla no se cambia después de ver la nota: se avisa a la validación, que decide.

## La corrección de las ciudades

Después de la segunda ronda, la validación encontró que la ciudad del medio se tomaba aunque una tuviera precio de un solo lado. Si una ciudad cara dejaba de informar, parecía que la comida había bajado. En Apurímac la cifra difería
en 1,9 puntos en promedio de la que compara las mismas ciudades, y en 7,9 en el peor caso; en Cajamarca, 1,1 y 4,9. Ahora una ciudad sin precio en uno de los dos tramos no entra, como en la pantalla Alimentos
(`test_una_ciudad_que_entra_o_sale_no_cambia_el_costo`). Se volvieron a correr 2022 y 2023 con las mismas 16 configuraciones y nada más cambió. Todas las cifras que siguen son las corregidas.

## Lo que salió de la segunda ronda

Con un ancho por departamento, `+propio`. La primera columna es contra `ultimo+corrige`, la regla simple de menos pérdida, que no cumple los rangos. La segunda, contra `ultimo+propio`, la de menos pérdida
entre las que sí cumplen: es la que iría a la pantalla si no hubiera modelo.

| | Contra la de menos pérdida | Contra la que se podría publicar | Contuvo 50 / 80 / 90 | Peor departamento, 80 % |
|---|---|---|---|---|
| `arboles+propio` | 3,7 % [−1,4 a 9,5] | **6,5 %** [2,2 a 11,4] | 51,9 / 76,6 / 85,8 | Piura, 71,2 |
| `junta+propio` | 3,8 % [0,3 a 7,4] | **6,5 %** [4,0 a 9,3] | 49,6 / 77,0 / 85,6 | Junín, 70,6 |
| `ultimo+propio` | −3,0 % [−5,0 a −1,2] | la regla | 48,6 / 77,3 / 87,1 | Junín, 71,6 |

* **Ahora los rangos cumplen en los 19,** por poco: el de 90 % contiene 85,8 y se pedían 85. El ancho propio cuesta 2 a 3 % más de pérdida. Se esperaba hasta 1 %.
* **Contra quién se mide lo decidió la validación** (sección 5c de su protocolo, escrita antes de abrir el examen): contra la regla simple que iría a la pantalla sin modelo. Además, ninguna regla simple puede fallar menos que el modelo,
  aunque sus rangos no cumplan. Contra la de menos pérdida la ventaja es la mitad, y así se dice.
* **El mayorista de Lima ayuda en los dos.** Con él, `arboles+propio` mejora 5,0 % [3,1 a 7,3], y `junta+propio`, 3,0 % [2,0 a 4,1]. Con el mayorista de cada alimento puesto en otro (`girada`, tres veces), la ayuda baja a entre
  0,6 y 1,4 % y entre 0,3 y 0,6 %: casi toda viene del precio de ese alimento, y no de que el mercado entero ande caro. Así se mide esa flecha: lo que pasa hoy en el mercado de Lima dice algo de lo que costará comer en
  los departamentos el mes que viene. No dice que lo cause.
* **La probabilidad de pasar de 5 o de 10 % no sirve.** Ningún modelo falla claramente menos que decir siempre la frecuencia conocida. `arboles+propio`, con 5 %: 2,2 % [−18,0 a 13,6]; con 10 %: −9,7 % [−60,8 a 5,0]. Muchos casos
  son de pocas semanas: entre el 14 y el 28 de marzo de 2022 pasaron de 5 % de 15 a 18 departamentos a la vez, y ningún rasgo lo veía venir. Cuando `junta+propio` dijo 50 %, pasó 37 de cada 100 veces; cuando dijo 1 %, pasó 5.

## El examen

Lo corrió la validación una sola vez, con 150 lunes del 22 de enero de 2024 al 30 de noviembre de 2026 (2696 casos), y con su propia cuenta de lo que pasó y de la pérdida.

| `arboles+propio` | Examen | Se pedía |
|---|---|---|
| Menos pérdida que `ultimo+propio` | **9,9 %** [5,8 a 13,5] | 5 %, sin el cero |
| Menos que `ultimo+corrige` | 7,4 % [2,7 a 11,4] | No perder más |
| Rangos de 50 / 80 / 90 | 50,8 / 79,5 / 88,3 | 43 a 57 / 75 a 85 / 85 a 95 |
| Departamentos fuera de 70 a 90 | Ninguno, de 72,6 a 83,6 | Hasta dos |
| Desde el 1 de julio de 2026 | Contuvo 80,7; 10,3 % menos pérdida | 65; no más de 25 % peor |

Con todo publicado una semana más tarde gana 8,7 % [5,4 a 11,9]. El mayorista de Lima también ayuda en esos años: 4,4 % [2,1 a 6,7].

## Lo que se puede decir en la pantalla, y lo que no

* **La frase firmada:** «En Piura, comer lo básico costaría de A a B % más en las próximas cuatro semanas que en las cuatro que terminaron». Si A es negativo, «de A % menos a B % más». A y B son los bordes del rango de 80 %, en enteros.
* **Si ese rango queda todo de un lado del cero, va el de 90 %.** Esas veces el de 80 % contuvo menos de lo que dice: 70 de cada 100 cuando todo era alza y 54 cuando todo era baja.
* **«Costaría menos» no se dice.** Si también el de 90 % es todo de baja, ese departamento no se publica: pasó 22 veces en cinco años, y bajó en 16.
* **Un rango de más de 40 puntos tampoco se publica** (`anchoMayor`, en la firma): de 4665, solo 5 pasaron de ahí, y no se sabe cómo les va. Los de 20 a 40 puntos contuvieron 93 de cada 100: pecan de anchos.
* **Siempre el rango, nunca «subirá».** La cifra del medio se equivoca en 2,1 puntos en promedio; decir «igual» se equivoca en 2,4. El rango de 80 % mide 7,4 puntos.
* **En la emergencia el rango es mucho más ancho, y así tiene que ser.** En el ensayo del 4 de enero de 2027, con los datos hasta el 1, mide 20 puntos en promedio. En Piura y en Ayacucho pasa de 40, así que no salen. En Piura lo básico había subido 21 % en
  cuatro semanas. El de la regla simple se ensancha igual (17 puntos): es lo que se mueven los precios y no un defecto del modelo.
* **Un rango todo por encima de cero no es un alza segura.** Pasó en 94 casos, y subió en 79 de cada 100, no en 90 o más. No es una alerta.
* **No:** «tal departamento tiene 20 % de probabilidad de pasar a crítico», ni una lista de departamentos que pasarán de 10 %. Si el corte de 10 % cae dentro del rango de 80 %, se puede decir que el rango llega hasta ahí.
* **Loreto:** ahí el modelo pierde 10 % más que la regla simple (de 22,8 más a 0,7 menos). Su rango cumple (83,6), así que se queda. Se mira cada semana, y no se cambia después de verlo.

## Cada lunes, sin que nadie lo toque

```
python -m enso.cadenas.pronostico_canasta_sello CARPETA RAMA 2027-01-04
```

Aprende otra vez con todo lo publicado, pronostica, sella en `sellos-canasta/<lunes>.json` y deja `partes/canasta.json` para la pantalla. Tarda unos dos minutos. Lo llama la ronda (`ronda.py`, etapa `canasta`), después del sello de los
precios y aparte a propósito: si uno falla se intenta solo ese en la ronda que sigue, hasta el martes. Se niega, y dice por qué, si no es ese lunes o el martes, si los datos ya traen un precio de esa semana, si la regla firmada calla o si alguien tocó el sello.

* **Un departamento calla solo él** si su último precio tiene más de 14 días, si en el último mes menos de 4 de cada 5 básicos tuvieron precio o si la mitad de sus ciudades repite el precio (abajo, «Cuando el precio oficial no se actualiza»). Sale sin
  cifra, con su motivo.
* **Solo es publicable lo firmado.** La firma está en `pronostico_canasta_firma.json` y la escribe la validación, y cuando se renueva sola va en `firma.json` de la rama, en `canasta`: `modelo`, `firma`, `vence`, `otra` (departamentos que llevan otra regla) y `sinFirma` (los que no llevan ninguna, con su motivo).
  Trae además cómo le fue en el examen (`origenes`, `rangos.cada`, `ventaja`), que va con cada cifra hasta la página, y la revisión lo mira otra vez.
  Mientras ese archivo no traiga la firma, todo sale con `publicable: false`.
* **Lo que ya pasó va al lado** (`yaCambio`, en `pronostico_canasta_ya.py`): las cuatro semanas que terminaron contra las cuatro de antes. Lo pidió quien diseña, porque casi todos los rangos cruzan el cero y la página diría diecinueve veces
  «puede subir o bajar». En las cuatro semanas que terminaron el 3 de enero de 2027 subió en los 17 departamentos que se pueden contar, de 2,3 % en Madre de Dios a 18,0 en Piura, cuando lo usual es entre −3 y 4 (con los datos del 1 de enero).
  * **Lo usual son todos los cambios de cuatro semanas desde 2019,** no los de la misma época: a fin de año el del medio fue de −1,3 a 2,3 según el departamento. Diciembre no sube siempre.
  * **No basta con contar alimentos, hay que pesarlos.** En Apurímac entran 13 de 14 y la cuenta daba 1,9 %. El que falta es la papa, que no tuvo precio en uno de los dos meses: es 37 de cada 100 soles, y la semana anterior, con ella, daba 28.
    Si lo que entra pesa menos de 90 de cada 100 soles, no se dice. Pasó en 1 de cada 100 semanas.
  * **Qué alimentos lo subieron más** (`alimentos`), solo donde subió más de lo usual: hasta tres, con los soles que agregó cada uno de cada 100 que costaba todo antes, y solo los que agregaron uno o más. En Piura, 18,0: papa 4,1, plátano 3,8 y cebolla 2,1; el resto lo pusieron los
    demás. Es la misma cuenta partida por alimento, así que con todos da la cifra de arriba. No dice por qué subió cada uno.
  * **Por lo mismo, el pronóstico calla si hoy falta un alimento que pesa.** No se eligió mirando aciertos: un rango de lo básico sin la papa es el de otra cosa.
* **En la página** es la lista `basicos` ([contrato.md](contrato.md), K17). La frase firmada la arma `costaria`, en `reglas-canasta.js`, sin decimales, para que nadie la escriba de otra manera. Un renglón con una probabilidad de
  pasar un corte no pasa la revisión. Vale hasta el martes que sigue; sin sello nuevo, el miércoles no hay cifra, y no se ve la vieja.
* **Lo que cuesta:** la ronda guarda también los precios de lo básico en 18 departamentos. Ese archivo pasa de 264 mil a 550 mil filas, y cada ronda tarda unos 3 segundos más.
* **También se sella una candidata,** `arboles+propio+piso4`: la misma, con el rango de 80 % abierto hasta 4 puntos cuando sale más angosto. En semanas tranquilas el de siempre contuvo 67 de cada 100; con el piso, 73. No sale en la
  pantalla. La validación la mira el 25 de enero, con semanas que nadie conocía.
* **Siempre se sella también `ultimo+propio`,** la regla que iría sin modelo. Así cada semana se sabe si el modelo le sigue ganando.

## Con qué se paga

* **Precisión por honestidad:** el ancho por departamento falla 2 a 3 % más que el común, a cambio de no quedarse corto en Piura, Cajamarca y Ucayali.
* **Se pisan las semanas:** los 104 lunes valen por unos 26. Los intervalos ya lo cuentan; el «cumple» de cada departamento, no.
* **Dos rondas y 16 configuraciones** se probaron en los mismos lunes. El examen de 2024 a 2026 dio más que eso, no menos.
* **Cuesta poco:** seis modelos y 130 lunes tardan minuto y medio en un procesador de cuatro núcleos. Un lunes, 2 segundos.

Para el examen: `python -m enso.cadenas.pronostico_canasta` lleva la receta, y `corre(tabla, lunes)` recibe los lunes que toquen. Finalistas, por la regla escrita en [pronostico.md](pronostico.md):
`arboles+propio` y, de otra familia, `junta+propio`. Pasó el primero, así que el segundo no cuenta.

## Cuando el precio oficial no se actualiza

Quien mide los efectos contó que en siete ciudades (Huaraz, Chota, Jaén, Cusco, Juliaca, Moyobamba y Tumbes) el SIEA repite el precio de la
semana anterior entre 62 y 82 de cada 100 semanas. En Cusco, en enero de 2023, el precio oficial casi no se movió y las familias sí pagaron más. Un pronóstico de «sin cambio» acierta ahí porque nadie midió, y a quien lo lee le dice que no pasa nada.

**La regla.** Un departamento se queda sin pronóstico, y sin «lo que ya subió», el lunes en que la mitad o más de sus ciudades repite el precio. Qué ciudad repite lo dice `precio_quieto.py`, el mismo para todo el proyecto: en doce frescos
y en las últimas 52 semanas, 60 o más de cada 100 precios iguales al de la semana anterior, o tan pocos precios que no se sabe ([efectos-resultados.md](efectos-resultados.md), «Cuando el precio oficial no se mueve»). Lo que cuesta un
departamento es la media de sus ciudades: con la mitad sin actualizar, esa media no dice cuánto se paga. El motivo nombra a las ciudades.

* **Áncash, Cusco, Puno, San Martín y Tumbes nunca tuvieron este pronóstico,** porque no hay sus kilos. No hubo nada que bajar.
* **El lunes 4 de enero de 2027 callan tres de 19:** Apurímac (Andahuaylas repite 62 de cada 100, y Abancay casi no informa), Cajamarca (Chota 75 y Jaén 65) y Ucayali (Pucallpa 63).

| Lunes | Casos | Callan | Todos: cuánto menos falla | Con la regla | Rango de 80 %, con la regla | Solo los que callan |
|---|---|---|---|---|---|---|
| 2022 y 2023 | 1918 | 133: Cajamarca 93, Apurímac 24, Loreto 16 | 6,5 % (2,2 a 11,4) | 6,4 % (2,0 a 11,6) | 76,4 | 9,2 % (2,1 a 15,9) |
| Examen, 2024 a 2026 | 2696 | 291: Cajamarca 150, Ucayali 87, Apurímac 45, Ayacucho 9 | 10,2 % (6,6 a 13,7) | 10,5 % (7,1 a 13,8) | 80,0 | 7,6 % (−0,2 a 15,2) |

El 9,9 % que firmó la validación no venía de los precios sin actualizar: sin ellos no baja. En el examen, el rango de 80 % contuvo de 73 a 84 en cada departamento que queda. Las cifras del examen son de una corrida nuestra, que da 10,2 donde la validación
midió 9,9, con los mismos lunes. La que vale es la suya.

**Se probaron dos maneras, y se dicen las dos.** La primera se escribió antes de ver una sola nota, el 1 de enero: de cada 100 soles de la canasta, cuántos van en alimentos con el precio de la semana anterior, con el corte en la mitad del hueco más grande entre
ciudades en 2022 y 2023 (53,2). También aprueba: 9,7 % menos en el examen (6,1 a 12,9), con 79,2 dentro. Callaba más, 479 casos, porque la leche, el aceite y los fideos repiten su precio en todas partes, y eso no es un precio sin
actualizar. Se dejó por dos razones que no son la nota: el proyecto tiene una sola manera de decir «repite», y esa no confunde un precio fijo con uno que nadie volvió a preguntar. El lunes 4 de enero las dos callan a los mismos tres.

**Con qué se paga**

* **Calla también cuando hubiera acertado.** En 2022 y 2023, en lo que ahora calla, el modelo fallaba 9 % menos que la regla simple. Contra un precio que no se actualiza, acertar no prueba nada.
* **La lista cambia con el tiempo.** Una ciudad cerca de 60 puede entrar y salir de un lunes a otro. Se calcula cada lunes y no se guarda.
* **La ronda guarda 66 mil filas más, 12 %,** los cinco frescos que no están en la canasta. Con los ocho que ya tenía, Pucallpa daba 53 y no 63, y Ucayali salía con pronóstico. Por eso la primera ronda después de este cambio lee otra vez la historia entera.
* **Un precio que sí cambia puede seguir mal lo que se paga.** Eso no se ve con el SIEA solo.
