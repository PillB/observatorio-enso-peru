# Memoria de desastres

La pestaña **Memoria de desastres** (`#/memoria`) reúne en un solo catálogo los desastres de origen climático del Perú
desde 1970, con registros de archivo desde 1559: inundaciones, desbordes, huaycos, deslizamientos, lluvias intensas, oleajes, sequías, heladas, incendios
forestales y otros. Cada registro está ubicado en su distrito (UBIGEO del INEI), fechado, clasificado y enlazado a su
fuente, y dice qué otras fuentes (reportes del COEN, prensa) cuentan lo mismo. Sirve para prepararse: si un Niño como
los anteriores vuelve, lo más probable es que vuelva a golpear donde ya golpeó. Y sirve para la pregunta de la
prevención: cuántas de esas emergencias ocurrieron donde el Estado ya tenía el peligro identificado.

> No es un sistema de alerta. Los avisos oficiales son los del ENFEN, el SENAMHI y el INDECI.

## Contenido

1. [Qué pregunta responde](#qué-pregunta-responde)
2. [Fuentes](#fuentes)
3. [Columnas del catálogo](#columnas-del-catálogo)
   - [Más fino que el distrito: centros poblados, ríos y cuencas](#más-fino-que-el-distrito-centros-poblados-ríos-y-cuencas)
4. [Clasificación del peligro y del evento](#clasificación-del-peligro-y-del-evento)
5. [Fuentes que cuentan el mismo evento](#fuentes-que-cuentan-el-mismo-evento)
6. [Reglas de calidad](#reglas-de-calidad)
7. [Conciliación de cifras](#conciliación-de-cifras)
8. [Indicadores](#indicadores)
9. [Validación](#validación)
10. [Cómo usar los indicadores](#cómo-usar-los-indicadores)
11. [Peligro identificado hoy (contexto)](#peligro-identificado-hoy-contexto)
12. [¿Se sabía antes? Peligros documentados y emergencias](#se-sabía-antes-peligros-documentados-y-emergencias)
13. [La pestaña](#la-pestaña)
   - [Tabla de registros y descargas](#tabla-de-registros-y-descargas)
14. [Evidencia sobre la prevención desde los años 90](#evidencia-sobre-la-prevención-desde-los-años-90)
15. [Límites](#límites)
16. [Reproducir y actualizar](#reproducir-y-actualizar)
17. [Cosecha en GitHub Actions](#cosecha-en-github-actions)
18. [Registros curados y revisiones](#registros-curados-y-revisiones)

## Qué pregunta responde

El especialista en geología y prevención del equipo sostiene que el Perú hizo poca prevención entre los años 90 y hoy,
y que, si las señales de El Niño son más fuertes que en Niños anteriores, los mismos efectos deberían repetirse, o
agravarse, en las mismas regiones, ciudades, cuencas, valles, costas y comunidades. Para usar esa idea hace falta
saber **dónde golpeó cada Niño** y **con qué frecuencia se repiten los daños en cada lugar**. Eso es lo que da el
catálogo, con una respuesta para cada distrito, provincia y departamento:

- ¿En cuántos años de 1970 a 2015 hubo daños aquí? ¿Cada cuántos años, en promedio?
- ¿Cuántos más lugares con daños hay en las temporadas con Niño costero que en las demás?
- ¿Cuáles de los grandes Niños (1982-83, 1997-98, 2017, Yaku 2023, 2023-24) dejaron registros aquí?
- ¿Qué peligros fueron, en qué meses, con qué impactos y según qué fuente?
- ¿Qué identifican hoy las instituciones como peligro aquí (puntos críticos de ríos y quebradas, zonas críticas)?
- ¿Ya se conocía el peligro antes de cada emergencia (inventario o informe técnico del INGEMMET o del IGP,
  declaratoria por peligro inminente)? ¿Y aun así la emergencia ocurrió?
- ¿Qué pasaba en esos mismos lugares antes de 1970 (actas coloniales, aluviones de lagunas glaciares)?
- ¿Ya hay registros del Niño costero en curso (2026)?
- ¿Qué tan bien anticipó esa historia lo que pasó después, de 2016 a 2025? ([Validación](#validación))

## Fuentes

Todas se descargan con `python -m tools.build_historico` y quedan descritas en
[`data/historico/fuentes.json`](../data/historico/fuentes.json) con su URL, su página, su licencia, la fecha en que se
obtuvieron, el número de registros que aportan, los que se descartaron y por qué, y el SHA-256 del archivo descargado.

### Eventos

| Fuente | Años | Escala | Qué aporta | Licencia |
|---|---|---|---|---|
| [DesInventar Perú](https://www.desinventar.net/DesInventar/profiletab.jsp?countrycode=per) (Corporación OSSO, LA RED, UNDRR) | 1970-2015 | Distrito | La serie homogénea: fichas de prensa (El Comercio, La República, Expreso) y del INDECI, con impactos. 14 114 fichas de peligros de origen climático | Uso libre con atribución |
| SINPAD (INDECI), [copia pública en ArcGIS Online](https://services8.arcgis.com/2qDHoDLqu6VOlf1y/arcgis/rest/services/Emergencias/FeatureServer/0) | 2016-2018 | Distrito y punto | 14 203 emergencias, entre ellas más de 4 000 del Niño Costero 2017. Las cifras de daños vienen de la capa del GEOSINPAD (fila siguiente) | Información pública del INDECI; la copia no es oficial |
| SINPAD (INDECI), [portal público del SINPAD](https://sinpad.indeci.gob.pe/portal/), por la consulta de emergencias que usa el portal | 2019-2026 | Distrito | 112 253 emergencias de origen climático con su código, peligro, fecha, nivel y estado. Sin descripción; las cifras de daños y el punto vienen de la capa del GEOSINPAD (fila siguiente) | Información pública del INDECI (Ley N° 27806) |
| SINPAD (INDECI), [capa de emergencias del GEOSINPAD](https://geosinpad.indeci.gob.pe/indeci/rest/services/Emergencias/EMERGENCIAS_SINPAD/MapServer/0) (`SDE.EMERGENCIAS_TOTAL`) | 2016-2026 | Punto | No agrega fichas: completa las del SINPAD, unidas por código SINPAD con la misma provincia y la misma fecha (±1 día; 119 133 de 126 456). Trae la evaluación de daños (EDAN) de cada emergencia: fallecidos, desaparecidos, heridos, afectados, damnificados, viviendas, cultivos, locales educativos y de salud (55 460 fichas con cifras; las de vías no se usan porque mezclan metros y kilómetros). Desde 2019 da también un punto, casi siempre la capital o un mismo punto para todo el distrito: esos no se usan (`PuntoFuente`) | Información pública del INDECI (Ley N° 27806) |
| [IDMC, actualizaciones de desplazamiento (IDU)](https://www.internal-displacement.org/database/displacement-data/), con datos del INDECI, por la API del IDMC | 2025-2026 | Distrito y punto | 4 895 emergencias que dejaron viviendas destruidas o inhabitables, con las personas desplazadas | CC BY-NC-SA 3.0 IGO |
| [IDMC, desplazamientos por desastres (GIDD)](https://www.internal-displacement.org/database/displacement-data/), por la API del IDMC | 2019-2024 | Casi siempre departamento y mes | 1 015 eventos; cubre el ciclón Yaku y el Niño costero 2023-24 por departamento | CC BY-NC-SA 3.0 IGO |
| [NASA, Global Landslide Catalog](https://gpm.nasa.gov/landslides/data.html) (copia en ArcGIS Online) | 2016-2020 | Punto | 22 deslizamientos y huaycos con la noticia que los reportó | Dominio público, con cita |
| [COEN (INDECI), reportes preliminares y complementarios](https://portal.indeci.gob.pe/informe/reportes-preliminares-complementarios-emergencias/) | 2019-2026 por ahora (el listado se descarga de lo más reciente hacia atrás) | Distrito | Cada emergencia con el título de su último reporte y, de las climáticas, el PDF: fecha de ocurrencia, descripción, código SINPAD, daños (de la tabla «Reporte de daños», [abajo](#más-fino-que-el-distrito-centros-poblados-ríos-y-cuencas)) y el decreto que regía. 18 150 corroboran una fila del catálogo; 4 183 son filas propias, 619 con cifras de daños. La descarga de los PDF sigue en curso | Información pública del INDECI (Ley N° 27806) |
| Prensa: 44 medios regionales y nacionales (radios, diarios y portales de Piura, Tumbes, Lambayeque, La Libertad, Áncash, Lima, Arequipa, Cusco, Puno, Junín, Huánuco, Loreto, San Martín y otros), por su API de WordPress, su mapa del sitio o su archivo | 2007-2026 | Distrito o provincia | Titular, fecha, extracto de hasta 200 caracteres y enlace. 4 737 notas corroboran una fila; 1 433 son filas propias | La nota es del medio; se cita con enlace (D. Leg. 822, art. 44) |
| [Base mundial de desbordes de lagunas glaciares (GLOF)](https://zenodo.org/records/23370149), Lützow y Veh, v4.2 | 1883-2025 | Punto (la laguna) | 62 aluviones por desborde de lagunas glaciares (56 filas propias y 6 que corroboran otra) con fecha, sobre todo de la Cordillera Blanca: laguna, mecanismo, detonante y fallecidos. No entran los que desató un sismo (1725, 1970) | CC BY 4.0 |
| [Cronología de El Niño en Trujillo y el norte](https://www.ncei.noaa.gov/pub/data/paleo/historical/southamerica/peru/trujillo2008.xls) (García-Herrera et al., 2008, actas del Cabildo de Trujillo y otros archivos; NOAA NCEI) | 1559-1899 | Ciudad o valle | 58 años con lluvias o inundaciones de El Niño en Trujillo, Chicama, Saña, Lambayeque, Piura y Paita, con la evaluación de los autores | Libre uso citando el artículo (NOAA WDC Paleoclimatology) |
| [«Las lluvias en Piura»](https://archive.org/details/boletndelasocied4189soci) (Víctor Eguiguren, Boletín de la Sociedad Geográfica de Lima, tomo IV, 1894; copia de Internet Archive) | 1728-1891 | Ciudad | 11 años de lluvias extraordinarias o grandes crecientes del río en Piura, Paita y el despoblado de Sechura, los que la cronología de Trujillo no tiene para Piura | Dominio público |
| [Chronicling America](https://www.loc.gov/collections/chronicling-america/) (Biblioteca del Congreso de EE. UU.), periódicos digitalizados, por la API JSON de loc.gov | 1836-1963 | Distrito, provincia o departamento | Páginas de periódicos de EE. UU. que reproducían cables y cartas de cónsules sobre inundaciones, lluvias, huaicos y aludes en el Perú: fecha de publicación, periódico, extracto del texto OCR de hasta 200 caracteres y enlace a la página. Se unen entre sí (el mismo cable en varios periódicos) y a las filas de archivo del mismo año. En el catálogo de diciembre de 2026 ninguna de las 95 páginas encontradas aporta una fila | Dominio público o sin restricciones conocidas (Biblioteca del Congreso); se cita con enlace |
| Registros curados ([`data/historico/curado/`](../data/historico/curado/)) | 2017 | Distrito | Los diez distritos con más viviendas inhabitables o colapsadas en 2017 según el Plan Integral de Reconstrucción con Cambios | Cada registro cita su fuente |

### Contexto (no son eventos)

| Fuente | Qué aporta |
|---|---|
| [INGEMMET, inventario de peligros geológicos](https://geocatmin.ingemmet.gob.pe/arcgis/rest/services/SERV_PELIGROS_GEOLOGICOS/MapServer/0) | 27 300 puntos publicables (caídas, deslizamientos, flujos o huaycos, movimientos complejos, reptación) por distrito |
| [INGEMMET, zonas críticas](https://geocatmin.ingemmet.gob.pe/arcgis/rest/services/SERV_PELIGROS_GEOLOGICOS/MapServer/2) | 2 178 zonas críticas con el elemento expuesto y el boletín técnico |
| [ANA, puntos críticos](https://sigrid.cenepred.gob.pe/arcgis/rest/services/sectores/COEN_FEN_2027/MapServer/25) (servicio del SIGRID, CENEPRED) | 536 puntos críticos de ríos y quebradas de la costa con nivel de peligro, población y viviendas expuestas, acción recomendada y costo |
| [Establecimientos de salud afectados en 2022-23](https://sigrid.cenepred.gob.pe/arcgis/rest/services/sectores/COEN_FEN_2027/MapServer/9) (COE Salud, SIGRID) | 1 230 establecimientos afectados por las lluvias de 2022-2023 |
| [ubigeo-peru-aumentado](https://github.com/jmcastagnetto/ubigeo-peru-aumentado) (INEI y PNUD) | Población 2020, superficie, altitud, IDH 2019 y pobreza por distrito |
| INEI: [estimaciones 1990-2005](https://www.inei.gob.pe/media/MenuRecursivo/publicaciones_digitales/Est/Lib0467/Libro.pdf) (Boletín Especial N° 16), [censo 2017](https://www.inei.gob.pe/media/MenuRecursivo/publicaciones_digitales/Est/Lib1673/) y [proyecciones 2018-2022](https://www.inei.gob.pe/media/MenuRecursivo/publicaciones_digitales/Est/Lib1860/) (Boletín Especial N° 27) | Población de cada distrito por año (`data/historico/ref/poblacion-inei.csv`, `tools.build_poblacion`): con ella se concilian las cifras de personas ([Conciliación de cifras](#conciliación-de-cifras)) |

### Prevención (qué se sabía antes; no son eventos)

| Fuente | Qué aporta |
|---|---|
| [INGEMMET, inventario de peligros geológicos](https://geocatmin.ingemmet.gob.pe/arcgis/rest/services/SERV_PELIGROS_GEOLOGICOS/MapServer/0) con la fecha de cada punto (y la capa de otros peligros: erosión, inundación) | 36 800 puntos con fecha, por distrito, año y grupo de peligro (movimientos en masa, peligros geohidrológicos) |
| [INGEMMET, evaluaciones de peligros](https://geocatmin.ingemmet.gob.pe/arcgis/rest/services/SERV_PELIGROS_GEOLOGICOS/MapServer) y [repositorio institucional](https://repositorio.ingemmet.gob.pe/handle/20.500.12544/18) (informes técnicos) | Informes técnicos de un lugar, con su año y su enlace. 1 351 informes técnicos del repositorio |
| [IGP, repositorio institucional](https://repositorio.igp.gob.pe/) (OAI-PMH) | Evaluaciones de peligro del IGP |
| [El Peruano, normas legales](https://busquedas.elperuano.pe/) | Decretos supremos de estado de emergencia: por peligro inminente (prevención), por impacto de daños (respuesta) y prórrogas, con los distritos, provincias o departamentos que declaran. 475 decretos leídos: 92 por peligro inminente, 117 por impacto de daños, 217 prórrogas y 49 sin clasificar |
| [IFRC GO, llamamientos](https://go.ifrc.org/countries/135) (Federación Internacional de la Cruz Roja) | 36 llamamientos y operaciones DREF en el Perú (el primero, de 1946), 18 por desastres climáticos (desde 1972). Solo metadatos (fecha, tipo, monto, beneficiarios) |

### Fuentes que no se pudieron usar

- **datosabiertos.gob.pe** respondió HTTP 418 a los pedidos de fuera del Perú, también con nuestro nombre. Su portada abrió en un navegador en el Perú; y el 1 de enero de 2027 `www.datosabiertos.gob.pe` respondió a un programa que se identifica, a un pedido cada diez segundos, como pide su `robots.txt` ([rutas](../registry/RUTAS.md)).
- **Decretos de emergencia de 2017 y 2023**: no hay una tabla de los distritos declarados; están en anexos en PDF.
- **EM-DAT** pide registro; **DFO** y **GDACS** son demasiado gruesos para el nivel distrital.
- **GDELT** (noticias del mundo desde 2015): la serie histórica solo se consulta en BigQuery y necesita un proyecto
  de Google Cloud con facturación.
- **Copernicus EMS** (mapas de emergencia por satélite): se revisó y no tiene activaciones para el Perú en lo que
  se consultó.
- **Archivos de prensa con muro de pago, inicio de sesión o verificación antirobots** (El Comercio, La República y
  otros): no se intentó saltarlos. La prensa de 1970-2015 ya está en DesInventar, que se armó con El Comercio, La
  República y Expreso.
- **Medios que piden en sus condiciones que su contenido no se use con inteligencia artificial** (entre ellos
  Noticias SER, El Nuevo Diario, Pro & Contra y Diario Uno): no se descargan.
- **ReliefWeb** y **YouTube** (noticieros de radio y televisión) piden una clave o un nombre de aplicación
  registrado; quedan para cuando el proyecto los tenga.
- **Hemerotecas digitales** (periódicos antiguos escaneados), además de Chronicling America:
  - **Biblioteca Nacional del Perú** (hemeroteca digital, El Comercio y El Peruano antiguos): solo responde desde el
    Perú; va por el recolector del Perú con el registro de fuentes.
  - **Gallica** (Biblioteca Nacional de Francia: Le Temps, Journal des débats y otros, que informaban del Perú en el
    siglo XIX), **HathiTrust** y **Papers Past** (Nueva Zelanda): responden con una verificación antirobots; no se
    intentó saltarla.
  - **Hemeroteca Digital de la Biblioteca Nacional de España**, la API de **Trove** (Australia) y el **archivo de
    Google Noticias**: su robots.txt no deja que un programa los consulte.
  - Los estudios de la época que ya resumieron la prensa y los archivos (Eguiguren, 1894; García-Herrera et al.,
    2008) entran como registros curados.

## Columnas del catálogo

`eventos.csv`, dentro de `public/assets/historico/eventos.zip` (UTF-8 con BOM, para que Excel lea las tildes; va
comprimido porque sin comprimir pasa de los 25 MiB que acepta Cloudflare Pages por archivo). Las 13 primeras son las
del tablero del equipo de prevención, con sus nombres exactos:

| Columna | Contenido |
|---|---|
| `Date` | Fecha de inicio (AAAA-MM-DD). Si la fuente solo da el mes, el día 01; si solo el año, 01-01 (ver `PrecisionFecha`) |
| `DangerType` | Inundacion fluvial, Inundacion pluvial, Inundacion (sin detalle), Desborde de rio, Huayco/Alud, Deslizamiento, Lluvias intensas, Oleaje anomalo, Erosion costera, Nevada, Granizada, Helada/Friaje, Ola de calor, Vientos fuertes, Tormenta electrica, Tormenta, Sequias, Incendio forestal, Erosion, Epidemia, Plaga |
| `Ubicacion` | El lugar más fino que da la fuente (sector, caserío, localidad) |
| `Distrito`, `Provincia`, `Departamento` | Nombres oficiales del INEI, con tildes |
| `Descripción` | Qué pasó, con la causa y los daños que describe la fuente |
| `DuraciónEvento` | Días, si la fuente los da |
| `Ubigeo` | Código vigente del INEI: 6 dígitos (distrito), 4 (provincia) o 2 (departamento). Es texto: al importarlo, léalo como texto para no perder el cero inicial («010101») |
| `TipoEvento` | FEN 1982-83, FEN 1997-98, Niño Costero 2017, Ciclón Yaku 2023, FEN 2023-24, FEN 2026, La Niña costera…, Temporada de lluvias, Temporada de heladas y friaje, Sin asociación ENSO, ICEN pendiente (meses después del último ICEN publicado) |
| `Fuente` | URL del registro o, si la fuente no tiene una página por registro (DesInventar, las capas de ArcGIS), de la fuente |
| `Latitud`, `Longitud` | El punto de la fuente si cae en el distrito asignado y no es un punto por defecto; si no, el centro poblado que nombra la fuente; si no, el río, la quebrada o la laguna que nombra, si su tramo en el distrito es corto; si no, la capital del distrito. En las filas de provincia o de departamento, la capital de la provincia o del departamento (`PrecisionGeo` lo dice, y [Más fino que el distrito](#más-fino-que-el-distrito-centros-poblados-ríos-y-cuencas) explica cada caso): en un mapa de puntos las de capital parecen agrupadas en las capitales |

Y 55 columnas más para análisis y trazabilidad: `Id` estable (`<origen>-<id en la fuente>`), `Origen`, `IdFuente`,
`FechaFin`, `PrecisionFecha`, `FechaTipo` (de qué es la fecha: `evento`; `informe`, la del primer reporte del COEN
cuando su PDF no se leyó; `publicacion`, la de la nota de prensa; `texto`, la que cita la nota), `Anio`, `Mes`, `AnioHidrologico` (julio a junio), `GrupoPeligro`, `PeligroFuente` (el
tipo como lo nombra la fuente), `DangerTypeMetodo` (fuente, texto, causa o por-omision), `CausaFuente`,
`NivelUbigeo`, `PrecisionGeo`, `PuntoFuente` (qué se hizo con el punto de la fuente: `en-el-lugar`, o por qué no se usó:
`por-defecto-capital`, `por-defecto-repetido`, `fuera-del-area`), `Lugar` (el centro poblado oficial que nombra la fuente),
`LugarCodigo` (su código del INEI), `CuerpoAgua` (el río, la quebrada, la laguna o el nevado que nombra la fuente,
según la Carta Nacional del IGN), `RadioKm` (la incertidumbre del punto del centro poblado o del tramo), `Cuenca` y `CuencaCodigo` (la unidad
hidrográfica de la ANA), `Region` (macrorregión), `AltitudCapital`, `FaseENSO`, `EventoENSO`, `ICEN`, `ONI`,
`AtribucionENSO`, catorce columnas de impactos (fallecidos, desaparecidos, heridos, afectados, damnificados,
evacuados, reubicados, desplazados, viviendas destruidas y afectadas, hectáreas de cultivo, km de vías, centros
educativos y de salud, pérdidas en US$), `ImpactoReportado`, `ImpactoEnTotales`, `AreaCifras`, `Conciliacion` y
`CifrasFuente` (ver [Conciliación de cifras](#conciliación-de-cifras)), `FuenteCita` (la cita original
legible), `Licencia`, `Confianza` (alta, media o baja según la precisión de fecha, lugar y tipo; nunca alta si la fecha es
la de un reporte o una publicación), `Corroboracion`
(cuántos reportes o notas de otras fuentes cuentan el mismo evento), `OrigenesCorroboran` y `FuentesAdicionales`
(sus enlaces, separados por « | », hasta 10).

### Más fino que el distrito: centros poblados, ríos y cuencas

El UBIGEO llega al distrito, que en la sierra y la selva puede medir cientos de km². Las columnas de abajo dicen dónde
fue, cuando la fuente lo dice (`tools/build_historico.py`, con `enso/lugares.py` y `enso/aguas.py`):

| `PrecisionGeo` | De dónde sale el punto | Filas (dic. 2026) |
|---|---|---|
| `coordenada-fuente` | El punto que da la fuente (SINPAD, puntos del INGEMMET, la ANA), si cae dentro del distrito y no es un punto por defecto (abajo) | 6 930 |
| `centro-poblado` | El centro poblado oficial que nombra la fuente en `Ubicacion` o `Descripción` («sector Panamá», «C.P. Pampamarca», «caserío La Pared»), si existe en ese distrito: su punto del INEI (censo 2017) o del IGN. Con varios, su punto medio. `Lugar` lo nombra y `RadioKm` da la incertidumbre: 1 km, 5 km si el INEI y el IGN lo ubican a más de 5 km uno del otro, o la distancia al lugar más lejano más 1 km si son varios | 5 182 |
| `cuerpo-de-agua` | Sin centro poblado: el río, la quebrada, la laguna o el nevado que nombra la fuente con la palabra que dice qué es («desborde del río Chiguata», «huaico en la quebrada Pedregal»), si existe en ese distrito en la Carta Nacional 1:100 000 del IGN y su tramo en el distrito es corto (radio de 10 km o menos y menor que tres cuartos del radio del distrito). `CuerpoAgua` lo nombra y `RadioKm` es su tramo más un margen (2 km para un cauce, 1 km para una laguna o un nevado). Si la fuente nombra la capital del distrito («inundación en Aucayacu por desborde del río Huallaga»), queda la capital | 396 |
| `capital-distrito`, `interior-distrito`, `capital-provincia`, `capital-departamento` | Sin nada de lo anterior: la capital del área | 134 805 |

`CuerpoAgua` también va lleno cuando el río nombrado es largo y no da punto (1 995 filas en total): entonces da solo la
cuenca. Las reglas para no confundir un nombre (adjetivos como «Seca» u «Honda», «río Santa Eulalia» no es el río
Santa, listas con un río de otro distrito) están en [georreferenciación](georreferenciacion.md#ríos-quebradas-y-lagunas-pythonensoaguaspy).

**Puntos por defecto.** Muchas fichas del SINPAD traen como punto la capital del distrito, o el mismo punto para todas
las emergencias de un distrito: no es el lugar del evento. Un punto a 0,5 km o menos de la capital del distrito, de la
provincia o del departamento, o de su centro poblado capital del censo, o que se repite en 5 o más filas del mismo
distrito (antes de 2019, sin un centro poblado que no sea la capital a 0,3 km; desde 2019, los de la capa del GEOSINPAD,
siempre), no cuenta como `coordenada-fuente`. `PuntoFuente` dice qué pasó con cada punto de la fuente:
`en-el-lugar` (6 930), `por-defecto-capital` (101 139), `por-defecto-repetido` (8 881) o `fuera-del-area` (2 366, el
punto cae fuera del distrito que nombra la fuente). La fila pasa a `centro-poblado` o `cuerpo-de-agua` si nombra uno,
o queda en la capital.

**El nomenclátor** (`enso/data/lugares.json.gz`, 103 mil centros poblados con su distrito) junta los centros
poblados del censo 2017 del INEI, los del IGN y los del SDOT, del geoportal de la IDEP. Un nombre que se repite en el
distrito (dos «Tuen» en Chachapoyas) no se elige: la fila queda en la capital. Las palabras de, del, la, los no
cuentan («San Antonio Matibamba» es «San Antonio de Matibamba»), y no valen el nombre del distrito, de la provincia, del
departamento ni de la capital del distrito, que ya son el punto por defecto. **Los ríos** (`enso/data/aguas.json.gz`,
47 mil ríos, quebradas, lagunas, nevados y abras con nombre, por distrito) salen de la Carta Nacional del IGN, del
mismo geoportal.

**Cuenca.** `Cuenca` y `CuencaCodigo` son la unidad hidrográfica de la ANA (las 231 cuencas e intercuencas de la
metodología Pfafstetter, `enso/data/cuencas.json.gz`) en la que cae el punto, si es `coordenada-fuente`,
`centro-poblado` o `cuerpo-de-agua`; si no, la del río que nombra la fuente, si el 60 % o más de su tramo en el
distrito está en una; si no, la del distrito cuando el 80 % o más de su área está en una sola (84 % de las filas tiene
cuenca). Así los registros de una misma cuenca se pueden sumar aunque estén en distritos o departamentos distintos.

**Cifras de daños del SINPAD.** Las fichas del SINPAD de la copia de ArcGIS (2016-2018) y del portal (desde 2019) no
traen daños. La capa de emergencias del GEOSINPAD sí: la evaluación de daños (EDAN) de cada emergencia, que se une a la
ficha por su código, su provincia y su fecha (`fuentes.sinpad_edan`). Sus cifras reemplazan las de la fila (las del
COEN o del IDMC eran de la misma evaluación, tomadas antes); la descripción lo dice («Daños según la evaluación (EDAN)
del SINPAD: …») y `FuenteCita` cita la capa. Antes, 4 904 fichas del SINPAD desde 2019 tenían daños (las que el COEN o
el IDMC corroboraban) y ninguna de 2016-2018; ahora, 45 940 y 9 520. Es un complemento: si la cosecha no pudo bajar la
capa, el catálogo se construye sin ella (con `--desde-catalogo`, con las cifras que ya tenía) y la fuente queda como
pendiente.

**Cifras de daños del COEN.** La copia de esa capa termina en mayo de 2026 y no trae todas las emergencias. Donde falta, las
cifras salen del cuadro de daños del PDF del COEN (`enso/historico/coen_cuadro.py`), que casi siempre se titula «3.1 Reporte
de daños». El PDF llega como texto, sin decir qué encabezado va sobre qué cifra. El programa que lo lee (en esta página, «el
lector») cuenta las columnas por su palabra de estado («AFECTADA», «DESTRUIDA», «FALLECIDA») o por su unidad, y las reparte
entre los rubros del encabezado («VIDA Y SALUD», «VIVIENDA», «COBERTURA NATURAL»…) de la forma en que cada rubro queda
centrado sobre las suyas. Lo que el catálogo no guarda (ganado, tuberías, canales, puentes, aulas) ocupa su columna y no se
publica. Una cifra de cultivos, cobertura natural o vías que no dice su unidad tampoco se publica, y la fila lo dice.
Si algo no calza, el reporte entero queda **sin cifras** y se cuenta en `cuadrosSinLeer` de `fuentes.json`, junto a los
reportes con texto que se leyeron (`reportesLeidos`). Si la fila no tiene cifras de otra fuente, su `ImpactoReportado` dice
«sin leer» y su descripción empieza por ahí. Un «no» en `ImpactoReportado` tampoco es «sin daños»: el reporte puede traer solo daños
que el catálogo no guarda, o no haberse descargado todavía. Hay reportes que solo marcan «SI» o «NO» para cada tipo de daño, o que
los nombran en una lista; su fila dice «Un reporte del COEN dice que hubo daños, pero no cuántos».

**De qué lugar es un reporte.** Del que nombra su título en el listado del portal, salvo que el cuadro de ubicación y el relato del
PDF coincidan en otro distrito: entonces vale ese. El listado trae títulos de otro lugar (un incendio de Piscobamba salía como
«DISTRITO DE CARAZ»), con otro departamento («CHUQUIBAMBILLA – CUSCO») o mal escritos («CAYALLUC» por Callayuc): son 39 de los
reportes de 2025 y 2026, y siete no entraban al catálogo. Cuando el título está bien y el equivocado es el cuadro (Machupicchu),
vale el título. Al Callao, el COEN lo escribe como Lima.

**A qué emergencia pertenece un reporte.** El reporte del COEN trae el código que su emergencia tiene en el SINPAD, pero 60 traen
el de otra, casi siempre por una cifra cambiada (245717 por 245417). Por eso el código solo vale si la ficha es del mismo lugar
(el del título del reporte o, si el reporte es de un solo lugar, el de su cuadro de ubicación) y, además, del mismo peligro o de los
mismos días. Si no, el reporte se une por su lugar y su fecha, o queda como fila propia. Un incendio forestal solo se une a otro
incendio, y si el código lleva a uno de semanas antes y hay otro en la fecha del reporte, vale el de la fecha. Si el título nombra
un distrito que el nomenclátor no reconoce, el reporte queda en su provincia y no se une por lugar y fecha a la ficha de otro
distrito.

**Dos reportes de la misma emergencia.** Valen las cifras del que trae el código de la fila. Si lo traen los dos o ninguno, valen
las del primero por la fecha de la emergencia y, el mismo día, las del complementario antes que las del preliminar (T166). Del
otro pasan solo las que ese no trae de ninguna forma («Otro reporte del COEN cuenta además: …»): nadie se cuenta una vez como
damnificado y otra como afectado, ni una vivienda como destruida y como inhabitable. Las que no pasan se dicen en la descripción
(«Otro reporte del COEN da otras cifras: …»). Un segundo reporte que trae el código de otra emergencia no agrega nada: sus cifras
solo se dicen, con su código. Si después llega la evaluación oficial (EDAN), sus cifras reemplazan a todas; las frases quedan. Si
la emergencia está también en el IDMC, sus viviendas no se suman a las del COEN, porque son las mismas.

**Cuánto acierta la unión por lugar y fecha.** Se puede medir con los 5 679 reportes que traen el código de su fila: si se esconde
el código, el lugar y la fecha llevan a la misma fila en 5 365 (94,5 %), a otra en 247 (4,3 %; intervalo del 95 %, 3,8 a 4,9 %) y
a ninguna en 67. En algunos de los que van a otra fila, el equivocado es el código o el año del reporte. Los que no traen código
pueden ser más difíciles que estos, y su error no se conoce. Cada construcción lo vuelve a medir (`enlace` de `fuentes.json`).
Esta medida no ve otro error: una emergencia que no tiene fila y cuyo reporte queda en la de una vecina. De los 113 reportes con
un código que no está en el catálogo, 84 quedaron en una fila: 46 por su lugar y su fecha, y 38 en la ficha del SINPAD más cercana
a 30 días, una regla que esta medida no cubre. En 17 el código es casi el de esa fila (una cifra cambiada, o las mismas en otro
orden), y en los demás no se sabe si es la misma emergencia.

**Los heridos de las heladas.** El INDECI llama «lesionados (heridos)» a quienes sufren una afectación de la salud física,
mental o emocional ([manual de la EDAN](https://faolex.fao.org/docs/pdf/per182784anx.pdf), 3.3), y ahí cuenta a las personas con
infecciones respiratorias. De los 67 311 heridos de 2025 y 2026, 63 205 son de heladas, friajes, granizadas y nevadas, y al
menos 35 149 de ellos están en filas cuyo reporte del COEN menciona esas infecciones. Se dejan en `Heridos`, como los publica la
fuente, y la descripción de esas filas lo dice.

**Cómo se comprobó** (`tests/test_lugares.py`, `tests/test_aguas.py`, `tests/test_sinpad_edan.py`): con las filas
cuyo punto de la fuente es bueno y que nombran un centro poblado, el punto del nomenclátor queda a una mediana de 0,34
km del de la fuente (81 % a menos de 2 km, 93 % a menos de 5 km); con las que nombran un río o una quebrada de tramo
corto (49), a una mediana de 2,6 km (la capital del distrito, a 11,5 km), el 73 % dentro de su radio y el 84 % más
cerca que la capital; las 8 estaciones hidrológicas del SENAMHI caen en la cuenca de la ANA que el SENAMHI les asigna;
ninguna fila `coordenada-fuente` está en una capital ni repite un punto por defecto, y cada punto cae en su distrito
(`tests/test_geolocalizacion.py`). Las cifras del SINPAD de enero a mayo de 2017 (166 fallecidos, 504 heridos, 19
desaparecidos, 287 869 damnificados) quedan a menos del 3 % del balance oficial del INDECI del Niño Costero (162, 500,
19 y unos 286 000, [agosto de 2017](https://elcomercio.pe/somos/nino-costero-estragos-tragedia-siguen-presentes-noticia-483625-noticia/)).

En la pestaña, la ficha de cada registro dice su centro poblado o su río (con ±km), o el punto de la fuente, por qué no
se usó el de la fuente si era uno por defecto, y su cuenca; el mapa dibuja los registros con un punto más fino que el
distrito al elegir un área (punto lleno: el de la fuente; anillo: el centro poblado; círculo punteado: el tramo del
río) y, con el botón «Cuencas (ANA)», los límites de las cuencas.

Un impacto vacío no es cero: la fuente no lo reporta, o es un reporte del COEN que no se ha descargado o no se pudo leer
(`ImpactoReportado`). `ImpactoEnTotales` es «no» solo cuando otra fila del
mismo evento ya cuenta esas cifras (un registro curado que resume un área, o la misma ficha registrada dos veces: ver
[Conciliación de cifras](#conciliación-de-cifras)); la fila conserva sus cifras y el resto suma a los totales. Los km
de vías de DesInventar se publican en km: la fuente los guarda en metros aunque el campo se llame «kmvias» («Routes
affected: the length of transport networks destroyed and/or rendered unusable, in metres», [DesInventar Methodological
Guide 8.1.9](https://preparecenter.org/wp-content/uploads/2021/04/DesInventar_MethodologicalGuide_8.1.9.pdf), 2009; San
Hilarión, 1996: «7 kms de la Carretera Marginal», `kmvias` = 7000). Hasta octubre de 2026 el catálogo los tenía mil
veces mayores.

`diccionario.csv` (en `data/historico/` y en la pestaña) describe cada una de las 68 columnas: grupo, tipo, contenido,
valores posibles y el porcentaje de filas que traen el dato, en total y por fuente. Se genera con el catálogo desde
`enso/historico/esquema.py` (`COLUMN_DOCS`), así que no se desfasa.

Otros archivos:

- `data/historico/indicadores-{departamento,provincia,distrito,region}.csv`: los indicadores de cada área.
- `data/historico/contexto-distrito.csv`: por distrito, el historial (registros, años con daños y su intervalo, grandes
  Niños, registros del Niño en curso) junto al peligro identificado hoy (puntos del INGEMMET, zonas
  críticas, puntos críticos de la ANA con la población, las viviendas y el costo de las acciones, establecimientos de
  salud afectados en 2023). Es la tabla para priorizar.
- `data/historico/prevencion-distrito.csv`: por distrito, las declaratorias, los informes técnicos, los puntos de
  inventario con fecha, las emergencias desde 2003 y cuántas ocurrieron con el peligro ya documentado (ver
  [¿Se sabía antes?](#se-sabía-antes-peligros-documentados-y-emergencias)). `public/assets/historico/prevencion.json`
  trae lo mismo, más la serie por año, la lista de decretos e informes y los llamamientos de la Cruz Roja.
- `data/historico/conciliaciones.csv`: cada fila cuyas cifras se conciliaron, con la ruta, las cifras de la fuente y
  las conciliadas, el área de las cifras, la población del área en el año del evento y de dónde sale, la razón entre
  personas y habitantes, el motivo, la evidencia y la nota que lleva la descripción (ver
  [Conciliación de cifras](#conciliación-de-cifras)).
- `public/assets/historico/eventos.json`, `resumen.json`, `contexto.json`, `mapa.json`, `detalle/<dep>.json` y
  `coordenadas.json` (Latitud y Longitud de cada registro tal como las escribe `eventos.csv`, para la
  [tabla de registros](#tabla-de-registros-y-descargas)): versiones para el navegador. Los CSV de `data/historico/` se copian en `public/assets/historico/` para descargarlos desde la
  pestaña: el sitio publicado no enlaza al repositorio.

## Clasificación del peligro y del evento

**DangerType** usa el tipo de la fuente. Donde la fuente dice solo «inundación», el texto decide
(`esquema.classify_flood`): «desborde del río…» o la rotura de defensas es *Desborde de rio*; un río, una quebrada o
una crecida, *Inundacion fluvial*; lluvia, aniego o drenaje, *Inundacion pluvial*; sin pistas queda *Inundacion*. El
método queda en `DangerTypeMetodo`. No entran los peligros que no dependen del clima: sismos, volcanes, incendios
urbanos, derrames, contaminación. Tampoco los deslizamientos o aludes que desató un sismo (Áncash, 31 de mayo de
1970) ni las epidemias y plagas sin una causa climática en la fuente.

**TipoEvento** sigue este orden:

1. Eventos con nombre, solo para lluvias, inundaciones, huaycos, deslizamientos, oleaje y viento:
   *Ciclón Yaku 2023* (marzo de 2023, costa norte y Lima) y *Niño Costero 2017* (enero a mayo de 2017, en los 13
   departamentos del Plan Integral de Reconstrucción con Cambios: Tumbes, Piura, Lambayeque, La Libertad, Áncash,
   Lima e Ica por inundaciones; Cajamarca, Ayacucho, Arequipa, Huancavelica, Junín y Loreto por movimientos en masa).
2. Si el mes cae en un Niño costero del ICEN (definición operacional del ENFEN, Nota Técnica 01-2024) y el peligro
   es de origen climático: el nombre de ese Niño (*FEN 1997-98*, *FEN costero 2017* fuera de la zona del Plan…).
3. Si la fuente atribuye el evento a El Niño o La Niña.
4. Si el mes cae en una Niña costera del ICEN.
5. *Temporada de lluvias* (noviembre a abril), *Temporada de heladas y friaje* (mayo a setiembre) o *Sin asociación
   ENSO*.

Entre los pasos 1 y 2: si el mes es posterior al último ICEN publicado, el registro queda como *ICEN pendiente*
(todavía no se sabe si fue un mes de Niño), salvo que la fuente lo atribuya a El Niño o La Niña.

La atribución es temporal: que un registro caiga dentro de un Niño no prueba que el Niño lo causó.
`AtribucionENSO` dice de dónde sale (curado, ventana-icen, fuente o ninguna).

Desde 2019 el SINPAD registra cada emergencia, también las pequeñas que atiende el distrito. Contadas todas, casi
todos los distritos del país tendrían «registros del FEN 2023-24» por las lluvias normales de la sierra entre enero y
abril de 2024 (1 650 distritos, frente a 332 con el criterio que sigue). Por eso una emergencia del portal del SINPAD
cuenta para un Niño o una Niña del ICEN (pasos 2 y 4) solo si fue de nivel 3 o más: la que necesitó al gobierno
regional o al nacional. Las de nivel 0 a 2 pasan al paso 5. Los eventos con nombre (paso 1) cuentan con cualquier
nivel.

## Fuentes que cuentan el mismo evento

El COEN, la prensa, los periódicos antiguos y la base de GLOF casi siempre cuentan una emergencia que el SINPAD o DesInventar ya registran.
Para no contarla dos veces, cada reporte o nota busca una fila del mismo lugar (el distrito; una nota que solo da la
provincia vale para cualquiera de sus distritos), del mismo grupo de peligro (las lluvias valen para lo que las
lluvias causan: inundaciones, huaycos, deslizamientos) y de una fecha compatible
(`enso/historico/enlace.py`):

| Quién | Con qué fila se une |
|---|---|
| COEN con código SINPAD (del PDF) | La emergencia del SINPAD con ese código, si es del mismo lugar y del mismo peligro o los mismos días |
| COEN con fecha de ocurrencia (del PDF) | ±3 días |
| COEN solo con la fecha del primer reporte | Un evento de hasta 10 días antes (o del día siguiente) |
| COEN sin nada de lo anterior | Una emergencia del SINPAD del mismo distrito y grupo hasta 30 días alrededor |
| GLOF | ±3 días con el día; el mismo mes con solo el mes; con solo el año no se une |
| Nota de prensa | Un evento de hasta 10 días antes de la publicación (o del día siguiente); si el texto cita la fecha del evento («el pasado 14 de marzo», hasta 60 días antes), de 3 días antes de esa fecha al día siguiente de la publicación; con solo el mes, ese mes o el anterior |
| Fila distrital del IDMC | La emergencia del SINPAD del mismo distrito a ±1 día (preferida la del mismo grupo de peligro). El IDMC recopila las mismas emergencias del INDECI: sus personas desplazadas, viviendas y duración pasan a la fila del SINPAD, cuyo portal no trae daños desde 2019, y la fila del IDMC se quita (4 940 en el catálogo de diciembre de 2026) |
| Página de periódico antiguo | Un evento de hasta 45 días antes de la publicación (un cable o la carta de un cónsul tardaban semanas en llegar y los semanarios los reproducían después); si no, una fila de ese mes o ese año que solo tiene el mes o el año (los archivos curados). Una página que solo nombra el departamento vale para cualquier lugar del departamento |

Si la encuentra, la fila suma uno a `Corroboracion`, el enlace en `FuentesAdicionales` y el origen en
`OrigenesCorroboran`; las cifras de daños del COEN pasan a la fila solo si la fila no trae ninguna y su cuadro se entendió
(ver [Viviendas y fallecidos que no hubo](#viviendas-y-fallecidos-que-no-hubo)); las de la base de
GLOF y de la prensa no pasan, quedan en su enlace. Si no la
encuentra, el reporte o la nota queda como **fila propia**: un evento que ninguna otra fuente registró (el COEN marca
algunos como «no registrada en el SINPAD»), y las notas siguientes del mismo evento se suman a esa fila. El orden es
COEN, GLOF, prensa y periódicos antiguos. Cuántos se unieron por cada regla queda en `enlace` de `fuentes.json`.

La prensa pasa antes por filtros: se descartan las notas de sismos, desagües, incendios urbanos, crímenes, calles
que se llaman como un peligro, y las de obras, limpiezas, simulacros y otras actividades de prevención; el lugar lo pone el mismo ubicador de noticias del
observatorio y el peligro, el texto. Solo se guarda el titular, la fecha, un extracto de hasta 200 caracteres y el
enlace: el texto completo es del medio.

Los **periódicos antiguos** se buscan en Chronicling America con unas 40 consultas en inglés sobre el texto OCR
(«floods in peru», «peru AND piura AND flood», «ranrahirca»…, en `parametros.consultas` de `fuentes.json`); de cada
página se guarda el fragmento donde aparecen los términos (`tools.build_historico.loc_chronam`). El fragmento junta
varias notas de la página, así que se lee solo el texto alrededor de cada mención del Perú, y se descartan los Perú
y las Lima de EE. UU. (las inundaciones del Wabash en Peru, Indiana, en 1913, llenan las búsquedas), la geografía de
los libros de texto («it never rains in Peru»), los sismos, maremotos y volcanes (el alud de Yungay de 1970 lo desató
un sismo), los derrumbes dentro de minas sin lluvias de por medio (Morococha, 1928) y lo que no dice que algo pasó.
El lugar es el primero que nombra la nota, con el mismo ubicador (los nombres de la época, como Huaras o Payta, y los
del OCR, como Pavta, se cambian por los de hoy, y «town of» por «ciudad de»). No cuentan el encabezado del cable
(«LIMA, Peru, March 20», «Lima Peru Fob 28», «LIMA, Peru (AP)»), porque dice desde dónde se envió, ni Lima o el Callao
como quien informa («advices from Lima», «reports reaching Lima»), porque por ahí pasaban todos los cables; sin fecha
ni agencia, «Piura, Peru» es un lugar de la nota. Así, «landslides in the interior… reports reaching Lima said» no
entra por no tener lugar, en vez de quedar en Lima. La fecha es la de publicación
(`FechaTipo = publicacion`) y la confianza, baja: el OCR tiene errores («lea» por Ica) y una página que no se pudo
ubicar no entra.

## Reglas de calidad

Las aplica `tidy` de `tools/build_historico.py` a todo el catálogo, en la construcción completa y con
`--desde-catalogo`. Las encontró la revisión independiente de octubre de 2026 (ver [Validación](#validación)); cuántas
filas tocó cada una queda en `calidad` de `fuentes.json` y de `resumen.json`; las dos marcadas «oct.» son de la
construcción de octubre, que es la última que las contó.

| Regla | Por qué | Filas (dic. 2026) |
|---|---|---|
| Una fila distrital del IDMC con una emergencia del SINPAD del mismo distrito a ±1 día se une a ella | Es la misma emergencia del INDECI contada dos veces | 4 940 |
| Las fechas del SINPAD 2016-2018 se leen en hora de Lima | La copia guarda la hora de Lima como si fuera UTC: las emergencias de la noche quedaban un día después | 2 630 (oct.) |
| Confianza alta → media si la fecha es la de un reporte o una publicación | Esa fecha no es la del evento | 3 146 |
| DesInventar con fecha 1 de enero → precisión de mes | DesInventar pone el 1 de enero cuando no sabe el día: hay cinco veces más de lo esperable | 197 |
| Meses después del último ICEN → «ICEN pendiente» | Todavía no se sabe si fue un mes de Niño | 0: el ICEN llega a octubre de 2026, igual que el catálogo |
| Notas de prensa cuyo titular trata de bonos, reconstrucción, donaciones, expedientes técnicos o crímenes → fuera | No cuentan un desastre | 15 (oct.) |
| `ImpactoEnTotales` vacío → «si» | Las cifras del IDMC y de otras fuentes no sumaban a los totales | todas |
| Un punto de la fuente en la capital del distrito (a 0,5 km de ella o de su centro poblado capital del censo) o repetido 5 o más veces en el mismo distrito → no es `coordenada-fuente` | La fuente puso el punto por defecto, no el del evento | 104 358 y 9 893 |
| Una fila con capital y un centro poblado oficial nombrado en su texto → el punto de ese centro poblado (`centro-poblado`) | Es más fino que la capital | 5 182 |

Otras correcciones están en los lectores y entran con la próxima cosecha completa: los títulos del COEN con «Niño» o
«Niños» en la dirección y los que nombran varios lugares (solo se separan si el título está en plural), nombres
antiguos o mal escritos (Raimondi, El Arenal, Ccapacmarca, San Miguel del Faique), las fechas de la base de GLOF que
solo dan una ventana de satélite (el año si la ventana cae en un año; el mes del medio si dura menos de un año), la
duración de un día de las filas del IDMC y más palabras para descartar notas de prensa que no son un evento.

### Viviendas y fallecidos que no hubo

Hasta el 26 de diciembre de 2026 el catálogo publicaba viviendas destruidas y fallecidos que ningún reporte dice, casi todos en
incendios forestales de 2025 y 2026. En el de Puno del 30 de agosto de 2026 ponía 119 fallecidos y 3 175 viviendas destruidas:
el reporte del COEN dice 1 fallecido, 119 afectados, 3 viviendas destruidas y 3 000 hectáreas de pastos y otra cobertura
natural.

**Por qué.** El lector anterior ponía cada cifra bajo el encabezado más cercano, y ese no siempre es el suyo:

- no conocía «COBERTURA NATURAL (ha)», el ganado ni las tuberías, y sus cifras iban a la columna vecina, «VIVIENDA»;
- leía «AFECTADA FALLECIDA», dos columnas separadas por un espacio, como una sola: los afectados salían como fallecidos;
- en un reporte con varios cuadros usaba solo el primer encabezado;
- no leía los que escriben «3.1.» con punto (unos 1 300), y perdía la primera cifra si el nombre del distrito estaba a dos
  espacios de ella;
- leía «7.176 ha» como 7 176;
- no leía unos 70 que titulan la sección de otra forma («4.1», «Evaluación de daños»).

**Qué cambió.** El lector nuevo se publicó el 26 de diciembre. El 28 se corrigió además a qué fila va cada reporte: 206 filas
tenían daños de un reporte de otro distrito, los de toda una provincia, viviendas contadas dos veces (en el COEN y en el IDMC) o
les faltaba lo que solo dice un segundo reporte. Una, en Celendín, tenía 350 km de vías dañadas que son casi seguro 350 metros.
Entre la primera versión y esta cambiaron las cifras de 2 683 filas, 1 423 de ellas de incendios forestales:

| Suma de todo el catálogo | Antes | Ahora | De eso, 2025 y 2026 |
|---|---|---|---|
| Fallecidos | 8 423 | 8 311 | 353 → 241 |
| Viviendas destruidas | 206 107 | 181 267 | 37 813 → 12 973 |
| Hectáreas | 6 733 958 | 6 807 955 | 264 599 → 338 589 |
| Heridos (con las infecciones respiratorias) | 253 951 | 262 370 | 58 892 → 67 311 |
| Locales educativos | 15 199 | 9 619 | 5 839 → 259 |
| Establecimientos de salud | 7 225 | 4 737 | 3 382 → 894 |

Sobraban 148 fallecidos en 6 emergencias y 24 871 viviendas destruidas en 94. En los incendios forestales de 2025 y 2026, los
fallecidos pasan de 172 a 28, las viviendas destruidas de 24 421 a 125 y las hectáreas de 40 682 a 109 370.

También aparecen daños que faltaban: 36 fallecidos en 24 emergencias, entre ellos los 3 del derrumbe sobre un bus en
Huariaca (marzo de 2026), y el de Ayna (Ayacucho), que solo cuenta el segundo reporte. Los heridos suben sobre todo por las
infecciones respiratorias de las heladas de Puno y Cusco. Ninguna conclusión de la [validación](#validación) ni de los
indicadores de frecuencia cambia, porque usan DesInventar o cuentan registros, no daños; en la prueba con el INGEMMET los
intervalos se mueven 0,002 como máximo. Las sumas de daños de los CSV por área sí cambian: ningún registro de 2025 o 2026
llega ya al umbral de los registros intensivos (antes, 10).

**Cómo se comprobó** (`tests/test_coen_cuadro.py`, con cuadros reales):

- **Casi todos los cuadros se leen.** De los 7 662 textos descargados de 2025 y 2026, 126 quedan sin cifras (1,6 %); de los
  7 488 que entran al catálogo, 116. El lector anterior publicaba más viviendas destruidas que personas en más de 90 reportes;
  ahora eso se rechaza.
- **Lo que se lee es lo que dice el texto.** El lector coincide en las 723 cifras de 360 reportes al azar que copiaron a ojo cuatro
  sesiones de IA. No habían visto el lector ni sus resultados, y nadie había mirado antes esos reportes. El lector anterior daba
  otras cifras en 174 de los 315 que tienen alguna. Aun sin ninguna diferencia, los mal leídos pueden ser hasta el 1,3 % (límite
  superior de una cola, con 95 % de confianza y el peso de cada grupo). Ese límite vale para los 7 277 reportes de los que salió
  la muestra: quedaron fuera los que no se leen y los que ya se habían mirado para corregir el lector. Los 360 son 200 cuadros
  simples, 90 difíciles (cinco columnas o más, o varios cuadros), 25 que antes no se leían y 45 reportes sin cifras; 80 se copiaron
  dos veces y salieron iguales. Las copias salieron del texto y no de la imagen del PDF, porque el portal del INDECI no respondió
  ese día. Después de la muestra el lector cambió solo en los reportes con cifras sin unidad: 11 quedaron sin leer y 8 llevan una
  nota.
- **Se parece más a la evaluación oficial (EDAN), aunque no siempre es igual,** porque la EDAN puede ser de otro día. Se compararon
  las 1 389 emergencias de 2025 y 2026 de un solo lugar que tienen las dos: 1 224 cuyo reporte trae el código del SINPAD y 165 que se
  unieron por lugar y fecha, que coinciden menos:

  | Mismo número en el COEN y en la EDAN, de las que tienen alguno | Con el código | Por lugar y fecha | Todas | Con el lector anterior |
  |---|---|---|---|---|
  | Viviendas destruidas | 113 de 213 | 8 de 43 | 121 de 256 | 64 de 269 |
  | Fallecidos | 29 de 36 | 6 de 12 | 35 de 48 | 22 de 46 |

  De las 135 en que las viviendas destruidas no coinciden, en 103 solo las trae la EDAN (con el lector anterior, en 141 de 205).
- **No queda ningún cuadro de daños sin mirar.** Más abajo de la sección que se lee hay cuadros con cifras en nueve de los 7 662
  textos: seis son de maquinaria o ayuda entregada y tres, de personas atendidas en hospitales.
- **Las siete emergencias que levantaron la sospecha** se compararon con su PDF original.
- **Otra muestra anterior, de 140 cuadros,** queda como prueba para no volver atrás. Ya no mide el error: varios se miraron después
  para corregir el lector.

Falta que una persona compare una muestra con el PDF original: varias sesiones de IA pueden equivocarse en lo mismo. Los
fallecidos no tienen una comprobación propia dentro del cuadro, como la que tienen las viviendas (nunca más que personas).

## Conciliación de cifras

Ninguna fila puede tener más personas que habitantes en su área, más hectáreas que su superficie, ni repetir las
cifras de otra. Cuando pasa, la cifra no se borra ni se deja fuera de las sumas: se investiga de dónde sale y se
corrige por una ruta que queda en la fila y en `conciliaciones.csv` (`enso/historico/conciliacion.py`). Las
encontró la revisión de octubre de 2026: 18,3 millones de personas afectadas en el país bajaron a 16,4 millones al
contar una vez lo repetido y llevar al tope lo imposible.

**Con qué se compara.** La población de cada área en el año del evento (`Territory.population_at`, sumada sobre sus
distritos): la estimación del INEI de ese año (1990-2005, Boletín Especial N° 16), el censo de 2017 y las proyecciones
de 2018-2022 (Boletín Especial N° 27). En 2017 vale la mayor del censo y la proyección de 2018: el INEI proyectó con el
censo corregido por omisión (San Antonio de Huarochirí tiene 1 021 censados y 5 736 proyectados). Entre 2006 y 2016
vale la mayor de 2005 y 2017, porque no se sabe cuándo cambió la población (distritos divididos, migración); antes de
1990, la de 1990; después de 2022, la de 2022. Un distrito creado después de 2001 no suma a su provincia antes de su
creación (su gente estaba en el distrito del que se separó). Las viviendas se comparan con la mayor población que tuvo el
área hasta el año del evento, porque se quedan cuando la gente se va (Santiago de Quirahuara: 822 habitantes en 2005,
311 en 2022 y 314 viviendas afectadas en 2025). Las hectáreas, con la superficie del área.

**Rutas investigadas** (`data/historico/conciliaciones.yaml`, cada una con su motivo y su evidencia). Se revisaron una
por una las 128 filas de prensa que pasaban la población de su área, con su texto, las fichas de los mismos días en el
área, la población de cada nivel y, si hizo falta, otras fuentes (INGEMMET, Andina, IDMC, el PBI del Banco Mundial):

| Ruta | Qué pasó | Qué se hace | Ejemplo |
|---|---|---|---|
| `cifra-de-area` | La cifra es de la provincia o el departamento | Queda en la fila; `AreaCifras` dice de qué área es y se suma en ella y en las que la contienen, no en las menores | «Unos ochenta mil pobladores … quedaron aislados» en Santa Rosa (Pallasca, 1 578 habitantes): son de Áncash |
| `homonimo` | La fuente nombró un departamento o una provincia y se ubicó en el distrito del mismo nombre | La fila pasa a esa área, con su capital | «Ola de frío en Junín» en el distrito de Junín |
| `duplicado` | La cifra repite la de otra fila que la consolida | Se quita de esta fila (`CifrasFuente` la guarda) | Los 852 000 damnificados de la sequía de Puno de 1983 en Pilcuyo |
| `consolidado` | La fila es el total de un área cuyas partes tienen filas | Cuenta el resto | El total de Puno menos sus siete provincias |
| `transcripcion` | La cifra contradice la propia fila, o es imposible por algo que se puede comprobar (350 km dañados de una vía de unos 20) | Se corrige con ella, y la nota dice qué leyó el observatorio | 200 800 afectados por 200 viviendas en Caleta Cruz: 800 |
| `tope-poblacion` | Una ficha investigada pasa la población | Se cuenta toda la población | Recta (Bongará), 3 509 desplazados del IDMC para 215 habitantes |

Las pérdidas en US$ de DesInventar se revisaron con el tipo de cambio de cada mes que usa la propia fuente (pérdida en
soles del texto / `PerdidasUSD` en sus otras fichas: 1 030 soles por dólar en enero de 1983, 1 870 en agosto) y con
el PBI del Perú (Banco Mundial, `NY.GDP.MKTP.CD`): diez fichas se apartaban de su propio texto por 10, 100 o 1 000, o
pasaban lo posible (la sequía de Puno de 1983 tenía 43 961 millones de dólares, 2,5 veces el PBI de ese año).

**Reglas automáticas**, para lo que queda después de las investigadas, en este orden:

1. `duplicado`: dos fichas de la misma fuente, día, distrito y peligro con las mismas cifras en todas las columnas de
   impacto, cuando no puede ser casualidad (la misma nota de prensa, o tres columnas o más, 20 personas, 10 viviendas
   o 50 hectáreas). El SINPAD registró algunas emergencias dos veces con la misma evaluación (Colán, 20 de febrero de
   2017: fichas 82062 y 83459, 2 147 afectados cada una) y DesInventar repite el total de una nota en cada lugar que
   nombra. Cuenta la primera que registró la fuente; las demás quedan con `ImpactoEnTotales` = «no» y sus cifras. Dos
   fichas del SINPAD con una vivienda y cuatro personas son dos familias: se cuentan las dos.
2. `cifra-de-area`: las cifras salen de un reporte del COEN de toda una provincia («HELADAS EN LA PROVINCIA DE AMBO») y la
   ficha del SINPAD es de un solo distrito: se suman en la provincia, salvo los fallecidos, desaparecidos y heridos, que siguen
   contando en el distrito de la ficha. O hay más hectáreas que la superficie del área («valles
   de Lambayeque» en Monsefú): se suman en la menor área que la contiene y puede tenerlas.
3. `tope-poblacion`: una ficha con más personas que habitantes se lleva a toda la población del área (primero los
   damnificados, luego los afectados; los evacuados, reubicados y desplazados, cada uno). Son casi todas fichas del
   SINPAD de un distrito: el INDECI registra cada emergencia en uno.
4. `duplicado`: fichas del mismo día, peligro y distrito que juntas pasan la población se solapan (dos evaluaciones
   de la misma emergencia): cuenta la mayor.

La construcción se detiene si después de todo queda una fila, o un día de un peligro en un área, por encima de su
población o su superficie: hay que investigarla y anotarla en `conciliaciones.yaml`. Todo se deshace y se vuelve a
hacer en cada construcción, también con `--desde-catalogo` (`CifrasFuente` guarda el valor de la fuente), así que un
cambio en la población o en el YAML se aplica entero. La descripción de cada fila conciliada termina con una nota
«[Conciliación del observatorio: …]» que dice qué cambió y por qué. `resumen.json` (`conciliacion`) cuenta las filas
de cada ruta.

En la pestaña, una cifra de un área mayor se suma en esa área (y en el departamento y el país), no en el distrito, la
cuenca ni el río del registro, y la ficha del registro lo dice («cifras de Áncash»).

Una sola ficha no tiene cifra correcta con qué conciliarla: Carapo (Huanca Sancos), 12 de abril de 1997, con 141
fallecidos y 2 342 desaparecidos para 2 697 habitantes. Ningún cruce la confirma (la cita sin fecha, la causa
«Contaminación», dígitos de teclado, 3 434 reubicados, cargada aparte del compendio del INDECI de ese año, sin rastro
en el INGEMMET ni en la prensa), así que queda como registro con `sin-impactos` en `revisiones.yaml`, con esa
evidencia.

## Indicadores

Se calculan igual en Python (`enso/historico/indicadores.py`, para los CSV) y en el navegador
(`public/assets/js/historico-model.js`, para los filtros de cada persona); una prueba compara ambos.

Con T = temporadas (julio a junio) de 1970-71 a 2014-15 (45) e Y = temporadas con al menos un registro de
DesInventar en el área:

| Indicador | Definición | Para qué sirve |
|---|---|---|
| Años con daños | Y de T, con intervalo de Wilson al 95 % (Wilson, 1927; Brown, Cai y DasGupta, 2001), que funciona con muestras pequeñas y con 0 o T. «Como mínimo» es su límite inferior | Cuenta temporadas, no fichas: un Niño deja decenas de fichas en un distrito. El límite inferior ordena las áreas con pocos años sin premiar al azar |
| 1 de cada X años | T / Y, con intervalo [1 / superior, 1 / inferior] del de Wilson | La misma frecuencia, dicha como periodo de retorno |
| Probabilidad en 5 años | 1 − (1 − Y/T)^5, con intervalo [1 − (1 − inferior)^5, 1 − (1 − superior)^5] | Lo mismo, dicho como probabilidad; supone temporadas independientes |
| Lugares-años | Pares (distrito, temporada) con daños | En provincias y departamentos, cuántos de sus distritos sufren cada temporada |
| Razón de El Niño | (lugares-años en temporadas con Niño costero / esas temporadas) ÷ (lugares-años en las demás / las demás), con intervalo al 95 % cuasi-Poisson | Dónde El Niño costero aumenta los lugares con daños, y dónde no |
| Grandes Niños | Cuáles de FEN 1982-83, FEN 1997-98, Niño Costero 2017, Ciclón Yaku 2023 y FEN 2023-24 dejaron registros | La pregunta del especialista: ¿se repite? |
| Registros intensivos | Fichas con ≥ 30 fallecidos o ≥ 600 viviendas destruidas (umbral del GAR 2015 de UNDRR) | Separa los desastres grandes de los daños frecuentes y pequeños (en los CSV) |

Los tres primeros suponen que el clima y la exposición no cambian: son frecuencias del pasado, no pronósticos.

**Temporada con Niño costero.** La media del ICEN de enero a marzo, el pico de lluvias de la costa norte, supera
+0,5 °C, el umbral de condición cálida del ENFEN (Nota Técnica 01-2024). De 1970-71 a 2014-15 son seis: 1971-72,
1972-73, 1982-83, 1986-87, 1991-92 y 1997-98. La regla anterior («algún mes de diciembre a abril en Niño costero»)
marcaba 16 temporadas, muchas con un Niño débil o que empezó en abril, y diluía el efecto: con ella solo Piura y
Tumbes quedan claramente sobre 1. Sigue en los datos (`nino_hydro_years_any`) para la prueba de sensibilidad.

**Distritos que no son independientes.** Un Niño golpea a muchos distritos en la misma temporada, así que los
lugares-años varían más de lo que supone Poisson. El intervalo de la razón multiplica la varianza de Poisson por la
dispersión φ = χ² de Pearson de los lugares-años por temporada / (T − 2), con mínimo 1 (cuasi-Poisson; McCullagh y
Nelder, 1989). Con φ = 5 el intervalo es √5 ≈ 2,2 veces más ancho. φ queda en la columna `dispersionNino` de los CSV.

**Dosis-respuesta.** Como prueba que no depende de un umbral, un modelo de Poisson log μ = a + b · ICEN de enero a
marzo (Newton-Raphson; intervalo de Wald multiplicado por √φ) da cuánto cambian los lugares con daños por cada grado
del ICEN (`dose_response`).

**Solo DesInventar entra a la frecuencia.** El SINPAD (2016 en adelante) tiene más de diez veces los registros por
año de DesInventar; IDMC 2025-2026 solo incluye emergencias con viviendas inhabitables. Mezclarlas cambiaría la frecuencia
por un cambio de fuente, no del clima. Las fuentes posteriores sí cuentan para los registros, los impactos, los
grandes Niños y el mapa, y sirven para la validación.

**Se quitó el nivel de atención.** La regla anterior (muy alto, alto, medio o bajo según los grandes Niños y la
frecuencia) no tenía validación y marcaba muy alto a 127 de 196 provincias: no ordenaba. La revisión independiente
recomendó quitarla. El ranking ordena ahora por la frecuencia o por su límite inferior, cuya capacidad de ordenar sí se
midió (ver [Validación](#validación)).

Resultados principales (catálogo de diciembre de 2026):

- **El Niño costero aumenta los lugares con daños en la costa norte y centro.** Lugares con daños por temporada con
  Niño costero frente a las demás: Piura 3,6 veces (IC 95 %: 2,3–5,4), Lambayeque 3,1 (1,9–5,1), La Libertad 2,7
  (1,6–4,8), Áncash 2,7 (1,6–4,6), Tumbes 2,5 (1,6–3,9), Ica 2,2 (1,3–3,6), Lima 1,9 (1,3–2,8) y Arequipa 1,9
  (1,4–2,7); el Perú, 1,6 (1,1–2,2). Los mismos ocho tienen también una dosis-respuesta claramente positiva. En los
  demás departamentos el intervalo incluye 1: no hay diferencia clara.
- **Los mismos lugares se repiten.** Piura, Tumbes, Lambayeque, La Libertad, Áncash, Cajamarca, Lima e Ica tienen
  registros en los cinco grandes Niños. En la costa norte, el 98 % de los distritos golpeados en 1982-83 y en 1997-98
  volvió a tener registros en 2017 (y el 81 % de los que no lo fueron en ninguno).
- **El peligro de hoy coincide con la historia.** 81 de los 90 distritos con puntos críticos de peligro muy alto de la
  ANA tienen registros en dos o más grandes Niños (Chimbote, Lurigancho, Chicama, Piura y otros). La capa de la ANA
  cubre sobre todo la costa.

## Validación

El equipo pidió que cada cifra de la pestaña salga de los datos con un método establecido y que se ponga a prueba de
forma independiente. Se hizo en dos partes.

**1. Revisión independiente.** Dos revisores, sin ver el trabajo del otro, revisaron el método y los datos (fila por
fila en muestras). Encontraron cifras de impacto del IDMC que no sumaban a los totales, fechas del SINPAD 2016-2018
corridas un día, emergencias del IDMC contadas dos veces con su gemela del SINPAD, notas de prensa sobre bonos o
reconstrucción tomadas como eventos, una regla de temporada de Niño demasiado amplia, intervalos que suponían
distritos independientes, un «nivel de atención» sin validar y frases que decían más de lo que mostraban los datos.
Todo se corrigió (ver [Reglas de calidad](#reglas-de-calidad) e [Indicadores](#indicadores)).

**2. Prueba fuera de muestra**, como se verifica un pronóstico. Los indicadores usan solo DesInventar de 1970-71 a
2014-15; las emergencias del SINPAD de 2016-17 a 2025-26 no entran a ningún indicador, así que sirven para ponerlos a
prueba con datos que el método no vio (`enso/historico/validacion.py`). Los resultados quedan en `resumen.json`
(`validacion`) y en la sección «¿La historia anticipa lo que vino después?» de la pestaña.

| Pregunta | Método | Resultado (catálogo de diciembre de 2026) |
|---|---|---|
| ¿La frecuencia del pasado ordena bien las áreas? | AUC (área bajo la curva ROC; Hanley y McNeil, 1982): la probabilidad de que un área-temporada con emergencias en 2016-2025 tenga más frecuencia histórica que una sin emergencias. Intervalo al 95 % por remuestreo de áreas (bootstrap por conglomerados, 500 réplicas). Solo el orden es comparable: el SINPAD registra muchas más emergencias por año que DesInventar | Provincias: 0,75 (0,62–0,86) con todos los peligros; heladas y friaje 0,81, huaycos y deslizamientos 0,72, inundaciones 0,64. Distritos: 0,55 (0,53–0,56), casi como el azar; heladas 0,63 |
| ¿Anticipan mejor los puntos de peligro del INGEMMET? | La AUC de los puntos inventariados hasta 2015 (`data/historico/ref/inventario-ingemmet.csv`) la de la frecuencia y la de ordenar los distritos solo por su superficie, con las mismas temporadas, y sus diferencias. Entran los 1 870 distritos con superficie en `distritos.csv`; los 21 creados después no, y los distritos de donde salieron conservan ahí su superficie anterior. Intervalo al 95 % por remuestreo de provincias (500 réplicas). Los cortes de gravedad se fijaron antes de ver el resultado | Para todas las emergencias, sí, aunque poco: 0,61 frente a 0,54 (diferencia 0,08; 0,03 a 0,12). Para las graves no hay diferencia clara: con viviendas destruidas, 0,57 frente a 0,55 (−0,01 a 0,05); con fallecidos o desaparecidos, 0,61 frente a 0,61 (−0,04 a 0,03); con fallecidos o 10 o más viviendas destruidas, 0,55 frente a 0,58 (−0,07 a 0,01). Y en ningún caso le ganan a la sola superficie, que da 0,61, 0,59, 0,65 y 0,60; en los dos cortes con fallecidos, la superficie ordena mejor |
| ¿Se repitió el efecto de El Niño? | Razón de El Niño de 2016-2025 (temporadas con Niño costero: 2016-17, 2018-19, 2022-23 y 2023-24) en las áreas donde la de 1970-2015 fue claramente mayor que 1 y en las demás; correlación de Spearman entre el orden de las áreas en los dos periodos | Departamentos: 1,21 (0,92–1,61) donde la histórica era mayor que 1, frente a 1,01 (0,85–1,19); Spearman 0,73. Provincias: 1,28 (0,93–1,76) frente a 1,02 (0,86–1,22); Spearman 0,43. Va en la dirección esperada; con solo cuatro temporadas de Niño, los intervalos incluyen 1 |
| ¿Acierta la probabilidad de daños? | Con la misma fuente: la frecuencia de DesInventar 1970-1999 como probabilidad de daños en cada bloque de cinco años de 2000-2014 (1 891 distritos). Puntaje de Brier y su habilidad frente a decir siempre la tasa base (Wilks, 2011), diagrama de confiabilidad y la misma frecuencia suavizada por Bayes empírico (beta-binomial por momentos) | Habilidad 0,05 sin suavizar y 0,10 suavizada: mejora poco sobre la tasa base (31 %). Exagera en los extremos: donde da 0 %, el 17 % de los distritos tuvo daños; donde da más de 80 %, el 76 % |
| ¿Vuelven los grandes Niños a los mismos lugares? | Frecuencia condicional: de los distritos golpeados en 1982-83 y 1997-98, en uno de los dos o en ninguno, cuántos tuvieron registros en 2017 | Costa norte (Tumbes, Piura, Lambayeque y La Libertad): 98 % de los golpeados en los dos, frente a 82 % en uno y 81 % en ninguno (90 % en total). 13 departamentos del Plan de Reconstrucción: 91 % frente a 75 % y 76 % |
| ¿Depende la razón de El Niño de la regla elegida? | Sensibilidad: la regla de temporada, la regla anterior y la dosis-respuesta por grado de ICEN | Los ocho departamentos con razón claramente mayor que 1 también la tienen por grado de ICEN; con la regla anterior, solo Piura y Tumbes |

Qué quiere decir:

- Para decidir dónde mirar primero, la historia sirve **por provincia y por peligro**, no por distrito. Por distrito,
  los puntos de peligro del INGEMMET ordenan algo mejor las emergencias en general, pero no las graves, y no mejor que
  la sola superficie: un distrito grande tiene más puntos y más emergencias. Hasta diciembre de 2026 esta página decía
  que anticipaban mejor las graves, sin haberlo probado; el 72 % de emergencias en distritos «documentados» no lo
  muestra, porque al azar sería entre 68 % y 69 % (ver
  [¿Se sabía antes?](#se-sabía-antes-peligros-documentados-y-emergencias)). Los puntos críticos de la ANA no se han
  probado. La fecha del INGEMMET puede ser la de carga y no la de campo: muchos puntos comparten el mismo día.
- `inventario-ingemmet.csv` suma los puntos por distrito y año de las capas 0 y 1 del INGEMMET: 36 839 puntos, los mismos
  que `prevencion.json` (el SHA-256 de cada capa está en `fuentes.json`). Lo rehace cada cosecha que baja las dos capas; una
  sin ellas lo deja como está. La prueba usa los de hasta 2015.
- El efecto de El Niño en 1970-2015 es claro en ocho departamentos de la costa, con la razón publicada y por grado de
  ICEN; con la regla anterior, solo en Piura y Tumbes. Después de 2015 va en la misma dirección, pero con cuatro
  temporadas de Niño el intervalo incluye 1: **no se puede decir que se repitió**. Las frases del sitio salen de estos
  intervalos (`public/assets/js/historico-lectura.js`), no se escriben a mano.
- «1 de cada X años» y «probabilidad en 5 años» son frecuencias del pasado: anticipan poco y exageran en los extremos.
  Por eso la pestaña siempre las muestra con su intervalo.
- Los grandes Niños vuelven a los mismos lugares, y también a otros: en la costa norte tuvo registros en 2017 el 98 %
  de los distritos golpeados en 1983 y 1998, y el 81 % de los que no lo fueron en ninguno de los dos.

Las pruebas (`tests/test_historico.py`) comprueban cada método con datos de resultado conocido (el AUC, una
dosis-respuesta exacta, una predicción perfecta y una que falla en la calibración, la repetición de los grandes Niños,
los intervalos de Wilson y cuasi-Poisson), que Python y el navegador den lo mismo, y que la validación publicada tenga
todas sus partes.

## Cómo usar los indicadores

La pestaña lo resume en «Cómo usar esta pestaña», abierto al entrar.

| Para | Use | No concluya |
|---|---|---|
| Saber qué pasó y dónde | La lista de registros de cada ficha, con su fuente y las otras fuentes que cuentan lo mismo | Que un lugar sin registros no tiene peligro: DesInventar se armó con prensa e informes, y hay más registros donde hay más gente y acceso |
| Elegir provincias que mirar primero | «Años con daños» o «Años con daños, como mínimo», por peligro | Que el orden por distrito es confiable: casi como el azar (AUC 0,55) |
| Prepararse para un Niño fuerte | La razón de El Niño donde su intervalo queda sobre 1, los mapas de los grandes Niños y «Si se repite un gran Niño» en cada ficha | Que la razón mide la magnitud del daño: cuenta lugares con registros. Tampoco compare grandes Niños en cantidad: cada uno viene de fuentes con densidad distinta |
| Saber qué se conocía antes de cada emergencia | «¿Se sabía antes?», comparado con el azar | Que «documentado» quiere decir «evitable»: el inventario marca puntos de peligro, no obras |
| Cifras de daños | Los totales que reportó cada fuente | Que un vacío es cero: es «no reportado», o un reporte del COEN que no se ha descargado o no se pudo leer |

Una frecuencia de 0 de 45 años tiene intervalo 0–8 %: quiere decir «sin registros en DesInventar», no «sin peligro»;
uno de cada seis distritos así tuvo daños en los cinco años siguientes. La «alerta según la historia» del aviso del
Niño en curso nombra solo los departamentos con razón de El Niño claramente mayor que 1; las alertas oficiales son
las del ENFEN, el SENAMHI y el INDECI.

## Peligro identificado hoy (contexto)

La historia dice dónde golpeó; los inventarios oficiales dicen dónde el peligro está identificado hoy. La ficha de
cada área muestra los dos juntos: los puntos críticos de la ANA (con el sector, el peligro, la población y las
viviendas expuestas, la acción recomendada y su costo), las zonas críticas del INGEMMET (con el boletín técnico), el
número de puntos de peligro geológico inventariados y los establecimientos de salud afectados en 2023. No son eventos
con fecha y no entran a ningún indicador.

## ¿Se sabía antes? Peligros documentados y emergencias

Para poner a prueba la idea del especialista (poca prevención desde los años 90), para cada emergencia oficial con la
fecha del evento (SINPAD, DesInventar y COEN, desde 2003) se mira qué se sabía antes en su distrito
(`enlace.prevention`):

- **Inventario**: si el INGEMMET ya había inventariado ahí un punto de peligro del mismo grupo, con fecha anterior a
  la emergencia (movimientos en masa para huaycos y deslizamientos; peligros geohidrológicos para inundaciones y
  erosión; las lluvias valen para los dos).
- **Informe técnico**: si había una evaluación del INGEMMET o del IGP de ese distrito de un año anterior.
- **Peligro inminente**: si había una declaratoria de emergencia por peligro inminente de un peligro compatible en
  los 365 días anteriores. Una declaratoria de toda una provincia o un departamento cuenta para cada uno de sus
  distritos.

Resultados (`prevencion.json` del catálogo publicado, diciembre de 2026):

- **El 72 % de las emergencias oficiales desde 2016** (90 944 de 127 047) ocurrió en un distrito donde el peligro ya
  estaba documentado; casi todas (82 773) por el inventario del INGEMMET. En 2017 fue el 85 %; en 2025, el 75 %.
- **1 698 de los 1 819 distritos** con emergencias en cinco o más temporadas desde 2003 tenían el peligro inventariado
  o evaluado.
- **Declaratorias**: de 475 decretos, 92 son por peligro inminente (prevención), 117 por impacto (respuesta), 217 son
  prórrogas y 49 quedan sin clasificar (la tabla de la pestaña los suma con las prórrogas).
- **Comparado con el azar.** Casi todos los distritos tienen algún peligro inventariado, así que la mayoría de las
  emergencias caería en un distrito «documentado» aunque la documentación no tuviera relación con ellas. La
  construcción completa calcula cuántas lo estarían si las mismas emergencias, con su fecha y su peligro, cayeran en
  un distrito al azar: uniforme y según la población (`eventosConAvisoAzar` y `eventosConAvisoAzarPob` de cada año en
  `prevencion.json`; es una prueba de permutación, como en Bar-Hillel, 1980). Al azar habría sido
  el 68 % (uniforme) o el 69 % (según la población): solo 3 a 4 puntos menos que el 72 % observado. Esa diferencia es lo
  más que la documentación puede haber anticipado; no prueba que lo hiciera.

Cómo leerlo:

- *Documentado* no quiere decir *evitable*. Quiere decir que el Estado tenía el peligro identificado en ese distrito
  antes de la emergencia. El inventario marca puntos de peligro, no obras. Esta cifra no mide cuánta prevención se
  hizo ni si se pudo evitar el daño: para eso hace falta comparar lugares con y sin obras, antes y después
  (diferencias en diferencias).
- La proporción se compara entre años, no la cantidad: desde 2016 el SINPAD registra diez veces más emergencias por
  año que DesInventar antes, y el inventario del INGEMMET creció mucho entre 2003 y 2013.
- La prensa y los registros curados no entran a esta cuenta.

En la pestaña, la sección «¿Se sabía antes?» muestra la proporción por año, la comparación con el azar, la tabla por
año, los llamamientos de la Cruz Roja y estos avisos; la ficha de cada área, su propio recuento.

## La pestaña

- **Descargar los datos**, en la cabecera: las tres formas de bajar los datos en el esquema del tablero del equipo de
  prevención (las 13 columnas primero, luego los metadatos): el catálogo completo (`eventos.zip`, con su fecha), el
  filtro del mapa (la [tabla de registros](#tabla-de-registros-y-descargas), al final) y lo más nuevo
  (`data/news/eventos-noticias.csv`, las noticias de cada día en el mismo esquema). Noticias y Mi zona dicen lo mismo:
  Mi zona descarga los registros del lugar con el mismo archivo que la tabla.
- **Aviso del Niño en curso**, con el último ICEN (y si es preliminar), y la **alerta según la historia**: los
  departamentos donde las temporadas con Niño costero tuvieron claramente más lugares con daños (intervalo de la
  razón sobre 1).
- **Cómo usar esta pestaña**: para qué sirve y qué no concluir, con las cifras de la validación.
- **Mapa** por departamento, provincia o distrito, con filtros de evento (grandes Niños, uno en particular, el Niño
  en curso, cualquier Niño, La Niña, años neutros), de peligro y de temporadas, y la métrica a pintar: años con daños,
  años con daños como mínimo (el límite inferior del intervalo), grandes Niños, lugares con daños con Niño (las áreas
  cuyo intervalo incluye 1 van en gris), registros, fallecidos, afectados o viviendas destruidas. Los cortes de «años
  con daños» cambian con el nivel (un departamento casi siempre tiene daños; un distrito, rara vez). Con un filtro de
  evento o de temporadas la razón de El Niño no se muestra: compararía un evento con sus propias temporadas, o muy pocas. Con un área elegida, el
  mapa dibuja sus registros con un punto más fino que el distrito (punto lleno: el de la fuente; anillo: el centro
  poblado que nombran; más grande cuantos más registros); el botón «Cuencas (ANA)» dibuja las 231 cuencas e
  intercuencas. Todo el estado queda en la dirección (`#/memoria?nivel=distrito&area=200105&cuencas=1`) para
  compartir una vista.
- **Vistas de detalle**, en la cabecera del mapa (`Resumen | Detalle: Cuencas · Ríos y lugares · Daños y pobreza`):
  cambian lo que dibuja el mismo mapa y su panel, sin agregar tableros debajo, y usan los filtros de evento, peligro
  y temporadas. Ver [Vistas de detalle del mapa](#vistas-de-detalle-del-mapa).
- **Ficha** de cada área: años con daños, 1 de cada X años y probabilidad en 5 años, cada uno con su intervalo;
  grandes Niños, registros del Niño en curso, «si se repite un gran Niño» (con cuántos de sus lugares golpeados antes
  volvieron a tener registros), peligro identificado hoy, «¿se sabía antes?», impactos, peligros, temporadas con daños
  y la lista de registros con su descripción, su fuente y las otras fuentes que cuentan lo mismo («También lo
  cuentan…», con enlace a cada reporte o nota).
- **Línea de tiempo** de lugares con daños por temporada, con las temporadas de Niño costero marcadas.
- **Los grandes Niños uno al lado del otro** (dónde dejó registros cada uno) y la **tabla de lugares golpeados en dos
  o más**.
- **Ranking**: las 40 primeras áreas, con la frecuencia y su intervalo. Si hay más, la tabla dice cuántas y cómo ver una:
  el buscador o el mapa. El CSV de indicadores las trae todas, sin filtros.
- **¿La historia anticipa lo que vino después?**: la [validación](#validación), con su lectura.
- **¿Se sabía antes?** y **antes de 1970**: los lugares con registros de archivo y de lagunas glaciares, con sus años.
- **Evidencia** sobre la prevención desde los años 90 y **fuentes, método, límites y descargas** (catálogo, CSV de
  indicadores, contexto y prevención, y el diccionario de datos).
- **Registros del catálogo**, al final: la tabla de los registros que suma el mapa, con su descarga. Ver
  [Tabla de registros y descargas](#tabla-de-registros-y-descargas).

El diseño sigue las prácticas de los tableros de riesgo de referencia (DesInventar, el Índice de Riesgo INFORM, el
SIGRID del CENEPRED): mapa coroplético con tabla equivalente, colores de una sola tonalidad para magnitudes y
divergentes centrados en 1 para la razón de tasas, estados con icono y texto (no solo color), cifras con su fuente,
frecuencias y razones con su intervalo, y avisos claros de lo que el dato no dice.

### Tabla de registros y descargas

La última sección de la pestaña (`public/assets/js/historico-tabla.js`) muestra los registros detrás del mapa:

- **Sigue los filtros del mapa**: evento, peligro, temporadas y el área elegida (los registros cuyo ubigeo empieza con
  el del área). Las casillas y las fichas de las vistas de detalle no la filtran.
- **Muestra primero los 25 más recientes** y «Mostrar 25 más» o «Mostrar 200 más» agregan filas sin cambiar de página
  (el foco pasa a la primera fila nueva), con «Mostrando X de N registros». Se ordena por fecha, peligro, lugar,
  fallecidos, afectados o viviendas destruidas con el botón de cada encabezado (`aria-sort` en la columna ordenada y un
  aviso para lectores de pantalla); los empates van por fecha y por la posición en el catálogo, así que el orden no
  cambia entre visitas.
- **Columnas**: fecha (solo lo que se sabe), peligro, lugar, ubigeo, TipoEvento, descripción, ubicación, duración,
  los tres daños de `eventos.json` (fallecidos y desaparecidos, afectados y damnificados o desplazados, viviendas
  destruidas), fuente (enlace), latitud y longitud, fase ENSO y confianza.
- **Pide solo lo que hace falta**: las columnas compactas ya están en el navegador; `coordenadas.json` (100 KB
  comprimido) se pide cuando la tabla está por verse; las fichas (`detalle/<dep>.json`, de 50 a 800 KB comprimido
  cada una) se piden solo para los departamentos de las filas visibles: hasta 3 sin preguntar y, si son más, con el
  botón «Cargar descripción, ubicación, duración y fuente».
- **Descargas**: «Descargar los N registros del filtro (CSV)» arma en el navegador las 13 columnas del tablero del
  equipo de prevención y 30 de la Memoria (Id, Origen, PrecisionFecha, GrupoPeligro, DangerTypeMetodo, PrecisionGeo,
  Lugar, CuerpoAgua, FaseENSO, AtribucionENSO, las 15 cifras de impacto, FuenteCita, Confianza, FechaTipo,
  Corroboracion y FuentesAdicionales), en el orden de la tabla y con el nombre del filtro en el archivo
  (`memoria-desastres_piura-piura-piura_agua_2026-10-26.csv`). Pide las fichas departamento por departamento y de
  cada una guarda solo las filas del filtro. Sin filtros, el botón es el del catálogo completo (`eventos.zip`, con
  todas las columnas). Si no llega la ficha de un departamento, el archivo se descarga igual y el aviso dice cuáles
  van sin descripción, ubicación ni fuente.
- **Mismo formato que el catálogo**: UTF-8 con BOM, comillas solo donde hacen falta (RFC 4180) y la misma protección
  contra fórmulas que `eventos.csv` (un texto que empieza con `=`, `+`, `-` o `@` y no es un número lleva un apóstrofo
  delante; las coordenadas negativas quedan como números).

Validación (`tests/test_historico_tabla.py` y `tests/js/historico-tabla.test.mjs`): el CSV que arma la página con
`eventos.json`, `coordenadas.json` y `detalle/` es igual a `eventos.csv` en las 147 313 filas y las 43 columnas (las
cifras con decimales en cero, como 4.0 hectáreas, salen como 4); `coordenadas.json` es el que sale del catálogo; y las
funciones cubren la protección contra fórmulas, las fechas incompletas, los registros de provincia o departamento, las
fichas que no llegan, el orden estable y el escape del texto de las fuentes.

## Vistas de detalle del mapa

Lo que el catálogo sabe más fino que el distrito (la cuenca de cada registro, el río, la quebrada, la laguna o el
centro poblado que nombra, su punto) y lo que dice el CENEPRED de cada manzana, en tres vistas del mismo mapa. La
vista con que abre el mapa se sortea y se mide (ver [Mapa de alertas](mapa-alertas.md#analítica-anónima-y-decisión),
experimento `memoria`): con el tiempo, la que más se usa queda como la de la mayoría. El estado queda en la dirección
(`#/memoria?vista=cuencas&cuenca=137554&foco=r:137554:rio rimac`), también con «Resumen» (`vista=resumen`). Si no llegan
los datos de un detalle, la vista sigue elegida y el lugar del mapa lo dice, con «Reintentar».

- **Cuencas**: las 231 unidades hidrográficas de la ANA, pintadas por defecto con la parte de los años 1970-2015 con
  daños en la cuenca (la misma frecuencia que las áreas, `summarize`), o por registros cada 1 000 km² (la superficie
  sale del trazo de cada cuenca: las 231 suman 1 303 455 km², 1,4 % más que la superficie oficial del Perú por la
  simplificación de la costa), registros, grandes Niños, fallecidos, afectados o viviendas. Una cuenca grande junta
  más registros solo por su tamaño: por eso no se pinta por defecto con los registros. Con una cuenca elegida, el
  mapa se acerca a ella y dibuja sus ríos nombrados; la ficha da sus indicadores, sus peligros, sus temporadas, sus
  distritos, sus ríos y centros poblados más nombrados y sus registros con más daños.
- **Ríos y lugares**: los 12 508 registros con un punto propio (6 930 de campo, 5 182 en un centro poblado y 396 sobre
  un río, una quebrada o una laguna), en hexágonos de unos 15 km en el mapa entero (cada punto en el hexágono de
  centro más cercano) y como puntos al acercarse; encima, los ríos que nombran los registros, más gruesos cuantos más
  registros los nombran. Al lado, los ríos y los centros poblados más nombrados; cada uno abre su ficha.
- **Daños y pobreza**: un mapa bivariado por distrito, con la frecuencia de daños y la pobreza monetaria del INEI en
  terciles (3 × 3 colores; tocar una casilla de la leyenda deja solo esos distritos), y las manzanas que el CENEPRED
  evaluó con riesgo ante El Niño 2026-2027 en Piura, Tumbes y Lambayeque, con su población del censo 2017. No es un
  índice de riesgo oficial: muestra dónde coinciden dos cosas.

Archivos (se piden solo al abrir un detalle):

| Archivo | Qué trae | De dónde sale |
|---|---|---|
| `historico/finos.json` | Por registro, en el orden de `eventos.json`: su cuenca, su punto fino si lo tiene (`[i, lat, lon, cómo, radio]`) y el centro poblado y el cuerpo de agua que nombra | `python -m tools.build_historico` (`fine_payload`) |
| `historico/historia.json` | Una fila por distrito, provincia y cuenca: registros, años con daños sobre años de cobertura (las cuencas cuentan temporadas), grandes Niños, último registro, fallecidos, peligro más frecuente, primer año, población y nombre. La usa el mapa de Noticias | `python -m tools.build_historico` (`history_payload`) |
| `capas/rios-mapa.json` | El trazo de cada río, quebrada o laguna nombrado, juntado por cuenca y nombre: los tramos de la Carta Nacional con ese nombre que pasan por un distrito donde un registro lo nombra, enteros (la Carta corta los cauces en confluencias y bordes de hoja). Los nevados, volcanes y abras son puntos, no trazos | `python -m tools.build_capas_mapa` |
| `capas/manzanas-riesgo.json` | Las manzanas en riesgo del CENEPRED: punto central, distrito, centro poblado, nivel, población y viviendas | `python -m tools.build_capas_mapa --manzanas` |

Validación (pruebas en `tests/test_capas_mapa.py` y `tests/js/historico-detalle.test.mjs`): 759 de los 762 nombres de agua
por distrito del catálogo tienen trazo (faltan tres lagunas muy chicas); cada trazo junta en la página los mismos registros que en Python (la página
une cada registro con su trazo por distrito y nombre, la cuenca la da el trazo); los trazos caen en sus distritos y
cuencas; ningún punto fino cae a más de 3 km de su distrito (885 de 12 476 caen fuera, cerca del borde, por los
límites simplificados del mapa); las filas de `historia.json` cuentan lo
mismo que `eventos.json`; las manzanas caen en los tres departamentos y en distritos del mapa.

## Evidencia sobre la prevención desde los años 90

La sección «¿Se ha hecho poca prevención desde los años 90?» de la pestaña reúne las afirmaciones a favor y en contra,
cada una con su fuente (`public/assets/js/historico-evidencia.js`). El veredicto es **en parte cierto**:

- **Sí se hizo**: el SINAGERD (2011), el CENEPRED y un programa presupuestal de prevención; alertas y pronósticos
  mejores. Los fallecidos reportados por evento bajaron: 512 (1982-83), unos 374 (1997-98), 162 (2017), 84 (2023);
  también por millón de habitantes (unos 28, 15, 5 y 2,5). Son cuatro eventos de intensidad distinta, contados por
  fuentes distintas: muestran menos muertes, no prueban una tendencia.
- **Sigue pendiente**: en 2017 el Plan Integral de Reconstrucción prometió soluciones definitivas en 17 ríos, el
  drenaje de cuatro ciudades y cuatro quebradas; en 2023 el Contralor dijo que la reconstrucción «ha fracasado» y a
  mayo de 2026 solo 9 de 102 soluciones integrales estaban terminadas. El río Piura conduce hoy cerca de la mitad del
  caudal pico de 1998.
- **Conclusión para la preparación**: si se repite un Niño fuerte, lo esperable son daños en casi toda la costa
  norte, no solo en los lugares ya golpeados (en 2017 tuvo registros el 98 % de los distritos golpeados en 1983 y 1998,
  y el 81 % de los que no lo fueron en ninguno). Que la mortalidad de 1983 no se repita es un juicio de expertos, no una estimación.

## Límites

- **Sesgo de las fuentes.** DesInventar se arma con prensa nacional e informes del INDECI: hay más registros de
  ciudades y lugares accesibles, y menos antes de los años 90. Una zona sin registros no es una zona sin peligro.
- **Cambio de fuentes en el tiempo.** Las barras de la línea de tiempo y los mapas de cada gran Niño no se comparan
  en cantidad: hasta 2015 vienen de DesInventar y desde 2016 del SINPAD, mucho más denso. Por eso los mapas de los
  grandes Niños muestran presencia y no cantidad.
- **El SINPAD desde 2019 no trae descripción.** El portal da el peligro principal, el distrito, la fecha, el
  nivel y el estado de cada emergencia: esas fichas se ubican en la capital del distrito, salvo que se sepa algo más
  fino, y su tipo es el que nombra el SINPAD. Las cifras de daños vienen de la evaluación (EDAN) de la capa del
  GEOSINPAD; de 112 253 fichas desde 2019, 45 940 las traen. Una fila distrital del IDMC, que parte de las mismas
  emergencias del INDECI, se une a su emergencia del SINPAD (mismo distrito, ±1 día) y completa la que no tiene
  evaluación. Las filas del IDMC por departamento y mes son resúmenes de desplazamiento, no eventos aparte; no
  tienen gemela y siguen como filas propias. Quedan fuera las que el
  SINPAD llama «otros», las epidemias y plagas (sin descripción no se sabe si las causó el clima), y los derrumbes
  de viviendas y los aniegos, que casi siempre no son climáticos.
- **Los impactos** son los que publicó cada fuente; las fuentes discrepan (Huggel et al., 2015). Un registro curado
  que resume un área ya detallada por otra fuente con cifras no suma sus impactos dos veces (`ImpactoEnTotales`).
- **Ubicación.** Los registros se ubican por el UBIGEO o el nombre de la fuente; si el nombre está abreviado
  («S. J. DE LURIGANCHO»), por el punto de la fuente dentro de los límites vigentes del INDECI (los 1 891 distritos,
  también los creados después de 2020). Un punto de la fuente que cae en un distrito creado después de 2020, en la
  misma provincia que el distrito que nombró la fuente (el SINPAD de 2017 dice Padre Abad y el punto está en lo que
  hoy es Boquerón), lleva el UBIGEO del punto: el código es el vigente. Las filas sin punto propio llevan el del
  centro poblado que nombran (con su `RadioKm`) o las coordenadas de la capital del distrito, de la provincia o del
  departamento (`interior-distrito`: un punto dentro del distrito cuando el nomenclátor no trae su capital): las de
  capital se agrupan en las capitales en un mapa de puntos, y no deben leerse como el lugar exacto. Un punto que la
  fuente pone en la capital o repite para todo el distrito tampoco es el lugar del evento y no cuenta como
  `coordenada-fuente`. Solo 1 de cada 12 filas tiene un punto más fino que el distrito. `tests/test_geolocalizacion.py` comprueba que cada punto publicado cae en su área.
- **Fechas.** La fecha de una fila propia del COEN cuyo PDF no se leyó es la de su primer reporte, y la de una nota
  de prensa, la de su publicación (`FechaTipo`): pueden ir días después del evento. Esas filas nunca tienen confianza
  alta. DesInventar pone el 1 de enero cuando no conoce el día; esas fichas quedan con precisión de mes.
- **Tipo de peligro.** Donde la fuente dice solo «inundación» y el texto no da pistas, queda *Inundacion (sin
  detalle)*: no se sabe si fue fluvial o pluvial.
- **Eventos con nombre.** *Niño Costero 2017* y *Ciclón Yaku 2023* se asignan a todo registro de lluvias,
  inundaciones, huaycos, deslizamientos, oleaje o viento de esos meses en sus departamentos, aunque algún daño se
  deba a otra causa. Lo mismo vale para los Niños del ICEN: la atribución es temporal.
- **Más registros con el tiempo.** DesInventar tiene menos fichas antes de 1990 y más en los años 2000, y los
  registros se ubicaron mejor con los años: la frecuencia mezcla el clima con cómo se registraba. Por eso la
  validación compara el orden de las áreas y no los conteos.
- **La copia del SINPAD 2015-2018 no es oficial** (la subió una cuenta de terceros a ArcGIS Online). Si el INDECI
  publica la serie, debe reemplazarla.
- **Cuadros del COEN que no se entienden.** 116 reportes quedan sin cifras de daños (`cuadrosSinLeer` en
  `fuentes.json`): sus daños existen y no están en los totales. Se prefiere eso a publicar una cifra en la columna
  equivocada (T215 en [la ronda del 28 de diciembre](rondas/2026-12-28-danos-del-coen.md)). 64 filas que no tienen cifras de otra fuente lo dicen («sin leer»). Casi
  un tercio son fichas rápidas con «SI/NO» y cantidades, que no son un cuadro.
- **Reportes del COEN en la fila de otra emergencia** (T163). Un reporte que se une por lugar y fecha puede ser de otro evento del
  mismo distrito en esos días. En Tambo (La Mar, Ayacucho) hubo un incendio el 11 de octubre de 2026 en Santanhuaylla y otro el 13
  en Osno, y el SINPAD solo tiene una ficha de esos días: la fila trae las 8 hectáreas del primero y el fallecido del segundo. De
  las 17 filas que suman lo que cuenta un segundo reporte, en 11 los dos reportes dan días distintos, con 3 días de diferencia
  como máximo, y en 15 nombran localidades distintas. Las cifras son del distrito correcto, pero lo que los dos cuentan (dos
  incendios de 15 y 35 hectáreas en Cangallo) entra una sola vez, así que los totales pueden quedar cortos. En otras 93 filas el
  segundo reporte da otras cifras y no se suma: son 1 565 hectáreas, 801 de ellas en las 56 filas cuyos reportes dan días
  distintos. En 22 de las 93 los dos traen el código de la fila, así que son la misma emergencia (422 hectáreas). Si el segundo da
  la misma cifra que el primero, la fila no lo dice y aquí no está contado. Tampoco están en ningún total las cifras de 13
  segundos reportes con el código de una emergencia que no está en el catálogo (61 damnificados, 14 afectados, 2 heridos, 13
  viviendas, 88,7 hectáreas, 0,14 km de vías y 2 colegios): la descripción de la fila las dice.
- **Reportes del COEN sin su PDF.** Solo se conoce el título del listado. Si nombra otro distrito, la fila queda en ese: entre los
  reportes de 2025 y 2026, que sí tienen el PDF, le pasa a 39 de 7 511.
- **Totales de provincia que incluyen a sus distritos.** En diciembre de 2025 el COEN dio el total de cultivos dañados por las
  heladas en cuatro provincias de Huánuco (Huamalíes, Huánuco, Ambo y Marañón), y ocho fichas de sus distritos traen su propia
  evaluación. Una parte de esas hectáreas está contada dos veces; los reportes no permiten saber cuánta (T164).
- **Fallecidos que cuenta el COEN y no la evaluación oficial** (T165). En 10 emergencias de 2025 y 2026 el reporte del COEN cuenta 20
  fallecidos y la EDAN del SINPAD, ninguno (6 en Anco, 4 en Cachachi). Manda la EDAN, como en las demás cifras, así que no están
  en los totales; el enlace al reporte sí está en la fila.
- **Prensa.** Hay más notas de las ciudades con medios en línea y de los últimos años (los archivos en línea de la
  mayoría de medios regionales empiezan después de 2010). Una nota que el ubicador no pudo ubicar o que no pasó los
  filtros no entra. Los filtros tampoco son perfectos: en muestras de 40 filas propias de prensa revisadas a mano,
  entre 4 y 6 no eran un evento nuevo (ayuda que llega semanas después, un pedido de los vecinos, un aniego por
  redes de desagüe, un tipo de peligro mal puesto). La prensa corrobora; no entra a la frecuencia ni a la
  prevención.
- **Archivos antes de 1970.** La cronología de Trujillo y el estudio de Eguiguren registran años con lluvias o
  inundaciones, no cada evento, y se ubican en la ciudad o el valle que nombran. Los periódicos antiguos son sobre
  todo de EE. UU.: cuentan lo que llegaba por cable (Lima, Callao, la costa norte, los ferrocarriles), no lo de cada
  distrito. La base de GLOF registra los aluviones que alguien estudió; hay más
  en la Cordillera Blanca porque ahí se estudiaron más.
- **Descargas a medias.** En el catálogo de diciembre de 2026 faltan terminar los PDF del COEN y un medio
  (IDL-Reporteros): se descargan despacio (5 s o más entre pedidos), en GitHub Actions
  ([Cosecha en GitHub Actions](#cosecha-en-github-actions)). `fuentes.json` marca esas fuentes con `parcial` y la
  pestaña lo avisa; las cifras de prevención y de corroboración van a cambiar. Mientras un reporte del COEN no se descarga, su
  fila no tiene cifras y dice `ImpactoReportado` = «no», aunque el reporte las traiga: son 3 509 filas propias del COEN, casi
  todas de 2019 a 2024.
- **Frecuencia no es pronóstico.** Suponer que el pasado se repite ignora el cambio climático y el crecimiento de la
  exposición (más gente en riberas y quebradas), que empujan el riesgo hacia arriba.

## Reproducir y actualizar

```bash
cd python
pip install -r requirements-dev.txt
python -m tools.build_historico                    # descarga lo que falte en ~/.cache/enso-historico y reconstruye
python -m tools.build_historico --sin-red          # solo con la caché
python -m tools.build_historico --aceptar-cambios  # tras revisar que una fuente cambió
python -m tools.build_historico --sin-red --parcial --cache ~/.cache/enso-historico --cache OTRA/CACHE
                                                   # con lo bajado hasta ahora de las descargas largas
python -m tools.build_historico --desde-catalogo   # rehace indicadores, validación y archivos desde eventos.zip
python -m tools.build_historico --indices-al-dia CARPETA
                                                   # con el ICEN y el ONI descargados al día en CARPETA
python -m tools.build_historico_mapa               # polígonos de provincias y distritos (solo si cambian los límites)
python -m tools.build_aguas --keep CARPETA         # las páginas de la Carta Nacional (una vez)
python -m tools.build_capas_mapa --aguas CARPETA --manzanas OTRA
                                                   # ríos nombrados y manzanas del CENEPRED de las vistas de detalle
python -m tools.build_poblacion --cache CARPETA    # población del INEI por distrito y año (solo si el INEI publica más)
node --test tests/js/historico.test.mjs tests/js/historico-detalle.test.mjs
                                                   # paridad Python/navegador
pytest -q tests/test_historico.py tests/test_historico_conciliacion.py tests/test_capas_mapa.py
```

- `tools.build_capas_mapa` se corre a mano cuando el catálogo nombra ríos nuevos (un río nuevo se dibuja al volver a
  correrlo) o cuando el CENEPRED actualiza su escenario. Del SIGRID pide solo seis campos de las capas de manzanas
  (`objectid, ubigeo, nomccpp, nriesgo, pob_total, viv_part_p`), nunca las capas con datos de personas, con 5 s entre
  pedidos y leyendo antes su robots.txt (que prohíbe `/arcgis/`; ver la regla de las instituciones públicas abajo).

- `--desde-catalogo` no descarga ni vuelve a leer las fuentes: parte del catálogo publicado (`eventos.zip`, que se lee
  de vuelta sin pérdida), vuelve a leer los registros curados y, de la caché, las fechas del SINPAD 2016-2018 si
  están, y aplica las [reglas de calidad](#reglas-de-calidad) antes de calcular los indicadores, la validación y los
  archivos del sitio. Sirve cuando cambia el método y no las fuentes. La comparación de prevención con el azar
  necesita la evidencia de la caché y solo se calcula si está; `generado` de `fuentes.json` no cambia.
- `--indices-al-dia CARPETA` descarga el ICEN (IGP) y el ONI (NOAA CPC) vigentes en CARPETA; si una descarga falla o
  trae menos meses que la copia de las pruebas, usa esa copia. `resumen.json` (`indicesENSO`) dice qué archivo se usó,
  su SHA-256 y su último mes. La cosecha de GitHub Actions lo usa.
- Como el resto del observatorio, el script lee el robots.txt de cada servidor antes de pedir nada (RFC 9309, con
  `enso.reach.Robots`) y respeta su `Crawl-delay`; si el robots.txt no responde, no pide nada a ese servidor.
- El IDMC se pide a su propia API (su robots.txt la permite; el de HDX no deja que un programa baje sus CSV). La API
  pide una clave gratuita (`client_id`) que se solicita una vez por correo a ch.datainfo@idmc.ch, con el uso que se le
  dará, y se guarda en la variable de entorno `IDMC_CLIENT_ID` (en GitHub Actions, el secreto del mismo nombre),
  nunca en el repositorio. El script guarda las filas del Perú como CSV con columnas y filas ordenadas. Sin la clave
  usa la semilla del repositorio (`data/historico/semillas/`, campo `semilla` de `fuentes.json`): la exportación del
  IDMC en HDX del 26-10-2026, con las mismas columnas, comprimida. `fuentes.json` dice cuál se usó (`copia`: `API` o
  `semilla`). Los datos del IDMC son CC BY-NC-SA 3.0 IGO: uso no comercial, con atribución y la misma licencia en lo
  derivado, también la semilla.
- Instituciones públicas peruanas (dominios `.gob.pe` y `.mil.pe`): su información es pública por la Ley N° 27806
  y, por decisión del proyecto del 26-10-2026, un `Disallow` de su robots.txt (o un robots.txt que no responde) no
  impide pedirla. El script igual lee su robots.txt, respeta su `Crawl-delay` con un mínimo de 5 s entre pedidos y se
  detiene ante una verificación antirobots, que nunca se evade. Así se consultan las capas de puntos críticos de la
  ANA y de establecimientos de salud del SIGRID (`sigrid.cenepred.gob.pe`, cuyo robots.txt prohíbe `/arcgis/`). El
  resto de servidores (HDX, por ejemplo) se respetan como siempre.
- El SINPAD desde 2019 se pide a la consulta pública que usa el portal del INDECI
  (`prod4.indeci.gob.pe/portal-sinpad/api/v1/public/emergencias`, sin robots.txt), mes por mes desde el 01-01-2019
  (la fecha más antigua que ofrece el portal) y en páginas de 100, lo más que ofrece el portal: unas 1 400 páginas con
  5 s entre pedidos, unas dos horas y media. Cada mes terminado queda en la caché y una descarga cortada sigue donde
  quedó, con la misma fecha de corte. Si a un mes le faltan filas respecto del total que anuncia la consulta, se pide
  de nuevo una vez y luego se detiene. El enlace de cada ficha es esa misma consulta filtrada por el código SINPAD
  (los reportes en PDF del portal llevan una clave en la dirección y no se enlazan).
- Cada fuente tiene su SHA-256 en `fuentes.json`. Si cambia, el script se detiene: hay que revisar el cambio y
  repetir con `--aceptar-cambios`, que actualiza el manifiesto. Así un cambio silencioso de una fuente no altera el
  catálogo publicado. De un ZIP se anota también la huella de los archivos que trae (`sha256_contenido`): el de
  DesInventar se vuelve a armar con la fecha del día (visto el 31-12-2026), y si trae los mismos datos la construcción sigue.
- Las capas de ArcGIS se descargan por bloques de 1 000 elementos (por rango de OBJECTID) y se guardan como JSON
  canónico (claves ordenadas), para que el SHA-256 solo cambie si cambian los datos.
- El servidor del INGEMMET no envía su certificado intermedio; `enso/data/ca-intermedios.pem` lo agrega (Sectigo
  Public Server Authentication CA OV R36) y la verificación TLS sigue completa.
- Las descargas largas (PDF del COEN, El Peruano, repositorios, archivos de prensa, también la búsqueda en cada medio
  con WordPress, término por término) se pueden cortar en cualquier momento y seguir: cada una guarda lo bajado en
  `<archivo>-partes/` dentro de la caché. Cada parte y el archivo final se escriben de una vez (un temporal y
  `os.replace`), y las partes se borran solo después de escribir el archivo final: un corte no deja nada a medias.
  Con `--parcial`, el script arma lo que haya en un `<archivo>.parcial.json`, marca la fuente como `parcial` en
  `fuentes.json` y salta (como `pendiente`) las que aún no tienen nada. `--cache` se puede repetir para buscar en
  varias cachés.
- Los servidores que solo responden desde el Perú (Biblioteca Nacional, BVPAD del INDECI, SPIJ, Contraloría, TV Perú,
  Radio Nacional, repositorios de tesis y otros) están en el registro de fuentes para que el recolector del proyecto
  en el Perú los mida; con lo medido se decide a cuáles escribirles una descarga.
- Prensa: se piden solo las secciones y búsquedas que permite el robots.txt de cada medio (los medios no son
  instituciones públicas y su robots.txt se respeta), a un ritmo de un pedido cada pocos segundos.
- Para agregar una fuente de eventos: un lector en `enso/historico/fuentes.py` que devuelva filas con
  `registro.make`, una entrada en `READERS` o `CONTEXT` de `tools/build_historico.py` y otra en `fuentes.json`. Para
  una fuente que corrobora (COEN, prensa, GLOF), un lector de candidatos en `enso/historico/cosecha.py` y una entrada
  en `CANDIDATES` y `LINK_ORDER`; para una de prevención, en `EVIDENCE`.

## Cosecha en GitHub Actions

Las descargas largas no caben en una corrida de GitHub Actions (6 h como máximo) ni en un contenedor que se reinicia:
los PDF del COEN son unos 20 000 pedidos a 5 s, más de un día. `.github/workflows/memoria-cosecha.yml` corre cada 6
horas `python -m tools.cosecha_historico`, que:

1. Restaura la caché de la corrida anterior (`actions/cache`, clave `memoria-cosecha-…`) en `~/.cache/enso-historico`.
2. Baja lo que falte de cada fuente de `fuentes.json` con `build_historico.fetch`, cada una en un proceso propio, hasta
   un plazo de 300 minutos. Las fuentes de un mismo servidor van una tras otra (la pausa entre pedidos es de cada
   fuente: en paralelo se sumarían); los servidores van en paralelo, primero los de las descargas largas. Al vencer el
   plazo corta los procesos: lo bajado queda en las partes.
3. Anota en `cosecha-estado.json` (en la caché) cuándo empezó la cosecha y, de cada fuente, los intentos, los fallos
   seguidos, el último error y el avance (páginas del listado del COEN, PDF leídos, meses de El Peruano, días de RPP,
   fichas del INGEMMET, términos de cada medio, consultas y fragmentos de Chronicling America). El resumen de la corrida queda en la página de la corrida en
   Actions. Una fuente que falla en tres corridas seguidas (no por el plazo) deja de esperarse: el catálogo se
   construye sin ella y el PR lo dice; se sigue intentando en las corridas siguientes. Las fuentes de eventos y las
   capas de contexto no dejan de esperarse nunca, porque sin ellas el catálogo no se construye. Un medio con
   WordPress cuya API responde con error, o sin ninguna nota en ningún término, cuenta como fallo y no como descarga
   completa (cinco medios no responden a los servidores de Actions y se daban por completos con 0 notas, con lo que
   el catálogo perdía en silencio sus registros). Si la caché ya tiene un medio guardado sin notas, se borra y se vuelve
   a pedir, aunque el PR ya esté anotado: el PR siguiente dice cuáles fallaron.
4. Guarda la caché (siempre, aunque algo falle) y borra las anteriores de la misma rama.
5. Cuando no falta nada, construye el catálogo sin red (`build_historico --sin-red --parcial --aceptar-cambios
   --indices-al-dia`, con el ICEN y el ONI del día), lo
   sube a la rama `bot/memoria-desastres/<inicio>` y abre un PR con lo que cambió en cada fuente y en el total. Un PR
   abierto por Actions no lanza flujos, así que lanza `ci.yml` en esa rama. Si el repositorio no deja que Actions
   abra PR, abre un issue con el enlace para abrirlo. Con el PR anotado (`cosecha-pr.json`), las corridas siguientes
   no bajan nada: solo mantienen viva la caché, que Actions borra tras 7 días sin uso.

A mano (Actions → memoria-cosecha → Run workflow): `solo` (ids de fuentes), `minutos`, `reconstruir` (construye y abre
o actualiza el PR con lo bajado hasta ahora, con lo que falta como «a medias») y `renovar` (vacía la caché y empieza
una cosecha nueva). En una rama `claude/**`, al cambiar la herramienta o el flujo con «[medir]» en el mensaje del commit, corre 12 minutos sin PR: muestra qué
servidores responden desde Actions. Los que solo responden desde el Perú fallan ahí y quedan para el recolector del
Perú.

La caché guarda titulares y extractos de prensa de hasta 500 caracteres (el catálogo publica 200) y el texto de los
reportes del COEN y de los decretos. Solo la leen los flujos de este repositorio; no se publica.

## Registros curados y revisiones

**Registros curados** (`data/historico/curado/*.yaml`): para eventos o cifras que no están en las bases, sacados de
informes oficiales, artículos científicos o prensa. Cada registro necesita `Id`, `Date` (AAAA-MM-DD, AAAA-MM o AAAA),
`DangerType` (del vocabulario), el lugar (`Ubigeo` o `Departamento`/`Provincia`/`Distrito`), `Fuente` (https) y
`FuenteCita`; puede llevar `Descripción`, `Ubicacion`, `DuraciónEvento`, `TipoEvento`, `Latitud`/`Longitud`, las
columnas de impacto y `Confianza`. Lo que va en `comun` se aplica a todos los registros del archivo.
`trujillo-1550-1900.yaml` trae la cronología de García-Herrera et al. (2008): un registro por año y lugar, con
confianza media si los autores la evalúan como segura (2) y baja si como posible (1). `eguiguren-piura-1728-1891.yaml`
trae los años de lluvias extraordinarias o grandes crecientes en Piura y Paita del estudio de Eguiguren (1894), con su
cuadro de lluvias de 1791 a 1890, salvo los que la cronología de Trujillo ya tiene para Piura. Un lugar que no
se resuelve o un tipo fuera del vocabulario detienen la construcción.

**Revisiones** (`data/historico/revisiones.yaml`): exclusiones y cifras dudosas, cada una con su motivo y su fuente.
`excluir` quita registros (por `id`, o por `fecha` y `departamento`); `sin-impactos` los deja pero no suma sus cifras y
baja su confianza. Una revisión que no coincide con ningún registro detiene la construcción, para que no queden reglas
muertas.
