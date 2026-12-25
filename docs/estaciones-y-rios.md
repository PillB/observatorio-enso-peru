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
un pluviómetro sano marca cero uno de cada cinco días en que sus vecinas tienen lluvia. Varios seguidos ya no se explican
por azar.

Solo cuentan los días en que lo más probable era que lloviera (probabilidad de 0,5 o más). Con muchos días de lluvia poco
probable también se llega a una suma alta, y eso no prueba nada: es la estación seca.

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
75 días se trabó en cero uno de cada doce sanos, y los coeficientes nunca vieron el tramo de prueba. Corre el mismo código
que la revisión diaria. Cada cifra lleva su intervalo del 95 %, que remuestrea aparatos enteros. Todo sale de
`tools.prueba_estaciones` y queda en [`prueba-pluviometros.json`](estaciones/prueba-pluviometros.json).

**¿Qué es un pluviómetro sano?** De eso depende la tasa de falsos, y no hay una respuesta única. Por eso van dos.

*Registró lluvia en cada quincena.* 1.674 tramos sanos de 535 aparatos y 266 fallas. Deja fuera los valles secos de verdad:
da la tasa más baja.

| Corte | Sanos señalados en 75 días | Hallados a los 7 días | Hallados a los 15 días | Hallados a los 30 días | Hallados a los 50 días |
|---|---|---|---|---|---|
| 6 | 6,6 % (5,1 a 8,1) | 63,5 % (57,6 a 69,5) | 90,2 % (86,7 a 93,7) | 97,4 % (95 a 99,3) | 98,9 % (96,9 a 100) |
| 8 | 3,9 % (2,8 a 5,2) | 46,2 % (40 a 52,9) | 80,1 % (75,1 a 84,7) | 94 % (90,7 a 97) | 98,1 % (96 a 99,6) |
| 10 | 2,8 % (1,8 a 3,9) | 30,8 % (25,1 a 36,8) | 73,3 % (67,8 a 78,6) | 90,2 % (86 a 93,8) | 96,2 % (93,6 a 98,5) |
| 12 | 2 % (1,1 a 3) | 18,4 % (13,7 a 23,7) | 62,8 % (56,3 a 68,8) | 85,7 % (81,1 a 90) | 94,4 % (90,9 a 97,4) |
| 14 | 1,4 % (0,7 a 2,1) | 9,4 % (5,7 a 13,6) | 54,5 % (47,8 a 61,1) | 80,5 % (75,4 a 85,4) | 92,5 % (88,7 a 95,8) |
| 16 | 1 % (0,5 a 1,7) | 4,5 % (2 a 7,4) | 44,7 % (38,6 a 51) | 74,8 % (68,7 a 80,8) | 90,6 % (86,6 a 94,1) |

*Registró al menos 60 % de la lluvia esperada en los 14 meses.* 1.838 tramos sanos de 540 aparatos y 292 fallas. Deja entrar
averías reales de unas semanas: da un techo.

| Corte | Sanos señalados en 75 días | Hallados a los 7 días | Hallados a los 15 días | Hallados a los 30 días | Hallados a los 50 días |
|---|---|---|---|---|---|
| 6 | 10,2 % (8,5 a 12) | 61 % (55,1 a 66,8) | 86 % (81,8 a 90,1) | 93,2 % (90 a 96) | 97,9 % (96,2 a 99,3) |
| 8 | 7,6 % (6 a 9,2) | 47,9 % (42,4 a 53,8) | 81,2 % (76,5 a 85,9) | 91,1 % (87,5 a 94,4) | 97,3 % (95,2 a 99) |
| 10 | 6 % (4,7 a 7,4) | 33,2 % (27,8 a 39,2) | 72,6 % (67,2 a 78,4) | 87,3 % (83,2 a 91,3) | 95,9 % (93,5 a 98) |
| 12 | 5,2 % (4 a 6,5) | 19,9 % (15,4 a 24,7) | 63 % (57,2 a 68,6) | 83,2 % (78,4 a 87,8) | 94,9 % (92,1 a 97,4) |
| 14 | 4,2 % (3,2 a 5,4) | 9,6 % (6,2 a 13,2) | 54,5 % (48,4 a 60,8) | 79,1 % (73,9 a 83,9) | 91,4 % (87,8 a 94,7) |
| 16 | 3,5 % (2,5 a 4,5) | 4,8 % (2,4 a 7,7) | 46,6 % (40,6 a 53) | 76,7 % (71,3 a 81,6) | 88,7 % (84,5 a 92,4) |

Es decir: en 75 días, el control señala por error entre 1,4 % y 4,2 % de los aparatos sanos, y halla 8 de cada 10 trabados
en un mes. Un aparato que se trabó hace una semana casi nunca se ve.

**Con fallas reales, sin inyectar nada.** Hubo 287 rachas de 148 aparatos que pasaron de 14. En los 14 días siguientes
debieron registrar lluvia 2.384 veces y la registraron 421. El 8 % volvió a medir con normalidad. Con el corte de 8 fueron
474 rachas, 3.874 esperadas, 997 registradas y 15 %.

**Los más secos.** De los 45 aparatos normales con menos días de lluvia, 7 pasaron de 8 alguna vez en 14 meses y uno pasó
de 14.

**¿Sirve en el Perú lo aprendido en Colombia?** Los coeficientes colombianos, sin ver un dato peruano, pierden 0,432 en el
Perú; los propios, 0,427. Los que se usan se ajustan con los dos países, con el mismo peso.

**Predicho contra ocurrido.** Cada día se anota en la bitácora lo que se señaló, y no se reescribe. A los 14 días se
compara con lo que el aparato registró después. El resultado va en `seguimiento`. Un aparato sano daría una razón cercana a
1; en Colombia los señalados dieron 0,18.

### Lo que se probó y se dejó

Dos reglas publicadas, con los mismos tramos y fallas que la primera tabla:

| Regla | Sanos señalados | Hallados a los 15 días | 30 | 50 |
|---|---|---|---|---|
| De Vos y otros (2019), 50 km, 3 vecinas y 6 días | 1 % (0,5 a 1,5) | 35 % | 60,2 % | 75,9 % |
| La misma con 3 días | 5,5 % (4,2 a 6,8) | 66,5 % | 80,1 % | 84,2 % |
| GSDR-QC, racha seca | 0,4 % (0,1 a 0,7) | 18,8 % | 25,6 % | 32,3 % |

De Vos pide tres vecinas a menos de 50 km, que buena parte del Perú no tiene.

Otras rutas se midieron una vez, al elegir, y su código no se guardó: sus cifras no se pueden rehacer y no se dan. Una
cadena de Markov oculta y unos árboles potenciados no ganaron nada a la suma y son más difíciles de explicar. La lluvia del
satélite GOES-19 explicó un poco menos que CMORPH2 y pesa ocho veces más.

### Si la fuente cambia

Las pruebas repiten sobre las 31 capas los cambios de formato que `tools.deriva_tablero` hace con las fuentes del tablero:
33 en total. Ninguno pasa callado. Además:

- **Ceros en todo el país.** Las vecinas no lo ven, porque también están en cero, y el error del modelo incluso baja. Lo
  descubre el satélite solo: compara cuántas estaciones registraron lluvia con cuántas haría esperar. En los días claros de
  Colombia esa razón fue de 0,29 a 1,34 por día y de 0,72 a 0,97 por quincena; en los 14 del Perú, de 0,92 a 1,23 y 1,09. Un
  día fuera de 0,4 a 2,2 no cuenta. Si llueve en pocos sitios, un día en ceros puede pasar: solo baja las sospechas.
- **Coordenadas cambiadas.** Suben el error del modelo y rompen el parecido con el satélite.
- **Otra unidad.** Lo descubre el archivo: ningún día coincide con lo guardado.
- **Nadie corre la revisión, o avisa y nadie mira.** Un vigilante abre un issue (`.github/scripts/estaciones-vigila.cjs`).

### Límites de los pluviómetros

- No ve a un aparato que mide de menos, ni a uno que marca 0,1 mm cada tanto: solo al que marca cero (T73).
- En la costa seca casi todos quedan en `sin_prueba`. Es la respuesta correcta: no hay con qué juzgarlos.
- Las 38 estaciones automáticas por hora sin estación diaria a menos de 1 km no se juzgan.
- No sabe si el sitio es una estación de río sin pluviómetro. Por eso el texto dice lo que marca, no lo que tiene.
- Los cortes salen de Colombia. Con un año de archivo peruano se rehacen (T70).
- Si varias vecinas se traban juntas, se tapan entre sí. Queda el satélite.
- La regla del aparato gemelo no se pudo medir con fallas puestas a propósito: Colombia no tiene gemelos.

## Ríos

El rojo es, según el estudio del SENAMHI de 2018, [el nivel en que el río se
desborda](https://www.senamhi.gob.pe/load/file/01405SENA-2.pdf). El de [diciembre de
2023](https://www.senamhi.gob.pe/load/file/01403SENA-38.pdf) lo define como la capacidad máxima del cauce antes de
desbordar, dice que en caudal no debe tomarse como fijo y pide revisarlo. Lo que se mide es el nivel; el caudal sale de una
curva que cambia cuando el cauce cambia. Aquí no se cambia ningún rojo. Se pone al lado lo que pasó.

### No hay un solo rojo

No se halló una tabla vigente con todos. Dos lectores buscaron por separado, y se comparó lo que trajo cada uno. Para cada
estación se guarda un rojo, con quién lo publica, quién lo cita, cuándo y el enlace, y los demás que siguen publicados. El
orden es:

1. El último que publica el propio SENAMHI. En el río Piura es su [nota del 2 de noviembre de
   2026](https://www.gob.pe/institucion/senamhi/noticias/1467344-senamhi-da-a-conocer-umbrales-de-inundacion-en-la-cuenca-del-rio-piura).
2. Si no hay, el último que la prensa le atribuye.
3. Si no hay, el de la ANA.

**Un rojo deja de valer si el SENAMHI lo contradice después**, al poner en rojo un caudal menor o en naranja uno mayor. Lo
vigila una prueba. Pasó en cuatro:

| Estación | Ya no vale | Por qué | Se usa |
|---|---|---|---|
| Yonán | 720 (SENAMHI, 2022) | En marzo de 2026 puso en rojo 438 | 300 (ANA) |
| Sayán | 86 (SENAMHI, 2020) | En marzo de 2024 puso en rojo 85,5 | 75 (ANA) |
| Ocoña | 580 (SENAMHI, 2024) | En febrero de 2025 puso en naranja 748 | 950 (El Pueblo, ene 2026) |
| San Regis | 123,5 m s.n.m. (SENAMHI, 2014) | En marzo de 2025 puso en naranja 125,32 | Ninguno: solo el color de cada aviso |

En 14 de las 55 estaciones con rojo se hallaron valores distintos. En Tambogrande la diferencia importa: el SENAMHI
publicó 1.200 m³/s el 2 de noviembre de 2026, y el 9 de diciembre la prensa todavía le atribuía 1.600. La ciudad se inundó
el 14 de marzo de 2023 con unos 1.250. Con 1.600 eso era naranja; con 1.200 ya es rojo.

### Qué dicen 45 años de caudal

`tools.backtest_rios` cruza el caudal diario observado por el SENAMHI, 1981 a 2025
([CAMELS-PE](https://doi.org/10.5281/zenodo.21195425)), con los desbordes de la memoria de desastres. Entran las 24
estaciones con caudal en ese conjunto, rojo en m³/s y once años de datos o más.

**Primero, un placebo.** Se compara el caudal en la fecha de cada desborde con el de esa misma fecha en otros años. Si el
río de la estación no venía más alto de lo normal, el desborde fue en otro tramo o en un afluente. Doce estaciones pasan la
prueba. Cuatro no: Huatiapa (0,49, donde el azar da 0,50), Puente Breña (0,51), Sayán (0,46) y La Capilla (0,64). Ocho tienen
menos de cuatro desbordes con caudal y no se juzgan. Con 16 pruebas al 5 % se espera casi un falso positivo.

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

- **Por debajo del rojo también se desborda.** 41 de los 76 desbordes registrados ocurrieron con la media del día por debajo
  del rojo de hoy. Parte se explica porque el pico de unas horas es mayor que la media, y parte porque el rojo cambió.
- **Pasar el rojo no siempre deja registro.** Lo dejaron 35 de 197. Eso no prueba que en las otras 162 el río no se
  desbordara: nadie lo anotó.

En El Tigre, la única con más de 20 registros, se ajustó una curva con los años anteriores a un corte y se probó con los
siguientes. El caudal ordena mejor las crecidas que el rojo usado como sí o no: 0,78 a 0,83 contra 0,62 a 0,66. La ventaja
va de 0,15 a 0,17 en los cuatro cortes, y sus intervalos no tocan el cero. Como probabilidad no gana nada que se pueda
distinguir del azar (Brier de 0,107 contra 0,109, con el intervalo a los dos lados del cero). Los cuatro cortes comparten
crecidas: no son cuatro pruebas independientes. Por eso **no se publica un umbral propio**: se publican los conteos.

### Los casos con fecha

`data/rios/casos.json` reúne 175 crecidas con la medida de la estación, el día, el lugar y dos fuentes: la de la medida y
la del desborde. Se buscaron por crecida, por desborde y por avisos. Hubo tres lecturas, cada una de un lector distinto que
abrió los enlaces: la segunda cambió 42 de 266 crecidas y la tercera, 57 de los 80 desbordes. Después un programa abrió
cada página y buscó en ella el número, el lugar y el color; lo que no pudo confirmar lo leyó otro lector. Al final se buscó
al revés, estación por estación: ¿qué desborde falta? Aparecieron 11, seis con menos agua que el rojo de hoy, y dos «no se
sabe» que sí se desbordaron.

- **Dos respuestas: sí, y no se sabe.** De las 173 crecidas que la primera lectura dejó sin desborde confirmado, 19 sí lo
  tuvieron. Quedaban tres «no se desbordó»: en Iquitos en 2017 la misma fuente hablaba de una inundación, y en el Rímac la
  autoridad lo dijo de un año en que un caso muestra agua en la vía. Desde entonces nadie escribe «no».
- **Solo el mismo tramo pone el número:** hasta 50 km en línea recta de la estación, río arriba o río abajo, sin que entre
  otro río ni salga un canal grande. Lo demás se lista, con su distancia, y no cuenta.
- **Solo una medida de la estación.** Si la fuente da el caudal del río sin nombrarla, la confianza baja y se dice. Un número
  redondo que da un alcalde no entra.
- **Una crecida se cuenta una vez, y vale su primera agua.** Los casos con una semana o menos entre ellos son la misma. Un
  desborde que sigue a un nivel mayor de esa semana no pone el número: la orilla ya estaba rota. En marzo de 2017 el río Mala
  inundó el terminal de Mala con unos 120 m³/s, y ocho días después, otra vez, con 95. Cuenta el primero.
- **El color de aquel día** que dio la autoridad se guarda (`declarado`). Vale cuando no se conoce el número del rojo.

**Si hubo desborde con menos que el rojo, eso va primero.** Pasó en 6 estaciones:

| Estación | Se desbordó con | Rojo |
|---|---|---|
| Chosica (Rímac) | 80 m³/s, en 2024, según la ANA | 120 m³/s, según el SENAMHI, citado por América Televisión (13 ene 2026) |
| El Tigre (Tumbes) | 953,99 m³/s, 9 mar 2023: Tumbes (Bellavista, unas 600 viviendas) y cultivos | 1.000 m³/s, según el SENAMHI, citado por Correo (4 dic 2026) |
| Los Molinos (Ica) | 195,58 m³/s, 24 ene 2024: Casa Blanca (San José de Los Molinos): campos de cultivo | 250 m³/s, según la ANA (24 dic 2026) |
| Ocoña (Ocoña) | 603,14 m³/s, 18 ene 2024: Huarangal y Pueblo Viejo, Camaná: arroz | 950 m³/s, según el SENAMHI, citado por El Pueblo (25 ene 2026) |
| Palmales (Zarumilla) | 531,1 m³/s, 20 nov 2026: Puerto Perú, Aguas Verdes: 135 personas trasladadas | 800 m³/s, según la ANA (24 dic 2026) |
| Tumilaca (Tumilaca) | 42,51 m³/s, 20 ene 2024: Distrito de Moquegua: malecón ribereño y carretera | 50 m³/s, según el SENAMHI (ene 2024) |

- **El cauce cambia.** Donde se dragó después de los casos, se dice. En la ciudad de Piura se saca sedimento desde setiembre
  de 2026, y en el Rímac se limpió en 2025.

Lo que nunca se escribe: que el rojo se puede ignorar, que por debajo no hay peligro, o que un cruce sin noticia fue una
falsa alarma.

### Límites de los ríos

- Las tres lecturas buscaron sobre todo crecidas que llegaron al rojo. La única búsqueda por debajo del rojo halló seis
  desbordes, así que faltan más. Que no haya uno con menos agua no quiere decir que no haya ocurrido.
- La medida de un caso es la que se publicó, que no siempre es la de la hora en que el agua salió. Si se sabe la hora, se dice.
- Muchos casos pasan el rojo por muy poco. Un caudal medido tiene un error de 10 % o más: 407 contra 400 es un empate.
- Un número por estación dice poco de 100 km de río. La ciudad y las chacras no se inundan con lo mismo, y una compuerta
  abierta o un dique roto cambian todo. El texto dice el lugar, no «el río».
- Los rojos que solo están en PDF de `www.senamhi.gob.pe` se leyeron con un lector de páginas, dos veces y por separado: ese
  servidor no responde a los programas. Falta que una persona los vea. Los del [informe de enero de
  2024](https://cdn.www.gob.pe/uploads/document/file/5777153/5131244-informe-n-01-2024_senamhi-dma-dhi-dam.pdf), once, sí se
  comprobaron en el texto del archivo. Los boletines dan un solo valor, el «crítico de inundación»: se tomó como el rojo.
- La tabla de la ANA se leyó el 24 de diciembre de 2026, y su copia está en
  [`rios.csv`](../data/tablero/fen-2026-12-24/tablas/rios.csv): el enlace no abre desde fuera del Perú. Tiene 38 de estas
  estaciones, y en todas su rojo está entre los que se guardan. El de San Regis queda aparte: es menor que el naranja, y
  parece ser de río bajo.
- El detalle de cada aviso hidrológico del SENAMHI trae el rojo vigente. Leerlos daría la tabla que falta (T76).
- La capa en vivo del SENAMHI no tiene Sánchez Cerro ni Tambogrande, donde vive más gente.
- Las distancias son aproximadas, con los lugares de OpenStreetMap (ODbL).

## Rehacerlo

```bash
cd python && pip install -r requirements-estaciones.txt
python -m enso.estaciones.revisa --archivo ../archivo --salida pluviometros.json     # la corrida diaria
python -m enso.estaciones.rios --salida desbordes.json                               # sin red
python -m tools.ajusta_estaciones colombia --desde 2025-10-15 --hasta 2026-12-20 --salida co.npz   # unos 11 GB
python -m tools.ajusta_estaciones peru --archivo ../archivo --hasta 2026-12-23 --salida pe.npz
python -m tools.ajusta_estaciones ajusta --colombia co.npz --peru pe.npz
python -m tools.prueba_estaciones --colombia co.npz --peru pe.npz                    # las tablas de «Los cortes»
python -m tools.backtest_rios --camels CAMELS-PE --eventos eventos.csv               # data/rios/historial.json
```

**Agregar un caso.** Una fila en `data/rios/casos.json` con sus dos enlaces. Si no se sabe si el río se desbordó, `sin_dato`,
sin lugar ni fuente. `rios.py` rechaza lo que no cumpla y las pruebas corren en el PR.

**Cambiar un rojo.** En `data/rios/estaciones.json`: el nuevo pasa a `rojo` y el anterior a `otros`. Después se corre
`tools.backtest_rios`, porque el estudio usa el rojo de hoy.

## Decision red team

### D1. Suma de sorpresas con vecinas y satélite

Alternativas: una regla publicada (De Vos o GSDR-QC) y una cadena de Markov oculta. Arriba está lo que se midió.

1. Los cortes podrían valer solo en Colombia. `Trade-off T70:` se rehacen con un año de archivo peruano.
2. La prueba podría elegir a los sanos con el mismo método que evalúa. `Fixed:` pasó en la primera versión; ahora los elige
   un criterio que no mira la suma (`tools.prueba_estaciones.sanas`), y se publican dos.
3. La fuente podría publicar ceros en todo el país. `Fixed:` `test_si_la_fuente_publica_ceros_en_todo_el_pais_se_dice`
   falló antes de comparar la red con el satélite.
4. Una temporada seca podría sumar sorpresas pequeñas hasta parecer una avería. `Fixed:` solo cuentan los días de
   probabilidad 0,5 o más. `Trade-off T74:` se tarda más en hallar una avería.
5. Podría señalar a quien opera la estación. `Fixed:` el texto duda del cero y muestra sus pruebas
   (`test_los_textos_dudan_del_cero_y_no_acusan`). `Gap:` falta saber qué sitios son estaciones de río sin pluviómetro.

### D2. Conteos y casos con fecha, sin umbral propio

Alternativas: publicar una curva de probabilidad por estación, y publicar un «nivel real» único.

1. Alguien podría leer que el rojo exagera y no evacuar. `Fixed:` el rojo va siempre en el texto, cada desborde confirmado
   agrega que con menos agua no se sabe, y las frases prohibidas tienen prueba (`test_ningun_texto_invita_a_confiarse`).
2. El silencio podría contarse como «no se desbordó». `Fixed:` no existe esa respuesta
   (`test_las_crecidas_en_rojo_se_cuentan_con_dos_respuestas`).
3. Los desbordes podrían venir de otro tramo, o de una crecida mayor de días antes. `Fixed:` placebo en el estudio, distancia
   en los casos y `test_un_desborde_despues_de_otro_mayor_no_dice_con_cuanta_agua_empieza`.
4. El rojo que se muestra podría ser viejo o de otra autoridad. `Fixed:` cada uno lleva quién y cuándo, y se muestran los
   otros. `Trade-off T76:` nadie avisa cuando el SENAMHI cambia uno: se revisan a mano. La media del día del estudio queda
   por debajo del pico: `Trade-off T71`.
5. Los casos envejecen: el cauce cambia y nadie agrega los nuevos. `Trade-off T72:` se cargan a mano, y el documento dice
   hasta qué fecha llegan.

### D3. Guardar la lluvia en su propia rama, y las capas crudas 90 días

El SENAMHI borra cada día a los 15 días. Lo ya leído (unos 160 kB por quincena, en CSV) queda para siempre en
`data-estaciones`; las 31 capas tal como llegaron, 90 días en un artefacto de la corrida.

Alternativas: sumar las capas a `data-archive`, y no guardar nada crudo.

1. En `data-archive`, si `observatory.yml` falla no se guarda la lluvia, y al revés. `Fixed:` cada una tiene su corrida y su
   vigilante.
2. Las capas crudas pesan unos 4 MB al día y nadie las lee. `Fixed:` van en un artefacto, no en git.
3. Un error del lector que se note después de 90 días ya no se puede corregir. `Trade-off T75:` el archivo se confirma cada día
   contra 14 días ya guardados, que es donde se notaría.
4. Una corrida mala podría pisar lo bueno. `Fixed:` solo entra un día cuya fecha se confirmó
   (`test_estaciones_flujo.py` corre los pasos de la rama contra un repositorio de mentira).
5. La rama crece sin límite. `Does not apply:` unos 15 MB al año.
