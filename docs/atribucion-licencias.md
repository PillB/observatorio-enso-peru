# Atribución y licencias

## Datos

| Institución | Productos usados | Condición |
|---|---|---|
| NOAA / CPC (EE. UU.) | ENSO Diagnostic Discussion, RONI, ONI, TSM por región (OISST v2.1 y ERSSTv6), SOI, presiones de Tahití y Darwin, vientos a 850 hPa, contenido de calor (GODAS) | Dominio público; se cita «NOAA / CPC» con la URL del producto |
| ENFEN (Perú) | Comunicados oficiales | Se cita «Comisión Multisectorial ENFEN» con el enlace al comunicado |
| IGP (Perú) | ICEN | Se cita «ENFEN / IGP» con `met.igp.gob.pe/datos/ICEN.txt` |
| Bureau of Meteorology (Australia) | SOI archivado, solo para validar | No se republica |
| Natural Earth | Línea de costa del mapa | Dominio público |
| INDECI, GEOSINPAD (límites administrativos) | Límites de distritos, provincias y departamentos para ubicar coordenadas (`python/enso/data/limites-ign.json.gz`, simplificados), dibujar el mapa de alertas (`public/assets/peru-map.json`), el de la memoria de desastres (`public/assets/historico/mapa.json`) y el del dengue por distrito (`public/assets/distritos/`), y dar un punto interior a los distritos sin capital en el nomenclátor | Información pública del Estado peruano (Ley N° 27806); se cita «INDECI (GEOSINPAD)» |
| ECMWF, datos abiertos (`data.ecmwf.int`) | Probabilidad de lluvia de 24 horas del modelo IFS, recortada al Perú (`python/enso/tablero/pro_ecmwf.py`, rama `data-ecmwf`) | CC BY 4.0: se cita «ECMWF» y se dice que se recortó y redondeó |
| ECMWF, datos abiertos (copias oficiales en Google Cloud y Amazon) | Lluvia, energía convectiva y agua en la columna del modelo IFS, recortadas al Perú, para la proyección de tormentas (`python/enso/tormentas/ecmwf.py`) | CC BY 4.0: se cita «ECMWF» y se dice que se recortó |
| NOAA (EE. UU.), GOES-19 y GFS | Lluvia estimada por satélite cada 10 minutos (Amazon) y modelo del tiempo (copias oficiales en Amazon y Google Cloud), para la proyección de tormentas (`python/enso/tormentas/goes.py` y `gfs.py`) | Dominio público; se cita «NOAA» |
| OpenStreetMap | Nombres, tipos y coordenadas de lugares para el buscador del mapa de tormentas (`public/assets/tablero/lugares/`, los arma `python/tools/lugares_osm.py`) | ODbL 1.0: «© colaboradores de OpenStreetMap» junto al buscador; las listas son una base derivada y quedan bajo la misma licencia |
| OpenStreetMap | Las calles y las líneas de los desvíos del mapa de «Cómo amaneció» (`public/assets/capas/desvios/`, las arma `python/tools/build_trazos_desvios.py`) | ODbL 1.0: «© colaboradores de OpenStreetMap» debajo de cada plano; los planos son una base derivada y siguen con esa licencia |
| SENAMHI, modelos SONICS y SILVIA (GeoServer IDESEP) | Nivel previsto de crecidas y de movimientos en masa por departamento (`python/enso/tablero/pro_senamhi.py`) | Información pública (Ley N° 27806); se rotulan «modelo», no «aviso» |
| INEI (Compendio Estadístico Perú 2023, cuadro 6.2) y MTC (red vial nacional, junio de 2026) | Total de hospitales, centros y puestos de salud y de km de vía nacional por departamento (`python/enso/tablero/datos/pro_padrones.json`) | Información pública (Ley N° 27806); se cita la institución y el año |
| INEI, compilado por J. M. Castagnetto (`ubigeo-peru-aumentado`) | Códigos UBIGEO, nombres y capitales (`python/enso/data/ubigeo.json`) | MIT; DOI 10.5281/zenodo.4589185 |
| INEI (Censos Nacionales 2017), IGN y SDOT-PCM, vía el geoportal de la IDEP (PCM) | Centros poblados con su punto, categoría y código, para ubicar un aviso o un registro dentro de su distrito (`python/enso/data/lugares.json.gz`) | Información pública del Estado peruano (Ley N° 27806); se cita la institución y la capa de la IDEP |
| ANA, vía el geoportal de la IDEP (PCM) | Unidades hidrográficas (metodología Pfafstetter, R.M. N° 033-2008-AG) para la cuenca de cada punto y la capa de cuencas de los dos mapas (`python/enso/data/cuencas.json.gz`, `public/assets/cuencas-mapa.json`) | Información pública (Ley N° 27806); se cita «ANA» |
| IGN, Carta Nacional 1:100 000, vía el geoportal de la IDEP (PCM) | Ríos, quebradas, lagunas, nevados, volcanes y abras con nombre (capas «Río Lineal», «Lago y Laguna» y «Toponimia» de `PERU_100K`), para ubicar un aviso o un registro que nombra uno de ellos dentro de su distrito y dar su cuenca (`python/enso/data/aguas.json.gz`); y el trazo de los 481 ríos, quebradas y lagunas que nombran los registros, en la vista de detalle del mapa de la memoria (`public/assets/capas/rios-mapa.json`) | Información pública del Estado peruano (Ley N° 27806); se cita «IGN, Carta Nacional 1:100 000» y la capa de la IDEP |
| IGN, Carta Nacional 1:100 000 y cartografía 1:500 000, vía el geoportal de la IDEP (PCM) | Los ríos y quebradas del mapa del Tablero (`public/assets/capas/rios/`) | Información pública del Estado peruano (Ley N° 27806); se cita la institución |
| CENEPRED, SIGRID (escenario de riesgo por lluvias con pronóstico trimestral, por movimientos en masa y por inundaciones, a nivel distrital; página pública de escenarios, descarga `storage/escenario_trimestral/<número>_tabla.zip`) | De cada distrito, el nivel de riesgo por cada peligro y las personas, viviendas, establecimientos de salud, instituciones educativas y km de vías en las áreas de mayor susceptibilidad, tal como los publica, en «Mi zona» (`data/escenario-distritos.json`, que la actualización diaria lee del escenario vigente, con la copia del ZIP en el archivo del sitio; y la copia incluida en `public/assets/capas/escenario-distritos.json`). Solo agregados por distrito | Información pública (Ley N° 27806); se cita «CENEPRED (SIGRID)» con el periodo y el mes de elaboración del escenario y enlaces a la página, al documento y a la tabla original. El robots.txt del SIGRID prohíbe `/sigridv3/storage/`: por decisión del proyecto para instituciones públicas peruanas se pide igual, dos pedidos por corrida diaria (y la lista y tres ZIP por noche desde n8n y desde el Perú) con al menos 5 s entre ellos (ver `docs/mi-zona.md`). No se usan los servicios `/arcgis/`, que piden un token |
| CENEPRED, SIGRID (escenario de riesgo ante El Niño 2026-2027, servicio `sectores/COEN_FEN_2027`, capas 57, 58 y 61), con población y viviendas del censo 2017 (INEI) por manzana | Manzanas de Piura, Tumbes y Lambayeque con su nivel de riesgo: el punto central, el distrito, el centro poblado, el nivel y la población y las viviendas de la manzana, en la vista «Daños y pobreza» del mapa de la memoria (`public/assets/capas/manzanas-riesgo.json`). Solo esos campos agregados por manzana: ninguna capa con datos de personas | Información pública (Ley N° 27806); se cita «CENEPRED (SIGRID)» con el enlace al servicio. El robots.txt del SIGRID prohíbe `/arcgis/`: por decisión del proyecto para instituciones públicas peruanas se consulta igual, con 5 s entre pedidos (ver `docs/memoria-desastres.md`) |
| SENAMHI, GeoServer IDESEP (`idesep.senamhi.gob.pe/geoserver`) | Nivel y zonas por día de los avisos meteorológicos (capa `g_aviso:view_aviso`), polígonos de los avisos de precipitación de 24 horas y del peligro de incendios forestales (FWI), quebradas por distrito y estaciones hidrológicas, dibujados en el mapa de alertas, en Mi zona y en el boletín por correo | Información pública (Ley N° 27806); cada aviso enlaza su consulta a la capa |
| SENAMHI, GeoServer IDESEP, capas `monitoreo_meteorologico:prec_*` | Lluvia diaria medida y su suma de 7 días, por estación (`python/enso/estaciones/`, rama `data-estaciones`) | Información pública (Ley N° 27806); se cita «SENAMHI» y se dice que el control es de este observatorio |
| NOAA / CPC, CMORPH2 | Lluvia estimada por satélite, sumada por día y recortada al Perú (rama `data-estaciones`) | Dominio público; se cita «NOAA / CPC, CMORPH2» |
| IDEAM (Colombia), [datos abiertos `s54a-sgyg`](https://www.datos.gov.co/d/s54a-sgyg) | Lluvia de 668 pluviómetros para ajustar y probar el control; una muestra de 94 en las pruebas | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.es): se cita «IDEAM, datos.gov.co» y se dice que se sumó por día. La muestra (`python/tests/fixtures/estaciones/ideam-valle-del-cauca.npz`), a la que se unió la lluvia de CMORPH2, queda con la misma licencia |
| CAMELS-PE v1.0.1 ([10.5281/zenodo.21195425](https://doi.org/10.5281/zenodo.21195425)): Llauca, H., Montesinos-Caceres, C., Gutierrez-Reynaga, M. y Lavado-Casimiro, W., 2026 | Caudal diario observado, 1981 a 2025, para comparar el umbral rojo con los desbordes (`data/rios/historial.json`); una muestra en las pruebas | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/deed.es): se citan los autores, la versión y el DOI, y se dice que se pasó la lámina a caudal y se contaron las crecidas. Va en `fuentes` de los dos documentos |
| INEI, Encuesta Nacional de Hogares (Enaho) 2025, módulos 601 y Sumaria | Kilos por persona al año de los alimentos que come la mitad de los hogares o más, por departamento (`public/assets/tablero/alimentos/precios.json`, [detalle](tablero/alimentos.md)). Los datos de los hogares no se copian | Información pública (Ley N° 27806); se cita «INEI, Enaho 2025» y se dice que el cálculo es propio |
| MIDAGRI: tableros del SIEA (abastecimiento y precios, valor de la producción) y SISAP Ciudades | Foto del 30 de diciembre de 2026: precio al consumidor por ciudad y departamento, ingreso a los mercados mayoristas de Lima y producción agrícola, ya agregados (`public/assets/tablero/alimentos/precios.json`, [detalle](tablero/alimentos.md)) | Información pública (Ley N° 27806); cada cifra lleva su fuente, su enlace y su fecha en la página |
| MIDAGRI, SIEA: precios al consumidor y al por mayor e ingreso a Lima, por día | Los cuatro periodos de «Alimentos» (`public/assets/tablero/alimentos/periodos.json`, [detalle](tablero/alimentos-periodos.md)); las filas de papa y limón en las pruebas | Información pública (Ley N° 27806); se dice que los promedios y cambios son cálculo propio |
| NASA POWER (MERRA-2) y NASA GPM IMERG; temperatura de los aeropuertos del Perú, del archivo de la Universidad Estatal de Iowa (IEM); PISCOt, del SENAMHI ([ficha](https://doi.org/10.6084/m9.figshare.35281606.v1)) | El calor y la lluvia de las zonas de siembra de «Ruta de los alimentos» (`python/enso/cadenas/`, [detalle](tablero/cadenas/cultivos.md)) | Uso libre, citando la fuente; la página dice «estimado» y los nombra |
| OpenStreetMap | La ruta más rápida y la segunda desde cada provincia hasta el mercado mayorista (`python/enso/data/cadenas/rutas-a-lima.*`, las arma `python/tools/cadenas_rutas.py`) | ODbL 1.0: «© colaboradores de OpenStreetMap» donde se dan los kilómetros y los caminos; las rutas son una base derivada y quedan bajo la misma licencia |
| BCRP e INEI (precios, sueldo mínimo, línea de pobreza extrema 2025), MIDAGRI (siembras, alerta agropecuaria) y SENAMHI (riesgo agroclimático) | Los indicadores generales de «Alimentos» (`public/assets/tablero/alimentos/generales.json`, [detalle](tablero/alimentos-periodos.md)); la capa de palta en las pruebas | Información pública (Ley N° 27806); cada cifra enlaza su fuente y dice cuándo es una estimación del equipo |
| OSINERGMIN (registro de precios de 2026 y boletín semanal), PETROPERÚ (precios en planta), MINEM (existencias, ventas y promedio semanal) y BCRP (petróleo WTI) | Foto del 31 de diciembre de 2026 de «Combustibles»: medianas y conteos por departamento y provincia, sin nombrar ningún establecimiento (`public/assets/tablero/combustibles/visor.json`, [detalle](tablero/combustibles-visor.md)) | Información pública (Ley N° 27806) |
| OpenStreetMap | Distancia aproximada de cada estación de río al lugar que se inundó (`data/rios/casos.json`) | ODbL 1.0: se cita «© colaboradores de OpenStreetMap» |
| SENAMHI, lista de avisos meteorológicos (servicio de su aplicación, copiado desde el Perú) | Número, título, fechas y nivel de cada aviso; se publican desde ahí todos los que no terminaron | Información pública (Ley N° 27806); cada aviso enlaza su página en el SENAMHI y la copia usada |
| SENAMHI, canal de Telegram (`t.me/s/Senamhi_Peru`, la vista pública) | Texto y fecha de sus mensajes: los avisos, lo que ocurre «en este momento» y las notas de prensa | Información pública (Ley N° 27806); se dice «del SENAMHI en Telegram» y cada mensaje enlaza el original. No se copian fotos ni videos. A la vista pública también se le aplican los [términos de Telegram](https://telegram.org/tos) |
| SENAMHI, vía GEOSINPAD (INDECI) | Copia de respaldo de las mismas capas, FWI incluido, cuando el GeoServer del SENAMHI no responde | Información pública (Ley N° 27806); cada aviso enlaza su consulta a la capa |
| SENAMHI, imágenes de los radares de Piura, Ica y Lima (bajadas desde una computadora en el Perú) | La lluvia de la última imagen de Piura y de Lima en celdas de 2 km (500 m en Lima) y 7 niveles, y el pronóstico propio a 2 horas que sale de ella (`python/enso/radar/`). La imagen no se publica | [Términos del SENAMHI](https://www.senamhi.gob.pe/?p=terminos-condiciones), leídos el 28 de diciembre de 2026: piden una leyenda, que va tal cual en la página, y que una versión cambiada no se presente como oficial; dice «experimental, no oficial» |
| Copernicus DEM GLO-90 (ESA) | Qué parte del alcance de cada radar tapan los cerros (`python/enso/radar/tapado.json`, calculado con `python/tools/radar_tapado.py`; el relieve no se publica) | [Licencia libre para GLO-90](https://dataspace.copernicus.eu/sites/default/files/media/files/2025-06/copernicus_contributing_mission_data_access_v2_cop_dem_licenses.pdf): «produced using Copernicus WorldDEM-90 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved». Las organizaciones del programa Copernicus no responden por el uso que se le dé |
| MINSA, CDC Perú | Salas situacionales de dengue, diaria y semanal: casos, muertes, población y serie semanal por departamento (tablero) | Información pública (Ley N° 27806); se cita con su fecha de corte |
| MINSA, CDC Perú | Sala situacional diaria y Observatorio de Clima y Salud: casos de dengue por distrito probable de infección y semana (`python/enso/tablero/datos/den_base.json`, `den_modelo.json`, rama `data-dengue`) | Información pública (Ley N° 27806); se cita con su fecha de corte. De 1 a 4 casos no se da el número. El pronóstico es propio y no se presenta como del CDC |
| Copernicus Climate Change Service, ECMWF: ERA5-Land, tomada del Observatorio de Clima y Salud del CDC Perú | Temperatura habitual de cada distrito, resumida en una curva anual (`python/enso/tablero/datos/den_base.json`) | CC BY 4.0; se cita la fuente y se dice que está modificada. Ni la Comisión Europea ni el ECMWF responden por el uso que se le da |
| Copernicus, Servicio de Gestión de Emergencias: Global Flood Monitoring (GFM), del radar de Sentinel-1 | Hectáreas inundadas por distrito en Piura (tablero, `python/enso/tablero/ext_inundado.py`) | Uso libre con cita. El dato es propio, calculado con sus imágenes: «Contiene información modificada del Servicio de Gestión de Emergencias de Copernicus, 2026». Ni la Comisión Europea ni el servicio responden por el uso que se le da, y no es un aviso de inundación |
| INEI, Censos Nacionales 2025 (consulta REDATAM) | Población, viviendas y servicio de agua por distrito (`python/enso/tablero/datos/den_base.json`) | Información pública (Ley N° 27806); se cita «INEI, Censos Nacionales 2025» y se dice que los porcentajes son un cálculo propio |
| MINSA, CDC Perú | Boletines semanales de diarreas (por departamento) y de infecciones respiratorias en menores de 5 años (tablero) | Información pública (Ley N° 27806); se citan con su semana |
| Minsa, SINADEF | Muertes por toda causa, por mes y departamento (tablero): totales contados por el observatorio sobre el archivo de datos abiertos, que no se vuelve a publicar | Contiene información del SINADEF (Minsa), disponible con la licencia [Open Data Commons Attribution, ODC-BY 1.0](https://opendatacommons.org/licenses/by/1-0/), la que declara su copia en Zenodo |
| MIDAGRI | Boletín diario del Gran Mercado Mayorista de Lima: ingreso de alimentos y de papa (tablero) | Información pública (Ley N° 27806); los datos son de EMMSA, y se dice |
| Defensoría del Pueblo | Reporte mensual de conflictos sociales: total y activos por departamento (tablero) | Información pública (Ley N° 27806); se cita con el número de reporte |
| Defensoría del Pueblo | Notas diarias de sus intervenciones: título y enlace de las que informan una protesta (tablero) | Información pública (Ley N° 27806) |
| MINEM | Normas que declaran o terminan una emergencia de suministro de combustible o gas (tablero) | Información pública (Ley N° 27806) |
| OSINERGMIN, [últimos precios registrados](https://www.osinergmin.gob.pe/empresas/hidrocarburos/scop/documentos-scop) | Mediana y percentiles por provincia del precio de los combustibles, sin nombrar ningún grifo (tablero, rama `data-combustibles`) | Información pública (Ley N° 27806) |
| Contraloría General de la República | Notas de sus visitas a establecimientos de salud: medicinas que faltan (tablero) | Información pública (Ley N° 27806) |
| INEI | Informe mensual de precios: alza anual en 26 ciudades (tablero) | Información pública (Ley N° 27806) |
| MTC | Reporte diario del centro de emergencias: tramos de vía nacional interrumpidos y restringidos (tablero) | Información pública (Ley N° 27806); no se copian los nombres ni los teléfonos que trae |
| MTC, notas de prensa | Título y resumen de las que nombran una vía cerrada, sin cambios (tablero) | Información pública (Ley N° 27806); cada una con su fecha y su enlace (cita, D. Leg. 822, art. 44). gob.pe no publica una condición que lo impida |
| SUNASS | Registro de interrupciones: cortes de agua en curso por departamento (tablero) | Información pública (Ley N° 27806) |
| Global Volcanism Program, Smithsonian Institution | Coordenadas de la cumbre de 14 volcanes del sur del Perú (`python/enso/hazardparse.py`, `VOLCANO_POINTS`) | Se cita «Global Volcanism Program, Volcanoes of the World (Smithsonian Institution)» con el enlace a la ficha de cada volcán |
| Sunass, ANA, MTC, CDC-MINSA, GERESA Lambayeque, DIRESA Tumbes y Piura, Defensoría del Pueblo, INEI, MIDAGRI, PCM, CENEPRED e INDECI | Foto del 24 de diciembre de 2026 para el tablero (`data/tablero/fen-2026-12-24/`, [detalle](tablero/datos-fen-2026-12.md)): cortes de agua, ríos, vías, dengue, conflictos, precios y cultivos | Información pública (Ley N° 27806); cada tabla cita su institución y su enlace. Los hechos tomados de prensa van resumidos con palabras propias y enlazan la nota (cita, D. Leg. 822, art. 44) |

Dónde aparece la atribución:

- En cada tarjeta y gráfico del sitio (fuente, periodo y fecha de
  descarga).
- En `sources.json` y `sources/*.json`: URL usada, canal, fecha de
  descarga y SHA-256 de la respuesta original.
- En cada CSV, en las columnas `fuente` y `publicacion`.
- En las respuestas del asistente, que citan la serie y la publicación
  de cada dato.

## Memoria de desastres

El catálogo histórico (`public/assets/historico/`, [memoria-desastres](memoria-desastres.md)) junta 66 fuentes; la
licencia de cada una está en `data/historico/fuentes.json` y cada fila del catálogo la repite en la columna `Licencia`,
con su enlace en `Fuente` y la cita legible en `FuenteCita`.

| Institución o fuente | Productos usados | Condición |
|---|---|---|
| DesInventar Sendai (UNDRR / Corporación OSSO) | Base de pérdidas del Perú, 1970-2015 | Uso libre con atribución |
| INDECI | SINPAD (portal público desde 2019 y la copia 2015-2018 subida por terceros a ArcGIS Online, no oficial), la capa de emergencias del GEOSINPAD (cifras de la evaluación de daños, EDAN, y punto de cada emergencia desde 2016) y reportes del COEN | Información pública (Ley N° 27806); se cita el INDECI con el enlace a cada emergencia o reporte, y «evaluación (EDAN) del SINPAD, capa de emergencias del GEOSINPAD (INDECI)» en cada fila que trae sus cifras |
| IDMC | Desplazamientos por desastres (IDU y eventos) | **CC BY-NC-SA 3.0 IGO**: las filas con `Origen = idmc` no se pueden usar con fines comerciales y lo que se derive de ellas se comparte con la misma licencia |
| El Peruano | Declaratorias de emergencia y sus prórrogas | Normas legales, dominio público (D. Leg. 822, art. 9) |
| INGEMMET | Inventario de peligros geológicos (también `data/historico/ref/inventario-ingemmet.csv`: puntos por distrito y año, calculados por este observatorio), zonas críticas e informes técnicos | «Fuente: INGEMMET, GEOCATMIN». Su [página de licencia](https://geocatminapp.ingemmet.gob.pe/complementos/Descargas/Licencia.html) (leída el 25-12-2026) permite obras derivadas si se cita al INGEMMET como fuente original, y en la sección «Software» prohíbe reproducir sin su autorización expresa. **Pendiente:** que una persona con formación legal, o el INGEMMET, confirme que las tablas publicadas están permitidas |
| IGP, ANA, MINSA (vía CENEPRED) | Informes técnicos, puntos críticos, establecimientos de salud afectados en 2023 | Información pública (Ley N° 27806) |
| INEI | Población por distrito y año: estimaciones 1990-2005 (Boletín Especial N° 16), censo 2017 y proyecciones 2018-2022 (Boletín Especial N° 27), en `data/historico/ref/poblacion-inei.csv`, para conciliar las cifras de personas y viviendas | Información pública (Ley N° 27806); se cita el INEI y cada boletín |
| Banco Mundial (World Development Indicators) | PBI del Perú en dólares (`NY.GDP.MKTP.CD`), como tope de las pérdidas en dólares al conciliarlas | CC BY 4.0; se cita «Banco Mundial, World Development Indicators» |
| UNDRR / Corporación OSSO, *DesInventar Methodological Guide 8.1.9* (2009) | Unidades de cada columna de DesInventar (por ejemplo, las vías en metros), citadas en la conciliación | Se cita la guía con su enlace; no se redistribuye |
| NASA | Global Landslide Catalog | Dominio público; se cita Kirschbaum et al. (2010, 2015) |
| Lützow y Veh (Zenodo) | Glacial Lake Outburst Flood Database v4.2 | CC BY 4.0; doi:10.5281/zenodo.23370149 |
| IFRC GO | Llamamientos y DREF | Datos públicos; se cita a la Federación Internacional de la Cruz Roja |
| 44 medios en línea (RPP, Exitosa, Caretas y medios regionales) | Titular, fecha y extracto de hasta 200 caracteres de cada nota, con su enlace | Cita (D. Leg. 822, art. 44); el texto completo es del medio y no se redistribuye |
| Chronicling America (Biblioteca del Congreso de EE. UU.) | Páginas de periódicos de 1836 a 1963: metadatos y extracto OCR de hasta 200 caracteres con enlace | Dominio público o sin restricciones conocidas |
| Estudios históricos (García-Herrera et al., Eguiguren, PIRCC 2017) | Registros curados, cada uno con su cita | Cada registro cita su fuente; los de antes de 1900 son de dominio público |

## Impactos históricos

Los textos sobre impactos de eventos pasados en el Perú citan sus fuentes
en el propio sitio (por ejemplo, Yglesias-González et al., 2023, PLoS
ONE).

## Código

El código se publica bajo licencia MIT (ver `LICENSE`).

Las letras de los estilos del Tablero (Source Serif 4, Source Sans 3, IBM Plex Sans, Newsreader, Libre Franklin, Archivo y Figtree) van con la SIL Open
Font License 1.1: `public/assets/fuentes/estilos/OFL.txt`.

## Uso aceptable

Se pueden reutilizar los datos y el código con atribución. No se debe
presentar el observatorio como servicio oficial de alerta ni usar las
marcas de las instituciones de modo que sugiera su respaldo. El
observatorio se ofrece tal cual, sin garantías; para decisiones
operativas, consulte las fuentes oficiales.
