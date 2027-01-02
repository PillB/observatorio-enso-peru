# Tormentas: anunciar lluvia fuerte con 3 horas

Página [`#/publico/tormentas`](https://enso-peru.pages.dev/tablero/#/publico/tormentas) del tablero, que se lee sin cuenta, y una
línea en «Lo que viene» (`publico/tormentas-tarjeta.js`). Dice qué llueve ahora en el Perú, la probabilidad de lluvia fuerte en las próximas 6 horas y cuáles de los lugares
que cada persona guardó en su navegador la necesitan saber a tiempo.

**Para qué.** Cerrar un local, mover una ruta o sacar gente toma unas 3 horas. La ventana que manda es la que empieza 3
horas después de publicado el cálculo; las tres anteriores, de una hora, dicen cuánto queda.

**Qué no es.** No es un aviso oficial ni reemplaza los del SENAMHI, del COEN o de Defensa Civil. Pronostica lluvia, no
inundación ni huaico: esos dependen también del suelo, la quebrada y lo que ya llovió. Está marcada como experimental, y para
evacuar no alcanza sola: de cada 10 marcas con 3 horas, 6 o 7 no ven lluvia fuerte en ese punto.

**Dónde se calcula.** En una Mac, no en GitHub. Mientras no se [instale](#el-reloj) y se pegue su clave en Cloudflare, la página
dice «Todavía no llega ningún cálculo».

## Cómo se calcula

1. **Lluvia de ahora.** Imagen de lluvia del GOES-19 (NOAA, cada 10 minutos, 2 km) llevada a celdas de 4,4 km.
2. **Movimiento.** Flujo óptico entre las imágenes de la última media hora, suavizado (es lo que en las propuestas
   llamamos «el gradiente de las manchas»). Se mide en cada corrida: en noviembre y diciembre de 2026 la dirección cambió de un día a otro.
3. **Rasgos de cada celda.** Cuánta lluvia hay alrededor (10, 25, 50 y 100 km) de *donde viene el aire* y de la celda misma,
   si crece o se apaga, la hora de Lima, la región y la altura. Si el satélite dejó un hueco, la cuenta se hace dos veces, con
   el hueco seco y con lluvia fuerte en él; donde las dos no coinciden, o falta más del 5 % a menos de 50 km, se dice «sin dato».
4. **El ambiente.** Dos modelos del tiempo que se equivocan por separado: GFS (NOAA) e IFS (ECMWF). A 3 horas o más ya no
   manda la tormenta que se ve, sino si la noche da para otra. Cada modelo se lee de dos copias oficiales, siempre de la
   misma corrida: si la primera falta, llega tarde o trae otra cosa, se usa la segunda, y el documento dice cuál fue (D14).
5. **Probabilidad.** Árboles de decisión sumados, unos por ventana, con el sentido de cada rasgo impuesto: más lluvia cerca
   nunca baja la probabilidad. Hay un juego por cada combinación de modelos que haya llegado, también para ninguno. Con los dos
   modelos, a los árboles se les promedian tres redes neuronales chicas, que miran la forma de la lluvia alrededor (D13; en prueba, todavía no en la página).
6. **Tormentas.** Cada mancha de 5 mm/h o más se sigue hacia atrás por superposición. La posición futura se dibuja solo
   para la primera hora, con el círculo que contuvo a 9 de cada 10 de las que seguían vivas: 6 de cada 10 a la media hora y 4
   de cada 10 a la hora. Las demás se apagaron o se juntaron con otra.

«Lluvia fuerte» es 5 mm/h o más según el satélite a menos de 10 km. Es una definición propia, no del SENAMHI. **El satélite no ve toda la lluvia fuerte.** En la única
tarde que se pudo comparar con el radar de la UDEP (24 de diciembre de 2026, 15:56 a 18:46, 17 imágenes), los dos dieron el
mismo promedio (0,97 y 0,94 mm/h), pero el satélite marcó lluvia fuerte cerca de 5 de cada 10 lugares donde el radar veía 10
mm/h o más. Una de cada 3 veces la marcó donde el radar no llegaba a 10. Es una sola tarde: sirve de advertencia, no de medida.

| Ventana | Minutos desde la imagen | Para qué |
|---|---|---|
| 1 a 3 | 30 a 90, 90 a 150, 150 a 210 | Cuánto falta |
| 4 | 210 a 390 | Decidir con 3 horas |

Los primeros 30 minutos no se cuentan como acierto: es lo que tardan el barrido, la publicación y el cálculo.

## Cuánto acierta

<!-- aciertos: lo escribe `python -m tools.tormentas_ajuste informe` -->
### Por bloques de días: 108 días entre el 2025-06-17 y el 2026-12-23, 4225064 casos

De las lluvias fuertes que **empiezan**, las anunciadas con 3 horas o más. Entre corchetes, el intervalo del 90 % sorteando bloques de 5 días:

| Marcar desde | Anunciadas, costa | Marcas sin lluvia ahí, costa | Anunciadas, todo el Perú | Marcas sin lluvia ahí, todo el Perú | Tiempo marcado, todo el Perú |
| --- | --- | --- | --- | --- | --- |
| 10 % | 86 % [77, 93] | 72 % | 83 % [80, 86] | 70 % | 22 % |
| 15 % | 81 % [70, 89] | 66 % | 70 % [66, 73] | 66 % | 15 % |
| 20 % | 72 % [59, 82] | 61 % | 58 % [53, 61] | 61 % | 10 % |
| 30 % | 54 % [39, 65] | 52 % | 33 % [29, 37] | 54 % | 5 % |
| 40 % | 38 % [24, 47] | 39 % | 16 % [13, 20] | 47 % | 2 % |
| 50 % | 20 % [13, 26] | 26 % | 7 % [5, 9] | 40 % | 1 % |

Cuánto mejora sobre decir «lo habitual a esa hora en esa región» (0 % es no saber más que eso; 100 %, no fallar nunca):

| Zona | Ventana 1 | Ventana 2 | Ventana 3 | Ventana 4 |
| --- | --- | --- | --- | --- |
| Todo el Perú | 51 % [48, 53] | 32 % [29, 35] | 22 % [19, 25] | 18 % [15, 21] |
| Costa | 64 % [56, 68] | 48 % [38, 53] | 38 % [28, 44] | 35 % [26, 42] |
| Sierra | 46 % [43, 49] | 29 % [26, 31] | 20 % [17, 22] | 18 % [16, 19] |
| Selva | 53 % [50, 55] | 33 % [30, 37] | 22 % [19, 26] | 18 % [14, 21] |
| Todo el Perú, solo donde no llovía | 34 % [33, 36] | 24 % [23, 26] | 18 % [16, 20] | 17 % [15, 19] |
| Costa, solo donde no llovía | 38 % [32, 42] | 31 % [26, 35] | 27 % [21, 32] | 30 % [23, 36] |

### Hacia adelante: ajuste con lo anterior al 2026-11-01, prueba en 46 días entre el 2026-11-08 y el 2026-12-23

La ventana de 3 a 6 horas de cada ruta, marcando desde 20 %:

| Ruta | Anunciadas, todo el Perú | Marcas sin lluvia ahí, todo el Perú | Mejora, todo el Perú | Anunciadas, costa | Marcas sin lluvia ahí, costa | Mejora, costa |
| --- | --- | --- | --- | --- | --- | --- |
| Lo habitual | 13 % [7, 20] | 75 % | 0 % [0, 0] | 0 % [0, 0] | — | 0 % [0, 0] |
| Sigue donde está | 4 % [3, 6] | 76 % | -0 % [-2, 1] | 6 % [2, 8] | 48 % | 4 % [-6, 9] |
| Logística | 56 % [47, 62] | 70 % | 13 % [6, 19] | 88 % [81, 96] | 59 % | 42 % [29, 48] |
| Solo modelos del tiempo | 64 % [55, 71] | 66 % | 11 % [3, 16] | 85 % [79, 92] | 55 % | 32 % [23, 37] |
| Árboles, gfs | 54 % [47, 60] | 71 % | 14 % [9, 18] | 52 % [48, 57] | 57 % | 26 % [19, 29] |
| Árboles | 66 % [56, 73] | 69 % | 17 % [10, 22] | 86 % [80, 92] | 61 % | 38 % [28, 43] |
| Árboles y logística | 61 % [52, 69] | 68 % | 16 % [10, 22] | 87 % [80, 96] | 58 % | 42 % [32, 47] |
| **árboles y red (la elegida)** | 59 % [50, 67] | 65 % | 19 % [13, 24] | 85 % [79, 93] | 63 % | 40 % [29, 45] |

### El examen: 26 días entre el 2025-12-04 y el 2026-09-07 que no sirvieron para ajustar

Las anunciadas salen de toda la costa y, en todo el Perú, de una muestra de 12 de cada 100 lugares; la mejora, de 3 de cada 10 de esa muestra.

| Marcar desde | Anunciadas, costa | Marcas sin lluvia ahí, costa | Anunciadas, todo el Perú | Marcas sin lluvia ahí, todo el Perú | Tiempo marcado, todo el Perú |
| --- | --- | --- | --- | --- | --- |
| 10 % | 48 % [0, 84] | 86 % | 79 % [74, 83] | 70 % | 18 % |
| 15 % | 41 % [0, 76] | 82 % | 66 % [59, 72] | 65 % | 12 % |
| 20 % | 16 % [0, 30] | 86 % | 54 % [46, 61] | 60 % | 8 % |
| 30 % | 0 % [0, 0] | 100 % | 32 % [25, 39] | 51 % | 4 % |
| 40 % | 0 % [0, 0] | 100 % | 16 % [11, 21] | 43 % | 2 % |
| 50 % | 0 % [0, 0] | 100 % | 5 % [3, 7] | 35 % | 1 % |

| Zona | Ventana 1 | Ventana 2 | Ventana 3 | Ventana 4 |
| --- | --- | --- | --- | --- |
| Todo el Perú | 50 % [46, 53] | 31 % [27, 34] | 21 % [17, 24] | 17 % [14, 20] |
| Costa | 62 % [47, 83] | 55 % [37, 81] | 57 % [39, 82] | 56 % [40, 81] |
| Sierra | 49 % [42, 54] | 30 % [23, 36] | 20 % [14, 26] | 18 % [14, 22] |
| Selva | 51 % [46, 54] | 31 % [27, 35] | 21 % [17, 25] | 17 % [13, 20] |
| Todo el Perú, solo donde no llovía | 35 % [32, 37] | 24 % [21, 26] | 18 % [15, 20] | 16 % [13, 19] |
| Costa, solo donde no llovía | 66 % [48, 86] | 58 % [41, 83] | 58 % [42, 82] | 57 % [41, 81] |

### Cómo leerlo

- **En todo el Perú**, marcando desde 20 %, las lluvias fuertes anunciadas con 3 horas o más fueron 58 % por bloques, 59 % hacia adelante y 54 % en el examen. De las marcas del examen, 60 % no vio lluvia fuerte en ese punto. Marcando desde 10 % se anuncian 79 %, con 70 % de marcas sin lluvia.
- **En la costa no hay una cifra firme**: 72 % por bloques, 85 % hacia adelante y 16 % en el examen. El examen tuvo ahí 140 lluvias que empezaron, en 4 días: alcanza para desconfiar de la cifra alta y no para dar otra.
- **A 3 horas o más pesan sobre todo los modelos del tiempo.** Solos, hacia adelante, mejoran 11 % sobre lo habitual en todo el Perú y 32 % en la costa; con el satélite, 19 % y 40 %. En la primera hora manda el satélite.
- **Lo que «ocurrió» también lo dijo el satélite.** Lo que miden los pluviómetros está en [Contra los rivales y contra pluviómetros](#contra-los-rivales-y-contra-pluviómetros-la-regla-antes-de-mirar).
<!-- /aciertos -->

**Cómo se midió.** Tres pruebas, de la más amplia a la más dura. *Por bloques:* cada día se predice con un ajuste que no vio
ese día ni los vecinos. *Hacia adelante:* se ajusta solo con el pasado y se prueba en la temporada de lluvias siguiente. *El
examen:* 26 días elegidos al azar antes de mirar nada, que no sirvieron para ajustar. Con la mezcla ya no es una prueba virgen: esos días
se habían mirado al comparar los rivales (T1461), y las lluvias se volvieron a contar después de ver el resultado (T1460).

**Qué muestra la página.** Los números por bloques, que cubren más días, salvo donde el examen salió por debajo de su intervalo:
ahí muestra los del examen y dice los otros al lado. La regla se escribió antes de correr el examen. Con los árboles solos pasó en
las dos zonas; con la mezcla, solo en la costa. Por eso la cifra de todo el Perú sube en la página de 54 a 58 %: cambió la prueba que se
publica, no lo que se anuncia, que con el mismo porcentaje es algo menos (T1460).

**La mezcla se queda corta entre 20 y 60 %.** De 3 a 6 horas, en el examen dijo 34, 44 y 54 % y ocurrió 42, 54 y 62; por bloques dijo 34, 44 y 54 y ocurrió 39, 48 y
57. Los árboles solos, en el examen, dijeron 34, 44 y 54 y ocurrió 36, 48 y 56. Hacia adelante no se vio. Es el lado peligroso del error (T1465).

### Radar: cómo se va a decidir

Escrito el 25 de diciembre de 2026, antes de leer la lluvia de una sola imagen del mes que se estudia. `tools/radar_estudio.py` hace la cuenta y
`python/tests/test_radar_estudio.py` la prueba con radares inventados: uno que sabe algo, uno que no sabe nada y uno corrido de lugar.

**La pregunta.** ¿Las imágenes de radar del SENAMHI que hay hasta la hora de la imagen del satélite mejoran el pronóstico que ya se publica?

- **Con qué.** Los 30 días que el SENAMHI conserva, desde el 25 de noviembre. Decide Piura; Ica y Lima se informan y no deciden, porque
  en Ica casi no llovió y Lima publica la fuerza del eco y no la lluvia. Se escribió creyendo que guardaba un mes; el 28 de diciembre se supo que las de Piura duran 58
  días. Los días de la regla no cambian: los de más, si se bajan, se informan aparte.
- **Contra qué.** El pronóstico de hoy, ajustado solo con lo anterior a noviembre de 2026, porque el publicado vio estos días. A
  los dos se les corrige igual, con los otros días: sin eso, el radar ganaría puntos por arreglar lo que cualquier corrección arregla.
- **Qué se le suma.** Siete números por lugar y ventana, con las mismas cuentas que se hacen con el satélite: cuánto llueve donde viene el
  aire y en el lugar mismo, en qué parte llueve fuerte, y si crece o se apaga.
- **Qué «ocurrió».** Dos respuestas: lluvia de 5 mm/h o más a menos de 10 km según el radar, y según el satélite. La primera favorece al
  radar, la segunda al satélite. Si entre dos imágenes de radar pasó más de 65 minutos, no se sabe y no se cuenta.
- **La vara.** En cada ventana, suma si mejora 2 puntos o más según el radar (con todo su intervalo del 90 % encima de cero) y no empeora más de medio punto
  según el satélite. Es la misma vara de 2 puntos con que se decidió no mezclar árboles y logística (vuelta 8).
- **Cuándo no se dice nada.** Con menos de 8 días de lluvia, «no concluye», sin números: uno que sale bueno por suerte se queda en la
  memoria. Si el mapa del radar aparece corrido más de 2 celdas frente al del satélite, tampoco se juzga.
- **Los cerros.** Un punto que marca lluvia en más del 40 % de las horas del mes es un cerro y se quita. Una celda donde el radar casi nunca marcó nada
  no se ve desde ahí y no se cuenta.

Lo que una respuesta favorable no diría: que sirva en otros meses. Son 30 días de una sola temporada; si suma, entra a prueba en paralelo un mes
antes de cambiar lo que se publica.

### Radar a 2 horas: qué se dice y qué no

Escrito el 28 de diciembre de 2026, antes de pasar por esta cuenta una sola imagen de radar. Es otra pregunta: la de arriba es si el radar mejora el
aviso de 3 a 6 horas; esta, cuánto vale un pronóstico propio del radar para la próxima hora o dos. Lo calcula `python/enso/radar/`, lo examina
`python/tools/radar_examen.py`, y las críticas están en D11.

`python/tools/radar_dia.py` cuenta cómo le fue en un rato dado (un día de prueba, una tormenta), en las capitales de distrito: qué anunció, qué vio después el
radar, y qué habría acertado dejar la lluvia donde estaba. No da porcentajes: un día no alcanza. Lo que es cerro lo decide con las imágenes de antes, hasta 7 días. `radar_nueva.py` cuenta, donde no llovía, quién avisó la lluvia que llegó: moverla o el pronóstico por satélite.

- **La sección sale siempre, en Piura y en Lima.** Muestra la hora de la imagen, lo que llueve ahora, hacia dónde va cada mancha, a qué velocidad, si crece, y a
  qué hora llegaría. Lo que deciden las pruebas es si además se dice un porcentaje, y hasta cuántos minutos.
- **De Lima, por ahora, solo se dice que no se le puede creer al radar.** Marca lluvia donde el satélite no ve ninguna (abajo, «El satélite hace de árbitro»). Su
  sección queda en su lugar, dice eso, da lo que dice de Lima el pronóstico por satélite y enlaza el oficial del SENAMHI a 2 horas. La computadora que calcula no envía
  nada de lo que marca, solo la hora de su última imagen (`SIN_COMPROBAR` en `enso/radar/documento.py`, `sinComprobar` en el documento). Vuelve a dar horas y lugares
  cuando un filtro cumpla la regla (T386).
- **Cuándo hay porcentaje.** Por radar, por intensidad (1 y 5 mm/h) y por cada media hora, con 8 días de lluvia o más y si cumple las tres: le gana a decir siempre
  lo que pasa en promedio, con todo su intervalo del 90 % encima de cero; no pierde por más de 1 % contra dejar la lluvia donde está; y, cuando dice 50 % o más,
  lo que pasa no se aparta más de 10 puntos de lo que dijo. En la primera media hora en que una falla, ahí se corta. Tiene que cumplirlas en todo el alcance y
  además cerca de la ciudad (30 km en Piura y en Ica, 15 en Lima): acertar en la sierra no autoriza a dar un porcentaje para Piura.
- **Qué mira ese porcentaje.** La lluvia movida y también la lluvia donde está. En el ensayo con satélite, mover sola la lluvia fuerte de Piura perdía contra dejarla
  quieta desde la primera media hora (de 2 a 10 % según la ventana), y en Lima ganaba en la primera hora: entre los cerros la lluvia nace siempre en el mismo sitio y el
  viento la cruza. Con las dos, el ajuste elige. Se cambió por eso el 28 de diciembre, todavía sin mirar una imagen de radar.
- **La hora se dice como un rato, y a más de una hora se dice que es poco seguro.** En Holanda, con radares mejores y lluvias cortas, mover la lluvia
  sirvió unos [25 minutos](https://research.tudelft.nl/en/publications/spatial-and-temporal-evaluation-of-radar-rainfall-nowcasting-tech), y sobre ciudades
  [ya no le ganaba a dejarla quieta después de 60](https://repository.tudelft.nl/file/File_e5a3f4c2-9f6f-4b7f-bbcb-a0b514c35800?preview=1). El margen, 40 % de los
  minutos que faltan a cada lado y nunca menos de 10, sale de lo que se aparta el [seguimiento de tormentas de Estados
  Unidos](https://ecommons.cornell.edu/server/api/core/bitstreams/5bd186cd-8008-4483-ad96-19a4af0164dc/content); el examen cuenta cuántas llegaron en ese rato.
- **Lima, sin milímetros.** Su radar da la fuerza del eco. Según la fórmula, 40 dBZ son [de 12 a 22 mm/h](https://egusphere.copernicus.org/preprints/2026/egusphere-2026-5056/egusphere-2026-5056.pdf):
  la página dice «eco débil», «fuerte» o «muy fuerte», y el mapa va en dBZ. Para mover la lluvia y comparar no importa cuál fórmula sea.
- **Con menos días** se publica solo la cuenta: cuántas veces dijo que llegaba, cuántas llegó, y en cuántos días. Lima tiene imágenes desde el 25 de
  diciembre, así que empieza así.
- **De dónde salen los pesos.** De hacer la misma cuenta con 62 jornadas de lluvia del satélite, todas de antes de noviembre de 2026, puesta en las celdas de
  cada radar. Así ningún día del examen ayudó a calcularlos. Las imágenes los corrigen, y se examina siempre en grupos de días que no se usaron para corregir.
- **Qué «ocurrió».** Lo que vio el mismo radar: lluvia a menos de 10 km del lugar (5 en Lima) en esa media hora. Con más de 15 minutos entre dos imágenes no se
  sabe, salvo que las dos estén secas: sin lluvia se guarda una por media hora, y de los días recuperados, una por hora. «Seca» es que casi no hay lluvia: donde
  alguna de las dos marca un eco chico, tampoco se sabe.
- **Qué eco cuenta como lluvia.** El que mide 4 km² seguidos o más, que es una celda de Piura. En Lima la celda es dieciséis veces más chica, y hasta el 29 de
  diciembre un punto suelto de un cuarto de kilómetro contaba como lluvia a 5 km a la redonda. Se mide el eco entero, con lo débil: el centro chico de una tormenta no
  se borra. Es la idea del [filtro de Gabella](https://www.copernicus.org/erad/online/erad-305.pdf), y con el mismo costo: una tormenta que recién nace no aparece hasta
  que llega a ese tamaño (T430).
- **El satélite hace de árbitro.** El examen toma por cierto lo que ve el mismo radar, y así no nota un eco que no es lluvia. `tools/radar_ecos.py` lo compara con el
  satélite a la misma hora y en el mismo lugar. Un filtro vale si cumple cuatro cosas: cerca de la ciudad
  el radar marca lluvia en menos del 2 % de los casos en que el satélite no ve nada a 20 km; de todo lo que marca, menos del 20 % cae donde el satélite no ve nada;
  donde el satélite sí ve lluvia, conserva al menos la mitad de lo que marcaba sin filtro; y no deja a ciegas más del 25 % de lo que alcanza, ni de lo que está cerca
  de la ciudad. De los que cumplen se usa el que más lluvia conserva; si ninguno cumple, no hay nota y Lima no da pronóstico. Se probaron 48: el tamaño del eco (desde
  0, 4, 8 o 16 km²), que esté en 1, 2 o 3 imágenes seguidas y que no salga de un sitio que marca seguido cuando no llueve (en más del 10, 5 o 2 % de las imágenes
  secas de los otros días). **Ninguno las cumple en Lima** (R8): sin filtro, 85 de cada 100 marcas caen donde el satélite no ve nada, y con todos los que conservan la
  mitad de la lluvia siguen siendo 68 o más. En Piura, sin filtrar nada, 15. Piura no cumpliría la primera (6 %): allá llueve mucho más, y no toda esa lluvia la ve el satélite.
  La primera condición se escribió antes de pasar las imágenes; las otras tres, después de la tercera prueba, para exigir más. El satélite no ve la lluvia de nubes bajas, así que no sirve para lo contrario: no se le resta al
  radar una lluvia por no verla él.
- **Qué lugares se examinan.** Todos los que el radar puede ver, haya llovido ahí o no. Contar solo donde alguna vez marcó lluvia escondía las falsas alarmas. De los
  que tapa un cerro también se anuncia la lluvia que va hacia allá, pero no entra en la cuenta porque el radar no puede comprobarla, y la página lo dice.
- **Los ratos secos cuentan todos.** De los días recuperados hay una imagen por hora si estuvo seco y todas si después llovió. Sin corregirlo, el examen se quedaba
  solo con los ratos secos que terminaron en lluvia.
- **Lo que tapan los cerros.** El haz sale casi horizontal y no pasa detrás de una montaña. Con el [relieve Copernicus](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM)
  y la altura de cada radar, `tools/radar_tapado.py` calcula qué queda tapado: 24 % del alcance de Piura (37 de 108 capitales de distrito), 69 % del de Lima
  (38 de 84) y 81 % del de Ica. Ahí dice «no se sabe», nunca seco; si alguna imagen marca lluvia, esa sí se dibuja. Las dos ciudades quedan a la vista. Es una
  cuenta y no una medida: la inclinación del haz de Lima se tomó del nombre del producto, y el examen compara cuánto marca el radar dentro y fuera de lo tapado.
- **El radar de Lima mira desde arriba.** Está a unos 2 880 metros, en los cerros del este. Sobre el centro su haz pasa a unos 3 km de altura: ve una tormenta, no la
  garúa ni una lluvia baja. Que no marque nada no quiere decir que el suelo esté seco, y la página lo dice.
- **Desde cuándo cuenta.** Una llegada a menos de 20 minutos de la imagen (30 en Lima) no entra: es lo que tarda en publicarse, bajarse y calcularse, y lo que ya
  pasó no es un aviso. Los porcentajes empiezan a los 15 minutos de la imagen, y la página quita los de los ratos que ya terminaron.
- **Las llegadas.** En las capitales de distrito donde no llovía: de las veces que dijo que llegaba, cuántas llegó en las 2 horas; de las que llegaron,
  cuántas había dicho; por cuántos minutos se equivocó, y cuántas cayeron en el rato que dijo. La página da las cantidades y no un porcentaje suelto: «9 de 10»
  y «90 de 100» no pesan igual.
- **El texto habla de la imagen en pasado.** «A las 15:00 había lluvia fuerte cerca», no «llueve»: entre la imagen y quien lee pasaron de 10 a 45 minutos.
- **Primero lo más próximo.** Si la lluvia común llega media hora o más antes que la fuerte, se dicen las dos. Donde no se ve ninguna, se dice hasta qué hora se
  sabe: «no se ve llegar antes de las 15:45» no es «no va a llover».
- **Cuándo se borra.** La imagen se marca como atrasada a los 45 minutos y el pronóstico vence a las 2 horas y cuarto de la última imagen. Que falte el radar nunca se dibuja como
  seco.

El intervalo sale de sortear bloques de 5 días y no celdas: dos celdas de la misma tormenta no son dos pruebas. «Empieza»
quiere decir 3 horas sin lluvia fuerte antes: acertar que sigue lloviendo es lo fácil. Una marca es una racha de horas
marcadas en un lugar, y es falsa si en ninguna de las ventanas que cubrió llovió fuerte ahí.

### Contra los rivales y contra pluviómetros: la regla, antes de mirar

Escrito el 29 de diciembre de 2026, antes de calcular un solo resultado. La cuenta la hace `tools/tormentas_rivales.py`.

**Las dos preguntas.** ¿Hay un método publicado que gane con los mismos datos? ¿Se cumple lo que decimos si quien mide es un pluviómetro y no el mismo satélite?

- **Los rivales.** *pySTEPS*, la referencia abierta con que se comparan los métodos nuevos: conjunto STEPS de 12 miembros, con sus valores de
  fábrica. *Una red neuronal* (U-Net) que recibe los mismos campos que los árboles, ajustada con lo anterior a noviembre de 2026.
- **Los árboles que compiten** son los de «Hacia adelante»: los publicados ya vieron esos días.
- **Los días.** Del 8 de noviembre al 27 de diciembre de 2026, y los 26 del examen. Ningún rival se retoca después de verlos. El examen no elige nada: solo confirma o desmiente.
  pySTEPS va a 4 horas del día y la red cada 2 horas. A cada uno se le compara con los árboles en sus mismas horas y celdas.
- **La vara,** la misma de las rondas 8 y 9: un rival, o su mezcla con los árboles, se adopta si en la ventana de 3 a 6 horas gana 2 puntos o más en todo el
  Perú, con todo su intervalo del 90 % sobre cero, y no pierde más de medio punto en la costa. Si no, se informa y no se usa.
- **A pySTEPS se le da ventaja.** Además de su puntaje tal cual, se calcula el mejor que podría tener si alguien corrigiera su probabilidad conociendo el resultado
  (la curva isotónica de [Dimitriadis y otros, 2021](https://pmc.ncbi.nlm.nih.gov/articles/PMC7923594/)). Si así tampoco gana, no es por falta de ajuste.
- **Los pluviómetros.** Los automáticos del IDEAM en el sur de Colombia, que miden cada 10 minutos y caen dentro de nuestra malla. Fuerte es 5 mm o más en
  60 minutos seguidos dentro de la ventana. No son del Perú: los del SENAMHI abiertos dan un número por día. Se usa el modelo publicado, solo en días que no vio.

**Lo que cambió después de escribirla,** para que se sepa:

- pySTEPS tarda más de lo pensado. Corrió en 28 días sacados al azar, la mitad del examen, y no en todos.
- La hora de los pluviómetros del IDEAM se corrigió **después** de una primera mirada. La lluvia de tierra no coincidía con la del satélite a ninguna hora:
  su reloj daba hora universal hasta el 23 de julio de 2026 y hora local desde el 12 de agosto. Los 19 días del cambio tienen todos la misma fecha y no se usan.
- Se sumaron los pluviómetros del SENAMHI, por día. No deciden qué método se usa.

### Lo que salió

**Ganó la mezcla de la red con los árboles, y cumple la regla.** Cuánto mejora cada uno sobre decir lo habitual a esa hora, en la ventana de 3 a 6 horas; entre
corchetes, el intervalo del 90 % de la diferencia con los árboles, en puntos:

| Método | Hacia adelante, todo el Perú | Árboles | Diferencia | Costa | Examen, todo el Perú |
|---|---|---|---|---|---|
| pySTEPS | −2,6 % en 14 días | 18,8 % | −21,3 [−25,7 a −15,3] | −38,0 [−60,1 a −20,5] | −25,2 [−32,7 a −17,8] |
| U-Net | 17,9 % en 50 días | 16,3 % | 1,5 [0,8 a 2,2] | −2,6 [−5,5 a 0,2] | 3,2 [1,8 a 4,6] |
| U-Net y árboles | 19,2 % en 50 días | 16,3 % | 2,9 [2,3 a 3,4] | 1,4 [0,5 a 2,4] | 3,3 [2,6 a 4,1] |

- **pySTEPS pierde desde la primera hora,** también si alguien corrigiera sus porcentajes conociendo el resultado. Parte de la lluvia que ya
  se ve y no usa modelos del tiempo, que es lo que más pesa a 3 horas o más.
- **La red sola** gana en todo el Perú menos de lo que pide la regla y en la costa sale 2,6 puntos peor, dentro del azar. No se usa sola.
- **La mezcla** (el promedio de las dos, en escala logarítmica) gana en las cuatro ventanas. Se buscó por dónde caía:

| Qué se cambió | Todo el Perú, hacia adelante | Costa, hacia adelante | Todo el Perú, examen |
|---|---|---|---|
| Nada | 2,9 [2,3 a 3,4] | 1,4 [0,5 a 2,4] | 3,3 [2,6 a 4,1] |
| Árboles ajustados con 2,5 veces más casos | 2,7 [2,1 a 3,3] | 1,4 [0,5 a 2,3] | 3,3 [2,6 a 4,0] |
| Otra red, ajustada desde cero | 2,8 [2,1 a 3,5] | 0,3 [−1,5 a 1,8] | 3,3 [2,7 a 4,0] |

  En todo el Perú la ventaja se mantiene. **En la costa no se puede asegurar:** con la segunda red queda dentro del azar.
- **Con huecos en la imagen se porta igual que los árboles.** Se borró un pedazo sobre la mayor tormenta de cada uno de los 26 días del examen. De las celdas con
  20 % o más, quedaban en la mitad o menos sin decirlo: con un hueco de 330 km, 102 de 188 141 (los árboles, 134 de 191 151); con uno de 160 km, 255 (330); con una
  franja de 18 km, ninguna (18). Las que se callan son las mismas: 53, 37 y 30 %.
- **Con el mismo porcentaje, en todo el Perú la mezcla marca menos y anuncia algo menos.** Desde 20 % anuncia 58 % por bloques (los árboles, 59), 59 % hacia
  adelante (66) y 54 % en el examen (56), y le sobran entre 3 y 5 puntos menos de marcas. Si se marca el mismo tiempo que antes, anuncia lo mismo y sobran 2 a 3
  puntos menos. Para marcar tanto como antes hay que bajar de 20 a 18 %.
- **En la costa no se nota diferencia.** Las mismas lluvias, marcando desde 20 %; entre corchetes, el intervalo del 90 % de la diferencia:

| Prueba en la costa | Lluvias que empezaron | Anunciadas, árboles | Anunciadas, mezcla | Diferencia, en puntos | Marcas sin lluvia ahí, árboles y mezcla |
|---|---|---|---|---|---|
| Por bloques | 271 en 48 días | 70 % | 72 % | 1,8 [−3,5 a 7,1] | 62 y 61 % |
| Hacia adelante | 200 en 34 días | 86 % | 85 % | −0,5 [−7,0 a 3,8] | 61 y 63 % |
| Examen, toda la costa | 140 en 4 días | 16 % (22) | 16 % (23) | — | — |
| Lo mismo, marcando desde 15 % | 140 en 4 días | 43 % (60) | 41 % (58) | — | — |

  Cada lluvia es un lugar de 9 km de lado donde empieza a llover fuerte: una tormenta suma muchas. El examen se había contado en una muestra de los lugares, y ahí salía 3 de 8
  con los árboles y ninguna con la mezcla. Las tres eran de una sola tormenta, la del 2 de marzo en el norte: los árboles decían 20, 22 y 25 %, y la mezcla 19, 14 y
  20 %, justo debajo de la marca. En toda la costa anuncian lo mismo, y todas son de ese mismo día. De los otros tres días ninguno anunció nada: el examen dice que en
  la costa se escapan muchas, no cuál de los dos es mejor. Las dos primeras filas siguen siendo de una muestra, la misma para los dos.
- **Corregir los porcentajes con lo de antes de noviembre no ayudó:** desde noviembre la mezcla sola dijo 24 y ocurrió 25; corregida, dijo 24 y ocurrió 20.
- **Todavía no está en uso.** La página sigue con los árboles solos hasta que se cumpla la regla de [los dos modelos en la temporada](#los-dos-modelos-en-la-temporada-la-regla-antes-de-mirar) (D13).

**Contra los pluviómetros del SENAMHI** (546 en todo el Perú, del 13 al 26 de diciembre de 2026, con árboles ajustados solo hasta octubre). De los 284
casos con 20 mm o más en el día, el satélite vio lluvia fuerte cerca en 79 % (72 a 82):

| Marcando desde | De los días con 20 mm o más, tenían marca | De los días secos, tenían marca | De las marcas, midieron 20 mm o más |
|---|---|---|---|
| 10 % | 98 % (96 a 100) | 50 % | 7 % |
| 15 % | 97 % (94 a 99) | 36 % | 9 % |
| 20 % | 93 % (86 a 96) | 24 % | 11 % |
| 30 % | 84 % (75 a 88) | 11 % | 17 % |
| 40 % | 70 % (59 a 76) | 5 % | 23 % |
| 50 % | 49 % (42 a 53) | 2 % | 34 % |

La mezcla con la red, también ajustada solo con lo anterior a noviembre, es lo que mostraría la página si se adopta. Con 20 % anuncia lo mismo y marca algo menos en seco:

| Marcando desde | De los días con 20 mm o más, tenían marca | De los días secos, tenían marca | De las marcas, midieron 20 mm o más |
|---|---|---|---|
| 10 % | 99 % (97 a 100) | 52 % | 7 % |
| 15 % | 95 % (92 a 97) | 34 % | 9 % |
| 20 % | 93 % (86 a 96) | 22 % | 12 % |
| 30 % | 80 % (64 a 88) | 11 % | 16 % |
| 40 % | 64 % (48 a 72) | 5 % | 23 % |
| 50 % | 39 % (28 a 46) | 2 % | 32 % |

Con 20 %, la mezcla: costa 98 %, sierra 87 % y selva 94 %. Es una cuenta generosa: vale una marca a cualquier hora del día, y son dos semanas de una temporada.

**Contra los pluviómetros del IDEAM** (51 en el sur de Colombia, 28 días, cada 10 minutos). Aquí la hora sí cuenta, y sale mucho peor:

- En la ventana de 3 a 6 horas, marcando desde 20 % se anunció 17 % (10 a 24) de las lluvias de 5 mm o más en una hora; desde 10 %, 51 % (42 a 60).
- Cuando decía 43 %, el pluviómetro midió lluvia fuerte 12 de cada 100 veces. El porcentaje habla de 10 km a la redonda y el pluviómetro mide un punto.
- El propio satélite, a la misma hora, vio 23 % (17 a 31). Lo que más limita ahí es lo que el satélite alcanza a ver, no el método que lo proyecta.

Todos los números, por ventana y zona, en [prueba-tormentas.json](tablero/prueba-tormentas.json).

### Los dos modelos en la temporada: la regla, antes de mirar

Escrita el 29 de diciembre de 2026, antes de contar ningún día. Los árboles solos siguen en la página. La mezcla se compara después, con los
archivos de satélite y de los modelos del tiempo que quedan guardados en sus fuentes: no cuesta nada y no toca lo que está en marcha.

- **Qué se compara.** Los árboles de hoy y su mezcla con las tres redes, con los pesos congelados. `tormentas_temporada.py` se niega si son otros. A la mezcla se
  le suma 0,1 en escala logarítmica: su 18,5 % pasa a ser 20 %, y así marca tanto como los árboles (T1467). Ese 0,1
  es solo para la ventana de 3 a 6 horas, la única que se prueba. Las otras tres necesitan su propia comprobación antes de ponerla en la página.
- **En qué días.** Todos desde el 30 de diciembre de 2026, sin saltar ninguno. En cada hora se usa solo la corrida que ya se habría publicado.
- **Si faltan archivos.** El día que no aparece tras 15 días de intentos, en tres fechas o más, queda fuera para los dos, y el resultado lo nombra. Si quedan fuera más de
  1 de cada 10, no se adopta.
- **Hasta cuándo.** Hasta el día en que se llega a 55 con lluvia fuerte que empieza en la costa, o el 30 de abril de 2027. Lo que se cuente después no cambia el
  resultado, y antes el programa no dice cómo va cada uno.
- **Se adopta la mezcla solo si,** en la ventana de 3 a 6 horas, cumple las cuatro:
  1. Su error (Brier) en todo el Perú es al menos 2 % menor que el de los árboles, con todo el intervalo del 90 % sobre cero.
  2. En la costa su error no es más de 0,5 % mayor.
  3. Marcando desde 20 %, el intervalo del 90 % descarta que anuncie 5 puntos menos de lluvias, en la costa y también en todo el Perú.
  4. Cuando dice de 40 a 60 %, no ocurre más de 5 puntos por encima de lo que dijo.
- **Si no,** siguen los árboles solos. Un «no» quiere decir que no quedó demostrado, no que la mezcla sea peor.

**Qué se sabe de antes.** Con árboles ajustados hasta octubre, en 46 días desde noviembre y en toda la costa:

| | Anunciadas, árboles | Mezcla tal cual | Mezcla con 0,1 | Error, mezcla con 0,1 |
|---|---|---|---|---|
| Costa, 9736 lluvias en 43 días | 81 % | −0,1 puntos [−2,3 a 1,7] | 2,3 [0,6 a 3,9] | 1,6 % menor [−0,1 a 2,9] |
| Todo el Perú | 66 % | −5,9 [−7,3 a −4,7] | −1,9 [−3,0 a −0,8] | 2,9 % menor [2,0 a 3,6] |

Tal cual, la mezcla no habría cumplido la condición 3. Sorteando esos mismos días, si los dos anunciaran lo mismo, 55 días bastan para cumplirla en 98 de cada 100
intentos. Es una cuenta optimista: sale de 10 rachas de una sola temporada.

**Lo que esta prueba no ve:** un modelo del tiempo que llega tarde, una descarga que falla y la corrección diaria con lo ocurrido en vivo, que aquí no lleva ninguno
de los dos (T1466).

## Rutas que se probaron y se descartaron

| Ronda | Qué se probó | Qué se vio | Qué se hizo |
|---|---|---|---|
| 1. Fuente | Radar del SENAMHI y de la UDEP, INPE, IMERG, GOES-19 de la NOAA | El radar es mejor, pero el SENAMHI publica imágenes y no los datos, lista solo las últimas 3 horas y corta los pedidos de GitHub, y los de la UDEP no dicen si se pueden reutilizar; IMERG pide cuenta y llega horas tarde | GOES-19 de la NOAA, abierto y con archivo. El radar del SENAMHI se enlaza |
| 2. Movimiento | Dejarla quieta, moverla sin cambiar, moverla y dejar que cambie | Moverla sin cambiar mejora algo la primera hora y casi nada la cuarta | El movimiento es un rasgo más, no el pronóstico |
| 3. Modelo | Logística, árboles, árboles con sentido impuesto | El sentido impuesto cuesta unas décimas y evita respuestas absurdas | Árboles con sentido |
| 4. Viento | Viento del GFS a tres niveles | Nada: 0,404 contra 0,406 en la primera hora, y en la costa peor | Fuera |
| 5. Ventanas | Cuatro horas seguidas; después, 3 de una hora y una de 3 a 6 | Con horas sueltas, la cuarta daba números tan bajos que nadie avisaba a tiempo | Una ventana larga para decidir |
| 6. Más datos para las 3 horas | 23 rasgos: lluvia de las últimas 3 horas, la de ayer, zonas de 200 y 300 km, altura, latitud, GFS promediado, IFS | Solo la altura y el IFS mejoran (3 a 4 puntos en la ventana de 3 a 6 horas, en 108 días por bloques, antes de corregir la ronda 7) | Entran esos dos; la ronda 8 lo confirmó |
| 7. Calidad del dato | La marca de calidad de la NOAA leída como «distinto de 0 es malo» | Borraba la mitad de las celdas con 5 mm/h o más. Frente a CMORPH (30 días), las celdas marcadas aciertan más que las otras (correlación 0,28 contra 0,13) | Se lee por bits; se repitió todo lo anterior con el dato completo |
| 8. Otra vez, con el dato corregido | Siete rutas del 8 de noviembre al 23 de diciembre de 2026; mezclar árboles y logística; una curva que acerque lo dicho a lo ocurrido | La mezcla se iba a adoptar solo si ganaba más de 2 puntos en todo el Perú y en la costa: con curva dio 16,1 % y 38,2 %, contra 17,4 % y 36,8 % de los árboles solos. La curva sola dio 17,0 % y 36,0 % | Árboles solos, sin curva |
| 9. SENAMHI | Su pronóstico satelital a 1 y 2 horas, 11 días en común | A igual cantidad de marcas, en todo el Perú a la primera hora ve 57 de cada 100 lluvias fuertes, con 76 % de marcas falsas; el nuestro, 85 y 65 %. En la costa, 61 y 60 % contra 86 y 43 %. Sumarlo al nuestro cambia entre −0,1 y +0,4 puntos, dentro del azar. La verdad es el mismo satélite que usamos, y eso nos favorece | Se enlaza. T40 |
| 10. Huecos en la imagen | Decir «sin dato» solo a 25 km del hueco; también donde falte algo a 100 km; hacer la cuenta con el hueco seco y con el hueco lloviendo. Con un hueco de 330 km puesto sobre la mayor tormenta de 5 días reales | De 26 837 casos con 20 % o más, seguían con un número a la mitad o menos 853, 2 a 32 y 100. Se callaban sin necesidad 4 958, 12 510 a 17 938 y 7 921 | La doble cuenta. En 431 imágenes reales no hubo ningún hueco así cerca del Perú: es un seguro, no algo de todos los días |
| 11. Huecos más chicos | Sumar a la doble cuenta «sin dato» donde falte más del 5 % a menos de 50 km en alguna de las imágenes usadas. Con huecos de 160 km y franjas de 18 km puestos sobre la mayor tormenta de 8 días | De 97 471 casos con 20 % o más, los que seguían a la mitad o menos bajaron de 292 a 74 con el hueco y de 61 a 10 con la franja. Se callan 18 % y 67 % más celdas que antes | Se suma. En 810 cálculos con imágenes reales no calló ninguna celda. Queda algún número bajo: el peor bajó 52 puntos |
| 12. Los rivales | pySTEPS (12 miembros), una U-Net con los mismos campos y la mezcla de la U-Net con los árboles | pySTEPS pierde en las cuatro ventanas. La red sola no llega a la regla. La mezcla gana 2,9 puntos en todo el Perú y 1,4 en la costa de 3 a 6 horas, y 3,3 en el examen | La mezcla pasa esa regla. Falta la de la temporada para ponerla en la página (D13) |

## Qué se guarda y cómo se corrige

- En la carpeta del programa, dentro de `datos/`: `pronosticos/`, cada uno guardado **antes** de enviarlo y sin reemplazarse
  después, con su huella SHA-256 al lado (`SHA256SUMS`): si el archivo cambia, no se cuenta. Al lado queda también cuáles recibió el
  tablero (`ENVIADOS`). Y `comprobacion.jsonl`, una línea por día con cuántas veces ocurrió lo que se dijo, para siempre y con su huella.
  Una línea que no se entiende se aparta en `comprobacion.danadas`: ni se usa ni se pierde, y su día no pasa por un día sin
  pronósticos.
- **Calcular no es haber avisado.** Se cuentan los aciertos de todo lo que se calculó a su hora, lo haya recibido el tablero o no, y la página dice
  cuántos llegaron de los 96 del día, desde el primer día en que llegó alguno.
- A los 21 días, si el día ya se contó, queda un pronóstico por hora en `dias/AAAA-MM-DD.zip` (0,4 MB) con las huellas de todos. Las
  imágenes del satélite se borran apenas su día está contado: la NOAA las guarda. Todo junto son unos 40 MB y crece 0,4 MB al
  día, con un tope de 500 MB: si se pasa, se borran primero las imágenes más viejas, después los `.zip` más viejos y nunca la cuenta.
- Con `--disco /Volumes/NOMBRE`, cada vez que ese disco está conectado los `.zip` se mudan a él (se borran de la Mac cuando se
  leyeron de allá y son iguales), y la cuenta queda igual en los dos lados, con los días que tenga cualquiera: una copia dañada o una
  instalación nueva no pisan a la buena, se completan con ella. Sin disco externo no hay otra copia (T37).
- Cada día ya cerrado (7 horas después de la medianoche UTC) se cuenta contra las imágenes de lo que pasó. Un lugar que el
  satélite no vio no cuenta ni como seco ni como mojado, y un día sin pronósticos se anota como día sin pronósticos. Un día al
  que le faltan imágenes se intenta 40 veces, una cada 3 horas de computadora prendida, sin detener a los que siguen; después se
  cuenta con las que haya. Si la NOAA tiene la imagen en su lista y no la entrega, es lo mismo; la que no llegó no gasta del tope de 160.
- Con 20 días de lluvia o más, una corrección de dos números por ventana ajusta la probabilidad. Se usa solo si, en bloques de
  días que no vio, mejora con 9 de cada 10 de confianza y no empeora ni la costa ni ninguna región.
- El ajuste completo se rehace a mano (`tools/tormentas_ajuste.py`): un modelo que se cambia solo no se puede revisar.

## El reloj

Corre en Google Cloud, que no se duerme, y en una Mac que queda de respaldo. Puede haber otro respaldo [al lado de un n8n](#el-respaldo-al-lado-de-n8n). En todos es el
mismo programa.

`tools/tormentas_equipo.py` corre en la Mac cada 15 minutos (launchd). Cada vuelta mira si hay una imagen nueva, calcula, revisa
el documento contra el contrato, lo envía, cuenta un día terminado si toca, rehace las horas que faltaron y ordena lo guardado. Son
unos 7 segundos y 2 MB por imagen nueva, más 14 MB por cada corrida de los modelos: unos 330 MB al día. **Con la computadora apagada o
dormida no hay cálculo**, y la página lo dice. Por qué así, en D5 y T34.

**El reloj de la computadora.** Se compara con el que trae cada respuesta de la NOAA: con más de 10 minutos de diferencia no se calcula y
`--estado` lo dice. Atrasado tres días, saldría sin ninguna falla el pronóstico de hace tres días. Además, lo viejo se borra y los días se
cuentan solo si hay una imagen de hace menos de 2 horas: con el reloj adelantado se borraría todo lo guardado.

### En Google Cloud, y la Mac de respaldo

Entre el 25 y el 28 de diciembre la Mac hizo 168 vueltas de unas 315: se duerme al cerrar la tapa, y estuvo hasta 5 horas sin un pronóstico
nuevo. Para avisar con 3 horas eso no sirve. Desde entonces el mismo programa puede correr en Google Cloud Run, a los minutos 3, 18, 33 y 48 de cada hora, y
la Mac queda de respaldo. Por qué ahí, en D10 y T45.

**Cómo anda.** Google enciende una máquina nueva, corre `tools/tormentas_nube.py` en un contenedor (`nube/tormentas/Dockerfile`) y la apaga: unos 10
segundos. Lo que una vuelta deja para la siguiente es la misma carpeta de siempre, en un solo archivo de un depósito privado: se baja al empezar y
se sube al terminar.

| Qué pasa | Qué hace |
|---|---|
| No se puede leer lo guardado | El pronóstico sale igual, sin la cuenta de los aciertos, y esa vuelta no guarda nada: nunca se escribe encima de lo que no se pudo leer |
| La cortan a la mitad | Lo guardado sigue siendo lo de la vuelta anterior, entero. La siguiente parte de ahí |
| Un paso se traba | A los 8 minutos lo suelta, lo anota como un intento y guarda. Ese día se vuelve a contar 3 horas después |
| Se queda sin memoria | Google la mata y no se guarda nada, aunque el pronóstico ya salió. `--estado` lo dice. Si pasara en todas, a los 3 días se abre la incidencia de la cuenta atrasada |
| Dos vueltas a la vez | No debería: cada una dura 10 minutos como mucho y son cada 15. Si pasa, la segunda en terminar no guarda y lo dice |
| Un error del programa arruina lo guardado | Hay una copia de cada uno de los últimos siete días (`copia-lunes.tar`…), hecha antes de la primera vuelta del día. Se vuelve a una con `gcloud storage cp gs://…-memoria/copia-lunes.tar gs://…-memoria/tormentas.tar` |
| Alguien borra lo guardado | Sigue sola con la copia más nueva, y lo dice |
| Google se detiene | Un respaldo, si está despierto, envía en cuanto lo publicado se queda media hora atrás, y después cada 15 minutos hasta que la otra vuelva. La cuenta de los aciertos se queda en el último día de Google, con su fecha: a los 3 días se abre su incidencia |

**Instalarla.** En [Cloud Shell](https://shell.cloud.google.com), la terminal que Google da en el navegador, con una cuenta que tenga la facturación
activada. En el periodo de prueba también corre y no se cobra nada, pero a los 90 días, o al acabarse el crédito, Google detiene todo y 30 días
después lo borra: antes hay que pasarla a cuenta completa. Con dos cuentas de Google en el navegador, abrirla con el botón `>_` de la consola ya dentro
de la que tiene la facturación, y aceptar cuando pida autorizar: el nombre antes de `@cloudshell` dice con cuál se abrió.

```bash
d=$(mktemp -d) && git clone -q --depth 1 https://github.com/PillB/observatorio-enso-peru "$d" && bash "$d/nube/tormentas/instala.sh" --nuevo
```

Pide la clave del tablero, la misma de Cloudflare, y crea un proyecto aparte. **Para actualizarla,** o si algo falló a la mitad, la misma línea sin
`--nuevo`, que primero dice cómo van las últimas vueltas. No pide la clave otra vez, no borra nada y nunca crea otro proyecto: desde otra cuenta de Google
se detiene y lo dice.

```bash
d=$(mktemp -d) && git clone -q --depth 1 https://github.com/PillB/observatorio-enso-peru "$d" && bash "$d/nube/tormentas/instala.sh" --estado && bash "$d/nube/tormentas/instala.sh"
```

En una cuenta nueva Google tarda en reconocer lo recién activado; el instalador espera y lo dice. `--estado` dice cómo fueron las
últimas vueltas, `--clave` cambia la clave y `--quitar` borra el proyecto.

**Dejar la Mac de respaldo.** Primero se instala ahí esta misma versión, que las anteriores no saben serlo; hasta entonces las dos envían y la
cuenta de los aciertos de la página cambia de una a otra. Desde la copia de este repositorio en la Mac:

```bash
git pull
python3.12 python/tools/tormentas_equipo.py --instalar
cd ~/"Library/Application Support/ObservatorioENSO/tormentas" && venv/bin/python programa/python/tools/tormentas_equipo.py --respaldo si
```

**Lo que gasta**, contra lo que Google da gratis cada mes (páginas de precios leídas el 28 de diciembre de 2026):

| | Usa | Gratis |
|---|---|---|
| Procesador, con el mínimo de un minuto por vuelta (hasta 80 segundos de promedio es gratis; cada línea del registro dice los suyos) | 178 560 segundos | 240 000 |
| Memoria, 2 GiB | 357 120 GiB por segundo | 450 000 |
| Escrituras en el depósito | 3 007 | 5 000 |
| Salida a internet: el documento que se envía, 0,22 MB | 0,65 GB | 1 GB |
| Programa guardado, dos versiones | 0,4 GB | 0,5 GB |
| Reloj y clave | 1 y 1 | 3 y 6 |

Si algo se cobrara, Google avisa por correo desde el primer centavo, aunque lo pague el crédito de bienvenida; puede tardar unas horas. Y hay un
tope: a los 10 dólares del mes (36 soles) detiene Cloud Run en ese proyecto hasta el mes siguiente. Cuenta a precio de lista, sin descontar lo
gratis, así que un mes normal son 4 de esos 10 y se paga cero. Google tarda en enterarse de lo gastado, y lo que pase de ahí mientras tanto se paga. Sus páginas nombran Cloud Run sin
decir si el tope alcanza a los trabajos programados, como este. `nube/tormentas/prueba.sh` corre el contenedor entero en cualquier computadora con docker, con la
NOAA de verdad y un depósito y un tablero de mentira.

### El respaldo al lado de n8n

Cubre lo que la Mac no puede: que Google falle, llegue al tope de gasto o se termine su periodo de prueba mientras la Mac duerme. Es el mismo contenedor de
Google, con lo guardado en un volumen de Docker, y `tools/tormentas_servidor.py` esperando pedidos. Cada 15 minutos, a los minutos 10, 25, 40 y 55, un flujo de n8n
(`n8n/tormentas-respaldo/`) le pide una vuelta, mira el sitio y avisa si algo anda mal. Por qué así, en D12 y T380.

**Cuándo envía.** Si la imagen publicada tiene 30 minutos o más que la suya, o una vez por semana para probar que puede («ensayo»). El primer ensayo sale al
instalarlo: si la clave no sirve, se sabe ese día. Si no puede leer lo publicado, vale lo que leyó la vez anterior. Un ensayo lleva la cuenta de aciertos de Google y dura en la página hasta su vuelta siguiente, 15 minutos como mucho.
La Mac hace lo mismo. Si las dos despiertan a la vez, queda el pronóstico más nuevo y desde ahí envía una sola.

| Qué cubre | Qué no |
|---|---|
| Google caído, detenido por el tope o borrado | El sitio o su base caídos |
| La Mac dormida o apagada | La NOAA sin imágenes |
| Una clave vencida, dentro de la semana, y sin parar a los otros: la suya es aparte | Un error del cálculo: los tres corren el mismo |
| | El radar: el SENAMHI rechaza los servidores de fuera del Perú |
| | El propio servidor de n8n caído. Con Google y la Mac también detenidos, lo único que avisa es la incidencia de las 24 horas |

**Qué hace falta.** Un n8n que corra en Docker, Docker Compose 2, 1 procesador, 1,5 GB de memoria mientras calcula (10 segundos; el resto del tiempo, 25 MB) y 3 GB de disco. Baja unos 330 MB al
día. Sirve en servidores Intel, AMD y ARM.

**Instalarlo**, en el servidor de n8n. `<n8n>` es el nombre de su contenedor, el que dice `docker ps`:

```bash
git clone --depth 1 https://github.com/PillB/observatorio-enso-peru && cd observatorio-enso-peru/nube/tormentas
docker inspect --format '{{range $red, $_ := .NetworkSettings.Networks}}{{println $red}}{{end}}' <n8n>   # la red de n8n
```

Si dice `bridge`, que es la de Docker cuando no se eligió ninguna, en ella los contenedores no se encuentran por su nombre: se crea una y se agrega n8n, sin detenerlo. Va
otra vez cada vez que se cree de nuevo el contenedor de n8n. Si dice `host`, así no se puede instalar.

```bash
docker network create n8n-tormentas && docker network connect n8n-tormentas <n8n>   # y la red es n8n-tormentas
```

Con el nombre de la red y la clave:

```bash
(umask 077; read -rp 'Red: ' red; read -rsp 'Clave: ' clave; printf 'RED_N8N=%s\nTABLERO_TORMENTAS_TOKEN=%s\n' "$red" "$clave" > .env)
docker compose up --detach --build
```

**La clave** es la de `TABLERO_TORMENTAS_RESPALDO_TOKEN`, un secreto de Cloudflare propio de este respaldo: el propietario la inventa (`openssl rand -hex 32`), la pega en Cloudflare,
lanza `observatory.yml` y, cuando termina, la entrega por un medio privado: antes de esa publicación no vale. Queda en `.env`, que git no sube, y en la configuración del contenedor:
la puede leer quien maneje Docker en ese servidor. Si el respaldo dice `HTTP 401`, se corrige `.env` y se repite `docker compose up --detach`. **Para anularla:** borrar el secreto en
Cloudflare y lanzar `observatory.yml`; deja de valer cuando termina, y no antes. En la dirección de un despliegue anterior tampoco sirve, aunque recuerde los secretos de su día.

El contenedor no abre ningún puerto del servidor.

En n8n se importa `n8n/tormentas-respaldo/enso-n8n-tormentas-respaldo.json`, se elige `Avisar fallas` en **Settings → Error workflow**, se prueba con **Execute workflow** y se
activa. Si ese n8n tiene `N8N_SSRF_PROTECTION_ENABLED=true`, necesita además `N8N_SSRF_ALLOWED_HOSTNAMES=tormentas`.

**Saber si anda.** La salida de «Revisar» dice `bien`, y `respaldo` qué hizo: `ensayo` la primera vez y `callo` después, mientras Google vaya al día; `nada nuevo` si se repite antes de que salga otra imagen, que son 10 minutos. `docker logs --tail 5
tormentas` muestra las últimas vueltas. **Actualizarlo:** `git pull && docker compose up --detach --build`, en la misma carpeta. **Quitarlo:** desactivar el flujo, `docker compose down --volumes`, borrar `.env` y
pedir que se anule la clave.

| Lo que contesta `POST /vuelta` | Qué quiere decir |
|---|---|
| 200, `"resultado": "callo"` | Lo publicado va al día |
| 200, `"resultado": "ensayo"` | Iba al día y envió igual, para probar que puede |
| 200, `"resultado": "envio"` | El principal se detuvo y este está enviando |
| 200, `"resultado": "nada nuevo"` | No hay una imagen nueva desde la vuelta anterior |
| 409, `"resultado": "ocupado"` | La vuelta anterior no terminó |
| 500, `"resultado": "falla"` | `fallas` dice por qué. Las más comunes están en la tabla de más abajo |

`hizo` dice si calló, ensayó o envió, aunque otra cosa haya fallado en la misma vuelta. **Cuándo avisa n8n:** a la segunda vuelta que ve el mismo problema, a la tercera, y después cada
6 horas. Uno que va y viene cuenta como uno solo hasta que pase una hora sin él, y el que se ve en una sola vuelta no avisa. Son problemas: que el respaldo falle o no conteste, que esté enviando él
porque Google se detuvo, que el sitio no conteste, y que el último pronóstico tenga más de 45 minutos. Sin contenedor también sirve: con `calcula` vacío en «Configuración», el flujo solo mira
el sitio.

`nube/tormentas/prueba-n8n.sh` corre todo junto con docker: el contenedor, el flujo en un n8n de verdad, la NOAA de verdad y un tablero de mentira. Es para la computadora de quien lo
cambia: donde el respaldo está instalado no corre, porque usa los mismos nombres.

### Si se apaga, se duerme o se corta

La computadora es de una persona y se puede cortar en cualquier momento. Todo se escribe entero o nada, el estado se guarda después de
cada paso y cada vuelta parte de lo que encuentra.

| Qué pasa | Qué hace el programa |
|---|---|
| Se duerme y despierta | macOS corre enseguida la vuelta que se perdió. Dormida, a veces despierta sola menos de un minuto: ahí no alcanza a terminar, y sigue en la siguiente con las imágenes que ya bajó |
| Se duerme a la mitad de un cálculo | Si pasaron más de 15 minutos lo descarta y lo hace otra vez con la imagen de ahora; si la vuelta entera pasó de 15, da otra enseguida |
| Se reinicia o se corta la luz | Vuelve a correr cuando la persona inicia sesión. Con FileVault, antes de eso macOS no corre nada |
| No hay internet | Prueba tres veces y queda para la vuelta siguiente. Un pronóstico sin enviar sale mientras no venza |
| La conexión es lenta | Al pasado (contar y rehacer) le dedica 4 minutos por vuelta y lo ya bajado queda para la siguiente. El pronóstico de ahora no espera |
| El disco está lleno | Lo dice, y sigue con lo que no necesita escribir. Al hacer lugar se arregla solo |
| Un archivo se daña | Se aparta y se dice. El pronóstico no depende de ninguno de los guardados |
| Está ocupada con otra cosa | Compite por el procesador como un programa cualquiera. Hasta el 29 de diciembre esperaba a que sobrara, y con un video en marcha una vuelta de segundos seguía a los 50 minutos |
| Se traba | A los 40 minutos el programa se mata solo, con el motivo en `launchd.log`, y la vuelta siguiente empieza |
| Vuelve después de horas o semanas | Primero el pronóstico de ahora. Después cuenta los días con pronósticos que faltaban, por mucho que haya pasado, y anota los días callados |

**Las horas apagada** se rehacen con las imágenes y los modelos de entonces, que siguen en los archivos públicos
(`enso/tormentas/reconstruye.py`): un cálculo por hora, solo con las imágenes y las corridas que ya estaban publicadas a esa hora, de hasta una semana atrás. A nadie le avisaron de nada, así
que van en su propia cuenta (`datos/reconstruidos/comprobacion.jsonl`) y no entran en los aciertos de la página ni en la corrección.
Dicen cuánto cuesta no estar prendida, y cómo acierta el cálculo de noche. Se hace de a poco: entre esto y contar los aciertos son hasta
4 minutos por vuelta y 160 imágenes viejas (300 MB) por día, más unos 56 MB de modelos del tiempo por cada día que se rehace.

Cada caso está en `python/tests/test_tormentas_apagada.py`: una vuelta que hace de todo se mata en cada uno de sus pasos, y las dos
siguientes tienen que dejar todo como si nada. Lo dañado, lo lento y lo que no cuadra, en `test_tormentas_revision.py`. `tools/tormentas_aguante.py` hace lo mismo con el programa instalado, la NOAA de verdad y
una carpeta de paso: corre en la Mac de GitHub con cada cambio, y se puede correr en la propia.

**Instalarla.** Con Python 3.12, 3.13 o 3.14, desde una copia de este repositorio:

```bash
python3.12 python/tools/tormentas_equipo.py --instalar
```

Queda en `~/Library/Application Support/ObservatorioENSO/tormentas`, con su propia copia del programa: la del repositorio se puede
borrar. Para actualizarla se instala otra vez, y eso también la repara si quedó a medias: espera a la vuelta en marcha y, si en 10 minutos no termina, la corta. `--estado` dice cómo va, `--probar` hace un cálculo sin enviar ni guardar nada y
`--quitar` la detiene sin borrar los datos.

**La clave.** El programa la inventa y la guarda en el llavero de macOS; `--clave` la copia al portapapeles sin mostrarla. El
propietario la pega en Cloudflare (*Workers & Pages → enso-peru → Settings → Variables and Secrets*) como secreto
`TABLERO_TORMENTAS_TOKEN`. Vale desde la publicación siguiente del sitio. Abre solo la entrada de las tormentas: si se pierde, nadie
puede cambiar con ella otra parte del tablero. Para cambiarla, borrar `io.github.pillb.observatorio-enso.tormentas` en el
llavero y repetir los dos pasos.

**Que no se duerma.** Dejarla enchufada y con la tapa abierta, y activar *Ajustes del Sistema → Batería → Opciones → Evitar que
la Mac entre en reposo automáticamente con el adaptador conectado y la pantalla apagada*. Con batería se duerme.

**Si se detiene:** a los 90 minutos de la última imagen la página deja de mostrar proyección y dice que no hay dato. A las 24
horas se abre la incidencia «No se calculan las tormentas» (el flujo de n8n, si está, avisa en cosa de una hora); antes no, porque una Mac duerme de noche (cuando lleve unos días en Google, ese plazo se
baja). `--estado` dice qué falla: el de `tormentas_equipo.py` en la Mac y el de `instala.sh` en Cloud Shell. Si se detuvo a propósito, la variable del repositorio `TORMENTAS` con el valor `no` cierra el aviso.
El pronóstico de radar tiene las suyas: «No llega el pronóstico de radar», a las 24 horas sin recibirlo, y «No hay imágenes del radar de Piura» o «de Lima» si falta uno y
el otro sigue. Se cierran solas o con la variable `RADAR` en `no`. Si nunca llegó uno, no avisa.

**Otras incidencias que se abren y se cierran solas:** falta un modelo del tiempo; la cuenta de aciertos se atrasa más de 3
días; y los pronósticos aciertan menos que decir lo habitual a esa hora, con todo el intervalo del 90 % bajo cero.

| Lo que dice `--estado` | Qué pasó | Qué hacer |
|---|---|---|
| `la última imagen del GOES-19 es de las …, hace N minutos` | La NOAA está atrasada | Nada: se prueba tres veces y, si no, en la vuelta siguiente |
| `HTTP 401: …` o `HTTP 503: … TABLERO_TORMENTAS_TOKEN` | La clave de Cloudflare no es la de esta computadora, o falta | `--clave`, pegarla en Cloudflare y esperar la publicación siguiente |
| `esta computadora todavía no tiene la clave` o `el llavero no entregó la clave` | No hay clave, o el llavero está cerrado | `--clave`; si está cerrado, iniciar sesión en la Mac |
| `el tablero no respondió` | Sin internet, o el sitio está caído | Nada: se envía en la vuelta siguiente mientras no venza |
| `cambió el formato (llegó, se esperaba): {…}` | La NOAA cambió la unidad, la escala, la grilla o el satélite | Revisar `enso/tormentas/goes.py` con ese archivo; no se publica nada hasta entonces |
| `solo N % de la malla tiene dato bueno` | Imagen incompleta | Nada, salvo que se repita más de una hora |
| `modelos del tiempo que llegaron: gfs` (o `ec`, o `ninguno`) | Falta un modelo; se usa el ajuste hecho para ese caso | Nada; si dura un día, revisar el aviso de más arriba, que dice qué falló en cada copia |
| `se usó la copia de Google` (o `de Amazon`), `porque no sirvió la primera` | La primera copia de un modelo falló; el pronóstico salió completo con la otra | Nada; si dura un día, revisar lo que dice entre paréntesis |
| `modelo: la ficha dice … y el código usa …` | Se cambió un rasgo sin volver a ajustar | Volver a ajustar |
| `falta contar AAAA-MM-DD, van N intentos: …` | Faltaron imágenes de ese día, o algo falló al contarlo | Se reintenta cada 3 horas, sin detener a los demás; después de 40 intentos se cuenta con las que haya. El motivo se sigue viendo hasta que se pueda |
| `falta reconstruir AAAA-MM-DD, van N intentos: …` | No salieron todas las horas en que estuvo apagada | Nada: al tercer intento queda con las que salieron |
| `el reloj de esta computadora está atrasado N minutos` (o `adelantado`) | La hora del sistema no es la de la NOAA | Ajustes del Sistema, General, Fecha y hora, automática. No se publica nada hasta entonces |
| `los datos pasan de 500 MB y no es por lo que guarda este programa` | Hay algo ajeno en la carpeta de datos | Mirar qué es y sacarlo: el programa no lo borra |
| `ya se bajaron las 160 imágenes viejas de hoy` | Estuvo apagada y hay días por contar | Nada: sigue al día siguiente |
| `no es el que se guardó al calcular: su huella cambió` | Un pronóstico guardado se dañó o alguien lo cambió | Nada: ese no se cuenta |
| `comprobacion.jsonl: N líneas dañadas, apartadas en comprobacion.danadas` | Un corte dañó el archivo de los aciertos | Nada: los días de las últimas tres semanas se cuentan otra vez. Los anteriores vuelven al conectar el disco externo; sin él, se pierden |
| `ECMWF, …: campo, corrida, grilla o unidad distinta` | El ECMWF cambió el archivo | Revisar `enso/tormentas/ecmwf.py`; mientras, se calcula sin él |
| `el disco no entregó la cuenta de los aciertos` | El archivo está y no se puede leer | Si se repite, revisar el disco con la Utilidad de Discos. El pronóstico sale igual, sin corregir y sin decir cuánto acierta |
| `4 minutos no alcanzaron para bajar nada` | La NOAA está lenta o la conexión falla, y hay días por contar | Nada: ese día espera 3 horas y siguen los demás |
| `el documento no cumple el contrato` | El programa y el contrato no son de la misma versión, o hay un error en el cálculo | Instalar la versión de `main`; no se envió nada |

## Privacidad

Los lugares que alguien agrega se guardan en su navegador (`localStorage`) y no se envían a ninguna parte. La búsqueda baja
la lista del departamento (hecha con OpenStreetMap) y filtra ahí mismo: ni este sitio ni OpenStreetMap saben qué se busca.

## Lo que falta

- **Permiso.** La Ley 24031, art. 4 j, le encarga al SENAMHI «otorgar conformidad a la información meteorológica» que se use en
  el país, y la RM 173-2015-PCM reserva las alertas a los organismos técnicos. Hacen falta una consulta legal y una carta al
  SENAMHI antes de difundirla (T38).
- **Pluviómetros.** Lo que «ocurrió» es también lo que ve el satélite: no ve bien la lluvia de nubes bajas y cálidas. Se
  comprobó por día con el SENAMHI y cada 10 minutos en el sur de Colombia ([lo que salió](#lo-que-salió)). Falta comprobarlo por hora en el Perú.
- **Radar.** El SENAMHI publica [una imagen cada 5 minutos](https://observatorio.senamhi.gob.pe/investigadores/tiempo/radar), unos
  7 minutos después de medir: en Piura e Ica, la lluvia estimada en mm/h (dice «producto experimental»); en Lima, solo la fuerza
  del eco. También publica cada hora un informe en PDF con lo que espera en las dos horas siguientes. Sus términos permiten
  usarlos citándolo, sin venderlos y sin presentar una versión cambiada como oficial. Su servidor corta los pedidos de GitHub y
  la lista solo trae las últimas 36 imágenes (3 horas), aunque la página ofrezca 12; las anteriores siguen en su servidor un mes o más y
  se abren por su nombre. `tools/radar_senamhi.py` las junta desde una computadora en el Perú ([servidor-peru.md](servidor-peru.md)). Falta correr
  la cuenta de «Radar: cómo se va a decidir»: hasta entonces no entran en el aviso de 3 a 6 horas. El pronóstico a 2 horas es aparte y ya las usa. Los datos sin dibujar se pueden pedir al SENAMHI y a la UDEP.
- **Avisar con la página cerrada.** Hoy avisa solo con la página abierta: en el título de la pestaña y al lector de pantalla.

## Fuentes

- NOAA Enterprise Rain Rate: <https://registry.opendata.aws/noaa-goes/>; qué dice cada bit de calidad, en su ATBD, versión 3, tabla 6; GFS: <https://registry.opendata.aws/noaa-gfs-bdp-pds/>, y su segunda copia: <https://console.cloud.google.com/marketplace/details/noaa-public/gfs>.
- ECMWF, datos abiertos (CC BY 4.0): <https://www.ecmwf.int/en/forecasts/datasets/open-data>; su copia en Amazon: <https://registry.opendata.aws/ecmwf-forecasts/>.
- Germann y Zawadzki (2002), arrastre hacia atrás: <https://doi.org/10.1175/1520-0493(2002)130%3C2859:SDOTPO%3E2.0.CO;2>.
- Dixon y Wiener (1993), TITAN: <https://doi.org/10.1175/1520-0426(1993)010%3C0785:TTITAA%3E2.0.CO;2>.

## Decisiones, con su crítica

Cada una con dos alternativas y cinco formas en que podría estar mal.

### D1. Una ventana de 3 a 6 horas, y no «dónde estará la tormenta en 3 horas»

Alternativas: dibujar el recorrido a 4 horas, como en los huracanes; o dar solo la primera hora, que es donde más se acierta.

1. Un huracán se sigue por días y una tormenta de estas dura menos de una hora: a 2 horas solo se reconoce la misma en 24 de cada 100 casos (35 en la costa). Fixed: el recorrido se dibuja hasta una hora y se dice por qué no más.
2. Tres horas juntas no dicen a qué hora empieza. Trade-off T31: se da la hora de las tres primeras; la cuarta es para decidir, no para cronometrar.
3. Con 3 horas de aviso la mayoría de los avisos no ven lluvia fuerte ahí. Trade-off T31: la tabla de aciertos está en la página y el umbral se elige.
4. El aviso puede llegar tarde porque el cálculo demora. Fixed: la ventana se cuenta desde 30 minutos después de la imagen, y la página dice cuánto falta, no cuánto faltaba.
5. Lluvia fuerte no es inundación. Does not apply: la página dice «lluvia fuerte» y remite a los avisos del SENAMHI y a Defensa Civil.

### D2. Árboles con sentido impuesto, y no una red neuronal ni una regla fija

Alternativas: una red convolucional como las de radar (MetNet, DGMR); o mover la lluvia sin cambiarla.

1. Las redes ganan con años de radar y muchas tarjetas gráficas. Aquí hay 108 días y una computadora personal. Fixed: con esos mismos días una red sola no basta, y mezclada con los árboles sí gana. Se usarán juntas si cumplen la regla de la temporada (D13).
2. Los árboles podrían aprender un capricho de pocos días. Fixed: sentido impuesto, y prueba por bloques de días y hacia adelante.
3. Una regresión logística da casi lo mismo con menos piezas. Fixed: se midió hacia adelante. En la costa empata; en todo el país anuncia menos con las mismas marcas falsas.
4. El clima de 2026-2027 no se parece al de 2025. Fixed: la prueba hacia adelante ajusta antes de noviembre y prueba en la temporada de lluvias.
5. Si falta un modelo del tiempo, un campo vacío daría cualquier cosa. Fixed: un ajuste por cada combinación que puede llegar, también ninguna.

### D3. La intensidad del GOES-19, incluida la que lleva el bit 6, «no retrieval coefficients»

Alternativas: descartar todo lo que lleve una marca, como se hizo al comienzo; o usar IMERG o CMORPH.

1. Descartarla borraba la mitad de las celdas con 5 mm/h o más. Fixed: se lee por bits, y la lectura se detiene si la NOAA cambia lo que dice el bit 6. Que ahí se usaron las zonas vecinas es una deducción nuestra, no palabras de la NOAA.
2. Lo estimado así puede ser menos exacto. Trade-off T33: frente a CMORPH, en 30 días, la correlación de esas celdas es 0,28 y la de las demás 0,13; exageran la intensidad 1,5 veces.
3. CMORPH y el GOES se calibran con microondas, así que no son del todo independientes. Fixed: se comprobó con pluviómetros del SENAMHI y del IDEAM ([lo que salió](#lo-que-salió)); sale peor que contra el satélite.
4. IMERG y CMORPH llegan horas tarde. Does not apply: no sirven para avisar, sí para comparar.
5. El umbral de 5 mm/h del satélite no es el de un pluviómetro. Trade-off T32.

### D4. Los lugares propios, en el navegador

Alternativas: una cuenta con la lista en el servidor; o un correo con cada alerta.

1. Quien cierra la página no recibe nada. Trade-off T35.
2. Un nombre copiado de OpenStreetMap podría traer código o una fórmula. Fixed: se escribe como texto y se le quitan los signos con que empieza una fórmula.
3. Buscar en un servicio ajeno diría qué lugares le importan a cada quien. Fixed: la búsqueda ocurre en el navegador.
4. En una computadora compartida otro vería la lista. Fixed: «Borrar todos» y descargar en CSV. «Borrar todos» deja el porcentaje y los minutos que la persona eligió: son de la página, no de un lugar.
5. OpenStreetMap no tiene todos los negocios. Fixed: se puede tocar el mapa o cargar un CSV. Si el archivo trae filas repetidas, sin coordenadas o más de 500 lugares, la página dice cuántas quedaron fuera y cuáles.
6. Con dos pestañas abiertas, la segunda borraba los lugares que la primera acababa de guardar. Fixed: cada cambio se suma a lo guardado antes de escribir, también si esta pestaña tiene algo que no pudo guardar, y la otra se actualiza sola (`junta`; `test_tormentas_pagina.py`).
7. Con los datos de sitios bloqueados o sin espacio, un lugar parecía guardado y se perdía al cerrar. Fixed: la página lo comprueba leyendo de vuelta, dice que no quedó guardado y ofrece descargarlo. «Borrar todos» también lo comprueba.
8. Al quitar un lugar, el foco del teclado caía en el desplegable del porcentaje, y la flecha para bajar por la página cambiaba el umbral de los avisos. Fixed: pasa al «Quitar» siguiente, o a «Deshacer» si no queda ninguno.

### D5. El reloj: una Mac personal, cada 15 minutos

Desde el 28 de diciembre es el respaldo; el principal está en D10.

Alternativas: GitHub Actions, con cada corrida pidiendo la siguiente, que fue la primera versión; un contenedor de Cloudflare que
calcule (plan pagado, desde 5 dólares al mes); o el n8n que ya copia las fuentes.

1. Una laptop se duerme, y las tormentas de la costa norte son de tarde y de noche. Trade-off T34: el propietario lo eligió sabiéndolo; la página dice que no hay dato en vez de mostrar uno vencido.
2. GitHub era más constante. Does not apply: sus términos no permiten usar Actions como servidor de una aplicación, y una suspensión de la cuenta pararía también el sitio.
3. Al despertar, la red tarda en volver y la primera vuelta fallaría. Fixed: una fuente que falla se prueba tres veces en 3 minutos, y lo que no se pudo enviar sale en la vuelta siguiente mientras no venza.
4. Nadie sabría que se detuvo. Fixed: la página se queda sin proyección a los 90 minutos y a las 24 horas se abre una incidencia. Trade-off: una noche entera sin cálculo no avisa a nadie.
5. Un programa en una computadora personal puede decir de quién es, o dejar a la vista una clave. Fixed: se presenta con un nombre genérico, sin dirección ni cuenta; la clave está en el llavero, no pasa como argumento ni se imprime, y abre una sola entrada (`test_tormentas_equipo.py`, `tablero_tormentas.test.mjs`).

### D6. Los pronósticos, en la computadora que los calcula

Alternativas: una rama del repositorio, como en la primera versión; o la base D1 del tablero.

1. Quien calcula también guarda y cuenta: podría cambiar un pronóstico después de saber qué pasó. Fixed: el programa no reemplaza uno que ya está. Trade-off T37: nadie de afuera lo puede comprobar.
2. Un disco que falla se lleva la cuenta de los aciertos. Trade-off T37. Y un archivo dañado podía pisar la única copia buena. Fixed: `test_la_cuenta_danada_o_perdida_se_recupera_del_disco_y_nunca_lo_pisa`.
3. Dos vueltas a la vez se pisarían. Fixed: la segunda no empieza, y tampoco se instala una versión nueva a mitad de una.
4. Contar un día pide 187 imágenes, 350 MB. Fixed: las que ya se leyeron se guardan hasta que su día se cuente, solo con la malla del Perú (34 kB cada una).
5. A los 21 días ya no se puede volver a contar todo. Trade-off T37: queda uno por hora.

### D7. Un documento que se lee sin cuenta

Alternativas: pedir la cuenta del tablero; o publicarlo como archivo del sitio.

1. Podría abrir una puerta a los datos internos. Fixed: el tipo está escrito en la consulta y ningún parámetro lo cambia; las demás rutas siguen pidiendo sesión (`tablero_tormentas.test.mjs`).
2. Con el tablero en demostración, una tormenta de verdad saldría como «Datos de ejemplo». Fixed: el servidor guarda este tipo siempre como real y no acepta uno de ejemplo.
3. Mucha gente mirando gastaría el cupo gratis del sitio. Trade-off T39: se guarda un minuto en la caché y la página pide solo cuando toca un cálculo nuevo.
4. Una respuesta guardada podría mostrarse como de ahora. Fixed: la página compara la hora del documento con la suya y lo retira cuando vence.
5. Otro programa podría leerlo y presentarlo como aviso. Trade-off T38: el documento dice que es experimental y no oficial.

### D8. Qué se recupera de las horas apagada

Alternativas: nada, solo calcular lo de ahora, como en la primera versión; rehacer los cálculos y sumarlos a los aciertos; o rehacerlos aparte.

1. Un pronóstico rehecho no le avisó a nadie: contarlo como acierto infla la nota justo cuando el servicio falló. Fixed: tiene su propia cuenta, y el día sigue diciendo cuántos salieron de 96 (`test_lo_reconstruido_no_entra_en_los_aciertos_que_se_publican`).
2. Al rehacerlo días después es fácil que use algo que a esa hora no existía. Fixed: con las mismas imágenes sale igual, celda por celda, al que se calculó a tiempo (`test_lo_reconstruido_es_lo_mismo_que_se_habria_calculado_a_esa_hora`); no usa imágenes que la NOAA creó después (`test_al_rehacer_una_hora_no_se_usa_una_imagen_que_se_creo_despues`) ni corridas que no habían salido (`test_al_rehacer_una_hora_se_piden_los_modelos_que_ya_estaban_publicados`), y la corrección usa solo los días que ya se habían contado.
3. Al volver de un viaje bajaría varios GB. Fixed: 160 imágenes viejas al día y una semana hacia atrás. Trade-off T43.
4. Rehacer podría demorar el pronóstico de ahora. Fixed: va al final de la vuelta, y entre contar y rehacer no se pide nada más pasados 4 minutos (`test_con_mala_conexion_el_pasado_no_quita_mas_de_cuatro_minutos_y_se_avanza_igual`).
5. Si nadie lo mira, es trabajo de más. Gap: por ahora solo lo dice `--estado`. Con un mes de datos se decide si entra en la corrección, que hoy aprende sobre todo de las horas en que la persona usa la computadora.

### D9. Cómo se decide si el radar entra

Alternativas: agregarlo ya, como hacen los servicios que tienen radar; o esperar un año de imágenes y ajustar todo de nuevo con ellas.

1. Treinta días de una temporada pueden dar la razón por suerte. Fixed: la regla está escrita antes de mirar, con intervalo sorteando bloques de días y 8 días de lluvia como mínimo. Trade-off T44.
2. Si «lo que ocurrió» lo dice el radar, el radar se examina a sí mismo. Fixed: también tiene que no empeorar según el satélite.
3. Los cerros y lo que el radar no alcanza a ver contarían como aciertos seguros. Fixed: se quitan antes de contar (`test_radar_estudio.py`).
4. En una computadora sin red, o si el SENAMHI cambia el dibujo, el pronóstico quedaría esperando al radar. Gap: hoy no lo usa; si entra, el pronóstico tiene que salir igual sin él.
5. Las imágenes de Lima llegan entre 6 y 22 minutos después de medir, y las de Piura entre 6 y 8. Gap: la cuenta supone que ya llegaron. Para Piura es así, porque el pronóstico sale 16 minutos después de su imagen; para Lima, no siempre.

### D10. Una computadora que no se duerme: Google Cloud Run

Alternativas: un contenedor de Cloudflare, donde ya está el sitio (desde 5 dólares al mes); una máquina virtual siempre prendida, que Google también da gratis;
solo la Mac. El propietario eligió Google el 28 de diciembre, después de ver cuántas vueltas había perdido la Mac.

1. Gratis hoy no es gratis siempre: Google puede cambiar los límites avisando 30 días antes. Trade-off T45. El programa es un contenedor común: se lleva a otro lado cambiando solo dónde guarda.
2. Un error que corra sin parar gastaría dinero. Fixed: una vuelta no se reintenta y se corta a los 10 minutos, y Google avisa desde el primer centavo. `test_lo_que_se_pide_cabe_en_lo_gratis_y_nunca_hay_dos_vueltas_a_la_vez` hace la cuenta con lo que pide el instalador. Además hay un tope de 10 dólares al mes que detiene el cálculo. Trade-off T45: si se llega a él en plena temporada, queda solo la Mac hasta levantarlo a mano (*Lift spend cap*; ese mes ya no vuelve a saltar) o hasta el mes siguiente.
3. Montar el depósito como si fuera un disco habría dejado el programa igual. Does not apply: Google dice que ahí no hay turnos entre dos que escriben, y serían unas 100 000 escrituras al mes. Un solo archivo, y solo encima de la versión que se leyó.
4. Una máquina virtual tendría su disco y el programa no cambiaría. Does not apply: tiene 1 GB de memoria y el cálculo usa hasta 0,7, y alguien tendría que mantenerla al día.
5. Con dos que calculan, la página podría mostrar una cuenta de aciertos un rato y otra después. Fixed: la de respaldo calla mientras la otra vaya al día, y si envía lleva la cuenta de la otra (`test_lo_que_envia_el_respaldo_lleva_la_cuenta_de_la_otra`).
6. Actualizar desde otra cuenta de Google que también tenga la facturación creaba un segundo proyecto, y los dos enviaban. Fixed: solo se crea con `--nuevo` (`test_actualizar_desde_otra_cuenta_de_google_no_crea_un_segundo_proyecto`). Trade-off T903.

### D11. Un pronóstico propio del radar, a 2 horas

Alternativas: esperar a que D9 decida y no mostrar nada del radar; enlazar solo el pronóstico a 2 horas que publica el SENAMHI; o una red neuronal como las de radar.

1. Mover la lluvia no la hace nacer ni apagarse, y las tormentas de la costa viven menos de una hora. Fixed: el porcentaje mira también la lluvia donde está y se corta donde deja de cumplirse, y lo de 3 a 6 horas lo sigue dando el satélite con los modelos del tiempo.
2. Lo que «ocurrió» lo dice el mismo radar, y un eco falso se acierta a sí mismo. Trade-off T46: es la única medida cada 5 minutos. Lo que está siempre en el mismo sitio se quita antes de contar. En Lima pasó: ver la 6.
3. Lima tiene pocos días de imágenes y no publica lluvia, sino la fuerza del eco. Fixed: sale con la cuenta y sin porcentaje hasta que junte 8 días de lluvia, y ni el texto ni el mapa dan milímetros: `test_piura_y_lima_salen_arriba_con_su_hora_y_caben`.
4. El centro de Lima está a 55 km de un radar que se usa hasta 60: de la lluvia que entra por el oeste no hay aviso. Fixed: donde el aire viene de fuera del alcance dice «no se sabe», y no «no llueve». Lo mismo detrás de los cerros (Trade-off T47).
5. El SENAMHI ya da un [pronóstico oficial a 2 horas](https://observatorio.senamhi.gob.pe/avisos/aviso-lluvia-muy-corto-plazo/radar), y dos números distintos confunden. Trade-off T46: el oficial se enlaza arriba, el nuestro dice que es experimental, y no se afirma que sea mejor porque ninguno publicó sus aciertos.

6. El primer examen dijo que cerca de Lima había llovido en 57 de cada 100 medias horas; el satélite, en ninguna. Fixed en lo que se publica: de Lima no sale ningún pronóstico y la sección dice por qué (`test_de_un_radar_sin_comprobar_sale_la_hora_de_su_imagen_y_nada_de_lo_que_marca`, `test_mientras_al_radar_de_lima_no_se_le_pueda_creer_su_seccion_lo_dice_y_da_el_satelite`), y el examen de Lima solo vale si el satélite confirma que donde no hay nubes de lluvia el radar calla (`test_si_ni_asi_se_le_puede_creer_no_hay_examen`). Ninguno de los 48 filtros alcanzó (`test_con_las_imagenes_de_verdad_ningun_filtro_hace_creible_al_radar_de_lima`).

### D12. Un segundo respaldo, al lado de n8n

Alternativas: que n8n calcule en sus propios nodos; que le pida a Google otra vuelta; que encienda una corrida de GitHub Actions; o que solo avise. El propietario pidió el
28 de diciembre que el n8n de un colega sea respaldo.

1. Un respaldo que nadie usa se descubre roto el día que hace falta: la clave cambió, o el tablero ya no recibe ese documento. Fixed: envía uno de verdad al instalarlo y otro cada semana (`test_una_vez_por_semana_el_respaldo_envia_para_probar_que_puede`). Trade-off T380: una vez por semana y durante 15 minutos la página muestra el cálculo del respaldo.
2. Los nodos de n8n parecen el lugar natural para calcular. Does not apply: el de código [corta a los 60 segundos](https://docs.n8n.io/deploy/host-n8n/configure-n8n/basic-configuration/use-environment-variables/task-runners.md) y no trae estas bibliotecas, y el que corre órdenes viene [apagado desde n8n 2](https://docs.n8n.io/changelog/v20-breaking-changes). Un contenedor aparte, al que se llama por HTTP, no toca al n8n del colega.
3. Pedirle a Google otra vuelta sirve solo si falló su reloj, no si está caído, sin saldo o borrado. Y GitHub Actions no es un servidor para una aplicación, según sus términos (D5). Por eso calcula aparte.
4. La clave queda en un servidor ajeno. Fixed: es otra, abre solo las tormentas y se anula sin parar a Google ni a la Mac (`el respaldo tiene su propio token` y `en la dirección de un despliegue anterior`, en `tablero_tormentas.test.mjs`). Trade-off T380: quien la tenga puede publicar un pronóstico de tormentas falso hasta que se anule y termine la publicación siguiente.
5. Con dos respaldos, los dos despiertan a la vez y uno recibe un «no» del tablero, que parecería una falla. Fixed: si el tablero contesta que ya tiene uno más nuevo, calla; y desde ahí envía uno solo (`test_dos_respaldos_a_la_vez_no_se_estorban_ni_pierden_la_cuenta`). Que le ganen a Google sí es una falla.
6. Cuatro avisos por hora durante una noche hacen que nadie los lea. Fixed: avisa a la segunda vuelta con el mismo problema, a la tercera y después cada 6 horas, también si va y viene (`tormentas-respaldo.test.mjs`). Lo que falla una vuelta sí y una no nunca avisa: el respaldo sigue andando la mitad del tiempo, y si por eso lo publicado se atrasa, avisa eso.

### D13. Promediar los árboles con tres redes neuronales chicas

Alternativas: los árboles solos; la red sola; una red más grande; una biblioteca de redes en la máquina que calcula.

1. La ventaja podía ser suerte de una red. Fixed: se repitió con otra desde cero y con más datos para los árboles ([lo que salió](#lo-que-salió)).
2. Las redes que se usan no son las que se probaron. Fixed: son tres, cada una ajustada sin un tercio de los días. Cada día por bloques lo predijo la que no lo vio; el promedio de las tres, que es lo que se usa, solo lo mide el examen, y ahí se queda corto. Trade-off T1465.
3. La red no sabe qué hacer si falta un modelo del tiempo. Fixed: en ese caso quedan los árboles solos, `test_si_falta_un_modelo_del_tiempo_quedan_los_arboles_solos`. También si le falta una sola celda, que antes habría puesto a todo el Perú en 95 %: `test_una_celda_sin_dato_en_un_modelo_del_tiempo_no_marca_todo_el_peru`.
4. Una red puede decir absurdos. Trade-off T1462: en las dos primeras horas, más lluvia encima no baja la probabilidad. Más allá a veces sí.
5. La cuenta de la máquina podía no ser la del ajuste. Fixed: se compara con torch, `test_da_lo_mismo_que_la_red_con_que_se_ajusta`.
6. El examen ya se había mirado al comparar los rivales. Trade-off T1461: no es una prueba virgen. Lo que decide de aquí en adelante es la comprobación de cada día.
7. En la costa la ventaja puede ser cero. Trade-off T1463: se adopta por lo que gana en todo el Perú; en la costa anuncia lo mismo, dentro del azar.
8. Con 20 %, que es como abre la página, anuncia menos lluvias que antes. Trade-off T1464: quien quiera más avisos elige 15 %; la página dice lo que cuesta cada uno. En la costa, en el examen, con 15 % los dos anunciaron 4 de cada 10.
9. El examen de la costa pasó de 3 de 8 a ninguna. Fixed: era una sola tormenta en una muestra de los lugares; ahora se cuentan todos los de la costa, y anuncian 22 y 23 de 140, `test_las_lluvias_del_examen_se_cuentan_en_todas_las_celdas`. Trade-off T1460: se cambió la cuenta después de ver el resultado.

### D14. Dos copias de cada modelo del tiempo

Alternativas: seguir con una copia y el ajuste para cuando falta un modelo; pedir las dos a la vez y quedarse con la que llegue antes; o ir a la fuente
(NOMADS y `data.ecmwf.int`). La primera sigue siendo la de siempre: Amazon para el GFS y Google para el ECMWF. La segunda se pide solo si esa no sirve. Lo medido y lo que
no se pudo medir está en [la ronda](rondas/2026-12-30-tormentas-segunda-copia.md).

1. La segunda podría traer otra cosa con el mismo tamaño. Fixed: se comparó el contenido, y a las dos copias se les exige lo mismo: el campo, la corrida, la hora, el nivel, la unidad y la grilla (`test_si_la_primera_falta_o_trae_otra_cosa_se_usa_la_misma_corrida_de_la_segunda`).
2. Si la primera se está publicando, se podrían mezclar horas de las dos. Fixed: cada copia se lee entera o no se usa (`test_si_a_la_primera_le_falta_un_solo_archivo_no_se_mezclan_las_dos`).
3. La de ECMWF en Amazon pide esperar en unos 6 de cada 10 pedidos. Fixed: de a dos pedidos, con pausas de 5 segundos o más si el servidor lo dice, y 120 segundos por modelo en cada vuelta, pasados los cuales no se le pide más (`test_si_siempre_pide_esperar_se_deja_al_cumplirse_el_plazo_y_ese_plazo_es_uno_para_todas_las_corridas`). Trade-off T900.
4. Un pronóstico viejo podría pasar por nuevo. Fixed: el documento lleva la corrida usada y, si no es la que tocaba, cuál faltó; la página lo dice (`test_si_ninguna_tiene_la_corrida_que_toca_se_usa_la_anterior_y_el_documento_dice_cual_falta`).
5. Un servidor que se cuelga cuesta más que uno que dice que no: con un minuto por intento, las dos copias colgadas se comían la vuelta. Fixed: un pedido se corta a los 20 segundos sin recibir nada, y al servidor que no contestó no se le pide más en esa vuelta. Las dos colgadas cuestan unos 132 segundos por modelo, y la vuelta sale sin él (`test_a_la_copia_que_no_contesta_no_se_le_pide_nada_mas_en_la_vuelta`). Gap: uno que manda de a poquito, sin callarse 20 segundos, no se corta hasta que termina la vuelta.
6. Si falla el productor, fallan las dos copias. Trade-off T901: queda lo que había, el ajuste para cuando falta un modelo, y la página lo dice.
7. Con la segunda copia nadie notaría que la primera está caída. Fixed: queda en los avisos de `--estado` y en el documento. La página no lo dice: la corrida y los campos son los mismos. Trade-off T902.
