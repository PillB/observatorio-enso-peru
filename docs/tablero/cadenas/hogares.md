# Cuánto menos compran las familias cuando un alimento sube

Diseño del 2 de enero de 2027, escrito antes de estimar. **El primer modelo se estimó y se descartó** ese mismo día. Nada de aquí está en la pantalla.

## Lo que pasó

Los ocho alimentos dieron cero: con el precio de cada ciudad y mes, los kilos no cambian (cebolla, de −0,04 a 0,05; papa, de −0,20 a 0,29). **Eso no dice que las familias no reaccionen.** Ese precio no es el que pagan:
cuando el SIEA dice que en una ciudad un alimento se aparta 1 % del resto del país, ahí las familias pagan entre 0,04 y 0,29 % más por kilo. Con el precio de todo el país, entre 0,5 y 1,0.

La comprobación debió ser una condición antes de estimar. El segundo modelo la lleva: compara un alimento con los otros, por región y mes, y solo entra el alimento cuyo precio de mercado sea el que se paga.
Falta que Métodos lo lea. La Enaho 2025 sigue cerrada.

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

**El total del país no se publica:** son S/ 11 mil millones con la encuesta y 27 con las cuentas nacionales. La encuesta ve cerca de la mitad del gasto. La parte que se va en comida de la casa sí coincide: 24,9 y 23,9 de cada 100 soles.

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
python -m pytest -q tests/test_cadenas_hogares.py
```

Código: `enso/cadenas/hogares.py` (las cuentas) y `tools/cadenas_hogares.py` (la lectura).
