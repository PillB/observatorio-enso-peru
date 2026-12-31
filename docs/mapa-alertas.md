# Mapa de alertas (Noticias)

Arriba de las noticias, un mapa del Perú por departamento muestra dónde hay avisos oficiales **vigentes
ahora**, cuáles **se esperan** y dónde hubo **reportes de daños** en los últimos 7 días. Pasar el cursor
(o enfocar con el teclado) muestra los avisos del departamento; hacer clic filtra la lista de avisos y
las noticias de ese departamento. Los filtros de **momento** (vigentes, próximas, reportes y pasadas),
**nivel** y **antigüedad** se aplican al mapa y a la lista, y quedan en la URL
(`#/noticias?dep=20&fase=ahora&nivel=3&edad=24`). El resumen de arriba cuenta los mismos avisos que la lista de abajo.

Los enlaces que dicen «mapa de alertas» llevan `?ver=mapa`: la página se abre con el mapa a la vista. Sin eso, el mapa
quedaba 1414 px más abajo en un teléfono. Si la persona se mueve o filtra, la página ya no la lleva a ningún lado.

El cuadro que sale al pasar el cursor nunca tapa el departamento ni sale de la ventana, y Escape lo quita
(`public/assets/js/lib/cuadro.js`). Con el dedo no se abre: el detalle sale debajo del mapa. Al pulsar un control, el
foco se queda en él o, si ya no existe, en el título de lo que cambió (`public/assets/js/lib/foco.js`). El control
pulsado tampoco cambia de altura en la pantalla, y lo que estaba abierto («Cómo leer esto», «Ver el mapa como lista») sigue
abierto.

## De dónde sale el nivel

El nivel es siempre **el que publica la institución**; el observatorio decide qué lugares lo llevan (abajo, «Distrito» y
«Provincia y departamento») y el color común cuando la institución no usa colores (`python/enso/severity.py`). Un aviso sin nivel en su fuente se muestra «Sin nivel».

| Fuente | Escala | Campo |
|---|---|---|
| SENAMHI, activación de quebradas (GeoServer del SENAMHI, IDESEP; si no responde, su copia en GEOSINPAD) | Nivel 1 a 4 (verde, amarillo, naranja, rojo) | `NIVEL` de la capa `view_av_activ_qdra` |
| SENAMHI, avisos de precipitaciones para 24 horas (IDESEP; si no, GEOSINPAD) | Nivel 2 a 4 (amarillo, naranja, rojo) | `NIVEL` de la capa `view_aviso24h` (en GEOSINPAD, `SENAMHI_AvisoPP24H`) |
| SENAMHI, peligro de incendios forestales, índice FWI (IDESEP) | Peligro moderado, alto, muy alto o extremo (amarillo, naranja y, los dos últimos, rojo) | `INTENSIDAD` de la capa FWI |
| SENAMHI, avisos hidrológicos (IDESEP; si no, GEOSINPAD) | Umbral amarillo, naranja o rojo de la estación | `COLOR_TEXT` de la capa `aviso_hidro_pub` |
| SENAMHI, avisos meteorológicos (su lista; dentro de cada uno, los mensajes de Telegram y del COEN que lo repiten) | Nivel 2 a 4 (amarillo, naranja, rojo), por zonas y por día | nivel, inicio y fin: la lista de avisos del SENAMHI, que el recolector del Perú copia cada noche (`enso/senamhi_api.py`); zonas por distrito y día: los mapas del aviso en la capa `g_aviso:view_aviso` de su GeoServer (`enso/senamhi_idesep.py`, ver «Zonas por distrito»). Un aviso que no está en la lista toma el nivel de sus mapas |
| COEN, boletines de corto plazo (lluvias intensas, activación de quebradas) | «Varios niveles»: su mapa es una imagen en el PDF | zonas de la capa del SENAMHI del mismo día y tipo (`senamhi_idesep.short_term`, `detail.zones`) |
| IGP, CENVUL | Alerta volcánica verde, amarilla, naranja o roja | nivel del boletín |
| USGS | Alerta PAGER verde, amarilla, naranja o roja (impacto estimado) | solo si USGS la calculó; la magnitud no es un nivel |
| DHN, boletines de sismo y tsunami | No genera tsunami · alerta · alarma | texto del boletín |
| PTWC | Sin amenaza · amenaza de tsunami | texto del mensaje |
| SENAMHI (Telegram) e INDECI (COEN), sin aviso en la tabla | Color del aviso, solo si el texto lo cita | texto |

Para colorear se usa un orden común (`rank`): 1 el nivel más bajo de aviso (amarillo), 2 intermedio
(naranja), 3 el más alto (rojo). La etiqueta que se ve es la de la institución.

**Vigencia** (`valid`): la que declara el aviso («del 22 al 24 de octubre», «VIGENCIA: 21-10-2026 (13:00 h)
al 22-10-2026 (13:00 h)», «próximas 24 horas»). El navegador compara la hora actual con esa vigencia para
decir si un aviso es próximo, está vigente o venció. Los estados actuales sin fin declarado (un volcán,
«en este momento») se consideran en curso por unas horas (`CURRENT_HOURS`) y luego recientes; no
es una vigencia de la fuente y el sitio lo dibuja distinto. Un aviso de río rige mientras esté en la lista del
SENAMHI, con una lectura de 24 horas o menos, y no por un plazo fijo: [la regla](niveles-de-aviso.md), en `enso/rios.py`.

Cuando una capa se lee de GEOSINPAD porque el GeoServer del SENAMHI no respondió, el estado de la fuente guarda el
error del principal (`primaryError`), así la caída de uno no se calla aunque el mapa siga completo, y `copyFrom` y `noticeDay` dicen de quién es la copia y de qué día
es su aviso: el mapa y el Boletín lo muestran. Esa copia va hasta un día atrás. La de quebradas y la de lluvias sirven solo mientras
rige su aviso, de las 12:00 de su día a las 12:00 del siguiente en Lima (`enso/respaldos.py`); a la medianoche no pasa nada, porque el
de ayer sigue rigiendo. Terminada, vacía, cortada, con filas de dos días, sin fecha o con la de mañana, la fuente cuenta como no leída
(`copyRejected`). La misma regla vale para lo que guardó un recolector, también del peligro de incendios; una capa vacía que se guardó
vale 24 horas.

El mapa nombra toda fuente de avisos que no se leyó, con copia o sin ella, y avisa que un lugar sin color puede tener un aviso
(`lib/copias.js`). No cuentan los focos de calor ni los sismos medidos, que nunca dan un nivel.

**Lugar**: los publicados por la georreferenciación (confianza ≥ 0,5). Los aproximados (< 0,8, sin revisar
en la consola) se marcan «≈»; los revisados en la consola, «lugar revisado».

## Zonas por distrito: un aviso, varios niveles

Un aviso meteorológico del SENAMHI trae, por cada día, un polígono por nivel (zonas de nivel 2, 3 y 4 el mismo día).
`enso/senamhi_idesep.py` lee esos mapas de `g_aviso:view_aviso` (la descarga «GeoJSON» de la propia página del aviso,
que responde desde fuera del Perú) y `enso/zonas.py` decide qué nivel toca a cada distrito. Todo el detalle, con las
alternativas medidas y la verificación contra el SENAMHI, está en [niveles-de-aviso.md](niveles-de-aviso.md#un-aviso-varios-niveles-cada-lugar-con-el-más-alto-que-le-toca).

- **Qué aviso es**: el de una entrada de la lista del SENAMHI es el suyo. Si el aviso no está en la lista, sale del mensaje de Telegram («aviso meteorológico 528») o del «N°» del COEN; un mensaje
  sin número se busca por sus fechas y su fenómeno (`find_number`, `FEN_WORDS`). Antes de usar los mapas se comprueba
  que el primero empieza el primer día de la vigencia del aviso (el número vuelve a 1 cada año); si no, el aviso queda
  como estaba y se registra `idesep-unread`. Un nivel fuera de «Nivel 1» a «Nivel 4» registra `idesep-level-vocab`.
- **Distrito**: el nivel más alto que cubre al menos el 5 % de su superficie (`zonas.MIN_SHARE`) en una grilla de
  0,02° (≈2,2 km, `zonas.CELL`) sobre los límites del INDECI. **Provincia y departamento**: el más alto de sus distritos.
- **Hoy, con rayas de lo que viene**: el color es el nivel de los días ya empezados (hora de Lima). Si un día siguiente
  del aviso, u otro aviso próximo, trae un nivel más alto, el lugar lleva rayas de ese nivel sobre su color; si hoy no
  hay nada, rayas sobre gris. Un nivel que baja no se raya (`zonas.split_levels` en Python, `zoneSplit` en
  `public/assets/js/lib/zones.js`, con pruebas de los mismos casos en ambos lados).
- **Desglose**: al pasar por un departamento se ven sus provincias con su nivel («Naranja · luego Rojo») y cuántos
  distritos hay de cada color; al elegirlo, el mapa dibuja cada distrito con su nivel.
- **Resumen** («El nivel más alto ahora: Nivel 4 de SENAMHI en Piura, Tumbes…»): nombra solo los departamentos donde
  el aviso llega a ese nivel (`peakDeps`), no todos los que toca.
- Las zonas mandan sobre los lugares del texto: «la sierra centro» del titular no pinta Lima si el mapa no la cubre.
- **Mapa gris**: `sourcefeed.audit_grey_map` registra `alert-map-grey` si la mitad o más (y al menos 4, `GREY_MIN`) de
  los avisos de pronóstico vigentes o próximos no tienen nivel ni zonas. Los avisos grises por diseño (oleaje de la DHN,
  «sin escala», reportes «no aplica») no cuentan.

El boletín por correo ([boletin.md](boletin.md)) y Mi zona ([mi-zona.md](mi-zona.md)) usan la misma regla. Bajo el
resumen, una nota (`alertmap.scopeNote`) dice cuándo se revisaron las fuentes («Fuentes revisadas hace 3 h», resaltado
si pasan de 12 h: lo emitido después aún no está) y que el mapa cuenta todos los peligros (también calor, frío, viento,
incendios y sismos) mientras el Boletín cuenta solo lluvias, huaicos, inundaciones y oleaje (`boletin.FEN_HAZARDS`):
por eso el Boletín puede tener menos departamentos en rojo el mismo día.

## Formas y puntos (más fino que el departamento)

Encima de los departamentos, la capa «Formas y puntos» (encendida al abrir) dibuja lo que cada aviso dice con más
precisión. Viene en `detail` de cada alerta de `feed.json` (`sourcefeed._detail`):

| Qué | De dónde | Cómo se dibuja |
|---|---|---|
| **Zona del aviso** (`shapes`) | Polígonos de las capas del SENAMHI (IDESEP): precipitaciones de 24 horas (o su copia en GEOSINPAD) y peligro de incendios forestales (FWI), simplificados a unos 2 km | Un borde de rayitas, sin relleno, solo si el aviso está vigente o es próximo |
| **Distritos con quebradas** (`areas`) | La capa de activación de quebradas trae cada quebrada (unas decenas de hectáreas); la consulta las cuenta por nivel, fecha y distrito | Puntitos oscuros sobre el distrito. Un distrito en avisos de varios niveles se dibuja una vez, y su cuadro dice el nivel y cuántas quebradas trae cada aviso |
| **Estación hidrológica** (`points`, rombo) | `LATITUD` y `LONGITUD` de la estación en la capa de avisos hidrológicos, con su río y la cuenca que le asigna el SENAMHI | En todas las fases |
| **Epicentro** (círculo) | El punto de USGS, con su magnitud, su profundidad y la incertidumbre (5 km si lo revisó un sismólogo, si no 10 km) | |
| **Volcán** (triángulo) | La cumbre según el Global Volcanism Program del Smithsonian (`hazardparse.VOLCANO_POINTS`), con su enlace | |
| **Focos de calor** (punto chico) | FIRMS agrupado en celdas de 0,1° (unos 11 km); el tamaño crece con los focos | |
| **Centro poblado** (anillo) | Los que nombra el reporte del COEN o su PDF, buscados solo dentro del distrito del reporte (`lugares.localities`, `documentos.table_localities`); un nombre repetido en el distrito no se elige | |
| **Río, quebrada o laguna** (círculo con borde punteado) | El que nombra el reporte («activación de la quebrada Pedregal»), con la palabra que dice qué es, buscado solo dentro del distrito del reporte en la Carta Nacional del IGN (`aguas.waters`) cuando no nombra un centro poblado. Solo si su tramo en el distrito es corto (10 km o menos y menos de tres cuartos del radio del distrito): un río que cruza el distrito no dice dónde fue | El círculo punteado es su tramo (el radio) |
| **Provincia expuesta** (trazo de la provincia) | Las provincias que el COEN lista como expuestas en su boletín de avisos de corto plazo (`documentos`, `sourcefeed._detail`) | Solo el borde, debajo de los distritos. Si el aviso ya tiene niveles por distrito, la provincia expuesta no se dibuja: su trazo gris tapaba el rojo y su cuadro no decía el nivel |

**Un color, un significado**: el relleno de un departamento es siempre su nivel, el de la leyenda. Las formas no llevan
relleno de color, porque se mezclaban con él: el rojo se veía granate, el naranja marrón y el amarillo oliva. Los
distritos toman su color solo dentro del departamento elegido, y es el mismo de la leyenda. La leyenda nombra solo lo que
está dibujado. Las formas van debajo del anillo del departamento elegido. Pasar el cursor por una forma o un punto muestra
qué es, el nivel del departamento, el aviso y, si se sabe, el río, la cuenca y la incertidumbre. En la lista de alertas, cada aviso con un centro poblado, un río o una cuenca lo dice con una etiqueta
(`alertmap.fineTags`). La capa «Cuencas (ANA)» (apagada al abrir) dibuja las 231 cuencas e intercuencas de la ANA
(`public/assets/cuencas-mapa.json`, `python -m tools.build_cuencas_mapa`). Para no pesar, `feed.json` lleva hasta
400 puntos y 600 distritos por aviso.

## La lista de abajo

- **Orden**: primero los avisos vigentes y próximos, del nivel más alto al más bajo; al final, los reportes y los pasados
  (`alertmap.orderItems`). Dentro de cada nivel, el más nuevo. La cronología de la versión D usa el mismo orden: antes iba
  por fecha y dejaba avisos rojos fuera de los 14 que muestra.
- **Por partes** (`public/assets/js/lib/lista-larga.js`): la página crea 20 filas y siempre dice cuántas son de cuántas. Si faltan
  avisos por ver, dice de qué nivel son («Quedan 42: 1 en rojo, 15 en naranja…»). Los filtros y el buscador miran la lista
  entera, no solo lo que se ve. Antes, «Perú» creaba sus 2466 noticias de una vez: 747 799 px en un teléfono.
  Un doble toque en «Ver más» no abre la noticia que aparece debajo del dedo.
- **Fecha**: cada noticia muestra la fecha de su última nota, que es la que ordena la lista. Si la primera es de otro día,
  también lo dice («desde el 23 de diciembre»).
- **Cronología**: una barra es un aviso, y tocarla lleva a ese aviso en la lista. No filtra por su departamento.
- **La página abierta**: cada 5 minutos el mapa y la lista se revisan juntos. Un aviso que empieza a medianoche pasa a
  «Vigente» en los dos.
- **Enlaces**: el título lleva a la página del aviso. Varias capas del SENAMHI no tienen una página por aviso: su dirección
  abre un archivo de datos que nadie entiende. En `feed.json`, `url` es la página para personas (la del aviso o, si no
  tiene, la de la institución, y entonces `urlOf` dice `institucion`) y `dataUrl`, lo que leyó el observatorio. Las vistas
  abren la primera y ofrecen el archivo con su nombre, «archivo de datos». Lo arma `python/enso/enlaces.py`; la misma
  regla está en `public/assets/js/lib/enlaces.js` para las ediciones anteriores, que solo traen `url`.

## Limitaciones conocidas

- La lista por partes no deja buscar con el navegador (Ctrl+F) ni imprimir lo que aún no se pidió. Por eso las noticias
  tienen su propio buscador, que mira todas y no distingue tildes ni mayúsculas.

- Los avisos meteorológicos del SENAMHI salen de su lista (desde el 25-12-2026); lo que llega por su canal de Telegram y por el COEN viene sin nivel. Desde el 17-12-2026
  el nivel y las zonas salen del GeoServer del SENAMHI (ver «Zonas por distrito»). Antes salían de la tabla de
  `?p=aviso-meteorologico` (`enso/senamhi_avisos.py`), que solo responde desde el Perú y ese día pasó a ser la
  aplicación `observatorio.senamhi.gob.pe` (sin filas en el HTML; su API tampoco responde fuera del Perú). El
  recolector del Perú sigue guardando la página cada noche y `senamhi_avisos` sigue leyéndola como **respaldo**: si
  vuelve a traer filas, da el nivel a los avisos que el GeoServer no cubra. En ese caso el grupo de alertas de
  `feed.json` dice de qué copia salen (`levelsFrom`: `copyAt`, `archive`, cuántos avisos trae), cada nivel enlaza el
  aviso y la copia archivada (`severity.basisUrl`, `severity.basisArchive`), una copia de más de 36 horas anota
  `senamhi-avisos-stale`, y si no se lee ni la lista del servicio de la aplicación ni la página, `senamhi-avisos-unread`:
  los avisos que ni Telegram ni el COEN difunden no se ven hasta que vuelva.
  Un aviso emitido después de la última corrida del pipeline queda «Nivel pendiente» hasta la corrida siguiente.
- La lista del SENAMHI se copia una vez por noche. El aviso que sale después se busca en cada corrida por su número en los mapas
  del GeoServer (`enso/avisos_mapas.py`): sale con su nivel, sus zonas y sus días, y con el fenómeno en vez del título, que los
  mapas no traen, hasta que llegue la lista (`fromMaps` en `feed.json`; la corrida anota `aviso-from-maps`). Si el GeoServer
  tampoco responde, ese aviso no se ve; los que la publicación anterior ya había tomado de los mapas se conservan, con sus zonas,
  mientras rijan. Un boletín del COEN que trae su número sin decir los días va dentro de esa entrada.
- Los avisos meteorológicos traen regiones («costa norte y sierra»), no departamentos. Los departamentos están
  en el **PDF** que el COEN enlaza en la página de cada boletín (ver «Del aviso al documento»). La entrada
  del mismo aviso (mismo año y número) toma esos departamentos, si están en las regiones de su título
  (`geo.via` dice de qué boletín salen). Si ningún canal trae el PDF, se usan los departamentos de las regiones
  que nombra el aviso (`senamhi_avisos.REGIONS`), con confianza 0,6: el mapa los marca «≈» y la ficha dice
  «lugares: regiones que nombra el aviso». Un aviso sin región reconocible sigue en «avisos sin departamento».
  Con zonas del GeoServer, los departamentos salen de ellas y no del texto. La capa de precipitaciones de 24 horas
  (`senamhi-lluvias`, IDESEP o GEOSINPAD) trae polígonos y colorea los
  departamentos con su nivel desde la nube, sin depender del recolector.
- Un aviso del SENAMHI que trae su dibujo y no una lista de distritos (precipitaciones de 24 horas, peligro de incendios)
  toma los distritos que su dibujo toca (`senamhi_idesep.drawn_zones`). Antes valía en todo el departamento que su título
  nombra: una franja de nivel 4 en el norte de Lambayeque ponía «Nivel 4» en todos sus distritos. Si el dibujo no llega al
  5 % de ningún distrito de un departamento que el aviso nombra, ese departamento toma los distritos que el dibujo toca
  aunque sea en una celda; si no toca ninguno (el tope de anillos quita los trozos chicos), queda entero. Ningún
  departamento nombrado se queda sin aviso.
- «Verde» en el filtro es lo que la fuente declara sin peligro. Un aviso por zonas nunca es «Verde», tampoco donde su nivel
  aún no empieza.
- Con un nivel y un momento elegidos, «Vigentes ahora» mira el nivel de hoy y «Próximas», el que viene: un aviso amarillo hoy
  y rojo mañana sale en «Rojo · Próximas» y no en «Rojo · Vigentes ahora». Un departamento que no cumple el filtro se anuncia
  «sin avisos con este filtro», no «sin avisos».
- Pasado el día en que sus mapas lo tenían más alto, un aviso lleva el nivel más alto de los días que le quedan
  (`sinMapaHoy`, la misma regla que `boletin._top_rank`).
- El resumen de arriba dice el nivel más alto **de hoy** y dónde, y aparte el que viene si es mayor. En la versión D, una
  barra nombra primero los departamentos donde el aviso tiene el nivel de la barra.
- Un aviso en unos distritos colorea todo el departamento en las versiones A, C y D (el color dice «en
  algún lugar del departamento»). La versión B dibuja cada lugar.
- El mapa es tan reciente como la última actualización (23:37 y 12:17 en Lima, y cuando llega una copia nueva); el pie lo dice.

## Del aviso al documento (`python/enso/documentos.py`)

La página de cada publicación del COEN es una portada con un botón «Descargar archivo»; el detalle está en el
PDF. Cada corrida lee la página y el PDF de las publicaciones de los últimos 7 días que aún no leyó (como
mucho 40 por corrida y 3 minutos; los avisos primero, luego los reportes sin distrito; 3 intentos por
publicación) y lee:

| Publicación | Qué se lee del PDF | Lugar que publica |
|---|---|---|
| Aviso meteorológico | «… DEPARTAMENTOS EXPUESTOS: AMAZONAS, ÁNCASH, … Y TUMBES» (o «de posible afectación», con «Prov. Const. del Callao» en cualquiera de sus formas), el tema, la vigencia y el párrafo del aviso | Departamentos |
| Aviso hidrológico | «…en el departamento de LORETO (Prov. Mariscal Ramón Castilla)» y la fila de la estación («Amazonas Puerto Alegría Yavari 59.54 58.78») | Distrito de la estación (si no se lee, la provincia) |
| Aviso de corto plazo (lluvias intensas, activación de quebradas) | Tabla «DEPARTAMENTOS · PROVINCIAS EXPUESTAS» y «VIGENCIA: 25-10-2026 (13:00 h) al 26-10-2026 (13:00 h)» | Provincias (por departamento si son más de 25) |
| Aviso de oleaje | Tramos del litoral (norte, centro, sur) | Departamentos costeros de esos tramos |
| Reporte de emergencia | Tabla «UBICACIÓN» (departamento, provincia, distrito); si la tabla es una imagen, la descripción («…distrito Challhuahuacho, provincia de Cotabambas.») | Distritos |

El resumen que se publica pone primero el tema, la vigencia, el umbral de la estación y los lugares, y al final el párrafo
del aviso: si no entra en 1300 caracteres, se recorta el párrafo y se dice «… (sigue en la fuente)»
(`textnorm.fit_text`). Hasta diciembre de 2026 el orden era el inverso, con 600 caracteres: el boletín 432 no nombraba
ninguno de sus 20 departamentos.

En los boletines de corto plazo, pypdf corta la celda de cada departamento en líneas, a veces en medio de un
nombre («Carlos / Fermin Fitzcarrald», «San / Pablo», «Santiago de / Chuco»): se une la celda antes de separar
por comas («*Callao» en la fila de Lima es la Provincia Constitucional). Antes se perdían de 1 a 3 provincias por
boletín.

En los reportes, pypdf pega y parte las celdas de la tabla («LOCUMBAJORGE BASADRETACNA», «PAMPASAN LUISCARLOS», «PASCO OX
APAMPA»): los nombres de 4 letras o más se buscan también en el texto sin espacios, pero no dentro de otro nombre
del gazetteer que también aparece («TOMAS» no es Omas, «CHONGOS» no es Hongos, «ALTO PICHIGUA» no es Pichigua).
Se aceptan los alias del COEN (Kimbiri, Seclla, Mariscal Gamarra, San Juan de Iscos). Un departamento sin
provincia ni distrito cuando otro sí los tiene es un centro poblado de ese nombre («… ANDAMARCA HUÁNUCO»).

Si el PDF no es de la publicación (la página del COEN a veces enlaza el de otra: «…Ccapi (Cusco)» con el reporte
de Huancabamba, Piura; un boletín de corto plazo con un reporte de emergencia), no se usa: queda como
`no-coincide` en `news/documentos.json`, se reintenta hasta 3 veces por si el COEN corrige la página, y la
publicación conserva el lugar de su titular. Lima y Callao cuentan como uno al comparar.

Lo leído entra como lugares de campo (confianza 0,95) en `geoHint.geo` y reemplaza la ubicación por el
titular; el aviso enlaza el PDF (`document`, «informe completo (PDF)») y el mapa lo abre en lugar de la portada.
Se publica en `news/documentos.json` (21 días) y la corrida siguiente no lo vuelve a pedir; como el histórico
es de solo anexar, se aplica en memoria a cada publicación, también a las que ya estaban guardadas.

El portal del COEN no responde fuera del Perú desde el 21-12-2026: los feeds, las páginas y los PDF se leen de la copia
del recolector del Perú. Como el RSS del COEN trae solo sus últimas ~14 publicaciones (unas horas de reportes), el
recolector pide también sus páginas anteriores, hasta 72 horas atrás, y baja hasta 80 publicaciones por noche con su PDF.
Si aun así queda un hueco, la corrida anota `coen-feed-gap`. Los boletines se leen además de la búsqueda de WordPress
(`indeci-coen-boletines`, `…/emergencias/feed/?s=boletin+informativo`). Los
boletines sísmicos y el resumen diario de peligros no son avisos y se omiten.

**Prueba hacia atrás**: `python -m tools.documentos_backtest --items news/items.jsonl --out /tmp/bt --feed
'https://portal.indeci.gob.pe/emergencias/feed/?s=reporte&paged=5'` compara los lugares del PDF con el
titular de cada reporte (falsos positivos y negativos) y la aproximación por regiones con los departamentos
de cada aviso. Resultados (272 publicaciones de agosto a octubre de 2026): `docs/documentos-backtest.md`.

## Vistas de detalle: por cuenca y distritos con su historia

Arriba del mapa, junto al título, un selector cambia lo que dibuja el mismo mapa (no agrega tableros debajo):
**Resumen** (la versión A–D de abajo) o uno de dos **detalles**. El estado queda en la dirección
(`#/noticias?vista=cuencas`), también con «Resumen» (`vista=resumen`): quien recibe el enlace abre la misma vista. La
versión A–D de «Resumen» no va en el enlace: cada quien ve la suya, salvo con `?version=`. Si no llegan los datos de un
detalle, la vista sigue elegida y el lugar del mapa lo dice, con «Reintentar»; si en «Resumen» no llega el contorno de los
distritos, también, pero solo cuando algún aviso de los que se ven los pinta (`paintsShapes`). «Resumen» no espera a los
distritos más de 2 segundos: sale el mapa por departamento, dice que los está cargando y los agrega al llegar.

- **Por cuenca**: las 231 unidades hidrográficas de la ANA (`assets/cuencas-mapa.json`), coloreadas con el nivel más
  alto de los avisos que las tocan; rayado si ese nivel es solo de un aviso próximo. Un aviso toca una cuenca por
  sus distritos (el distrito de una cuenca es el que tiene el 80 % o más de su superficie en ella, como en la memoria
  de desastres) o por el centro poblado o el río que nombra. Al lado, las cuencas con avisos vigentes o próximos,
  primero el nivel más alto y, entre iguales, la que más daños tuvo antes; cada una abre su ficha con sus avisos y su
  memoria («1 351 registros, 56 temporadas con registros desde 1970…») y un enlace a su vista en la memoria de
  desastres (`#/memoria?vista=cuencas&cuenca=…`).
- **Distritos y su historia**: los distritos en aviso, rellenos con la parte de los años de DesInventar (1970-2015)
  con daños en cada uno (la misma escala que la memoria) y con el borde del nivel de sus avisos. Un aviso toca un
  distrito si lo nombra, si nombra su provincia (o la expone un aviso de corto plazo), si tiene quebradas en aviso,
  si nombra un centro poblado o un río del distrito, o, para un aviso vigente o próximo del SENAMHI con zona, si el
  centro del distrito cae dentro de ella. La ficha dice por cuál de esas razones está y enlaza su ficha en la memoria.

Un aviso que solo nombra departamentos no entra en los detalles (el panel dice cuántos hay: siguen en el resumen).
La memoria es lo que pasó antes, no un pronóstico; el panel lo dice. Los datos de la memoria vienen de
`assets/historico/historia.json` (una fila por distrito, provincia y cuenca, de `python -m tools.build_historico`) y
se piden solo al abrir un detalle. Funciones: `alertDistricts`, `alertUnits` y `detailView` en
`public/assets/js/alertmap.js`.

## Versiones A, B, C y D

| Versión | Qué muestra |
|---|---|
| A · Semáforo por departamento | Departamentos coloreados por el nivel más alto; número de avisos activos |
| B · Pulsos por lugar | Un círculo por distrito, provincia o departamento con avisos; late solo un aviso rojo vigente |
| C · Panel | Mapa, matriz nivel × momento (cada celda filtra) y los diez primeros departamentos por su nivel más alto, con cuántos hay en total y dónde están los demás |
| D · Cronología | Mapa y línea de tiempo de la vigencia de cada aviso, de ayer a cuatro días adelante |

La versión (y la vista: resumen o detalle) de una primera visita se sortea: al azar mientras no haya una ganadora y,
cuando la hay, la ganadora para 4 de cada 5 personas y otra al azar para el resto, para seguir midiendo. Quien elige
otra en «Versión del mapa» o en el selector de vistas la deja como predeterminada en su navegador.
`#/noticias?version=B` y `#/noticias?vista=distritos` muestran una versión o una vista sin cambiar la elegida.

### Analítica anónima y decisión

Hay cinco experimentos, cada uno con su clave en el navegador (`public/assets/js/ab.js`):

| Experimento | Qué se sortea | Versiones | Qué es «uso» |
|---|---|---|---|
| `mapa` | La versión del mapa de alertas en el resumen | A, B, C, D | filtró, eligió un área o abrió algo desde el mapa |
| `noticias` | La vista con que abre el mapa de Noticias | resumen, cuencas, distritos | ídem |
| `memoria` | La vista con que abre el mapa de la memoria de desastres | resumen, cuencas, puntos, riesgo | ídem |
| `boletin` | La forma del boletín ([boletin.md](boletin.md#tres-formas-experimento-abc)) | mapa, mosaico, ficha | ídem |
| `sitio` | La versión de todo el sitio ([analitica-uso.md](analitica-uso.md)) | A, B | abrió una segunda pestaña |

`functions/_lib/ab.js` (ruta `/api/ab/*`) suma contadores por **día, experimento, versión y evento** en la tabla
`ab_exp` de la base D1 `GEO_DB` (la de la consola; la tabla `ab_daily` de antes, solo del mapa A–D, se sigue leyendo).
No guarda IP, identificadores ni cookies. Cada visita manda, al ocultarse o cerrarse la página, un aviso por
experimento con lo que hizo: `view`, `chosen` (la vio siendo su versión elegida), `hover`, `select` (filtró o eligió un
área desde el mapa), `detail` (abrió un aviso, una ficha o un registro), `use` (hizo `select` o `detail`), `choose`,
`leave` y `keep` (volvió otro día con la versión elegida). Cada evento cuenta **una vez por visita**, aunque la página
se oculte y vuelva. Con «No rastrear» o Global Privacy Control no se manda nada. Hay un tope de 20 000 sumas por día
para no gastar las escrituras de la consola.

**Qué visitas deciden.** La unidad que se sortea es el navegador (la versión queda en `localStorage`), así que la
decisión usa **una observación por navegador**: su primera visita, si su versión salió del sorteo parejo y el enlace
no traía parámetros (`?version=`, `?vista=`, `?sitio=`, `?nivel=`…, que pueden fijar lo que se ve; `vista=resumen`, que
Noticias y la Memoria escriben siempre, solo cuenta como uno en los dos experimentos de vistas) y la versión quedó
guardada (sin `localStorage` cada carga sortea de nuevo y el mismo navegador contaría muchas veces). Esa visita manda
además `rview` (la vio) y `ruse` (la usó) a la **versión sorteada**, aunque en esa misma visita la persona elija otra
o vea una vista previa: es el análisis por intención de tratar, que mide justo lo que se decide (qué versión dar por
defecto a quien llega). No deciden: las visitas de quien ya eligió (se eligieron a sí mismas: quien elige una versión
y vuelve a diario la «usa» más, sin que la versión sea mejor), las que llegan con un enlace (si se excluyeran solo
cuando la versión del enlace no es la sorteada, la exclusión dependería de la versión), las de quien vuelve (no son
independientes: el intervalo de Wilson supone una observación independiente por intento) y las de la ganadora puesta a
propósito (ver abajo). Esas visitas siguen en los totales de `#/variantes`.

**Decisión** (`decide`): la tasa `ruse / rview` de cada versión en los últimos 60 días, con su intervalo de Wilson al
95 %. Gana una versión solo si todas tienen al menos 200 primeras visitas sorteadas, **el reparto de esas visitas es el
que da el sorteo** y el límite inferior de su intervalo supera el límite superior de todas las demás. El control de
reparto (SRM, *sample ratio mismatch*; Kohavi, Tang y Xu, *Trustworthy Online Controlled Experiments*, cap. 21) es un
χ² de bondad de ajuste a partes iguales con umbral p < 0,0005 (Fabijan et al., *Diagnosing Sample Ratio Mismatch in
Online Controlled Experiments*, KDD 2019); solo se prueba con 5 o más visitas esperadas por versión. Un desajuste quiere
decir que algo pierde visitas de una versión (avisos que no llegan, una versión que falla al dibujarse, robots), y
entonces ninguna tasa es de fiar: no hay ganadora y `#/variantes` lo dice con su χ² y su p.

`GET /api/ab/defaults` devuelve la ganadora de cada experimento (o `null`) y se guarda una hora en el borde; el navegador
la pide una vez al día y nunca espera más de 1,2 s antes de dibujar el mapa (`sitio.js` no la espera). Con ganadora,
4 de cada 5 primeras visitas la reciben (sin entrar en la decisión) y el resto sale del **sorteo parejo entre todas,
la ganadora incluida**, que sí entra: así la muestra que sigue midiendo es pareja, se puede comparar con la ganadora y
el control de reparto sigue valiendo. Antes el resto recibía una de las *otras*, y la ganadora solo sumaba visitas
puestas a propósito, de otra época y en otra proporción.

Las visitas anteriores a este cambio no traen `rview`/`ruse`: cuentan en los totales, no en la decisión (ninguna
versión había ganado: con el tráfico de noviembre de 2026, 3 a 29 visitas por versión en 60 días, casi todas de quienes
ya habían elegido, no había decisión que perder).

**Límites que quedan, medidos** (simulación A/A y A/B de la regla con uso de 20 %, 20 visitas por versión y día, comprobada con una
reimplementación independiente de 5 000 a 40 000 repeticiones; la prueba A/A de una sola mirada está en
`python/tests/js/ab.test.mjs`):

| Límite | Qué pasa | Alternativa recomendada | Costo |
|---|---|---|---|
| Mirar todos los días con ventana móvil de 60 días | Dos versiones iguales, 20 visitas por versión y día, un año: alguna «gana» en el 20 % de los casos (0,55 % con una sola mirada a los 60 días; con tres versiones, 3,5 %; con cuatro, 1,2 %). La ventana móvil renueva la muestra cada 60 días: son varias pruebas, no una | Prueba secuencial siempre válida (secuencia de confianza de mezcla normal, Howard et al. 2021; mSPRT, Johari et al. 2017) sobre la muestra acumulada desde el inicio, con Bonferroni entre pares | Tarda ~1,4 veces más en declarar una diferencia real (0,30 frente a 0,20, dos versiones: mediana de 19 días en vez de 14); con la ventana móvil, la misma prueba baja el 20 % a ~10 %, no a 5 %; sobre la muestra acumulada, a ~3 % |
| 200 visitas por versión no es un tamaño calculado | Con 200 y uso de 20 %, la regla solo da ganadora 8 de cada 10 veces con ~16 puntos de diferencia (20 % → 36 %, 80 % relativo; cálculo exacto con la binomial); una prueba z al 5 % necesitaría ~12 | Fijar antes el efecto mínimo que importa: para 5 puntos (20 % → 25 %) con 80 % de potencia y α = 0,05 hacen falta ~1 090 primeras visitas por versión | Con el tráfico actual, años |
| Novedad | La primera visita mide la primera impresión, no el uso de quien se acostumbró | Mirar `keep`/`leave` como métricas de guarda | — |
| «Uso» depende de la versión | Una versión con más cosas que tocar suma más `select`/`detail` sin ser mejor (boletín: la ficha casi no tiene mapa) | Una métrica común a todas (volver otra semana, tiempo hasta encontrar un aviso) | Pide más datos o un identificador |
| Avisos al salir | `sendBeacon` en `pagehide`/`visibilitychange` se pierde a veces en móviles (pestaña matada, bfcache); si una versión hace salir distinto, se pierde distinto | Lo detecta el control de reparto; mandar `rview` al dibujar, no al salir | Una escritura más por visita |
| «No rastrear» y GPC | Quien los usa no entra en la muestra: la comparación vale para quien no los usa | Ninguna sin rastrear a quien pidió que no | Validez externa, no interna |
| Robots | El mismo origen se falsifica con un `curl`; el tope diario limita, no filtra. Un navegador automático con almacenamiento nuevo en cada corrida (y una ventana privada del equipo) cuenta como primera visita cada vez: con la métrica nueva pesa más que antes, aunque reparte por igual entre versiones | El control de reparto los delata si cargan una versión más que otra | Sin identificador no hay deduplicación |

La deduplicación por persona con una sal anónima que rota cada día (como Plausible) daría visitantes únicos por día,
pero guarda un hash derivado de la IP: se descartó para mantener «ni IP, ni identificadores, ni cookies».

Resultados: `https://<sitio>/#/variantes` (no está en el menú: los experimentos con su tasa de uso, su intervalo
y la decisión) o `GET /api/ab/stats?days=30`.

Informe reproducible: `cd python && python -m tools.ab_report [--file copia.json] [--merges-from-git]` (salida 0
informe, 2 no se pudo leer la estadística). Además de las tasas, separa las visitas del sorteo de las de una versión
elegida (`chosen`), prueba el desbalance de la muestra (SRM) frente al reparto de `assign()`, comprueba la coherencia
de los contadores (`leave` ≤ `choose`; `max(select, detail)` ≤ `use` ≤ `select + detail`), calcula a qué ritmo se
llegaría a 200 visitas por versión dentro de la ventana de 60 días y la potencia de la regla (sus falsos positivos
exactos y la diferencia mínima que detecta). Prueba: `tests/test_ab_report.py`, contra la copia real del 2026-11-21
en `tests/fixtures/ab/`. Lo que la regla y los datos pueden y no pueden decir hoy está explicado en ese informe.

## Mantenimiento

- `public/assets/peru-map.json` se regenera con `python -m tools.build_peru_map` (límites del INDECI,
  GEOSINPAD). Tiene un punto por cada provincia y cada distrito del nomenclátor; si un aviso nombra un código
  sin punto, la versión B lo dibuja en su provincia o su departamento, nunca lo omite.
- Pruebas: `tests/test_mapa_y_noticias.py` (colores, cuentas, foco, cuadro, lista y enlaces, como se ven en la página),
  `tests/test_enlaces.py`, `tests/test_severity.py`, `tests/test_alert_map.py` (incluye la API, la decisión y las vistas de
  detalle con `node --test`) y, en los recorridos de navegador, `test_alert_map_filters_the_news_and_remembers_the_version`,
  `test_news_detail_views_show_alerts_by_basin_and_district_with_their_history` y
  `test_a_shared_link_shows_its_view_without_changing_the_chosen_one`.
