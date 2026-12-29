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
- [Ríos](#ríos): [no hay un solo rojo](#no-hay-un-solo-rojo), [qué dicen 45 años](#qué-dicen-45-años-de-caudal),
  [los casos](#los-casos-con-fecha), [límites](#límites-de-los-ríos)
- [Rehacerlo](#rehacerlo)
- [Decision red team](#decision-red-team)

## Pluviómetros

### La idea

La lluvia de un día en un punto se parece a la de sus vecinas y a la que ve el satélite. De ahí sale la probabilidad de que
ese día el pluviómetro midiera algo. Un día seco con probabilidad alta sorprende, pero uno solo no dice nada: en los Andes,
un pluviómetro sano marca cero muchos días en que sus vecinas tienen lluvia. Varios seguidos ya no se explican por azar.

Solo cuentan los días en que lo más probable era que lloviera (probabilidad de 0,5 o más). Con muchos días de lluvia poco
probable también se llega a una suma alta, y eso no prueba nada: es la estación seca.

El control suma esas sorpresas desde la última lluvia que el aparato registró. Es la prueba secuencial de Wald, la que se
usa en control de calidad cuando los datos llegan de a uno. Un día con lluvia propia la vuelve a cero. Un día sin dato no
suma ni resta: un hueco no es un cero.

| Estado | Qué quiere decir |
|---|---|
| `cero_dudoso` | La suma pasó de 14, o pasó de 8 y el otro aparato del mismo sitio midió 1 mm o más dos días en que este marcó cero |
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
  mismas coordenadas. La suma de 7 días sí trae el código, y es exacta: donde hay un solo aparato cuadra en 5.697 de 5.697
  semanas. Con ella se sabe de quién es cada valor. Si ningún reparto cuadra, los del sitio no se guardan.
- **Solo duran 15 días.** Por eso se archivan.

**Quién es cada aparato lo dice un registro propio** (`aparatos.csv`), no lo que llegó esa noche. A uno conocido se le
reconoce por su código y su lugar; si llega sin código, o con uno que traen dos series, por ser el único de ese lugar. Uno
nuevo en un lugar nuevo entra enseguida. Esperan tres noches un código nuevo en un lugar conocido, uno nuevo a menos de 2 km
de un aparato que esa noche falta, y uno conocido que aparece en otro lugar. Al entrar trae solo los días que no estaban
guardados en su lugar, así ninguno se cuenta dos veces. Si pasa con muchos a la vez, no entra ninguno: cambió la fuente, no
los aparatos.

### Los cortes

Salen de trabar a propósito pluviómetros sanos, no de una fórmula. El Perú tiene 15 días de datos, así que la prueba larga
se hizo con 668 pluviómetros del IDEAM de Colombia, del 15 de octubre de 2025 al 20 de diciembre de 2026. En cinco tramos de
75 días se trabó en cero uno de cada doce sanos, y los coeficientes nunca vieron el tramo de prueba. Corre el mismo código
que la revisión diaria. Cada cifra lleva su intervalo del 95 %, que remuestrea aparatos enteros. Todo sale de
`tools.prueba_estaciones` y queda en [`prueba-pluviometros.json`](estaciones/prueba-pluviometros.json).

**¿Qué es un pluviómetro sano?** De eso depende la tasa de falsos, y no hay una respuesta única. Por eso van tres, de más a
menos exigente. Todas piden 60 días con dato en el tramo de 75.

*Registró al menos 60 % de los días de lluvia esperados en 14 meses, y algo en cada quincena del tramo.* 1.674 tramos sanos
de 535 aparatos y 266 fallas. Deja fuera los valles secos y las averías: da la tasa más baja.

| Corte | Sanos señalados en 75 días | Hallados a los 7 días | Hallados a los 15 días | Hallados a los 30 días | Hallados a los 50 días |
|---|---|---|---|---|---|
| 6 | 6,6 % (5,1 a 8,1) | 63,5 % (57,6 a 69,5) | 90,2 % (86,7 a 93,7) | 97,4 % (95 a 99,3) | 98,9 % (96,9 a 100) |
| 8 | 3,9 % (2,8 a 5,2) | 46,2 % (40 a 52,9) | 80,1 % (75,1 a 84,7) | 94 % (90,7 a 97) | 98,1 % (96 a 99,6) |
| 10 | 2,8 % (1,8 a 3,9) | 30,8 % (25,1 a 36,8) | 73,3 % (67,8 a 78,6) | 90,2 % (86 a 93,8) | 96,2 % (93,6 a 98,5) |
| 12 | 2 % (1,1 a 3) | 18,4 % (13,7 a 23,7) | 62,8 % (56,3 a 68,8) | 85,7 % (81,1 a 90) | 94,4 % (90,9 a 97,4) |
| 14 | 1,4 % (0,7 a 2,1) | 9,4 % (5,7 a 13,6) | 54,5 % (47,8 a 61,1) | 80,5 % (75,4 a 85,4) | 92,5 % (88,7 a 95,8) |
| 16 | 1 % (0,5 a 1,7) | 4,5 % (2 a 7,4) | 44,7 % (38,6 a 51) | 74,8 % (68,7 a 80,8) | 90,6 % (86,6 a 94,1) |

*Solo lo primero: 60 % de los días de lluvia esperados.* 1.838 tramos sanos de 540 aparatos y 292 fallas. Deja entrar
averías reales de unas semanas.

| Corte | Sanos señalados en 75 días | Hallados a los 7 días | Hallados a los 15 días | Hallados a los 30 días | Hallados a los 50 días |
|---|---|---|---|---|---|
| 6 | 10,2 % (8,5 a 12) | 61 % (55,1 a 66,8) | 86 % (81,8 a 90,1) | 93,2 % (90 a 96) | 97,9 % (96,2 a 99,3) |
| 8 | 7,6 % (6 a 9,2) | 47,9 % (42,4 a 53,8) | 81,2 % (76,5 a 85,9) | 91,1 % (87,5 a 94,4) | 97,3 % (95,2 a 99) |
| 10 | 6 % (4,7 a 7,4) | 33,2 % (27,8 a 39,2) | 72,6 % (67,2 a 78,4) | 87,3 % (83,2 a 91,3) | 95,9 % (93,5 a 98) |
| 12 | 5,2 % (4 a 6,5) | 19,9 % (15,4 a 24,7) | 63 % (57,2 a 68,6) | 83,2 % (78,4 a 87,8) | 94,9 % (92,1 a 97,4) |
| 14 | 4,2 % (3,2 a 5,4) | 9,6 % (6,2 a 13,2) | 54,5 % (48,4 a 60,8) | 79,1 % (73,9 a 83,9) | 91,4 % (87,8 a 94,7) |
| 16 | 3,5 % (2,5 a 4,5) | 4,8 % (2,4 a 7,7) | 46,6 % (40,6 a 53) | 76,7 % (71,3 a 81,6) | 88,7 % (84,5 a 92,4) |

*Todos los que reportan.* 2.119 tramos sanos de 623 aparatos y 336 fallas. Aquí están también los malogrados: es el techo,
como si ninguno lo estuviera.

| Corte | Sanos señalados en 75 días | Hallados a los 7 días | Hallados a los 15 días | Hallados a los 30 días | Hallados a los 50 días |
|---|---|---|---|---|---|
| 6 | 19,6 % (17,2 a 22,3) | 62,8 % (57,6 a 68) | 86,6 % (82,8 a 90,3) | 94 % (91,4 a 96,4) | 98,2 % (96,7 a 99,4) |
| 8 | 16,5 % (14,2 a 19) | 47,3 % (41,9 a 52,9) | 78,9 % (74,4 a 83,3) | 91,4 % (88 a 94,2) | 97 % (95,1 a 98,8) |
| 10 | 14,6 % (12,4 a 17) | 32,1 % (26,7 a 37,5) | 68,8 % (63,5 a 73,9) | 87,5 % (83,7 a 90,9) | 95,5 % (93,2 a 97,6) |
| 12 | 13,3 % (11,2 a 15,7) | 20,8 % (15,9 a 25,6) | 61,9 % (56,4 a 67,6) | 82,1 % (77,6 a 86,5) | 91,7 % (88,4 a 94,6) |
| 14 | 12,3 % (10,3 a 14,6) | 14 % (9,8 a 18,4) | 53,3 % (48 a 58,8) | 77,1 % (72,3 a 81,8) | 89 % (85,3 a 92,3) |
| 16 | 11,4 % (9,5 a 13,7) | 10,7 % (7 a 14,8) | 45,5 % (40,2 a 51) | 74,1 % (69 a 79,2) | 87,8 % (84,1 a 91,3) |

Es decir: en 75 días, el control señala por error entre 1,4 % y 4,2 % de los aparatos que miden bien, y en total 12,3 % de
los que reportan, malogrados incluidos. Halla 8 de cada 10 trabados en un mes. Uno que se trabó hace una semana casi nunca se
ve.

**Los cortes se eligieron mirando estos mismos tramos.** Para saber cuánto ayuda eso, se eligió el corte con cuatro tramos y
se probó en el quinto, cinco veces, con la meta de no pasar de 2 % en la primera tabla. Salieron cortes de 11,5 a 13, y en
el tramo que no se había usado señalaron 2 % (1,2 a 2,9). El de 14 es más exigente que todos ellos. La probabilidad mínima
de 0,5 también se eligió con estos datos, y esta prueba no mide cuánto ayudó: la tasa real puede ser algo mayor (T319).

**Con fallas reales, sin inyectar nada.** Hubo 282 rachas de 147 aparatos que pasaron de 14 y en las que después se esperaba
lluvia; otras 7 no se pueden juzgar. En los 14 días siguientes debieron registrarla 2.352 veces y lo hicieron 410. El 7,8 %
(4,5 a 11,4) volvió a medir con normalidad. Con el corte de 8 fueron 475 rachas y 10 sin juzgar, 3.900 esperadas y 994
registradas, y volvió el 14,3 % (10,8 a 18,3).

**Los más secos.** Son 46 aparatos que miden bien donde llueve menos: tuvieron lluvia el 40 % de los días. En 14 meses, 7
pasaron alguna vez de 8, el 15,2 % (6,5 a 26,1), y 1 pasó de 14, el 2,2 % (0 a 6,5). La costa peruana es mucho más seca que
esos sitios: ahí esta prueba no dice nada.

En las dos, cada día se juzga con coeficientes que no vieron ese día ni los 15 de cada lado.

**¿Sirve en el Perú lo aprendido en Colombia?** Los coeficientes colombianos, sin ver un dato peruano, pierden 0,432 en el
Perú; los propios, 0,427. Los que se usan se ajustan con los dos países, con el mismo peso.

**Predicho contra ocurrido.** Cada día se anota en la bitácora lo que se señaló, y no se reescribe. A los 14 días se
compara con lo que el aparato registró después. El resultado va en `seguimiento`. Un aparato sano daría una razón cercana a
1; en Colombia los señalados dieron 0,17 (0,13 a 0,22).

### Lo que se probó y se dejó

Dos reglas publicadas, con los mismos tramos y fallas que la primera tabla:

| Regla | Sanos señalados | Hallados a los 15 días | 30 | 50 |
|---|---|---|---|---|
| Adaptada de De Vos y otros (2019): 50 km, 3 vecinas y 6 días | 1 % (0,5 a 1,5) | 35 % | 60,2 % | 75,9 % |
| La misma con 3 días | 5,5 % (4,2 a 6,8) | 66,5 % | 80,1 % | 84,2 % |
| Adaptada de GSDR-QC, racha seca | 0,4 % (0,1 a 0,7) | 18,8 % | 25,6 % | 32,3 % |

La de De Vos es para estaciones de aficionados: usa intervalos de 5 minutos y cinco vecinas a menos de 10 km. Aquí se pasó a
días y a 50 km, así que su resultado habla de esta adaptación, no de la original. Aun así pide tres vecinas a menos de 50 km,
que buena parte del Perú no tiene. La de GSDR-QC también es una adaptación, y su resultado habla de ella. Cambia, entre otras
cosas, en cuatro: usa 7 vecinas y no las 10 más cercanas, no les pide tres años en común ni que se parezcan, llama mojado a
un día de 1 mm y no a cualquiera con lluvia, y acepta 12 de los 15 días en vez de pedir los 15.

Otras rutas se probaron una vez, al elegir, y su código no se guardó, así que no se dice cuánto acertaron. Una cadena de Markov
oculta y unos árboles potenciados se dejaron porque son más difíciles de explicar. La lluvia del satélite GOES-19, porque
bajarla pesa ocho veces más que la de CMORPH2.

### Si la fuente cambia

Las pruebas repiten sobre las 31 capas los cambios de formato que `tools.deriva_tablero` hace con las fuentes del tablero:
33 en total. Ninguno pasa callado. Además:

- **Ceros en todo el país.** Las vecinas no lo ven, porque también están en cero, y el error del modelo incluso baja. Lo
  descubre el satélite solo: compara cuántas estaciones registraron lluvia con cuántas haría esperar. En los días claros de
  Colombia esa razón fue de 0,29 a 1,34 por día y de 0,72 a 0,97 por quincena; en los 14 del Perú, de 0,92 a 1,23 y 1,09. Son
  los mismos días con que se ajustó el modelo, así que con días nuevos puede variar más. Un día fuera de 0,25 a 2,2 no cuenta
  (de menos, se mira solo donde el satélite vio lluvia clara), y si la quincena sale de 0,6 a 1,4 se avisa. Si llueve en
  pocos sitios, un día en ceros puede pasar: solo baja las sospechas.
- **Códigos o coordenadas cambiados.** Es la falla más cara: la red entera se guardaría otra vez con otro nombre, y cada
  copia, a 0 km, le daría la razón al aparato trabado. Se simularon 19 noches malas: sin códigos, en minúsculas, cortados,
  con prefijo o corridos; coordenadas con menos decimales; capas que faltan, media red, otro inventario. En las 19, tras una
  noche mala y una buena el archivo es el mismo que tras dos buenas. En 15 se sigue a cada aparato por su lugar, y la misma
  noche se guardan de 284 a 539 de los 539 valores nuevos. En las otras 4 no se guarda ninguno y la corrida falla: como cada
  día sigue 15 en línea, hay dos semanas para mirar. También se repitieron todas con la noche mala justo cuando un aparato
  aparecía por primera vez.
- **Se lee mientras el SENAMHI cambia sus archivos.** Los rehace mientras uno lee: el 28 de diciembre de 2026, a las 10:56
  de Lima, 17 de las 31 capas no existían en una lectura, y 13 segundos después 16 ya estaban, con lo mismo de antes. Y cada
  mañana pone el día nuevo en la capa 1 y corre las demás. Por eso se lee todo dos veces, con un minuto en medio, y solo se
  usa si las dos lecturas dicen lo mismo. Si no, se sigue leyendo, hasta ocho veces. A la tercera lectura igual se acepta que
  falte una capa. Si nunca hay dos iguales, esa noche no se guarda nada y la corrida falla.
- **El cambio se queda a medio camino más de un minuto.** Las dos lecturas son iguales, y unas capas son de hoy y otras de ayer.
  Una capa entra solo si algo prueba cuál es su día:

  1. Trae lo mismo que el archivo.
  2. Las sumas de 7 días dicen que se leyó junto a otras que en su mayoría traen lo mismo que el archivo. Si cuadran las de todas
     las semanas, entran todas.
  3. Se ve que ya no es la de ayer. Es distinta de la del día de detrás y de todos los más viejos, guardados o de esa misma
     lectura, y ninguna suma lo contradice.

  Por las dos últimas entra también el día que el SENAMHI corrigió, así que uno que quedó mal se arregla solo. Si la capa casi no
  trae lluvia, la tercera no vale: un día seco se parece a cualquier otro, y borraría uno con lluvia.

  Las demás esperan a la noche siguiente. Si el archivo contradice a más capas de las que confirma, la fecha no es de fiar y no
  entra ninguna. Si son tantas unas como otras, entran solo si cuadran todas las sumas. Para comparar cuentan los pluviómetros con lluvia en la capa o en el archivo, no solo en los dos: en días secos casi
  no hay con lluvia en los dos, y lo guardado se podía borrar. En un sitio con dos aparatos, la semana que no da la suma no
  sirve para repartir. La misma falla, en 9 formas, 20 noches seguidas y con lluvia en la mitad de los pluviómetros, no dejó
  ningún valor en otro día.

  También se probó con meses inventados en 300 sitios reales, con muchas más fallas de las que cabe esperar. En los «secos», el
  cambio se queda a medio camino en 6 de cada 10 noches. En los de «todo a la vez», además el SENAMHI para unos días, faltan
  archivos o todas las sumas, un día sale en cero y se corrige después, y hay noches sin corrida. Se cuentan los meses que, tras
  dos noches buenas, terminan con algún valor en otro día, con un día incompleto o sin el último:

  | Cómo fueron los meses | Código del 25 (`93e6623a`) | Regla que leyó la séptima revisión (`b88ec84b`) | Esta |
  |---|---|---|---|
  | Siempre secos: 2 de cada 100 con lluvia | 20 de 20 | 0 de 20 | 0 de 40 |
  | Secos a ratos | 11 de 20 | 0 de 20 | 0 de 40 |
  | Todo a la vez, lluviosos | 1 de 20 | 11 de 20 | 0 de 40 |
  | Todo a la vez, siempre secos | 13 de 20 | 13 de 20 | 0 de 40 |
  | Todo a la vez, secos a ratos | 3 de 20 | 10 de 20 | 0 de 40 |

  Las dos primeras columnas son de los meses 100 a 119. La última es de los meses 500 a 539, que nadie miró hasta tener la regla
  escrita: con los anteriores se eligió, y en ellos aparecieron siete casos nuevos, cada uno ya con su prueba. Son meses
  inventados, y cero no es nunca: 0 de 40 admite hasta 8,8 %, y 0 de los 200 juntos, hasta 1,8 % (intervalo exacto del 95 %).
  No se cuentan los días que nadie pudo leer, porque el SENAMHI pasa más de dos semanas sin publicar y al volver ya no están.
  Se repite con `MESES=500:540 python -m pytest tests/test_estaciones_noches.py -k "mes_seco or mes_con_todo"`.
- **El SENAMHI cambia para siempre su forma de sumar la semana.** Los días dejan de dar la suma y esperan, hasta que alguien
  corrija el lector: no se distingue de una lectura a medias. Las capas crudas duran 90 días y se vuelven a leer, así que no se
  pierde ninguno (T309).
- **Una capa desaparece.** Pasó de verdad: el mismo 28 de diciembre el servidor contestó durante todo el día, al menos hasta las 17:53, que no hallaba el
  archivo de una de las 16 sumas. La revisión lo anotó con lo que dijo el servidor, y guardó 1.747 valores con las demás.
- **Otra unidad.** Lo descubre el archivo: ningún día coincide con lo guardado.
- **Nadie corre la revisión, o avisa y nadie mira.** Un vigilante abre un issue (`.github/scripts/estaciones-vigila.cjs`).

### Límites de los pluviómetros

- No ve a un aparato que mide de menos, ni a uno que marca 0,1 mm cada tanto: solo al que marca cero (T303).
- En la costa seca casi todos quedan en `sin_prueba`. Es la respuesta correcta: no hay con qué juzgarlos.
- Las 38 estaciones automáticas por hora sin estación diaria a menos de 1 km no se juzgan.
- No sabe si el sitio es una estación de río sin pluviómetro. Por eso el texto dice lo que marca, no lo que tiene.
- Si un aparato cambia a la vez de código y de lugar, a más de 2 km, entra como uno nuevo, y los días que ya tenía quedan con
  los dos nombres. Pasa lo mismo si su código cambia de ida y vuelta varias noches. No se ha visto ninguno de los dos casos
  (T307).
- Uno que nadie conocía y llega sin código, o con el de otro, espera hasta traer el suyo, y puede perder los dos días más viejos.
- Si llovió en menos de 5 pluviómetros del país y falta la suma más reciente, el día nuevo espera, casi siempre una noche. Si no
  llega ninguna suma, un solo día así detiene el archivo aunque después llueva: lo destraba que lleguen las sumas o, a las 15
  noches, que ese día salga de línea, y entonces se pierde. En 30 noches sin sumas y con lluvia en 5 de cada 1.000, el archivo se
  atrasó hasta 24 y faltaron 14 días. Sale `capas_a_medias` cada noche, y las copias crudas duran 90 días. Se prefiere eso a
  guardar un día por otro (T309).
- Un día puede quedar una noche con la lluvia de otro si fallan varias cosas a la vez y casi no llovió. Con la regla de hoy no se
  halló ningún caso en 1.260 noches con el SENAMHI detenido de 2 a 4 días y a medio camino al volver, 252 de ellas sin ninguna
  suma (0 de 252 admite hasta 1,5 %); con la anterior, 8. No prueba que no exista: los revisores hallaron otro cada vez que buscaron (T309).
- Un día que el SENAMHI corrige se arregla la primera noche que llega completo. Hay tres excepciones, y en ellas queda lo primero
  que publicó: que en los 15 días que sigue en línea ninguna noche llegue completa; que llueva tan poco que ningún otro día
  confirme la fecha; o que corrija el día y no la suma de la semana. En esta última los días nuevos también esperan, hasta 14
  noches, y el aviso `sumas_no_cuadran` lo dice. En los meses inventados las sumas siempre se rehacen con el día. Del 24 al 28 de diciembre de 2026 no corrigió ninguno de los 5.301 valores que
  seguían en línea, así que esto solo se ha visto en pruebas.
- Los cortes salen de Colombia. Con un año de archivo peruano se rehacen (T319).
- `Gap:` `tools/ajusta_estaciones.py` toma las lecturas del IDEAM como hora de Colombia, y hasta el 23 de julio de 2026 venían en UTC ([cómo se
  supo](tablero/prospectiva.md)). En esos nueve meses, el satélite y el pluviómetro miraban 24 horas corridas en cinco. El 29 de diciembre se midió cuánto pesa,
  rehaciendo todo con la hora vieja y con la buena: la correlación con el satélite sube de 0,43 a 0,46 en esos meses, la probabilidad de cada día en el Perú cambia
  0,5 puntos en promedio frente al modelo publicado, y ningún aparato peruano cambiaba de estado el 27 de diciembre. Con el corte de 14, los sanos señalados quedan
  en 1,5 % (era 1,4 %) y los trabados hallados en 30 días, en 85 % (era 81 %), dentro de los intervalos de arriba. Por eso los cortes y el modelo no se tocan. La herramienta
  se corrige cuando se rehaga el ajuste (T319).
- Si varias vecinas se traban juntas, se tapan entre sí. Queda el satélite.
- La regla del aparato gemelo no está en esas tasas, porque Colombia no tiene gemelos. En las capas del Perú, de 180 días en
  que un gemelo midió 1 mm o más, el otro marcó cero 32 (18 %). Dos días así son comunes y solos no prueban nada: por eso la
  regla solo adelanta a quien ya está en observación.

## Ríos

El rojo es, según el estudio del SENAMHI de 2018, [el nivel en que el río se
desborda](https://www.senamhi.gob.pe/load/file/01405SENA-2.pdf). El de [diciembre de
2023](https://www.senamhi.gob.pe/load/file/01403SENA-38.pdf) lo define como la capacidad máxima del cauce antes de
desbordar, dice que en caudal no debe tomarse como fijo y pide revisarlo. Lo que se mide es el nivel; el caudal sale de una
curva que cambia cuando el cauce cambia. Aquí no se cambia ningún rojo. Se pone al lado lo que pasó, y
una propuesta que avisa antes que el rojo de hoy.

### No hay un solo rojo

No se halló una tabla vigente con todos. Dos lectores buscaron por separado, y se comparó lo que trajo cada uno. Para cada
estación se guarda un rojo, con quién lo publica, quién lo cita, cuándo y el enlace, y los demás que siguen publicados. El
orden es:

1. El último que publica el propio SENAMHI, menos en tres estaciones de la selva (abajo se dice por qué). En el río Piura es su [nota del 2 de noviembre de
   2026](https://www.gob.pe/institucion/senamhi/noticias/1467344-senamhi-da-a-conocer-umbrales-de-inundacion-en-la-cuenca-del-rio-piura).
2. Si no hay, el último que la prensa le atribuye.
3. Si no hay, el de la ANA.

**Un rojo deja de valer si el SENAMHI lo contradice después**, al poner en rojo un caudal menor o en naranja uno mayor. Lo
vigila una prueba. También si una nota posterior le atribuye otro número. Pasó en seis:

| Estación | Ya no vale | Por qué | Se usa |
|---|---|---|---|
| Yonán | 720 (SENAMHI, 2022) | En marzo de 2026 puso en rojo 438 | 300 (ANA) |
| Sayán | 86 (SENAMHI, 2020) | En abril de 2022 puso en naranja 95,86 | 75 (ANA) |
| Tambogrande | 1.200 (SENAMHI, 2 nov 2026) | El 9 de diciembre de 2026 puso en naranja 1.274 | 1.600 (SENAMHI, citado por Andina) |
| Yurimaguas | 134,7 m s.n.m. (SENAMHI, 2022) | En marzo de 2026 puso en rojo 134,2 | 134,2 (SENAMHI, citado por Exitosa) |
| Ocoña | 580 (SENAMHI, ene 2024) | El 16 de febrero de 2025 la prensa [le atribuye 950](https://diarioelpueblo.com.pe/2025/02/16/rios-ocona-y-majes-en-alerta-roja-por-incremento-de-caudal/), y ocho días después da 748 en naranja | 950 (SENAMHI, citado por El Pueblo) |
| San Regis | 123,5 m s.n.m. (SENAMHI, 2014) | En marzo de 2025 puso en naranja [125,32](https://cdn.www.gob.pe/uploads/document/file/8493828/7043116-31mar2025_aviso_hidro1509.pdf), y en abril en rojo [125,77](https://cdn.www.gob.pe/uploads/document/file/8545811/7079600-07abr2025_aviso_hidro1773.pdf) | Ninguno: solo el color de cada aviso. Los dos se leen en boletines del MIMP que los repiten |

**En tres se usa el de la ANA aunque el SENAMHI publicó uno más bajo**, en 2013 o 2014: Contamana (131,2 m s.n.m.), Nauta
(122,5) y Requena (128,5). En enero de 2026 el SENAMHI puso en rojo Contamana con 132,62, Nauta con 123,99 y Requena con
129,25, según un [resumen del 4 de
febrero](https://cdn.www.gob.pe/uploads/document/file/9423451/7720408-resumen-diario-369-del-04-feb-2026.pdf). Los rojos de
la ANA son 132,62, 123,99 y 129,22: parece que hoy las dos usan el mismo. Los de antes se muestran al lado.

En 17 de las 55 estaciones con rojo se hallaron valores distintos. En Tambogrande la diferencia importa. El SENAMHI
publicó 1.200 m³/s el 2 de noviembre de 2026; el 9 de diciembre puso en naranja 1.274 y dijo que [el rojo es
1.600](https://andina.pe/agencia/noticia-alerta-rio-piura-supero-umbral-naranja-esta-tarde-y-sigue-aumentando-su-caudal-1103189.aspx).
La ciudad se inundó el 14 de marzo de 2023 con 1.249. Con 1.200 eso es rojo; con 1.600 es naranja.

**El rojo con que se compara es siempre de una autoridad.** Uno que no dice de quién es iría solo en la lista de otros. Hoy no
hay ninguno: el 950 de Ocoña parecía serlo, hasta que se halló la nota que dice que lo fija el SENAMHI. Tampoco entra el
criterio de una oficina. En Condorcerro, en marzo de 2022, el COER Áncash contaba [la emergencia desde
460](https://andina.pe/agencia/noticia-ancash-alerta-caudal-del-rio-santa-se-acerca-a-su-nivel-emergencia-885049.aspx), y el
rojo del SENAMHI que se halló es 620.

**Los boletines del SENAMHI no dicen «rojo».** Dicen «caudal crítico de inundación», o «nivel». En 12 de las 55 estaciones el
rojo sale de uno de ellos. Se toma como el rojo, y el texto lo avisa, porque quien abra el enlace no hallará esa palabra.

### Qué dicen 45 años de caudal

`tools.backtest_rios` cruza el caudal diario observado por el SENAMHI, 1981 a 2025
([CAMELS-PE](https://doi.org/10.5281/zenodo.21195425)), con los desbordes de la memoria de desastres. Entran las 24
estaciones con caudal en ese conjunto, rojo en m³/s y once años de datos o más.

**Primero, un placebo.** Se compara el caudal en la fecha de cada desborde con el de esa misma fecha en otros años. Doce
estaciones pasan la prueba. Cuatro no: Huatiapa (0,49, con 5), Puente Breña (0,51, con 10), Sayán (0,46, con 5) y La Capilla
(0,64, con 5); entre paréntesis, el percentil medio, donde el azar da 0,50, y con cuántos desbordes. Con tan pocos no se sabe
si es que se desbordó otro tramo o que faltan datos, así que quedan fuera de lo que sigue. Ocho tienen menos de cuatro
desbordes con caudal y no se juzgan. Con 16 pruebas al 5 % se espera casi un falso positivo.

**Después, las crecidas.** En las doce, 1.999 crecidas independientes llegaron al 30 % del rojo:

| Caudal, media del día | Crecidas | Con registro de desborde |
|---|---|---|
| 30 a 50 % del rojo | 963 | 9 (1 %) |
| 50 a 70 % del rojo | 490 | 10 (2 %) |
| 70 a 85 % del rojo | 212 | 7 (3 %) |
| 85 a 100 % del rojo | 137 | 15 (11 %) |
| 100 a 125 % del rojo | 109 | 17 (16 %) |
| 125 a 150 % del rojo | 46 | 7 (15 %) |
| Más de 150 % del rojo | 42 | 11 (26 %) |

Dos cosas a la vez, y las dos importan:

- **Por debajo del rojo también se desborda.** 41 de las 76 crecidas con registro ocurrieron con la media del día por debajo
  del rojo de hoy. Parte se explica porque el pico de unas horas es mayor que la media, y parte porque el rojo cambió.
- **Pasar el rojo no siempre deja registro.** Lo dejaron 35 de 197. Eso no prueba que en las otras 162 el río no se
  desbordara: nadie lo anotó.

En El Tigre, la única con más de 20 registros, se ajustó una curva con los años anteriores a un corte y se probó con los
siguientes. El caudal ordena mejor las crecidas que el rojo usado como sí o no: 0,78 a 0,83 contra 0,62 a 0,66. Cada corte
se probó con 70 a 123 crecidas y solo 10 a 16 registros, así que la ventaja es incierta: sus intervalos van de 0,02 a 0,308.
Como probabilidad, la curva no gana nada que se pueda distinguir del azar (Brier de 0,107 contra 0,109, con el intervalo a
los dos lados del cero). Los cuatro cortes comparten crecidas: no son cuatro pruebas independientes. Todo está en
[`historial.json`](../data/rios/historial.json). Por eso **no se publica una
probabilidad por río**: se publican los conteos, y una propuesta que avisa antes que él.

### Una propuesta que avisa antes que el rojo

El campo `propuesta` de cada estación es el **90 % del caudal con que el río se desborda**. Ese caudal es el rojo de hoy, o el
**menor medido en un desborde confirmado** en el mismo tramo, si fue menos. El margen va en los dos casos: el caudal de un
desborde se midió con el agua ya afuera. El rojo se muestra siempre y manda. La idea es la del Servicio Meteorológico de Estados
Unidos, que pone su nivel de inundación [donde el agua empieza a afectar vidas, bienes o
comercio](https://www.weather.gov/media/directives/010_pdfs/pd01009050curr.pdf).

| Estación | Rojo de hoy | Se desbordó con | Propuesta | Confianza |
|---|---|---|---|---|
| Tambogrande | 1.600 | 1.249 | 1.124,1 | media |
| El Tigre | 1.000 | 953,99 | 858,59 | media |
| Ocoña | 950 | 603,14 | 542,83 | media |
| Palmales | 800 | 531,1 | 477,99 | media |
| Los Molinos | 250 | 195,58 | 176,02 | media |
| La Capilla | 110 | 95 | 85,5 | baja |
| Tumilaca | 50 | 42,51 | 38,26 | media |

En m³/s. Otras 35 llevan el 90 % del rojo. Doce no llevan ninguna: su rojo es un nivel en metros, y el 90 % de una altura sobre
el mar no quiere decir nada.

**La confianza nunca es alta.** Es media si hay un desborde visto con menos agua que el rojo, o si avisar al 90 % halló en esa
estación desbordes que el rojo no: 11 estaciones. Las otras 31 la tienen baja. En 24 no se pudo comprobar. En cinco se comprobó y
no halló ninguno más: Racarumi, Yonán, Salinar, Santo Domingo y Letrayoc, con 20 avisos de más entre todas. Las otras dos tienen
algo en contra:

- **La Capilla:** sus desbordes registrados no coinciden con sus crecidas, y el de 95 llegó ocho días después de otro mayor, que
  pudo dañar la orilla.
- **Chosica (108):** la ANA dijo que en 2024 se desbordó con 80, sin dar el día y antes de limpiar el cauce. El 4 de abril de 2017
  salió en Ñaña un día en que el máximo fue 86,32, medido antes. Ninguno pone el número, y los dos dicen que 108 puede ser tarde.

**De dónde sale el 90 %.** `tools.umbrales_rios` comparó tres formas en los doce ríos de arriba: una parte fija del rojo, un
cuantil de los caudales con que ese río ya se desbordó, y el caudal que alcanza cada tantos años. Cada una aprendió con los años
anteriores a un corte y se contó en los siguientes. A igual número de avisos, las otras dos hallaron casi siempre menos que la
parte fija. El caudal de cada año y medio empata con ella. Se eligió la más simple de explicar.

| Se avisa desde | Desbordes registrados que halla, de 121 | Avisos | De esos avisos, o de los que se agregan, dejaron registro |
|---|---|---|---|
| Rojo | 34 | 197 | 18 % |
| 95 % del rojo | 39 | 241 | 11 % |
| **90 % del rojo** | **48** | **288** | **15 %** |
| 85 % del rojo | 49 | 334 | 11 % |
| 80 % del rojo | 51 | 391 | 9 % |

**Ningún umbral halla 46 de los 121:** llegaron sin que la estación pasara siquiera del 30 % del rojo. La tabla de tramos de más
arriba cuenta otra cosa, crecidas con registro, y por eso suma 76.

Al escoger la parte del rojo solo con los años anteriores a cada corte, sale 90 % en los cuatro. En los años siguientes, entre 12 y
15 de cada 100 avisos de más dejaron registro; de los del rojo, entre 12 y 14. Con todos los años juntos la diferencia es incierta:
va de 12 puntos menos a 4 más. Todo está en [`umbrales.json`](../data/rios/umbrales.json).

**Lo que cuesta donde manda un desborde visto.** Solo tres de las siete tienen caudal diario con que contarlo:

| Estación | Años | Avisos con el rojo | Avisos con la propuesta | Desbordes hallados |
|---|---|---|---|---|
| El Tigre | 42,8 | 35 | 57 | de 13 a 17, de 34 |
| La Capilla | 33,9 | 23 | 65 | 1 con los dos, de 5 |
| Ocoña | 17,5 | 0 | 12 | de 0 a 1, de 3 |

**Lo que esto no prueba:**

- **Que avise antes del desborde.** Avisa antes que el rojo de hoy. Cuántas horas antes no se sabe.
- El caudal es la media del día. Con datos por hora el rojo ya habría avisado en parte de esos 14, y la ventaja sería menor.
- El margen se midió con el rojo, no con los desbordes vistos, y en estos mismos ríos. En otros no se ha probado.
- Un desborde visto es casi siempre uno solo, y el cauce pudo cambiar después.
- **El agua puede salir antes en otro tramo.** Ocucaje, 48 km abajo de Los Molinos, se inundó con 170 y con 169,04.
- El SENAMHI publicó en 2022 valores aún más bajos para Tumilaca (20) y Puente Breña (480).

### Los casos con fecha

`data/rios/casos.json` reúne 175 crecidas con la medida de la estación, el día, el lugar y dos fuentes: la de la medida y
la del desborde. Se buscaron por crecida, por desborde y por avisos. Hubo cinco lecturas, cada una de lectores distintos que
abrieron los enlaces:

- La segunda cambió 42 de 266 crecidas, y la tercera, 57 de los 80 desbordes. Después un programa abrió cada página y buscó en
  ella el número, el lugar y el color; lo que no pudo confirmar lo leyó otro lector.
- Luego se buscó al revés, estación por estación: ¿qué desborde falta? Aparecieron 11.
- La cuarta preguntó dos cosas más: ¿qué color dio la autoridad ese día?, y ¿el agua ya había salido cuando se midió? Quitó
  además lo que las notas decían y su fuente no.
- La quinta fue al revés: de cada frase que se publica, a su página. Seis lectores hicieron 99 observaciones, otros seis
  trataron de rebatirlas, y quedaron 68; 17 cambiaban lo que entiende quien lee. Casi todas tenían una de tres causas: un
  desborde que constaba y el texto callaba, una medida de otro momento, y un «rojo» que su fuente llama de otra forma.

Reglas:

- **Dos respuestas: sí, y no se sabe.** De las 173 crecidas que la primera lectura dejó sin desborde confirmado, 19 sí lo
  tuvieron. Quedaban tres «no se desbordó», y ninguno se sostuvo al leerlos otra vez. Hay dos declaraciones publicadas, y
  tampoco sirven como «no». La [ANA](https://andina.pe/agencia/noticia-desbordes-el-rio-rimac-ana-asegura-riesgo-disminuyo-tras-trabajos-preventivos-1062547.aspx)
  dijo en febrero de 2026 que en 2025 el Rímac soportó más de 128 m³/s sin que pasara nada: es una frase sobre todo el río, sin
  día ni lugar.
  El [INDECI](https://andina.pe/agencia/noticia-alerta-ica-varias-viviendas-inundadas-deja-incremento-caudal-del-rio-ica-video-971794.aspx)
  dijo que el Ica «todavía» no se había desbordado, con la crecida en curso. Por eso `rios.py` rechaza las formas usuales de
  escribir «no se desbordó» en una nota. Otra forma de decirlo la tiene que ver una persona (T308).
- **Solo el mismo tramo pone el número:** hasta 50 km en línea recta de la estación, río arriba o río abajo, sin que entre
  otro río ni salga un canal grande. Lo demás no cuenta, y el texto lo nombra con su motivo: a cuántos kilómetros queda, que
  se atribuye a otro río, o que el dato es dudoso. También dice si se midió antes o después de que saliera el agua. Sin eso,
  «no se sabe» se leía como «no consta ninguno».
- **Solo una medida de la estación.** Si la fuente da el caudal del río sin nombrarla, la confianza baja y se dice. Un número
  redondo que da un alcalde no entra.
- **Una crecida se cuenta una vez.** Los casos con una semana o menos entre ellos son la misma. El número lo pone el desborde
  con menos agua, aunque días antes el río hubiera estado más alto. En marzo de 2017 el río Mala salió con más de 100 m³/s y una
  semana después volvió a inundar el terminal de Mala con 95: quien vive ahí se inundó con 95. El texto dice que antes había
  estado más alto, porque la orilla pudo quedar dañada.
- **En la selva cuenta aunque sea lento.** El SENAMHI de Loreto aclaró en marzo de 2017 que en Iquitos «[no existe desborde, sino
  inundación de desarrollo lento](https://www.actualidadambiental.pe/?p=43728)». Aquí se cuenta igual si el agua entró a casas,
  chacras o vías, porque la pregunta es desde qué nivel pasa.
- **El color de aquel día** que dio la autoridad se guarda (`declarado`), y si se sabe, el rojo que usaba entonces
  (`rojoEntonces`): en marzo de 2017 el COEN contaba Chosica como roja desde 100 m³/s, y hoy el rojo es 120. Una crecida
  cuenta como roja si llegó al rojo de hoy o si para la autoridad lo era ese día. Si llegó al rojo de hoy y la autoridad la
  tenía en un color más bajo, el texto también lo dice.

**Si hubo desborde con menos que el rojo, eso va primero.** Pasó en 8 estaciones:

| Estación | Se desbordó con | Rojo de hoy | Color que tenía ese día |
|---|---|---|---|
| Chosica (Rímac) | 80 m³/s, en 2024, según la ANA | 120 m³/s, según la ANA (leído el 24 dic 2026) | No consta |
| El Tigre (Tumbes) | 953,99 m³/s, 9 mar 2023: Tumbes (Bellavista, unas 600 viviendas) y cultivos | 1.000 m³/s, según el SENAMHI, citado por Correo (4 dic 2026) | Naranja, según el SENAMHI |
| La Capilla (Mala) | 95 m³/s, 17 mar 2017: Ciudad de Mala: terminal de buses | 110 m³/s, según el SENAMHI, que lo llama «caudal crítico de inundación» (8 jun 2022) | Rojo, según el COEN |
| Los Molinos (Ica) | 195,58 m³/s, 24 ene 2024: Casa Blanca (San José de Los Molinos): campos de cultivo | 250 m³/s, según la ANA (leído el 24 dic 2026) | Naranja, según el SENAMHI |
| Ocoña (Ocoña) | 603,14 m³/s, 18 ene 2024: El Huarangal (arroz) y Pueblo Viejo (cultivos), Camaná | 950 m³/s, según el SENAMHI, citado por El Pueblo (16 feb 2025) | Rojo, según el SENAMHI |
| Palmales (Zarumilla) | 531,1 m³/s, 20 nov 2026: Puerto Perú, Aguas Verdes: 135 personas trasladadas | 800 m³/s, según la ANA (leído el 24 dic 2026) | No consta |
| Tambogrande (Piura) | 1.249 m³/s, 14 mar 2023: Barrio Sur y otras zonas bajas de Tambogrande: unas 300 viviendas | 1.600 m³/s, según el SENAMHI, citado por Andina (9 dic 2026) | Naranja, según el SENAMHI |
| Tumilaca (Tumilaca) | 42,51 m³/s, 20 ene 2024: Distrito de Moquegua: malecón ribereño y carretera | 50 m³/s, según el SENAMHI (ene 2024) | Naranja, según el SENAMHI |

En Ocoña no es que el rojo estuviera mal puesto ese día: era 580, y la autoridad dio la alerta. El que subió después fue el rojo.

**A veces la medida no es del momento en que salió el agua**, y entonces no dice con cuánta empezó:

- Ya estaba afuera cuando se midió (`antes_de_la_medida`). No se puede decir que el río aguantó hasta el rojo. Pasa en 6
  estaciones: Amaru Mayu (Puerto Maldonado), Contamana, Corral Quemado, Lampa, Puchaca y Puente Unocolla.
- Salió horas o días después (`despues_de_la_medida`). Pasa en 3 estaciones: Puente Ramis, Puente Simón Rodríguez y Puerto
  Inca. En las dos últimas se midió con el río todavía subiendo. En el Ramis no consta: el SENAMHI dijo el 14 de marzo de 2025
  que lo del 12 era [el máximo de la temporada](https://www.gob.pe/institucion/senamhi/noticias/1126714-rios-de-la-region-hidrografica-del-titicaca-en-umbral-rojo),
  y en Huancané el agua salió tras las lluvias del 13, según el Indeci. De Chucaripo no consta el día.

**El cauce cambia.** Donde se dragó después de los casos, se dice. En la ciudad de Piura se saca sedimento desde setiembre
  de 2026, y en el Rímac se limpió en 2025.

Lo que nunca se escribe: que el rojo se puede ignorar, que por debajo no hay peligro, o que un cruce sin noticia fue una
falsa alarma.

### Límites de los ríos

- Las lecturas buscaron sobre todo crecidas que llegaron al rojo. La única búsqueda por debajo del rojo halló seis
  desbordes con menos agua, así que faltan más. Que no haya uno con menos agua no quiere decir que no haya ocurrido.
- La medida de un caso es la que se publicó, que no siempre es la de la hora en que el agua salió. Lo que se sabe de la hora, del
  día o de la estación va en la nota del caso, y la nota del que pone el número va en el texto.
- Muchos casos están muy cerca del rojo: 407 contra 400 es un empate. Un caudal no se mide, se calcula desde el nivel. En 500
  estaciones del Reino Unido, el ancho del intervalo del 95 % de ese cálculo fue de 10 a 397 % según el caudal, y lo peor es
  con el río bajo. Con caudal alto fue de menos de 40 % en más del 80 % de ellas ([Coxon y otros,
  2015](https://doi.org/10.1002/2014WR016532)). Si la diferencia con el rojo es de menos de 10 %, el texto lo dice: pasa en 6
  estaciones. Ese 10 % es lo mínimo. Las diferencias de La Capilla (14 %) y Tumilaca (15 %) también caben en el error de
  muchas estaciones.
- Un número por estación dice poco de 100 km de río. La ciudad y las chacras no se inundan con lo mismo, y una compuerta
  abierta o un dique roto cambian todo. El texto dice el lugar, no «el río».
- Los rojos que solo están en PDF de `www.senamhi.gob.pe` se leyeron con un lector de páginas, dos veces y por separado: ese
  servidor no responde a los programas. Falta que una persona los vea. Los del [informe de enero de
  2024](https://cdn.www.gob.pe/uploads/document/file/5777153/5131244-informe-n-01-2024_senamhi-dma-dhi-dam.pdf), once, sí se
  comprobaron en el texto del archivo.
- La tabla de la ANA se leyó el 24 de diciembre de 2026, y su copia está en
  [`rios.csv`](../data/tablero/fen-2026-12-24/tablas/rios.csv): el enlace no abre desde fuera del Perú. Tiene 47 de estas
  estaciones, siete con el nombre escrito de otra forma. En 42 su rojo está entre los que se comparan. En las otras cinco se muestra
  y no se usa: Corral Quemado, Tingo María, Picota y Yohoroco lo tienen en otra unidad que las medidas de los casos, y el de San
  Regis es menor que su naranja, y parece ser de río bajo.
- En Pucallpa hay dos estaciones. El rojo de 147 m s.n.m. es de [LPO
  Pucallpa](https://gestion.pe/peru/pucallpa-en-alerta-rio-ucayali-supera-el-umbral-rojo-y-advierten-de-posibles-inundaciones-noticia/).
  La otra, Pucallpa-COHIDRO, [estaba en naranja con
  147,58](https://cdn.www.gob.pe/uploads/document/file/9424210/7721015-02feb2026_aviso_hidro331.pdf): su escala parece otra,
  y sus medidas no se comparan con ese rojo.
- El detalle de cada aviso hidrológico del SENAMHI trae el rojo vigente. Leerlos daría la tabla que falta (T306).
- La capa en vivo del SENAMHI no tiene Sánchez Cerro ni Tambogrande, donde vive más gente.
- Las distancias son aproximadas, con los lugares de OpenStreetMap (ODbL).

## Rehacerlo

```bash
cd python && pip install -r requirements-estaciones.txt
python -m enso.estaciones.revisa --archivo ../archivo --salida pluviometros.json     # la corrida diaria
python -m enso.estaciones.revisa --archivo ../archivo --salida p.json --capas CAPAS --ahora 2026-12-25T02:15+00:00   # una noche ya pasada
python -m enso.estaciones.rios --salida desbordes.json                               # sin red
python -m tools.ajusta_estaciones colombia --desde 2025-10-15 --hasta 2026-12-20 --salida co.npz   # unos 11 GB
python -m tools.ajusta_estaciones peru --archivo ../archivo --hasta 2026-12-23 --salida pe.npz
python -m tools.ajusta_estaciones ajusta --colombia co.npz --peru pe.npz
python -m tools.prueba_estaciones --colombia co.npz --peru pe.npz                    # las tablas de «Los cortes»
python -m tools.backtest_rios --camels CAMELS-PE --eventos eventos.csv               # data/rios/historial.json
python -m tools.umbrales_rios --camels CAMELS-PE --eventos eventos.csv               # data/rios/umbrales.json
```

**Agregar un caso.** Una fila en `data/rios/casos.json` con sus dos enlaces. Si no se sabe si el río se desbordó, `sin_dato`,
sin lugar ni fuente. `rios.py` rechaza lo que no cumpla y las pruebas corren en el PR.

**Cambiar un rojo.** En `data/rios/estaciones.json`: el nuevo pasa a `rojo` y el anterior a `otros`. Después se corre
`tools.backtest_rios` y `tools.umbrales_rios`, porque los dos usan el rojo de hoy.

## Decision red team

### D1. Suma de sorpresas con vecinas y satélite

Alternativas: una regla publicada (De Vos o GSDR-QC) y una cadena de Markov oculta. Arriba está lo que se midió.

1. Los cortes podrían valer solo en Colombia. `Trade-off T319:` se rehacen con un año de archivo peruano.
2. La prueba podría elegir a los sanos con el mismo método que evalúa. `Fixed:` pasó en la primera versión; ahora los elige
   un criterio que no mira la suma (`tools.prueba_estaciones.sanas`), y se publican tres.
3. La fuente podría publicar ceros en todo el país. `Fixed:` `test_si_la_fuente_publica_ceros_en_todo_el_pais_se_dice`
   falló antes de comparar la red con el satélite.
4. Una temporada seca podría sumar sorpresas pequeñas hasta parecer una avería. `Fixed:` solo cuentan los días de
   probabilidad 0,5 o más. `Trade-off T304:` se tarda más en hallar una avería.
5. Podría señalar a quien opera la estación. `Fixed:` el texto duda del cero y muestra sus pruebas
   (`test_los_textos_dudan_del_cero_y_no_acusan`). `Gap:` falta saber qué sitios son estaciones de río sin pluviómetro.

### D2. Conteos y casos con fecha

Alternativas: publicar una curva de probabilidad por estación, y publicar un «nivel real» único.

1. Alguien podría leer que el rojo exagera y no evacuar. `Fixed:` el rojo va siempre en el texto, cada desborde confirmado
   dice que pudo empezar con menos, y las frases prohibidas tienen prueba (`test_ningun_texto_invita_a_confiarse`).
2. El silencio podría contarse como «no se desbordó». `Fixed:` no existe esa respuesta
   (`test_las_crecidas_en_rojo_se_cuentan_con_dos_respuestas`).
3. La medida de un desborde podría ser de otro tramo, o de horas después de que el agua salió. `Fixed:` placebo en el estudio,
   distancia en los casos y `test_una_medida_de_otro_momento_no_dice_con_cuanta_agua_se_desbordo`.
4. El rojo que se muestra podría ser viejo o de otra autoridad. `Fixed:` cada uno lleva quién y cuándo, el que se compara es
   de una autoridad (`test_un_rojo_que_no_dice_de_quien_es_no_se_usa_para_comparar_pero_se_muestra`), y se muestran los otros. `Trade-off T306:` nadie avisa cuando el
   SENAMHI cambia uno, ni comprueba que un enlace sea del medio que se cita: se revisan a mano. La media del día del estudio
   queda por debajo del pico: `Trade-off T301`.
5. Los casos envejecen: el cauce cambia y nadie agrega los nuevos. `Trade-off T302:` se cargan a mano, y el documento dice
   hasta qué fecha llegan.

### D6. Un umbral propio, más bajo que el rojo de hoy

Alternativas: un cuantil de los desbordes de cada río, y el caudal que alcanza cada tantos años. Arriba está lo que se midió.

1. Alguien podría leerlo como el umbral oficial. `Fixed:` va en otro campo, el documento dice que no es de la autoridad y siempre
   es más bajo que el rojo (`test_la_propuesta_siempre_es_mas_baja_que_el_rojo`).
2. Avisar con el caudal del desborde es avisar tarde. `Fixed:` lleva el mismo margen que el rojo
   (`test_la_propuesta_es_el_90_de_lo_que_desborda`). `Gap:` no se sabe cuántas horas da.
3. Avisar más puede cansar a quien recibe el aviso. `Trade-off T318:` en los doce ríos, un aviso más cada cuatro o cinco años por
   estación. En La Capilla son casi tres veces más y no hallan nada nuevo.
4. Un desborde viejo podría fijar un número que ya no vale. `Trade-off T318:` se muestra su fecha, y lo que se dijo sin día no
   pone el número y baja la confianza (`test_lo_que_se_dijo_sin_dia_no_pone_la_propuesta_y_le_quita_confianza`).
5. El 90 % podría salir de una sola estación, o de mirar el futuro. `Fixed:`
   `test_sin_ninguna_estacion_por_si_sola_se_pierde_lo_que_gana_el_90` y `test_lo_que_se_elige_no_mira_los_anios_de_la_prueba`.

### D3. Guardar la lluvia en su propia rama, y las capas crudas 90 días

El SENAMHI borra cada día a los 15 días. Lo ya leído (unos 160 kB por quincena, en CSV) queda para siempre en
`data-estaciones`; las 31 capas tal como llegaron, 90 días en un artefacto de la corrida.

Alternativas: sumar las capas a `data-archive`, y no guardar nada crudo.

1. En `data-archive`, si `observatory.yml` falla no se guarda la lluvia, y al revés. `Fixed:` cada una tiene su corrida y su
   vigilante.
2. Las capas crudas pesan unos 400 kB al día y nadie las lee. `Fixed:` van en un artefacto, no en git, y `--capas` las vuelve
   a leer (`test_volver_a_leer_la_copia_cruda_rehace_el_mismo_archivo`).
3. Un error del lector que se note después de 90 días ya no se puede corregir. `Trade-off T305:` comparar con lo ya guardado
   descubre un cambio de fecha o de unidad en la fuente, pero no un error del lector, que se repite igual cada noche.
4. Una corrida mala podría pisar lo bueno. `Fixed:` solo entra un día cuya fecha se confirmó (`test_estaciones_flujo.py` corre
   los pasos de la rama contra un repositorio de mentira), y solo de un aparato que el registro reconoce (D4).
5. La rama crece sin límite. `Does not apply:` unos 15 MB al año.

### D4. Un registro propio dice quién es cada aparato

Alternativas: no guardar la noche si faltan códigos, y guardar cada noche tal como llegó para resolver quién es quién recién al
calcular. La primera deja bien el archivo, pero pierde la noche entera: 0 de 539 valores nuevos en vez de 284 a 539. La segunda
no pierde nada, pero deja para cada lectura la misma duda, y quien baje el archivo tendría que resolverla otra vez.

1. Una noche sin códigos podría guardar la red dos veces. `Fixed:` a cada aparato se le sigue por su lugar
   (`test_tras_una_noche_mala_y_una_buena_el_archivo_es_el_de_siempre`, 19 noches malas).
2. El registro podría aprender de una noche mala. `Fixed:` si cambian muchos a la vez no entra ninguno, por más noches que pasen
   (`test_si_cambian_muchos_a_la_vez_no_entra_ninguno_aunque_pasen_las_noches`), y la primera noche no empieza un archivo sin
   códigos (`test_la_primera_noche_sin_codigos_falla_y_no_empieza_un_archivo_por_nombres`).
3. Un aparato que cambia de código de verdad podría quedar fuera o repetir días. `Fixed:` entra a la tercera noche, solo con los
   días que faltaban (`test_un_codigo_que_no_calza_espera_tres_noches_y_trae_solo_los_dias_que_no_estaban`). `Trade-off T307:` se
   ve tres días tarde, y su racha de ceros
   empieza otra vez: el código viejo puede seguir señalado hasta 15 días, y el nuevo no.
4. Un código repetido por error podría juntar la lluvia de dos aparatos. `Fixed:`
   `test_un_codigo_en_dos_lugares_no_mezcla_dos_aparatos`.
5. Uno que se muda lejos y cambia de código a la vez no se reconoce. `Trade-off T307:` haría falta una lista del SENAMHI que diga
   qué código reemplaza a cuál, y no se halló ninguna.

### D5. Leer dos veces, y que lo dudoso espere

Alternativas: leer una vez y descubrir después las capas de otro día, y pedir las 15 capas diarias en un solo pedido. La primera
era lo que había. Tres rondas de arreglos dejaron siempre algún caso, porque buscaba el efecto y no la causa: con los días casi
secos, dos lecturas distintas suman lo mismo. La segunda sí se puede, y tarda 4 segundos. Pero nada
asegura que el servidor abra los 15 archivos en el mismo instante, y si falta uno no devuelve ninguno: el 28 de diciembre no
habría llegado ninguna suma. Preguntarle la fecha de cada archivo no se puede: no la da.

1. El SENAMHI podría cambiar las capas entre un pedido y otro. `Fixed:` empezando en cada una de las 31 respuestas, en tres
   órdenes y a cinco velocidades, nunca salen juntas capas de antes y de después, ni se pierde la noche
   (`test_un_cambio_en_cualquier_momento_no_mezcla_dos_dias_ni_cuesta_la_noche`).
2. El cambio podría detenerse a medio camino más de lo que duran las dos lecturas. `Fixed:` una capa entra solo con prueba de
   su día (`test_un_mes_con_todo_lo_que_puede_fallar_no_deja_nada_mal`). `Trade-off T309:` si casi no llovió y faltan sumas, el
   día nuevo espera.
3. Algo podría cambiar en cada respuesta, y nunca habría dos iguales. `Fixed:` no cuentan el orden ni el número de las filas
   (`test_que_el_servidor_numere_u_ordene_distinto_las_filas_no_es_un_cambio`), y si aun así no paran, la corrida falla, dice
   cuáles y abre un issue la primera noche (`test_si_no_paran_de_cambiar_no_sale_nada_y_dice_cuales`).
4. Con el servidor lento, leer varias veces podría comerse el tiempo de la corrida. `Fixed:` pasados diez minutos, la lectura en
   curso es la última, y a un servidor que dos veces no da nada no se le insiste
   (`test_un_servidor_caido_o_lento_no_se_come_el_tiempo_de_la_corrida`).
5. Lo que espera, o la copia de una noche que falló, podría entrar después sin cuidado, o no entrar nunca. `Fixed:` la copia de
   una noche sin dos lecturas iguales lleva una marca y no se vuelve a leer
   (`test_la_copia_de_una_noche_en_que_no_paraban_de_cambiar_no_se_puede_leer`), y lo que espera entra con su prueba, también
   si corrige un día que quedó mal (`test_un_dia_que_quedo_mal_se_corrige_en_la_primera_noche_buena`). `Trade-off T309:` si las
   sumas cambian para siempre, hace falta que alguien corrija el lector antes de 90 días
   (`test_si_el_senamhi_suma_de_otra_forma_se_espera_a_corregir_el_lector_y_no_se_pierde_ningun_dia`).
   Antes entraban solas a la sexta noche, y si la falla era otra, entraban en el día equivocado.
