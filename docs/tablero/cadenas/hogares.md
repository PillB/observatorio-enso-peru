# Cuánto menos compran las familias cuando un alimento sube

2 de enero de 2027. Nada de aquí está en la pantalla. **El primer modelo se descartó. El segundo está en el borde de lo que se puede distinguir del azar, y un año más no alcanza para decidir.**

## El segundo modelo: lo que dio

**Cuando un alimento sube 10 % más que los otros siete, en las ciudades parece que se compran cerca de 2 % menos kilos de él**, en promedio de los ocho. Puede ser tan poco como 0,4 o tanto como 3,5. Por cada 10 % que de verdad pagan de más, 3,4 % menos (de 0,5 a 5,6).
Es una asociación de 2022 a 2024. No es una frase para la pantalla, y nunca vale para cuando sube toda la comida a la vez, como ahora.

**Primero se publicó un rango de 1,2 a 2,7, y estaba mal.** Salía de tomar cada tres meses como un caso aparte. Métodos vio que no cuadraba con la prueba del azar.
El de ahora son todos los valores que esa misma prueba no descarta: 2,27 veces más ancho.

| Qué se miró | Salió |
|---|---|
| Azar: los precios de otros años, 227 maneras | p = 0,022; se pedía 0,025 o menos. **Pasa por poco** |
| Lo mismo sin precios de 2025 ni 2026, 71 maneras | p = 0,014, lo menor que se puede sacar |
| Sin cada año | de 1,5 a 2,1 % |
| Sin cada región, sin cada departamento | de 1,7 a 2,2 % |
| Solo dentro de cada año | 1,6 % |
| Sin Áncash, Cusco, San Martín y Tumbes, donde el SIEA suele repetir el precio de la semana pasada | 2,0 %, pero **p = 0,035: así no pasa** |

**Alimento por alimento** (cambio de los kilos con 10 % más de precio de mercado), ninguno con frase propia todavía:

| Limón | Tomate | Cebolla | Papa | Fideos | Pollo | Huevos | Plátano |
|---|---|---|---|---|---|---|---|
| −4,3 | −2,5 | −2,1 | −1,5 | −1,4 | −1,4 | −1,3 | −1,3 |
| p 0,018 | 0,026 | 0,022 | 0,85 | 0,92 | 0,89 | 0,97 | 1,00 |

Con el error honesto, lo que se paga no sigue con claridad al mercado en los fideos (p 0,075). Solo el limón pasa la prueba conjunta y las reglas de los casos. La cebolla pasa la prueba, pero más de la mitad de su peso es de un solo año.

## El examen con 2025: por ahora no se abre

La regla es una sola pendiente entre lo que pasó y lo calculado, los ocho alimentos juntos. **Pasa** si su rango deja fuera el 0 e incluye el 1, y si no cambia de signo sin tomate, sin huevos ni sin el promedio de cada alimento en el año.
**Falla** si deja fuera el 1. Si no, no dice nada.

Con kilos inventados tan movidos como los de verdad, **si la respuesta es cierta, 2025 solo la aprobaría 10 a 16 de cada 100 veces, y cerca de 78 no diría nada.** Con enero a septiembre de 2026 además, 22, y la tumbaría 28.
El ensayo dice lo mismo: cada año abierto, calculado con los otros dos, da «no dice nada». La pendiente de 2024 fue 0,92 (de −0,04 a 1,87).
Abrirlo gastaría el único año guardado casi sin respuesta. Validación lo deja cerrado, y no se hará otro intento con este número.

`python -m tools.cadenas_hogares prediccion …` escribe lo que se espera en 2025, solo con precios. `examen` no corre sin `--validacion`.

## El primer modelo: lo que pasó

Los ocho alimentos dieron cero: con el precio de cada ciudad y mes, los kilos no cambian (cebolla, de −0,04 a 0,05; papa, de −0,20 a 0,29). **Eso no dice que las familias no reaccionen.** Ese precio no es el que pagan:
cuando el SIEA dice que en una ciudad un alimento se aparta 1 % del resto del país, ahí las familias pagan entre 0,04 y 0,29 % más por kilo. Con el precio de todo el país, entre 0,5 y 1,0.

La comprobación debió ser una condición antes de estimar.

## ¿Falla el precio del SIEA o lo que dicen pagar las familias?

Los dos, de manera distinta. Se compararon con un tercero, el índice de alimentos del INEI de cada departamento, que se saca de la propia Enaho (lo pagado entre lo deflactado):

| La canasta de ocho alimentos, por departamento y mes | SIEA | Lo pagado |
|---|---|---|
| Cuánto va con el INEI (1 es igual) | 0,34 (0,21 a 0,48) | 0,31 (0,21 a 0,42) |
| Cuánto se mueve el INEI por cada 1 % | 0,07 | 0,10 |

Los ocho pesan 20 de cada 100 soles de comida: si el movimiento fuera todo cierto, el INEI se movería cerca de 0,20.
- **El SIEA** ve movimientos reales de los mercados, pero cerca de tres veces más grandes que los del índice de la ciudad.
- **Las familias** aciertan en promedio, con mucho ruido: en una ciudad y un mes, solo 27 de cada 100 partes de lo que se mueve son ciertas.
- **Más cotizaciones no lo arreglan:** las ciudades con más días y más cotizaciones siguen algo mejor a lo pagado, pero lejos de 1.

`Gap:` el índice del INEI tiene otros alimentos, que pueden moverse al revés. Entonces el SIEA exageraría menos de lo que parece.

**Cómo decirlo:** el precio por departamento es «en los mercados de la ciudad», no «lo que pagan las familias». El movimiento de todo el país sí sirve para las dos cosas.

## Las reglas del segundo modelo, escritas antes de mirar los kilos

Compara un alimento con los otros siete, por región y mes. Solo entra el alimento cuyo precio de mercado mueve con claridad lo que se paga (F de 10 o más).
Un solo número principal, el promedio de esos alimentos, con p ≤ 0,025 porque es el segundo intento. No habrá un tercero con estos años. La Enaho 2025 sigue cerrada.

Cuánto sube lo pagado por cada 1 % del mercado, visto antes de mirar un solo kilo: huevos, limón y papa 0,72; cebolla 0,65; tomate 0,53; fideos 0,52; pollo 0,46; plátano 0,32. Entran los ocho.
**Casos:** las rachas de meses en que un alimento se aparta de los otros son de 3 a 9 por alimento. Con tan pocas, casi ninguno tendrá una cifra propia.

Lo que sigue es el diseño del primer modelo, tal como estaba.

## La pregunta

Si la papa sube, ¿cuánta menos compra una familia, qué lleva en su lugar y quién no puede cambiar? El alza se toma como dada: este modelo no la pronostica.

## Los datos

| Dato | Fuente | Años |
|---|---|---|
| Kilos que compró cada hogar y lo que pagó | INEI, Enaho, módulos 07 (601) y 34 (sumaria) | 2022, 2023 y 2024. La de 2019 visitó otros barrios: va en una versión aparte |
| Precio al consumidor por departamento y día | MIDAGRI, SIEA | Los mismos |
| **Examen, cerrado** | Enaho 2025, y enero a septiembre de 2026 | Lo abre Validación, una sola vez |

Las filas de hogares no se copian: aquí entran solo totales. El programa se niega a leer 2025 o después sin `validacion=True`.

## Por qué no se usa lo que pagó cada familia por kilo

Es lo que hace el [estudio del INEI](https://www.inei.gob.pe/media/MenuRecursivo/investigaciones/analizando-los-impactos-nutricionales.pdf) y lo usual con estas encuestas. Mezcla el precio con la calidad que
la familia elige. La corrección de [Deaton (1988)](https://www.princeton.edu/~deaton/downloads/Quality_Quantity_and_Spatial_Variation_in_Price.pdf) no resistió donde se pudo comparar con precios verdaderos
([McKelvey, 2005](https://www.economics.uci.edu/files/docs/colloqpapers/w05/Mckelvey.pdf); [Gibson y Rozelle](https://ageconsearch.umn.edu/record/173980/files/Gibson.pdf)). Aquí el precio es el del mercado.

## La cuenta

Hogares de ciudad. Para cada alimento, kilos comprados por persona en cada departamento y mes, con los que no compraron contados como cero. Los ocho alimentos a la vez:

`log(kilos) = departamento y mes del año + mes + lo común a los ocho en esa ciudad y mes + b · log(precio)`, pesado por hogares.

`b` es cuánto cambian los kilos, en %, por cada 1 % más de precio. Cada ciudad se compara consigo misma en el mismo mes de otros años, así que la cosecha no cuenta. Lo que pasa a la vez en todo el país sale con el mes.
Un bloqueo o un mes sin trabajo mueve los ocho alimentos de esa ciudad, y sale con lo común. Lo pidió Métodos antes de estimar.

**Azar, dos pruebas y hacen falta las dos:** a cada departamento, la historia entera de precios de otro, 999 veces; y a cada año, el mapa entero de precios de otro. **Rango:** error agrupado por departamento. **Varios alimentos:** Holm sobre los ocho.

## Qué alcanzaría a ver, si el precio de la ciudad fuera el que se paga

No lo es (arriba). La tabla queda como se escribió.

El menor cambio en los kilos, en %, por cada 1 % de precio, que se vería 80 de cada 100 veces:

| Alcanza | | No alcanza | |
|---|---|---|---|
| Cebolla | 0,08 | Aceite | 0,30 |
| Limón, tomate | 0,12 | Arroz | 0,33 |
| Papa | 0,17 | Azúcar | 0,38 |
| Huevos | 0,18 | Leche | 0,71 |
| Pollo | 0,19 | | |
| Plátano, fideos | 0,24 | | |

El arroz, la leche, el azúcar y el aceite cambian casi igual en todas las ciudades. De ellos se dirá «estos datos no alcanzan».

## Lo que quita un alza de 10 %, si se compra lo mismo

Es una cuenta, no un efecto. Enaho 2024, comida en casa y fuera, sin la de mascotas ni la que se cultiva para la casa.

| Quinto de gasto por persona | Soles al año por hogar | De cada 100 soles que paga |
|---|---|---|
| El más pobre | 551 | 5,8 |
| Segundo | 871 | 5,6 |
| Del medio | 1 093 | 5,3 |
| Cuarto | 1 222 | 4,8 |
| El más rico | 1 360 | 3,9 |

**La frase, firmada por Validación:** «Si la comida sube 10 % y se compra lo mismo, el quinto más pobre pierde casi 6 de cada 100 soles que paga, y el más rico, casi 4.» Con el resumen del INEI le salió 5,7 y 3,9 (± 0,06).
Siempre con «y se compra lo mismo». Nunca junto al alza de diciembre de 2026, que es de los mercados y no de lo que pagan las familias.

**El total del país no se publica:** son S/ 11 mil millones con la encuesta y 27 con las cuentas nacionales. La parte que se va en comida de la casa sí coincide: 24,9 y 23,9 de cada 100 soles.

**Por qué difieren tanto.** Casi todo viene de la base: el gasto total de las familias es 2,06 veces mayor en las cuentas nacionales (668 contra 324 mil millones). Con eso, la comida en casa sale 2,0 veces mayor.
Lo demás es la comida fuera, 3,6 veces mayor, porque pesa 16,1 de cada 100 en el índice de precios y 9,1 en la encuesta.
**Por qué la base es el doble, no lo sabemos.** No cuentan lo mismo, y una encuesta siempre pierde gasto; no encontramos una fuente que separe cuánto es de cada cosa en el Perú. La [nota del INEI](https://www.inei.gob.pe/media/cifras_de_pobreza/nota04.pdf) (sección 1.3) habla de las definiciones, sin una cifra.

## ¿Y en el campo? También pierde la mayoría

Si la comida sube 10 %, en la tienda y en la chacra, y todos compran y venden lo mismo. Es una cuenta, con la Enaho 2024. Métodos la aceptó y Validación la firmó como cuenta.

| | Venden más comida de la que compran | Cambio, de cada 100 soles que pagan |
|---|---|---|
| Hogares del campo | 18 de cada 100 | −2,5 |
| Hogares de ciudad | 2 de cada 100 | −4,3 |

- Con 2022 y 2023 sale casi igual: 18 de cada 100, y −2,4 y −2,7.
- La décima parte que más vende se lleva 66 de cada 100 soles de las ventas del campo.
- **Si además pierden una quinta parte de la cosecha, −8,7.**
- **El −2,5 depende de cuánto sube la chacra; que pierda la mayoría, no.** Si la chacra sube el triple que la tienda, ganan 37 de cada 100.
- El hogar promedio empata si la chacra sube 1,9 veces lo de la tienda. De 2020 a 2024, trece cultivos juntos subieron entre 1,1 y 1,6 veces. Sacando un año o un cultivo, de 1,05 a 1,7; no es un rango de 95 %.
  La papa puede pasar el 1,9 (de 1,55 a 2,1), y también arroz, camote, choclo, zanahoria y zapallo, que se miden mal.

**La frase:** «Si la comida sube 10 %, en el campo también pierde la mayoría: cerca de 1 de cada 5 hogares vende más comida de la que compra.» Al abrirla: «Sin contar café ni cacao».
Validación la firmó el 2 de enero. Con otro programa y las compras del resumen del INEI le salió 18,8 de cada 100 (de 17,6 a 20,0). Con café, cacao y todo lo demás que se vende, 24; sin animales vivos, 11. En todas pierde la mayoría.
No repitió 2022 ni 2023, el 66 de cada 100 ni el 1,9.

`Gap:` no ve los jornales, que pueden subir con la comida, ni las empresas. Tampoco el café ni el cacao, que tienen precio mundial.

```bash
python -m tools.cadenas_hogares campo  --crudo /tmp/enaho --ano 2024
python -m tools.cadenas_hogares chacra --crudo /tmp/enaho --precios siea-precio-ciudad.csv.gz --chacra precio-chacra.csv.gz
```

## Qué lo haría falso

1. El precio de tres meses después «mueve» los kilos de hoy.
2. Un solo año o un solo departamento cambia el signo, o lleva la mitad.
3. Con una segunda medida del precio, los rangos no se cruzan.
4. **En 2025, lo que pasó no sigue a lo que se calculó:** el rango de la pendiente deja fuera el 1. Si incluye el 0 y el 1, el examen no dice nada.

## Cinco formas en que puede estar mal

1. Cada hogar se visita una vez. `Trade-off:` se comparan ciudades, no la misma familia.
2. Hay un precio por departamento, el de su ciudad. `Gap:` el campo paga otro; lo urbano solo va al lado.
3. Si muchos quieren pollo, el pollo sube. `Trade-off:` hace ver la respuesta más chica de lo que es. El tamaño de ese sesgo va al lado. Por eso la palabra es «suele ir con», nunca «efecto».
4. Se comparan ciudades. `Trade-off:` dice qué pasa si un alimento sube en un lugar más que en el resto, no si todo sube en todas partes, como ahora.
5. En diciembre de 2026, en 10 de 20 ciudades la papa pasó casi todo lo visto en estos años. `Trade-off:` más allá de eso no se calcula.

## Cómo se repite

```bash
cd python
python -m tools.cadenas_hogares numero   --crudo /tmp/enaho --ano 2024
python -m tools.cadenas_hogares potencia --crudo /tmp/enaho --precios siea-precio-ciudad.csv.gz
python -m tools.cadenas_hogares pasos    --crudo /tmp/enaho --precios siea-precio-ciudad.csv.gz   # segundo modelo, sin kilos
python -m tools.cadenas_hogares regiones --crudo /tmp/enaho --precios siea-precio-ciudad.csv.gz   # segundo modelo
python -m pytest -q tests/test_cadenas_hogares.py tests/test_cadenas_hogares_regiones.py tests/test_cadenas_hogares_campo.py
```

Código: `enso/cadenas/hogares.py` (las cuentas), `enso/cadenas/hogares_regiones.py` (el segundo modelo), `enso/cadenas/hogares_campo.py` (el campo) y `tools/cadenas_hogares.py` (la lectura).
