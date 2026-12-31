# Niveles de aviso: por qué un aviso queda sin nivel, y cuándo eso es un error

Revisión del 23 de noviembre de 2026. Quien probó el sitio vio muchos avisos «Sin nivel» («sin clasificar») en el mapa
de alertas y preguntó si de verdad no tenían nivel o si era un problema de lectura. Eran las dos cosas.

## Qué se midió

- Los 60 avisos publicados en `data/feed.json` el 23 de noviembre (44 «Sin nivel»).
- Los 1178 avisos de las 15 fuentes de peligros de los 60 días anteriores (`data/news/items.jsonl`), pasados por el
  lector de niveles con la copia de la tabla de avisos del SENAMHI del mismo día: 824 «Sin nivel».
- Los 17 PDF de avisos hidrológicos que difundió el COEN en ese periodo, bajados uno por uno, y la capa hidrológica
  del SENAMHI en GEOSINPAD como segunda fuente del mismo aviso.
- La escala que cada capa del SENAMHI declara en su `drawingInfo` (`.../SENAMHI/MapServer/<n>?f=json`), guardada en
  `python/tests/fixtures/sources/geosinpad-senamhi-renderers-20261123.json`.

## Qué estaba mal (causa raíz)

| Caso | Avisos | Causa | Corrección |
|---|---|---|---|
| Peligro de incendios forestales (capa FWI) | 9 de 9 | La capa da INTENSIDAD en palabras (BAJO, MODERADO, ALTO, MUY ALTO, EXTREMO); el lector buscaba «Nivel N» o un color | Escala `senamhi-fwi` tomada del `drawingInfo` de la capa |
| Avisos hidrológicos difundidos por el COEN | 17 de 17 | El umbral está en el PDF («…ubicándose en el umbral amarillo») y no se leía | `documentos.station_threshold`; si el PDF no se leyó, el nivel del mismo aviso en la capa del SENAMHI (cubre 4 de 17: la capa solo lista los vigentes). Las dos fuentes coinciden en los 4 casos comunes |
| Boletines de tsunami de la DHN «en evaluación» | 2 de 12 en 60 días (20 en la copia completa) | Otra redacción («se emite BOLETIN DE INFORMACIÓN - SE INTENSIFICA VIGILANCIA», «se comunica que se ha emitido…») | El lector acepta las dos; el aviso queda «En evaluación», no verde ni «sin nivel» |
| Cancelación de una alerta de tsunami | 2 en la copia completa | «Cancelación de alerta de tsunami» contenía «alerta de tsunami» y se mostraba como alerta vigente (naranja) | Nivel propio, rango 0 («Cancelación de la alerta de tsunami»). Desde el 28-12-2026 lo tiene solo un boletín que es, entero, el formulario de la DHN con ese estado (`enso/tsunami.py`); lo son 212 de los 213 de la copia. Un boletín con una oración de más, o escrito de otro modo, puede dar una alerta y nunca terminarla: queda «no leído» y la alerta sigue hasta otro boletín o hasta 48 horas después del sismo. Es preferible a apagar una alerta vigente |
| Alerta de tsunami que nunca estaba vigente | Todas: 3 boletines con alerta en la copia completa (Yauca 2024 y Kamchatka 2025) | Todo boletín de la DHN se leía como un reporte de algo ya ocurrido, así que la alerta no contaba en el mapa, en «Mi zona» ni en la portada. Hallado el 25-12-2026 por una revisión | Una alerta, una alarma o un sismo en evaluación está «en curso»: hasta 48 horas desde el sismo (30 en evaluación) o hasta el boletín siguiente del mismo sismo, que la confirma o la cancela. Toca los departamentos de la costa (`test_tsunami_en_curso.py`) |
| Avisos de ríos que seguían en curso después de terminar | 21 de los 27 que el sitio mostraba en curso el 28-12-2026 a las 02:20 UTC, cinco de ellos en rojo | Cada aviso hidrológico duraba 72 horas fijas: el sitio no miraba si el SENAMHI ya lo había bajado, reemplazado o sacado de su lista. Además se perdía la hora de la medición, así que dos avisos del mismo día parecían simultáneos | Rige mientras esté en la lista del SENAMHI. Fuera de ella, hasta que lo reemplaza un aviso posterior de la misma estación, con su nivel ya leído, o vence la vigencia que imprime el INDECI. Cada aviso dice de dónde sale su plazo («El SENAMHI lo tenía en su lista pública de avisos hidrológicos el…», «El INDECI le dio vigencia hasta el…»), y uno que terminó, «Terminado» y por qué. Llega al distrito de la estación y a los que el INDECI nombra en sus boletines de esa estación: por la de El Tigre, también a la ciudad de Tumbes. Que estar en la lista sea estar en curso es una deducción de este proyecto: el SENAMHI no describe esa capa (`enso/rios.py`, `test_rios_en_curso.py`, T190) |
| Avisos verdes (PAGER verde, «no genera tsunami») | 15 | El filtro y la matriz del mapa los contaban como «Sin nivel» | Filtro «Verde» aparte |
| Capa de lluvias con otro vocabulario («Nivel IV») | simulado | El lector descartaba todo valor que no fuera «Nivel 2» a «Nivel 4» como si fuera el nivel 1: la capa desaparecía sin aviso | Solo se descarta el nivel 1 («Nivel 1», «Nivel I»); lo demás se publica y, si no se lee, avisa |
| El mismo nivel escrito de otra forma | simulado | Una expresión por forma: «EXTREMA», «Muy Alta», «alertas naranjas», «Nivel IV», «nivel: 3», «se encuentra en el umbral de color rojo», «ama-⏎rillo» en el PDF, un titular del COEN sin tildes quedaban sin nivel | `enso/textnorm.py` (abajo) |

**El último mensaje del PTWC.** Su mensaje final no trae un nivel: dice «THERE IS NO LONGER A TSUNAMI THREAT» o «THE TSUNAMI
THREAT HAS NOW LARGELY PASSED», y pide a cada país que decida cuándo es seguro volver a la costa. El sitio lo muestra en
verde («Fin de la amenaza de tsunami» o «La amenaza de tsunami pasó en su mayor parte») y termina los mensajes anteriores de ese
sismo. Vale solo si el mensaje llegó entero y se conoce cada oración de su evaluación y de su pronóstico. Con olas por llegar en
cualquier parte del mensaje, sigue la amenaza; con una oración que no se conoce, o una sección que falta, sobra o cambió de título, el
nivel queda «no leído» y los mensajes anteriores siguen. Para el Perú decide la DHN, y su boletín manda.

**Un mensaje del PTWC que nombra al Perú no siempre es una amenaza para el Perú.** El pronóstico lista las costas por la altura de
las olas, y las de menos de 0,3 metros no son una amenaza: [la guía de estos mensajes](https://www.jodc.go.jp/info/ioc_doc/Technical/220368e.pdf)
(Comisión Oceanográfica Intergubernamental, Technical Series 105, marzo de 2013) habla de «a tsunami threat of at least 0.3 meters above
the tide», y el 8 de septiembre de 2017 uno lo escribió: «NO TSUNAMI THREAT». Es un pronóstico, y puede cambiar en el mensaje siguiente. De los 80
mensajes de 2016 a 2026 que traen al Perú en su pronóstico, 32 lo traen solo ahí, y el sitio ponía 31 en rojo. Ahora esos salen en
verde («Para el Perú, olas de menos de 0,3 m»), si se conoce cada oración. Uno que sigue la amenaza para otros y ya no nombra al
Perú no se publica: dice que para las costas que no lista aún no calculó, así que vale el último que sí lo nombró
(`test_tsunami_en_curso.py`, con los 356 mensajes reales).

## 29–30 de noviembre de 2026: la tabla del SENAMHI cambió de forma y los avisos del COEN quedaron «no leídos»

Incidencias #147 (`senamhi-avisos-unread`), #148 y #149 (`alert-level-unread` del COEN). Dos causas, una encima de la otra:

| Qué pasó | Cómo se comprobó | Corrección |
|---|---|---|
| El 29 de noviembre `?p=aviso-meteorologico` dejó de escribir las filas en el HTML (1,3 MB, 2166 filas `<tr>` desde 2021) y pasó a un `<tbody>` vacío que DataTables llena en el navegador desde `var AVMET_FILAS = [[estado, id, año, título, número, emisión, inicio, fin, horas, nivel], …]`, con la escala en `var AVMET_NIVELES` (182 kB, 961 avisos desde 2025). El parser no encontraba filas | Copias del recolector del Perú en `data-peru` del 27 y del 30 de noviembre: los 958 avisos que están en las dos formas coinciden en nivel, fechas, título y cancelación | `senamhi_avisos` lee las dos formas; el nivel sale de la escala que declara la página (`AVMET_NIVELES`), no de una tabla de códigos escrita aquí. Una etiqueta nueva abre `senamhi-avisos-partial` y la incidencia dice qué variable o qué campo cambió |
| Sin la tabla, los avisos meteorológicos del COEN tenían que quedar «Nivel pendiente» y quedaban «Nivel no leído» al instante: `_coen_reason` tomaba la frase de los lugares del PDF («Según el PDF del COEN (departamentos expuestos…)») por la del umbral, que solo traen los avisos hidrológicos | El PDF del aviso 492, leído a mano: tema, vigencia, departamentos y recomendaciones; ningún nivel | La regla «PDF leído sin umbral → no leído» vale solo para el aviso hidrológico. El meteorológico sigue «pendiente» y se escala a las 48 h, como ya hacía `audit_levels` |

## 17–18 de diciembre de 2026: el mapa casi todo gris («Nivel pendiente» y «Varios niveles»)

Quien probó el sitio vio el mapa de alertas casi todo gris durante días: la mayoría de departamentos con avisos
«Nivel pendiente» o «Varios niveles». En `data/feed.json` del 18-12 a las 10:59 UTC, **0 de 19** avisos de pronóstico
vigentes o próximos tenían nivel (13 «pendiente», 3 «varios niveles», 2 «sin escala», 1 «no leído»).

| Qué pasó | Cómo se comprobó | Corrección |
|---|---|---|
| El 17 de diciembre `?p=aviso-meteorologico` pasó a redirigir a la aplicación `observatorio.senamhi.gob.pe` (Angular): el HTML ya no trae filas ni `AVMET_FILAS`, y los avisos llegan de `servicios.senamhi.gob.pe/api/risks/weather-warnings`, que solo responde desde el Perú. `senamhi_avisos` leyó 0 avisos y todos los meteorológicos quedaron «Nivel pendiente» (#193, #195) | Copia del Perú del 18-12 en `data-peru` (200 kB, sin filas); la API leída desde el Perú da, para el aviso 528, su nivel y sus provincias por mapa | `enso/senamhi_idesep.py`: el nivel y las zonas salen de la capa `g_aviso:view_aviso` del GeoServer del SENAMHI (IDESEP), que responde desde fuera del Perú y es la descarga «GeoJSON» de la propia página del aviso. Antes de usar un mapa se comprueba que empieza el primer día de la vigencia del aviso citado (el número vuelve a 1 cada año) |
| La copia de las capas del SENAMHI en GEOSINPAD (INDECI) no responde desde Actions ni desde n8n desde el 17-12 (#189, #196–#199): sin capas de quebradas ni de lluvias del día | Tiempo agotado en todas las corridas; el GeoServer del SENAMHI sirve las mismas capas (`view_av_activ_qdra`, `view_aviso24h`, `aviso_hidro_pub`) | Las tres capas se leen primero del GeoServer del SENAMHI y, si no responde, de GEOSINPAD (`Feed.alt`), mientras rija su aviso (`enso/respaldos.py`); la de incendios, solo del SENAMHI desde el 30-12; el estado guarda el error del principal (`primaryError`) para que la falla no se calle |
| Los boletines de corto plazo del COEN son «Varios niveles» por diseño: su mapa por zonas es una imagen en el PDF | PDF del boletín 252: un mapa por niveles, sin texto que lo diga | Toman las zonas de la capa del SENAMHI del mismo día y tipo (quebradas o lluvias): `detail.zones`, sin un nivel único |
| Cada fuente abrió su incidencia, pero nada decía lo que veía quien abría el sitio | Cuatro incidencias abiertas a la vez y el mapa gris dos días | `alert-map-grey`: la mitad o más (y al menos 4) de los avisos de pronóstico vigentes o próximos sin nivel ni zonas |

### Un aviso, varios niveles: cada lugar con el más alto que le toca

Un aviso del SENAMHI tiene zonas de nivel 2, 3 y 4 el mismo día (el 522: rojo en la costa de Piura y Tumbes, amarillo
en buena parte de la sierra). Pintar todos sus departamentos con el nivel del aviso exageraba (Junín en rojo sin zona
roja); dejarlos grises escondía el aviso. La regla, la de Meteoalarm y de los avisos por condado del NWS:

- **Distrito**: el nivel más alto que cubre al menos el 5 % de su superficie (`zonas.MIN_SHARE`), medido en una
  grilla de 0,02° (≈2,2 km) sobre los límites del INDECI. Menos que eso son astillas de borde entre los polígonos del
  SENAMHI y los límites simplificados (en los avisos de diciembre, menos del 2 %). Un distrito más chico que una celda
  se mira en su punto representativo.
- **Provincia y departamento**: el más alto de sus distritos.
- **Por día**: cada mapa diario guarda su inicio y fin; un día terminado deja de pintar (un aviso rojo solo el
  primer día es amarillo desde el segundo).
- **Por lugar y día en el Boletín** (desde el 25-12-2026): `enso/plazos.py` parte cada aviso en tramos (desde, hasta, nivel)
  por departamento. El nivel de hoy, «hasta cuándo» y el de cada plazo salen de los tramos de ese departamento, no del
  aviso entero.
- Las zonas mandan sobre los lugares del texto: «la sierra centro» del titular no pinta Lima si el mapa no la cubre.
- **Hoy, con rayas de lo que viene** (desde el 19-12-2026): el color es el nivel de los días ya empezados (hora de
  Lima: el día del SENAMHI va de 00:00 a 23:59). Si un día siguiente del aviso, o un aviso próximo, trae un nivel más
  alto, el lugar lleva rayas de ese nivel sobre su color (Lambayeque naranja el 18 y rojo el 19: naranja con rayas
  rojas el 18, rojo liso el 19). Si hoy no hay nada, rayas sobre gris («próximo»), como antes. Un nivel que baja no se
  raya. Antes se pintaba el más alto de todos los días que quedaban, y Lambayeque se veía rojo un día antes de lo que
  dice el SENAMHI. El desglose dice «Naranja · luego Rojo»; Mi zona, «Naranja aquí, luego Rojo»; el boletín, «luego
  Rojo» y «↑» en el mosaico del correo (`zonas.split_levels` en Python y `zoneSplit` en `lib/zones.js`).

En el sitio, el departamento lleva ese color; al pasar el cursor se ven sus provincias con su nivel y cuántos
distritos hay de cada color; al elegirlo, cada provincia se abre en sus distritos y el mapa dibuja los distritos con
su nivel. El boletín y Mi zona usan la misma regla (`zonas.active_levels` en Python y `lib/zones.js` en el navegador,
con pruebas de los mismos casos).

Comprobación con verdad independiente (`tests/test_idesep.py`): las provincias que da la grilla para el mapa 1 del
aviso 528 son exactamente las 13 que lista el SENAMHI en su aplicación para ese mapa.

Revisión del 18-12-2026 por la noche, con los datos del día: los 8 avisos vigentes o próximos (521 a 528) dan el
mismo nivel y los mismos departamentos que lista el SENAMHI en `observatorio.senamhi.gob.pe`. De los 4 que seguían
grises: dos eran avisos de oleaje (la DHN y el COEN no les dan escala: grises por diseño, ya no cuentan para
`alert-map-grey`); uno era un mensaje de Telegram sin boletín del COEN (el aviso 523, «llovizna en la costa sur»,
Fuerte), que ahora se busca en el GeoServer por sus fechas y su fenómeno (`find_number`, `FEN_WORDS`); y uno era el
boletín 252 del COEN publicado dos veces, la segunda con otro PDF y sin vigencia, que ahora toma la de la primera. Un
boletín de corto plazo toma solo la capa del día en que empieza: la del día siguiente es el aviso siguiente. Frente a
la prensa del 18-12 (El Comercio, Caretas, Macronorte): Piura, Tumbes, Lambayeque y Cajamarca en rojo por lluvias y
Amazonas, Loreto y Tacna en rojo por quebradas coinciden; la prensa pone «alerta roja» a las 15 regiones del aviso
522, pero el mapa del SENAMHI deja La Libertad en naranja y diez regiones en amarillo, que es lo que pinta el sitio.

Alternativas descartadas: el centro del distrito dentro del polígono (lo que hacía el mapa de detalle; un distrito
cubierto en un 40 % de rojo quedaba fuera si su centro caía en amarillo), cualquier contacto (cada vecino entraba
por una astilla) e intersección exacta con shapely (una dependencia compilada para el recolector del Perú y Actions,
por una diferencia menor que el error de los límites simplificados).

## 25 de diciembre de 2026: siete avisos del SENAMHI que no estaban

A las 03:58 UTC el sitio mostraba 2 de los 9 avisos meteorológicos del SENAMHI. No era un problema de nivel, sino de qué
entra a la lista:

| Qué pasó | Cómo se comprobó | Corrección |
|---|---|---|
| Los avisos 530, 531 y 532 (rojos, vigentes) habían llegado por Telegram el 22-12 y salieron de la lista: `ALERTS_MAX` guardaba las 60 entradas más nuevas, vigentes o no, y los reportes de daños del COEN las llenaron en dos días | La entrada más vieja de `feed.json` era del 22-12 a las 17:00 UTC; en el histórico había 118 de los 7 días, y entre las que no cabían, siete seguían vigentes o en curso | `sourcefeed._fit`: lo vigente, próximo o en curso queda siempre; el límite solo cuenta para lo pasado |
| Los avisos 535 a 538 (emitidos el 24-12 entre las 17:26 y las 18:12 en Lima) no los repitió nadie. La tabla del SENAMHI los traía, pero solo se usaba para dar nivel a lo que llegaba por otro lado | Servicio de avisos copiado desde el Perú a las 03:46 UTC y mapas del GeoServer | `sourcefeed.direct_avisos`: un aviso de la tabla que no terminó se publica desde la tabla, con su número, su hora, su nivel y las zonas de sus mapas |
| El mapa y Mi zona contaban dos veces los avisos 533 y 534 (Telegram y COEN) | La base del nivel que da la tabla no dice el año, y la copia se reconocía por esa frase | `avisoKey` (`lib/avisos.js`) usa el número y el año del aviso |
| «Lluvia en la selva» no contaba como lluvia: el aviso 528 no estuvo en el boletín | 11 titulares del SENAMHI y del COEN en el histórico | `news.HAZARDS`. De las 118 entradas de los 7 días, los titulares de lluvia pasan de 19 a 20: entra el del aviso 528 y no sale ninguno. «Cesarán», «disminuirán», «sin», «no habrá» y «no se esperan» lluvias no cuentan |

**Un aviso nuevo sale de sus mapas mientras la lista no lo trae.** La lista es de la noche anterior. En cada corrida
`avisos_mapas.add` pide al GeoServer los mapas de los números que siguen al último de la lista y deja de preguntar tras tres
seguidos sin mapas. Lo que halla es una entrada como las de la lista, con el nivel, las zonas y los días de los mapas, salvo que un
mensaje de Telegram o del COEN ya traiga ese aviso. Cuando la lista lo trae, vale la lista.

**De dónde sale la lista.** Del servicio que usa la aplicación del SENAMHI
(`servicios.senamhi.gob.pe/api/risks/weather-warnings`), que solo responde desde el Perú: el recolector lo copia cada noche.
Con el secreto `SENAMHI_API_KEY` se pide antes a su API de interoperabilidad. La página `?p=aviso-meteorologico` es el último
respaldo (`sourcefeed.levels_table`, `enso/senamhi_api.py`).

**Un día que el SENAMHI canceló o reemplazó no cuenta.** Cada mapa trae su estado (`pub`): 1 y 3, publicado; 4, cancelado; 5,
reemplazado por el de otro aviso. Es de cada día, no del aviso entero: el 27-12-2026 el 541, «(ACTUALIZACIÓN DEL AVISO 540)»,
reemplazó los días 28 y 29 del 540, y el día 27 del 540 siguió publicado. La lista del SENAMHI no lo dice, así que el sitio usaba
los dos: para el 29 pintaba 274 distritos con más nivel del que el SENAMHI les daba, y el Boletín ponía Ica en amarillo.
`avisos_cerrados.close_days` quita esos días de las zonas y de la vigencia, y la ficha dice cuáles y por qué.

* Un día reemplazado se quita cuando ya se ve el aviso que lo reemplaza: uno posterior, del mismo fenómeno, que ese día cubre al
  menos la mitad de los mismos distritos. En los seis días reemplazados de los avisos 331 a 542, el nuevo cubre del 80 al 100 % y los
  demás, 3 % o menos. Mientras no se vea, el día sigue pintado y se anota `idesep-replaced-unseen`.
* Si no queda por delante ningún día con zonas, el aviso está cerrado (`aviso.cancelled` o `aviso.replaced`): no pinta, lleva la etiqueta «Cancelado» o
  «Reemplazado», y el Boletín lo dice una vez, en los departamentos que pintaba, si ya lo había comunicado (`aviso-cancelado`,
  `aviso-reemplazado`).
* Un estado que no se conoce cuenta como publicado. El nivel del aviso sigue siendo el de la lista, que es el de todos sus días.
* Lo que dio el SENAMHI queda en `original`. Cada corrida decide de nuevo desde ahí, y con esos días se comparan los mensajes que
  repiten el aviso.

**La lista del SENAMHI manda.** Cada aviso de la lista, mientras no termine, tiene su propia entrada, con el título, el peligro, el nivel, las fechas y
los lugares que da el SENAMHI. Lo que lo repite (su canal de Telegram, los boletines del COEN) no es otra entrada: va dentro
(`copies` en `feed.json`, `sourcefeed.fold_copies`) y la ficha dice «También lo difundió…», con el enlace. Un mensaje no cambia
nada del aviso, tampoco sus fechas. Repite el aviso si trae su número o su enlace y todo lo que dice cabe en él
(`senamhi_avisos.repeats`): el peligro, las regiones y los departamentos, los días (también «hasta el 31 de diciembre») y el
color, que no puede ser más alto que el de la lista. Si dice algo más, sale aparte, sin su número ni su nivel. El Boletín cuenta
además los peligros de El Niño que nombran esos mensajes: «Vigésimo friaje en la selva» no dice las lluvias que su mensaje sí. De los
141 mensajes del histórico que citan un aviso de las listas guardadas caben 140; el otro habla de la selva y enlaza un aviso de la
costa y la sierra. A esas listas les faltan los avisos 500 a 529, y otros 51 mensajes no se pudieron comparar. Donde un aviso llega por varias vías, el mapa, Mi zona y el boletín toman los datos de la
lista, después los de un mensaje del SENAMHI y después los de quien lo difunda (`precedence`, en `lib/avisos.js` y `boletin.py`).

**Un mensaje de «en este momento» no toma el nivel del aviso que cita.** El nivel de un aviso es el más alto de todo su mapa, y el
mensaje habla de un lugar. El 9 de noviembre de 2026 el SENAMHI contó por Telegram que llovía en Canta y citó el aviso 456, rojo; el
mensaje pintó de rojo toda la provincia de Lima. Ahora sale «Sin escala de niveles» (`severity._level_of`), y el aviso, mientras rige,
está en la lista con el nivel que sus mapas dan a cada lugar. Un mensaje que nombra un color sin enlazar el aviso, como el del 25 de
diciembre sobre Camaná («nivel rojo para la costa sur»), lo pierde solo si la lista trae en curso uno de ese color, por el
mismo peligro y en la misma región (`Table.in_force`). Si no lo trae o no se pudo leer, el color queda, porque es lo único que avisa del peligro.

## Leer el nivel con su forma, no con su grafía (`enso/textnorm.py`)

Cada lector de nivel trabaja sobre el texto plegado y toma la palabra del nivel contra el vocabulario de su escala:

1. **Plegado** (`fold`): NFKC, sin caracteres invisibles (guion blando, ancho cero), rayas y comillas tipográficas a
   ASCII, palabra partida por un guion al final de la línea del PDF unida, sin tildes, minúsculas, espacios simples.
2. **Raíz de flexión** (`stem`): un *light stemmer* del español (Savoy 2002; el `SpanishLightStemFilter` de
   Lucene) que quita solo género y número. No el Snowball: también quita derivación y juntaría «moderado» con
   «moderadamente». Desde 4 letras (Lucene: 5), para que «roja», «alta» y «baja» sean «rojo», «alto» y «bajo».
3. **Números** (`level_number`): «Nivel 4», «Nivel IV», «nivel: 4», «Nivel N° 4», «nivel cuatro». No «Nivel 5»,
   «nivel 10» ni «nivel 4.5».
4. **Errata** (`lookup`): un único término de la escala a distancia de edición 1 (Damerau) y de 5 letras o más
   («amarrillo»). Se publica con «≈» en el mapa, «lectura aproximada de …» en la ficha y la incidencia
   `alert-level-approx`. En el umbral del PDF no se acepta: el aviso queda pendiente y escala.

Las capas del SENAMHI publican la palabra de la escala («Nivel 4», «EXTREMO») aunque la fuente escriba «Nivel IV» o
«EXTREMA», y agrupan por ella; el enlace a la capa cita el valor de la fuente, que es el que su filtro encuentra.

Lo que no se tolera, a propósito: otro idioma («ORANGE»), otras palabras («Grado 4», «CATASTRÓFICO»), «muy extremo»,
un número fuera de la escala y una errata a una letra de dos términos. Esos casos son un vocabulario nuevo: abren
`alert-level-unread`.

Encontrado al probarlo: los boletines de la DHN citan al «Sistema Nacional de Alerta de Tsunamis». La regla vieja
lo esquivaba sin saberlo, porque pedía «tsunami» en singular. Con el plural aceptado, cada boletín informativo se volvía
«Alerta de tsunami». Ahora el nombre de la institución se quita antes de leer el estado (prueba con el boletín
28-2026-1).

## Lo que sí no tiene nivel, y cómo se dice ahora

Cada aviso sin nivel lleva `levelStatus` (`enso/severity.py`, `level_status`) con una razón, una etiqueta y una
explicación que el mapa muestra:

| Razón | Etiqueta | Cuándo | Avisos (60 días) |
|---|---|---|---|
| `no-aplica` | Reporte, sin nivel (o Detección, sin nivel) | Reportes de daños del COEN, detecciones de FIRMS: la institución no les asigna nivel | 653 |
| `sin-escala` | Sin escala de niveles | Avisos especiales de oleaje y viento de la DHN (describe la intensidad, no asigna niveles), mensajes «en este momento» del SENAMHI | 41 |
| `multinivel` | Varios niveles | Boletines de corto plazo del COEN: un mapa con zonas de nivel 2 a 4. Cada zona se ve con su nivel en la capa del SENAMHI del mismo aviso | 60 |
| `sin-mapa-hoy` | Sin nivel para hoy | Un aviso vigente cuyos mapas solo dan el nivel de días que ya pasaron. Lo decide la página a la hora de la visita (`sinMapaHoy`, `lib/zones.js`), no la actualización | Sin contar: es desde el 25-12-2026 |
| `no-calculado` | Sin alerta PAGER | Sismos para los que USGS no publicó PAGER; la magnitud es una medida, no un nivel | 40 |
| `en-evaluacion` | En evaluación | La DHN intensifica la vigilancia y aún no dice si hay tsunami | 2 |
| `pendiente` | Nivel pendiente | El nivel está en un documento aún no leído (PDF del COEN, tabla del SENAMHI) | 1 |
| `no-leido` | Nivel no leído | La fuente asigna niveles y no se pudo leer: **abre una incidencia** | 1 (antes del arreglo del lector de la DHN) |
| `sin-regla` | Nivel no revisado | Una fuente de peligros nueva sin regla, o un boletín del COEN de un tipo que ninguna regla conoce: **abre una incidencia** | 0 |

Después del arreglo, de los 1178 avisos: 365 con nivel de color, 15 verdes y 798 sin nivel, todos con su razón.

## Cuándo avisa (incidencias)

`sourcefeed.audit_levels` corre en cada publicación y registra, una por fuente y razón:

- `alert-level-unread`: un aviso de una fuente que asigna niveles a todo lo que publica (`severity.LEVELED`: capas
  del SENAMHI, CENVUL, PTWC, boletines de tsunami de la DHN) llegó sin nivel leído; o un aviso que cita su número
  sigue «pendiente» más de 48 h (`PENDING_HOURS`).
- `alert-level-norule`: una fuente de peligros sin regla en `level_status`. Agregar una fuente obliga a decidir si
  trae niveles.
- `alert-level-conflict`: el PDF del COEN y la capa del SENAMHI dan otro umbral al mismo aviso hidrológico. El mapa
  muestra el del PDF y la ficha marca «≠» con el otro.

`sourcefeed.audit_grey_map` mira el resultado, no las fuentes: `alert-map-grey` si la mitad o más de los avisos de
pronóstico vigentes o próximos (al menos `GREY_MIN` = 4) no tienen nivel ni zonas. `observatory.zone_levels` registra
`idesep-unread` (avisos con número cuyos mapas no se pudieron leer o no coinciden con su vigencia),
`idesep-level-vocab` (un nivel fuera de «Nivel 1» a «Nivel 4» en los mapas) y `aviso-from-maps` (avisos nuevos que se
hallaron en los mapas). `sourcefeed.levels_table` registra `senamhi-avisos-unread`, `-stale` (copia de más de 36 h) y
`-partial` cuando la lista falta, es vieja o no se leyó entera.

El mensaje dice cuántos avisos, los primeros cuatro con su enlace y su razón, y qué revisar. En el mapa esos avisos
figuran «Nivel no leído» con borde de aviso, nunca como verdes ni como «sin nivel».

## Simulación de deriva

`python -m tools.drift_sim` tiene tres mutaciones nuevas:

- `level-vocab` (debe terminar LOUD): el campo NIVEL, INTENSIDAD o COLOR_TEXT de una capa pasa a otro vocabulario
  («Grado 4», «CATASTROFICO», «ORANGE»).
- `level-forms` (debe conservar cada nivel, sin incidencia): el mismo campo escrito de otra forma («Nivel IV»,
  «nivel: 3», «EXTREMA», «MUY  ALTA», «Amarilla», «NARANJAS»). Solo cambian el enlace y el id, porque el filtro de
  la capa cita el valor de la fuente (entrada revisada en `ALLOWLIST`; `tests/test_textnorm.py` comprueba que no
  cambia nada más).
- `status-wording`: la DHN escribe el estado con otras palabras («se informa que…», «no se espera tsunami»).

`tests/test_niveles_de_aviso.py` y `tests/test_textnorm.py` las corren para las capas de quebradas, lluvias, FWI e
hidrológica y para la DHN.

## Qué hacer cuando llega una incidencia

1. Abrir la respuesta archivada de la fuente (`data/archive/feeds/` o la rama `data-archive`) y buscar el campo
   del nivel del aviso que cita la incidencia.
2. Si es un valor nuevo de la escala de la institución: agregarlo a `SCALES` con su orden, citando de dónde sale
   (el `drawingInfo` de la capa, el documento técnico), y una prueba con la respuesta real.
3. Si la institución cambió la redacción: ampliar el lector de esa fuente y guardar la respuesta como prueba.
4. Si el aviso de verdad no tiene nivel: agregar la regla en `level_status` con su razón, nunca un nivel inventado.

## Costos y límites (decisiones tomadas)

- **Una errata se lee, no se calla ni se adivina en silencio**: con distancia 1, ninguna palabra de una escala está a
  menos de 3 de otra (lo prueba `test_fuzzy_candidates_are_far_apart`), así que la errata no puede caer en el nivel
  equivocado. Costo: «rajo» (a 1 de «rojo», 4 letras) no se lee. Las palabras cortas no se aproximan porque una letra
  es un cuarto de la palabra.
- **El día que una capa cambia la grafía del nivel** («EXTREMO» a «EXTREMA»), el enlace del aviso cambia y el aviso
  puede figurar dos veces en el historial (id nuevo). El nivel y el titular no cambian.

- **Muy alto y extremo comparten el rango 3** (rojo) en la escala común del mapa: el mapa tiene tres colores de
  aviso para todas las instituciones; la etiqueta («Peligro extremo») los distingue y la ficha muestra el color
  morado de la capa. Agregar un cuarto rango solo para el FWI cambiaría la leyenda de todas las fuentes.
- **Los avisos de la DHN no se colorean por intensidad** («oleaje moderado», «brisa fresca»): la DHN no publica
  niveles de aviso; convertir su descripción en un color sería inventar una escala.
- **El boletín de corto plazo del COEN no toma un nivel único**: el nivel más alto pintaría de rojo provincias que
  están en amarillo. Su mapa por zonas es una imagen; el mismo aviso ya se dibuja por zonas desde la capa del
  SENAMHI.
- **La lectura del umbral en los PDF depende de la frase «ubicándose en el umbral …»** (17 de 17 PDF de octubre y
  noviembre de 2026). Si cambia, el aviso queda «pendiente» y a las 48 h abre `alert-level-unread`. Los PDF ya leídos
  antes de este cambio se vuelven a leer una vez (`documentos.READ_VERSION`).
- **Un aviso «pendiente» de Telegram sin número no escala**: los mensajes del canal que empiezan «Aviso del SENAMHI»
  sin número se buscan en la tabla por fechas y palabras; si no aparecen, quedan pendientes sin incidencia, porque
  algunos son comunicados y no avisos (uno en 60 días).
