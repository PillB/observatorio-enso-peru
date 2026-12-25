# Estaciones que marcan cero y ríos que se desbordan

Dos preguntas que salieron de hablar con quienes usan estos datos:

1. **¿Ese pluviómetro marca cero porque no llovió, o porque no está midiendo?** Quien mira un mapa de lluvia ve un cero y
   se queda tranquilo. El control automático del SENAMHI revisa límites, y un cero siempre está dentro de los límites
   (manuales [00711SENA-95](https://www.senamhi.gob.pe/load/file/00711SENA-95.pdf) y
   [00711SENA-96](https://www.senamhi.gob.pe/load/file/00711SENA-96.pdf)).
2. **¿Con cuánta agua se desborda de verdad cada río?** El umbral rojo dice con cuánta se espera que se desborde.

El código está en `python/enso/estaciones/`. Corre una vez al día (`estaciones.yml`) y deja dos documentos en la rama
`data-estaciones`: `pluviometros.json` ([esquema](estaciones/pluviometros.schema.json)) y `desbordes.json`
([esquema](estaciones/desbordes.schema.json)). No publica nada en el sitio ni avisa a nadie.

- [Pluviómetros](#pluviómetros): [la idea](#la-idea), [los cortes](#los-cortes), [lo que se probó y se
  dejó](#lo-que-se-probó-y-se-dejó), [si la fuente cambia](#si-la-fuente-cambia), [límites](#límites-de-los-pluviómetros)
- [Ríos](#ríos): [qué dicen 45 años](#qué-dicen-45-años-de-caudal), [los casos](#los-casos-con-fecha),
  [límites](#límites-de-los-ríos)
- [Rehacerlo](#rehacerlo)
- [Decision red team](#decision-red-team)

## Pluviómetros

### La idea

La lluvia de un día en un punto se parece a la de sus vecinas y a la que ve el satélite. De ahí sale la probabilidad de que
ese día el pluviómetro midiera algo. Un día seco con probabilidad alta sorprende, pero uno solo no dice nada: en los Andes,
un pluviómetro sano marca cero uno de cada cinco días en que sus vecinas tienen lluvia. Varios seguidos ya no se explican
por azar.

El control suma esas sorpresas desde la última lluvia que el aparato registró. Es la prueba secuencial de Wald, la que se
usa en control de calidad cuando los datos llegan de a uno. Un día con lluvia propia la vuelve a cero. Un día sin dato no
suma ni resta: un hueco no es un cero.

| Estado | Qué quiere decir |
|---|---|
| `cero_dudoso` | La suma pasó de 14, o el otro aparato del mismo sitio midió 1 mm o más dos días en que este marcó cero |
| `en_observacion` | La suma pasó de 8 |
| `mide_lluvia` | Registró lluvia en los últimos 15 días |
| `sin_prueba` | Marca cero y cerca tampoco llovió lo bastante para juzgarlo |
| `sin_datos` | No manda datos hace cinco días o más |

Nunca se dice que un aparato está malogrado. Una racha de ceros también sale de un reporte que se carga tarde, de una
estación de río sin pluviómetro o de un valle que de verdad quedó seco. Lo que se publica es la duda y sus pruebas: los
días, la probabilidad de cada uno y lo que midieron las vecinas.

**Fuentes.** La lluvia es la del servidor de mapas abierto del SENAMHI: 15 capas con la lluvia de cada día, de 07:00 a
07:00, y 16 con la suma de 7 días. El satélite es CMORPH2 de la NOAA, con unas 12 horas de retraso. Las capas callan tres
cosas, y el lector las resuelve sin adivinar:

- **No dicen la fecha.** Se confirma comparando con los días ya archivados: el corrimiento correcto coincide en el 100 % de
  los valores y uno de un día, en el 2 %. La primera vez se confirma con el satélite (0,56 de parecido contra 0,37 de la
  fecha siguiente). Si nada la confirma, no se guarda.
- **Mezclan dos aparatos.** En unos 20 sitios hay uno que lee una persona y otro automático, con el mismo nombre y las
  mismas coordenadas. La suma de 7 días sí trae el código, y es exacta: 5.247 de 5.247 comprobadas. Con eso se sabe de quién
  es cada valor.
- **Solo duran 15 días.** Por eso se archivan.

### Los cortes

Salen de trabar a propósito pluviómetros sanos, no de una fórmula. El Perú tiene 15 días de datos, así que la prueba larga
se hizo con 668 pluviómetros del IDEAM de Colombia, del 15 de octubre de 2025 al 20 de diciembre de 2026. En cinco tramos de
75 días se trabó en cero uno de cada doce sanos, y los coeficientes nunca vieron el tramo de prueba. Fueron 264 fallas y
3.096 tramos sanos.

| Corte | Sanos señalados en 75 días | Hallados a los 7 días | 10 | 15 | 30 | 50 |
|---|---|---|---|---|---|---|
| 5,9 | 15,4 % | 76,5 % | 88,3 % | 98,5 % | 100 % | 100 % |
| **8: en observación** | **7,1 %** | 56,8 % | 78,4 % | 94,3 % | 99,6 % | 100 % |
| 10 | 3,9 % | 37,5 % | 62,9 % | 86,7 % | 99,2 % | 100 % |
| 12 | 2,4 % | 23,1 % | 51,5 % | 78,4 % | 98,9 % | 100 % |
| **14: cero dudoso** | **1,6 %** | 11,0 % | 37,1 % | 65,9 % | 98,1 % | 100 % |
| 16 | 1,2 % | 5,3 % | 23,9 % | 53,8 % | 94,3 % | 99,6 % |

Con fallas reales, sin inyectar nada, hubo 361 rachas que pasaron de 14. En los 14 días siguientes esos aparatos debieron
registrar lluvia 2.814 veces y la registraron 552. Una de cada nueve volvió a medir con normalidad.

La regla del aparato gemelo se probó en los 57 sitios peruanos que tienen dos, escondiendo al gemelo. Las tres sumas más
altas que tenían gemelo en contra eran fallas de verdad. Hubo una falsa: Huancabamba, 9,3, que bajó a 7,2 al sumar gemelo y
satélite.

**¿Sirve en el Perú lo aprendido en Colombia?** Los coeficientes colombianos, sin ver un dato peruano, pierden 0,434 en el
Perú; los propios, 0,425. Señalan a los mismos aparatos. Los que se usan se ajustan con los dos países, con el mismo peso.

**Predicho contra ocurrido.** Cada día se anota en la bitácora lo que se señaló, y no se reescribe. A los 14 días se
compara con lo que el aparato registró después. El resultado va en `seguimiento`. Un aparato sano daría una razón cercana a
1; en Colombia los señalados dieron 0,20.

### Lo que se probó y se dejó

| Ruta | Qué dio | Por qué no |
|---|---|---|
| Cadena de Markov oculta con efecto de sitio | Igual que la suma a los 15 y 30 días | Más difícil de explicar sin ganar nada. Una primera prueba la favorecía porque elegía a los sanos con ella misma |
| Árboles potenciados | Igual | Lo mismo |
| Dos pasadas, olvido gradual, regla de goteo | Igual o peor con la misma tasa de falsos | Lo mismo |
| Regla de ceros falsos de De Vos (2019), 50 km y 3 vecinas | 33 % a los 15 días y 61 % a los 30, con 0,8 % de falsos | Halla mucho menos: exige vecinas que el Perú no tiene |
| Regla de rachas secas de GSDR-QC | 20 a 25 %, con 0,3 % de falsos | Lo mismo |
| Lluvia del GOES-19 en vez de CMORPH2 | Pérdida de 0,422 contra 0,418 en el Perú | Peor donde no hay vecinas, y pesa ocho veces más |

Más allá de 60 km de otra estación, las vecinas solas pierden 0,70 y con CMORPH2, 0,53.

### Si la fuente cambia

Las pruebas repiten sobre las 31 capas los cambios de formato que `tools.deriva_tablero` hace con las fuentes del tablero:
33 en total. Ninguno pasa callado. Además:

- **Ceros en todo el país.** Las vecinas no lo ven, porque también están en cero, y el error del modelo incluso baja. Lo
  descubre el satélite solo: compara cuántas estaciones registraron lluvia con cuántas haría esperar. En 400 días de
  Colombia esa razón fue de 0,53 a 1,82 por día y de 0,82 a 1,15 por quincena. Un día fuera de 0,4 a 2,2 no cuenta.
- **Coordenadas cambiadas.** Lo descubre el error del modelo, que pasa de 0,43 a 0,74.
- **Otra unidad.** Lo descubre el archivo: ningún día coincide con lo guardado.

### Límites de los pluviómetros

- No ve a un aparato que mide de menos, solo al que marca cero.
- En la costa seca casi todos quedan en `sin_prueba`. Es la respuesta correcta: no hay con qué juzgarlos.
- Las 38 estaciones automáticas por hora sin estación diaria a menos de 1 km no se juzgan.
- No sabe si el sitio es una estación de río sin pluviómetro. Por eso el texto dice lo que marca, no lo que tiene.
- Los cortes salen de Colombia. Con un año de archivo peruano se rehacen (`tools.ajusta_estaciones`).
- Si varias vecinas se traban juntas, se tapan entre sí. Queda el satélite.

## Ríos

El rojo es, según el estudio del SENAMHI de 2018, [el nivel en que el río se
desborda](https://www.senamhi.gob.pe/load/file/01405SENA-2.pdf). El de [diciembre de
2023](https://www.senamhi.gob.pe/load/file/01403SENA-38.pdf) lo define como la capacidad máxima del cauce antes de
desbordar, dice que en caudal no debe tomarse como fijo y pide revisarlo. Aquí no se cambia ningún rojo. Se pone al lado lo
que pasó.

### Qué dicen 45 años de caudal

`tools.backtest_rios` cruza el caudal diario de 22 estaciones con rojo publicado
([CAMELS-PE](https://zenodo.org/records/21195425), 1981 a 2025) con los desbordes de la memoria de desastres.

**Primero, un placebo.** Se compara el caudal en la fecha de cada desborde con el de esa misma fecha en otros años. Si el
río de la estación no venía más alto de lo normal, el desborde fue en otro tramo o en un afluente. Once estaciones pasan la
prueba. Cuatro no: Huatiapa (0,49, donde el azar da 0,50), Puente Breña (0,51), Sayán (0,46) y La Capilla (0,64). Siete tienen
menos de cuatro desbordes con caudal y no se juzgan. Con 15 pruebas al 5 % se espera casi un falso positivo.

**Después, las crecidas.** En las once, 1.821 crecidas independientes llegaron al 30 % del rojo:

| Caudal, media del día | Crecidas | Con registro de desborde |
|---|---|---|
| 30 % a 50 % del rojo | 864 | 8 (1 %) |
| 50 % a 70 % del rojo | 450 | 8 (2 %) |
| 70 % a 85 % del rojo | 200 | 8 (4 %) |
| 85 % a 100 % del rojo | 129 | 15 (12 %) |
| 100 % a 125 % del rojo | 98 | 16 (16 %) |
| 125 % a 150 % del rojo | 42 | 8 (19 %) |
| Más de 150 % del rojo | 38 | 9 (24 %) |

Dos cosas a la vez, y las dos importan:

- **Por debajo del rojo también se desborda.** 39 de los 72 desbordes registrados ocurrieron con la media del día por debajo
  del rojo. Parte se explica porque el pico de unas horas es mayor que la media.
- **Pasar el rojo no siempre deja registro.** Lo dejaron 33 de 178. Eso no prueba que en las otras 145 el río no se
  desbordara: nadie lo anotó.

En El Tigre, la única con más de 20 registros, se ajustó una curva con los años anteriores a un corte y se probó con los
siguientes. Ordena mejor las crecidas que el rojo usado como sí o no: 0,78 a 0,83 contra 0,62 a 0,66, en cuatro cortes. Como
probabilidad gana poco (Brier de 0,107 contra 0,109 y 0,113 de una tasa fija). Por eso **no se publica un umbral propio**: se
publican los conteos.

### Los casos con fecha

`data/rios/casos.json` reúne crecidas recientes con la medida de la estación, el día, el lugar y dos fuentes: la de la medida
y la del desborde. Se buscaron por crecida, por desborde y por avisos, y una segunda lectura independiente abrió cada enlace.

- **Tres respuestas, no dos.** Sí, no (lo dijo una autoridad) y sin saberse. De las 173 crecidas que la primera
  lectura dejó sin desborde confirmado, 19 sí lo tuvieron. Por eso el silencio nunca cuenta como un no.
- **Solo el mismo tramo pone el número.** Un desborde aguas arriba o a cientos de kilómetros se lista y no cuenta.
- **Una crecida se cuenta una vez, y vale su primera agua.** Los casos con una semana o menos entre ellos son la misma. Un
  desborde que sigue a un nivel mayor de esa semana no pone el número: en Puchaca hubo desborde con 3,5 m el 10 de diciembre
  de 2026, pero tres días antes el río ya se había salido con 4,5 m.
- **Si hubo desborde con menos que el rojo, eso va primero.** Pasó en tres estaciones:

  | Estación | Se desbordó con | Rojo | Qué pasó |
  |---|---|---|---|
  | El Tigre | 953,99 m³/s, 9 mar 2023 | 1.000 | Unas 600 viviendas de Tumbes. Un diario lo atribuye a una compuerta que no funcionó |
  | Tambogrande | 1.249 m³/s, 14 mar 2023 | 1.600 | Unas 300 viviendas, a las 2 de la madrugada |
  | Tumilaca | 42,51 m³/s, 20 ene 2024 | 50 | Malecón y carretera de Moquegua |

- **El cauce cambia.** Donde se dragó después de los casos, se dice. En la ciudad de Piura se saca sedimento desde setiembre
  de 2026: los umbrales publicados (1.700 en 2017, 1.900 en 2019, 1.800 en 2023) son todos anteriores.

Lo que nunca se escribe: que el rojo se puede ignorar, que por debajo no hay peligro, o que un cruce sin noticia fue una
falsa alarma.

### Límites de los ríos

- Se buscaron sobre todo crecidas que llegaron al rojo. Que falte un desborde con menos agua no quiere decir que no lo haya.
- La medida de un caso es la que se publicó, que no siempre es la de la hora en que el agua salió.
- Muchos casos pasan el rojo por muy poco. Un caudal medido tiene un error de 10 % o más: 407 contra 400 es un empate.
- Un número por estación dice poco de 100 km de río. La ciudad y las chacras no se inundan con lo mismo.
- Los rojos salen del documento más nuevo que se halló, con su fecha. El SENAMHI los revisa cada año y no publica una tabla
  vigente. Los de los PDF del SENAMHI se leyeron con un lector de páginas y falta que una persona los vea.
- La tabla de la ANA (`snirh.ana.gob.pe`) se leyó de una copia: el enlace no abre desde fuera del Perú.
- La capa en vivo del SENAMHI no tiene Sánchez Cerro ni Tambogrande, donde vive más gente.

## Rehacerlo

```bash
cd python && pip install -r requirements-estaciones.txt
python -m enso.estaciones.revisa --archivo ../archivo --salida pluviometros.json     # la corrida diaria
python -m enso.estaciones.rios --salida desbordes.json                               # sin red
python -m tools.ajusta_estaciones colombia --desde 2025-10-15 --hasta 2026-12-20 --salida co.npz   # unos 11 GB
python -m tools.ajusta_estaciones peru --archivo ../archivo --hasta 2026-12-23 --salida pe.npz
python -m tools.ajusta_estaciones ajusta --colombia co.npz --peru pe.npz
python -m tools.ajusta_estaciones prueba --colombia co.npz --salida backtest.json    # la tabla de «Los cortes»
python -m tools.backtest_rios --camels CAMELS-PE --eventos eventos.csv               # data/rios/historial.json
```

**Agregar un caso.** Una fila en `data/rios/casos.json` con sus dos enlaces. Si no se sabe si el río se desbordó, `sin_dato`,
sin lugar ni fuente. `rios.py` rechaza lo que no cumpla y las pruebas corren en el PR.

## Decision red team

### D1. Suma de sorpresas con vecinas y satélite

Alternativas: una regla publicada (De Vos o GSDR-QC) y una cadena de Markov oculta. Cifras arriba.

1. Los cortes podrían valer solo en Colombia. `Trade-off T18:` se rehacen con un año de archivo peruano.
2. La prueba podría elegir a los sanos con el mismo método que evalúa. `Fixed:` pasó en la primera versión; ahora los elige
   un criterio que no mira la suma (`tools.ajusta_estaciones.sanas`).
3. La fuente podría publicar ceros en todo el país. `Fixed:` `test_si_la_fuente_publica_ceros_en_todo_el_pais_se_dice`
   falló antes de comparar la red con el satélite.
4. Dos aparatos con el mismo nombre podrían mezclarse. `Fixed:` `test_reparte_recupera_a_quien_pertenece_cada_valor`.
5. Podría señalar a quien opera la estación. `Fixed:` el texto duda del cero y muestra sus pruebas
   (`test_los_textos_dudan_del_cero_y_no_acusan`). `Gap:` falta saber qué sitios son estaciones de río sin pluviómetro.

### D2. Conteos y casos con fecha, sin umbral propio

Alternativas: publicar una curva de probabilidad por estación, y publicar un «nivel real» único.

1. Alguien podría leer que el rojo exagera y no evacuar. `Fixed:` el rojo va siempre en el texto y las frases prohibidas
   tienen prueba (`test_ningun_texto_invita_a_confiarse`).
2. El silencio podría contarse como «no se desbordó». `Fixed:` tercera respuesta, y
   `test_las_crecidas_en_rojo_se_cuentan_con_tres_respuestas`.
3. Los desbordes podrían venir de otro tramo, o de una crecida mayor de días antes. `Fixed:` placebo en el estudio, campo
   `tramo` en los casos y `test_un_desborde_despues_de_otro_mayor_no_dice_con_cuanta_agua_empieza`. La regla salió de releer
   uno por uno los cinco casos que quedaban bajo el rojo: dos no se sostenían.
4. La media del día queda por debajo del pico. `Trade-off T19:` se dice en cada texto que la usa.
5. Los casos envejecen: el cauce cambia y nadie agrega los nuevos. `Trade-off T20:` se cargan a mano, y el documento dice
   hasta qué fecha llegan.
