# Catálogo de fuentes

El catálogo ejecutable está en `SOURCES` (`python/enso/observatory.py`);
esta tabla lo resume. «Antigüedad máxima» es la edad máxima, en días, del
último periodo observado antes de marcar el dato como vencido.

En el sitio, Metodología muestra **todas** las fuentes (también las de avisos,
noticias, Memoria, cartografía, validación y estudios): las junta
`python/enso/catalogo.py`
([la lista que se muestra en el sitio](#la-lista-que-se-muestra-en-el-sitio)).

| ID | Institución | Producto | Archivo | Antigüedad máxima | Crítica |
|---|---|---|---|---|---|
| `enfen-comunicados` | ENFEN | Comunicados oficiales: listado y PDF del más reciente | `enfen.imarpe.gob.pe` (WordPress JSON y página de comunicados); réplica de la DHN `dhn.mil.pe/portal/comunicados-oficiales-enfen`; repositorio del IMARPE `repositorio.imarpe.gob.pe` (ver abajo) | 30 | — |
| `igp-icen` | ENFEN / IGP | ICEN (el valor oficial de un mes que este archivo aún no trae se toma del informe técnico del ENFEN y se muestra aparte) | `met.igp.gob.pe/datos/ICEN.txt` | 110 | — |
| `cpc-ensodisc` | NOAA / CPC | ENSO Diagnostic Discussion | `ensodisc.shtml` | 40 | Sí |
| `cpc-wksst` | NOAA / CPC | TSM semanal por región Niño (OISST v2.1) | `wksst9120.for` | 16 | Sí |
| `cpc-sstoi` | NOAA / CPC | TSM mensual por región (OISST v2.1) | `sstoi.indices` | 50 | — |
| `psl-ersst6-nino12`, `psl-ersst6-nino34` | NOAA / PSL | TSM mensual Niño 1+2 y 3.4 (ERSSTv6) | `nina1.anom.data`, `nina34.anom.data` | 50 | — |
| `cpc-nino34-detrend`, `cpc-rnino34` | NOAA / CPC | TSM mensual Niño 3.4 de CPC (ERSSTv6), absoluta y relativa: contraste de la serie de PSL y del RONI; no se grafican | `detrend.nino34.ascii.txt`, `Rnino34.ascii.txt` | 50 | — |
| `cpc-roni` | NOAA / CPC | RONI (oficial) | `RONI.ascii.txt` | 80 | Sí |
| `cpc-oni` | NOAA / CPC | ONI (referencia) | `oni.ascii.txt` | 80 | — |
| `cpc-soi` | NOAA / CPC | SOI estandarizado | `soi` | 50 | — |
| `cpc-tahiti`, `cpc-darwin` | NOAA / CPC | Presión a nivel del mar (para el SOI Troup) | `tahiti`, `darwin` | 50 | — |
| `cpc-wpac850`, `cpc-cpac850`, `cpc-epac850` | NOAA / CPC | Vientos alisios a 850 hPa | `wpac850`, `cpac850`, `epac850` | 50 | — |
| `cpc-heat` | NOAA / CPC | Contenido de calor 0–300 m (GODAS) | `heat_content_index.txt` | 50 | — |
| `cpc-godas-d20` | NOAA / CPC | D20 en Niño 1+2, Niño 3.4 y 180°–100°O, calculado de GODAS (ver Metodología §7b) | `godas/monthly/godas.M.AAAAMM.grb` (rango de bytes) | 50 | — |

`cpc-godas-d20` tiene una sola ruta: solo GitHub Actions lo pide, sin copia
de n8n, del recolector del Perú ni del Internet Archive. Si CPC no responde
se mantiene el dato anterior o, si no hay, el último mes del histórico
versionado (`python/enso/data/godas-d20.json`). Lo que se archiva es el D20
calculado por mes (JSON), no los GRIB: sus URL quedan en la lista `grib`.

Una fuente «crítica» sin ningún dato (ni directo, ni de archivo, ni de la
publicación anterior) detiene el despliegue.

## Cómo se obtiene lo más reciente del ENFEN

El ENFEN publica sus comunicados como PDF en un sitio WordPress cuyo
formato ha cambiado varias veces (2018, 2021, 2024). Para no depender de
una sola página:

1. Se lee el listado (WordPress JSON o HTML) y se toma el número más alto.
   La API de WordPress se quedó en el N° 13-2026 durante meses y el 19 de
   noviembre de 2026 llegaba al N° 19 (el portal y la DHN ya mostraban el
   N° 20): va atrasada a ratos, así que su entrada es solo un candidato y se
   contrasta con el listado del portal o de la réplica de la DHN y con el
   del repositorio del IMARPE.
2. Se sondean hasta 6 números siguientes (`PROBE_AHEAD`); dos ausencias
   seguidas cortan (`PROBE_MAX_MISSES`). En enero se sondea también el
   n.º 01 del año nuevo. Cada número se busca primero como PDF en la
   réplica de la DHN y luego por su página de descarga del portal
   (`/download/comunicado-oficial-enfen-n-NN-AAAA/`). Así se detecta un
   comunicado nuevo aunque el listado todavía no lo muestre. Para esas
   páginas se usa la copia existente del Internet Archive, sin pedirle una
   nueva: el ENFEN no le responde.
3. Se descarga el PDF (ver abajo) y se extrae el tipo de alerta, el
   número, la fecha, la fecha del siguiente comunicado y la perspectiva
   por región.
4. Si el listado muestra un número más nuevo que el que se pudo leer, el
   estado se marca vencido y se registra la incidencia.

En octubre de 2026 los servidores del ENFEN no resolvían fuera del Perú (ni
desde GitHub Actions ni desde n8n) y tampoco respondían al Internet Archive
(HTTP 523 al pedir una copia nueva). Desde el 30 de noviembre, como tarde,
responden a Actions, que hoy lee el listado directo; el
[recolector desde el Perú](servidor-peru.md) baja igual cada noche el listado y
los PDF, por si vuelven a cortarse. Por eso el listado se lee también
de la réplica de la Dirección de Hidrografía y Navegación (DHN), miembro
del ENFEN, que responde a Actions y a n8n. La DHN publica cada comunicado
como PDF directo (`/Archivos/oceanografia/enfen/comunicado-oficial/NN-AAAA.pdf`,
formato estable desde 2022), pero desde el 20 de octubre de 2026 responde a
esos PDF con una página de verificación humana a los servidores, también a
n8n y al recolector del Perú. Esa página se registra y se descarta (no es
un PDF): nunca se intenta pasar la verificación.

El repositorio institucional del IMARPE (`repositorio.imarpe.gob.pe`,
DSpace; cliente único en `python/enso/feeds/imarpe_repo.py`) recibe cada
comunicado y cada informe técnico unos 3 días después de publicados: es la
ruta oficial sin verificación. Si GitHub Actions alcanza su API (`/server/api`)
lo mide la sonda de cada lunes, y no es estable: dejó de responder el
22 de octubre de 2026 (el nombre no resolvía) y volvió a responder el 22 de
diciembre; desde el Perú responde. Según esa medición, el registro asigna sus
tres búsquedas a Actions, al recolector del Perú o a los dos. La corrida
diaria lee primero de la copia del Perú lo que ese equipo bajó: las búsquedas
y, desde el kit 2 del recolector, los paquetes y PDF de los documentos que
encuentran. Lo que no esté en la copia se pide desde Actions; si Actions no
alcanza el servidor, falla (`repository-unreachable`) y el PDF llega por las
otras rutas de la lista de abajo. Su listado se suma al del portal y
de la DHN. Que la sonda lo asigne a Actions no deja de lado al Perú: el
recolector baja el repositorio cada noche, lo asigne el registro a quien lo
asigne, y si el servidor vuelve a cortarse entre dos sondas la corrida diaria
lee esa copia en cuanto la petición en vivo falla, sin esperar al lunes
(`tests/test_imarpe_resiliencia.py`).

gob.pe, la plataforma del Estado, es la ruta directa que GitHub Actions sí
alcanza (cliente único en `python/enso/feeds/gobpe_enfen.py`): el SENAMHI,
miembro del ENFEN, publica allí cada comunicado y cada informe técnico el
mismo día, con el PDF en `cdn.www.gob.pe` sin verificación humana. Los del
20-2026 son byte a byte los que el recolector del Perú bajó del portal (mismo
sha256 en `data-archive`). Se lee una sola búsqueda en RSS (publicaciones
del SENAMHI con «enfen», `LISTING_URL`, en el registro como
`gobpe-senamhi-enfen`); robots.txt de gob.pe solo prohíbe `/admin/` y las URL
con `sheet=`, y el del CDN solo `/admin/`. Su listado se suma después del
portal y de la DHN. Si ningún listado responde en vivo y la copia del Perú
tiene más de 36 h, queda `listing-stale`: un comunicado nuevo podría no verse.

El PDF del comunicado se busca en este orden (`_get_communique` en
`python/enso/observatory.py`):

1. Cada URL conocida del PDF (la del listado del portal y el PDF de la
   DHN): primero directo y, si no da un PDF, la copia más reciente que
   tengan el recolector del Perú (rama `data-peru`, hasta 7 días), n8n
   (`data-n8n`, hasta 72 h) o la [consola de documentos](documentos-manuales.md)
   (`data-manual`, hasta 120 días). Una URL que el registro no asigna a
   Actions se lee primero de esas copias.
2. gob.pe: el PDF del ítem con ese número exacto en el listado del SENAMHI,
   si su texto dice ese mismo número.
3. El repositorio del IMARPE (su búsqueda por número y año): de la copia
   del recolector del Perú si la trae; si no, directo.
4. La copia del Internet Archive de esas mismas URL (y una nueva con Save
   Page Now si la existente tiene más de un día y robots.txt lo permite).
5. Cualquier copia en PDF que el Internet Archive tenga de la página de
   descarga del portal.

Solo vale un cuerpo que empiece con `%PDF-` y que sea el comunicado
buscado. Si ninguna ruta lo da, el número nuevo queda registrado como
publicado pero no leído, el estado anterior se muestra vencido en lugar de
vigente y el comunicado queda pendiente en la consola de documentos para
que una persona lo baje en su navegador y lo suba. La tarjeta del estado
muestra el canal del listado y enlaza la copia archivada del PDF leído; el
canal del PDF queda en `data.latest.channel` de
`data/sources/enfen-comunicados.json`. El informe técnico que cita el comunicado (ICEN
temporal y probabilidades) sigue el mismo orden ([informes-texto.md](informes-texto.md)).
El listado también reconoce los comunicados extraordinarios, que el ENFEN
emite durante los eventos con numeración propia.

## Boletín semanal del IMARPE (columna de agua frente a Paita y Chicama)

El IMARPE deposita cada domingo su Boletín Semanal Oceanográfico y
Biológico-Pesquero (BS-OBP) en su repositorio institucional
(`repositorio.imarpe.gob.pe`, API REST de DSpace; cuando no alcanza a
Actions, lo que mide la sonda de cada lunes, se lee de la copia del
recolector del Perú; SIOFEN, en cambio, está detrás de una verificación de
Cloudflare). La corrida diaria busca los boletines nuevos con el cliente
único `enso.feeds.imarpe_repo`, baja hasta dos por corrida y los lee con
`enso.feeds.imarpe_bsobp`; publica `imarpe-bsobp.json` con el último año.

El boletín no trae una serie numérica: el resumen de la primera página
dice, en texto, la anomalía térmica subsuperficial frente a la costa norte
y con qué la midió (puntos fijos a 7 mn de Paita y 15 mn de Chicama,
secciones del monitoreo bio-oceanográfico, perfiladores Argo). Se toma,
por lugar, la anomalía más intensa que la frase le atribuye sin
ambigüedad, con su capa, la plataforma, la cita y la página; los valores
de otros lugares (Punta La Negra, Chimbote) o de un tramo («desde Chicama
a Huarmey») no se atribuyen. La profundidad de la isoterma de 15 °C (la
termoclina costera del IMARPE y el ENFEN) se publica solo cuando el texto
la da para Paita o Chicama. En los 44 boletines de diciembre de 2025 a
octubre de 2026, 12 traen un valor para Paita o Chicama y 1 la isoterma
de 15 °C; las demás semanas no muestrearon allí, lo que no es un error.
No se le aplican los umbrales del D20.

Si un boletín listado no se puede leer, o pasan 12 días sin uno nuevo,
la corrida abre un issue (`bsobp-unreadable`, `bsobp-overdue`) y el
boletín queda en la consola de documentos para subirlo a mano: nadie
tiene que revisar el repositorio cada día.

## Backtesting de formatos

`python/tools/capture_sources.py` (flujo `capture-fixtures`) descarga la
versión actual de cada fuente y versiones históricas del Internet Archive,
y las guarda en `python/tests/fixtures/`. Las pruebas pasan cada lector
por todas esas versiones. El flujo diario además guarda cada respuesta
nueva en la rama `data-archive`, de modo que el corpus crece solo.

## Acceso verificado desde GitHub Actions y n8n (20 y 21 de octubre de 2026)

Las mediciones de cada URL por red están en `registry/reachability.json` y
el canal que decide quién la pide, en `registry/sources.json`. La tabla es de
octubre; donde algo cambió en diciembre, la fila lo dice.

| Institución | Resultado | Uso |
|---|---|---|
| NOAA CPC, PSL, NCEI, ERDDAP | Responden | En uso (CPC, PSL). NCEI (`/data`) y el ERDDAP de CoastWatch responden, pero su `robots.txt` no permite leerlos con un programa |
| IGP (`met.igp.gob.pe`) | Responde | En uso (ICEN) |
| DHN (comunicados ENFEN) | El listado responde (también a n8n); los PDF piden verificación humana a los servidores, también a n8n y al recolector del Perú | Listado en uso; PDF de gob.pe, del repositorio del IMARPE, la consola de documentos o el Internet Archive |
| ENFEN (`enfen.imarpe.gob.pe`) | En octubre no resolvía el nombre (tampoco desde n8n); desde el 30-11-2026, como tarde, responde a Actions, y n8n baja su listado de informes técnicos | En uso: listado y PDF, directo desde Actions; respaldo: copia del recolector del Perú, réplica DHN, gob.pe, repositorio del IMARPE e Internet Archive |
| IMARPE, repositorio (`repositorio.imarpe.gob.pe`) | Desde el 22 de octubre no responde a la corrida diaria en Actions (incidencias `repository-unreachable` y `bsobp-unreachable`; el mensaje trae el error de red). El 21-12-2026 seguía así. En la sonda del 24-12-2026 volvió a responder desde Actions; desde el Perú respondió 200 en cada medición del recolector. Su certificado no trae el intermedio: va en `enso/data/ca-intermedios.pem` | Ruta de los comunicados e informes técnicos del ENFEN y del boletín semanal BS-OBP. Sus tres búsquedas están en el registro (`imarpe-repositorio-enfen`, `imarpe-repositorio-bsobp`, sin n8n): la sonda semanal decide quién las pide (hoy, Actions). El recolector del Perú las baja igual cada noche y, desde su kit 2, también los paquetes y PDF |
| IMARPE, sitio web (`www.imarpe.gob.pe`) | En octubre la portada y la página de sección daban HTTP 403 con verificación anti-robots a Actions (se registra, no se evade), y el feed respondía según el ejecutor (2 de 3 lecturas el 26 de octubre). En las sondas del 21, 23 y 24-12-2026 la portada respondió 200 a Actions, y el 24 también la página de sección y el feed. Desde n8n responden los tres | Feed en las noticias cuando Actions lo alcanza o n8n trae copia; las dos páginas las bajan n8n y el recolector del Perú como archivo, sin lector todavía |
| SENAMHI, páginas web y lista de avisos (`senamhi.gob.pe`, `servicios.senamhi.gob.pe`) | Tiempo de espera agotado | La lista de avisos, en uso por la copia del recolector del Perú; las páginas solo se archivan |
| SENAMHI, GeoServer IDESEP (`idesep.senamhi.gob.pe/geoserver`) | Responde desde diciembre de 2026 | En uso: zonas de los avisos, quebradas, avisos hidrológicos, lluvias de 24 horas e incendios |
| ANA (caudales, SNIRH) | Tiempo de espera agotado | No disponible desde Actions |
| INDECI, portal del COEN (`portal.indeci.gob.pe`) | Respondía; desde el 21-12-2026 no responde fuera del Perú | En uso: reportes y boletines del COEN, por la copia del recolector del Perú |
| INDECI, GEOSINPAD (`geosinpad.indeci.gob.pe`) | Respondía; desde el 17-12-2026 no responde a Actions ni a n8n | Respaldo de las capas del SENAMHI |
| CENEPRED, SIGRID: página pública de escenarios (`sigridv3/escenario-trimestral/data-mm` y `storage/escenario_trimestral/<número>_tabla.zip`) | Responde, sin inicio de sesión; `/arcgis/` pide token (499) | En uso: escenario de riesgo por lluvias por distrito en «Mi zona» (`cenepred-sigrid-escenarios` en el registro; Actions, n8n y el recolector del Perú) |
| CHIRPS (lluvia satelital) | Responde | Candidato |
| NASA GPM IMERG | El índice responde; los datos piden cuenta Earthdata | Requiere credencial |
| CIIFEN, INAMHI, INOCAR, IDEAM | Responden | Candidatos regionales |
| CPPS (ERFEN), SHOA, DMC Chile | URL probada no válida (404/405) | Por revisar |

## Quién pide cada URL (registro de fuentes)

`registry/sources.json` da, para cada URL, su estado, sus canales y lo que
se sabe de su robots.txt; lo arma `python -m tools.build_registry` con las
mediciones de `registry/reachability.json` (sonda semanal desde Actions,
copias del recolector del Perú y de n8n). Reglas:

- **Canales:** `peru-server` (solo el recolector del Perú) cuando la URL está
  geobloqueada o se sospecha que lo está; si no, `actions` y `n8n`. Para la red
  de Actions decide la medición de la sonda semanal desde Actions
  (`github-actions`, `probe-sources.yml`) si la hay: la corrida diaria no cambia
  el registro, y para que un cambio de alcance cuente antes del lunes se ejecuta
  esa sonda a mano. Una medición de más de 45 días (`STALE_DAYS`) no cuenta si su red tiene
  otra más reciente, y la sonda olvida las URL que salieron del registro y
  llevan 30 días sin medirse (`PRUNE_DAYS`).
- **robots.txt por URL** (`by_url[...].robots`): `allowed`, `disallowed` o
  `unknown` (nadie pudo leerlo: no respondió, dio 429 o 5xx, o pidió una
  verificación). Cualquier otro 4xx (salvo 429) o 3xx es «todo permitido» (RFC 9309). Si
  una medición no pudo leerlo, vale la última lectura de esa misma red que
  permitía la ruta, hasta 45 días (RFC 9309 §2.4: si robots.txt no responde se
  usa la copia guardada): una verificación de un día no la deja `unknown`. Con
  `disallowed` la URL queda sin canales, salvo los feeds de noticias que se leen
  una vez al día (abajo); un `disallowed` que nadie volvió a leer en 45 días
  deja de contar y la URL vuelve a medirse. n8n no pide ninguna URL `disallowed`
  y lee el robots.txt de una `unknown` antes de pedirla (docs/n8n.md); la
  corrida diaria lee el robots.txt de una URL `unknown` antes de pedirla, usa
  primero las copias de los recolectores y no pide nada si el robots.txt no
  responde.
- **Redirecciones:** la corrida diaria, las sondas, la captura de respuestas
  de prueba y las herramientas que bajan datos siguen cada redirección a mano
  y piden el destino solo si su robots.txt lo permite, con la misma regla que
  la URL pedida: una ruta prohibida, o un servidor cuyo robots.txt no
  responde, no se piden. La sonda semanal anota esa URL como `robots` (o con
  la falla de su robots.txt y el destino en `hop`, sin arrastrar la lectura
  anterior de la URL). Con `hop` el registro la deja `unknown`, aunque otra red
  haya leído el robots.txt de la URL (no cubre el del destino), y n8n, que sigue
  las redirecciones sin leer robots.txt, lee el de ese destino antes de pedirla;
  el `hop` cuenta hasta 45 días y deja de contar si después alguna red alcanzó la
  URL. Una redirección a otro protocolo (`ftp://`) no se sigue: queda el 3xx.
  Tras una redirección que no se siguió, la corrida no le pide al Internet
  Archive una captura nueva de esa URL (la seguiría en nombre del observatorio)
  y, si el destino está prohibido, tampoco usa la copia de un recolector; la que
  una persona subió en la consola de documentos sí vale. Las restricciones de
  robots.txt que mide la sonda semanal llegan a `main` aunque el registro medido
  no pase las pruebas (docs/operaciones.md). Un robots.txt que redirige
  se sigue (RFC 9309 §2.3.1.2), y las rutas se comparan con los `%XX`
  normalizados (§2.2.2: `/Señal` y `/Se%C3%B1al` son la misma ruta). El
  Internet Archive pasa por la misma regla: el robots.txt de `web.archive.org`
  se lee en la corrida y, si no permite la ruta o no responde, esa corrida no
  usa sus copias ni le pide una nueva. La consola de lugares y el servicio de
  extracción son del observatorio: sus redirecciones se siguen sin robots.txt.
- **Fuentes sin n8n** (`"n8n": false`): las búsquedas del repositorio del
  IMARPE, porque n8n no verifica su certificado sin el intermedio
  (`NODE_EXTRA_CA_CERTS`). GODAS (`cpc-godas-d20`) solo se lee desde Actions:
  su lector pide por rangos los archivos GRIB mensuales.
- El ICEN se pide solo por http (`http://met.igp.gob.pe/datos/ICEN.txt`): la
  dirección https no responde desde ninguna red.

## Feeds de noticias

Catálogo ejecutable: `FEEDS` en `python/enso/news.py`. Verificado en vivo
desde GitHub Actions el 21 de octubre de 2026 (entradas en el feed /
relevantes sobre El Niño en ese momento). Cada corrida vuelve a comprobar
cada feed y publica el resultado en `news/feeds.json`, salvo los que se leen
una vez al día (ver «Feeds que su robots.txt no permite»): esos repiten el
estado de su última lectura hasta que toque la siguiente.

| Feed | Región | Resultado | Entradas / relevantes |
|---|---|---|---|
| Andina (`andina.pe/agencia/rss/3.xml`) | Perú | Activo | 20 / 0 |
| El Comercio (`elcomercio.pe/arcio/rss/`) | Perú | Activo | 100 / 8 |
| Gestión (`gestion.pe/arcio/rss/`) | Perú | Activo | 100 / 7 |
| Diario Correo (`diariocorreo.pe/arcio/rss/`) | Perú | Activo | 100 / 8 |
| La República (`larepublica.pe/rss/sociedad.xml`) | Perú | Activo | 64 / 10 |
| RPP (`rpp.pe/rss`) | Perú | Activo; algunas fechas llegan adelantadas y se corrigen a la hora de lectura | 60 / 5 |
| Infobae Perú | Perú | Activo | 100 / 4 |
| Caretas | Perú | Activo | 60 / 1 |
| Peru Reports (inglés) | Perú | Activo | 15 / 0 |
| Google Noticias, búsqueda «El Niño», «ENFEN», «Niño costero» (Perú) | Perú | Activo; se lee una vez al día aunque su robots.txt no lo permite (ver abajo) | 100 / 99 |
| Google News, búsqueda «El Niño», «La Niña», «ENSO» (inglés) | Mundo | Activo; una vez al día (ver abajo) | 100 / 96 |
| BBC News Mundo | Mundo | Activo | 34 / 0 |
| Noticias ONU · Cambio climático | Mundo | Activo; una vez al día (ver abajo) | 30 / 5 |
| GDACS (alertas de desastres) | Mundo | Activo; solo cuenta lo que afecta al Perú | 248 / 0 |
| Carbon Brief | Mundo | Activo | 12 / 0 |
| CIIFEN | Mundo | Responde, publica pocas veces al año | 3 / 1 |

La tabla muestra solo los feeds nacionales y del mundo medidos ese día. En
diciembre de 2026 el catálogo tiene 168 feeds: 15 de alertas oficiales, 89 de
medios e instituciones y 64 búsquedas de Google Noticias.

Descartados en la verificación:

| Feed | Motivo |
|---|---|
| Perú21 (`peru21.pe/arcio/rss/`) | HTTP 403, sin anotar desde dónde ni con qué nombre. Se mide cada semana con nuestro nombre ([rutas](../registry/RUTAS.md)) |
| ReliefWeb Perú (RSS) | HTTP 202 con verificación anti-robots; su API pide registro |
| NASA Earth Observatory | El feed no es XML válido |
| ScienceDaily · El Niño | HTTP 404 |
| NOAA Climate.gov · ENSO Blog | Archivado desde el 25 de junio de 2025; la última entrada es del 12 de junio de 2025 |

Las publicaciones de redes sociales que aparecen en Google Noticias
(Facebook, X, Instagram, TikTok, YouTube) se descartan.

### Feeds que su robots.txt no permite

Decisión del 21 de octubre de 2026: los feeds de noticias de tres servicios
cuyo robots.txt no permite pedirlos se leen como lo hace un lector de feeds, solo
desde GitHub Actions y como mucho una vez cada 20 horas (`READER_MIN_HOURS` en
`python/enso/registry.py`). Hoy son las 64 búsquedas de Google Noticias: las 25
por departamento, las de El Niño en el Perú y en el mundo, la de peligros en el
Perú y 36 de medios sin feed propio con `site:` (El Peruano, Radio Nacional,
Panamericana, TV Perú, Esfera Radio, Chachapoyas Online, Radio Titanka,
Diario Chaski, Diario HOY, Tumbes de Miércoles y las 26 secciones de RPP, que
retiró sus feeds el 18 de diciembre de 2026). En octubre eran 40, con Noticias
ONU · Clima y Sin Rodeos Cajamarca: Noticias ONU ya se puede pedir y llega por
n8n; el de Sin Rodeos no se lee, porque Actions sigue leyendo un robots.txt que lo
prohíbe. La lista sale del registro: `registry.reader_urls()`, y
solo de esos tres servicios (`READER_HOSTS`): otro feed que la sonda semanal
encuentre prohibido por su robots.txt queda sin canales, como toda fuente
(el de Pachamama Radio, el 26 de octubre), hasta que se decida otra cosa. Solo
los piden las corridas de `observatory.yml` en `main` (con `--reader-state`);
las demás (otra rama, la prueba de `capture-fixtures.yml`, una corrida
local sin `--reader-state`) los omiten. En `main` cuentan todas: la
diaria, la que pide el vigilante, la del recolector o n8n, la que se lanza
al fusionar y la manual. El plazo cuenta desde el último pedido, haya respondido o
no (un 429 o un 5xx no se reintentan hasta el día siguiente), con un margen
de 30 minutos porque la hora anotada es la de inicio de la corrida y el
paso del pipeline no dura más de 26. Cada
uno se pide una sola vez por corrida, sin reintento, y dos 429 seguidos de
Google detienen los demás pedidos a Google en esa corrida. La hora del
último pedido de cada uno se guarda también en la caché de Actions, y se
anota antes de hacerlo: una corrida que los pidió y no llegó a publicar
(o que se cortó a mitad de la recolección) no hace que la siguiente los
pida de nuevo antes de tiempo. Ese estado guarda también sus notas que
ninguna publicación tiene todavía, en cuanto termina cada lectura y hasta
14 días (`READER_KEEP_DAYS`): no se pierden aunque varias corridas
seguidas no publiquen y el feed ya no las traiga. Si no hay estado (la
caché no se pudo leer), la publicación anterior no basta: el sitio puede no
responder, y aunque responda, una corrida que no llegó a publicar pudo
haberlos pedido. Esa corrida no pide los que la publicación no muestra
pedidos hace menos de 20 horas (`feeds-reader-unknown`) y cuenta como su
pedido, en el estado y en la publicación, así que se vuelven a pedir 20
horas después de ella. En la primera publicación (sin `news/feeds.json`)
sí se piden. El sondeo de candidatos (`probe-feeds.yml`) no los pide:
respeta robots.txt como la captura de fuentes. En el
registro (`registry/sources.json`) su URL queda `robots-disallowed` con
canales `["actions"]` y `"reader": true`; n8n y el recolector del Perú no
los piden. Entre dos lecturas, `news/feeds.json` repite el estado de la
última con `carried: true` (el sitio dice de cuándo es). robots.txt sigue
rigiendo todo lo demás: fuentes oficiales, páginas y el rastreo con
navegador; una fuente que no sea un feed de noticias y que robots.txt
prohíba queda sin canales. Copias de cada robots.txt en
`python/tests/fixtures/scrape-ladder/robots-*.http.txt` y pruebas en
`python/tests/test_channels.py`.

| Sitio | Regla | Feeds |
|---|---|---|
| Google Noticias | `User-agent: *` con `Disallow: /`; solo permite la portada, temas y publicaciones, no `/rss/` | Las 64 búsquedas |
| Noticias ONU | En octubre, `Disallow: */news/` para todos; en diciembre ya no lo prohíbe | Cambio climático, por n8n |
| Sin Rodeos (Cajamarca) | `Disallow: /` | Su feed no se lee |
| gob.pe | Prohíbe `?sheet=` y `&sheet=` (la paginación de las búsquedas), no los RSS | Sus 31 feeds de noticias van sin `sheet` y sí se leen |

Sin ellos, cada departamento tendría entre 1 y 4 feeds regionales
que se leen (gob.pe del gobierno regional y medios locales), salvo Ica, que no tendría
ninguno. Bing Noticias en RSS
responde y su robots.txt permite `/news/search`, pero el propio feed
limita su uso a «un agregador RSS para su uso personal y no comercial»,
así que no se usa como reemplazo.

## Alertas oficiales de peligros

Además del ENSO, el sitio reúne los avisos y reportes oficiales de los
peligros que causan emergencias en el Perú. Catálogo ejecutable: las
entradas de `FEEDS` con `covers` en `python/enso/news.py`; los lectores
están en `python/enso/hazardparse.py`. Ninguna de estas fuentes tiene un
RSS útil salvo el INDECI y el PTWC, así que se lee lo que publican (HTML,
GeoJSON, consultas ArcGIS o texto) y se homologa al mismo formato de las
noticias: titular en español, resumen, fecha, enlace en vivo y lugares
(distrito, provincia y departamento). Ninguna necesita navegador. Responden
a una petición simple desde GitHub Actions, salvo dos: los feeds del COEN, que
desde el 21 de diciembre de 2026 solo responden desde el Perú, y la lista de
avisos meteorológicos del SENAMHI, que se lee aparte (`enso/senamhi_api.py`,
[niveles-de-aviso](niveles-de-aviso.md)). Las dos llegan por el recolector del Perú.

| Feed | Peligros | Qué se lee | Notas |
|---|---|---|---|
| `indeci-coen` | Incendios forestales, vientos fuertes, heladas y descenso de temperatura, lluvias intensas, erosión, huaicos, inundaciones, oleaje | RSS de reportes del COEN (`portal.indeci.gob.pe/emergencias/feed/`) y la copia del Perú de sus páginas anteriores, hasta 72 horas atrás | Los titulares en mayúsculas se reescriben («Incendio forestal en el distrito de Curahuasi (Apurímac)»); los eventos de origen humano (incendio urbano, derrame, accidente…) se descartan. Los boletines de aviso meteorológico del SENAMHI que difunde el COEN se publican con su número y vigencia. La página de cada publicación enlaza un PDF: de ahí salen los departamentos, provincias o distritos (`documentos.py`) |
| `indeci-coen-boletines` | Avisos meteorológicos, hidrológicos, de corto plazo (lluvias intensas, activación de quebradas) y de oleaje | Búsqueda de WordPress del COEN (`portal.indeci.gob.pe/emergencias/feed/?s=boletin+informativo`) | El RSS de arriba solo trae las últimas ~14 publicaciones y los boletines se perdían entre corridas. Los lugares, la vigencia y el texto salen del PDF de cada boletín; se omiten los boletines sísmicos y el de monitoreo diario. El portal no responde fuera del Perú desde el 21-12-2026: los feeds, las páginas y los PDF llegan por el recolector del Perú (kit 4) |
| `senamhi-quebradas` | Huaicos (activación de quebradas por lluvias) | Capa `g_acti_quebrada:view_av_activ_qdra` del GeoServer del SENAMHI (IDESEP, WFS en GeoJSON); si no responde, la capa 2 de su copia en GEOSINPAD (INDECI), agrupada por nivel, fecha y distrito (`Feed.alt`) | Desde el 17-12-2026 GEOSINPAD no responde desde Actions ni desde n8n (#189, #196–#199) y el GeoServer del SENAMHI sí responde fuera del Perú: es el principal. Los dos dan el mismo aviso (`hazardparse._WFS_FIELDS`, `tests/test_idesep.py`); si se usa la copia, el estado guarda el error del principal (`primaryError`). Cada aviso enlaza a la consulta en vivo |
| `senamhi-hidrologicos` | Inundaciones y vaciantes (nivel de los ríos) | Capa `g_dbphisis:aviso_hidro_pub` del GeoServer del SENAMHI; si no responde, la capa 4 de GEOSINPAD | Un aviso por número, con la estación, el distrito, la provincia y el departamento |
| `senamhi-telegram` | Lluvias, nevadas y granizo, viento, temperatura | Vista pública del canal oficial (`t.me/s/Senamhi_Peru`) | Los mensajes con #Aviso y #Ahora son avisos; las notas de prensa del canal no entran en las alertas. El mensaje no trae nivel. Si repite un aviso de la lista del SENAMHI, va dentro de ese aviso, con su nivel; si no, toma el nivel y las zonas de los mapas del GeoServer (`enso/senamhi_idesep.py`, [niveles-de-aviso.md](niveles-de-aviso.md)) |
| `usgs-sismos` | Sismos de magnitud 4 o más | GeoJSON del USGS para el Perú y alrededores | Solo los ubicados en el Perú o frente a su costa; la hora va en UTC−5 |
| `dhn-tsunamis` | Sismos y tsunamis | Boletines de la DHN | Se omiten los simulacros. Del texto se quitan la fórmula inicial y la de cierre: con ellas, el resumen se acababa antes de decir si hay tsunami |
| `ptwc-mensajes`, `ptwc-wepa40` | Tsunamis | Atom y texto del Centro de Alerta de Tsunamis del Pacífico | Solo cuentan si el mensaje menciona al Perú; la alerta nacional la emite la DHN |
| `dhn-avisos` | Oleaje anómalo y vientos en el litoral | Listado de avisos especiales de la DHN (`dhn.mil.pe/portal/avisos-especiales`) | Lee los títulos de todos los formatos desde 2020; el titular dice el oleaje más fuerte y en qué tramo del litoral (norte, centro, sur, con sus departamentos; un tramo puede venir por partes, «Al sur de Salaverry hasta Callao: …»), o el viento más fuerte de la costa, entre qué localidades, y el de mar abierto, en nudos. Un aviso de viento toca todos los departamentos que quedan entre las dos localidades. El resumen empieza por el nivel más alto de cada tramo, o por el viento de cada lugar si el titular no los dice todos. Si el lector no entiende un nivel, una velocidad o un lugar, el aviso sale para toda la costa (sin nivel ni velocidad, o con el viento más fuerte si lo que falta es un lugar) y se abre una incidencia |
| `firms-focos` | Incendios forestales y quemas | CSV de focos de calor de las últimas 24 horas del satélite NOAA-20 (VIIRS) de NASA FIRMS para Sudamérica | Cada foco se ubica por departamento con los límites oficiales del INDECI (`enso.geopoly`); se publica un resumen por corrida («259 focos de calor en el Perú: Huánuco (47), Ucayali (38)…»). Frente a los departamentos que asigna el INPE de Brasil coincide en 399 de 401 focos y no cuenta ninguno de los países vecinos. No se cuentan las detecciones de baja confianza |
| `senamhi-incendios` | Peligro de incendios forestales | Capa «FWI actual» del GeoServer IDESEP del SENAMHI (`g_09_03:09_03_999_03_001_513_0000_00_00`): polígonos del índice FWI del día, sin el nivel bajo (transparente en el mapa y 4 de los 10 MB de la capa) | Desde el 22-12-2026 (#198). Si IDESEP no responde, la capa 3 del servicio SENAMHI en GEOSINPAD, con los mismos campos (rango, intensidad, fecha); GEOSINPAD no responde desde Actions ni n8n desde el 17-12-2026. Tope propio de 20 MB (`max_bytes`): la capa crece en temporada seca. Los polígonos no traen lugares: se nombran los departamentos que cubren (de mayor a menor área) |
| `senamhi-lluvias` | Lluvias | Capa `g_prono_pp_24h:view_aviso24h` del GeoServer del SENAMHI; si no responde, la capa 5 de GEOSINPAD (`SENAMHI_AvisoPP24H`): polígonos del aviso de precipitaciones para 24 horas, con su nivel | Un aviso por nivel (2, 3 o 4; el nivel 1, verde, no es un aviso). Cada polígono cubre a veces media sierra: su área se reparte entre departamentos con una grilla (`polygon_departments(sample=True)`). Responde desde fuera del Perú: es el camino de nube para el nivel de los avisos de lluvia |
| `igp-cenvul-boletines`, `igp-cenvul-alertas` | Volcanes | Tarjetas de boletines y alertas del CENVUL (IGP) | Se omiten los volcanes en alerta verde; cada volcán lleva su provincia y departamento |

En el sitio, la pestaña Oficial de Noticias empieza por «Alertas y
reportes de peligros (últimos 7 días)». Cada aviso tiene tres enlaces: la
fuente en vivo, su entrada en la página del archivo del día en que se vio
(`data/archive/news/AAAA-MM-DD.html#id`) y la respuesta original que bajó
esa corrida (`data/archive/feeds/...`).

Evaluadas y pendientes:

| Fuente | Estado |
|---|---|
| Focos de calor del INPE (Brasil) | Trae país y departamento de cada foco, pero el archivo diario pesa de 3 a 8 MB y llega con un día de atraso; se usa como referencia en las pruebas |
| Global Volcanism Program (Smithsonian) | Verificación anti-robots; no se intenta saltarla |
| API del IGP (`api.igp.gob.pe`) | `robots.txt` la excluye |
| SENAMHI (`senamhi.gob.pe`, observatorio `observatorio.senamhi.gob.pe` y su API `servicios.senamhi.gob.pe`), SIG del CENEPRED | Tiempo de espera agotado fuera del Perú; quedan para el recolector del Perú. El GeoServer del SENAMHI (`idesep.senamhi.gob.pe/geoserver`) sí responde fuera del Perú desde diciembre de 2026 y se usa (capas de arriba y niveles de los avisos meteorológicos). Los avisos meteorológicos con su nivel salen primero de la API de interoperabilidad del SENAMHI (`interoperabilidad.senamhi.gob.pe/api`, responde fuera del Perú pero pide la cabecera `apikey`; secreto opcional `SENAMHI_API_KEY`) y, si no, de la copia del Perú del servicio de la aplicación (`servicios.senamhi.gob.pe/api/risks/weather-warnings`, confirmada desde el Perú el 24-12-2026; si deja de servir, la nota `senamhi-avisos-unread` dice por qué); la página queda de último respaldo (`python/enso/senamhi_api.py`) |
| Normas legales de El Peruano (declaratorias de emergencia) | Su API exige fechas y páginas; candidata para un flujo de n8n. La Memoria ya las cosecha (`elperuano-emergencias`) |

## Fuentes del tablero estratégico

El tablero lee cada hora varias capas del SENAMHI, el informe diario del Proyecto Especial Chira Piura, la sala de dengue y los boletines de diarreas y respiratorias del CDC, el
reporte de vías del MTC, el registro de cortes de agua de la SUNASS, el boletín del mercado mayorista del MIDAGRI,
el reporte de conflictos y las notas diarias de la Defensoría, las emergencias de suministro de combustible y gas del MINEM, las
notas de la Contraloría sobre medicinas, el informe mensual de precios del INEI y las muertes por toda causa del SINADEF (Minsa), que
llegan por el recolector del Perú. El detalle de cada corte de agua y el reporte de vías de la noche salen de dos tablas que el equipo
deja en las ramas `data-cortes-agua` y `data-vias-mtc`. De esta última sale también la carretera de la [señal de GLP](tablero/glp-senal.md#la-carretera).
Su lista, con clase, vencimiento y las rutas que se compararon, está en [tablero/externo](tablero/externo.md#fuentes).

## Memoria de desastres (catálogo histórico)

Las 66 fuentes de la pestaña «Memoria de desastres» no pasan por el registro ni por la corrida diaria: la lista está en
`data/historico/fuentes.json` (URL, licencia, cobertura, lector, forma de descarga y SHA-256 de lo bajado) y las baja la
cosecha de `memoria-cosecha.yml` cada 6 horas (`python -m tools.cosecha_historico`, anexo A11 de la arquitectura). Por
tipo: 8 de eventos (DesInventar, las dos del SINPAD, las dos del IDMC, NASA, lagunas glaciares y los registros
curados), 1 de reportes de emergencia (COEN), 7 de prevención (El Peruano, INGEMMET, IGP, Cruz Roja), 4 de peligro
identificado hoy (INGEMMET, ANA, MINSA), 44 medios en línea, 1 hemeroteca digital (Chronicling America) y la tabla de
UBIGEO de referencia. El detalle de cada una, las que se
evaluaron y no se pueden usar y por qué, está en [memoria-desastres](memoria-desastres.md#fuentes).

Dos reglas difieren de las del registro, y se aplican solo a esta cosecha:

- **robots.txt de las instituciones públicas peruanas** (`.gob.pe`, `.mil.pe`): por decisión del proyecto del
  26-10-2026, su información es pública (Ley N° 27806) y un `Disallow` no impide pedirla; se respeta su `Crawl-delay`,
  con al menos 5 s entre pedidos, y nunca se evade una verificación antirobots. El resto de servidores se respeta como
  en el registro.
- **Ritmo**: un pedido a la vez por servidor y al menos 5 s entre pedidos (las descargas largas tardan horas y siguen en
  la corrida siguiente).

Los servidores del Estado con archivos de desastres pasados que solo responden desde el Perú (Biblioteca Nacional,
BVPAD del INDECI, SPIJ, Contraloría) sí están en el registro, con el prefijo `memoria-` y solo el canal
`peru-server`, para medir desde el Perú si responden; se quitan cuando tengan script de cosecha
(`python/enso/registry.py`, `_memoria_entries`).

## La lista que se muestra en el sitio

`python/enso/catalogo.py` publica `data/catalogo-fuentes.json` y `data/csv/catalogo-fuentes.csv` en cada corrida, y
Metodología los muestra por grupo, con buscador y filtro por pestaña (`#/metodologia?fuentes=boletin` abre las del
Boletín). No es otra lista escrita a mano:

- lo que se pide cada día sale de las mismas entradas que el registro (`SOURCES`, `FEEDS`, los documentos del ENFEN y
  del IMARPE, el escenario del CENEPRED); una fuente nueva aparece sola. Una de `SOURCES` o un documento nuevo
  necesita, además, su uso y sus pestañas (`SOURCE_USE`, `REPORT_USE`);
- las de la Memoria salen de `data/historico/fuentes.json`;
- `FIJAS` tiene solo lo que ningún catálogo del código trae: la cartografía incluida en el sitio, lo que se usa para
  calcular o validar y los estudios citados.

`tests/test_catalogo.py` falla si el código pide datos a un servidor que no está en la lista. No se listan las páginas
que el recolector del Perú solo archiva o mide, porque ningún dato del sitio sale de ellas. El estado es el que midió
la corrida: una copia o la lectura de otra corrida nunca salen como «Respondió», lo que no se pidió no sale como caído, y lo que no se mide por separado se dice así.

## Prospectiva del tablero estratégico

| Fuente | Qué se lee | Cada cuánto | Detalle |
|---|---|---|---|
| ECMWF, `…-enfo-ep` | Probabilidad de pasar de 20, 50 y 100 mm en 24 h, de 07:00 a 07:00 de Lima, 14 días | Dos corridas al día | [prospectiva](tablero/prospectiva.md) |
| SENAMHI, SONICS | Centros de salud y km de vía nacional junto a ríos con crecida prevista, 7 días | Una vez al día | Escala 1 a 3; 3 es rojo |
| SENAMHI, SILVIA | Cuencas con peligro de movimientos en masa, 3 días | Una vez al día | Escala 1 a 4; 1 es normal |
| CDC Perú, sala situacional diaria | Casos de dengue por distrito probable de infección y semana de este año | Dos veces al día | [dengue](tablero/dengue.md) |
| CDC Perú, Observatorio de Clima y Salud | Casos de dengue por distrito y semana desde 2018, y temperatura habitual (ERA5-Land) | Una vez al año, para ajustar el modelo, y en enero, para cerrar el año anterior | Una sesión como la de su página, un libro por departamento |
| INEI, Censos Nacionales 2025 (REDATAM) | Población, viviendas y servicio de agua por distrito | Al ajustar el modelo, una vez al año | Cuatro consultas públicas |
| OSINERGMIN, lista diaria de precios de GLP vehicular (SCOP) | Cuántos grifos registraron precio, por provincia y día | Una vez al día, de noche | [glp-senal](tablero/glp-senal.md). Pesa unos 1,2 GB; solo se guardan cuentas |
| NOAA, GOES-19 (Enterprise Rain Rate) | Lluvia estimada por satélite, una imagen cada 10 minutos | Cada 15 minutos, desde el equipo que calcula | [tormentas](tormentas.md) |
| NOAA, GFS (copias abiertas en Amazon y Google Cloud) | Humedad, energía para tormentas y lluvia de las próximas horas | Cuando hay una corrida nueva | [tormentas](tormentas.md#cómo-se-calcula) |
| ECMWF, IFS (copias abiertas en Google Cloud y Amazon) | Lo mismo, de otro modelo | Cuando hay una corrida nueva | [tormentas](tormentas.md#cómo-se-calcula) |
| OpenStreetMap | Nombres y coordenadas de lugares, para el buscador del mapa de tormentas | Listas guardadas en el sitio; se rehacen a mano con `python/tools/lugares_osm.py` | [licencia](atribucion-licencias.md) |
| OpenStreetMap (calles) | Por dónde va cada desvío del mapa de «Cómo amaneció» | Planos guardados en el sitio; se rehacen a mano con `python/tools/build_trazos_desvios.py` | [guía](tablero/desvios.md) |

Las imágenes de los radares del SENAMHI se pueden guardar aparte en una Mac en el Perú, pero nada del sitio las usa todavía
([servidor-peru](servidor-peru.md#radar-del-senamhi-aparte-del-recolector)).

## Estaciones y desbordes

| Fuente | Qué se lee | Cada cuánto | Detalle |
|---|---|---|---|
| SENAMHI, `monitoreo_meteorologico:prec_1..15_all_points` y `prec_1..16_ac07d_all_points` | Lluvia medida de los últimos 15 días y sus sumas de 7 días, con el código del aparato | Una vez al día | Las capas no traen fecha ([estaciones-y-rios](estaciones-y-rios.md#la-idea)) |
| NOAA / CPC, CMORPH2 | Lluvia por satélite cada media hora, en celdas de 0,25° | Una vez al día, 48 archivos | Unas 12 horas de retraso |
| Noticias, SENAMHI, INDECI y ANA | Crecidas con fecha, medida y desborde (`data/rios/casos.json`) | A mano | Dos enlaces por caso |

## Fuentes evaluadas y no usadas

| Producto | Motivo |
|---|---|
| D20 de GODAS (`dbss_obil`) | Es la profundidad de la capa isotérmica, no la isoterma de 20 °C |
| D20 de las boyas TAO/TRITON (PMEL, ERDDAP `pmelTaoDyIso`) | Mide D20 diario, pero solo en puntos del ecuador (no hay boyas al este de 95°O, así que nada en Niño 1+2), sin anomalía publicada y con 3 a 4 semanas de retraso en ERDDAP. Se usó una sola vez para comparar el cálculo con GODAS (setiembre de 2026, 6 boyas). No hay una comparación automática: el `robots.txt` del ERDDAP de NOAA (`coastwatch.pfeg.noaa.gov`, al que redirige el de PMEL) prohíbe pedir CSV y consultas |
| `GODAS_pentad_EQ_anom_AAAA.nc` (CPC) | Anomalía de temperatura por pentada en 5°N–5°S; no trae la temperatura total, así que no da D20 sin otra climatología, y no cubre 10°S |
| Mapas de D20 de CPC (`pent.anom.xy.d20.30d.gif`) y del IRI | Solo imágenes: no se leen valores de píxeles |
| Copernicus Marine (GLORYS12, análisis global) | Exige cuenta y credenciales; GLORYS llega con meses de retraso |
| Argo en grilla (Roemmich–Gilson, IPRC) | Mensual con 1 a 2 meses de retraso y casi sin datos sobre la plataforma peruana |
| Informe técnico ENFEN, secciones de IMARPE, IGP | Describen la termoclina costera con la isoterma de 15 °C, en texto y figuras y sin serie numérica por región. En los informes técnicos del ENFEN de 2024 a 2026 revisados, la profundidad de la isoterma de 15 °C sale solo en figuras; el texto no da metros. Sí se publica lo que dice el texto: el estado de la termoclina y la anomalía subsuperficial (informe ENFEN) y la isoterma de 15 °C cuando el boletín BS-OBP del IMARPE la escribe para Paita o Chicama |
| OISST diario (Niño 1+2 con un día de atraso) | Revisado el 28-12-2026. CoastWatch (ERDDAP) y NCEI: su `robots.txt` no lo permite. La copia de NOAA en AWS sí, pero iba por el 21 de diciembre y la semana del CPC ya llegaba al 23. Se sigue con la semanal |
| Coral Reef Watch, estaciones virtuales | Diario y abierto, pero no tiene ninguna en la costa del Perú: la más cercana es Galápagos |
| SISAP del MIDAGRI y precios de EMMSA | El 28-12-2026 el SISAP respondió 503 y EMMSA no abrió su reporte diario. Los mismos precios salen en los boletines del MIDAGRI en gob.pe, que sí se leen (`midagri-precios`) |
| ERSSTv5 (`ersst5.nino.mth.91-20.ascii`) | NOAA dejó de actualizarlo en junio de 2026; se conserva solo en las pruebas |
| ERSSTv6 Niño 1+2 en el CPC | El CPC solo publica Niño 3.4 en v6; Niño 1+2 se toma de PSL |
| Estado de alerta en la portada del ENFEN | Se toma del comunicado, que es el documento oficial |
| GloFAS (ríos, vía Open-Meteo) | El 24-12-2026 daba 0,05 a 2,25 m³/s para el río Piura con la ciudad inundada: no sirve en la costa |
| Lluvia del GOES-19 (`ABI-L2-RRQPEF`) para el control de pluviómetros | Pesa ocho veces más que CMORPH2 |
| GEOGLOWS v2 para el rojo de los ríos | Es un cálculo, no una medida. Para el rojo se usa lo que mide la estación |
| BoM SOI | Se usa solo para validar el SOI Troup calculado |
