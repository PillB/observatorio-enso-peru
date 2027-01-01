# Cuánto costará en el puesto del mercado en las próximas cuatro semanas

**Estado, 1 de enero de 2027: `junta` aprobó su examen y se publica hasta el 25 de enero.** Es el primer modelo de este proyecto que le gana a una regla simple. Todo hasta «Lo que rechazo» se escribió antes de poner una sola nota, con las semanas de 2019 a 2021 a la
vista y ninguna de 2022 en adelante (commit `59f80f9b`). Lo que salió va al final.

## La pregunta

Cada lunes: el precio al consumidor en Lima de la papa yungay, la cebolla roja, el limón sutil en bolsa, el tomate y la zanahoria, en cada una de las cuatro semanas que siguen, con su rango. Y dos
cifras, siempre las dos:

1. **¿Le gana al mejor pronóstico simple?**
2. **¿Sirve la conexión?** El mismo modelo, con y sin el precio mayorista. La primera puede ser sí y la segunda no: eso diría que el modelo es bueno y que el mayorista sobra.

**Por qué aquí debería servir.** De cada sol que se mueve el mayorista, el puesto cambia 0,80 esa misma semana y cerca de 1,06 a las tres ([efectos.md](efectos.md), E7). Si el mayorista salta un jueves, una
parte todavía no llegó al puesto, y esa parte se puede calcular.

**Por qué podría no servir.** Casi todo pasa la misma semana, y lo que pasa la misma semana no se puede anticipar: para saber el mayorista de la semana que viene habría que pronosticarlo, y eso no lo ha
logrado ninguna regla. De 2019 a 2021, la brecha entre los dos explicaba de 2 a 8 % de lo que cambió el puesto la semana siguiente.

## Qué se sabe un lunes

* El SIEA visita los mercados de consumo lunes, miércoles y viernes. El precio de la semana es la media de esas visitas, y se acierta o no ese.
* El puesto se conoce hasta el viernes y el mayorista hasta el jueves. Son los atrasos supuestos en los archivos, y no son parejos: el mayorista va un día atrás. Va en contra de la conexión, así que no la favorece.
* Las dos series son de **la misma variedad y en soles de ese día** (`PAREJAS` en `efectos_enlaces.py`), no índices.

## Los candidatos

La lista se cierra aquí. Cada uno va dos veces, con y sin el mayorista, y todos con el rango que se corrige cada lunes (`+corrige`, el mismo paso de siempre).

| Modelo | Qué hace | Por qué |
|---|---|---|
| `brecha` | El puesto cierra cada semana una parte de la distancia entre lo que cuesta y lo que costaría con su margen de siempre (26 semanas) sobre el mayorista de hoy. Una sola velocidad para los cinco, en soles, porque el margen es un monto | Es la forma clásica de dos precios que no se separan (corrección de error) |
| `brecha` sin mayorista | Lo mismo, con su propio nivel de 26 semanas y su último cambio | Es el «sin otros» de la primera: se le quitan dos números y nada más |
| `lineal` | Regresión con penalidad que aprende de todos los alimentos con los dos precios | Ve si otra mezcla sirve más que la brecha |
| `var` | Vector autorregresivo bayesiano con los cinco puestos y los cinco mayoristas | El clásico cuando unas series empujan a otras |
| `arboles` | Árboles con gradiente, los mismos ajustes de [pronostico.md](pronostico.md) | Ve quiebres: que un alza grande pase distinto que una chica |
| `junta` | La media de los cuatro, con el mismo peso | Suele ganarle a cualquiera suelto |

**Rivales simples:** `ultimo`, `ultimo-dia`, `reciente`, `estacional`, `epoca`, `suaviza`, `ets`, `arima` y `promedio-4`, con su rango corregido igual.

## Qué cuenta como ganar

* **Pérdida:** la de siete cuantiles, sobre el último precio conocido. Media de los cinco alimentos y las cuatro semanas.
* **Se elige** con los 104 lunes de 2022 y 2023. El examen, del 22 de enero de 2024 en adelante, lo corre la validación una vez.
* **Va al examen** el que tenga 5 % menos pérdida que el mejor simple, con un intervalo de 95 % que deja fuera el cero, y rangos que cumplen: 75 a 85 el de 80 %, 43 a 57 el de 50, 85 a 95 el de 90, y de 70 a 90 por alimento.
  Tres como máximo, los de menos pérdida. **Si ninguno llega, no va ninguno** y en el puesto también queda la regla simple.
* **La conexión sirve** si `brecha` tiene menos pérdida que `brecha` sin mayorista, con un intervalo de 95 % que deja fuera el cero. Ese par se fijó antes. Los otros cuatro se informan y no deciden: con cinco pares,
  alguno gana por azar.

## Qué espero, escrito antes

* `brecha` contra el mejor simple: de 2 a 6 % menos pérdida, más en la primera semana.
* `brecha` contra sí misma sin mayorista: de 3 a 8 %.
* `lineal` cerca de `brecha`. `arboles` y `var`, peor: hay pocas semanas.
* Más ventaja donde el mayorista se mueve más: limón, tomate y zanahoria.

Si sale mucho mejor, lo primero es buscar una fuga de datos del futuro.

## Lo que rechazo, y por qué

* **Pronosticar primero el mayorista y pasar eso al puesto.** Dos pasos suman dos errores, y el mayorista de la semana que viene no le gana a repetir el de hoy.
* **Logaritmos en `brecha`.** Con ellos, 10 % en el mayorista sería siempre el mismo porcentaje en el puesto. Pero si el margen es S/ 1,50 fijo, pesa distinto con el limón a S/ 2 que a S/ 6.
* **Una velocidad por alimento.** Con tres años al empezar, cada una saldría de pocas semanas movidas. Lo que se paga: si el limón va más rápido que la papa, `brecha` no lo ve.
* **Subidas y bajadas aparte.** Efectos buscó la diferencia y no la encontró. Serían dos números más que aprender de lo mismo.

## Lo que salió con los lunes de 2022 y 2023

1980 casos: 104 lunes, cinco alimentos, cuatro semanas, menos los 100 en que hubo una sola visita o ninguna. Pérdida contra el mejor simple, que es `reciente`:

| Modelo | Menos pérdida que el mejor simple | Menos pérdida que sí mismo sin mayorista | Su rango de 80 % contuvo | Cumple todo |
|---|---|---|---|---|
| `arboles` | 8,1 % [4,8 a 10,9] | 1,4 % [−0,3 a 3,1] | 78,8 | No: cebolla 69,4 |
| **`junta`** | **7,6 % [5,0 a 10,3]** | **3,3 % [1,6 a 4,9]** | **79,5** | **Sí** |
| `arboles` sin mayorista | 6,7 % [4,4 a 8,8] | | 78,6 | No: cebolla 67,4 |
| `junta` sin mayorista | 4,5 % [2,7 a 6,2] | | 79,1 | No: no llega a 5 % |
| `var` | 2,3 % [−5,4 a 9,1] | 2,5 % [−2,2 a 6,8] | 81,2 | No |
| `brecha` | 2,0 % [0,9 a 2,9] | 2,1 % [1,2 a 3,0] | 78,7 | No |
| `lineal` | 1,9 % [−2,1 a 5,4] | 1,1 % [−0,4 a 2,7] | 77,8 | No |

De los simples, `ultimo-dia` queda a 0,1 % de `reciente`. Los otros siete pierden entre 4,5 y 31 % más.

**1. ¿Le gana al mejor simple? Sí, `junta`, y va sola al examen.** Es la primera vez que un modelo supera a la regla simple en este proyecto. En palabras: el centro del pronóstico se aleja del precio que hubo 9,0 % en vez de 9,7.
Gana en las cuatro semanas (de 6,3 a 8,1 %). No gana parejo: 3,3 % en 2022 y 10,3 en 2023, y por alimento limón 11,1, zanahoria 9,4, cebolla 5,5, tomate 5,0 y **papa −1,2**.
Sin cualquiera de los cinco sigue ganando: lo mínimo es 6,3 %, sin el limón.

**2. ¿Sirve la conexión? Sí, y poco.** `brecha` pierde 2,1 % menos con el mayorista que sin él. El intervalo deja fuera el cero, así que por la regla escrita antes la respuesta es sí, pero es menos que el 3 a 8 % que
esperaba. Sin cualquiera de los cinco alimentos sigue por encima de cero (lo mínimo, 1,2 %, sin la zanahoria). La frase que corresponde es «saber el precio mayorista ayuda un poco». De los 7,6 puntos de `junta`, 4,5 salen sin mirar el mayorista: de aprender de 17 alimentos a la vez, de la época del año y de cuánto se
alejó cada precio de lo usual.

**Cuándo sirve más (mirado después, no decide nada).** En la mitad de los casos con el puesto cerca de su margen de siempre, el mayorista casi no agrega (0,4 %). En el 10 % con la brecha más grande, `junta` pierde 10,4 % menos con
él que sin él. Es lo que se esperaría de una demora: solo sirve cuando hay algo por llegar.

### En qué me equivoqué

* Esperaba que los árboles quedaran atrás y son los de menos pérdida. Un resultado mejor de lo previsto pide buscar una fuga antes de celebrarlo:
  con todo lo publicado desde ese lunes cambiado por ruido, los ocho modelos dan lo mismo, cifra por cifra; con todos los precios por tres, dan el triple; y con precios inventados que nadie puede predecir, **ninguno le
  gana a repetir el último día** (los árboles pierden 4,4 %). No se encontró ninguna.
* Esperaba la ventaja de la conexión en la primera semana, y es pareja en las cuatro.
* `lineal` no fue igual a `brecha`: falla más en papa y cebolla.

### Cuando el mayorista ya saltó y el puesto todavía no

La validación pidió contar los lunes en que el mayorista de esa variedad pasaba su freno (1,6 veces). Son 22 de 520, casi todos de limón y cebolla. Ahí el rango de 80 % de la regla simple contuvo 81,8 de 100, así que no se
agrega otro freno. Con el puesto por encima del suyo (70 de 520) el rango contiene menos, 75,7, y no hay pronóstico.

### Lo que se paga

* **Cuatro modelos en lugar de una regla.** `junta` tarda unos cinco segundos cada lunes y pide LightGBM, que la regla simple no necesita. Si la biblioteca falta, no hay pronóstico y se dice; no se reemplaza por otro en silencio.
* **No se puede explicar en una línea.** `brecha` sí («el puesto cierra cada semana una parte de la distancia»), y gana bastante menos.
* **La papa sale algo peor** que con la regla simple. Elegir otro modelo solo para la papa después de ver esto sería elegir con la respuesta a la vista, así que no se hace.
* **Si en el examen gana en conjunto y pierde en la papa, va la misma regla en los cinco** y la pantalla da la nota de cada uno, también la de la papa. Escrito antes del examen. Un alimento solo queda afuera por lo que ya dice el
  protocolo: un rango que no contiene lo que promete, o un precio que se mueve más de lo probado.
* **Casi toda la ventaja es de 2023**, el año del limón a precio récord. El examen dirá si se repite.

## La probabilidad de que suba 5 o 10 %

El documento la lleva en `pasa` y **ninguna pantalla la dibuja**. Medida el 1 de enero de 2027 con los 104 lunes de 2022 y 2023, contra decir siempre la frecuencia de ese alimento hasta ese lunes. «Orden» es cuántas veces de 100 le da más
probabilidad a un caso en que subió que a uno en que no; 50 es echar una moneda.

| Precio | Sube | Pasó | Falla menos (Brier) | Orden |
|---|---|---|---|---|
| En el puesto, `junta`, a 1 semana | 5 % o más | 19 de 100 | **10 %** [5 a 16] | 68 |
| | 10 % o más | 8 | 6 % [2 a 11] | 72 |
| En el puesto, `junta`, a 4 semanas | 5 % o más | 36 | 9 % [4 a 14] | 60 |
| | 10 % o más | 28 | 7 % [2 a 12] | 58 |
| Mayorista, `ultimo-dia`, a 1 semana | 5 % o más | 35 | 0,5 % [−2 a 3] | 54 |
| | 10 % o más | 24 | 0,3 % [−3 a 4] | 57 |
| Mayorista, `ultimo-dia`, a 4 semanas | 5 % o más | 45 | 4 % [0 a 8] | 49 |
| | 10 % o más | 39 | 4 % [0 a 8] | 47 |

* **En el puesto sirve, y lo da el modelo.** La regla simple, `ultimo-dia`, a una semana falla solo 2 % menos y ordena como una moneda (52).
* **En el mayorista no sirve:** no distingue el alimento que va a subir del que no.

**Un error mío, del mismo día.** Este cuadro dijo por una hora que a una semana fallaba 32 % menos y ordenaba 82. Los pronósticos venían de una versión de los datos en que el precio del viernes ya se sabía el lunes, y el precio de partida, de la
versión de ahora, en que no: el modelo conocía una visita más que la cifra con que se lo comparaba. Lo delató que la regla simple, cuyo centro es el último precio, no saliera igual a él. `pronostico_alza.py` toma las dos cosas de la misma tabla, y su prueba lo exige.
La firma de los rangos no depende de eso: con los datos de ahora `junta` pierde 7,9 % menos que `ultimo-dia` [3,9 a 12,4] en 2022 y 2023; con los de antes, 7,7.

## El examen

Lo corrió la validación una sola vez, con 150 lunes del 22 de enero de 2024 al 30 de noviembre de 2026 (2 920 casos). Después se corrigió el día en que se sabe cada precio: el del viernes se conoce el lunes, y se estaba usando dos días antes.
Repitió la cuenta con la misma regla y los mismos lunes, y la firma sigue. Estas son las cifras corregidas; la primera vez la ventaja fue 6,8 % [4,3 a 9,8]:

| | `junta` | La mejor regla simple, `reciente` | Lo que se pedía |
|---|---|---|---|
| Menos pérdida que la simple | **8,0 %** [5,6 a 10,9] | 0 | 5 % o más, sin el cero |
| Su rango de 80 % contuvo | 80,3 | 80,2 | 75 a 85 |
| Los de 50 y 90 % | 52,5 y 89,3 | 48,5 y 89,3 | 43 a 57 y 85 a 95 |
| En semanas de crisis y en fin de año | 78,4 y 80,7 | 80,1 y 87,1 | 65 y 70 |

* **Las dos dudas de antes se resolvieron a favor.** La papa pasó de perder a ganar 11,9 %. Y la ventaja no es solo de 2023: 7,8 % en 2024, 9,5 en 2025 y 6,8 en 2026. Tomate gana 12,0, limón 7,1, cebolla 4,9 y zanahoria 3,0; en los tres últimos, por separado, el intervalo
  incluye el cero.
* **Saber el precio mayorista ayuda: 3,6 %** [2,2 a 5,1] en `brecha`, y 3,2 en 2026 solo. Con las fechas de antes parecía 1,4. Con el mayorista de otro alimento la ventaja desaparece (0,1 %). En cebolla y zanahoria no se nota.
* **En palabras:** a una semana se aleja del precio que hubo 2,3 %, y a cuatro, 5,8 %. Lo que más mejora es el rango. Cuando dice que un precio se moverá 3 % o más, acierta hacia dónde 74 de cada 100 veces.

**Lo que tiene que ir al lado del pronóstico.** En la emergencia de ahora gana menos: 4,2 % desde el 6 de julio de 2026, y su rango contuvo 72 de 100. Del 30 de noviembre al 27 de diciembre contuvo 66, y en la papa 36. Cuando falla, suele
ser porque el precio subió más (12 de cada 100, contra 7 por abajo).

**El freno.** Un alimento cuyo precio en el puesto cambió por semana más de 1,6 veces la mitad del rango no lleva pronóstico. El 28 de diciembre la papa iba en 2,7. En el examen los frenados contuvieron 80, así que el freno quizá sobra; quitarlo
después de ver eso sería elegir con la respuesta a la vista. Se sellan igual y se decide con semanas nuevas.

## Qué cambió después del diseño

* **Una semana con menos de dos visitas no lleva nota** (100 casos). Lo pidió la validación antes de ver ninguna nota. Con la primera cuenta, que las incluía, el orden y las decisiones son las mismas: `junta` 7,2 % contra
  `ultimo-dia`, `brecha` 2,0 % contra sí misma. Las dos cuentas están en el registro de intentos.
* **`brecha` con y sin mayorista va al examen pase lo que pase**, y no ocupa lugar: si fuera solo cuando gana, la cifra estaría elegida. También lo pidió la validación, que dirá «ayuda» solo si además se cumple en 2026
  solo, sin cualquiera de los alimentos, y si con el mayorista de **otro** alimento la ventaja desaparece (`tabla(..., gira=1)` a `gira=4`).

Repetir las notas, desde `python/`, en unos dos minutos:

```
python -m enso.cadenas.pronostico_consumo CARPETA CARPETA_DE_INTENTOS
```
