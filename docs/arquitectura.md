# Arquitectura y contrato de datos

## Vista general

Hay dos diagramas principales y diecisiete anexos, y todos se dibujan desde
dos modelos: `docs/arquitectura.json` (los principales) y
`docs/arquitectura-anexos.json` (los anexos). Cada caja y cada conexión
tiene ahí su texto en español e inglés, cuándo ocurre y en qué parte del
código está. Para cambiarlos se edita el modelo y se corre
`python -m tools.architecture` (desde `python/`), que vuelve a trazar las
líneas, escribe los SVG en español (`arquitectura.svg`) e inglés
(`arquitectura-en.svg`) en `docs/` y en `public/assets/` (la sección
Metodología del sitio los muestra, con un selector entre los dos), los
anexos en `docs/anexos/` y `public/assets/anexos/`, el explorador
`public/arquitectura.html` y el texto de abajo. Una prueba falla si los
modelos, los SVG, el explorador o este texto no coinciden.

La parte del código de cada caja y cada conexión va en su campo `evidence`:
en Python, el símbolo (`python/enso/fetch.py#Fetcher.get`), porque las
líneas se corren con cada cambio; en los demás archivos, las líneas
(`.github/workflows/observatory.yml:229-262`) o el archivo entero; y en el
simplificado, las conexiones del completo que resume. `python -m
tools.architecture --check` falla si un archivo, un símbolo o unas líneas ya
no existen. Los números que escribe el modelo salen del código (catálogos y
listas fijas) y una prueba los vuelve a contar; lo que sale de una medición
(cuántas URL responden o qué canal tiene cada una) no se escribe: está en
`registry/` y el sitio lo muestra en Metodología y en Noticias.

- **Simplificado** (`arquitectura-simple.svg`): 12 cajas para explicar el
  sistema a cualquier persona, de arriba abajo. Las cajas llevan el número
  del paso del recorrido que las presenta y las líneas una letra con lo que
  viaja por ellas.
- **Completo** (`arquitectura.svg`): 67 cajas y 138 conexiones numeradas,
  en seis bloques (fuentes, recolectores, copias y respaldo, pipeline,
  publicación y sitio, y debajo operación, vigilancia y personas). Debajo
  del dibujo, cada número dice qué viaja, cuándo y por qué.
- **Anexos A1 a A17** (`anexos/a1.svg` … `anexos/a17.svg`): el detalle de
  cada parte, con el mismo estilo: dónde corre cada paso (GitHub Actions,
  n8n en AWS, el equipo en el Perú, la Mac del propietario, Cloudflare, el
  navegador), con qué tecnología (Python, n8n, git, D1…), las conexiones numeradas y, abajo,
  qué pasa y qué respaldo entra si algo falla. Cada caja del completo está
  en exactamente un anexo; en los dos diagramas principales, la etiqueta
  A1 a A17 de cada caja abre su anexo, y cada anexo tiene un enlace para
  volver al completo y etiquetas hacia los anexos vecinos.
- **Explorador** (`public/arquitectura.html`, en el sitio como
  `arquitectura.html`): recorre los diagramas y los anexos con un clic.
  Tocar una caja de un diagrama principal abre su anexo; tiene versión en
  inglés y se puede generar en un solo archivo, sin servidor, con
  `python -m tools.architecture --explorer ruta.html`.

Las líneas son de cuatro tipos: datos (continua), respaldo que se usa si
falla lo anterior (guiones), disparo o control (puntos) y paso manual de
una persona (guion y punto). En el sitio y al abrir el SVG en el navegador,
pasar el puntero (o tocar, en el sitio) sobre una caja o una conexión
muestra su explicación completa.

### Diagrama simplificado

![Arquitectura simplificada: fuentes, recolectores, respaldo, pipeline, consola, publicación, sitio, boletín por correo, operación, memoria de desastres y Tablero](arquitectura-simple.svg)

### Diagrama completo

![Arquitectura completa: 67 partes y 138 conexiones numeradas](arquitectura.svg)

### Cómo se recorre

<!-- recorrido:inicio (generado por python -m tools.architecture) -->

**Recorrido del diagrama simplificado** (el número de cada caja es el paso que la presenta):

1. **Qué vigilamos.** El observatorio sigue las fuentes oficiales del ENSO (ENFEN, IGP y NOAA), 15 servicios de alertas de peligros y 153 feeds de noticias. Respeta las reglas de cada sitio para robots, salvo los feeds de noticias que lee como un lector, como mucho una vez al día. _Cajas: Fuentes oficiales y alertas (1), Noticias (1)._
2. **Tres recolectores cada noche.** A las 21:00 una computadora en el Perú baja lo bloqueado y avisa: GitHub Actions baja entonces lo que alcanza y usa las copias si algo falla. A las 22:50 n8n guarda una segunda copia. Actions tiene además dos turnos, 23:37 y 12:17, que GitHub atrasa horas. _Cajas: Recolectores (Actions, n8n, Perú) (2), Fuentes oficiales y alertas (1), Noticias (1)._
3. **Un registro dice quién baja qué.** Algunas páginas del Estado no responden fuera del Perú. Cada lunes se mide qué responde desde dónde y se actualiza un registro que asigna cada dirección a un recolector. _Cajas: Recolectores (Actions, n8n, Perú) (2), Operación y vigilancia (9)._
4. **Cuando algo falla.** Si una fuente no responde, se usa la copia del Perú, la de n8n o la que un administrador subió a la consola, una copia del Internet Archive o el último dato bueno ya publicado. Cada dato muestra su fecha real, así nada viejo se hace pasar por nuevo. _Cajas: Respaldo (4), Pipeline diario (5), Recolectores (Actions, n8n, Perú) (2)._
5. **El pipeline diario.** Lee y revisa cada dato, arma las series, lee el estado oficial del ENFEN, calcula la señal GRD, filtra las noticias por peligro y las ubica por departamento, y da a cada aviso del SENAMHI el nivel de hoy en cada distrito desde su GeoServer. Anota cada problema. _Cajas: Pipeline diario (5)._
6. **Las consolas de lugares y de documentos.** Con el sitio en Cloudflare, cuando el sistema duda dónde ocurrió una noticia, un revisor la corrige en la consola de lugares; la corrección se aplica desde la corrida siguiente y queda guardada. Si ninguna ruta automática trae un documento oficial, un administrador lo baja en su navegador y lo sube en la consola de documentos, y la actualización empieza al momento. _Cajas: Consola de lugares y documentos (6), Publicación (7), Pipeline diario (5), Recolectores (Actions, n8n, Perú) (2)._
7. **Publicar sin romper nada.** Todos los archivos se arman y validan juntos, el sitio se prueba en un navegador y se sube completo. Si hay un problema grave, se queda el sitio de ayer. _Cajas: Publicación (7), Sitio (8)._
8. **Lo que ve la gente.** El sitio muestra 13 vistas, un mapa de alertas con el nivel que dio cada institución y descargas abiertas, con el enlace a la fuente original y a la copia archivada junto a cada dato. Lo de hoy será el respaldo de mañana. _Cajas: Sitio (8), Respaldo (4)._
9. **Vigilancia y avisos.** Dos vigilantes revisan el sitio cada 6 horas; el de GitHub relanza la actualización si se atrasa y avisa si un recolector deja de dar señales. Cada problema se vuelve un aviso en GitHub que se cierra solo al resolverse, salvo un cambio de formato, que cierra una persona tras revisar los valores. _Cajas: Operación y vigilancia (9), Sitio (8), Pipeline diario (5)._
10. **La memoria de desastres.** Aparte de la corrida diaria, una cosecha cada 6 horas junta los desastres pasados de 66 fuentes, los ubica por distrito y calcula cada cuánto se repiten y cuánto más daño trae El Niño. El resultado entra al sitio por un PR que revisa una persona. _Cajas: Memoria de desastres (10), Sitio (8)._
11. **El boletín por correo.** Con lo publicado se arma cada día un boletín: el nivel de hoy de cada departamento por peligros de El Niño, qué se viene según el ENFEN y qué cambió. n8n lo revisa cada hora y lo manda por Gmail a quien se suscribió: en la hora siguiente a la publicación si algo sube a naranja o rojo, y si no en un resumen. _Cajas: Boletín por correo (11), Publicación (7), Sitio (8)._
12. **El Tablero.** Quien tiene una cuenta con permiso para verlo abre el Tablero y encuentra qué dicen las instituciones, qué viene en los próximos días y cómo están sus propias sedes, según lo que carga cada área. Un robot lo alimenta varias veces al día; si una fuente falla, dice «sin dato» y por qué. Dos de sus páginas están abiertas a cualquiera, sin cuenta: la probabilidad de lluvia fuerte en las próximas 6 horas, que es experimental, y los distritos donde mirar el dengue en las próximas cuatro semanas. Son pronósticos propios, no avisos oficiales. _Cajas: Tablero (12), Sitio (8)._

**Conexiones del diagrama simplificado:**

| | De → a | Qué viaja, cuándo y por qué |
|---|---|---|
| A | Fuentes oficiales y alertas → Recolectores (Actions, n8n, Perú) | **Se descargan cada noche.** Cada noche los recolectores bajan los datos oficiales y las alertas. Lo que solo responde dentro del país, como los reportes del COEN y la lista de avisos del SENAMHI, lo baja la computadora en el Perú. |
| B | Noticias → Recolectores (Actions, n8n, Perú) | **Feeds de noticias.** GitHub Actions lee las noticias en cada corrida y n8n guarda una copia. Google Noticias prohíbe robots: se lee como un lector de feeds, como mucho una vez al día. |
| C | Recolectores (Actions, n8n, Perú) → Pipeline diario | **Datos con su origen.** Cada dato llega con quién lo bajó, de dónde y cuándo. Cuando la computadora del Perú sube su copia, además pide que el sitio se actualice. |
| D | Respaldo → Recolectores (Actions, n8n, Perú) | **Copia del Internet Archive.** Si la fuente, su réplica y las copias del Perú, de n8n y de la consola fallan (y, para los documentos del ENFEN, el repositorio del IMARPE), la descarga usa la última copia del Internet Archive, con su fecha. |
| E | Respaldo → Pipeline diario | **Si una fuente falla.** Si una fuente no responde hoy, se usa su último dato bueno ya publicado, con su fecha real. Si falta el histórico de noticias, se repone con la copia de data-archive. |
| F | Pipeline diario → Publicación | **Datos revisados.** Series, estados oficiales, señal GRD, noticias con lugar y la lista de problemas pasan a armar los archivos que verá la gente. |
| G | Publicación → Sitio | **Se publica y se comprueba.** El sitio se sube completo de una vez y luego se comprueba que la página en vivo muestre la versión nueva. Si algo grave falló, se queda la de ayer. |
| H | Sitio → Respaldo | **Hoy es el respaldo de mañana.** Lo que el sitio muestra hoy es lo que la corrida de mañana usa como último dato bueno si una fuente falla. |
| I | Pipeline diario → Respaldo | **Copia permanente.** Después de cada corrida buena, las respuestas originales nuevas y el histórico de noticias se guardan en un archivo que nunca borra nada. |
| J | Publicación → Consola de lugares y documentos | **Notas por revisar.** La consola trae las noticias de los últimos 120 días y abre con las de lugar dudoso, para que una persona lo confirme o lo corrija. También lista los documentos que la corrida no pudo bajar. |
| K | Consola de lugares y documentos → Pipeline diario | **Correcciones de lugar.** Las correcciones se aplican en la corrida siguiente y tienen la última palabra. Si la consola no responde, se usan las ya publicadas. |
| L | Consola de lugares y documentos → Recolectores (Actions, n8n, Perú) | **PDF subido a mano.** Si ninguna ruta automática trae un documento oficial, un administrador lo sube en la consola: queda en la rama data-manual, la descarga lo usa como una copia más y la actualización empieza enseguida. |
| M | Operación y vigilancia → Recolectores (Actions, n8n, Perú) | **Ajusta quién baja qué.** Cada lunes se mide qué fuentes responden desde cada lugar y se actualiza el registro que siguen los tres recolectores; si el sondeo no corrió en 8 días, el vigilante lo relanza. |
| N | Sitio → Operación y vigilancia | **Vigilancia cada 6 horas.** Dos vigilantes, uno en GitHub y otro en n8n, revisan cada 6 horas que el sitio tenga menos de 30 horas. |
| O | Operación y vigilancia → Pipeline diario | **Relanza o corre a mano.** Si el sitio está atrasado, el vigilante relanza la actualización. Las personas también la lanzan al aprobar cambios o a mano. |
| P | Publicación → Operación y vigilancia | **Avisos de problemas.** Cada problema de la corrida se vuelve un aviso en GitHub, que se cierra solo cuando el problema desaparece; un cambio de formato lo cierra una persona tras revisar los valores. |
| Q | Memoria de desastres → Sitio | **Catálogo e indicadores por PR.** Cuando la cosecha termina, abre un PR con el catálogo y sus indicadores; al fusionarlo, el sitio los publica en la vista Memoria de desastres. |
| R | Publicación → Boletín por correo | **Boletín del día.** La publicación incluye el boletín, su correo, su imagen y su canal Atom; n8n lee el boletín publicado cada hora y manda solo lo que cambió. |
| S | Sitio → Boletín por correo | **Suscripción.** En la pestaña Boletín cualquiera pide recibirlo por correo; se activa al confirmar desde el correo y cada envío trae la baja en un clic. |
| T | Sitio → Tablero | **ENFEN, titulares y listas de dengue.** El Tablero toma del sitio el estado del ENFEN, los titulares y las listas de dengue, que salen con cada publicación. Lo demás llega por otros caminos: sus robots leen otras instituciones varias veces al día, otro programa calcula las tormentas y cada área carga lo suyo. |

**Qué cubre cada caja del simplificado en el completo:**

- **Fuentes oficiales y alertas:** ENFEN e IGP: fuentes oficiales del Perú, NOAA (CPC y PSL), Alertas oficiales de peligros (15 fuentes), Páginas del Estado que guarda el Perú, Escenario de riesgo por lluvias del CENEPRED (SIGRID), robots.txt de cada servidor.
- **Noticias:** Medios y Estado: 89 feeds de noticias, Google Noticias: 64 búsquedas.
- **Recolectores (Actions, n8n, Perú):** Descarga en GitHub Actions (Fetcher), Recolector en el Perú, Recolector n8n (nube AWS), Rama data-peru, Rama data-n8n, Registro de fuentes (registry/), Armado del registro, Rama data-manual, Extractor de informes n8n (opcional).
- **Respaldo:** Internet Archive (Wayback), Publicación anterior (data/ en vivo), Rama data-archive, Job archive.
- **Pipeline diario:** Actualización diaria (observatory.yml), Lectura de fuentes oficiales, Series, estados y señal GRD, Noticias y alertas: lectura y filtro, Histórico de noticias (solo anexar), Ubicación y correcciones de lugar, Registro de incidencias, Datos de referencia: lugares y umbrales, Caché de Actions: feeds reader, Nivel y zonas de los avisos.
- **Publicación:** Escritura y validación de la publicación, Archivos publicados (data/), Despliegue y verificación.
- **Sitio:** Sitio en vivo (SITE_URL), Sitio web (13 vistas), Público, Analítica anónima (/api/ab y /api/uso).
- **Operación y vigilancia:** Vigilante de GitHub (watchdog.yml), Vigilante n8n (fuera de GitHub), Issues de incidencias (incidente-datos), Sondeo semanal de alcance, Herramientas de desarrollo, Kit y verificación del recolector, Mantenedores y propietario, Responsable del equipo en el Perú, Colega que opera n8n, Auditoría semanal de deriva (drift-audit.yml).
- **Consola de lugares y documentos:** Consola de lugares (/admin/), Revisores de lugares, Consola de documentos (/admin/documentos.html).
- **Memoria de desastres:** Archivos de desastres pasados (66 fuentes), Cosecha del catálogo histórico (memoria-cosecha.yml), Catálogo histórico e indicadores (build_historico).
- **Boletín por correo:** Boletín de eventos El Niño, Suscripción al boletín (/api/boletin/*), Correo del boletín (n8n y Gmail).
- **Tablero:** Fuentes del Tablero, Robot del Tablero: lo de hoy, Lo que viene: lluvia, ríos, deslizamientos y dengue, Tormentas: lluvia fuerte en las próximas 6 horas, Ramas data-ecmwf y data-dengue, API del Tablero (/api/tablero/*), Pantallas del Tablero (/tablero/), Consola del Tablero (/admin/tablero.html), Relojes del Tablero (n8n y Cloudflare), Áreas que usan el Tablero.

<details><summary>Las 138 conexiones del diagrama completo, en texto</summary>

| N.º | De → a | Cuándo | Qué viaja y por qué |
|---|---|---|---|
| 1 | ENFEN e IGP: fuentes oficiales del Perú → Recolector en el Perú | diario 21:00 Lima, reintentos hasta 23:30 | **portal ENFEN e ICEN.** Cada noche el equipo en el Perú baja la API y el listado del portal del ENFEN y los PDF de los comunicados y de los informes técnicos, y el repositorio del IMARPE (búsquedas, paquetes y PDF), que hoy responden desde EE. UU. pero se cortaron durante semanas, y su propia copia del ICEN por http, por si el IGP deja de responder a la nube. Así el comunicado oficial llega aunque el portal deje de responder a la nube. |
| 2 | ENFEN e IGP: fuentes oficiales del Perú → Descarga en GitHub Actions (Fetcher) | 23:37 y 12:17 Lima, primeras fuentes | **portal ENFEN, réplica DHN e ICEN, directo.** Actions pide el ICEN por http y el listado de la réplica de la DHN. Los PDF de la DHN le devuelven una verificación humana, que se anota y nunca se evade. La API y el listado del portal los pide directo; si no responden, usa la copia del Perú. Las búsquedas del repositorio del IMARPE siguen el canal que les da el registro, y sus PDF se piden directo tras leer el robots.txt. |
| 3 | ENFEN e IGP: fuentes oficiales del Perú → Recolector n8n (nube AWS) | diario 22:50 Lima | **ICEN y listado de la DHN.** n8n baja el ICEN por http y el listado de la réplica de la DHN, y deja una segunda copia por si Actions no obtiene una respuesta válida. Los PDF de la DHN le responden con una verificación humana, que se anota y nunca se evade: el PDF llega del Perú, del repositorio del IMARPE, de la consola de documentos o del Internet Archive. n8n no pide el repositorio del IMARPE: no verifica su certificado. |
| 4 | NOAA (CPC y PSL) → Descarga en GitHub Actions (Fetcher) | 23:37 y 12:17 Lima | **17 productos, directo.** Actions baja cada noche los índices, la temperatura del mar, el calor bajo la superficie y la discusión ENSO de NOAA. Si un producto crítico falla y no hay dato anterior, no se despliega. |
| 5 | NOAA (CPC y PSL) → Recolector n8n (nube AWS) | diario 22:50 Lima | **copia de respaldo.** n8n baja cada noche las URL de NOAA que el registro le asigna; si el pedido directo de Actions falla, el pipeline usa esa copia. cpc-godas-d20 nunca: el registro la deja solo en actions y el flujo de validación de n8n solo mide si su listado responde. |
| 6 | Alertas oficiales de peligros (15 fuentes) → Descarga en GitHub Actions (Fetcher) | 23:37 y 12:17 Lima | **15 fuentes de alertas.** Junto con las noticias, Actions lee los avisos del SENAMHI, DHN, IGP, USGS, PTWC y NASA FIRMS, cada uno en su formato (RSS, JSON, HTML, CSV o texto). Los dos feeds del COEN no responden fuera del Perú: los toma de la copia de data-peru. |
| 7 | Alertas oficiales de peligros (15 fuentes) → Recolector n8n (nube AWS) | diario 22:50 Lima | **copia de respaldo.** n8n guarda una copia de las fuentes de alertas que el registro le asigna, por si Actions no las alcanza esa noche. Los feeds del COEN no: el registro los deja solo al Perú. |
| 8 | Páginas del Estado que guarda el Perú → Recolector en el Perú | diario 21:00 Lima | **lista de avisos y archivo.** Cada noche el recolector baja las 14 páginas de su lista fija para guardar el original. Entre ellas está el servicio de avisos meteorológicos del SENAMHI, que el pipeline lee de esa copia. Las que no responden desde EE. UU. (peru-server en el registro) solo llegan por aquí. |
| 9 | Páginas del Estado que guarda el Perú → Recolector n8n (nube AWS) | diario 22:50 Lima | **las del canal n8n.** Las que el registro no marca geobloqueadas (abiertas o sin medir) llevan el canal n8n por regla, así que n8n también las baja. La corrida diaria no las pide: de estas páginas solo tienen lector el servicio de avisos del SENAMHI y su página, y se leen de la copia del Perú. |
| 10 | Escenario de riesgo por lluvias del CENEPRED (SIGRID) → Descarga en GitHub Actions (Fetcher) | 23:37 y 12:17 Lima | **lista y ZIP vigente.** La corrida diaria pide la lista de escenarios, elige el vigente hoy (entre varios, el elaborado más recientemente) y baja su ZIP. Si no llega, usa la copia de n8n o del Perú de esa misma URL y, si tampoco, conserva el escenario publicado. |
| 11 | Escenario de riesgo por lluvias del CENEPRED (SIGRID) → Recolector n8n (nube AWS) | diario 22:50 Lima | **lista y 3 ZIP.** n8n baja la lista y, en su segunda pasada, el ZIP de los tres escenarios de número más alto (regla follow con template y order desc), con el Crawl-delay del SIGRID entre pedidos. |
| 12 | Escenario de riesgo por lluvias del CENEPRED (SIGRID) → Recolector en el Perú | diario 21:00 Lima | **lista y 3 ZIP (kit 3).** El recolector del Perú tiene la lista en su lista fija y sigue la misma regla para bajar los ZIP: un respaldo por si el SIGRID deja de responder fuera del país. |
| 13 | Medios y Estado: 89 feeds de noticias → Descarga en GitHub Actions (Fetcher) | 23:37 y 12:17 Lima, tras las fuentes oficiales | **89 feeds de noticias.** Actions lee en cada corrida los feeds del Estado, medios nacionales y regionales, radios e internacionales, uno tras otro por servidor por cortesía. Los que su robots.txt prohíbe no se piden; la única excepción de hoy son las búsquedas de Google Noticias. Los que el registro no da a Actions se leen de las copias. |
| 14 | Medios y Estado: 89 feeds de noticias → Recolector n8n (nube AWS) | diario 22:50 Lima | **copia de respaldo.** n8n baja los que el registro le asigna, que son casi todos; si uno falla desde Actions, el pipeline usa la copia más reciente. |
| 15 | Google Noticias: 64 búsquedas → Descarga en GitHub Actions (Fetcher) | como mucho cada 20 h; solo corridas de main | **lector de feeds, 1 cada 20 h.** Como su robots.txt prohíbe estos 64 feeds, Actions los pide como un lector de RSS: solo en main, sin reintento y como mucho una vez cada 20 h. Entre lecturas se repite la última. |
| 16 | robots.txt de cada servidor → Sondeo semanal de alcance | lunes 04:17 Lima | **regla más larga gana.** Cada semana el sondeo lee el robots.txt de cada servidor antes de medir. Una ruta prohibida queda como robots-disallowed y pierde sus canales, salvo los feeds reader; una que nadie pudo leer queda con robots unknown. |
| 17 | robots.txt de cada servidor → Recolector en el Perú | diario 21:00 Lima | **se respeta en vivo.** Cada noche el recolector lee el robots.txt antes de pedir. No pide una ruta prohibida, y si el robots.txt no responde no le pide nada a ese servidor. En las entidades públicas del Perú solo respeta su Crawl-delay. |
| 18 | robots.txt de cada servidor → Descarga en GitHub Actions (Fetcher) | cada corrida de observatory.yml | **lo que la sonda no leyó.** Antes del pedido directo a una URL cuyo robots.txt no leyó la sonda semanal (fuera del registro, asignada a otro canal o unknown), la corrida lo lee (15 s, un reintento ante un fallo pasajero). Si no permite la ruta, o no responde y el registro no la daba por permitida, no se pide. Save Page Now y cada GRIB de GODAS siguen la misma regla; los feeds reader no lo consultan. |
| 19 | Sondeo semanal de alcance → Armado del registro | lunes 04:17 Lima (09:17 UTC) | **mide y regenera.** El sondeo escribe reachability.json con lo medido desde Actions, el Perú y n8n, y enseguida corre build_registry para que los canales sigan las mediciones nuevas. |
| 20 | Armado del registro → Registro de fuentes (registry/) | lunes 04:17 Lima | **genera y valida.** Escribe sources.json con estado, canales y robots por URL, y en el mismo paso se rehacen los flujos de n8n/dist, que llevan una copia del registro (n8n.yml falla si no coinciden). En la rama principal, también en la corrida programada, el sondeo hace commit de los dos (si está protegida, esperan un PR); en otras ramas el resultado va a bot/registry/&lt;rama>. |
| 21 | Rama data-peru → Sondeo semanal de alcance | lunes 04:17 Lima | **lo medido desde el Perú.** El sondeo lee el index.json del Perú: el resultado de cada URL allá y sus mediciones extra. Así el registro puede confirmar un geobloqueo o una caída. |
| 22 | Rama data-n8n → Sondeo semanal de alcance | lunes 04:17 Lima | **lo medido desde n8n.** También suma el último intento de n8n en AWS como medición de la red n8n. Una copia arrastrada cuenta como su último fallo, no como medición de hoy. |
| 23 | Registro de fuentes (registry/) → Descarga en GitHub Actions (Fetcher) | cada corrida de observatory.yml | **plan de canales por URL.** En cada corrida el pipeline lee quién pide cada URL. Lo que el registro no da a Actions se lee de las copias (sin copia, se pide directo una vez), lo prohibido no se pide y los feeds reader se piden como mucho cada 20 h, solo en main. Una URL cuyo robots.txt nadie pudo leer (unknown) se lee primero de las copias y, antes de pedirla directo, se lee su robots.txt. |
| 24 | Registro de fuentes (registry/) → Recolector n8n (nube AWS) | diario 22:50 Lima | **URL del canal n8n.** Al empezar, n8n lee el registro de main en GitHub (o la copia incluida en el flujo, que el sondeo semanal regenera) y pide solo las URL asignadas a n8n. De las que tienen robots unknown lee antes el robots.txt. |
| 25 | Registro de fuentes (registry/) → Recolector en el Perú | diario 21:00 Lima | **URL peru-server y PDF.** El recolector lee el registro de GitHub con su token (o la copia del kit), suma a su lista fija las URL peru-server y sus reglas para seguir PDF, y mide hasta 60 URL unknown, suspected-geoblock o down que esta corrida no pidió. |
| 26 | Herramientas de desarrollo → Armado del registro | a mano | **fuentes verificadas al catálogo.** Una persona revisa los informes de los sondeos y agrega al código los feeds y lectores que funcionan; desde ahí entran al registro. Así se armó el catálogo del 21-10-2026. |
| 27 | Recolector en el Perú → Rama data-peru | 21:00 a 23:30 Lima | **copias, latido y mediciones.** Al terminar sube index.json, los archivos, heartbeat.json y sus mediciones a data-peru. Si nada respondió, solo sube el latido y deja intacta la última copia buena. |
| 28 | Rama data-peru → Recolector en el Perú | diario 21:00 Lima | **copia anterior.** Antes de subir, el recolector lee su copia anterior y conserva hasta 72 h las URL que esta noche fallaron, marcadas carried. |
| 29 | Recolector en el Perú → Actualización diaria (observatory.yml) | tras subir una copia (no si solo sube el latido) | **pide actualizar (enso-refresh).** Tras subir la copia envía repository_dispatch enso-refresh para que el sitio se actualice sin esperar a las 23:37. Si hay una corrida en curso, queda en cola. Viene activo en el kit. |
| 30 | Recolector n8n (nube AWS) → Rama data-n8n | diario 22:50 Lima | **commit que reemplaza la rama.** n8n sube los archivos nuevos por la API de GitHub, arma un commit sin padre y mueve data-n8n. index.json y heartbeat.json van siempre, aunque nada responda. |
| 31 | Rama data-n8n → Recolector n8n (nube AWS) | diario 22:50 Lima | **copia anterior.** Su nodo «Leer copia anterior» lee el index.json de data-n8n y conserva hasta 72 h las URL que esta noche fallaron, marcadas carried. |
| 32 | Kit y verificación del recolector → Responsable del equipo en el Perú | al fusionar en main cambios del kit, python/enso/ o el registro (el commit semanal del bot no cuenta) | **kit .zip y VERIFICAR.** La persona baja recolector-peru.zip de la versión recolector-kit y corre VERIFICAR (el informe queda en logs/ para enviarlo). El equipo no se actualiza solo: un kit nuevo se instala con ACTUALIZAR. |
| 33 | Responsable del equipo en el Perú → Recolector en el Perú |  | **instala, token y tarea.** Al ejecutar INSTALAR con el token queda registrada la tarea programada de las 21:00. El recolector le avisa en el escritorio tras 2 fallas o si el token vence en menos de 21 días. |
| 34 | Mantenedores y propietario → Responsable del equipo en el Perú |  | **token y kit.** Le dan un token de GitHub de grano fino (solo este repositorio) y el kit, y uno nuevo cuando el recolector avisa que vence. |
| 35 | Colega que opera n8n → Recolector n8n (nube AWS) |  | **importa y activa.** La persona importa n8n/dist/enso-n8n-recolector.json en su n8n, elige la credencial de GitHub y lo activa. Los nodos se regeneran con build.mjs, no se editan en n8n. |
| 36 | Mantenedores y propietario → Colega que opera n8n |  | **token de GitHub.** Le dan un token de grano fino (solo este repositorio, Contents de lectura y escritura, 1 año) para la credencial de n8n. n8n anota cuándo vence y la actualización diaria avisa desde 21 días antes (relay-token-expiring); si vence, la copia deja de subir y sale relay-n8n-stale. |
| 37 | Actualización diaria (observatory.yml) → Descarga en GitHub Actions (Fetcher) | programada 23:37 y 12:17 Lima; GitHub la atrasa horas; push a main; manual; enso-refresh; vigilante | **lanza el pipeline.** El paso «Fetch, validate and build» corre python -m enso.observatory con las copias del Perú, de n8n y de la consola de documentos, el histórico y el estado reader ya bajados, con 26 min de límite. |
| 38 | Rama data-peru → Descarga en GitHub Actions (Fetcher) | cada corrida de observatory.yml | **copia del Perú (relay-peru).** Si Actions no obtiene respuesta válida, o la URL es solo del Perú, usa la copia de data-peru: hasta 7 días de antigüedad, estado 200 y sha256 verificado. |
| 39 | Rama data-n8n → Descarga en GitHub Actions (Fetcher) | cada corrida de observatory.yml | **copia de n8n (relay-n8n).** Lo mismo con las copias de n8n, válidas hasta 72 h. Si el Perú y n8n tienen copia de la misma URL, gana la más reciente. |
| 40 | Internet Archive (Wayback) → Descarga en GitHub Actions (Fetcher) | solo si falla todo lo anterior, dentro de los 8 min oficiales | **copia archivada.** Si la URL, la réplica y las copias fallan, se usa la última copia del Wayback, con su fecha. Para el ENFEN (listado y PDF) se pide una nueva si no hay o si la que hay tiene más de un día, y robots.txt lo permite. |
| 41 | Descarga en GitHub Actions (Fetcher) → Lectura de fuentes oficiales |  | **respuesta con procedencia.** Cada respuesta llega con cuerpo, canal, URL, fecha de copia, sha256 e intentos; si todo falló, llega el error con los intentos. |
| 42 | Publicación anterior (data/ en vivo) → Lectura de fuentes oficiales | cada corrida | **último dato válido.** Se lee sources/&lt;id>.json de la publicación anterior para comparar la huella del formato. Si la fuente falla, se reutiliza ese dato con su fecha real, marcado carried. Si la fuente falla y ese archivo tampoco se pudo leer, se anota previous-unreachable: la publicación sale sin dato de la fuente. |
| 43 | Lectura de fuentes oficiales → Series, estados y señal GRD |  | **datos y comunicado.** Los datos de las 19 fuentes, frescos o arrastrados, y el último comunicado del ENFEN pasan a armar las series, el semanal y los estados oficiales. |
| 44 | Datos de referencia: lugares y umbrales → Series, estados y señal GRD |  | **umbrales GRD.** Cada indicador recibe su color GRD según expert-grd-image-v1.yaml. Un valor entre intervalos queda «sin clasificación», nunca normal, y los vientos van sin color mientras la política no los dé por confirmados. Las categorías ICEN están fijas en signals.py. |
| 45 | Series, estados y señal GRD → Escritura y validación de la publicación |  | **series, estados y señal GRD.** Las series, el semanal, los estados de ENFEN y NOAA, los eventos ICEN y la señal GRD van a series.json, weekly.json, los CSV y dashboard.json. |
| 46 | Descarga en GitHub Actions (Fetcher) → Noticias y alertas: lectura y filtro | 23:37 y 12:17 Lima, tras las fuentes oficiales | **cuerpos de los feeds.** Los feeds se bajan con dos clientes propios (normal, y de un solo intento para los reader) que comparten las copias del Perú y de n8n, pero nunca usan el Internet Archive. |
| 47 | Caché de Actions: feeds reader → Noticias y alertas: lectura y filtro | solo corridas de main | **estado reader (lee y guarda).** Al empezar se restaura cuándo se pidió cada feed reader y sus notas sin publicar. Sin caché no se piden, salvo en la primera publicación. Cada pedido se anota antes de hacerlo y el estado se guarda al final aunque la corrida falle. |
| 48 | Publicación anterior (data/ en vivo) → Noticias y alertas: lectura y filtro |  | **estado anterior de los feeds.** Se lee news/feeds.json de la publicación anterior (3 intentos): junto con la caché da la hora del último pedido de cada feed reader, para no repetirlo antes de 20 h. |
| 49 | Noticias y alertas: lectura y filtro → Histórico de noticias (solo anexar) |  | **notas nuevas ubicadas.** Las notas relevantes de hoy y las de feeds reader que aún no se publicaron, con sus peligros y su lugar, se agregan al final del histórico si su id es nuevo. |
| 50 | Publicación anterior (data/ en vivo) → Histórico de noticias (solo anexar) |  | **histórico anterior.** Se lee news/items.jsonl (hasta 3 intentos ante errores del servidor). Si llega, se completa con la copia de data-archive; si no, se rehace con ella o, sin copia, se marca restarted. |
| 51 | Rama data-archive → Histórico de noticias (solo anexar) | al inicio de cada corrida | **copia completa del histórico.** Antes del pipeline se baja sources/news/items.jsonl.gz por la API de GitHub. Con ella se agregan las notas que falten o se rehace el histórico si el sitio no lo sirvió. |
| 52 | Histórico de noticias (solo anexar) → Ubicación y correcciones de lugar |  | **todo el histórico.** El histórico entero, viejo y nuevo, se vuelve a ubicar y a corregir en bloque; el texto JSONL guardado no cambia. |
| 53 | Datos de referencia: lugares y umbrales → Ubicación y correcciones de lugar |  | **UBIGEO y límites.** Con los nombres del INEI se reconoce un lugar en el texto, y con los límites distritales del INDECI se sabe en qué distrito, provincia o departamento cae una coordenada. |
| 54 | Consola de lugares (/admin/) → Ubicación y correcciones de lugar | cada corrida, solo con DEPLOY_TARGET=cloudflare | **correcciones vigentes.** Con Cloudflare, el pipeline pide GET /api/geo/overrides (20 s de plazo) y aplica la última corrección de cada nota; en un aviso oficial, solo si la hizo una cuenta admin (si no, no se aplica y sale override-held-warning). Con GitHub Pages no hay consola y este paso no ocurre. |
| 55 | Publicación anterior (data/ en vivo) → Ubicación y correcciones de lugar |  | **correcciones anteriores.** Si la consola no está o no responde, se usan las de geo/overrides.json de la publicación anterior; si tampoco se lee, no se aplica ninguna (siguen guardadas en D1). |
| 56 | Ubicación y correcciones de lugar → Escritura y validación de la publicación |  | **notas, grupos y alertas.** Pasan el histórico tal como se guardó y, con los lugares corregidos, items.csv, los grupos de 14 días, los avisos de 7 días para feed.json (con su detalle para el mapa: zonas, distritos con quebradas, estaciones, epicentros, volcanes, focos y centros poblados) y los archivos geo/ para la consola. |
| 57 | Publicación anterior (data/ en vivo) → Escritura y validación de la publicación |  | **copias y noticias anteriores.** Si una fuente no respondió, se vuelve a publicar la copia archivada que tenía la publicación anterior. Si la lectura de noticias falló, se reusan sus news/ y geo/ con carriedFrom. Si una copia no se pudo leer, se anota archive-carry-failed y sale sin ese enlace; el comunicado y el informe olvidan además su ruta, para no buscarla en la corrida siguiente. |
| 58 | Lectura de fuentes oficiales → Registro de incidencias |  | **fallos, arrastres y formato.** Se anotan unreachable (error si la fuente es crítica), format-drift, format-changed, carried-forward y communique-unread, outlook-unread (la perspectiva del comunicado no se pudo leer) e informe-* (el informe técnico no se bajó, no se pudo leer o una parte no pasó la validación; si no responde ninguna ruta es solo una advertencia). Si el comunicado más reciente o su informe no se pueden bajar por ninguna ruta, manual-download-needed (advertencia) los lista para la consola de documentos. |
| 59 | Series, estados y señal GRD → Registro de incidencias |  | **datos vencidos y estados.** Se anotan stale-&lt;serie> y stale-weekly (dato fuera de plazo), official-overdue (no llegó el boletín previsto de NOAA o del ENFEN), newer-communique-unparsed (hay un comunicado más nuevo que no se pudo leer), status-unknown (error: no hay estado del ENFEN), informe-icen-mismatch (el ICEN del informe técnico difiere del IGP), icen-from-informe (el informe trae un mes que el IGP aún no publica) y late-&lt;dato> (pasó la fecha en que debía llegar el siguiente). |
| 60 | Rama data-peru → Registro de incidencias | cada corrida de observatory.yml | **salud de la copia del Perú.** Al empezar, el pipeline lee index.json y heartbeat.json de data-peru y anota relay-missing, relay-stale (más de 36 h), relay-sources-down, relay-goal-missed (con la causa de cada documento), relay-token-expiring o relay-kit-outdated (un kit anterior al que el sitio necesita). Así un equipo apagado se vuelve issue. |
| 61 | Rama data-n8n → Registro de incidencias | cada corrida de observatory.yml | **salud de la copia de n8n.** Lo mismo con data-n8n: relay-n8n-missing, relay-n8n-stale (más de 36 h), relay-n8n-sources-down o relay-token-expiring (la credencial de GitHub de n8n vence en menos de 21 días). Así un flujo de n8n detenido se vuelve issue. |
| 62 | Noticias y alertas: lectura y filtro → Registro de incidencias |  | **noticias e histórico.** En la etapa de noticias se anotan feeds-reader-unknown, news-degraded, news-history-missing (error si tampoco hay copia), news-history-restored, coen-feed-gap (publicaciones del COEN que ninguna copia trajo), coen-documents-failed (PDF del COEN que no se pudieron leer), withdrawn-notes-unreadable (la lista de notas retiradas no se pudo usar y se deja fuera la prensa) y site-file-large (cualquier archivo publicado desde 20 MiB). También pasan a issues. |
| 63 | Ubicación y correcciones de lugar → Registro de incidencias |  | **correcciones fallidas.** Se anotan overrides-http (la consola respondió con error), overrides-down (no respondió) y overrides-rejected (una corrección trae códigos inválidos). |
| 64 | Registro de incidencias → Escritura y validación de la publicación |  | **incidencias y salud.** Las incidencias, la peor severidad y los conteos van a run-report.json; health.json marca degraded (con error o critical) y dashboard.json guarda la peor severidad. |
| 65 | Registro de incidencias → Despliegue y verificación |  | **crítico: no se despliega.** Con --fail-on critical, si la peor severidad es critical el paso del pipeline sale con 1, el build falla y el despliegue no corre; sigue publicado el sitio anterior. |
| 66 | Escritura y validación de la publicación → Archivos publicados (data/) |  | **reemplazo atómico de data/.** Si la validación pasa (mismo publicationId en todo, series ordenadas, dashboard con official, series y grd), public/data se reemplaza de una vez por la carpeta nueva. |
| 67 | Archivos publicados (data/) → Despliegue y verificación |  | **public/ listo para probar.** Con data/ escrita, el build adapta las direcciones del sitio, corre la revisión corta en Chromium (los niveles contra una cuenta aparte) y sube el sitio; si falla uno de esos pasos, no se despliega. La suite entera corre después. |
| 68 | Despliegue y verificación → Sitio en vivo (SITE_URL) | tras cada build exitoso | **publica y verifica en vivo.** Sube todo el sitio de una vez a GitHub Pages o Cloudflare Pages, y verify_live espera hasta 10 min a que dashboard.json y manifest.json traigan el publicationId nuevo. |
| 69 | Sitio en vivo (SITE_URL) → Publicación anterior (data/ en vivo) | en la corrida siguiente | **hoy es la anterior de mañana.** Lo que el sitio sirve hoy en data/ es lo que la corrida siguiente lee con --previous para arrastrar datos y seguir el histórico. |
| 70 | Sitio en vivo (SITE_URL) → Sitio web (13 vistas) |  | **sirve páginas y datos.** El hosting entrega index.html, assets/ y data/. La página pide primero dashboard.json y luego cada archivo con el mismo publicationId. |
| 71 | Público → Sitio web (13 vistas) |  | **abre el sitio o descarga.** Cualquier persona abre la página o baja directamente los CSV y JSON de data/; desde cada dato puede ir a la fuente en vivo o a la copia archivada. |
| 72 | Actualización diaria (observatory.yml) → Job archive | cada corrida de main cuyo build pasa | **tras build exitoso en main.** El build deja el artefacto raw-sources (7 días) con las respuestas originales nuevas y el histórico de noticias; el job archive lo baja en paralelo al despliegue. |
| 73 | Job archive → Rama data-archive | tras cada build exitoso en main | **solo agrega, nunca borra.** Agrega las respuestas que no tenía, suma las notas del día y une el histórico con merge_history.py. Rechaza commits con borrados e intenta el push hasta 3 veces. |
| 74 | Archivos publicados (data/) → Issues de incidencias (incidente-datos) | al final de cada corrida, aunque falle (fuera de main, solo el plan) | **run-report a issues.** despues-de-publicar.yml baja run-report.json y abre, actualiza o cierra un issue por huella; un format-drift no lo cierra: lo comenta una vez y espera a una persona. Si build, deploy o archive fallan, abre además «La actualización diaria falló». Todo esto solo en main; en otra rama muestra lo que haría. |
| 75 | Issues de incidencias (incidente-datos) → Mantenedores y propietario |  | **avisos para revisar.** Los mantenedores ven las incidencias abiertas con la etiqueta incidente-datos; se cierran solas cuando el problema deja de aparecer, salvo un format-drift: ese lo cierra una persona después de revisar que los valores publicados sean coherentes. |
| 76 | Sitio en vivo (SITE_URL) → Vigilante de GitHub (watchdog.yml) | 19:17, 01:17, 07:17 y 13:17 Lima | **lee dashboard.json.** Cada 6 horas pide data/dashboard.json sin caché y calcula la edad de la publicación con generatedAt. Aparte pide /api/tablero/salud, que dice hace cuántas horas llegaron el último documento externo del Tablero y el último cálculo de tormentas. |
| 77 | Vigilante de GitHub (watchdog.yml) → Actualización diaria (observatory.yml) | solo si el sitio está atrasado | **relanza si pasa 30 h.** Si la publicación tiene más de 30 h o no se puede leer, lanza la actualización diaria en main, salvo que haya una corrida de main en curso o una lanzada a mano o por él en las últimas 6 h. |
| 78 | Vigilante de GitHub (watchdog.yml) → Issues de incidencias (incidente-datos) | si hay atraso, silencio, un flujo que falla o recuperación | **issues del vigilante.** Abre o comenta «El sitio publicado está desactualizado» con la acción tomada y lo cierra cuando el sitio vuelve a estar al día. Con un recolector callado más de 36 h abre «… no da señales (&lt;rama>)», lo recuerda una vez al día y lo cierra cuando vuelve a latir. Abre también uno por cada flujo programado que falla o deja de correr, y los del Tablero (sin datos externos, tormentas y lista de dengue). Si sus issues cambiaron, tools.alert_email manda el correo. |
| 79 | Rama data-peru → Vigilante de GitHub (watchdog.yml) | 19:17, 01:17, 07:17 y 13:17 Lima | **latido del Perú.** Cada 6 horas el vigilante lee heartbeat.json de data-peru por la API de GitHub. Más de 36 h sin latido es un recolector callado, aunque el flujo diario esté fallando y no llegue a sincronizar sus incidencias. Si la rama no existe, no se revisa. |
| 80 | Rama data-n8n → Vigilante de GitHub (watchdog.yml) | 19:17, 01:17, 07:17 y 13:17 Lima | **latido de n8n.** Lo mismo con heartbeat.json de data-n8n: así se ve un flujo de n8n detenido aunque la actualización diaria no corra. |
| 81 | Vigilante de GitHub (watchdog.yml) → Sondeo semanal de alcance | si no hubo sondeo bueno en 8 días | **relanza el sondeo.** Si probe-sources.yml no tiene una corrida buena en la rama principal en 8 días (GitHub puede saltarse una programada), lo relanza, como mucho una vez al día y sin abrir issue. Sin sondeo, las URL nuevas quedan unknown y los canales no siguen a los servidores que dejan de responder. |
| 82 | Sitio en vivo (SITE_URL) → Vigilante n8n (fuera de GitHub) | cada 6 h (intervalo de n8n) | **lee manifest.json.** Cada 6 horas, desde fuera de GitHub, n8n pide data/manifest.json y revisa que generatedAt tenga menos de 30 h. |
| 83 | Vigilante n8n (fuera de GitHub) → Colega que opera n8n |  | **Error workflow, si lo hay.** Si el colega configuró un Error workflow en n8n (por ejemplo, un correo), una ejecución fallida lo dispara. Sirve aunque GitHub haya apagado sus flujos programados. |
| 84 | Archivos publicados (data/) → Consola de lugares (/admin/) | al abrir la consola | **notas por revisar.** La consola carga data/geo/items.json (hasta 4000 notas de 120 días) y ubigeo.json para sus selectores; la API también usa ubigeo.json para rechazar códigos desconocidos, y geo/official.json para saber qué notas son avisos oficiales. |
| 85 | Mantenedores y propietario → Revisores de lugares |  | **cuentas de revisor.** tools.geo_users crea usuario y clave para cada revisor; el propietario carga el secreto GEO_USERS y vincula la base D1 GEO_DB en Cloudflare. |
| 86 | Revisores de lugares → Consola de lugares (/admin/) |  | **corrigen lugares.** Con su usuario fijan, confirman o marcan como nacional o «no es del Perú» cada nota. El de un aviso oficial solo lo cambia la cuenta admin. Cada cambio es una fila nueva en la base D1 y se aplica en la siguiente corrida (la de 23:37 u otra antes). |
| 87 | Mantenedores y propietario → Actualización diaria (observatory.yml) | al fusionar o a mano | **fusión en main o a mano.** Cada push a main publica enseguida (salvo cambios solo en .md o docs/). También se puede lanzar a mano y elegir si se piden copias nuevas al Internet Archive. |
| 88 | Mantenedores y propietario → Herramientas de desarrollo |  | **PR, ramas claude/** o a mano.** ci.yml corre en cada PR, también en borrador, y no en un push sin PR; n8n.yml, en los PR que cambian n8n/; revision-ia.yml comenta los PR de los colaboradores de su lista. Sondeos y capturas: a mano o al cambiar su herramienta en claude/** con «[medir]» en el mensaje del commit. Sus resultados se traen a mano de las ramas bot/. |
| 89 | Archivos publicados (data/) → Consola de documentos (/admin/documentos.html) | al abrir la consola | **documentos pendientes.** La consola muestra data/manual-needed.json: cada documento que la corrida no pudo bajar, con los enlaces para abrirlo en un navegador, el motivo y, si una copia subida no sirvió, por qué. |
| 90 | Mantenedores y propietario → Consola de documentos (/admin/documentos.html) |  | **bajan y suben el PDF.** Con el issue manual-download-needed, un administrador abre el documento en su navegador, pasa la verificación humana él mismo (el sistema nunca la evade), guarda el PDF y lo sube. |
| 91 | Consola de documentos (/admin/documentos.html) → Rama data-manual | en cada subida | **commit con el PDF.** Blob del PDF en flujo, árbol con index.json nuevo, commit y avance de la rama sin forzar; si otra subida la movió, se rehace sobre la nueva punta, hasta 3 intentos en total. |
| 92 | Consola de documentos (/admin/documentos.html) → Actualización diaria (observatory.yml) | en cada subida | **pide actualizar (enso-refresh).** Tras guardar el PDF, la API manda repository_dispatch enso-refresh: la actualización empieza al momento en vez de esperar a las 23:37. |
| 93 | Rama data-manual → Descarga en GitHub Actions (Fetcher) | cada corrida de observatory.yml | **copia subida (relay-manual).** El pipeline la busca con la misma URL que el documento (o manual://enfen-informe/&lt;id> si no se conoce). Se valida como cualquier otra copia: otro número u otro periodo no se publica y el documento sigue pendiente con el motivo. |
| 94 | Lectura de fuentes oficiales → Extractor de informes n8n (opcional) | solo cuando el lector fijo falla | **texto sin leer (opcional).** Solo si el lector fijo falla (el informe técnico cambió de formato o la perspectiva del comunicado no se pudo leer) y está el secreto ENSO_LLM_EXTRACT_URL: el pipeline manda kind, el esquema y el texto (hasta 120 000 caracteres) con el token ENSO_LLM_EXTRACT_TOKEN. Del informe, el mismo PDF no se vuelve a consultar si el modelo ya respondió. |
| 95 | Extractor de informes n8n (opcional) → Lectura de fuentes oficiales |  | **propuesta para revisión.** La respuesta se vuelve a validar con el esquema y queda como propuesta, con sus errores de esquema, en informe.review u outlookReview de dashboard.json. Nunca reemplaza un dato ni se publica como tal, y el sitio no la muestra. Si el flujo no responde, se anota llm-extract-unavailable. |
| 96 | Colega que opera n8n → Extractor de informes n8n (opcional) |  | **importa y crea credenciales.** Si se usa, la persona importa n8n/dist/enso-n8n-extractor.json, crea las credenciales «Token del extractor ENSO» y «OpenAI ENSO (n8n)» y lo activa; su Production URL y el token van a los secretos ENSO_LLM_EXTRACT_URL y ENSO_LLM_EXTRACT_TOKEN del repositorio. |
| 97 | Rama data-manual → Registro de incidencias | cada corrida de observatory.yml | **salud de la copia subida.** Al empezar, el pipeline abre la rama data-manual: si existe y no se pudo bajar o leer, anota manual-unreadable (advertencia) y las subidas no se usan en esta corrida; si la leyó, manual-ok (info). Que la rama no exista no se anota. |
| 98 | Rama data-peru → Noticias y alertas: lectura y filtro | cada corrida de observatory.yml | **avisos del SENAMHI y del COEN.** De la copia del Perú salen la lista de avisos meteorológicos del SENAMHI (número, nivel, inicio y fin: anexo A12), los feeds del COEN con sus páginas anteriores, hasta 72 h atrás, y el PDF de cada publicación. También las copias de los feeds que no responden a Actions. El sitio publica la copia de la lista y cada nivel la enlaza. |
| 99 | Archivos de desastres pasados (66 fuentes) → Cosecha del catálogo histórico (memoria-cosecha.yml) |  | **descargas largas, con pausa.** Con al menos 5 s entre pedidos a cada servidor (o su Crawl-delay, si es mayor) y respetando su robots.txt, salvo los Disallow de las instituciones públicas peruanas, que autorizaron la descarga. Nunca se salta una verificación antirobots, un muro de pago ni un inicio de sesión. |
| 100 | Cosecha del catálogo histórico (memoria-cosecha.yml) → Catálogo histórico e indicadores (build_historico) |  | **lo bajado, desde la caché.** Cuando no falta ninguna fuente, build_historico --sin-red --parcial lee los archivos de la caché, compara su SHA-256 con el manifiesto y anota en el PR qué cambió en cada fuente. |
| 101 | Catálogo histórico e indicadores (build_historico) → Despliegue y verificación |  | **catálogo por PR a main.** El PR de la cosecha cambia public/assets/historico/ y data/historico/; al fusionarlo, el despliegue lo publica y la vista Memoria de desastres lo lee (historico.js). |
| 102 | Mantenedores y propietario → Cosecha del catálogo histórico (memoria-cosecha.yml) |  | **revisan y fusionan el PR del catálogo.** Una persona revisa la tabla de cambios por fuente del PR antes de fusionarlo. También puede pedir a mano «reconstruir» (PR con lo bajado hasta ahora) o «renovar» (cosecha nueva desde cero). |
| 103 | Noticias y alertas: lectura y filtro → Nivel y zonas de los avisos |  | **avisos de 7 días.** Los avisos de peligro ya leídos, filtrados y ubicados, con su vigencia. Los mensajes de Telegram y los boletines del COEN que repiten un aviso de la lista del SENAMHI se pliegan aquí dentro de ese aviso. |
| 104 | Alertas oficiales de peligros (15 fuentes) → Nivel y zonas de los avisos | en cada corrida, después de las noticias | **mapas diarios del aviso (IDESEP).** Por cada aviso con número, la corrida pide en vivo al GeoServer del SENAMHI sus mapas diarios (g_aviso:view_aviso): primero sin geometría, para saber sus días y niveles, y luego los polígonos de los niveles 2 a 4 de cada día. También prueba los números siguientes al último conocido: así aparece un aviso emitido después de la copia de anoche. |
| 105 | Datos de referencia: lugares y umbrales → Nivel y zonas de los avisos |  | **límites distritales.** Los polígonos de los 1891 distritos del INDECI, pasados a una grilla de 0,02°, para medir qué parte de cada distrito cubre cada nivel. |
| 106 | Nivel y zonas de los avisos → Escritura y validación de la publicación |  | **nivel, zonas y su base.** Cada aviso sale en feed.json con el nivel de la institución, la base que lo justifica (capa y número del aviso), las zonas por distrito y día (detail.zones) y, en el grupo, de dónde salieron (zonesFrom). |
| 107 | Nivel y zonas de los avisos → Registro de incidencias |  | **mapa gris y mapas ilegibles.** Anota senamhi-avisos-unread, -stale y -partial (la lista de avisos no se leyó, es vieja o vino incompleta), idesep-unread (mapas que no se leyeron o no son del aviso), idesep-level-vocab (un nivel fuera de la escala) y alert-map-grey (lo que ve quien abre el sitio: la mitad o más de los avisos sin color). |
| 108 | Escritura y validación de la publicación → Boletín de eventos El Niño |  | **lo publicado de hoy.** feed.json, el estado oficial del ENFEN y el escenario del CENEPRED, y el boletín anterior de la publicación en vivo para comparar. |
| 109 | Boletín de eventos El Niño → Archivos publicados (data/) |  | **boletín, correo, imagen y Atom.** boletin.json, boletin-correo.html, boletin.png, boletin-compartir.html, boletin.xml y csv/boletin-*.csv entran en la misma carpeta, con el mismo publicationId. |
| 110 | Archivos publicados (data/) → Correo del boletín (n8n y Gmail) | cada hora; resumen a las 07:00 Lima | **boletin.json del sitio.** n8n no lee ninguna fuente: solo el boletín ya publicado, así no depende de los geobloqueos. |
| 111 | Suscripción al boletín (/api/boletin/*) → Correo del boletín (n8n y Gmail) |  | **lista y pedido de confirmación.** El flujo del boletín pide /api/boletin/lista con su token y recibe las suscripciones confirmadas con su frecuencia, sus departamentos y su enlace de baja; para una suscripción nueva, el sitio llama al webhook del flujo de confirmación. |
| 112 | Correo del boletín (n8n y Gmail) → Público |  | **correo por Gmail.** Cada suscriptor recibe solo lo que pidió (todo, importantes, diario o semanal, y sus departamentos), sin repetir lo que ya le llegó. |
| 113 | Público → Suscripción al boletín (/api/boletin/*) |  | **se suscribe o se da de baja.** Desde la pestaña Boletín: correo, frecuencia y departamentos; nada se activa hasta pulsar Confirmar en el correo. Al darse de baja se borra la fila con su correo. |
| 114 | Sitio web (13 vistas) → Analítica anónima (/api/ab y /api/uso) |  | **avisos anónimos al salir.** Un aviso por experimento (/api/ab/e) y un resumen de la visita (/api/uso/e) al ocultarse la página; contadores por día, sin IP ni identificadores. |
| 115 | Analítica anónima (/api/ab y /api/uso) → Sitio web (13 vistas) |  | **versión por omisión.** /api/ab/defaults (una hora en el borde) da la ganadora de cada experimento o ninguna; el navegador la pide una vez al día y nunca espera más de 1,2 s. |
| 116 | Rama data-archive → Auditoría semanal de deriva (drift-audit.yml) | lunes 05:43 Lima | **copias crudas de la semana.** La auditoría baja data-archive con la historia de 12 días y relee cada copia con el código de hoy, ordenada por la hora del commit que la agregó. |
| 117 | Auditoría semanal de deriva (drift-audit.yml) → Issues de incidencias (incidente-datos) |  | **hallazgos nuevos.** Abre o comenta «[datos] La auditoría semanal de deriva encontró algo» (incidente-datos) con la lista; lo revisado se agrega a drift_audit_known.json. |
| 118 | Colega que opera n8n → Relojes del Tablero (n8n y Cloudflare) |  | **importa y activa el reloj.** La persona importa n8n/dist/enso-n8n-reloj.json, elige la misma credencial de GitHub del recolector, lo prueba una vez y lo activa. |
| 119 | Relojes del Tablero (n8n y Cloudflare) → Robot del Tablero: lo de hoy | minuto 7 de cada hora | **pide lo de hoy.** Manda repository_dispatch enso-tablero. Si el Tablero recibió un documento hace menos de 45 minutos, la corrida termina sin leer ninguna fuente. |
| 120 | Relojes del Tablero (n8n y Cloudflare) → Lo que viene: lluvia, ríos, deslizamientos y dengue | 04:40, 06:25, 16:40 y 18:25 Lima | **pide lo que viene.** Manda repository_dispatch enso-prospectiva cuando el ECMWF termina de publicar cada corrida. El dengue sigue solo con los turnos de GitHub. |
| 121 | Fuentes del Tablero → Robot del Tablero: lo de hoy | en cada corrida del robot | **lo que dicen hoy.** El robot pide cada fuente con su propio lector. Un nivel que no está en la escala conocida no se adivina: ese dato queda sin mostrar y se dice por qué. |
| 122 | Fuentes del Tablero → Recolector en el Perú | cada noche, a las 21:00 de Lima | **archivo del SINADEF.** El Minsa no responde fuera del Perú. El equipo cuenta las muertes por mes y departamento mientras baja el archivo y no guarda ninguna línea: cada una es de una persona. |
| 123 | Rama data-peru → Robot del Tablero: lo de hoy | mira el índice cada 6 horas | **totales de muertes.** El robot lee de la rama los totales del SINADEF y compara el último mes cerrado con el mismo mes del año anterior. Son muertes por cualquier causa: van sin nivel ni color, y una cuenta que no es creíble no se publica. |
| 124 | Sitio en vivo (SITE_URL) → Robot del Tablero: lo de hoy | en cada corrida del robot | **ENFEN y titulares.** El estado del ENFEN y los titulares agrupados se toman de lo que este sitio ya publicó, para que el Tablero y el sitio no digan dos cosas. |
| 125 | Fuentes del Tablero → Lo que viene: lluvia, ríos, deslizamientos y dengue | lluvia 4 veces al día; dengue 2 | **ECMWF, SONICS, SILVIA y sala del CDC.** Las corridas nuevas del ECMWF y los modelos del SENAMHI cuatro veces al día, y la sala diaria de dengue dos veces al día. |
| 126 | Lo que viene: lluvia, ríos, deslizamientos y dengue → Ramas data-ecmwf y data-dengue | en cada corrida | **corridas y listas selladas.** Cada corrida y cada lista se guarda como salió, para medir después cuánto acertó. La corrida siguiente lee de ahí lo anterior. |
| 127 | Ramas data-ecmwf y data-dengue → Despliegue y verificación | cada corrida de observatory.yml | **listas de dengue.** Cada publicación copia las dos listas de dengue a tablero/dengue/, donde las lee la página pública. Si no están o no se pueden leer, el sitio sale sin ellas y la página dice que no pudo abrirlas. |
| 128 | Sitio en vivo (SITE_URL) → Pantallas del Tablero (/tablero/) | al abrir la página | **dengue, sin cuenta; avisos y series, con sesión.** La página pública del dengue pide al sitio lista.json, el mapa del país y los límites de los distritos, sin pasar por la API. «Lo que viene» pide resumen.json para su línea. Con sesión, «Indicadores» y la cabecera piden otros cuatro documentos públicos: feed.json (los avisos, cada 10 minutos), boletin.json, dashboard.json y el resumen de la Memoria. |
| 129 | Robot del Tablero: lo de hoy → API del Tablero (/api/tablero/*) | en cada corrida del robot | **documento de hoy, con token.** Solo entra si es más nuevo que el último y tiene la forma mínima: un robot roto no reemplaza al último documento bueno. |
| 130 | Lo que viene: lluvia, ríos, deslizamientos y dengue → API del Tablero (/api/tablero/*) | 4 veces al día | **lo que viene, con token.** El documento de lluvia, ríos y deslizamientos de los próximos días. |
| 131 | API del Tablero (/api/tablero/*) → Pantallas del Tablero (/tablero/) | estado, cada minuto; tormentas, cuando toca un cálculo nuevo | **estado y ayer, con sesión; tormentas, sin cuenta.** Lo que dicen las instituciones, lo que viene y lo que carga cada área salen solo con sesión; si nada cambió desde el pedido anterior, responde solo que no hay cambios. El último cálculo de tormentas lo lee cualquiera. |
| 132 | Consola del Tablero (/admin/tablero.html) → API del Tablero (/api/tablero/*) |  | **registros de cada área.** Cada envío dice qué revisión vio la persona. Si otra guardó antes, no se guarda nada hasta que elija. |
| 133 | Áreas que usan el Tablero → Consola del Tablero (/admin/tablero.html) |  | **cargan su parte.** Cada área entra con su cuenta y carga lo suyo; lo que nadie reportó sale como faltante. |
| 134 | Pantallas del Tablero (/tablero/) → Áreas que usan el Tablero |  | **qué pasa y qué no cuadra.** Las pantallas dicen qué dicen las instituciones, cómo está lo propio y qué verificar. |
| 135 | Público → Pantallas del Tablero (/tablero/) |  | **lee tormentas y dengue.** Cualquiera abre las dos páginas desde «Ver los datos públicos», sin cuenta, y no ve nada de lo que cargan las áreas. Son pronósticos propios, no avisos oficiales. La de tormentas es experimental y, sin un cálculo vigente, dice que no se sabe si hay tormentas. |
| 136 | API del Tablero (/api/tablero/*) → Vigilante de GitHub (watchdog.yml) | cada 6 h y tras cada envío | **horas sin documento nuevo.** /api/tablero/salud dice hace cuántas horas llegó el último documento de cada tipo. Con más de 3 horas sin uno externo, o más de 24 sin un cálculo de tormentas después del primero, se abre una incidencia, que se cierra sola cuando llega otro. Del último cálculo de tormentas se mira también si está completo y cuánto acierta. |
| 137 | Fuentes del Tablero → Tormentas: lluvia fuerte en las próximas 6 horas | cada 15 minutos | **GOES-19, GFS e IFS.** Las imágenes de lluvia de la última hora y la corrida más nueva que sirva de cada modelo del tiempo. Lo que ya está en el disco no se baja otra vez. |
| 138 | Tormentas: lluvia fuerte en las próximas 6 horas → API del Tablero (/api/tablero/*) | con cada imagen nueva | **tormentas, con su propio token.** Ese token solo abre la entrada de las tormentas. La API guarda únicamente el último documento, y es el que la página #/publico/tormentas muestra sin pedir cuenta. |

</details>

<details><summary>Las 67 cajas del diagrama completo, en texto</summary>

**1 · Fuentes**

| Caja | Qué es y qué hace | Detalle |
|---|---|---|
| **ENFEN e IGP: fuentes oficiales del Perú** | El comunicado oficial del ENFEN (portal y su réplica en la DHN de la Marina), que trae el estado de alerta El Niño o La Niña Costero, y el ICEN mensual del IGP. | 3 URL del ENFEN: wp-json y /comunicados/ las pide Actions directo (en octubre de 2026 su DNS no resolvía desde EE. UU.) y el Perú guarda copia cada noche; si el registro vuelve a darlas al Perú, se lee primero esa copia y sin ella Actions hace un solo intento. Los PDF de la réplica de la DHN piden verificación humana a los servidores (su listado responde): se anota y nunca se evade. El repositorio del IMARPE (DSpace, /server/api) recibe cada comunicado e informe técnico unos 3 días después: es la ruta oficial sin verificación humana (feeds/imarpe_repo.py). gob.pe, donde el SENAMHI publica el mismo PDF del comunicado y del informe el mismo día en un CDN público, es la ruta directa que Actions sí alcanza (feeds/gobpe_enfen.py, registro gobpe-senamhi-enfen); si ningún listado responde en vivo y la copia del Perú tiene más de 36 h, queda listing-stale. Sus búsquedas están en el registro (imarpe-repositorio-enfen e -bsobp) y van por los canales que les da, nunca por n8n, que no verifica su certificado; los paquetes y PDF que encuentran se piden directo, tras leer su robots.txt, y cuando Actions no alcanza el servidor (lo mide la sonda de cada lunes) se leen de la copia del Perú, que los guarda con las mismas URL (kit 2). El listado de informes técnicos y su réplica en la DHN también están en el registro (enfen-informes). Por la misma API se lee cada domingo el boletín semanal del IMARPE (BS-OBP: anomalía subsuperficial frente a Paita y Chicama, con su cita; feeds/imarpe_bsobp.py → imarpe-bsobp.json). La API se quedó en el N° 13-2026 (desde el 14 el ENFEN publica solo el PDF en el listado): su entrada es apenas un candidato, se contrasta con el listado del portal o de la DHN y se sondean los números siguientes al último conocido mientras aparezcan (hasta 6; dos ausencias seguidas cortan). ICEN: solo por http; por https no responde desde ninguna red. Se piden primero (OFFICIAL_FIRST). Solo el ENFEN usa Save Page Now, y solo si robots.txt lo permite. |
| **NOAA (CPC y PSL)** | 17 productos de NOAA: OISST semanal y mensual, RONI, ONI, SOI, presión en Tahití y Darwin, vientos a 850 hPa, contenido de calor, D20 calculado de GODAS y la discusión ENSO en HTML (CPC), y ERSSTv6 Niño 1+2 y 3.4 (PSL). | Críticos: cpc-wksst, cpc-roni y cpc-ensodisc. Si uno falla y no hay dato anterior, la corrida termina en critical y no se despliega. cpc-godas-d20 va solo por actions (el registro se lo fija porque tiene su propia descarga): pide por rangos los GRIB mensuales de GODAS, con la misma regla de robots.txt que los demás pedidos directos (el directorio y cada GRIB), y no tiene copia de n8n, del Perú ni del Internet Archive; si CPC no responde se mantiene el dato anterior o el histórico python/enso/data/godas-d20.json. |
| **Alertas oficiales de peligros (15 fuentes)** | Avisos del SENAMHI (su lista de avisos meteorológicos, Telegram y 4 capas de su GeoServer IDESEP: quebradas, ríos, lluvias e incendios, con GEOSINPAD de respaldo), reportes y boletines del COEN del INDECI, focos de calor de NASA FIRMS, sismos del USGS, boletines de la DHN, mensajes del PTWC y alertas volcánicas del IGP (CENVUL). | Son 15 de los 168 feeds (los que tienen covers): indeci-coen, indeci-coen-boletines, senamhi-quebradas, senamhi-hidrologicos, senamhi-incendios, senamhi-lluvias, senamhi-telegram, firms-focos, usgs-sismos, dhn-tsunamis, dhn-avisos, ptwc-mensajes, ptwc-wepa40, igp-cenvul-boletines, igp-cenvul-alertas. Las piden los canales que les da el registro. El portal del COEN no responde fuera del Perú desde el 21-12-2026: sus dos feeds, sus páginas y sus PDF llegan solo en la copia del recolector del Perú. Las cuatro capas se piden primero al GeoServer del SENAMHI, que responde fuera del Perú, y si no responde a su copia en GEOSINPAD del INDECI, que hoy solo responde desde el Perú (Feed.alt; el estado guarda primaryError, para que la falla del principal no se calle). Los avisos meteorológicos del SENAMHI salen además de su propia lista, que no es un feed: el servicio de su aplicación, que solo responde desde el Perú y llega en la copia de data-peru; sus zonas por distrito y día salen de la capa g_aviso:view_aviso del GeoServer (anexo A12). Se omiten los simulacros de la DHN y del COEN. Los PDF de boletines de la DHN tienen verificación antirobots y no se piden. |
| **Páginas del Estado que guarda el Perú** | Web del SENAMHI, su servicio de avisos, el GeoServer IDESEP, el SNIRH de la ANA, dos páginas del IMARPE y el catálogo del CENEPRED. De ellas el pipeline lee la lista de avisos meteorológicos del SENAMHI (anexo A12); las demás se guardan como archivo. | 14 URL de la lista fija del recolector del Perú. Las que el registro marca geobloqueadas o sospechosas (peru-server) solo las baja el Perú; las abiertas o sin medir llevan también el canal n8n y n8n las baja. Cuáles son hoy lo dice registry/sources.json. La lista de avisos sale del servicio que usa la aplicación del SENAMHI (servicios.senamhi.gob.pe/api/risks/weather-warnings), que solo responde desde el Perú: el recolector la copia cada noche y enso/senamhi_api.py la lee. Con el secreto SENAMHI_API_KEY se pide antes, en vivo, a la API de interoperabilidad; hoy producción usa la copia del Perú. La página ?p=aviso-meteorologico (enso/senamhi_avisos.py) queda de último respaldo: desde el 17-12-2026 es una aplicación sin filas en el HTML. Sin lista, el pipeline anota senamhi-avisos-unread, y con una copia de más de 36 h, senamhi-avisos-stale. Las demás no tienen lector y la corrida diaria no las pide; el sondeo semanal sí las mide. Lo que robots.txt prohibía se vuelve a comprobar cada noche (robots_recheck). |
| **Escenario de riesgo por lluvias del CENEPRED (SIGRID)** | La lista pública de escenarios trimestrales del SIGRID y, de cada uno, un ZIP con dos libros de Excel: el nivel de riesgo por huaicos y por inundaciones de cada distrito y lo expuesto en sus áreas de mayor susceptibilidad. | Página https://sigrid.cenepred.gob.pe/sigridv3/escenarios, sin inicio de sesión. La lista (escenario-trimestral/data-mm, JSON) no viene ordenada; el ZIP es storage/escenario_trimestral/&lt;número>_tabla.zip. Actions pide la lista y el ZIP del escenario vigente hoy (dos pedidos, con el Crawl-delay de 5 s del SIGRID); n8n y el Perú bajan la lista y, por la regla follow con template del registro, el ZIP de los 3 escenarios de número más alto. robots.txt prohíbe /sigridv3/storage/: se pide igual por ser una entidad pública del Perú (decisión del 26 de octubre de 2026). Los servicios /arcgis/ piden token (499) y no se usan. |
| **Medios y Estado: 89 feeds de noticias** | Feeds RSS del Estado (33, sobre todo búsquedas en gob.pe), medios nacionales (13), medios regionales de 19 departamentos (27), radios (11, 1 de RPP) e internacionales (5). | Medios generales (Andina incluida): la nota cuenta si habla del ENSO o trae el peligro en el titular. Medios locales, del Estado y feeds de peligros del Perú: basta un peligro. Feeds temáticos del mundo: si no tratan del ENSO, solo si nombran al Perú. Si su robots.txt lo prohíbe (lo dice el registro), un feed queda sin canales, salvo las búsquedas de Google Noticias, que se leen como lo hace un lector de feeds, solo desde Actions (caja aparte). La misma excepción cubre a Noticias ONU y Sin Rodeos si el registro da su feed por prohibido; hoy el de Noticias ONU llega por n8n y el de Sin Rodeos no se lee. El robots.txt de gob.pe solo prohíbe /admin/ y las URL con sheet=. |
| **Google Noticias: 64 búsquedas** | Búsquedas RSS por departamento (25), nacionales (2), mundial (1) y de medios sin feed propio (36, como El Peruano, Radio Nacional, TV Perú o las 26 secciones de RPP, que retiró sus feeds el 18-12-2026). _como mucho cada 20 h._ | El robots.txt de news.google.com prohíbe estos feeds. Desde la decisión del 21-10-2026 se leen como un lector de feeds: solo en corridas de main con --reader-state, un intento y como mucho una vez cada 20 h. n8n y el Perú no los piden. |
| **robots.txt de cada servidor** | Las reglas que cada sitio publica para los robots. El observatorio las lee según la RFC 9309 y no pide lo que prohíben, salvo las búsquedas de Google Noticias, que lee como lector de feeds, cada 20 h o más, y los servidores de entidades públicas del Perú (.gob.pe, .mil.pe), cuya información es pública: allí solo respeta su Crawl-delay. | Gana la regla más larga y un empate lo gana Allow. Los leen en vivo el sondeo semanal, el recolector del Perú, la escalera de extracción, la corrida diaria y n8n (estos dos, solo para lo que la sonda no leyó). Un 4xx salvo 429 cuenta como «todo permitido» (RFC 9309), aunque la página de error traiga un formulario con reCAPTCHA, salvo una página de verificación con 401, 403 o 407. Un 429, un 5xx, la falta de respuesta (15 s) o una verificación antirobots en su lugar lo dejan sin leer: no se le pide nada a ese servidor, salvo que sea de una entidad pública del Perú. Una verificación que aparezca después se anota y nunca se evade. El registro guarda por URL lo que se sabe (allowed, disallowed o unknown); n8n no pide lo disallowed y lee el robots.txt de lo unknown antes de pedirlo. |
| **Archivos de desastres pasados (66 fuentes)** | DesInventar, el SINPAD y los reportes del COEN del INDECI, el IDMC, El Peruano, el INGEMMET, el IGP, la ANA, la Cruz Roja, 44 medios en línea y periódicos antiguos digitalizados, más registros curados de estudios históricos. | La lista está en data/historico/fuentes.json: URL, licencia, cobertura, lector y forma de descarga de cada una, y el SHA-256 de lo bajado. Los servidores del Estado peruano que solo responden desde el Perú (Biblioteca Nacional, BVPAD del INDECI, SPIJ, Contraloría) están en el registro y se miden desde el recolector del Perú hasta que tengan un script de cosecha. |
| **Fuentes del Tablero** | Lo que el Tablero lee por su cuenta: avisos, umbrales de lluvia, ríos, embalses y quebradas del SENAMHI; vías del MTC; cortes de agua de la SUNASS; combustible del MINEM; medicinas de la Contraloría; precios del INEI; dengue y boletines de salud del CDC; mercado del MIDAGRI; conflictos y protestas de la Defensoría; muertes por toda causa del SINADEF (Minsa); los modelos del ECMWF y del SENAMHI (SONICS y SILVIA); y, para las tormentas, la lluvia del satélite GOES-19 y el modelo GFS, de la NOAA, y el modelo IFS del ECMWF. | Responden desde GitHub Actions, salvo el archivo del SINADEF, que solo responde desde el Perú: el recolector cuenta allá sus líneas y sube solo totales por mes y departamento. Las de tormentas (GOES-19, GFS e IFS) son archivos públicos en la nube, sin cuenta, y las lee el equipo que calcula las tormentas, no GitHub. Lo que no responde fuera del Perú (el balance de daños del INDECI) o no tiene lector (las camas de SUSALUD) queda como registro manual en la consola del Tablero. El detalle de cada corte de agua y el reporte de vías de la noche salen de dos tablas que el equipo deja en las ramas data-cortes-agua y data-vias-mtc; si faltan, el corte sale con su departamento y las vías, del libro de Excel de la mañana. El estado del ENFEN y los titulares salen de la publicación de este mismo sitio. Un 403 o una verificación no se rodea: la fuente pasa a registro manual. |
| **Armado del registro** | Junta los catálogos del código (168 feeds, 19 fuentes ENSO, 4 listados de documentos, el escenario del CENEPRED, los daños del SINPAD, 17 servidores con archivos de desastres y 14 páginas del Perú: 224 fuentes) con las mediciones y decide el estado y los canales de cada URL. | Los 4 listados son del ENFEN, del IMARPE y de gob.pe; la capa de daños del SINPAD y los 17 servidores solo se miden, aún sin lector. Regla: peru-server si y solo si la URL está geobloqueada o lo parece; sin canales si robots.txt la prohíbe, salvo los feeds reader (solo actions, cada 20 h o más); en lo demás, actions y n8n, menos la red que no responde cuando la otra sí. Una fuente con n8n: false no va por n8n (las búsquedas del repositorio del IMARPE: n8n no verifica su certificado) y una con only_channels se limita a esos canales (GODAS, solo actions). Por URL anota también lo que se sabe de su robots.txt: allowed, disallowed o unknown (nadie pudo leerlo). En la red de Actions cuenta la medición del sondeo semanal desde Actions (github-actions) si la hay (la corrida diaria no cambia el registro), y una medición de más de 45 días no cuenta si su red tiene otra más reciente (contados desde la medición más reciente, no desde el reloj). tools.build_registry --check falla si el archivo no está al día y una prueba lo exige. |

**2 · Recolectores**

| Caja | Qué es y qué hace | Detalle |
|---|---|---|
| **Registro de fuentes (registry/)** | Lista única de qué se descarga y quién lo pide: sources.json da el canal de cada URL (Actions, n8n o Perú) y reachability.json guarda las mediciones de alcance. _lo regenera el sondeo de cada lunes._ | Por URL: estado (open, robots-disallowed, suspected-geoblock, geoblocked, unknown o down), canales, lo que se sabe de su robots.txt (allowed, disallowed o unknown) y, en los feeds de noticias que robots.txt prohíbe, la marca reader. No guarda la hora, el tiempo ni el tamaño de cada medición (siguen en reachability.json): solo cambia cuando cambia el alcance. Los números al día salen del propio sources.json (by_url de cada fuente) y las mediciones están en reachability.json; el estado de cada fuente en la última publicación lo muestra el sitio en Metodología («Estado de las fuentes») y en Noticias («Estado de los feeds en esta publicación»). |
| **Recolector en el Perú** | Programa en una computadora dentro del Perú que cada noche baja lo que no responde fuera del país (SENAMHI, ANA y el COEN del INDECI con sus PDF) y una copia propia del portal del ENFEN y del ICEN, y lo sube a la rama data-peru. _21:00 Lima; reintentos hasta las 23:30._ | Tarea programada (Windows, macOS o Linux): 21:00 Lima, reintentos cada 30 min hasta las 23:30 y al encender; solo recolecta si falta la copia de esa noche. Baja las 21 URL de su lista fija más las peru-server del registro que no estén en ella (30 en total con el registro del 24-12-2026), y los PDF del ENFEN (comunicados y los dos últimos informes técnicos, hasta 20 MB; el listado de informes, si el registro se lo asigna, se pide una vez con las URL del registro y se reutiliza) y, del repositorio del IMARPE, las búsquedas, paquetes y PDF que pide el sitio (comunicado e informe más recientes y los boletines BS-OBP que el historial del kit no tiene), con las mismas URL. Del COEN, cuyo portal no responde fuera del Perú, recorre el feed página por página hasta 72 h atrás y baja la página y el PDF de cada publicación que la copia aún no tiene: hasta 80 por noche, los avisos primero. Al final cuenta las muertes por mes y departamento en el archivo del SINADEF (690 MB, una línea por persona) mientras baja, sin guardarlo: sube solo los totales (kit 5). Usa el mismo clasificador de alcance (reach.py), respeta robots.txt en vivo, no guarda páginas antirobots, conserva 72 h la última copia buena, 25 min de plazo y mide hasta 60 URL sin medición del Perú. Avisa en el escritorio tras 2 fallas o si el token vence en menos de 21 días. Aparte, radar_senamhi.py puede guardar las imágenes de radar del SENAMHI en una computadora del Perú: es otro programa, no sube nada y nada del sitio las usa todavía. |
| **Recolector n8n (nube AWS)** | Flujo de n8n en AWS que cada noche baja las URL que el registro asigna a n8n y deja una segunda copia en la rama data-n8n, por si GitHub Actions no obtiene respuesta. _22:50 Lima · canal n8n del registro._ | Flujo «ENSO · Recolector n8n (fuentes no bloqueadas)», 22:50 Lima (cron 50 22 * * *, zona America/Lima). Lee el registro de main o la copia incluida al construir. Omite las URL sin canales, las robots-disallowed, las reader, las solo peru-server y las fuentes con n8n: false. Baja todo su alcance cada noche, falle o no Actions. Las de robots unknown las pide en la segunda pasada, solo si el robots.txt que acaba de leer lo permite. Una URL a la vez (40 s), segunda pasada tras 30 s, sigue los PDF del ENFEN, conserva 72 h la copia buena. Anota en index.json cuándo vence su credencial de GitHub (collector.token_expires_at). Su nodo «Avisar al sitio» (enso-refresh) viene desactivado. |
| **Descarga en GitHub Actions (Fetcher)** | Pide cada fuente desde servidores de GitHub en EE. UU. y anota canal, URL, fecha y sha256. Si falla, busca la copia más reciente del Perú, de n8n o de la consola de documentos, luego la réplica y al final el Internet Archive (GODAS no tiene esas copias: mantiene el dato anterior). _23:37 y 12:17 Lima · 8 min para las oficiales._ | Canales: direct, mirror, relay-peru, relay-n8n, relay-manual, archive, archive-fresh. Fuentes oficiales: 8 min en total, 5 min por pedido, 3 intentos, 0,8 s entre pedidos al mismo servidor; servidor con 3 fallos: 1 intento, con 5: se omite. Noticias: 8 hilos, en serie por servidor, 60 s por feed, 10 min para empezar. URL que el registro no da a actions: se lee la copia y, solo si no hay, se hace un intento directo. Abre data-peru (hasta 7 días), data-n8n (hasta 72 h) y data-manual (hasta 120 días). No usa navegador. Antes del pedido directo a una URL cuyo robots.txt no leyó la sonda semanal (fuera del registro, asignada a otro canal o unknown) lo lee en vivo (15 s; un reintento ante un fallo pasajero): si no permite la ruta, o no responde y el registro no la daba por permitida, no la pide. Una URL unknown se lee primero de las copias. Save Page Now, solo si robots.txt lo permite. Los feeds reader no lo consultan. TLS: las raíces de siempre más los intermedios públicos de enso/data/ca-intermedios.pem, para servidores que no los envían (el repositorio del IMARPE); la verificación sigue activa. |
| **Extractor de informes n8n (opcional)** | Flujo «ENSO · Extractor de informes (OpenAI)» que lee con un modelo de OpenAI el texto de un informe técnico o de la perspectiva de un comunicado del ENFEN cuando el lector fijo no puede. Solo propone: nada de lo que responde se publica como dato. _solo si el pipeline lo llama._ | Webhook POST /webhook/enso-extraer con autenticación por cabecera (credencial «Token del extractor ENSO»: Bearer ENSO_LLM_EXTRACT_TOKEN). Valida kind (enfen-informe o enfen-perspectiva), schema y text; si falta algo responde 400. Pide chat/completions con temperatura 0 y respuesta JSON (credencial «OpenAI ENSO (n8n)»; el modelo se elige en el nodo Configuración), con 3 intentos, y responde {data, model, evidence} o 502. El pipeline manda hasta 120 000 caracteres y espera hasta 120 s. |
| **Cosecha del catálogo histórico (memoria-cosecha.yml)** | Baja lo que falta de cada fuente de la memoria de desastres, en paralelo por servidor y en serie dentro de cada uno, hasta 300 min por corrida, y guarda lo bajado en la caché de Actions para seguir en la corrida siguiente. _cada 6 h (minuto 41)._ | Cada fuente corre en su propio proceso (tools/cosecha_historico.py) y las descargas largas siguen donde quedaron. Una fuente de segunda ronda que falla tres corridas seguidas deja de esperarse; las que el catálogo necesita, nunca. Cuando no falta nada, construye el catálogo sin red y abre un PR desde bot/memoria-desastres/&lt;inicio>; con ese PR abierto no baja nada. |
| **Relojes del Tablero (n8n y Cloudflare)** | Dos relojes piden a GitHub las corridas del Tablero, porque sus turnos programados llegan horas tarde. El de n8n pide a su hora, cuando quien opera n8n lo activa. El de Cloudflare está encendido desde el 28 de diciembre: cada 15 minutos mira qué documento falta y solo entonces pide la corrida. _lo de hoy, cada hora; lo que viene, 4 veces al día._ | Flujo «ENSO · Reloj del Tablero» (enso-n8n-reloj.json). En el minuto 7 de cada hora manda repository_dispatch enso-tablero; a las 04:40, 06:25, 16:40 y 18:25 de Lima, enso-prospectiva. Usa la credencial de GitHub del recolector de n8n. Pedir de más no hace daño: tablero.yml termina sin leer nada si hubo un envío hace menos de 45 minutos, y tablero-prospectiva.yml baja solo lo que falta. Si GitHub rechaza el pedido, la ejecución falla y avisa el Error workflow. No pide las corridas del dengue. Reloj de Cloudflare (cloudflare/reloj-tablero): pide la lectura de afuera si tiene más de 1 hora y cuarto, y lo que viene si no llegó en su turno. Usa su propio token de GitHub (solo Actions), que vence el 28 de marzo de 2027. Los dos dependen de GitHub Actions. |
| **Robot del Tablero: lo de hoy** | Arma en GitHub Actions un documento con lo que dicen hoy las instituciones en trece temas, comprueba su contrato y lo envía al Tablero. No pasa por la publicación diaria. Una fuente que falla queda «sin dato», con el motivo, y no toca a las demás. El mismo programa puede correr cada 15 minutos en Google Cloud; entonces GitHub queda de respaldo. _GitHub la corre cada 3,5 a 8 h; el reloj de n8n, activo, la pide cada hora._ | tablero.yml (minutos 4, 19, 34 y 49): tablero-turno.cjs se salta el turno si hay un envío de hace menos de 45 minutos, porque GitHub atrasa u omite corridas: del 25 al 28 de diciembre de 2026 pasaron de 3,5 a 8 horas entre un envío y otro. Por eso también la pide el reloj de n8n (repository_dispatch enso-tablero), con la misma regla de los 45 minutos. enso.tablero.externo tiene 240 s para todas las fuentes y guarda su memoria en la caché de Actions. tablero-lento.yml (04:34 Lima) baja aparte el boletín que no cabe en esa corrida. El envío lleva un token y el sha256 del documento. En Google Cloud (docs/tablero/nube.md) corre cada 15 minutos con su propio token; con él al día, GitHub solo lee sin enviar cada cinco horas y media. |

**3 · Copias y respaldo**

| Caja | Qué es y qué hace | Detalle |
|---|---|---|
| **Rama data-peru** | Copias que sube el recolector del Perú: index.json, files/ y heartbeat.json, que distingue un equipo apagado de unas fuentes caídas. _vale hasta 7 días; aviso a las 36 h._ | Formato enso-relay/1. Cada subida reemplaza el contenido y el historial de git guarda las anteriores. El pipeline usa copias de hasta 7 días con estado 200 y sha256 verificado, y avisa a las 36 h. Si nada respondió, solo se sube el latido «sin-fuentes». |
| **Rama data-n8n** | Copias de n8n en el mismo formato enso-relay/1. Cada corrida es un commit sin padre que reemplaza la rama: solo guarda la última. _vale hasta 72 h; aviso a las 36 h._ | index.json y heartbeat.json se publican siempre, aunque nada responda. El pipeline acepta copias de hasta 72 h (canal relay-n8n) y avisa a las 36 h. |
| **Rama data-manual** | PDF subidos a mano en la consola de documentos, en el mismo formato enso-relay/1 (canal relay-manual). Una entrada por documento; la subida nueva reemplaza la anterior. _vale 120 días._ | La crea la primera subida. Cada entrada lleva las URL con que el pipeline busca el documento (la principal y sus alias), el sha256 y quién la subió. Que la rama no exista es lo normal. |
| **Internet Archive (Wayback)** | Último respaldo de red: la copia archivada más reciente de una URL oficial. Para el comunicado del ENFEN también pide una copia nueva (Save Page Now) si la existente tiene más de un día. | Consulta CDX y baja la copia con estado 200 sin cambios (id_). Busca los PDF del ENFEN por prefijo (hasta 4 copias). Save Page Now solo con ENSO_ARCHIVE_SAVE=1, que vale en todas las corridas salvo una manual con archive_save desmarcado, y si robots.txt permite la URL: el Internet Archive la pide en nombre del observatorio (se lee en la corrida; si no responde, vale lo que leyó la sonda). Las noticias nunca lo usan. Pasados los 8 min de las fuentes oficiales ya no se consulta. |
| **Caché de Actions: feeds reader** | Archivo reader-state.json en la caché de GitHub Actions con la última vez que se pidió cada feed reader y sus notas todavía no publicadas. | Solo en main: se restaura la clave enso-reader-state-* más reciente y se guarda al final aunque la corrida falle. Mínimo 20 h entre pedidos; notas guardadas hasta 14 días. Fuera de main esos feeds no se piden. |
| **Publicación anterior (data/ en vivo)** | Lo que publicó la corrida anterior, leído por HTTP desde el sitio en vivo. Da el último dato válido de cada fuente, el histórico de noticias, el estado de los feeds y las correcciones de lugar. | --previous ${SITE_URL}data. Lo que arrastra (sources/&lt;id>.json, imarpe-bsobp.json, escenario-distritos.json y las copias de archive/) tiene 3 intentos; si uno los agota sin respuesta útil, el sitio se da por caído y los siguientes se piden una vez hasta que uno responda o pasen 2 min. news/items.jsonl y news/feeds.json también tienen 3 intentos; geo/overrides.json, uno. Distingue ok, missing (404/410) y unreachable: si una fuente falla y su último dato no se pudo leer, anota previous-unreachable. El tope de 8 min de las fuentes oficiales no las corta, pero las de sources/ consumen ese tiempo. |
| **Rama data-archive** | Corpus permanente de respuestas originales por fuente, fecha y sha256, más la copia completa del histórico de noticias. Solo crece: nunca borra, salvo una nota que pide retirar la persona que nombra. | sources/&lt;fuente>/&lt;día>-&lt;sha12>.&lt;ext>, sources/news/&lt;día>.jsonl y sources/news/items.jsonl.gz. Solo la escribe el job archive en main. El pipeline solo lee de vuelta items.jsonl.gz; el job archive baja sources/news/ para agregarle. |
| **Datos de referencia: lugares y umbrales** | Archivos fijos en el repositorio: UBIGEO del INEI, límites distritales del INDECI (GEOSINPAD), departamentos del INDECI, centros poblados (INEI, IGN, SDOT) y cuencas de la ANA, las 8 categorías ICEN del ENFEN (2024) y la tabla de umbrales del equipo GRD. | ubigeo.json (1891 distritos), limites-ign.json.gz (polígonos de los 1891 distritos, más provincias y departamentos, del GEOSINPAD del INDECI), departamentos.geojson (25), lugares.json.gz (103 mil centros poblados), aguas.json.gz (47 mil ríos, quebradas, lagunas, nevados y abras de la Carta Nacional del IGN) y cuencas.json.gz (231 unidades hidrográficas de la ANA), del geoportal de la IDEP. Se arman a mano con tools.build_ubigeo, tools.build_limites, tools.build_lugares, tools.build_aguas y (departamentos) tools.scrape_ladder, no en cada corrida. ICEN: Nota Técnica ENFEN 01-2024. La tabla GRD es un borrador transcrito de una imagen recibida el 06-08-2026, no un sistema oficial. godas-d20.json: D20 mensual de GODAS desde 1980 y su climatología 1991–2020, regenerado a mano con tools.godas_d20_climatology; si tiene más de 12 meses de atraso la corrida avisa (history-old). |
| **Ramas data-ecmwf y data-dengue** | Las corridas del ECMWF recortadas al Perú, y la lectura diaria de dengue con cada lista sellada. Se guardan para comparar después el pronóstico con lo que pasó. | data-ecmwf: archivos .npz de los últimos 180 días. data-dengue: casos por distrito (de 1 a 4 casos, sin el número), las listas publicadas y las selladas. Cada publicación copia de data-dengue lista.json y resumen.json a tablero/dengue/, y de ahí los lee la página pública del dengue. |

**4 · Pipeline diario**

| Caja | Qué es y qué hace | Detalle |
|---|---|---|
| **Lectura de fuentes oficiales** | Pasa cada respuesta a su lector, valida rangos y compara la huella del formato con la de la publicación anterior. Busca el último comunicado del ENFEN y lee su PDF. Si una fuente falla, reutiliza su último dato válido. | acquire, feeds/cpc.py, feeds/peru.py y enfen_latest. ENFEN, ICEN y la discusión ENSO van primero. Del PDF saca número, estado (Alerta, Vigilancia, No activo), nivel, fechas y resumen. Un dato reutilizado se marca carried con su fecha real. Códigos: format-drift, format-changed, unreachable, carried-forward, probe-found, communique-unread. Del comunicado también lee la perspectiva por región (magnitud y hasta cuándo). Con el comunicado nuevo baja una vez su informe técnico (reports.py; portal, repositorio del IMARPE, réplica de la DHN, copia del Perú o de la consola, o Internet Archive), elegido por fecha y no por número: ICEN temporal y probabilidades mensuales, validados con esquema, sumas al 100 %, saltos y el ICEN del IGP, con la página y la cita de origen; si falla, conserva el último bueno (enfen-informe). Si ese informe ya trae el ICEN oficial de un mes que el archivo del IGP aún no tiene, el Builder lo publica aparte, con página y cita (latest.informeOfficial). Si el lector fijo no puede con el informe o con la perspectiva y está ENSO_LLM_EXTRACT_URL, le pasa el texto al extractor de n8n, que solo deja una propuesta para revisión. Cada serie pasa un control de rango en dos niveles (WMO-No. 488): solo se descarta lo físicamente imposible (ICEN y Niño 1+2 fuera de −8 a +12 °C) y un valor más allá del récord histórico se publica con value-beyond-record; además step-beyond-record (un salto mayor que cualquiera de la serie), zero-fill (ceros finales de relleno), un periodo de más de 45 días adelante o un mes 13 se quitan, y drift.compare la compara con la publicación anterior (history-point-changed, series-hole, recent-sign-flip). Anexo A14. |
| **Series, estados y señal GRD** | Arma 23 series con último valor y antigüedad (20 con categoría), el semanal por región Niño, los estados de ENFEN y NOAA y la señal GRD: normal, amarillo, rojo, sin clasificar o sin dato. | Builder y signals.py. Evento costero: ICEN sobre +0,5 o bajo −0,7 al menos 3 meses seguidos. Las categorías, los estados y la señal GRD salen de Python; el navegador solo agrega ayudas de lectura: colores por umbral o por signo (franja semanal ±0,5, escala del mapa de −2 a +4 °C, minigráficos, áreas de los gráficos y valor del viento), la dirección del viento y N/D si el dato semanal tiene más de 16 días. La termoclina usa la anomalía de D20 que el observatorio calcula con GODAS en Niño 1+2 y Niño 3.4. freshness.py da a cada dato su vigencia (al día, atrasado, vencido, sin dato) según el calendario de su institución y la agrupa por vista en dashboard.json. Antes de publicar, la verdad de lo declarado se comprueba con los datos: toda serie de base fija debe promediar cero en esa base (base-mismatch; los vientos a 850 hPa de CPC, en base 1981–2010 y calculados con CORe desde 2026, se llevan a 1991–2020), Niño 3.4 de PSL se coteja con el de CPC (si un mes reciente no cuadra se publica el de CPC llevado a la base de PSL: nino34-products-disagree) y el último ICEN con la media de 3 meses de Niño 1+2 OISST (icen-uncorroborated). Si el IGP se atrasa y el informe técnico del ENFEN ya da el ICEN oficial del mes, se muestra aparte, con su cita, y no entra a la serie (icen-from-informe); si no es plausible, no se publica (informe-icen-implausible). |
| **Noticias y alertas: lectura y filtro** | Lee los 168 feeds, guarda solo las notas sobre el ENSO o sobre un peligro en el Perú, las etiqueta con 13 tipos de peligro y ubica cada una en su lugar. | feedparse lee RSS, Atom, JSON Feed y listados de gob.pe; hazardparse convierte USGS, DHN, PTWC, CENVUL, Telegram, ArcGIS, COEN y FIRMS. Descarta empleo, accidentes, sismos menores de 4 y los simulacros de la DHN y del COEN. Feeds reader: como mucho cada 20 h. Si toda la lectura falla, se usan las alertas de la publicación anterior y las 15 fuentes figuran como no leídas, para que el silencio no parezca calma. El feed del COEN solo trae sus últimas publicaciones: se completa con las páginas anteriores que copió el Perú, hasta 72 h atrás, y si queda un hueco se anota coen-feed-gap. La lista de avisos del SENAMHI, su nivel y sus zonas por distrito se agregan después, y ahí se decide también qué avisos de ríos siguen en curso (anexo A12). |
| **Histórico de noticias (solo anexar)** | Toma el histórico de la publicación anterior y le agrega al final las notas nuevas. Una nota sale solo si se retira a pedido de la persona que nombra. Si le faltan notas, las completa con la copia de data-archive. | news/items.jsonl, una nota por id (sha256 del enlace y el titular), publicado en partes de hasta 10 MiB (news/partes.json; Cloudflare sirve hasta 25 MiB por archivo) que una función de Pages vuelve a unir en la URL de siempre. Si no puede leerlo ni rehacerlo, publica solo las de hoy marcado «restarted». Aviso site-file-large desde 20 MiB en cualquier archivo publicado. |
| **Ubicación y correcciones de lugar** | Vuelve a ubicar todo el histórico con las reglas actuales y aplica las correcciones de la consola (solo con Cloudflare), que tienen la última palabra. Luego agrupa las notas de los últimos 14 días. | geo.py, limites.py, geopoly.py y geo_overrides.py. Confianza de 0,35 a 0,97 (1 con set o confirm); se publica desde 0,5 y va a revisión lo menor a 0,8. Acciones: set, confirm, none y foreign; gana el rev mayor. Grupos: 3 palabras en común y 60 % del titular más corto. |
| **Nivel y zonas de los avisos** | Pone en la lista cada aviso meteorológico vigente del SENAMHI, una sola vez, con su nivel oficial, y le da las zonas por distrito y día de su GeoServer (IDESEP). A las capas y a los boletines de corto plazo del COEN les da el nivel donde está dibujado. Vigila que el mapa no quede gris. | La lista oficial (levels_table: la API con clave o la copia del Perú) da número, nivel, inicio y fin; los mensajes de Telegram y los boletines del COEN que repiten un aviso quedan dentro de él como copias (fold_copies). Si la lista no se leyó entera, los avisos vigentes de la publicación anterior se conservan. avisos_mapas.add agrega los avisos que ya tienen mapas y que la copia de anoche no trae (aviso-from-maps). avisos_cerrados.close_days quita los días que el SENAMHI canceló, o que reemplazó por los de otro aviso que ya se ve (lo dice cada mapa; la lista no); si ese otro no se ve, el día sigue pintado y se anota idesep-replaced-unseen. senamhi_idesep.apply: hasta 7 mapas diarios de g_aviso:view_aviso, usados solo si el primero empieza el primer día de la vigencia (el número vuelve a 1 cada año); un mapa que no responde deja el aviso sin zonas y un GeoServer caído no se vuelve a pedir en la corrida. zonas.py: cada distrito toma el nivel más alto que cubre al menos el 5 % de su superficie en una grilla de 0,02° sobre los límites del INDECI; provincia y departamento, el más alto de sus distritos. El mapa, el boletín y Mi zona pintan el nivel de los días ya empezados (hora de Lima) y rayan uno más alto que viene (split_levels). El boletín parte cada aviso en tramos por departamento (plazos.py): el nivel de hoy y hasta cuándo son los de cada lugar. Incidencias: senamhi-avisos-unread, -stale y -partial, idesep-unread, idesep-replaced-unseen, idesep-level-vocab, alert-level-unread, -norule, -conflict, -approx y alert-map-grey (la mitad o más, y al menos 4, de los avisos vigentes o próximos sin nivel ni zonas, sin contar los sin escala por diseño). |
| **Catálogo histórico e indicadores (build_historico)** | Lee cada fuente, clasifica el peligro y el evento ENSO, ubica cada registro por UBIGEO, une los reportes y las notas que cuentan el mismo evento y calcula los indicadores de recurrencia y de El Niño por área. | Escribe public/assets/historico/ (eventos.zip con las 13 columnas del tablero del equipo de prevención y 55 de metadatos (con el centro poblado y la cuenca de cada registro), la versión para el navegador, el detalle por departamento, el contexto y la prevención) y data/historico/indicadores-*.csv. Los daños de los reportes del COEN se leen de su tabla «Reporte de daños», por columnas y con la unidad comprobada; una tabla que no se entiende no da cifras. Corre en la cosecha, no en la actualización diaria: el catálogo llega al sitio cuando se fusiona su PR. |
| **Registro de incidencias** | Cada etapa anota sus problemas con severidad (info, warning, error, critical), fuente, código y una huella. Si una fuente crítica no tiene dato ni anterior, la corrida es critical y no se despliega. | Incluye la salud de las copias: relay-missing, relay-stale (más de 36 h), relay-sources-down, relay-goal-missed (falta el PDF del comunicado o del informe más reciente; dice por qué, según lo que anotó el recolector), relay-kit-outdated (el kit no tiene el contrato mínimo), relay-n8n-missing, -stale y -sources-down, relay-token-expiring (el token del Perú o la credencial de n8n vencen en menos de 21 días), y manual-unreadable (la rama data-manual existe pero no se pudo bajar o leer). Huella: sha1 de fuente\|etapa\|código. |
| **Escritura y validación de la publicación** | Escribe todos los archivos de data/ en una carpeta temporal con un publicationId común, valida que sean coherentes y reemplaza public/data de una sola vez. Si la validación falla, queda la publicación anterior. | write_publication y validate_publication. También arma feed.json con sourcefeed.build sin descargar nada, con el estado de las 15 fuentes de alertas y, en cada aviso, el nivel que dio su institución, su vigencia y su tipo (severity.assess; sin nivel si la fuente no lo da), agrega el nivel y las zonas por distrito de los avisos del SENAMHI (anexo A12) y guarda en raw/ las respuestas nuevas para data-archive (archive_raw). Las páginas diarias del archivo de noticias se cuentan desde el mismo reloj del mapa de alertas (news_day): con fixtures, su día, no el de hoy. Escribe también el catálogo de todas las fuentes del sitio, con el estado que midió la corrida (si falla, la publicación sale sin él: catalogo-exception). Al final arma el boletín de eventos El Niño (anexo A13); si falla, la publicación sigue sin él (boletin-exception). |
| **Boletín de eventos El Niño** | Al final de la publicación arma, con lo que ya publica el sitio, el boletín del día: el nivel de hoy de cada departamento por peligros de El Niño, los diez más críticos, qué se viene según el ENFEN, la edición y qué cambió desde la anterior. | boletin.build: lee feed.json (avisos con nivel y zonas), dashboard.json (estado, perspectiva y probabilidades del informe técnico del ENFEN) y el escenario del CENEPRED; un aviso del SENAMHI difundido por el INDECI cuenta una vez. El nivel en un lugar y en un momento sale de una sola cuenta (plazos.py), y deja hecho el boletín de cada instante de las próximas 72 h en que cambia un nivel (moments): el sitio lo muestra a su hora, sin esperar otra corrida. Compara con el boletín anterior (state, diff, fold_departments) y da a cada cambio su regla: aviso-nuevo, departamento-sube, aviso-sube, aviso-empieza, enfen-estado y aviso-cancelado son inmediatos; lo demás va al resumen. Escribe boletin.json, boletin-correo.html, boletin.xml (Atom), boletin.png y boletin-compartir.html (boletin_img.py, sin dependencias) y dos CSV. Si no pudo leer el anterior, la serie vuelve al N° 1 (boletin-sin-anterior); si falla, la publicación sigue sin boletín (boletin-exception). |
| **Lo que viene: lluvia, ríos, deslizamientos y dengue** | Arma dos pronósticos, y ninguno es un aviso oficial: lluvia a 14 días en 35 ciudades con ríos y deslizamientos por departamento, que va al Tablero; y dos listas de distritos para mirar el dengue en las próximas cuatro semanas, que cualquiera ve, con su mapa y cuánto aciertan, en la página pública del dengue. _lluvia 4 veces al día y dengue 2; GitHub suele atrasarlas horas._ | tablero-prospectiva.yml (programado a las 04:40, 06:25, 16:40 y 18:25 de Lima, y a esas horas también por el reloj de n8n): enso.tablero.prospectiva junta el ECMWF (51 pronósticos), SONICS y SILVIA. tablero-dengue.yml (14:20 y 20:40): enso.tablero.dengue lee la sala diaria del CDC, arma las listas «más casos» y «puede empezar» y abre una incidencia si la lista envejece o acierta menos que el mapa de casos. |
| **Tormentas: lluvia fuerte en las próximas 6 horas** | Calcula la probabilidad de lluvia fuerte por distrito en Google Cloud, con la Mac del propietario de respaldo; no en GitHub. La envía al Tablero con su propio token. Es experimental y no es un aviso oficial. Los pronósticos y la cuenta de sus aciertos quedan solo en el equipo que calcula. _cada 15 minutos; en la Mac, solo mientras está encendida._ | launchd corre tormentas_equipo.py: lee GOES-19, GFS e IFS, mide hacia dónde va la lluvia, da la probabilidad en cuatro ventanas, revisa el contrato, envía, cuenta un día ya terminado, rehace aparte las horas en que estuvo apagada y ordena lo guardado. Corre en Google Cloud Run (nube/tormentas/), que no se duerme, y la Mac queda de respaldo: envía solo si lo publicado se atrasa media hora. El propietario lo instaló en Google el 28 de diciembre de 2026. Puede haber otro respaldo en un contenedor al lado de un n8n (n8n/tormentas-respaldo/), que se instala a mano. Lluvia fuerte es 5 mm/h o más, según el satélite, a menos de 10 km; el número de un distrito es el de su capital. Marcando desde 20 %, con 3 horas, 6 a 7 de cada 10 marcas en todo el Perú no ven lluvia fuerte ahí; en la costa, 6 en la prueba amplia y 8 en el examen, que es lo que publica la página. Sin ningún equipo encendido no hay cálculo: a los 90 minutos de la última imagen la página quita la proyección. Calcula y envía desde el 28 de diciembre de 2026; entra al Tablero con el secreto TABLERO_TORMENTAS_TOKEN de Cloudflare. tablero-tormentas.yml solo corre las pruebas. |

**5 · Publicación y sitio**

| Caja | Qué es y qué hace | Detalle |
|---|---|---|
| **Archivos publicados (data/)** | Lo que se publica: dashboard.json, series y CSV, estado de las 19 fuentes de los índices, catalogo-fuentes.json (todas las fuentes del sitio), feed.json, news/, geo/, manual-needed.json, imarpe-bsobp.json, escenario-distritos.json (el escenario del CENEPRED por distrito, para «Mi zona»), boletin.json con su correo, imagen, canal Atom y CSV, degraded.json, run-report.json, manifest.json y data/archive/ con las copias archivadas. | Cada JSON propio (no las copias de terceros) lleva publicationId, generatedAt y schema observatorio-enso/4, salvo boletin.json (enso-boletin/1) y catalogo-fuentes.json (enso-catalogo-fuentes/1). data/archive/: respuesta original y PDF de cada fuente oficial (archive/sources/; cpc-godas-d20 archiva el D20 calculado por mes en JSON, con las URL de los GRIB leídos; cenepred-escenario, el ZIP del escenario del CENEPRED), cada feed bajado (archive/feeds/) y una página por día de noticias (60 días); máx. 20 MiB por copia. geo/items.json: 120 días, máx. 4000 notas; geo/official.json: los avisos oficiales de esos días, cuyo lugar solo cambia una cuenta admin. El catálogo de fuentes sale también en csv/catalogo-fuentes.csv. |
| **Despliegue y verificación** | Adapta el sitio a su dirección, lo prueba en Chromium, lo publica en GitHub Pages (por omisión) o Cloudflare Pages y comprueba que el sitio en vivo ya sirve la publicación nueva. | prepare_site.py (con Cloudflare quita los enlaces al repositorio y escribe _headers), pytest -m browser en paralelo y en la imagen oficial de Playwright (el mismo guion que prueba cada PR), deploy-pages o wrangler (que sube también functions/), verify_live cada 20 s hasta 10 min. El destino lo fija la variable DEPLOY_TARGET; con Cloudflare, cloudflare_pages.py crea el proyecto si falta. Solo desde main: una corrida de prueba en otra rama construye y prueba, pero no despliega. |
| **Sitio en vivo (SITE_URL)** | La dirección pública que sirve el sitio y su carpeta data/. Hoy es https://enso-peru.pages.dev/ (Cloudflare Pages); sin variables sería GitHub Pages. | Con Cloudflare: &lt;proyecto>.pages.dev o SITE_URL, más /api/geo/*, /api/docs/*, /api/boletin/*, /api/ab/*, /api/uso/* y /api/tablero/* (anexo A16), y CORS abierto en /data/*. En /tablero/dengue/ están las dos listas de dengue, que se leen sin cuenta. Lo leen el público, la corrida siguiente, verify_live, los dos vigilantes y las consolas. Qué destino está activo depende de una variable del repositorio que no está en el código. |
| **Sitio web (13 vistas)** | Página estática sin compilación: Resumen, Boletín, El Niño Costero, Pacífico, Océano y atmósfera, Mapa, Historia, Memoria de desastres, Mi zona, Noticias (con el mapa de alertas), Datos, Metodología y Asistente. Junto a cada dato enlaza la fuente en vivo y la copia archivada, y en Metodología lista todas las fuentes que usa. | Carga primero dashboard.json; su publicationId es la referencia y no muestra archivos de otra publicación. Avisa si la publicación tiene más de 36 h o si worst es error o critical. El Asistente usa reglas fijas, no un modelo de lenguaje. Metodología lista todas las fuentes del sitio con un buscador y un filtro por pestaña (fuentes.js, data/catalogo-fuentes.json), y muestra el diagrama simplificado y, con un botón, el completo (copias de docs/). El mapa de alertas pinta cada departamento con el nivel que dio la institución para hoy (severity.py y las zonas por distrito del pipeline; un aviso sin nivel queda «sin nivel» con su razón) y raya encima un nivel más alto que viene (lib/zones.js, anexo A12); el navegador solo calcula si cada aviso está vigente, es próximo o venció según su vigencia (valid) y qué día de sus zonas ya empezó en Lima. Cada vista reescribe la dirección solo mientras sigue siendo la que vio o escribió (routeOwner en lib/dom.js) y un puntero quieto no abre tooltips (pointerMoved). El Asistente da los teléfonos de emergencia (115, 116, 105, 106) y lleva las preguntas de un lugar a Mi zona. Tiene cuatro versiones (A a D) y, como el mapa de la memoria, vistas de detalle (por cuenca, por distrito con su historia) que se eligen arriba del mapa: con Cloudflare, al salir de la página se manda un aviso anónimo por experimento a /api/ab/e (contadores por día en D1, sin IP ni cookies; nada con «No rastrear» o Global Privacy Control); /api/ab/defaults da la versión que más se usa (intervalo de Wilson, 200 visitas por versión como mínimo), que se muestra a 4 de cada 5 primeras visitas, y la vista #variantes, fuera del menú, muestra los resultados. Todo el sitio tiene además dos versiones (A, clásica; B, agrupada en cinco secciones) que se eligen en la cabecera: /api/uso/e suma sesiones, vistas y segundos por pestaña y cambios de versión, con las mismas reglas de privacidad, y la consola los muestra en /admin/analitica.html (docs/analitica-uso.md). En Cloudflare la cabecera lleva además al Tablero (/tablero/), otra página con su propio ingreso y dos partes que se leen sin cuenta (anexo A16). |
| **Analítica anónima (/api/ab y /api/uso)** | Solo en Cloudflare: cuenta por día, sin IP, cookies ni identificadores, qué versión del sitio, de los mapas y del boletín se vio y se usó, y qué pestañas se abren. Decide qué versión dar por omisión. | Cinco experimentos (mapa A–D, vista de Noticias, vista de la Memoria, forma del boletín y versión del sitio). Al ocultarse la página se manda un aviso por experimento a /api/ab/e (tabla ab_exp de D1 GEO_DB); decide solo la primera visita sorteada de cada navegador (rview, ruse; intención de tratar). /api/ab/defaults da una ganadora solo con 200 primeras visitas por versión, sin desajuste de reparto (SRM, χ² p &lt; 0,0005) y con el límite inferior de Wilson al 95 % por encima de los demás; con ganadora, 4 de cada 5 primeras visitas la reciben. /api/uso/e suma sesiones, vistas y segundos por pestaña (uso_daily) y la consola los muestra en /admin/analitica.html. Nada con «No rastrear», Global Privacy Control o «No participar en la medición», ni en un navegador que no deja guardar; tope de 20 000 sumas por día. Informe: tools.ab_report. |
| **Público** | Personas, equipos de gestión del riesgo y usuarios de datos abiertos que abren el sitio, leen las dos páginas públicas del Tablero o descargan los CSV y JSON de data/. |  |
| **Consola de lugares (/admin/)** | Página para revisores con su API en Cloudflare (Pages Function) y una base D1, donde se confirma o corrige el lugar de cada nota. Cada cambio queda con usuario y hora. El lugar de un aviso oficial solo lo cambia una cuenta admin. | /api/geo/*: login, corrections, audit y overrides (pública, sin usuarios ni comentarios). Base D1 GEO_DB (nunca borra correcciones) y secreto GEO_USERS con hashes PBKDF2; tools.geo_users crea un admin y revisor01 a revisor10, y el propietario carga el secreto en el panel. Una cuenta de revisor que toca un aviso oficial (geo/official.json) recibe 403, y el pipeline lo vuelve a comprobar con la marca admin de cada corrección. La sesión, el bloqueo por intentos y el registro son los de sesion.js: la IP de cada ingreso se borra del registro a los 30 días y los contadores de intentos, a las 24 h. «Salir» oculta los datos y dice «Sesión cerrada» solo si el servidor lo confirma (salida.js); si no, avisa que la sesión puede seguir abierta y al recargar vuelve a pedir el cierre. Solo funciona con Cloudflare; en GitHub Pages la página existe pero no tiene API. |
| **Consola de documentos (/admin/documentos.html)** | Página de la consola donde un administrador sube el PDF de un documento que ninguna ruta automática trae (la DHN pide verificación humana). Usa la sesión y el registro de la consola de lugares. | /api/docs/status y /api/docs/upload. Solo acepta documentos de data/manual-needed.json, PDF que empiezan con %PDF- y terminan con %%EOF, hasta 20 MB y 10 por hora; por omisión solo el rol admin (DOCS_UPLOAD_ROLES). El PDF pasa en flujo a GitHub sin decodificarse (10 ms de CPU del plan gratuito). Secreto DOCS_GITHUB_TOKEN (Contents: Read and write solo en este repositorio). «Salir» funciona como en la consola de lugares: dice que cerró solo si el servidor lo confirma (salida.js). |
| **Suscripción al boletín (/api/boletin/*)** | Solo en Cloudflare: quien quiere recibir el boletín por correo se suscribe en la pestaña Boletín, con doble confirmación, frecuencia y departamentos; cada correo trae su baja en un clic, que borra sus datos de la lista. | functions/_lib/boletin-subs.js con las tablas boletin_subs, boletin_limits y boletin_flujo de D1 GEO_DB: enlaces firmados con HMAC por uso (confirmar, baja, preferencias), la misma respuesta para una dirección nueva y una ya suscrita, campo trampa, tiempo mínimo de 1,5 s, 5 pedidos por conexión, 20 por red, 3 correos de confirmación por dirección y 200 en total por día (reservados con un UPDATE condicional antes de llamar al correo), pendientes borradas a los 7 días. La baja borra la fila. Se guarda el correo, las preferencias, el aviso que se aceptó, las fechas y cuántos correos de confirmación salieron (Ley 29733). El correo de confirmación sale por el webhook de n8n con secreto (BOLETIN_MAIL_WEBHOOK, X-Enso-Secret) o por Resend. /api/boletin/lista da a n8n las confirmadas con un token Bearer (BOLETIN_LIST_TOKEN); /api/boletin/estado dice si está habilitada y qué versión del flujo de n8n leyó la lista por última vez (la actualización diaria la compara con la del repositorio: n8n-flow-old), y #/boletin?diagnostico revisa los secretos sin mostrarlos. |
| **Revisores de lugares** | Personas autorizadas que en la consola revisan las notas dudosas (p. ej. confianza menor a 0,8) y fijan, confirman o descartan su lugar. No pueden cambiar el de un aviso oficial: eso es de la cuenta admin. |  |
| **API del Tablero (/api/tablero/*)** | Guarda en su propia base D1 los documentos que recibe y lo que carga cada área, y los entrega con sesión. Sin cuenta solo se leen el último cálculo de tormentas y hace cuántas horas llegó cada envío. Cada dato que carga un área es una revisión nueva, con autor y hora: no se pisa la anterior. Los de salud se borran a los 90 días. | Pages Function con la base TABLERO_DB, separada de la del sitio. Rutas con sesión: me, logout, estado, ayer, registros, historial, exportar y config; login la abre. Rutas sin cuenta: tormentas, que se guarda 60 segundos en la caché de Cloudflare, y salud. La ingesta solo acepta un documento más nuevo que el último y con la forma mínima. Cada documento dice si sus datos son de ejemplo, y en modo real uno de ejemplo se rechaza. Las tormentas entran con un token propio, TABLERO_TORMENTAS_TOKEN, van siempre como datos reales y solo queda el último cálculo. Si falta ese secreto, esa entrada responde 503 y las demás siguen. Las listas de dengue no pasan por aquí: son archivos del sitio. |
| **Pantallas del Tablero (/tablero/)** | Página con ingreso, aparte de las 13 vistas del sitio: «Cómo amaneció» pone lo que dicen las instituciones junto a lo que reporta cada área y marca lo que no cuadra; «Lo que viene», «Detalle» e «Indicadores» completan. Muestra la hora de cada dato, se imprime y cada persona acomoda su vista. Dos páginas se abren sin cuenta: lluvia fuerte de las próximas 6 horas y dengue por distrito. | Módulos sin compilación en public/assets/js/tablero/. Pide el estado cada minuto y lo de ayer cada 30 minutos; un pedido sin respuesta se corta a los 20 segundos (espera.js). «Frente externo» reúne lo de las instituciones en cinco temas (enfermedades, inundación pluvial, huaicos, servicios esenciales y sistema sanitario), con números grandes, un semáforo junto a cada uno y un mapa por capas; «Frente interno», lo propio. La ventana de cada tema separa lo que ya ocurre de lo que puede agravarse; lo que viene de antes pasa a «Agravantes», en «Lo que viene» (reciente.js). Arriba corre una cinta solo con lo rojo y vigente, y cada rojo dice quién lo puso (cinta.js). «Agua» y «Transporte» muestran cada corte y cada vía, con mapa. Cada tema dice si subió desde ayer. El modo sala, para un televisor, alterna las dos pantallas, dice qué quedó fuera y, tras 15 minutos sin uso, suelta una pausa o una ventana abierta (sala.js). Ocho reglas comparan afuera y adentro (contraste.js); sus casos se abren en «Por verificar», al pie. «Personalizar» pliega, ordena y quita secciones y temas, solo en ese navegador: lo rojo, lo naranja y el estado del ENFEN no se quitan, y el Modo sala y el papel usan la vista completa (preferencias.js, disposicion.js). «Indicadores» junta todo lo que se lee, como alerta, riesgo, desempeño o métrica (indicadores.js). La cabecera nombra el aviso oficial más alto, si es naranja o rojo y ninguna fila lo dice ya (oficiales.js). Si una fuente que da nivel deja de llegar, la pantalla no lo cuenta como mejora (modelo1.js) y el detalle guarda el último nivel con su hora (pantalla1.js). «Datos públicos» tiene dos páginas sin cuenta, y cada una deja una línea en «Lo que viene». #/publico/tormentas, experimental: probabilidad de lluvia fuerte (5 mm/h o más a menos de 10 km) en la capital de cada distrito y en un mapa. Marcando desde 20 %, de cada 10 marcas con 3 horas de anticipación, no ven lluvia fuerte ahí 6 en todo el Perú y 8 en la costa. Los lugares que agrega cada persona quedan en su navegador, y sin un cálculo vigente la página dice que no se sabe. #/publico/dengue: las dos listas, con mapa, tabla y cuánto aciertan. Ninguna es un aviso oficial. |
| **Consola del Tablero (/admin/tablero.html)** | Donde cada área carga su parte: sedes, continuidad, infraestructura, salud del personal, seguridad, entorno, inspecciones, medidas y hechos externos a mano. Cada cuenta ve solo lo que puede cargar, y si dos personas cambian lo mismo, la segunda elige entre las dos versiones. | Los datos no quedan en el navegador. Con algo escrito y sin guardar, pregunta antes de salir del formulario o de recargar. Si la respuesta de un envío se pierde, guardar otra vez no crea otra revisión ni pasa por el cambio de otra persona. «Salir» vacía la página, pero dice «Sesión cerrada» solo si el servidor lo confirma; mientras tanto queda en el navegador una marca sin cuenta ni datos, y al recargar se vuelve a pedir el cierre. Los totales de salud de 1 a 4 personas se cambian por «menos de 5» antes de salir del equipo. El catálogo de sedes se pega desde Excel, hasta 500 filas, todo o nada. |
| **Áreas que usan el Tablero** | Personas con cuenta: unas cargan los datos de su área y otras miran las pantallas para decidir. |  |

**6 · Operación, vigilancia y personas**

| Caja | Qué es y qué hace | Detalle |
|---|---|---|
| **Sondeo semanal de alcance** | probe-sources.yml mide desde Actions qué URL del registro responden, con el mismo criterio que usan n8n y el Perú, suma lo que ellos midieron y regenera el registro y los flujos de n8n que lo incluyen. _lunes 04:17 Lima._ | Lunes 04:17 Lima (cron 17 9 * * 1), a mano, a pedido del vigilante o al cambiar el medidor en ramas claude/** con «[medir]» en el mensaje del commit. Lee robots.txt antes de medir y antes de cada redirección (un destino que no se sigue queda en hop). Juzga cada respuesta como n8n (enso.reach.judge sigue a n8n/lib/classify.js y tests/fixtures/reach-parity.json lo comprueba en los dos) y contra lo que el registro espera de la URL: otro formato, un feed sin entradas o un JSON ilegible cuentan como empty. Clases: ok, empty, http-403, http-4xx, http-5xx, timeout, connect, dns, tls, challenge, robots; una verificación antirobots se anota y nunca se evade. Las mediciones del flujo «ENSO · Validación de fuentes desde n8n» (su CSV, o el JSON que deja n8n.yml los lunes) entran a mano con --import. Olvida las URL que ya no están en el registro cuando su última medición tiene más de 30 días. Antes del commit corre con el registro nuevo las pruebas sin navegador y las de n8n, otra vez si la rama principal cambió mientras medía; si fallan, el registro va a bot/registry/&lt;rama>, la corrida falla y en la rama principal abre «El registro medido no pasa las pruebas», que se cierra con el próximo que pasa. Lo que la medición restringe por robots.txt llega igual a la rama principal, solo eso (tools/registry_restrict.py). En la rama principal (también en la corrida programada) hace commit de registry/ y n8n/dist; si está protegida, los deja en bot/registry-pr/&lt;rama> y un issue trae el enlace para abrir el PR (.github/scripts/registry-pr.cjs). En otras ramas va a bot/registry/&lt;rama>. |
| **Kit y verificación del recolector** | recolector-kit.yml arma un .zip con el código, los instaladores y una copia de respaldo del registro, lo instala de prueba en Windows, macOS y Linux y lo publica en la versión recolector-kit. VERIFICAR revisa el equipo. | Se publica al fusionar en main cambios del kit, del recolector, de python/enso/, de config/ o de registry/. El commit semanal del registro no lo dispara (lo sube el bot con el token de Actions); no hace falta, porque el recolector lee el registro de GitHub y la copia del kit solo se usa cuando no puede leer el de GitHub (sin token, una respuesta distinta de 200, otro esquema o sin respuesta); avisa si esa copia tiene más de 14 días. El equipo no se actualiza solo: un kit nuevo se instala con ACTUALIZAR. VERIFICAR (collector_check.py) revisa Python, git, token, acceso a las fuentes, la tarea programada y la edad de la última copia en data-peru (aviso a las 36 h); con --probar-tarea dispara la tarea real. |
| **Job archive** | Tras un build exitoso en main, agrega a data-archive las respuestas originales nuevas y une el histórico de noticias. Rechaza cualquier commit que borre archivos. | Baja el artefacto raw-sources (7 días). No repite fuente + sha12. merge_history.py: una nota por id, límite 90 MiB. 3 intentos de push. Corre en paralelo con el despliegue. |
| **Actualización diaria (observatory.yml)** | El único flujo que publica el sitio: prepara las copias, ejecuta el pipeline, revisa que los avisos salgan bien, despliega y archiva. Si algo falla antes del despliegue, sigue el sitio anterior. _programada 23:37 y 12:17 Lima; GitHub la atrasa horas._ | 23:37 Lima (cron 37 4 * * *, 04:37 UTC) y 12:17 Lima (cron 17 17 * * *, para que los avisos no lleguen a tener un día), al fusionar en main (salvo .md y docs/), a mano, por enso-refresh y a pedido del vigilante. En main, una corrida a la vez y una en espera (grupo enso-production-publication; la que está en curso no se cancela); una de prueba en otra rama va a su propio grupo (enso-test-&lt;ref>). Antes del pipeline copia también las listas de dengue del Tablero (rama data-dengue). Jobs: build 50 min (pipeline 26, revisión corta 10), deploy 15 y archive (solo en main), incidents-plan (fuera de main, muestra lo que haría con los issues) y keepalive, que reactiva 3 flujos programados. El paso del pipeline recibe los secretos ENSO_LLM_EXTRACT_URL y ENSO_LLM_EXTRACT_TOKEN (opcionales: el extractor de informes de n8n), SENAMHI_API_KEY (opcional: la API de avisos del SENAMHI) y RETIRADAS_CLAVE (la clave de la lista de notas retiradas; sin ella, y con notas en la lista, no se publica ninguna nota de prensa). |
| **Vigilante de GitHub (watchdog.yml)** | Cada 6 horas revisa el sitio en vivo, el latido de los recolectores, el sondeo semanal, los demás flujos programados y el Tablero. Si el sitio tiene más de 30 h, relanza la actualización diaria y abre un issue; además reactiva 3 flujos programados. _19:17, 01:17, 07:17 y 13:17 Lima._ | 19:17, 01:17, 07:17 y 13:17 Lima (cron 17 */6 * * *); la lógica está en .github/scripts/watchdog.cjs y un error en una revisión no impide las otras. Sitio: lee data/dashboard.json; con más de 30 h relanza la actualización en main, salvo que haya una corrida de main en curso o una lanzada a mano o por él en las últimas 6 h, y abre o comenta «El sitio publicado está desactualizado»; con Cloudflare exige la variable SITE_URL. Recolectores: lee heartbeat.json de data-peru y data-n8n; con más de 36 h abre «… no da señales (&lt;rama>)», lo recuerda una vez al día y lo cierra cuando el recolector vuelve a latir; una rama sin latido (404) no se revisa. Sondeo: si probe-sources.yml no terminó bien en la rama principal en 8 días, lo relanza, como mucho una vez al día y sin issue. Otros flujos programados: si n8n.yml, drift-audit.yml (8 días), memoria-cosecha.yml (2), tablero-lento.yml o tablero-prospectiva.yml (3) falló o dejó de correr, abre «… necesita revisión» y lo cierra cuando vuelve a salir bien; no los relanza. Tablero: abre «El tablero no recibe datos externos» con más de 3 h sin documento nuevo y «No se calculan las tormentas» con más de 24 h sin un cálculo, si alguna vez llegó uno y la variable TORMENTAS no dice «no». Abre otra por cada uno de estos casos: al último cálculo le faltó un modelo del tiempo; todavía no se contó ningún día de aciertos (normal el primer día) o la cuenta lleva más de 3 días de atraso; acierta menos que decir lo habitual a esa hora (tablero-vigila.cjs). También abre «La lista de dengue por distrito necesita revisión» si esa lista falla o envejece (dengue-vigila.cjs). Reactiva observatory, watchdog y probe-sources para que GitHub no los apague tras 60 días sin actividad (el job keepalive del flujo diario hace lo mismo). Al final, tools.alert_email manda el correo si sus issues cambiaron. |
| **Herramientas de desarrollo** | Flujos que no publican: pruebas de cada PR (ci.yml, n8n.yml), revisión automática con Claude (revision-ia.yml), sondeo de feeds candidatos, escalera de extracción, captura de fixtures y capturas por dispositivo. Dejan resultados en ramas bot/ y artefactos. | probe-feeds: 170 candidatos. scrape-ladder: 50 candidatos sin feed; prueba robots.txt, GET simple, cabeceras de navegador, Chromium y Firecrawl (si hay clave, y solo tras un Chromium que no tocó rutas prohibidas); consulta robots.txt también en cada redirección y en lo que carga la página (sin pedir imágenes) y se detiene ante cualquier verificación antirobots. device-screens: 16 dispositivos. n8n.yml prueba los flujos en n8n real y corre la validación de fuentes los lunes 08:17 Lima; ese cron no lo reactiva nadie, pero el vigilante avisa si deja de correr. ci.yml corre en cada PR, también en borrador, tres trabajos en paralelo: lint (techo de complejidad v(G) ≤ 10, tools.complexity), pruebas sin navegador, y recorridos con accesibilidad en el mismo equipo; con las pruebas van el simulador de deriva y la prueba de estrés de los lectores (anexo A14). revision-ia.yml comenta los PR de los colaboradores de su lista: es un consejo, nunca bloquea, y no baja ni ejecuta el PR (docs/revision-ia.md). Quién revisa y quién puede vetar cada cambio está en docs/process/REVIEW_ROLES.md. Las acciones de todos los flujos van fijadas por commit; Dependabot propone las versiones nuevas cada mes. Ningún paso del pipeline diario los llama. |
| **Responsable del equipo en el Perú** | Instala el kit con un token de GitHub de grano fino (solo este repositorio), corre VERIFICAR, deja el equipo encendido a la hora de recolección y renueva el token cuando vence. |  |
| **Colega que opera n8n** | Importa los 7 flujos de n8n/dist (recolector, vigilante, «ENSO · Reloj del Tablero», validación, el extractor opcional de informes, «ENSO · Boletín de eventos El Niño por correo (Gmail)» y «ENSO · Boletín: correo de confirmación de la suscripción») en su n8n de AWS, elige las credenciales de GitHub y de Gmail y activa los programados; asignarles un Error workflow es opcional. |  |
| **Issues de incidencias (incidente-datos)** | Después de cada corrida de main, despues-de-publicar.yml convierte cada aviso, error o falla crítica de run-report.json en un issue de GitHub, uno por huella, que se cierra solo cuando el problema desaparece (un cambio de formato lo cierra una persona). | tools.sync_issues ignora info y los códigos esperados (archive-channel, carried-forward, probe-found). Mientras una incidencia sigue, actualiza el cuerpo de su issue sin comentar. Un cambio de formato (format-drift) no se cierra solo: cuando deja de aparecer se comenta una vez (marca enso-gone) y lo cierra una persona tras revisar los valores; si vuelve con el issue abierto, se comenta y esa corrida el cuerpo lleva la marca enso-again. Solo en main: en otra rama, --dry-run muestra lo que haría. Avisos de documentos: manual-download-needed y, del boletín del IMARPE, bsobp-unreadable (también en la consola de documentos), bsobp-overdue (12 días sin boletín) y bsobp-unreachable. Del mapa de alertas: alert-map-grey (lo que ve quien abre el sitio), idesep-unread e idesep-level-vocab (anexo A12). La auditoría semanal de deriva abre o comenta su propio issue (anexo A14). El sondeo semanal abre los suyos: registro que no pasa las pruebas, registro nuevo por fusionar y enlaces rotos. Issues fijos, que se comentan en vez de repetirse: «La actualización diaria falló» (build, deploy o archive fallan o se cancelan en main; se cierra tras una corrida buena) y, del vigilante, «El sitio publicado está desactualizado» «… no da señales (&lt;rama>)» por cada recolector callado, «… necesita revisión» por cada flujo programado que falla o no corre, y los del Tablero: sin datos externos, lista de dengue y cuatro de las tormentas (sin cálculo, sin un modelo del tiempo, sin contar los aciertos y con menos acierto que lo habitual). «El sitio se actualizó, pero hay pruebas que fallan» lo abre la suite entera, que corre sobre el sitio publicado, y se cierra solo. tools.alert_email (al final de las incidencias de main y del vigilante) manda un correo a ALERT_EMAILS con lo nuevo, lo resuelto y lo que volvió: un comentario nuevo en un issue fijo (también el recordatorio diario de un recolector callado) o un format-drift que volvió (las direcciones y el SMTP van en secretos). |
| **Vigilante n8n (fuera de GitHub)** | Flujo de n8n que cada 6 horas lee data/manifest.json del sitio. Si no responde o tiene más de 30 h, la ejecución falla y avisa el Error workflow que se le asigne en n8n, aunque GitHub esté apagado. _cada 6 h._ | Flujo «ENSO · Vigilante del sitio publicado» (enso-n8n-vigilante.json). Revisa la dirección de su nodo Configuración: por omisión https://enso-peru.pages.dev/; otra se fija con N8N_SITE_URL al construir o cambiando ese campo tras importarlo. No relanza nada en GitHub. |
| **Mantenedores y propietario** | Quienes fusionan en main, lanzan flujos a mano, eligen el destino del sitio, crean las cuentas de la consola y revisan los issues y los resultados de las ramas bot/. |  |
| **Correo del boletín (n8n y Gmail)** | Cada hora, el flujo «ENSO · Boletín de eventos El Niño por correo (Gmail)» lee boletin.json del sitio y la lista de suscripciones y manda, a cada una, lo que pidió: primer boletín, [Aviso] en la revisión siguiente a cada publicación, [Resumen] diario o semanal, o la corrección de un aviso ya mandado. | Compara con la última edición que ese n8n mandó y junta los cambios netos de todas las nuevas (consolidate en n8n/lib/boletin.js). Falla si el boletín tiene más de 36 h (la actualización diaria no corrió) y lo ve el Error workflow. Un correo por suscriptor con su enlace de baja; bandeja de salida por id: si Gmail falla con unos, solo esos se reintentan la hora siguiente y, tras 3 revisiones, quedan en dead. Los punteros (dailyEdition, weeklyEdition, welcomed) avanzan solo con la respuesta de Gmail. Las ediciones se comparan por fecha: al volver a una publicación anterior, los números se repiten. Viene con send = false (simulacro). El flujo «ENSO · Boletín: correo de confirmación de la suscripción» es el webhook que el sitio llama para la doble confirmación. |
| **Auditoría semanal de deriva (drift-audit.yml)** | Cada lunes relee, con los lectores y las firmas de bloqueo de hoy, las copias crudas de la última semana en data-archive y las compara de a pares, sin pedir nada a las fuentes. Si encuentra algo nuevo, falla y abre un issue. | python -m tools.drift_audit --days 7 (8 días con el lunes anterior): un lector cambiado que ya no lee una copia reciente, una página de verificación archivada como fuente o una serie reescrita entre dos versiones (drift.compare). Lo ya revisado está en tools/drift_audit_known.json con una nota. Salida 0 nada nuevo, 1 hallazgos, 2 no pudo auditar. Es la tercera defensa contra los cambios silenciosos de las fuentes, después de los controles de cada corrida y de las pruebas que corren antes de fusionar un cambio: el simulador de deriva (tools.drift_sim) y la prueba de estrés de los lectores (tools.estres_lectura). Anexo A14. Aparte, estaciones.yml revisa cada día los pluviómetros que marcan cero y los ríos frente al caudal de desborde (rama data-estaciones). |

</details>

<!-- recorrido:fin -->

### Anexos: cómo funciona cada parte

<!-- anexos:inicio (generado por python -m tools.architecture) -->

| Anexo | Qué detalla | Cajas del completo | Cajas del simplificado |
|---|---|---|---|
| [A1 · Fuentes, alcance y registro](#a1) | Las fuentes oficiales, de alertas y de noticias; el sondeo semanal que mide su alcance desde cada red y el registro que reparte cada URL entre GitHub Actions, n8n y el equipo del Perú. | ENFEN e IGP: fuentes oficiales del Perú, NOAA (CPC y PSL), Alertas oficiales de peligros (15 fuentes), Páginas del Estado que guarda el Perú, Escenario de riesgo por lluvias del CENEPRED (SIGRID), Medios y Estado: 89 feeds de noticias, Google Noticias: 64 búsquedas, robots.txt de cada servidor, Armado del registro, Registro de fuentes (registry/), Sondeo semanal de alcance | Fuentes oficiales y alertas, Noticias |
| [A2 · Recolector en el Perú: el servidor local](#a2) | El recolector del Perú: kit e instalación, tarea programada con reintentos, descarga con robots.txt y clasificador, PDF del ENFEN y del COEN, mediciones extra, subida a data-peru, latido y aviso al sitio. | Recolector en el Perú, Rama data-peru, Kit y verificación del recolector, Responsable del equipo en el Perú | Recolectores (Actions, n8n, Perú) |
| [A3 · n8n en la nube (AWS): segunda copia y flujos auxiliares](#a3) | El recolector de n8n nodo por nodo (registro, dos pasadas, copia, commit sin padre en data-n8n) y los flujos de vigilancia, reloj del Tablero, validación y extracción, con su construcción y prueba desde el repositorio. | Recolector n8n (nube AWS), Rama data-n8n, Extractor de informes n8n (opcional), Relojes del Tablero (n8n y Cloudflare), Colega que opera n8n | Recolectores (Actions, n8n, Perú) |
| [A4 · Descarga en GitHub Actions y respaldo por fuente](#a4) | La escalera de respaldo de cada fuente en la corrida diaria: URL oficial, copias del Perú, de n8n y de la consola, espejos, Internet Archive y publicación anterior, con sus plazos y su procedencia. | Descarga en GitHub Actions (Fetcher), Internet Archive (Wayback), Publicación anterior (data/ en vivo), Caché de Actions: feeds reader | Recolectores (Actions, n8n, Perú), Respaldo |
| [A5 · Actualización diaria: fuentes oficiales, series y señales](#a5) | La actualización diaria: disparadores, preparación del job build, lectura del ENFEN y su informe técnico, NOAA, IGP e IMARPE, series, señal GRD, vigencia e incidencias. | Actualización diaria (observatory.yml), Lectura de fuentes oficiales, Series, estados y señal GRD, Registro de incidencias, Datos de referencia: lugares y umbrales | Pipeline diario |
| [A6 · Noticias y alertas: lectura, filtro, histórico y lugar](#a6) | Las noticias y alertas en la corrida diaria: descarga, lectura tolerante, filtro de relevancia y peligros, histórico de solo anexar con su copia y ubicación por UBIGEO con las correcciones de la consola. | Noticias y alertas: lectura y filtro, Histórico de noticias (solo anexar), Ubicación y correcciones de lugar | Noticias, Pipeline diario |
| [A7 · Consolas de revisión en Cloudflare](#a7) | Cuentas y sesión, correcciones de lugares guardadas en D1 y leídas por el pipeline, y la subida de PDF a la rama data-manual con su aviso de actualización. | Consola de lugares (/admin/), Consola de documentos (/admin/documentos.html), Revisores de lugares, Rama data-manual | Consola de lugares y documentos |
| [A8 · Publicación, despliegue y archivo](#a8) | Escritura y validación de data/, pruebas en el navegador, artefactos, despliegue y verificación, y el job archive que solo agrega a data-archive. | Escritura y validación de la publicación, Archivos publicados (data/), Despliegue y verificación, Job archive, Rama data-archive | Publicación, Respaldo |
| [A9 · El sitio en el navegador](#a9) | Dónde se aloja, cómo carga los datos y comprueba su coherencia, sus 13 vistas con la procedencia de cada valor y quién lo usa. | Sitio en vivo (SITE_URL), Sitio web (13 vistas), Público, Analítica anónima (/api/ab y /api/uso) | Sitio |
| [A10 · Vigilancia, avisos y mantenimiento](#a10) | Informe de la corrida, latido de los recolectores, issues por huella, vigilantes, correo, mantenimiento de los flujos programados y las herramientas de desarrollo. | Vigilante de GitHub (watchdog.yml), Vigilante n8n (fuera de GitHub), Issues de incidencias (incidente-datos), Herramientas de desarrollo, Mantenedores y propietario | Operación y vigilancia |
| [A11 · Memoria de desastres: catálogo histórico, indicadores y pestaña](#a11) | Fuentes de desastres pasados, cosecha reanudable en GitHub Actions, lectura, clasificación, ubicación y enlace de registros, indicadores por área, archivos publicados y la pestaña. | Archivos de desastres pasados (66 fuentes), Cosecha del catálogo histórico (memoria-cosecha.yml), Catálogo histórico e indicadores (build_historico) | Memoria de desastres |
| [A12 · Mapa de alertas: nivel y zonas de cada aviso](#a12) | El nivel y las zonas de los avisos: la lista oficial del SENAMHI, los mapas diarios de su GeoServer, los avisos nuevos que la lista aún no trae, nivel por distrito en una grilla, boletines de corto plazo del COEN, el color de hoy con rayas de lo que viene y la vigilancia del mapa gris. | Nivel y zonas de los avisos | Pipeline diario, Sitio |
| [A13 · Boletín de eventos El Niño: armado, suscripción y correo](#a13) | El boletín: entradas, departamentos y orden, ediciones y reglas de aviso, archivos publicados, la pestaña, la suscripción con doble confirmación en Cloudflare y el envío por n8n y Gmail. | Boletín de eventos El Niño, Suscripción al boletín (/api/boletin/*), Correo del boletín (n8n y Gmail) | Boletín por correo, Publicación |
| [A14 · Calidad de los datos: deriva, rangos, contrastes y auditoría](#a14) | Las defensas contra los cambios silenciosos de las fuentes: páginas de verificación, huella del formato, rangos en dos niveles, comparación con lo publicado, base declarada, contraste entre fuentes, simulador de deriva, prueba de estrés, techo de complejidad y la auditoría semanal. | Auditoría semanal de deriva (drift-audit.yml) | Operación y vigilancia, Pipeline diario |
| [A15 · Tablero: datos externos, lo que viene y dengue](#a15) | La mitad externa del Tablero: fuentes que se leen, los cuatro robots, el contrato de cada documento, las ramas data-ecmwf y data-dengue, el envío a la API, la página pública del dengue y qué pasa cuando algo falla. | Fuentes del Tablero, Robot del Tablero: lo de hoy, Lo que viene: lluvia, ríos, deslizamientos y dengue, Ramas data-ecmwf y data-dengue | Tablero |
| [A16 · Tablero: datos internos, consola y pantallas](#a16) | Datos internos del Tablero: roles, consola de carga, API /api/tablero/* con su base D1, revisiones y choques, modo de ejemplo o real, ingesta de los robots, las pantallas, las dos páginas públicas, la impresión y qué se ve cuando un dato falta o es viejo. | API del Tablero (/api/tablero/*), Consola del Tablero (/admin/tablero.html), Pantallas del Tablero (/tablero/), Áreas que usan el Tablero | Tablero |
| [A17 · Tablero: tormentas, lluvia fuerte en las próximas 6 horas](#a17) | La lluvia del satélite GOES-19 y dos modelos del tiempo, el cálculo en una Mac o en Google Cloud, el contrato y el envío con su propio token, lo que guarda cada equipo, la página pública con los lugares propios y qué pasa cuando el cálculo se atrasa o falta. | Tormentas: lluvia fuerte en las próximas 6 horas | Tablero |

<a id="a1"></a>

#### Anexo A1 · Fuentes, alcance y registro

Qué vigila el observatorio y cómo se decide, URL por URL, quién la descarga. Cada lunes se mide desde dónde responde cada dirección (GitHub Actions en Azure, n8n en AWS y el equipo en el Perú) y el registro asigna cada una a un recolector. Nadie pide lo que robots.txt prohíbe, salvo las búsquedas de Google Noticias, que se leen como lo hace un lector de feeds, y las entidades públicas del Perú, cuya información es pública.

![Anexo A1: Fuentes, alcance y registro](anexos/a1.svg)

_In English: [anexos/a1-en.svg](anexos/a1-en.svg)._

<details><summary>A1 en texto: 15 pasos, 10 conexiones y 7 casos de falla</summary>

| Paso | Dónde | Qué hace | Tecnología |
|---|---|---|---|
| **ENFEN: comunicado oficial** | Fuentes oficiales | Trae el estado de alerta El Niño o La Niña Costero. Portal (API de WordPress y listado /comunicados/) y su réplica en la DHN; el repositorio del IMARPE recibe cada documento unos 3 días después. _el portal hoy también responde a Actions._ | WordPress API, DSpace API, PDF |
| **IGP: ICEN mensual** | Fuentes oficiales | El Índice Costero El Niño en texto, solo por http: por https no responde desde ninguna red. | ICEN.txt |
| **NOAA: 17 productos** | Fuentes oficiales | OISST semanal y mensual, RONI, ONI, SOI, presiones de Tahití y Darwin, vientos a 850 hPa, contenido de calor, D20 de GODAS, la discusión ENSO y Niño 3.4 ERSSTv6 mensual (detrend y relativo, para contrastar con PSL) (CPC); ERSSTv6 Niño 1+2 y 3.4 (PSL). _críticos: OISST semanal, RONI y discusión ENSO._ | texto, HTML, GRIB1 |
| **IMARPE: boletín semanal** | Fuentes oficiales | Anomalía de temperatura bajo la superficie frente a Paita y Chicama (BS-OBP), con su cita. Se lee los domingos por la API del repositorio del IMARPE. | DSpace API, PDF |
| **14 páginas del Perú** | Fuentes oficiales | Web del SENAMHI y su servicio de avisos, GeoServer IDESEP, SNIRH de la ANA, IMARPE y CENEPRED. De ellas se lee la lista de avisos meteorológicos del SENAMHI (A12); las demás se guardan como archivo. Las geobloqueadas solo las baja el Perú. |  |
| **15 fuentes de alertas** | Alertas y noticias | COEN del INDECI (solo desde el Perú), SENAMHI (Telegram y 4 capas de su GeoServer IDESEP, con GEOSINPAD de respaldo), NASA FIRMS, USGS, DHN, PTWC e IGP (CENVUL), cada una en su formato. Ver [A12](#a12). | RSS, GeoJSON, ArcGIS, CSV, HTML |
| **89 feeds de medios y del Estado** | Alertas y noticias | Estado (33, sobre todo búsquedas en gob.pe), medios nacionales (13), regionales de 19 departamentos (27), radios (11) e internacionales (5). | RSS, Atom, JSON Feed, gob.pe |
| **Google Noticias: 64 búsquedas** | Alertas y noticias | Por departamento (25), nacionales (2), mundial (1) y de medios sin feed propio (36; 26 son secciones de RPP, que retiró sus feeds el 18-12-2026). Su robots.txt las prohíbe: se leen como un lector de feeds. _como mucho cada 20 h, solo desde main._ |  |
| **robots.txt de cada servidor** | Alertas y noticias | Las reglas de cada sitio para robots, leídas según la RFC 9309: gana la regla más larga y, en un empate, Allow. | reach.py |
| **Sondeo de alcance** | Medición semanal | Lee robots.txt y pide cada URL del registro desde Actions. Juzga la respuesta como n8n y el Perú, contra lo que el registro espera: ok, 403, 4xx, 5xx, tiempo, conexión, DNS, TLS, verificación antirobots, vacía (también otro formato o un feed sin entradas) o prohibida. Una verificación se anota y nunca se evade. _lunes 04:17 Lima, a mano, por el vigilante o al cambiar el medidor._ | probe-sources.yml, probe_sources.py, httpx |
| **Lo medido por n8n y el Perú** | Medición semanal | Suma el index.json de data-n8n y de data-peru (con las mediciones extra del Perú) y, a mano con --import, el informe del flujo de validación de n8n. Ver [A2](#a2), [A3](#a3). |  |
| **reachability.json** | Medición semanal | Cada medición por red (actions, n8n, peru) y punto de medición, con clase, código HTTP y fecha. Un geobloqueo solo queda confirmado (geoblocked) cuando el Perú mide la URL y responde. | JSON |
| **Armado del registro** | Registro (registry/) | Junta los catálogos del código (168 feeds, 19 fuentes ENSO, 4 listados de documentos, el escenario del CENEPRED, los daños del SINPAD, 17 servidores con archivos de desastres y 14 páginas del Perú: 224 fuentes) con las mediciones. Regla: solo el Perú pide lo geobloqueado; nadie pide lo prohibido por robots.txt (salvo los feeds reader, solo Actions); lo demás, Actions y n8n, salvo las fuentes con n8n: false. _--check falla si no está al día._ | build_registry.py, registry.py |
| **sources.json** | Registro (registry/) | Por URL: estado (abierta, prohibida, geobloqueo confirmado o sospechado, sin medir o caída), canales y lo que se sabe de su robots.txt (permitido, prohibido o sin leer). Los números al día salen del propio archivo; el sitio muestra el estado de cada fuente en la última corrida. _commit en main (protegida: por PR); en otras ramas, a bot/registry/._ | enso-source-registry/1 |
| **Quién lo sigue** | Registro (registry/) | GitHub Actions en cada corrida; n8n a las 22:50 (de main o su copia incluida); el equipo del Perú a las 21:00 (con su token, o la copia del kit). Ver [A2](#a2), [A3](#a3), [A4](#a4). |  |

| N.º | De → a | Qué viaja, cuándo y por qué |
|---|---|---|
| 1 | robots.txt de cada servidor → Sondeo de alcance | **robots.txt primero.** Antes de medir, el sondeo lee el robots.txt de cada servidor. Una ruta prohibida queda robots-disallowed y no se pide. |
| 2 | ENFEN: comunicado oficial → Sondeo de alcance | **URL oficiales y espejos.** Se mide cada URL de las fuentes oficiales, también las de respaldo (réplica de la DHN, repositorio del IMARPE). _lunes 04:17 Lima._ |
| 3 | 14 páginas del Perú → Sondeo de alcance | **páginas de archivo.** Las 14 páginas del Perú no se piden en la corrida diaria (la lista de avisos del SENAMHI se lee de la copia del Perú), pero el sondeo sí las mide. |
| 4 | 15 fuentes de alertas → Sondeo de alcance | **feeds de alertas y noticias.** Los 168 feeds se miden igual: así se sabe cuáles responden desde Actions y desde n8n. |
| 5 | Lo medido por n8n y el Perú → reachability.json | **mediciones de n8n y del Perú.** El último intento de n8n cuenta como medición de la red n8n; una copia arrastrada cuenta como su último fallo. Del Perú, el resultado de cada URL y sus mediciones extra. |
| 6 | Sondeo de alcance → reachability.json | **mediciones de Actions.** El sondeo escribe lo medido desde GitHub Actions, por red y punto de medición. |
| 7 | reachability.json → Armado del registro | **todas las mediciones.** Enseguida corre build_registry: los canales siguen las mediciones nuevas. |
| 8 | Armado del registro → sources.json | **genera y valida.** Escribe el estado y los canales de cada URL. En main el sondeo hace commit de registry/ (si está protegida, espera un PR en bot/registry-pr/main); en otra rama, a bot/registry/&lt;rama>. |
| 9 | Google Noticias: 64 búsquedas → sources.json | **excepción: Google Noticias.** Las 64 búsquedas de Google Noticias quedan solo para Actions, como un lector de feeds: un intento, como mucho cada 20 h. |
| 10 | sources.json → Quién lo sigue | **plan de canales por URL.** Los tres recolectores leen la misma lista: cada uno pide solo las URL que le tocan. |

**Si algo falla:**

- **El robots.txt de un servidor no responde (5xx o sin respuesta).** Esa semana no se le pide nada a ese servidor, salvo que sea de una entidad pública del Perú; sus URL quedan como estaban.
- **Una URL solo falla desde EE. UU..** Queda como geobloqueo sospechado y pasa al equipo del Perú, que la confirma con sus mediciones.
- **Aparece una verificación antirobots.** Se anota como challenge y nunca se evade: la URL pierde ese canal.
- **GitHub apagó o se saltó el sondeo.** El registro anterior sigue valiendo; el job keepalive y el vigilante reactivan probe-sources, y sin una sonda buena en main en 8 días el vigilante la relanza.
- **Un recolector no puede leer el registro de GitHub.** n8n usa la copia incluida al construir el flujo y el Perú la del kit (avisa si tiene más de 14 días).
- **El sondeo corre en otra rama.** El resultado va a bot/registry/<rama> y no cambia lo que usa la producción.
- **La rama principal está protegida y no acepta el registro nuevo.** Queda en bot/registry-pr/main y un issue trae el enlace para abrir el PR. Hasta fusionarlo, Actions, el Perú y n8n siguen con el registro anterior, también con lo que la medición restringe por robots.txt: el issue lo lista.

</details>

<a id="a2"></a>

#### Anexo A2 · Recolector en el Perú: el servidor local

Un programa en Python en una computadora dentro del Perú (Windows, macOS o Linux) baja cada noche lo que no responde fuera del país y lo sube a la rama data-peru. Una persona lo instala con el kit; si el equipo estuvo apagado, la recolección se recupera sola.

![Anexo A2: Recolector en el Perú: el servidor local](anexos/a2.svg)

_In English: [anexos/a2-en.svg](anexos/a2-en.svg)._

<details><summary>A2 en texto: 21 pasos, 21 conexiones y 8 casos de falla</summary>

| Paso | Dónde | Qué hace | Tecnología |
|---|---|---|---|
| **Kit del recolector** | Instalación, tarea y avisos | recolector-kit.yml arma el .zip con el código, los instaladores y una copia del registro, lo instala de prueba en Windows, macOS y Linux y lo publica en la versión recolector-kit. _al fusionar cambios del kit, de python/enso/ o del registro._ | GitHub Actions, GitHub Releases |
| **Responsable del equipo** | Instalación, tarea y avisos | Baja el kit, ejecuta INSTALAR y pega un token de GitHub de grano fino (solo este repositorio, Contents de lectura y escritura). Un kit nuevo se instala con ACTUALIZAR. |  |
| **Tarea programada** | Instalación, tarea y avisos | 21:00 Lima y luego cada 30 min hasta las 23:30, además de al iniciar sesión o al encender. Cada disparo corre collector_service --programado. | Programador de tareas, launchd, cron, systemd, Docker |
| **VERIFICAR** | Instalación, tarea y avisos | Revisa Python, git, el token y su vencimiento, el acceso a las fuentes, la tarea programada y la edad de la última copia; deja un informe en logs/ para enviarlo. | collector_check.py |
| **Aviso en el escritorio** | Instalación, tarea y avisos | Tras 2 fallas seguidas, o si el token vence en menos de 21 días, avisa en el escritorio (una vez por día). El resultado de cada corrida queda en estado.json. |  |
| **Arranque de la corrida** | Cada noche en el equipo | Toma el token de .env, escribe un registro rotativo que nunca muestra el token, toma el candado (no corre dos veces) y solo sigue si falta la copia de las 21:00 de hoy. _una corrida colgada se corta a los 45 min._ | collector_service.py |
| **Token y registro** | Cada noche en el equipo | Comprueba el token con la API de GitHub y anota cuándo vence. Lee registry/sources.json de main con el token; si no puede, usa la copia del kit. Ver [A1](#a1). | GitHub API |
| **Descarga** | Cada noche en el equipo | Pide las 21 URL de su lista fija y las peru-server del registro que no estén en ella, cada una con sus alternativas: 30 con el registro del 24-12-2026. Clasifica cada respuesta como Actions y n8n: no guarda verificaciones antirobots ni formatos inesperados. _40 s por pedido, 25 min en total._ | peru_collector.py, httpx, reach.py |
| **PDF del ENFEN, del COEN y enlaces** | Cada noche en el equipo | Del ENFEN, los PDF de los comunicados y de los dos últimos informes técnicos (hasta 20 MB), también del repositorio del IMARPE, con los boletines BS-OBP. Del COEN, la página y el PDF de hasta 80 publicaciones por noche, los avisos primero y sin repetir las que la copia ya tiene. Del CENEPRED, el ZIP de 3 escenarios. |  |
| **Cuenta de muertes del SINADEF** | Cada noche en el equipo | Cuenta las muertes por mes y departamento mientras baja el archivo, en 10 minutos como máximo. No guarda ni sube ninguna línea: a la rama van solo los totales. Si el archivo no cambió, vale la cuenta publicada, hasta 72 h. Ver [A15](#a15). | sinadef.py, zip_corrido.py |
| **Mediciones extra** | Cada noche en el equipo | Mide, sin guardarlas, hasta 60 URL del registro sin medición desde el Perú (sin medir, geobloqueo sospechado o caídas): así el registro puede confirmar un geobloqueo. Ver [A1](#a1). |  |
| **Copia de la noche** | Cada noche en el equipo | index.json (cada URL con estado, clase, sha256 y archivo), files/ y heartbeat.json. Conserva hasta 72 h la copia buena de una URL que hoy falló, marcada carried. | enso-relay/1 |
| **robots.txt en vivo** | Fuentes en el Perú | Se lee antes de pedir: no se pide una ruta prohibida, y si el robots.txt no responde no se le pide nada a ese servidor. En las entidades públicas del Perú (.gob.pe, .mil.pe) solo se respeta su Crawl-delay. |  |
| **Portal del ENFEN** | Fuentes en el Perú | API de WordPress y listado /comunicados/, con los PDF. Hoy también responde a Actions; en octubre de 2026 su DNS no resolvía desde EE. UU.: esta copia queda por si vuelve a pasar. |  |
| **ICEN por http (IGP)** | Fuentes en el Perú | Copia propia del ICEN: si el IGP deja de responder a la nube, sigue llegando desde el Perú. Por https no responde ni desde el Perú. |  |
| **SENAMHI, ANA, IMARPE…** | Fuentes en el Perú | Las 14 páginas de su lista fija. Entre ellas está el servicio de avisos meteorológicos de la aplicación del SENAMHI, que solo responde desde el Perú: de esa copia salen el número, el nivel y la vigencia de cada aviso (A12). Las demás se guardan como archivo. Ver [A12](#a12). |  |
| **Portal del COEN (INDECI)** | Fuentes en el Perú | Sus dos feeds de reportes y avisos. El feed trae pocas publicaciones por página: se recorre hacia atrás hasta 72 h. No responde fuera del Perú desde el 21-12-2026. Ver [A6](#a6). | RSS, PDF |
| **Archivo del SINADEF (Minsa)** | Fuentes en el Perú | Datos abiertos: una línea por persona fallecida, por cualquier causa. Pesa 690 MB y solo responde desde el Perú. Lo usa el Tablero, no el sitio. | ZIP, CSV |
| **Rama data-peru** | En GitHub | Cada subida reemplaza el contenido; el historial de git guarda las anteriores. El pipeline usa copias de hasta 7 días y avisa a las 36 h. Ver [A4](#a4). | git push, enso-relay/1 |
| **Solo el latido** | En GitHub | Si ninguna fuente respondió, sube solo heartbeat.json («sin-fuentes») y deja intacta la última copia buena: así se distingue un equipo apagado de unas fuentes caídas. |  |
| **Pide actualizar el sitio** | En GitHub | Tras subir una copia manda repository_dispatch enso-refresh: la actualización diaria corre enseguida en vez de esperar a las 23:37. Ver [A5](#a5). | GitHub API |

| N.º | De → a | Qué viaja, cuándo y por qué |
|---|---|---|
| 1 | Kit del recolector → Responsable del equipo | **kit .zip y VERIFICAR.** La persona baja recolector-peru.zip de la versión recolector-kit. El equipo no se actualiza solo. |
| 2 | Responsable del equipo → Tarea programada | **INSTALAR con el token.** El instalador guarda el token en .env, instala Python y git si faltan y registra la tarea de las 21:00. |
| 3 | Responsable del equipo → VERIFICAR | **corre VERIFICAR.** Revisa el equipo y deja el informe para quien mantiene el sitio; con --probar-tarea dispara la tarea real. |
| 4 | Tarea programada → Arranque de la corrida | **21:00 y reintentos.** Cada disparo corre el servicio; si la copia de hoy ya está, no hace nada. Así recupera una noche con el equipo apagado. _21:00 a 23:30 Lima._ |
| 5 | Arranque de la corrida → Token y registro | **token de .env.** Sin token no se puede subir: la corrida termina con un mensaje claro y la pista para resolverlo. |
| 6 | Token y registro → Descarga | **lista fija y peru-server.** Las URL de su lista fija más las que el registro asigna al Perú, y sus reglas para seguir PDF. |
| 7 | robots.txt en vivo → Descarga | **reglas de robots.txt.** Una ruta prohibida no se pide; si el robots.txt no responde, ese servidor queda sin pedir esta noche. |
| 8 | Portal del ENFEN → Descarga | **API, listado y PDF.** El comunicado oficial llega aunque el portal no responda a la nube. |
| 9 | ICEN por http (IGP) → Descarga | **ICEN http.** Se guarda igual que las demás, por si el pedido de Actions falla. |
| 10 | SENAMHI, ANA, IMARPE… → Descarga | **lista de avisos y archivo.** La lista de avisos del SENAMHI la lee la corrida diaria; las demás se guardan en original, para cuando haya un lector. |
| 11 | Portal del COEN (INDECI) → Descarga | **feeds, páginas y PDF.** El COEN publica unas 40 veces al día y la corrida es una por noche: por eso se piden también las páginas anteriores del feed. ENSO_COEN_BACK_HOURS amplía las 72 h en una corrida a mano. |
| 12 | Archivo del SINADEF (Minsa) → Cuenta de muertes del SINADEF | **690 MB, sin guardarlos.** Se lee por partes. El servidor dice al empezar si el archivo cambió desde la última cuenta. |
| 13 | Descarga → PDF del ENFEN, del COEN y enlaces | **listados → PDF.** Los PDF se buscan en los listados y feeds que respondieron esta noche. |
| 14 | PDF del ENFEN, del COEN y enlaces → Cuenta de muertes del SINADEF | **después, el archivo grande.** Va después de las demás fuentes: si tarda o falla, la copia de esas ya está hecha. |
| 15 | Cuenta de muertes del SINADEF → Mediciones extra | **URL sin medir.** Con el tiempo que queda mide las URL del registro que nadie midió desde el Perú. |
| 16 | Mediciones extra → Copia de la noche | **mediciones en index.json.** Las mediciones van en index.json y el sondeo semanal las suma al registro. |
| 17 | Rama data-peru → Copia de la noche | **copias de hasta 72 h.** Antes de subir lee la copia anterior y conserva la de cada URL que hoy falló, marcada carried. |
| 18 | Copia de la noche → Rama data-peru | **commit y push.** git sin ayudantes de credenciales ni ventanas: en una tarea programada nadie las contestaría. |
| 19 | Copia de la noche → Solo el latido | **nada respondió.** Una copia vacía reemplazaría a la última buena: solo se sube el latido. |
| 20 | Rama data-peru → Pide actualizar el sitio | **tras subir.** Si hay una corrida en curso, la nueva queda en cola. Si el aviso falla, la corrida de las 23:37 usa la copia igual. |
| 21 | Arranque de la corrida → Aviso en el escritorio | **fallas o token por vencer.** El estado de cada corrida decide si hay que avisar a la persona. |

**Si algo falla:**

- **El equipo estaba apagado a las 21:00.** La tarea corre al encender o al iniciar sesión y recupera la copia del día; si no, Actions usa n8n, el Internet Archive o el último dato.
- **Ninguna fuente responde ni desde el Perú.** Se sube solo el latido «sin-fuentes»: la copia anterior vale hasta 7 días y a las 36 h se abre relay-sources-down.
- **Una URL falla esta noche.** Se conserva su última copia buena de hasta 72 h, marcada carried, con lo que pasó esta noche.
- **El token vence o no tiene permiso.** La comprobación previa falla con la pista para resolverlo; el aviso de escritorio y relay-token-expiring avisan desde 21 días antes.
- **La corrida se cuelga o el sistema la detiene.** Se corta a los 45 min y un candado viejo no frena la siguiente; un apagado o una reinstalación no cuentan como falla.
- **No se pudo pedir la actualización.** La copia ya está subida: la corrida de las 23:37 la usa.
- **El COEN publicó más de lo que cabe en una noche.** Se bajan 80 publicaciones, los avisos primero, y el resto queda para la noche siguiente. Si una publicación no llega en ninguna copia, la actualización anota coen-feed-gap.
- **El Minsa cambia su archivo o la cuenta no termina.** Las demás fuentes suben igual. El Tablero sigue con la cuenta anterior y su fecha; a las 36 h se abre relay-sinadef-missing. Si cambiaron las columnas, se corrige sinadef.py y el equipo necesita un kit nuevo.

</details>

<a id="a3"></a>

#### Anexo A3 · n8n en la nube (AWS): segunda copia y flujos auxiliares

Siete flujos de n8n corren fuera de GitHub, en el n8n de un colega en AWS (EE. UU.). El recolector deja cada noche una segunda copia de todo lo que no está bloqueado ni prohibido, falle o no Actions; los otros vigilan el sitio, piden a su hora las corridas del Tablero, miden el alcance a pedido, ayudan a leer informes con un modelo de lenguaje y envían el boletín por correo (dos flujos, anexo A13). El código de cada nodo vive en el repositorio (n8n/) y se arma con build.mjs.

![Anexo A3: n8n en la nube (AWS): segunda copia y flujos auxiliares](anexos/a3.svg)

_In English: [anexos/a3-en.svg](anexos/a3-en.svg)._

<details><summary>A3 en texto: 17 pasos, 14 conexiones y 6 casos de falla</summary>

| Paso | Dónde | Qué hace | Tecnología |
|---|---|---|---|
| **Código de los nodos** | Repositorio (n8n/) | lib/ (clasificador de respuestas y bloqueos, SHA-256 y SHA-1, PDF del ENFEN, armado de la copia) y nodes/ (cuerpo de cada nodo Code). No se edita en la interfaz de n8n. | JavaScript, Node 22 |
| **build.mjs → dist/** | Repositorio (n8n/) | Arma los 7 flujos importables e incluye una copia del registro. n8n.yml comprueba que dist/ coincide con el código y los prueba en n8n real con una API de GitHub falsa. Aparte arma una propuesta que no está activa: los cortes de luz de Osinergmin. | node --test, n8n en Docker |
| **Colega que opera n8n** | Repositorio (n8n/) | Importa los flujos de dist/, elige la credencial de GitHub (token de grano fino, Contents de lectura y escritura, 1 año) y activa los programados; puede asignarles un Error workflow que avise por correo. |  |
| **Disparador y configuración** | Recolector: cada día 22:50 Lima | cron 50 22 * * * en la zona America/Lima, o «Ejecutar a mano». Configuración: repositorio, rama data-n8n, 72 h de arrastre y 8 MB por archivo. | Schedule Trigger, Set |
| **Leer registro y copia anterior** | Recolector: cada día 22:50 Lima | Lee registry/sources.json de main por la API de GitHub y el index.json actual de data-n8n. Ver [A1](#a1). | HTTP Request |
| **Fuentes** | Recolector: cada día 22:50 Lima | Se queda con las URL que el registro da a n8n (y sus réplicas): omite las prohibidas, las reader, las que solo responden desde el Perú y las fuentes con n8n: false. Si nadie leyó el robots.txt de un servidor, lo lee primero. | Code |
| **Descarga, una por una** | Recolector: cada día 22:50 Lima | Una URL a la vez, hasta 10 redirecciones y 40 s de plazo; «Analizar» clasifica cada respuesta con el mismo criterio que Actions y el Perú. | Split in Batches, HTTP Request, Code |
| **Segunda pasada** | Recolector: cada día 22:50 Lima | Tras 30 s reintenta lo que falló por causas pasajeras (tiempo, conexión, 5xx, 429) con 60 s de plazo, y baja los PDF del ENFEN, los enlaces que pide el registro y las URL cuyo robots.txt acaba de leer y las permite. | Wait, Code |
| **Preparar copia** | Recolector: cada día 22:50 Lima | Une las dos pasadas y arma index.json y heartbeat.json (enso-relay/1), con el vencimiento de la credencial de GitHub. Conserva hasta 72 h la copia buena de una URL que hoy falló, marcada carried. | Merge, Code |
| **Crear blobs** | Hacia GitHub | Sube solo los archivos nuevos, uno cada 0,8 s; los que ya están en la rama se reutilizan por su SHA-1 de git. | POST git/blobs |
| **Árbol y commit sin padre** | Hacia GitHub | Arma el árbol con index.json, heartbeat.json y files/, y un commit sin padre: la rama guarda solo la última copia. | git/trees, git/commits |
| **Rama data-n8n** | Hacia GitHub | Mueve la rama al commit nuevo (o la crea). index.json y heartbeat.json van siempre, aunque nada responda. _el pipeline la usa hasta 72 h._ Ver [A4](#a4). | git/refs |
| **Avisar al sitio (apagado)** | Hacia GitHub | Puede mandar repository_dispatch enso-refresh al terminar; viene desactivado. El permiso de escritura del token (Contents) ya alcanza para activarlo. Ver [A5](#a5). |  |
| **Vigilante del sitio** | Otros flujos | Cada 6 horas lee data/manifest.json; si no responde o tiene más de 30 h, la ejecución falla y avisa el Error workflow, aunque GitHub esté apagado. Ver [A10](#a10). | Schedule Trigger, HTTP Request |
| **Reloj del Tablero** | Otros flujos | Pide a GitHub las corridas del Tablero: lo de hoy en el minuto 7 de cada hora, y lo que viene a las 04:40, 06:25, 16:40 y 18:25 de Lima. Los turnos de GitHub llegan horas tarde y quedan como respaldo. Usa la credencial del recolector; no pide nada hasta que se activa. Ver [A15](#a15). | Schedule Trigger, repository_dispatch |
| **Validación de fuentes** | Otros flujos | A mano: baja cada URL del registro con las mismas dos pasadas y entrega un informe CSV; el sondeo semanal lo importa como medición de la red n8n. n8n.yml lo corre los lunes desde Actions, repartido en 4 partes por servidor que corren en paralelo y se juntan en un informe. Ver [A1](#a1). | Convert to File |
| **Extractor de informes** | Otros flujos | Webhook con token: cuando el lector de los informes del ENFEN falla, el pipeline le pide una lectura a OpenAI (temperatura 0, JSON con la cita de cada valor). Solo deja una propuesta para revisión. Ver [A5](#a5). | Webhook, OpenAI |

| N.º | De → a | Qué viaja, cuándo y por qué |
|---|---|---|
| 1 | Código de los nodos → build.mjs → dist/ | **código y registro.** build.mjs inserta el código de lib/ y nodes/ en cada nodo y una copia del registro de fuentes. |
| 2 | build.mjs → dist/ → Colega que opera n8n | **flujos de dist/.** Los nodos se regeneran con build.mjs: un cambio se importa de nuevo, no se edita en n8n. |
| 3 | Colega que opera n8n → Disparador y configuración | **importa, credencial y activa.** Elige la credencial «GitHub ENSO (n8n)» en cada nodo que habla con GitHub y activa el flujo. |
| 4 | Disparador y configuración → Leer registro y copia anterior | **22:50 Lima.** Corre cada noche, haya fallado Actions o no: la copia ya está lista cuando la corrida de las 23:37 la busca. _diario 22:50 Lima._ |
| 5 | Leer registro y copia anterior → Fuentes | **registro y copia anterior.** Si el registro de GitHub no se puede leer, usa la copia incluida al construir el flujo. |
| 6 | Fuentes → Descarga, una por una | **URL asignadas a n8n.** Solo las que el registro da a n8n: los tres recolectores leen la misma lista. |
| 7 | Descarga, una por una → Segunda pasada | **fallas pasajeras.** Lo que falló por tiempo, conexión, 5xx o 429 se reintenta una vez; si no hay nada que reintentar, esta rama no corre. |
| 8 | Descarga, una por una → Preparar copia | **primera pasada.** Las respuestas buenas de la primera pasada van directo a la copia. |
| 9 | Segunda pasada → Preparar copia | **segunda pasada.** «Unir pasadas» junta las dos antes de armar la copia. |
| 10 | Preparar copia → Crear blobs | **archivos nuevos.** Los archivos que no cambiaron reutilizan su blob: la subida es pequeña. |
| 11 | Crear blobs → Árbol y commit sin padre | **blobs listos.** Con los blobs se arma el árbol y el commit. |
| 12 | Árbol y commit sin padre → Rama data-n8n | **commit sin padre.** La rama se reemplaza (force): el historial no crece; data-archive guarda lo que el pipeline usa. |
| 13 | Rama data-n8n → Leer registro y copia anterior | **copia anterior (72 h).** Su nodo «Leer copia anterior» lee data-n8n para conservar las URL que esta noche fallaron. |
| 14 | Rama data-n8n → Avisar al sitio (apagado) | **opcional.** Si se activa, la actualización corre enseguida; si no, la de las 23:37 usa la copia. |

**Si algo falla:**

- **Una URL falla en la primera pasada.** La segunda pasada la reintenta tras 30 s; si sigue fallando se conserva su copia buena de hasta 72 h.
- **Nada responde esta noche.** index.json y heartbeat.json se publican igual: el pipeline ve que n8n corre y que son las fuentes las que no responden (relay-n8n-sources-down).
- **Vence el token de GitHub (1 año).** La actualización diaria avisa desde 21 días antes (relay-token-expiring), con la fecha que n8n anota; si vence, la copia deja de subir, la ejecución queda en rojo y a las 36 h el pipeline abre relay-n8n-stale.
- **n8n no puede leer el registro de GitHub.** Usa la copia del registro incluida al construir el flujo.
- **OpenAI falla o responde algo inválido.** El extractor responde 502 o el pipeline rechaza la propuesta; el informe anterior se conserva marcado arrastrado.
- **El sitio cambia de dirección (un dominio propio).** El vigilante viene con https://enso-peru.pages.dev/: se construye con N8N_SITE_URL o se cambia en su nodo Configuración tras cada importación.

</details>

<a id="a4"></a>

#### Anexo A4 · Descarga en GitHub Actions y respaldo por fuente

Cómo la actualización diaria consigue cada dato: sigue el registro, pide la URL oficial desde servidores de GitHub en EE. UU. y, si no responde, baja una escalera de respaldos hasta el último dato bueno ya publicado. Cada respuesta queda con su canal, URL, fecha y sha256.

![Anexo A4: Descarga en GitHub Actions y respaldo por fuente](anexos/a4.svg)

_In English: [anexos/a4-en.svg](anexos/a4-en.svg)._

<details><summary>A4 en texto: 16 pasos, 16 conexiones y 7 casos de falla</summary>

| Paso | Dónde | Qué hace | Tecnología |
|---|---|---|---|
| **Plan de canales** | Antes de pedir | registry/sources.json dice quién pide cada URL: una que no se asigna a Actions, o cuyo robots.txt nadie pudo leer, se lee primero de las copias (sin copia se pide directo, una sola vez si no es de Actions); una prohibida por robots.txt no se pide. Ver [A1](#a1). | registry.url_channels |
| **Estado de los feeds reader** | Antes de pedir | reader-state.json en la caché de Actions: cuándo se pidió cada feed reader y sus notas aún no publicadas. Se restaura al empezar y se guarda al final aunque la corrida falle; solo en main. _mínimo 20 h entre pedidos._ | actions/cache |
| **Plazos** | Antes de pedir | Fuentes oficiales: 8 min en total y 5 min por pedido; primero ENFEN, ICEN y la discusión ENSO. Noticias: 60 s por feed. Pasado el plazo no se pide nada más. |  |
| **1 · URL oficial** | Escalera por fuente | Hasta 3 intentos con espera creciente ante errores pasajeros (DNS, 5xx, 429, tiempo); 0,8 s entre pedidos al mismo servidor. Con 3 fallos seguidos un servidor recibe 1 intento; con 5, se omite. _canal direct._ | httpx, TLS + intermedios |
| **2 · Copia de un recolector** | Escalera por fuente | La copia de esa misma URL del Perú (hasta 7 días), de n8n (72 h) o de la consola (120 días), con estado 200 y sha256 verificado. Si hay varias, gana la más reciente. _canales relay-peru, relay-n8n y relay-manual._ |  |
| **3 · Espejo oficial** | Escalera por fuente | Lo mismo con cada espejo declarado, en orden (por ejemplo, la réplica del ENFEN en la DHN), y su copia. _canal mirror._ |  |
| **4 · Internet Archive** | Escalera por fuente | La copia más reciente con estado 200, sin cambios. Para el ENFEN, si tiene más de un día y robots.txt lo permite, pide una copia nueva (Save Page Now). Las noticias nunca lo usan. _canales archive y archive-fresh._ |  |
| **5 · Último dato publicado** | Escalera por fuente | Si todo falla, el último dato válido de la publicación anterior, con su fecha real y marcado carried. _canal previous-publication._ |  |
| **data-peru** | Copias y archivo | Copia del equipo del Perú (git, profundidad 1). Por aquí llega también lo que solo responde desde el Perú: el COEN y la lista de avisos del SENAMHI. Aviso a las 36 h; sin rama, relay-missing. Ver [A2](#a2). |  |
| **data-n8n** | Copias y archivo | Copia de n8n en AWS. Aviso a las 36 h; sin rama, relay-n8n-missing. Ver [A3](#a3). |  |
| **data-manual** | Copias y archivo | PDF subidos a mano en la consola de documentos. Que no exista es lo normal. Ver [A7](#a7). |  |
| **web.archive.org** | Copias y archivo | CDX para buscar, id_ para bajar el original y /save/ para una copia nueva (solo con ENSO_ARCHIVE_SAVE=1, en todas las corridas salvo una manual que lo desmarque). | CDX API, Save Page Now |
| **Sitio en vivo (data/)** | Copias y archivo | --previous ${SITE_URL}data: sources/&lt;id>.json, el histórico de noticias, el estado de los feeds y las correcciones de lugar. Distingue «no existe» (404) de «no responde»; lo que arrastra tiene 3 intentos. Ver [A9](#a9). |  |
| **Lector y validación** | Resultado | Cada respuesta pasa a su lector. Si el formato cambió de verdad (FormatChanged), el dato no se publica y se usa el anterior. Ver [A5](#a5). |  |
| **Dato con procedencia** | Resultado | Canal, URL efectiva, fecha de descarga o de la copia, sha256, huella del formato e intentos: todo se publica en sources.json y sources/&lt;id>.json. |  |
| **Incidencias** | Resultado | relay-channel (info), archive-channel (aviso), unreachable, carried-forward y previous-unreachable (tampoco se pudo leer el dato anterior). Una fuente crítica sin dato ni anterior deja la corrida en critical y no se despliega. Ver [A10](#a10). |  |

| N.º | De → a | Qué viaja, cuándo y por qué |
|---|---|---|
| 1 | Plan de canales → 1 · URL oficial | **plan de la URL.** Si la URL es de Actions y su robots.txt se leyó, se pide; si no, primero la copia; si está prohibida, no se pide. Antes del pedido directo a lo que la sonda no cubrió (fuera del registro, de otro canal o sin robots.txt leído) se lee su robots.txt. |
| 2 | Estado de los feeds reader → 1 · URL oficial | **feeds reader: cada 20 h o más.** Un solo intento y sin reintento ante 429 o 5xx; entre lecturas queda el estado de la última. |
| 3 | Plazos → 1 · URL oficial | **plazo de la corrida.** Pasado el plazo, cada fuente sigue con sus copias o con su dato anterior, para que la corrida llegue a publicar. |
| 4 | 1 · URL oficial → 2 · Copia de un recolector | **no responde.** La copia se usa si el pedido falla o si responde algo vacío o de otro tipo. |
| 5 | 2 · Copia de un recolector → 3 · Espejo oficial | **sin copia.** Se pasa al siguiente espejo oficial de la fuente. |
| 6 | 3 · Espejo oficial → 4 · Internet Archive | **espejos fallan.** Con todas las URL agotadas, se busca la copia archivada de cada una. |
| 7 | 4 · Internet Archive → 5 · Último dato publicado | **sin copia archivada.** Si el archivo tampoco tiene una copia, se conserva el último dato bueno. |
| 8 | data-peru → 2 · Copia de un recolector | **copia del Perú.** Hasta 7 días; aviso a las 36 h y relay-goal-missed, con su causa, si falta el PDF del comunicado o del informe. |
| 9 | data-n8n → 2 · Copia de un recolector | **copia de n8n.** Hasta 72 h; aviso a las 36 h. |
| 10 | data-manual → 2 · Copia de un recolector | **PDF subido.** Se busca con la misma URL que el documento (o manual://enfen-informe/&lt;id>). |
| 11 | web.archive.org → 4 · Internet Archive | **CDX e id_.** Pasados los 8 minutos de las fuentes oficiales ya no se consulta. |
| 12 | Sitio en vivo (data/) → 5 · Último dato publicado | **sources/&lt;id>.json.** El dato anterior se lee del sitio publicado, con hasta 3 intentos (también el histórico y el estado de los feeds); si el sitio parece caído, un solo intento por archivo durante 2 min. |
| 13 | 1 · URL oficial → Lector y validación | **la primera respuesta válida.** Cualquier peldaño que responda (directo, copia, espejo o archivo) pasa al lector. |
| 14 | 5 · Último dato publicado → Dato con procedencia | **dato arrastrado.** Marcado carried, con la fecha en que se obtuvo de verdad. |
| 15 | Lector y validación → Dato con procedencia | **dato leído.** El dato, su huella de formato y sus avisos de plausibilidad. |
| 16 | Dato con procedencia → Incidencias | **canal e intentos.** Cada uso de un respaldo deja su incidencia con el detalle de los intentos. |

**Si algo falla:**

- **El portal del ENFEN deja de responder desde EE. UU. (como en octubre de 2026).** Se usa la copia de data-peru, luego la réplica de la DHN y el Internet Archive. Si el sondeo del lunes confirma el corte, el registro lo da al Perú: se lee primero su copia y solo sin ella se intenta una vez.
- **Una rama de copias no existe o no se puede bajar.** La carpeta va vacía y la corrida sigue con los demás respaldos; queda relay-missing o relay-n8n-missing.
- **Un servidor responde muy lento o nada.** Cada pedido tiene un tiempo total; tras 3 fallos el servidor recibe un solo intento y tras 5 se omite en la corrida.
- **El robots.txt de un servidor no responde en la corrida.** Se reintenta una vez; si sigue sin responder, ni el pedido directo de lo que la sonda no leyó ni Save Page Now se hacen, salvo que el registro diera la URL por permitida.
- **Se agotan los 8 minutos.** No se pide nada más: cada fuente sigue con sus copias o con su dato anterior, y la corrida publica.
- **Un dato llega vencido.** Se publica con su fecha real y el sitio muestra «Dato actual no disponible»: nunca se presenta como vigente.
- **Una fuente crítica no tiene dato ni anterior.** La corrida termina en critical y no se despliega: sigue el sitio de ayer.

</details>

<a id="a5"></a>

#### Anexo A5 · Actualización diaria: fuentes oficiales, series y señales

observatory.yml corre el pipeline de Python (python -m enso.observatory) cada noche a las 23:37 Lima, otra vez a las 12:17 y cada vez que alguien lo pide. Lee cada fuente oficial, valida, arma las series y los estados y anota cada problema. Las noticias y los lugares están en el anexo A6; la publicación, en el A8.

![Anexo A5: Actualización diaria: fuentes oficiales, series y señales](anexos/a5.svg)

_In English: [anexos/a5-en.svg](anexos/a5-en.svg)._

<details><summary>A5 en texto: 20 pasos, 19 conexiones y 7 casos de falla</summary>

| Paso | Dónde | Qué hace | Tecnología |
|---|---|---|---|
| **23:37 y 12:17 Lima** | Disparadores | cron 37 4 * * * (04:37 UTC), la corrida de cada noche, y 17 17 * * * (17:17 UTC), la del mediodía, para que los avisos no lleguen a tener un día. El Perú no cambia de hora. |  |
| **Fusión en main o a mano** | Disparadores | Cada push a main publica (salvo cambios solo en .md o docs/). A mano se elige si se piden copias nuevas al Internet Archive. |  |
| **enso-refresh** | Disparadores | repository_dispatch del recolector del Perú, de la consola de documentos o, si se activa, de n8n. Ver [A2](#a2), [A7](#a7). |  |
| **Vigilante** | Disparadores | Relanza la corrida de main si el sitio tiene más de 30 h. Ver [A10](#a10). |  |
| **Cola** | Disparadores | En main, grupo enso-production-publication: una corrida a la vez y una en espera; la que está en curso nunca se cancela. Una de prueba en otra rama va a enso-test-&lt;ref>. |  |
| **Pruebas** | Preparación (job build) | Solo las marcadas «nucleo»: quién entra a las páginas privadas y qué dato interno o código ajeno no puede salir. Si fallan, no se publica. La suite entera corre en cada PR y después de publicar. | pytest |
| **Dirección del sitio** | Preparación (job build) | DEPLOY_TARGET elige GitHub Pages o Cloudflare Pages; con Cloudflare la dirección sale del proyecto y las correcciones de lugar, de /api/geo/overrides. | cloudflare_pages.py |
| **Copias e histórico** | Preparación (job build) | Baja data-peru, data-n8n y data-manual, la copia del histórico de noticias de data-archive y el estado de los feeds reader. Si algo falta, sigue y lo anota. Ver [A4](#a4). | git, gh api, actions/cache |
| **python -m enso.observatory** | Preparación (job build) | --out public/data, --previous ${SITE_URL}data, las copias, el histórico y --fail-on critical. _26 min de límite._ | Python 3.12, httpx |
| **Primero lo crítico** | Fuentes oficiales | ENFEN, ICEN y la discusión ENSO van primero: un mal día de NOAA no deja sin leer el comunicado. Luego las otras 16 fuentes, cada una con su escalera de respaldo. Ver [A4](#a4). |  |
| **Último comunicado del ENFEN** | Fuentes oficiales | Une el listado del portal, la réplica de la DHN y la API; sondea los números siguientes al último conocido (hasta 6) y lee el PDF: número, estado, nivel, fechas, resumen y perspectiva por región. | pypdf, feeds/peru.py |
| **Informe técnico** | Fuentes oficiales | Una vez por comunicado (10 a 20 MB): ICEN oficial y temporal y probabilidades mensuales, con página y cita. Se valida con un esquema, sumas al 100 % y el ICEN del IGP; si no llega por ninguna ruta, queda pendiente en la consola. Ver [A7](#a7). | reports.py |
| **Segunda lectura opcional** | Fuentes oficiales | Solo si el lector determinista falla y hay ENSO_LLM_EXTRACT_URL: el extractor de n8n propone, el esquema revisa y nada se publica sin revisión. Ver [A3](#a3). |  |
| **NOAA, IGP e IMARPE** | Fuentes oficiales | Lectores por encabezados, no por posiciones: CPC y PSL en texto, la discusión ENSO en HTML, el ICEN, el D20 de GODAS (rango HTTP del GRIB) y el boletín del IMARPE (domingos). | cpc.py, godas.py, imarpe_bsobp.py |
| **Huella del formato** | Fuentes oficiales | Cada lector devuelve una huella (cabeceras, columnas, patrón). Si cambia respecto de ayer queda format-drift; si ya no se puede leer, FormatChanged y el dato no se publica. Además: rango en dos niveles (lo imposible se descarta, lo récord se publica con aviso), comparación con la publicación anterior y contraste entre fuentes (A14). Ver [A14](#a14). |  |
| **Datos de referencia** | Series, señales e incidencias | Categorías ICEN (Nota Técnica ENFEN 01-2024), umbrales del equipo GRD (borrador transcrito), UBIGEO del INEI y límites distritales del INDECI. | YAML, JSON |
| **Series y estados** | Series, señales e incidencias | 23 series con último valor, antigüedad y categoría, el semanal por región Niño, los estados de ENFEN y NOAA y los eventos ICEN (+0,5 o −0,7 al menos 3 meses). Cada serie de base fija debe promediar cero en esa base (base-mismatch). Si el IGP se atrasa, el ICEN oficial del mes que ya trae el informe del ENFEN se publica aparte, con su cita, y no entra a la serie (icen-from-informe). | Builder, signals.py |
| **Señal GRD** | Series, señales e incidencias | Normal, amarillo, rojo, sin clasificar o sin dato para cada indicador: TSM costera y de cuenca, vientos, termoclina (D20 de GODAS) y SOI. |  |
| **Vigencia de cada dato** | Series, señales e incidencias | freshness.py marca cada dato al día, atrasado o vencido según el calendario de su institución; un vencido nunca se muestra como vigente. |  |
| **Registro de incidencias** | Series, señales e incidencias | Cada problema con severidad (info, warning, error, critical), fuente, etapa, código y huella; incluye la salud de las copias del Perú y de n8n. Ver [A10](#a10). |  |

| N.º | De → a | Qué viaja, cuándo y por qué |
|---|---|---|
| 1 | 23:37 y 12:17 Lima → Cola | **programada.** La corrida de cada noche y la del mediodía. _diario 23:37 y 12:17 Lima._ |
| 2 | Fusión en main o a mano → Cola | **fusión o a mano.** Un cambio en main se publica enseguida. |
| 3 | enso-refresh → Cola | **hay una copia nueva.** No hay que esperar a las 23:37 para usar la copia del Perú o un PDF subido. |
| 4 | Vigilante → Cola | **sitio atrasado.** Salvo que haya una corrida de main en curso o una relanzada en las últimas 6 h. |
| 5 | Cola → Pruebas | **empieza el job build.** Si ya hay una corrida, la nueva espera su turno. |
| 6 | Pruebas → Dirección del sitio | **pruebas pasan.** Sin pruebas verdes no se sigue. |
| 7 | Dirección del sitio → Copias e histórico | **dirección resuelta.** La dirección decide de dónde se lee la publicación anterior y las correcciones. |
| 8 | Copias e histórico → python -m enso.observatory | **carpetas de copias.** Las carpetas van aunque estén vacías: el pipeline sabe qué falta y lo anota. |
| 9 | python -m enso.observatory → Primero lo crítico | **lee las fuentes.** 8 minutos para todas las fuentes oficiales. |
| 10 | Primero lo crítico → Último comunicado del ENFEN | **comunicados del ENFEN.** El listado de comunicados, con su escalera de respaldo. |
| 11 | Último comunicado del ENFEN → Informe técnico | **comunicado vigente.** El informe se elige por fecha, no por número, y se baja una sola vez. |
| 12 | Informe técnico → Segunda lectura opcional | **el lector no entiende.** La propuesta del modelo queda para revisión; nunca se publica sola. |
| 13 | Primero lo crítico → NOAA, IGP e IMARPE | **las otras 16 fuentes.** NOAA, el ICEN y el boletín del IMARPE, cada una con su lector. |
| 14 | NOAA, IGP e IMARPE → Huella del formato | **datos leídos.** Con su huella de formato y sus avisos de rango. |
| 15 | Huella del formato → Series y estados | **válidos o arrastrados.** Cada fuente aporta su dato fresco o el último bueno, con su fecha real. |
| 16 | Datos de referencia → Series y estados | **umbrales y categorías.** Las categorías y la señal salen de Python; el navegador solo agrega ayudas de lectura. |
| 17 | Series y estados → Señal GRD | **últimos valores.** La señal usa OISST, vientos, D20 y SOI. |
| 18 | Señal GRD → Vigencia de cada dato | **estado por indicador.** Todo pasa por la vigencia antes de publicarse. |
| 19 | Huella del formato → Registro de incidencias | **problemas de cada etapa.** format-drift, format-changed, unreachable, carried-forward y la salud de las copias. |

**Si algo falla:**

- **Las pruebas fallan.** No se corre el pipeline ni se publica; sigue el sitio de ayer y, en main, se abre «La actualización diaria falló».
- **El comunicado o su informe no llegan por ninguna ruta.** Queda pendiente en la consola de documentos (manual-download-needed) y se conserva el último bueno, marcado.
- **Un valor del informe no cuadra.** No se publica esa parte (por ejemplo, probabilidades que no suman 100 %); queda la incidencia y el último valor bueno.
- **El IGP aún no publica el ICEN de un mes que el informe del ENFEN ya da.** Se muestra el del informe, con su página, hasta que el IGP publique el suyo; si no es plausible frente al último ICEN y a Niño 1+2, no se publica (informe-icen-implausible).
- **El formato de una fuente cambia.** Si aún se puede leer, format-drift para revisar (su issue lo cierra una persona); si no, el dato queda en validación y se usa el anterior.
- **El pipeline pasa de 26 minutos.** Falla ese paso, pero el estado de los feeds reader y el informe se guardan igual (always()); no se despliega.
- **Llegan dos pedidos a la vez.** Una corrida a la vez y una en espera: nunca dos publicaciones se pisan.

</details>

<a id="a6"></a>

#### Anexo A6 · Noticias y alertas: lectura, filtro, histórico y lugar

Cada corrida lee 168 feeds, se queda con las notas sobre El Niño o sobre un peligro en el Perú, las suma a un histórico que nunca borra y ubica cada una en su departamento, provincia y distrito. Los revisores corrigen el lugar en la consola (anexo A7).

![Anexo A6: Noticias y alertas: lectura, filtro, histórico y lugar](anexos/a6.svg)

_In English: [anexos/a6-en.svg](anexos/a6-en.svg)._

<details><summary>A6 en texto: 15 pasos, 16 conexiones y 7 casos de falla</summary>

| Paso | Dónde | Qué hace | Tecnología |
|---|---|---|---|
| **168 feeds** | Lectura | 89 de medios y del Estado, 64 búsquedas de Google Noticias y 15 fuentes de alertas, con el plan del registro. Ver [A1](#a1). |  |
| **Feeds reader** | Lectura | Las 64 búsquedas de Google Noticias: un solo intento, como mucho cada 20 h y solo en main; entre lecturas queda el estado de la última. Ver [A4](#a4). |  |
| **Descarga de feeds** | Lectura | Cliente propio con menos espera que el de las fuentes oficiales: 2 intentos, 1 s entre pedidos al mismo servidor, 60 s por feed. Si un feed falla, usa la copia más reciente del Perú o de n8n. Los dos del COEN solo llegan en la copia del Perú, con sus páginas de hasta 72 h atrás. | httpx, Fetcher |
| **Estado de cada feed** | Lectura | Responde o no, entradas, relevantes, fecha de la más reciente y si sigue activo (news/feeds.json). |  |
| **Lectura tolerante** | Filtro y peligros | RSS 2.0 y 1.0, Atom, JSON Feed y listados de gob.pe: repara XML mal formado, fechas y codificaciones; tope de 5 MB por feed (20 MB la capa de incendios). | feedparse.py |
| **Alertas sin RSS** | Filtro y peligros | Convierte USGS (GeoJSON), DHN, PTWC, CENVUL, Telegram y 4 capas del SENAMHI (GeoServer IDESEP, con GEOSINPAD de respaldo), el COEN del INDECI (con el PDF de cada publicación) y los focos de calor de FIRMS en notas con lugar y severidad. La lista de avisos del SENAMHI, su nivel y sus zonas se agregan después (A12). Ver [A12](#a12). | hazardparse.py, severity.py |
| **Relevancia** | Filtro y peligros | Medios generales: un término del ENSO o el peligro en el titular. Medios locales, del Estado y de peligros del Perú: basta un peligro. Descarta empleo, accidentes, sismos menores de 4 y simulacros. |  |
| **13 tipos de peligro** | Filtro y peligros | Lluvias, inundación, huaico, sequía, calor, frío, viento, oleaje, sismo, volcán, incendio, emergencia y salud, además de El Niño o La Niña. |  |
| **Histórico publicado** | Histórico | news/items.jsonl de la publicación anterior (3 intentos). Solo con 404 en el sitio y en data-archive se trata como primera publicación. Ver [A9](#a9). |  |
| **Copia en data-archive** | Histórico | sources/news/items.jsonl.gz, la unión de todo lo publicado: le suma al histórico las notas que le falten o lo rehace si el sitio no responde. Ver [A8](#a8). |  |
| **Solo anexar** | Histórico | Agrega al final las notas nuevas (id = hash del enlace y el titular) y no reescribe las anteriores, salvo una retirada a pedido de la persona que nombra; CSV protegido contra fórmulas. _aviso a los 20 MiB._ | JSON Lines, CSV |
| **Ubicación (UBIGEO)** | Lugar y grupos | Por campos de la fuente, por coordenadas (punto en polígono sobre los límites del INDECI) o por el texto (25 departamentos, 196 provincias, 1891 distritos, con reglas contra falsos positivos). Confianza de 0,35 a 0,97. | geo.py, limites.py |
| **Correcciones de la consola** | Lugar y grupos | Las correcciones vigentes (/api/geo/overrides en Cloudflare) tienen la última palabra; si la consola no responde se usan las ya publicadas. Ver [A7](#a7). |  |
| **Qué se publica** | Lugar y grupos | Lugares con confianza de 0,5 o más; lo menor a 0,8 va a revisión. geo/items.json: 120 días, hasta 4000 notas. |  |
| **Grupos de notas** | Lugar y grupos | Notas de los últimos 14 días con 3 palabras en común y el 60 % del titular más corto, en la misma región: titular más temprano, medios, resumen y enlaces. |  |

| N.º | De → a | Qué viaja, cuándo y por qué |
|---|---|---|
| 1 | 168 feeds → Feeds reader | **prohibidos por robots.txt.** Las búsquedas de Google Noticias siguen su propio ritmo; los demás feeds se piden en cada corrida. |
| 2 | Feeds reader → Descarga de feeds | **cuando toca.** Si no pasaron 20 h desde el último pedido, no se piden y queda su estado anterior. |
| 3 | 168 feeds → Descarga de feeds | **104 feeds en cada corrida.** Uno tras otro por servidor, por cortesía; 10 minutos para empezar todos. Dos no se piden, Pachamama Radio y Sin Rodeos Cajamarca: lo prohíbe su robots.txt. |
| 4 | Descarga de feeds → Estado de cada feed | **resultado por feed.** Un feed sin entradas nuevas en mucho tiempo se marca inactivo. |
| 5 | Descarga de feeds → Lectura tolerante | **feeds de noticias.** XML, JSON o HTML tal como llegaron. |
| 6 | Descarga de feeds → Alertas sin RSS | **fuentes de alertas.** Cada fuente de alertas con su formato propio. |
| 7 | Lectura tolerante → Relevancia | **entradas.** Titular, resumen, fecha y enlace. |
| 8 | Alertas sin RSS → Relevancia | **avisos con lugar.** Los avisos traen su lugar y severidad desde la fuente. |
| 9 | Relevancia → 13 tipos de peligro | **notas relevantes.** Solo las que pasan el filtro. |
| 10 | 13 tipos de peligro → Solo anexar | **notas nuevas.** Una nota ya vista no se agrega otra vez. |
| 11 | Histórico publicado → Solo anexar | **histórico anterior.** La base sobre la que se anexa. |
| 12 | Copia en data-archive → Solo anexar | **notas que falten o rehacer.** news-history-restored si suma notas; news-history-missing si tiene que rehacerlo. |
| 13 | Solo anexar → Ubicación (UBIGEO) | **todo el histórico.** Se vuelve a ubicar todo con las reglas actuales: una mejora vale también para las notas viejas. |
| 14 | Ubicación (UBIGEO) → Correcciones de la consola | **lugar automático.** Con su método, confianza y evidencia. |
| 15 | Correcciones de la consola → Qué se publica | **lugar final.** Gana la corrección con la revisión mayor. |
| 16 | Qué se publica → Grupos de notas | **notas ubicadas.** Los grupos se arman con las notas recientes. |

**Si algo falla:**

- **Un feed no responde o llega roto.** Se usa la copia más reciente del Perú o de n8n; si no hay, queda como caído en news/feeds.json y la corrida sigue.
- **El portal del COEN publicó más de lo que trae su feed.** El feed se completa con las páginas anteriores de la copia del Perú, hasta 72 h atrás. Si aun así queda un hueco, se anota coen-feed-gap con las horas que faltan.
- **Falla toda la lectura de noticias.** Se sirven las notas anteriores y las últimas alertas conocidas; las 15 fuentes de alertas figuran como no leídas, para que el silencio no parezca calma.
- **El histórico publicado no se puede leer.** Se rehace con la copia de data-archive; sin copia, se publican solo las de hoy marcadas restarted y la corrida siguiente lo completa.
- **Una corrida pidió los feeds reader y no publicó.** Su estado y sus notas quedan en la caché de Actions: la siguiente no los pide antes de 20 h y no pierde esas notas.
- **La consola no responde o el sitio está en GitHub Pages.** Se aplican las correcciones ya publicadas en geo/overrides.json.
- **El histórico crece demasiado.** El histórico se publica en partes de hasta 10 MiB (enso/partes.py) y site-file-large avisa de cualquier archivo desde 20 MiB (Cloudflare sirve hasta 25 MiB); la copia comprimida deja de crecer, con aviso, antes de 90 MiB.

</details>

<a id="a7"></a>

#### Anexo A7 · Consolas de revisión en Cloudflare

Dos páginas para personas autorizadas, servidas por el mismo sitio: la consola de lugares, donde se confirma o corrige el lugar de cada nota, y la de documentos, donde un administrador sube el PDF que ninguna ruta automática trae. Sus API son Pages Functions de Cloudflare con una base D1; nada de esto corre en GitHub Pages.

![Anexo A7: Consolas de revisión en Cloudflare](anexos/a7.svg)

_In English: [anexos/a7-en.svg](anexos/a7-en.svg)._

<details><summary>A7 en texto: 13 pasos, 14 conexiones y 7 casos de falla</summary>

| Paso | Dónde | Qué hace | Tecnología |
|---|---|---|---|
| **Propietario** | Personas | Crea las cuentas con python -m tools.geo_users (hash PBKDF2-SHA256 de 5 000 iteraciones) y las guarda en el secreto GEO_USERS de Cloudflare: las contraseñas nunca se guardan. | Python, wrangler |
| **Revisores (rol tester)** | Personas | Revisan las notas dudosas (por ejemplo, confianza menor a 0,8) y fijan, confirman o descartan su lugar. El de un aviso oficial no lo pueden cambiar. |  |
| **Administrador (rol admin)** | Personas | Además de revisar, es la única que puede cambiar el lugar de un aviso oficial, y sube los PDF que faltan. La DHN pide verificación humana: la persona la pasa en su navegador y baja el documento ella misma. |  |
| **Consola de lugares** | Páginas (/admin/) | Lista las notas de geo/items.json con su lugar propuesto y su confianza; cada corrección muestra quién y cuándo. Ver [A6](#a6). | /admin/index.html, admin.js |
| **Consola de documentos** | Páginas (/admin/) | Muestra lo que falta según data/manual-needed.json. El navegador calcula el sha256 y codifica el PDF en base64 antes de subirlo. | /admin/documentos.html, documentos.js |
| **Ingreso y sesión** | API en Cloudflare | POST /api/geo/login verifica el hash y entrega una cookie __Host- HttpOnly, Secure y SameSite=Strict de 12 h. En D1 queda solo el hash del token. La IP de cada ingreso se borra del registro a los 30 días y los contadores de intentos, a las 24 h; el nombre de un ingreso fallido se guarda solo si la cuenta existe. «Salir» borra la sesión de D1; la página dice «Sesión cerrada» solo cuando la API lo confirma. _8 fallos por usuario, 30 por IP en 15 min._ | Web Crypto, D1, sesion.js, salida.js |
| **Correcciones de lugares** | API en Cloudflare | Cada corrección es una fila nueva con su revisión: nada se borra ni se edita, y el historial completo y la auditoría quedan en D1. En un aviso oficial (geo/official.json), una cuenta de revisor recibe 403. _hasta 600 por usuario y hora._ | /api/geo/corrections, D1 |
| **Base D1 (GEO_DB)** | API en Cloudflare | Tablas de sesiones, intentos, correcciones, auditoría y subidas. En la misma base están la suscripción al boletín (A13) y la analítica anónima (A9), con un tope diario propio. El Tablero tiene otra base, otra cookie y otro secreto, con el mismo código de sesión (A16). Ver [A16](#a16). | Cloudflare D1, SQLite |
| **Correcciones vigentes (pública)** | API en Cloudflare | GET /api/geo/overrides: la última revisión de cada nota, sin nombres ni notas internas, con caché de 60 s; dice si la hizo una cuenta admin. | /api/geo/overrides |
| **Subida de documentos** | API en Cloudflare | POST /api/docs/upload: solo roles de DOCS_UPLOAD_ROLES (admin). Comprueba %PDF- y %%EOF y pasa el archivo en flujo a GitHub sin decodificarlo (10 ms de CPU por solicitud). _hasta 20 MB y 10 subidas por hora._ | /api/docs/upload |
| **Rama data-manual** | Hacia el pipeline | Blob, árbol y commit con el formato enso-relay/1 (canal relay-manual): una entrada por documento, que la subida nueva reemplaza. Las copias de más de 120 días salen del índice. Ver [A4](#a4). | GitHub Git Data API |
| **Pedir actualización** | Hacia el pipeline | Tras subir, manda repository_dispatch enso-refresh para que el sitio no espere a la corrida de las 23:37. La subida queda anotada antes de pedirlo: si falla, se pide de nuevo al abrir la consola. | repository_dispatch |
| **Actualización diaria** | Hacia el pipeline | Lee data-manual como un recolector más y valida el PDF como cualquier copia; aplica las correcciones de lugares después de las automáticas: tienen la última palabra. Ver [A5](#a5), [A6](#a6). | Python 3.12 |

| N.º | De → a | Qué viaja, cuándo y por qué |
|---|---|---|
| 1 | Propietario → Ingreso y sesión | **cuentas en GEO_USERS.** Un usuario es «tester» o «admin»; sin cuentas la API responde 503 y explica qué falta. |
| 2 | Revisores (rol tester) → Consola de lugares | **revisan notas.** Las notas dudosas aparecen primero. |
| 3 | Administrador (rol admin) → Consola de documentos | **sube el PDF que falta.** El PDF lo baja la persona tras pasar la verificación de la DHN. |
| 4 | Consola de lugares → Ingreso y sesión | **ingreso.** |
| 5 | Consola de lugares → Correcciones de lugares | **corrección.** Lleva la revisión que la persona vio (obligatoria): si otra la cambió antes, responde 409 con la vigente. Repetir el mismo envío no crea otra revisión. |
| 6 | Consola de documentos → Subida de documentos | **PDF en base64 + sha256.** |
| 7 | Correcciones de lugares → Base D1 (GEO_DB) | **fila nueva + auditoría.** |
| 8 | Ingreso y sesión → Base D1 (GEO_DB) | **sesión e intentos.** |
| 9 | Base D1 (GEO_DB) → Correcciones vigentes (pública) | **última revisión por nota.** |
| 10 | Subida de documentos → Rama data-manual | **blob, árbol y commit.** Si el commit choca con otra subida (422), se rehace sobre la nueva punta, hasta 3 intentos en total. |
| 11 | Subida de documentos → Pedir actualización | **tras subir.** |
| 12 | Pedir actualización → Actualización diaria | **enso-refresh.** Si una corrida ya está en curso, la nueva queda en cola (concurrency de producción). |
| 13 | Rama data-manual → Actualización diaria | **se lee en cada corrida.** |
| 14 | Correcciones vigentes (pública) → Actualización diaria | **correcciones.** Si la consola no responde, se usan las de la publicación anterior (geo/overrides.json). En un aviso oficial, el pipeline aplica solo las de una cuenta admin. |

**Si algo falla:**

- **Alguien prueba contraseñas.** Tras 8 fallos por usuario o 30 por IP en 15 min responde 429; un usuario inexistente tarda lo mismo que uno real.
- **El servidor no confirma la salida en 8 segundos.** La página oculta los datos y avisa que la sesión puede seguir abierta, con un botón para cerrarla otra vez. Una marca sin cuenta ni datos queda en el navegador: al recargar, la consola pide el cierre antes de mostrar nada.
- **Dos revisores corrigen la misma nota.** El segundo recibe 409 con la corrección del primero y su tarjeta se rehace: ninguna corrección pisa a otra sin verla.
- **Una cuenta de revisor quiere mover o quitar del mapa un aviso oficial.** La API responde 403 y no guarda nada; si no puede leer la lista de avisos oficiales, 503. Si una corrección así ya estaba guardada, el pipeline no la aplica y avisa (override-held-warning).
- **La consola o Cloudflare no responden.** El pipeline aplica las correcciones de la publicación anterior; no se pierde ninguna.
- **El PDF subido no es el esperado.** El pipeline recalcula el sha256 y valida el documento: si no coincide, no se publica.
- **El sitio está en GitHub Pages.** Las consolas necesitan Cloudflare: /admin/ explica que no están disponibles y el resto del sitio sigue igual.

</details>

<a id="a8"></a>

#### Anexo A8 · Publicación, despliegue y archivo

Cómo una corrida convierte lo validado en el sitio en vivo sin dejarlo nunca a medias: la publicación se escribe aparte y reemplaza a la anterior de una vez, se prueba en Chromium, se despliega en GitHub Pages o Cloudflare Pages y se comprueba que el sitio en vivo ya la sirve. Las respuestas originales quedan para siempre en data-archive.

![Anexo A8: Publicación, despliegue y archivo](anexos/a8.svg)

_In English: [anexos/a8-en.svg](anexos/a8-en.svg)._

<details><summary>A8 en texto: 16 pasos, 18 conexiones y 5 casos de falla</summary>

| Paso | Dónde | Qué hace | Tecnología |
|---|---|---|---|
| **Escribir en una carpeta aparte** | Escritura (job build) | Todos los JSON y CSV salen con el mismo publicationId y generatedAt; lo que no se pudo renovar se conserva de la publicación anterior, con el identificador nuevo. Las páginas diarias del archivo de noticias se cuentan desde el reloj del mapa de alertas (news_day). Ver [A5](#a5). |  |
| **Archivos de data/** | Escritura (job build) | dashboard.json, series.json y CSV, sources.json, catalogo-fuentes.json (todas las fuentes del sitio), feed.json, boletin.json y sus derivados (A13), news/, geo/, run-report.json, data/archive/ con las copias archivadas y manifest.json con la lista y un hash del contenido. Ver [A13](#a13). |  |
| **Validar** | Escritura (job build) | Todos los JSON comparten publicationId, las series no tienen periodos repetidos ni desordenados y dashboard.json trae lo oficial, las series y la señal GRD. |  |
| **Reemplazo de una vez** | Escritura (job build) | public/data pasa a data.old y la carpeta nueva toma su lugar con dos rename; si algo falló antes, queda la publicación anterior intacta. |  |
| **Respuestas originales** | Escritura (job build) | Cada respuesta descargada se guarda como fuente/fecha-sha256 y las notas del día en news/. |  |
| **Adaptar a la dirección** | Prueba y subida | prepare_site pone SITE_URL en canonical, sitemap y robots.txt. En Cloudflare, --hide-repo quita los enlaces al repositorio y falla si queda alguno. | tools.prepare_site |
| **Pruebas en Chromium** | Prueba y subida | Revisión corta del sitio ya armado (test_nucleo.py): el nivel de cada lugar en el mapa, la portada, el Boletín y Mi zona. Si falla, no se publica. Las demás vistas y la accesibilidad se prueban en cada PR y después de publicar. | Playwright, pytest |
| **Artefactos de la corrida** | Prueba y subida | run-report (siempre), raw-sources (7 días) y el sitio: github-pages o «site» para Cloudflare (3 días). | upload-artifact |
| **GitHub Pages (alternativa)** | Despliegue (job deploy) | Sin la variable DEPLOY_TARGET, actions/deploy-pages publica el artefacto en GitHub Pages. Hoy no se usa: allí no habría consolas, suscripción ni API del Tablero. | deploy-pages |
| **Cloudflare Pages** | Despliegue (job deploy) | tools.cloudflare_pages crea el proyecto si falta y wrangler sube el sitio con functions/ (consolas, boletín, analítica y Tablero) a la rama de producción, sin enlazar el repositorio. Ver [A7](#a7). | wrangler, Pages Functions |
| **Sitio en vivo (SITE_URL)** | Despliegue (job deploy) | La dirección pública, hoy https://enso-peru.pages.dev/: sirve el sitio y su carpeta data/. Ver [A9](#a9). |  |
| **Verificar el sitio en vivo** | Despliegue (job deploy) | tools.verify_live lee dashboard.json sin caché cada 20 s hasta ver el publicationId nuevo; a los 10 min la corrida falla. | httpx |
| **Bajar raw-sources** | Archivo (job archive) | Solo la lista de archivos y sources/news de data-archive (clon parcial y sparse): la rama crece cada día. | git sparse-checkout |
| **Quitar repetidos y cortados** | Archivo (job archive) | Una respuesta con el mismo sha256 y fuente no se agrega otra vez; una que no coincide con su sha256 llegó incompleta y se descarta. |  |
| **Unir el histórico de noticias** | Archivo (job archive) | merge_history.py une items.jsonl.gz con la copia: nunca pierde notas aunque la corrida haya publicado un histórico incompleto. Ver [A6](#a6). | Python |
| **Commit en data-archive** | Archivo (job archive) | Corpus permanente por fuente, fecha y sha256. Un commit que borre archivos se rechaza; el push se intenta 3 veces. _solo crece._ | git |

| N.º | De → a | Qué viaja, cuándo y por qué |
|---|---|---|
| 1 | Escribir en una carpeta aparte → Archivos de data/ | **archivos con un publicationId.** |
| 2 | Archivos de data/ → Validar | **carpeta temporal.** |
| 3 | Validar → Reemplazo de una vez | **todo coherente.** Si la validación falla, la corrida se detiene antes del reemplazo. |
| 4 | Escribir en una carpeta aparte → Respuestas originales | **cada respuesta.** |
| 5 | Reemplazo de una vez → Adaptar a la dirección | **public/.** |
| 6 | Adaptar a la dirección → Pruebas en Chromium | **sitio armado.** |
| 7 | Pruebas en Chromium → Artefactos de la corrida | **si pasa.** Una prueba que falla detiene el despliegue: sigue en línea la publicación anterior. |
| 8 | Respuestas originales → Artefactos de la corrida | **raw-sources.** |
| 9 | Artefactos de la corrida → GitHub Pages (alternativa) | **github-pages.** |
| 10 | Artefactos de la corrida → Cloudflare Pages | **site.** |
| 11 | GitHub Pages (alternativa) → Sitio en vivo (SITE_URL) | **publica.** |
| 12 | Cloudflare Pages → Sitio en vivo (SITE_URL) | **publica.** |
| 13 | Sitio en vivo (SITE_URL) → Verificar el sitio en vivo | **¿sirve la publicación nueva?.** |
| 14 | Artefactos de la corrida → Bajar raw-sources | **raw-sources.** |
| 15 | Bajar raw-sources → Quitar repetidos y cortados | **respuestas de hoy.** |
| 16 | Quitar repetidos y cortados → Commit en data-archive | **solo lo nuevo.** |
| 17 | Bajar raw-sources → Unir el histórico de noticias | **notas e histórico.** |
| 18 | Unir el histórico de noticias → Commit en data-archive | **histórico unido.** |

**Si algo falla:**

- **La validación de la publicación falla.** No se reemplaza nada: el sitio sigue sirviendo la publicación anterior y despues-de-publicar.yml abre un issue.
- **Una prueba en Chromium falla.** No se despliega; queda en línea lo último bueno y la corrida queda marcada como fallida.
- **El sitio en vivo no muestra la publicación en 10 min.** La corrida falla y abre «La actualización diaria falló»; el vigilante de 6 h vuelve a mirar.
- **No llegó raw-sources.** archive avisa y no toca data-archive; las notas del día quedan en la publicación y entran mañana.
- **El push a data-archive falla.** Se reintenta 3 veces con espera; si sigue fallando, la corrida falla y se avisa.

</details>

<a id="a9"></a>

#### Anexo A9 · El sitio en el navegador

El sitio es una página estática, sin compilación ni servidor propio: todo lo que muestra sale de los archivos de data/ de una misma publicación. El navegador comprueba que cada archivo sea de esa publicación y, si no puede, lo dice en vez de mezclar datos.

![Anexo A9: El sitio en el navegador](anexos/a9.svg)

_In English: [anexos/a9-en.svg](anexos/a9-en.svg)._

<details><summary>A9 en texto: 12 pasos, 12 conexiones y 6 casos de falla</summary>

| Paso | Dónde | Qué hace | Tecnología |
|---|---|---|---|
| **Sitio en vivo (SITE_URL)** | Alojamiento | Sirve index.html, assets/ y data/. Hoy está en Cloudflare Pages, https://enso-peru.pages.dev/ (DEPLOY_TARGET=cloudflare); sin esa variable sería GitHub Pages. Ver [A8](#a8). | GitHub Pages, Cloudflare Pages |
| **Publicación (data/)** | Alojamiento | dashboard.json lleva el publicationId; el resto de los archivos se piden con ese identificador para no mezclar dos publicaciones. |  |
| **Analítica anónima (A/B y uso)** | Alojamiento | Solo en Cloudflare: /api/ab suma 1 por día, experimento (mapa A a D, vista de Noticias y de la Memoria, forma del boletín y versión del sitio), versión y evento, y da la ganadora solo con 200 primeras visitas sorteadas por versión, sin desajuste de reparto (SRM) y con Wilson al 95 %; /api/uso cuenta sesiones, vistas y segundos por pestaña. Sin IP, sin cookies ni identificador. | Pages Functions, D1, ab.js, sitio.js |
| **Arranque** | Carga en el navegador | Lee dashboard.json sin caché y muestra «Actualizado: … · Publicación …». Si no puede, explica que los datos están en validación y enlaza al ENFEN. | app.js, fetch |
| **Coherencia de la publicación** | Carga en el navegador | Si un archivo trae otro publicationId lo vuelve a pedir sin caché; si sigue distinto, no lo usa y avisa con un aviso visible. |  |
| **Accesibilidad y vigencia** | Carga en el navegador | Teclado, roles ARIA y tema claro u oscuro, probados con Playwright en Chromium, WebKit y Firefox. Cada dato muestra su periodo y se marca si está vencido. | Playwright |
| **13 vistas** | Vistas | Resumen, Boletín, El Niño Costero, Pacífico, Océano y atmósfera, Mapa, Historia, Memoria de desastres, Mi zona, Noticias, Datos, Metodología y Asistente; cada una tiene un recorrido guiado que la usa delante de la persona. En Cloudflare la cabecera lleva además al Tablero, otra página con su propio ingreso y dos partes que se leen sin cuenta (A16). Cada vista reescribe la dirección solo mientras sigue siendo la suya (routeOwner) y un puntero quieto no abre tooltips (pointerMoved). Ver [A16](#a16). | app.js, tour.js, tour-pasos.js, tour-geo.js, lib/dom.js |
| **Procedencia de cada valor** | Vistas | Junto a cada dato: la fuente en vivo y la copia archivada en data/archive/, por si la fuente cambia o cae. |  |
| **Asistente de datos** | Vistas | No es un modelo de lenguaje: reconoce la pregunta con reglas y responde solo con valores de la publicación, citando serie, periodo, fuente y publicación. Si la persona está en peligro, primero da los teléfonos de emergencia; si nombra un lugar, dice sus avisos. | assistant.js |
| **Metodología y arquitectura** | Vistas | Lista todas las fuentes que usa el sitio, con su uso, sus condiciones y, si se mide, su estado en la última actualización (catalogo-fuentes.json), con buscador y filtro por pestaña. Explica los métodos y muestra estos diagramas; cada caja explica su parte y las etiquetas A1 a A17 abren su anexo. | fuentes.js |
| **Público** | Personas | Personas, equipos de gestión del riesgo y medios que consultan el estado de El Niño y sus fuentes. |  |
| **Usuarios de datos abiertos** | Personas | Descargan los CSV y JSON de data/ o los leen desde sus programas; manifest.json lista cada archivo. |  |

| N.º | De → a | Qué viaja, cuándo y por qué |
|---|---|---|
| 1 | Sitio en vivo (SITE_URL) → Arranque | **index.html y assets/.** |
| 2 | Publicación (data/) → Arranque | **dashboard.json.** |
| 3 | Arranque → Coherencia de la publicación | **publicationId.** |
| 4 | Publicación (data/) → Coherencia de la publicación | **archivos de cada vista.** Cada vista pide solo los archivos que necesita, cuando se abre. |
| 5 | Coherencia de la publicación → 13 vistas | **datos coherentes.** |
| 6 | Accesibilidad y vigencia → 13 vistas | **vigencia y accesibilidad.** |
| 7 | 13 vistas → Procedencia de cada valor | **cada valor.** |
| 8 | 13 vistas → Asistente de datos | **misma publicación.** |
| 9 | 13 vistas → Metodología y arquitectura | **diagramas.** |
| 10 | 13 vistas → Analítica anónima (A/B y uso) | **versiones, eventos y pestañas.** Un aviso por experimento y un resumen de la visita al ocultarse la página; con «No rastrear» o GPC y en GitHub Pages no se manda nada. La versión por omisión vuelve por /api/ab/defaults. |
| 11 | 13 vistas → Público | **consultan.** |
| 12 | Publicación (data/) → Usuarios de datos abiertos | **CSV y JSON.** |

**Si algo falla:**

- **No se puede leer dashboard.json.** El sitio lo dice y enlaza a los comunicados oficiales del ENFEN; no muestra datos viejos como si fueran actuales.
- **Un archivo es de otra publicación (caché a medias).** Se vuelve a pedir; si sigue distinto, esa parte queda vacía con un aviso, sin mezclar publicaciones.
- **Un dato está vencido o se arrastró de un día anterior.** Se muestra con su periodo y una marca de vencido o conservado, y la procedencia indica de qué copia salió.
- **La fuente oficial cambió o cayó.** La copia archivada en data/archive/ permite ver lo que se leyó.
- **Una vista termina de cargar cuando la persona ya abrió otra pestaña.** No reescribe la dirección: solo lo hace mientras sigue siendo la que vio o escribió (routeOwner, docs/rca-carrera-direccion-memoria.md).
- **No llegó el catálogo de fuentes.** Metodología lo dice en su lugar; el resto de la página sigue igual.

</details>

<a id="a10"></a>

#### Anexo A10 · Vigilancia, avisos y mantenimiento

Quién se entera cuando algo sale mal y cómo. Cada corrida deja un informe; sus problemas se vuelven issues que se cierran solos (un cambio de formato lo cierra una persona), y dos vigilantes independientes (uno en GitHub, otro en n8n) miran el sitio en vivo cada 6 horas; el de GitHub mira también el latido de los recolectores, el sondeo semanal, los demás flujos programados y el Tablero. Los avisos llegan por GitHub y, si se configura, por correo.

![Anexo A10: Vigilancia, avisos y mantenimiento](anexos/a10.svg)

_In English: [anexos/a10-en.svg](anexos/a10-en.svg)._

<details><summary>A10 en texto: 17 pasos, 19 conexiones y 11 casos de falla</summary>

| Paso | Dónde | Qué hace | Tecnología |
|---|---|---|---|
| **Informe de la corrida** | Señales | run-report.json lista cada aviso, error o falla crítica con su fuente, etapa, código y huella; viaja como artefacto aunque la corrida falle. Ver [A5](#a5). |  |
| **Resultado de los jobs** | Señales | Si build, deploy o archive fallan o se cancelan, eso mismo es una señal, aunque no haya informe. |  |
| **Sitio en vivo** | Señales | data/dashboard.json y data/manifest.json dicen qué publicación se sirve y cuándo se generó. Ver [A9](#a9). |  |
| **Latido de los recolectores** | Señales | heartbeat.json de las ramas data-peru y data-n8n: cuándo latió cada recolector por última vez, con qué versión y con qué resultado. Ver [A2](#a2), [A3](#a3). |  |
| **Otros flujos programados y el Tablero** | Señales | La última corrida de n8n.yml, drift-audit.yml, memoria-cosecha.yml, tablero-lento.yml y tablero-prospectiva.yml; la hora del último documento externo del Tablero y del último cálculo de tormentas (/api/tablero/salud), y el resumen de la lista de dengue (rama data-dengue). | Actions API, tablero-vigila.cjs, dengue-vigila.cjs |
| **Issues por huella (sync_issues)** | Automático en GitHub | Un issue incidente-datos por huella (fuente + etapa + código), con la huella oculta; mientras sigue, se actualiza sin comentar y se cierra solo cuando desaparece. Un format-drift no: se comenta una vez, lo cierra una persona y, si vuelve, se comenta. Solo en main. Del mapa de alertas, alert-map-grey dice lo que ve quien abre el sitio (A12); la auditoría semanal de deriva tiene su propio issue (A14). Ver [A12](#a12), [A14](#a14). | Python, GitHub API |
| **«La actualización diaria falló»** | Automático en GitHub | Issue que se abre o comenta cuando un job de main falla o se cancela, y se cierra tras una corrida buena. | github-script |
| **Vigilante (watchdog.yml)** | Automático en GitHub | Cada 6 h (minuto 17) lee dashboard.json del sitio y el latido de cada recolector. Con más de 30 h relanza la actualización de main una vez cada 6 h y abre «El sitio publicado está desactualizado»; con un recolector callado más de 36 h abre «… no da señales» y lo recuerda una vez al día. Un flujo programado que falla o deja de correr, el Tablero sin datos externos por más de 3 h, las tormentas sin cálculo por más de 24 h o la lista de dengue atrasada abren también su issue. | GitHub Actions, github-script, cron 17 */6 |
| **Mantener vivos los flujos** | Automático en GitHub | GitHub apaga los flujos programados tras 60 días sin actividad: el job keepalive y el vigilante reactivan observatory, watchdog y probe-sources. A los demás no los reactiva nadie: el vigilante avisa si dejan de correr. | Actions API |
| **Sondeo semanal** | Automático en GitHub | Si probe-sources.yml no terminó bien en la rama principal en 8 días, el vigilante lo relanza, como mucho una vez al día; no abre issue. Ver [A1](#a1). | probe-sources.yml |
| **Correo de avisos** | Fuera de GitHub | tools.alert_email manda un solo correo por corrida a las direcciones del secreto ALERT_EMAILS, y solo si algo se abrió, cerró o volvió a ocurrir: un comentario nuevo en un issue fijo (también el recordatorio diario de un recolector callado) o un format-drift que volvió. Sin SMTP_HOST no hace nada. | SMTP, Python |
| **Vigilante n8n** | Fuera de GitHub | Cada 6 h lee data/manifest.json; si no responde o tiene más de 30 h, la ejecución falla. Sirve aunque GitHub entero esté caído. Ver [A3](#a3). | n8n |
| **Error workflow de n8n** | Fuera de GitHub | El flujo de error que el colega asigne en n8n (correo, chat) avisa cuando falla el vigilante o el recolector. |  |
| **Destinatarios del correo** | Personas | Personas sin cuenta de GitHub que deben enterarse: equipos de gestión del riesgo o responsables del sitio. |  |
| **Mantenedores y propietario** | Personas | Siguen el repositorio (los issues les llegan por GitHub), fusionan en main, lanzan flujos a mano, eligen el destino del sitio y crean las cuentas de la consola. |  |
| **Revisión de cada cambio** | Personas | ci.yml corre en cada PR, también en borrador: complejidad, pruebas sin navegador, y recorridos con accesibilidad, en paralelo. revision-ia.yml comenta con Claude los PR de los colaboradores de su lista: es un consejo y nunca bloquea. Quién revisa y quién puede vetar está en docs/process/REVIEW_ROLES.md. Las acciones van fijadas por commit y Dependabot propone las nuevas cada mes. | ci.yml, revision-ia.yml, pytest-xdist, Playwright |
| **Herramientas de desarrollo** | Personas | n8n.yml (pruebas en n8n real), probe-feeds, scrape-ladder, capture-fixtures, device-screens, recolector-kit y drift-audit (A14): no publican; dejan ramas bot/ y artefactos. | GitHub Actions, pytest, node --test |

| N.º | De → a | Qué viaja, cuándo y por qué |
|---|---|---|
| 1 | Informe de la corrida → Issues por huella (sync_issues) | **avisos y errores.** |
| 2 | Resultado de los jobs → «La actualización diaria falló» | **falla o cancelación.** |
| 3 | Sitio en vivo → Vigilante (watchdog.yml) | **dashboard.json.** |
| 4 | Sitio en vivo → Vigilante n8n | **manifest.json.** |
| 5 | Latido de los recolectores → Vigilante (watchdog.yml) | **latido de cada rama.** Más de 36 h sin latido abre «… no da señales», aunque el flujo diario esté fallando; una rama sin latido no se revisa. |
| 6 | Otros flujos programados y el Tablero → Vigilante (watchdog.yml) | **última corrida y último dato.** Plazos: 8 días para n8n.yml y drift-audit.yml, 2 para memoria-cosecha.yml y 3 para tablero-lento.yml y tablero-prospectiva.yml. No los relanza: abre «… necesita revisión» y lo cierra cuando vuelve a salir bien. |
| 7 | Issues por huella (sync_issues) → Correo de avisos | **abiertos, cerrados, repetidos.** |
| 8 | «La actualización diaria falló» → Correo de avisos | **vuelve a ocurrir.** |
| 9 | Vigilante (watchdog.yml) → Correo de avisos | **sus issues cambiaron.** |
| 10 | Vigilante n8n → Error workflow de n8n | **ejecución fallida.** La ruta que no depende de GitHub. |
| 11 | Correo de avisos → Destinatarios del correo | **un correo por corrida.** |
| 12 | Error workflow de n8n → Mantenedores y propietario | **aviso.** |
| 13 | Issues por huella (sync_issues) → Mantenedores y propietario | **issues incidente-datos.** |
| 14 | «La actualización diaria falló» → Mantenedores y propietario | **issue.** |
| 15 | Vigilante (watchdog.yml) → Mantenedores y propietario | **sitio atrasado o recolector callado.** |
| 16 | Vigilante (watchdog.yml) → Mantener vivos los flujos | **reactiva.** |
| 17 | Vigilante (watchdog.yml) → Sondeo semanal | **sin sonda en 8 días.** La relanza en la rama principal; si ya la relanzó en las últimas 24 h, solo lo anota en su registro. |
| 18 | Mantenedores y propietario → Revisión de cada cambio | **abren y fusionan PR.** |
| 19 | Mantenedores y propietario → Herramientas de desarrollo | **lanzan y revisan.** |

**Si algo falla:**

- **El sitio deja de actualizarse.** A las 30 h el vigilante relanza la actualización de main y abre un issue; si ya la relanzó en 6 h, pide revisión en vez de insistir.
- **Un recolector deja de latir.** A las 36 h el vigilante abre «… no da señales» aunque el flujo diario esté fallando, lo recuerda una vez al día y lo cierra cuando vuelve a latir.
- **GitHub entero está caído.** El vigilante de n8n sigue mirando el sitio y su Error workflow avisa.
- **Un problema se repite cada día.** Sigue siendo un solo issue; el correo solo sale cuando algo se abre, se cierra o vuelve a ocurrir.
- **Un cambio de formato deja de aparecer.** Su issue no se cierra solo: se comenta una vez y lo cierra una persona tras revisar los valores; si vuelve, se comenta y sale en el correo.
- **GitHub se salta el sondeo semanal.** Sin una sonda buena en main en 8 días, el vigilante la relanza, como mucho una vez al día; mientras tanto vale el registro anterior.
- **Otro flujo programado falla o deja de correr.** El sitio sigue publicando. En la revisión siguiente (cada 6 h) el vigilante abre «… necesita revisión» y lo cierra cuando el flujo vuelve a salir bien.
- **El Tablero lleva más de 3 h sin un documento externo nuevo.** Se abre «El tablero no recibe datos externos» y se cierra cuando vuelve a llegar uno. Lo revisan tablero.yml al final de cada envío y el vigilante, por si aquel no corre.
- **Pasan más de 24 h sin un cálculo de tormentas.** Se abre «No se calculan las tormentas», solo si alguna vez llegó uno: corre en una computadora que puede estar dormida. La variable TORMENTAS=no lo cierra. Otros tres issues avisan si faltó un modelo del tiempo, si no se cuentan los aciertos o si acierta menos que decir lo habitual a esa hora.
- **El repositorio pasa 60 días sin actividad.** keepalive y el vigilante reactivan los flujos programados y reinician el plazo.
- **Falla el envío del correo o no hay SMTP.** Se anota en la corrida y no la detiene; los issues siguen llegando por GitHub.

</details>

<a id="a11"></a>

#### Anexo A11 · Memoria de desastres: catálogo histórico, indicadores y pestaña

Una cosecha cada 6 horas baja lo que falta de 66 fuentes de desastres pasados, arma un catálogo por distrito con las columnas del tablero del equipo de prevención, une las fuentes que cuentan el mismo evento, calcula los indicadores de cada área y abre un PR. Al fusionarlo, la pestaña Memoria de desastres lo publica.

![Anexo A11: Memoria de desastres: catálogo histórico, indicadores y pestaña](anexos/a11.svg)

_In English: [anexos/a11-en.svg](anexos/a11-en.svg)._

<details><summary>A11 en texto: 15 pasos, 16 conexiones y 6 casos de falla</summary>

| Paso | Dónde | Qué hace | Tecnología |
|---|---|---|---|
| **Fuentes de eventos** | Fuentes | DesInventar (1970-2015), el SINPAD (2015-2026), los reportes del COEN, el IDMC, el inventario de deslizamientos de la NASA y las lagunas glaciares desbordadas. Ver [A1](#a1). |  |
| **Prensa y periódicos antiguos** | Fuentes | 44 medios en línea (la API pública de WordPress, el archivo de RPP y sitemaps) y Chronicling America (periódicos de EE. UU. de 1836 a 1963 que reproducían cables del Perú; en el catálogo de hoy ninguna de sus 95 páginas aporta una fila). |  |
| **Prevención y peligro identificado** | Fuentes | Declaratorias de emergencia de El Peruano, evaluaciones e inventarios del INGEMMET y del IGP, puntos críticos de la ANA, establecimientos de salud afectados en 2023 y llamamientos de la Cruz Roja. |  |
| **Registros curados** | Fuentes | Eventos de estudios históricos (García-Herrera et al. desde 1550, Eguiguren 1728-1891, el PIRCC 2017), cada uno con su cita, y las correcciones a mano de revisiones.yaml. |  |
| **memoria-cosecha.yml** | Cosecha | Cada 6 horas: un proceso por fuente, en paralelo por servidor y en serie dentro de cada uno, con 300 min de plazo y al menos 5 s entre pedidos al mismo servidor. | cosecha_historico.py, build_historico.py |
| **Caché de Actions** | Cosecha | Las partes de cada descarga larga y el estado de la cosecha (avance, fallos seguidos, último error): la corrida siguiente sigue donde quedó. |  |
| **PR del catálogo** | Cosecha | Cuando no falta nada: el catálogo se construye sin red y se abre un PR desde bot/memoria-desastres/&lt;inicio> con lo que cambió en cada fuente; ci.yml corre sus pruebas. |  |
| **Lectura y clasificación** | Catálogo | Cada lector pasa su fuente al mismo esquema: tipo de peligro del vocabulario del equipo (con su código IRDR), fecha y su precisión, impactos y evento ENSO según el ICEN. Los daños del COEN se leen de su tabla «Reporte de daños», por columnas y con la unidad comprobada; una tabla que no se entiende no da cifras. | fuentes.py, desinventar.py, cosecha.py, coen_cuadro.py, esquema.py |
| **Ubicación** | Catálogo | UBIGEO vigente del INEI por código o por nombre; si el nombre no alcanza, el punto de la fuente dentro de los límites del INDECI; en texto libre, el ubicador de noticias. | territorio.py, geo.py |
| **Enlace de fuentes** | Catálogo | Los reportes del COEN, las lagunas glaciares, las notas de prensa y las páginas de periódicos antiguos se unen al evento que cuentan (lugar, peligro compatible y fecha); el evento guarda cuántas fuentes lo corroboran y sus enlaces. | enlace.py |
| **Reglas de calidad** | Catálogo | Unen cada fila del IDMC a su emergencia del SINPAD, corrigen fechas (hora de Lima, el 1 de enero de DesInventar), bajan la confianza de las fechas de reporte o publicación, marcan «ICEN pendiente» y quitan notas que no son un evento. También al rehacer desde el catálogo. | build_historico.tidy |
| **Indicadores por área** | Catálogo | Años con daños (intervalo de Wilson), periodo de retorno y probabilidad en 5 años con su intervalo, razón de El Niño (cuasi-Poisson), grandes Niños y «¿se sabía antes?» comparado con el azar, por distrito, provincia, departamento y macrorregión, con su validación fuera de muestra (2016-2025); el navegador recalcula con los mismos métodos. | indicadores.py, historico-model.js, validacion.py |
| **Archivos publicados** | Publicación y uso | eventos.zip (las 13 columnas del tablero y 55 de metadatos), los indicadores, el contexto por distrito, la prevención y el diccionario de datos y las versiones para el navegador (con finos.json, historia.json y coordenadas.json, y los ríos nombrados y las manzanas del CENEPRED de tools.build_capas_mapa, para las vistas de detalle y la tabla de registros). |  |
| **Pestaña Memoria de desastres** | Publicación y uso | Cómo usarla, mapa y ficha de cada área con intervalos y, arriba del mapa, sus vistas de detalle (cuencas, ríos y lugares, daños y pobreza con las manzanas en riesgo del CENEPRED), línea de tiempo, los grandes Niños uno al lado del otro, ranking, la validación, «¿se sabía antes?», antes de 1970, la evidencia sobre la prevención, el método con sus límites y, al final, la tabla de registros con el filtro del mapa y su descarga en CSV. Ver [A9](#a9). | historico.js, historico-model.js, historico-evidencia.js, historico-detalle.js, historico-tabla.js |
| **Equipo de prevención y público** | Publicación y uso | El equipo carga eventos.csv en su tablero con sus columnas; cualquiera consulta la pestaña o baja los archivos, cada registro con su fuente. |  |

| N.º | De → a | Qué viaja, cuándo y por qué |
|---|---|---|
| 1 | Fuentes de eventos → memoria-cosecha.yml | **API, ArcGIS y PDF.** Las descargas largas (SINPAD mes por mes, los PDF del COEN, El Peruano, el INGEMMET) se guardan por partes. |
| 2 | Prensa y periódicos antiguos → memoria-cosecha.yml | **búsquedas por término.** Solo metadatos, un extracto de hasta 200 caracteres y el enlace: el texto de los medios no se redistribuye. |
| 3 | Prevención y peligro identificado → memoria-cosecha.yml | **decretos, informes y capas.** Evidencia de qué se sabía antes de cada emergencia: no son eventos. |
| 4 | memoria-cosecha.yml → Caché de Actions | **partes y estado.** Se guardan al final de cada corrida, terminada o no. |
| 5 | Caché de Actions → memoria-cosecha.yml | **sigue donde quedó.** La corrida siguiente lee las partes y pide solo lo que falta. |
| 6 | memoria-cosecha.yml → Lectura y clasificación | **cuando no falta nada.** build_historico --sin-red --parcial --indices-al-dia: todo sale de la caché, con su SHA-256 comparado con el manifiesto, salvo el ICEN y el ONI, que se bajan al día. |
| 7 | Registros curados → Lectura y clasificación | **YAML del repositorio.** Los registros curados y las revisiones van en el repositorio y se leen en cada construcción. |
| 8 | Lectura y clasificación → Ubicación | **registros.** Un registro sin lugar reconocible no entra. |
| 9 | Ubicación → Enlace de fuentes | **registros ubicados.** Los candidatos que no se unen a un evento existente entran como registros propios, si tienen lugar y fecha. |
| 10 | Enlace de fuentes → Reglas de calidad | **catálogo.** Cuántas filas tocó cada regla queda en «calidad» de fuentes.json y de resumen.json. |
| 11 | Reglas de calidad → Indicadores por área | **catálogo limpio.** La frecuencia usa solo la fuente homogénea del periodo (DesInventar); las demás suman registros e impactos. |
| 12 | Indicadores por área → PR del catálogo | **archivos nuevos.** El PR muestra qué cambió por fuente; una persona lo revisa y lo fusiona. |
| 13 | PR del catálogo → Archivos publicados | **al fusionar en main.** El despliegue de main publica public/assets/historico/ (anexo A8). |
| 14 | Archivos publicados → Pestaña Memoria de desastres | **lee y recalcula.** La pestaña carga el resumen y, al abrir un departamento, su detalle. |
| 15 | Archivos publicados → Equipo de prevención y público | **eventos.csv y CSV.** UTF-8 con BOM para que Excel lea las tildes; un impacto vacío no es cero: no se reportó, o no se pudo leer (ImpactoReportado). |
| 16 | Pestaña Memoria de desastres → Equipo de prevención y público | **consulta.** Cada cifra con su fuente, su intervalo y lo que no dice. |

**Si algo falla:**

- **Un servidor no responde o corta la descarga.** La descarga sigue donde quedó en la corrida siguiente; la tabla de la cosecha muestra el avance y el último error.
- **Una fuente que el catálogo necesita falla una y otra vez.** Nunca deja de esperarse: el PR no se abre sin ella y la tabla de la cosecha lo dice en cada corrida.
- **Una fuente de segunda ronda (prensa, evidencia) falla tres corridas seguidas.** Deja de esperarse y el catálogo se construye sin ella (--parcial); el PR lo indica.
- **Lo que devuelve una fuente cambió.** Se acepta, se actualiza su SHA-256 en el manifiesto y el PR muestra la diferencia de registros de esa fuente.
- **Un sitio pide verificación antirobots, un login o rechaza el uso por IA.** Se anota y no se evade; la fuente queda documentada como no usable, con el motivo.
- **La tabla de daños de un reporte del COEN no se entiende o su unidad no es la esperada.** El registro queda sin cifras y dice «sin leer», nunca con una adivinada: antes, hectáreas o tuberías salían como casas o personas.

</details>

<a id="a12"></a>

#### Anexo A12 · Mapa de alertas: nivel y zonas de cada aviso

De dónde sale el color de cada departamento, provincia y distrito. El nivel es siempre el que dio la institución: el de los avisos meteorológicos del SENAMHI sale de su propia lista, copiada cada noche desde el Perú, y sus zonas, de los mapas de su GeoServer (IDESEP), distrito por distrito y día por día. El sitio pinta el nivel de hoy y raya encima uno más alto que viene.

![Anexo A12: Mapa de alertas: nivel y zonas de cada aviso](anexos/a12.svg)

_In English: [anexos/a12-en.svg](anexos/a12-en.svg)._

<details><summary>A12 en texto: 17 pasos, 24 conexiones y 8 casos de falla</summary>

| Paso | Dónde | Qué hace | Tecnología |
|---|---|---|---|
| **Lista de avisos del SENAMHI** | Avisos y fuentes del nivel | Da el número, el título, el nivel, el inicio y el fin de cada aviso meteorológico vigente. Sale del servicio de la aplicación del SENAMHI (servicios.senamhi.gob.pe/api/risks/weather-warnings), que solo responde desde el Perú: el recolector lo copia cada noche. Con el secreto SENAMHI_API_KEY se pide antes, en vivo, a la API de interoperabilidad. Último respaldo: la página ?p=aviso-meteorologico, sin filas desde el 17-12-2026. _copia de las 21:00 Lima._ Ver [A2](#a2). | senamhi_api.py, senamhi_avisos.py |
| **Mensajes que repiten un aviso** | Avisos y fuentes del nivel | Los del canal de Telegram del SENAMHI y los boletines del COEN, ya leídos y ubicados. Si repiten un aviso de la lista van dentro de él, como copias: cada aviso sale una vez. Si dicen algo más, o la lista no lo trae, salen aparte y se busca su número. Ver [A6](#a6). | sourcefeed.fold_copies |
| **GeoServer del SENAMHI (IDESEP)** | Avisos y fuentes del nivel | Capa g_aviso:view_aviso: un polígono por nivel (Nivel 1 a 4) en cada mapa diario del aviso, con su inicio y su fin y el código del fenómeno. Da las zonas; no trae el título. Es la descarga «GeoJSON» de la página del aviso y responde desde fuera del Perú. _en vivo, en cada corrida._ | WFS 1.0.0, GeoJSON |
| **Capas de quebradas, ríos, lluvias e incendios** | Avisos y fuentes del nivel | Las cuatro se piden primero al GeoServer del SENAMHI y, si no responde, a su copia en GEOSINPAD del INDECI (Feed.alt), que hoy solo responde desde el Perú; el estado de la fuente guarda el error del principal (primaryError). Las quebradas dan distritos por nivel; las lluvias de 24 h y los incendios, un dibujo del que salen sus distritos (drawn_zones). Ver [A1](#a1). | WFS, ArcGIS REST |
| **PDF del COEN** | Avisos y fuentes del nivel | Solo llega en la copia del Perú. Departamentos expuestos, vigencia y, en los avisos hidrológicos, el umbral de la estación («ubicándose en el umbral amarillo»). Ver [A6](#a6). | documentos.py, pypdf |
| **Número del aviso** | Número, mapas y nivel | El de la lista. Para un mensaje suelto, del texto («Aviso meteorológico N° 528 del SENAMHI»); si el mensaje de Telegram no lo trae, del boletín del COEN del mismo aviso (borrow_numbers); si nada lo cita, el único aviso del GeoServer, cerca de los números conocidos, con su mismo primer y último día y un fenómeno que el titular nombra (find_number). Dos candidatos o ninguno: ninguno. | FEN_WORDS |
| **Mapas por día** | Número, mapas y nivel | Hasta 7 mapas por aviso, uno por día. Se usan solo si el primero empieza el primer día de la vigencia del aviso (el número vuelve a 1 cada año). Si un mapa posterior no responde, el aviso queda sin zonas; un GeoServer caído no se vuelve a pedir en la corrida (Reader.down). Un día que el SENAMHI canceló, o reemplazó por otro aviso que ya se ve, no cuenta (avisos_cerrados.py). | read_maps, matches |
| **Avisos nuevos en los mapas** | Número, mapas y nivel | La lista es de anoche. En cada corrida se prueban en el GeoServer los números que siguen al último conocido, hasta tres seguidos sin mapas. El aviso que aparece sale con su nivel, sus zonas y sus días, y con el fenómeno en vez del título (fromMaps). Cuando la lista lo trae, manda la lista. | avisos_mapas.py |
| **Nivel de la institución** | Número, mapas y nivel | El de la lista; si el aviso no está en ella, el más alto de sus mapas. Si los dos difieren, la ficha marca «≠». La escala del SENAMHI (el nivel 2 es amarillo, el 4 rojo, el 1 no es aviso), leída por su forma (Nivel IV, nivel: 4). Un aviso sin nivel lleva su razón (levelStatus): reporte, sin escala, varios niveles, pendiente, no leído, sin regla. | severity.py, textnorm.py |
| **Nivel por distrito** | Zonas por distrito | Cada distrito toma el nivel más alto que cubre al menos el 5 % de su superficie (MIN_SHARE) en una grilla de 0,02° sobre los límites del INDECI; uno más chico que una celda, el de su punto representativo. Provincia y departamento: el más alto de sus distritos. Validado: las 13 provincias del mapa 1 del aviso 528 son las que lista el SENAMHI. | district_levels, pack |
| **Boletines de corto plazo del COEN** | Zonas por distrito | Su mapa por zonas es una imagen en el PDF: toman las zonas de la capa del SENAMHI del mismo tipo (quebradas o lluvias) y del día en que empieza su vigencia, sin un nivel único. Uno publicado dos veces sin vigencia toma la de la otra publicación. | short_term, fill_bulletin_dates |
| **Hasta cuándo rige un aviso de río** | Zonas por distrito | Rige mientras esté en la lista del SENAMHI; una lectura vale 24 horas. Fuera de ella, hasta que lo reemplaza otro posterior de la misma estación o vence la vigencia que imprime el INDECI. El que terminó dice «Terminado» y por qué, y ya no pinta. Llega al distrito de la estación y a los que nombra el INDECI. Lo que lo repite va dentro de él. | rios.py, junta_copias |
| **feed.json** | Publicación, mapa y vigilancia | Cada aviso con su nivel y la base que lo justifica, los mensajes que lo repiten (copies), detail.zones (distritos por nivel y día, con inicio y fin) y, en el grupo de alertas, levelsFrom (de qué copia sale la lista) y zonesFrom (cuántos mapas se leyeron y cuántos no). Lo vigente nunca sale por el tope de 60 entradas. Ver [A8](#a8). |  |
| **Hoy y lo que viene** | Publicación, mapa y vigilancia | El color es el nivel de los días ya empezados (día de Lima, 00:00 a 23:59); si un día siguiente o un aviso próximo trae uno más alto, rayas de ese nivel encima (naranja con rayas rojas). Un nivel que baja no se raya; un día terminado deja de pintar, y un aviso cuyos mapas ya pasaron dice «Sin nivel para hoy». | zonas.split_levels, zoneSplit |
| **Mapa de alertas** | Publicación, mapa y vigilancia | Departamento con el nivel de hoy y rayas de lo que viene; al pasar, sus provincias y cuántos distritos de cada color; al elegirlo, los distritos. El resumen nombra solo donde el aviso llega a su nivel más alto, y debajo dice cuándo se revisaron las fuentes. Ver [A9](#a9). | alertmap.js, lib/zones.js |
| **Boletín y Mi zona** | Publicación, mapa y vigilancia | La misma regla, con pruebas de los mismos casos en Python y en el navegador: «Naranja aquí, luego Rojo», «luego Rojo» y ↑ en el mosaico del correo. El boletín parte cada aviso en tramos por departamento (plazos.py): el nivel de hoy, hasta cuándo y el de cada plazo son los de ese lugar, no los del aviso entero. Ver [A13](#a13). | zonas.active_levels, plazos.spans, zona.js, boletin.js |
| **Incidencias** | Publicación, mapa y vigilancia | senamhi-avisos-unread, -stale y -partial (la lista no se leyó, tiene más de 36 h o vino incompleta); aviso-from-maps; idesep-unread, idesep-level-vocab e idesep-replaced-unseen (un día reemplazado sigue pintado porque el aviso nuevo no se ve); alert-level-unread, -norule, -conflict y -approx; alert-map-grey cuando la mitad o más (y al menos 4) de los avisos vigentes o próximos quedan sin nivel ni zonas, sin contar los que no tienen escala por diseño (oleaje, reportes). Ver [A10](#a10). | audit_levels, audit_grey_map |

| N.º | De → a | Qué viaja, cuándo y por qué |
|---|---|---|
| 1 | Lista de avisos del SENAMHI → Número del aviso | **número del aviso.** Cada aviso de la lista trae su año y su número: con ellos se piden sus mapas. |
| 2 | Mensajes que repiten un aviso → Número del aviso | **número o fechas.** Solo los que no repiten un aviso de la lista. El texto y su vigencia; los mensajes de Telegram que empiezan «Aviso del SENAMHI» sin número traen solo fechas. |
| 3 | GeoServer del SENAMHI (IDESEP) → Número del aviso | **candidatos cercanos.** Para un aviso sin número, se prueban los números de 15 antes a 5 después de los que citan los boletines del COEN de la corrida. |
| 4 | GeoServer del SENAMHI (IDESEP) → Mapas por día | **mapas del aviso.** Primero sin geometría (días, niveles, fenómeno) y luego los polígonos de los niveles 2 a 4 de cada día. _en vivo, en cada corrida._ |
| 5 | Número del aviso → Mapas por día | **aviso y año.** |
| 6 | Mapas por día → Avisos nuevos en los mapas | **números siguientes.** Con el mismo lector de mapas y después de los avisos conocidos, para que un servidor lento no deje sin zonas a los de la lista. Si la lista falta o vino incompleta, se miran también los 8 números anteriores. |
| 7 | Avisos nuevos en los mapas → Nivel de la institución | **aviso aún sin lista.** |
| 8 | Mapas por día → Nivel de la institución | **niveles de cada mapa.** Si el aviso no está en la lista, su nivel es el más alto de sus mapas; la base cita la capa y el número. |
| 9 | Lista de avisos del SENAMHI → Nivel de la institución | **nivel y vigencia oficiales.** El título, el nivel, las fechas y los lugares son los de la lista. Si no se leyó entera, se conservan los avisos vigentes que la publicación anterior tomó de ella. |
| 10 | PDF del COEN → Nivel de la institución | **umbral hidrológico.** Si el PDF y la capa hidrológica del SENAMHI dan otro umbral al mismo aviso: alert-level-conflict. |
| 11 | Mapas por día → Nivel por distrito | **polígonos por nivel.** |
| 12 | Capas de quebradas, ríos, lluvias e incendios → Nivel por distrito | **dibujo de lluvias e incendios.** Un aviso con dibujo toma los distritos que su dibujo toca, no todo el departamento que nombra. |
| 13 | Capas de quebradas, ríos, lluvias e incendios → Boletines de corto plazo del COEN | **capa del mismo día.** |
| 14 | Capas de quebradas, ríos, lluvias e incendios → Hasta cuándo rige un aviso de río | **avisos de ríos en la lista.** La capa trae una fila por estación. Si llega vacía se vuelve a pedir, hasta tres veces en un minuto. |
| 15 | PDF del COEN → Hasta cuándo rige un aviso de río | **vigencia impresa y lugares.** |
| 16 | Nivel de la institución → feed.json | **nivel y su base.** |
| 17 | Nivel por distrito → feed.json | **zonas por día.** |
| 18 | Boletines de corto plazo del COEN → feed.json | **zonas del boletín.** |
| 19 | Hasta cuándo rige un aviso de río → feed.json | **en curso o terminado.** |
| 20 | feed.json → Hoy y lo que viene | **al dibujar.** Se calcula al momento con la hora de quien mira, no al publicar: un aviso que empieza a medianoche cambia de rayas a color sin esperar otra corrida. |
| 21 | Hoy y lo que viene → Mapa de alertas | **color y rayas.** |
| 22 | Hoy y lo que viene → Boletín y Mi zona | **misma regla.** |
| 23 | Nivel de la institución → Incidencias | **sin nivel o fuera de escala.** |
| 24 | feed.json → Incidencias | **mapa gris.** Mira el resultado, no cada fuente: lo que ve quien abre el sitio. |

**Si algo falla:**

- **La lista de avisos no llega del Perú, o llega con más de 36 h.** Una copia vieja se usa igual, con senamhi-avisos-stale. Sin lista (senamhi-avisos-unread) siguen los avisos vigentes de la publicación anterior y se buscan los números nuevos en los mapas.
- **El GeoServer del SENAMHI no responde.** Los avisos de la lista conservan su nivel, pero sin zonas: se pinta entero cada departamento que nombran. Los demás quedan «Nivel pendiente». idesep-unread lo dice y no se le vuelve a pedir en la corrida; si el mapa queda gris, alert-map-grey.
- **El primer mapa no empieza el primer día de la vigencia.** Es otro aviso (número mal leído o de otro año): no se usa y el aviso queda como estaba, con la razón anotada.
- **Un mapa posterior al primero no responde.** El aviso queda sin zonas: usar solo los días leídos podría esconder un nivel más alto.
- **Un mapa trae un nivel fuera de «Nivel 1» a «Nivel 4».** idesep-level-vocab; esas zonas no se pintan y nunca se adivina el color.
- **La capa principal de quebradas, ríos, lluvias o incendios no responde.** Se lee la copia en GEOSINPAD (Feed.alt) y el estado guarda primaryError. GEOSINPAD solo responde desde el Perú; si las dos fallan, la fuente figura como no leída.
- **La lista de ríos llega vacía, cortada o atrasada, o no llega.** No apaga ningún aviso: vale la última lista entera, hasta 24 horas después de leída. «Mi zona» y el Boletín dicen qué fuente falta y que puede faltar algún aviso.
- **Un mensaje de Telegram sin número da dos candidatos o ninguno.** No toma ninguno: queda pendiente sin incidencia, porque algunos son comunicados y no avisos.

</details>

<a id="a13"></a>

#### Anexo A13 · Boletín de eventos El Niño: armado, suscripción y correo

Una hoja con lo que pasa hoy por El Niño en el Perú, armada en cada publicación con lo que el sitio ya publica, y el camino que hace hasta el correo de quien se suscribió: doble confirmación en Cloudflare y envío cada hora con n8n y Gmail, solo cuando hay algo nuevo.

![Anexo A13: Boletín de eventos El Niño: armado, suscripción y correo](anexos/a13.svg)

_In English: [anexos/a13-en.svg](anexos/a13-en.svg)._

<details><summary>A13 en texto: 13 pasos, 13 conexiones y 8 casos de falla</summary>

| Paso | Dónde | Qué hace | Tecnología |
|---|---|---|---|
| **Lo que ya publica el sitio** | Armado | feed.json (avisos con nivel y zonas), dashboard.json (estado y perspectiva del ENFEN, probabilidades del informe técnico solo si está al día) y el escenario de riesgo del CENEPRED. Ver [A12](#a12), [A5](#a5). |  |
| **Departamentos y orden** | Armado | Solo peligros de El Niño (lluvias, huaicos, inundaciones, oleaje, sequía, emergencia): el nivel de hoy que dio la institución, con «luego» si viene uno más alto; orden en 6 criterios; un aviso del SENAMHI difundido por el INDECI cuenta una vez. El nivel de cada lugar, hoy y en cada plazo, sale de una sola cuenta. | segments, ORDER, plazos.py |
| **Ediciones y reglas de aviso** | Armado | Compara con el boletín anterior: aviso-nuevo, departamento-sube, aviso-sube, aviso-empieza, enfen-estado y aviso-cancelado son inmediatos; lo demás va al resumen; duplicado, nada. Cada aviso nuevo dice por qué canal se supo. Guarda las últimas 14 ediciones y una línea por aviso (fold_departments). | diff, RULES |
| **boletin.json** | Publicado en data/ | Segmentos por departamento, eventos, ENFEN, cambios con su regla, ediciones recientes, el correo y el texto para WhatsApp, y los momentos: cómo queda el boletín en cada instante de las próximas 72 h en que cambia un nivel. Esquema enso-boletin/1. |  |
| **Correo, imagen, Atom y CSV** | Publicado en data/ | boletin-correo.html (una columna de 600 px, modo oscuro, muy por debajo de los 102 KB que Gmail corta), boletin.png 1200 × 630 y boletin-compartir.html con Open Graph, boletin.xml (Atom) y dos CSV. Lo que no cabe se cuenta: «y 16 más». | boletin_img.py |
| **Pestaña Boletín** | Publicado en data/ | #/boletin: tres formas (mapa, mosaico y ficha) sorteadas (experimento boletin), una hoja A4 al imprimir y compartir por WhatsApp. No calcula nada: presenta el JSON, con el último momento que ya pasó (alMomento). Ver [A9](#a9). | boletin.js |
| **Quien se suscribe** | Suscripción | Correo, frecuencia (todo, importantes, diario o semanal) y, si quiere, departamentos; acepta el aviso de privacidad (Ley 29733). |  |
| **/api/boletin/*** | Suscripción | Doble confirmación con enlaces firmados (HMAC por uso); la misma respuesta para una dirección nueva y una ya suscrita; campo trampa, tiempo mínimo, por día, 5 pedidos por conexión, 20 por red, 3 correos de confirmación por dirección (reservados con un UPDATE condicional) y 200 en total; baja en un clic, que borra la fila. | Pages Functions, boletin-subs.js |
| **D1: boletin_subs, boletin_limits y boletin_flujo** | Suscripción | El correo, las preferencias, el aviso que se aceptó, las fechas y cuántos correos de confirmación salieron; las pendientes se borran a los 7 días y las dadas de baja, en el momento. Sin IP: los topes usan un código que cambia cada día. También, la versión del flujo de n8n que leyó la lista por última vez. Misma base que la consola (GEO_DB). Ver [A7](#a7). | D1, SQLite |
| **Correo de confirmación** | Envío | Flujo «ENSO · Boletín: correo de confirmación de la suscripción»: webhook con secreto (X-Enso-Secret); el sitio manda la dirección, el tipo de correo y la clave del enlace, con User-Agent propio; el texto está en el flujo. Alternativa: Resend. | n8n webhook, Gmail |
| **Decidir envío** | Envío | Flujo «ENSO · Boletín de eventos El Niño por correo (Gmail)», cada hora: lee boletin.json (falla si tiene más de 36 h) y la lista; por suscripción, primer boletín, [Aviso] en esa misma revisión o [Resumen] a las 07:00 (diario) o los lunes (semanal), con los cambios netos desde su último correo; aparte, la corrección de un aviso ya mandado. Ver [A3](#a3). | n8n, lib/boletin.js |
| **Envío por Gmail y estado** | Envío | Un correo por suscriptor con su enlace de baja; bandeja de salida por id: si Gmail falla con unos, solo esos se reintentan y, tras 3 revisiones, quedan en dead. Los punteros avanzan solo con la respuesta de Gmail. send = false es simulacro. | Gmail OAuth2 |
| **Suscriptores y lista fija** | Envío | Reciben solo lo que pidieron y solo los cambios de sus departamentos (los del ENFEN siempre); la lista fija (to, bcc) recibe todo. |  |

| N.º | De → a | Qué viaja, cuándo y por qué |
|---|---|---|
| 1 | Lo que ya publica el sitio → Departamentos y orden | **avisos y ENFEN.** |
| 2 | Departamentos y orden → Ediciones y reglas de aviso | **boletín de hoy.** |
| 3 | Ediciones y reglas de aviso → boletin.json | **edición nueva o sin cambios.** Sin cambios, la edición sigue igual («sin cambios desde …»); sin el anterior legible, serie nueva N° 1 (boletin-sin-anterior). |
| 4 | boletin.json → Correo, imagen, Atom y CSV | **mismo contenido.** |
| 5 | boletin.json → Pestaña Boletín | **lo presenta.** |
| 6 | Quien se suscribe → /api/boletin/* | **pide suscribirse.** |
| 7 | /api/boletin/* → D1: boletin_subs, boletin_limits y boletin_flujo | **fila pendiente.** |
| 8 | /api/boletin/* → Correo de confirmación | **pide el correo.** Solo si quedó cupo para esa dirección ese día; una respuesta ambigua consume el cupo. |
| 9 | Correo de confirmación → Suscriptores y lista fija | **enlace «Confirmar».** |
| 10 | D1: boletin_subs, boletin_limits y boletin_flujo → Decidir envío | **confirmadas (/api/boletin/lista).** Con un token Bearer (BOLETIN_LIST_TOKEN); cada lectura borra las pendientes vencidas. _cada hora._ |
| 11 | boletin.json → Decidir envío | **boletin.json del sitio.** _cada hora._ |
| 12 | Decidir envío → Envío por Gmail y estado | **correos por suscripción.** |
| 13 | Envío por Gmail y estado → Suscriptores y lista fija | **[Aviso] o [Resumen].** |

**Si algo falla:**

- **Un nivel cambia entre dos actualizaciones (el SENAMHI cambia a medianoche).** El sitio pasa solo al momento siguiente, ya calculado con los mismos avisos. Un departamento cuyo aviso venció no pasa a verde: queda marcado como vencido hasta la edición siguiente.
- **No se pudo leer una fuente de avisos.** El boletín y el correo dicen cuál y que puede faltar algún aviso. Un departamento cuyo aviso nadie volvió a leer no baja: dice que no se pudo confirmar si sigue.
- **boletin.py falla en la corrida.** La publicación sigue sin boletín nuevo (boletin-exception); el sitio y n8n conservan el anterior.
- **No se pudo leer el boletín anterior.** La serie vuelve al N° 1 (boletin-sin-anterior); n8n la reconoce por su fecha (editionAt) y la manda completa.
- **El boletín publicado tiene más de 36 h.** La ejecución de n8n falla y lo ve el Error workflow: la actualización diaria no corrió.
- **Gmail manda unos correos y falla otros.** Se anotan los que salieron; la hora siguiente solo se reintentan los que faltan, y tras 3 revisiones quedan en dead para no detener a los demás.
- **Faltan secretos en Cloudflare.** /api/boletin/estado responde enabled: false, el formulario aparece cerrado y dice por qué, y la lista responde 503 con lo que falta; #/boletin?diagnostico lo revisa sin mostrar valores.
- **El sitio está en GitHub Pages.** No hay backend: el formulario aparece cerrado, dice por qué y se ofrecen el canal Atom y el correo de ejemplo.

</details>

<a id="a14"></a>

#### Anexo A14 · Calidad de los datos: deriva, rangos, contrastes y auditoría

Toda fuente cambia alguna vez sin avisar. Que una lectura funcione no prueba que sea correcta: cada corrida compara, contrasta y controla rangos; antes de fusionar un cambio se corrompen a propósito las respuestas reales, y cada lunes se releen las copias de la semana con el código de hoy.

![Anexo A14: Calidad de los datos: deriva, rangos, contrastes y auditoría](anexos/a14.svg)

_In English: [anexos/a14-en.svg](anexos/a14-en.svg)._

<details><summary>A14 en texto: 14 pasos, 11 conexiones y 5 casos de falla</summary>

| Paso | Dónde | Qué hace | Tecnología |
|---|---|---|---|
| **Página de verificación ≠ dato** | Al leer (cada corrida) | reach.py y n8n/lib/classify.js reconocen Imunify360, Cloudflare, Sucuri, Turnstile… con firmas en paridad (reach-parity.json): un HTTP 200 con esa página es una falla, nunca se evade. Ver [A4](#a4). | reach.py, classify.js |
| **Huella del formato** | Al leer (cada corrida) | Cada lector devuelve una huella (cabeceras, columnas, patrón): format-drift si cambia respecto de la publicación anterior, FormatChanged y nada publicado si ya no se puede leer. Ver [A5](#a5). |  |
| **Rangos en dos niveles** | Al leer (cada corrida) | WMO-No. 488: se descarta solo lo físicamente imposible (ICEN y Niño 1+2 fuera de −8 a +12 °C); lo más allá del récord se publica con value-beyond-record. También step-beyond-record, zero-fill, un periodo 45 días adelante, un renglón cortado y el mes 13. | check_series |
| **Contra lo ya publicado** | Al comparar (cada corrida) | drift.compare: history-point-changed (un valor viejo que cambia más de 1,0), series-hole, recent-sign-flip (un valor que vuelve como su espejo), history-rewritten y series-shrunk. | drift.py |
| **Base declarada vs. datos** | Al comparar (cada corrida) | Toda serie de base fija debe promediar cero en esa base (base-mismatch). Así se vio que los alisios a 850 hPa de CPC estaban en 1981–2010 (y en CORe desde 2026): se llevan a 1991–2020. | base_offsets, rebase_anomalies |
| **Contraste entre fuentes** | Al comparar (cada corrida) | Niño 3.4 de PSL frente a CPC (nino34-products-disagree), el ICEN frente a 3 meses de Niño 1+2 OISST (icen-uncorroborated), el ICEN del IGP frente al del informe del ENFEN, y el PDF del COEN frente a la capa del SENAMHI. Cada uno dice qué lado es coherente y por qué. | Builder |
| **Simulador de deriva** | Antes de fusionar un cambio | python -m tools.drift_sim muta las respuestas archivadas (BOM, latin-1, gzip sin cabecera, página de verificación, columnas reordenadas, otro vocabulario de niveles…): cada par fuente × mutación debe terminar LOUD o BENIGN; SILENT-WRONG solo con razón en ALLOWLIST. | test_drift_sim.py |
| **Prueba de estrés de los lectores** | Antes de fusionar un cambio | python -m tools.estres_lectura corrompe el archivo real de cada fuente de texto de 15 maneras con semilla (un valor viejo editado, una fila que falta, un año con errata, el mes 13, el menos tipográfico, una descarga cortada…): ningún CRASH, SLOW (> 5 s) ni SILENT-WRONG. | estres_lectura.py |
| **Techo de complejidad** | Antes de fusionar un cambio | v(G) ≤ 10 por función (NIST SP 500-235); las 734 que ya lo pasaban cuando se puso quedaron en una línea base que solo puede bajar: hoy son 692. Job lint de ci.yml, en cada PR. | tools.complexity, ESLint |
| **Auditoría semanal** | Cada semana y después | drift-audit.yml, lunes 05:43 Lima: relee con los lectores y las firmas de hoy las copias crudas de 8 días de data-archive y las compara de a pares, sin pedir nada a las fuentes. Lo revisado está en drift_audit_known.json. Salida 0, 1 o 2 (no pudo auditar). Ver [A8](#a8). | tools.drift_audit |
| **Lo que persiste escala** | Cada semana y después | persistent.py con los umbrales de enso/data/degradacion.json (medidos de los huecos reales de cada fuente): una fuente o un feed que sigue caído, copiado o inactivo pasa a degraded-persistent. | persistent.py |
| **Issues incidente-datos** | Cada semana y después | Los avisos de cada corrida van por sync_issues, uno por huella; la auditoría abre o comenta «[datos] La auditoría semanal de deriva encontró algo». Ver [A10](#a10). |  |
| **Informe a las instituciones** | Cada semana y después | Los errores que son de la fuente (un informe con número repetido, una tabla con los meses corridos) van con capturas a docs/informe-fuentes-2026-12.md, para el ENFEN, el IGP, NOAA y el SENAMHI. |  |
| **Pluviómetros y ríos (diario)** | Cada semana y después | estaciones.yml, a las 20:17: señala el pluviómetro que marca cero cuando sus vecinas y el satélite dicen que llovió, y compara cada río con el caudal con que se desbordó. Guarda los dos documentos en la rama data-estaciones; no publica en el sitio ni avisa. | GitHub Actions, Python, git |

| N.º | De → a | Qué viaja, cuándo y por qué |
|---|---|---|
| 1 | Página de verificación ≠ dato → Huella del formato | **respuesta real.** |
| 2 | Huella del formato → Rangos en dos niveles | **valores leídos.** |
| 3 | Rangos en dos niveles → Contra lo ya publicado | **serie validada.** |
| 4 | Contra lo ya publicado → Base declarada vs. datos | **serie nueva.** |
| 5 | Base declarada vs. datos → Contraste entre fuentes | **series del día.** |
| 6 | Contraste entre fuentes → Issues incidente-datos | **avisos de la corrida.** Por run-report.json y despues-de-publicar.yml, solo en main. |
| 7 | Contraste entre fuentes → Informe a las instituciones | **error de la fuente.** |
| 8 | Simulador de deriva → Huella del formato | **mutaciones.** Prueba que cada lector y cada firma terminan en un código, no en un valor equivocado. |
| 9 | Prueba de estrés de los lectores → Rangos en dos niveles | **variantes corruptas.** |
| 10 | Auditoría semanal → Issues incidente-datos | **hallazgos nuevos.** _lunes 05:43 Lima._ |
| 11 | Lo que persiste escala → Issues incidente-datos | **escala.** |

**Si algo falla:**

- **La auditoría no encuentra copias de la semana.** Sale con 2 y el issue dice que no pudo correr: «no se pudo revisar» nunca se informa como «nada encontrado».
- **Un hallazgo ya revisado vuelve a salir.** Está en drift_audit_known.json con su nota y no abre nada.
- **El simulador o la prueba de estrés encuentra un SILENT-WRONG.** La prueba falla y el cambio no se fusiona hasta que el caso termine en un código.
- **Un valor pasa el récord histórico.** Se publica marcado (value-beyond-record) y se coteja con otra fuente; solo lo físicamente imposible se descarta.
- **Dos fuentes no coinciden en el mismo dato.** Se publica lo de la fuente oficial y la incidencia dice cuál es coherente con un tercer producto y por qué.

</details>

<a id="a15"></a>

#### Anexo A15 · Tablero: datos externos, lo que viene y dengue

Cómo llegan al Tablero los datos que no carga nadie a mano: lo que dicen hoy las instituciones, los pronósticos de lluvia, ríos y deslizamientos, y las listas de dengue por distrito. Cada parte tiene su robot en GitHub Actions; las dos primeras se envían a la API del Tablero y la tercera se guarda en una rama, de donde cada publicación del sitio la lleva a una página abierta a cualquiera. El cálculo de tormentas va aparte: lo envía otro programa, que no corre en GitHub Actions (A17).

![Anexo A15: Tablero: datos externos, lo que viene y dengue](anexos/a15.svg)

_In English: [anexos/a15-en.svg](anexos/a15-en.svg)._

<details><summary>A15 en texto: 21 pasos, 21 conexiones y 10 casos de falla</summary>

| Paso | Dónde | Qué hace | Tecnología |
|---|---|---|---|
| **SENAMHI e INAIGEM: lluvia, ríos, quebradas y lagunas** | Fuentes | Diez lecturas de su GeoServer: avisos de lluvia por distrito, estaciones con umbral, ríos, embalses, el aviso de quebradas y lo expuesto a él, y las vías junto a ríos con crecida prevista (modelo SONICS). Las represas de Arequipa se leen de AUTODEMA. Del INAIGEM, el semáforo oficial de cinco lagunas glaciares. Ver [A12](#a12). | GeoServer, WFS |
| **MTC, SUNASS, OSINERGMIN y Defensoría** | Fuentes | Vías nacionales cerradas o con paso limitado, cortes de agua en curso, y protestas y conflictos sociales. Además de contarlos, cada vía, corte y protesta va por separado, con su lugar y su hora. También los reportes de emergencia del COEN y las notas del MTC sobre tramos cerrados. Los cortes de luz se piden a OSINERGMIN y, si no responde, salen de la copia de un flujo de n8n (rama data-cortes-luz). | Excel, HTML, PDF, JSON |
| **Tablas del equipo: agua y vías** | Fuentes | Las deja un flujo de n8n del equipo en dos ramas. data-cortes-agua: distrito, conexiones y horas de cada corte de agua. data-vias-mtc: los reportes de vías de la mañana y de la noche. El flujo corre en una computadora que puede estar apagada. | data-cortes-agua, data-vias-mtc |
| **MINEM, Contraloría, INEI y MIDAGRI** | Fuentes | Emergencias de suministro de combustible y gas (MINEM); medicinas que faltan en los pocos establecimientos que visita la Contraloría; alza anual de precios en 26 ciudades (INEI); ingreso de alimentos al mercado mayorista de Lima (MIDAGRI). De MIDAGRI, además, el precio diario por producto. | RSS de gob.pe, PDF |
| **Lo que ya tiene el observatorio** | Fuentes | No se vuelve a pedir a la fuente. Del sitio: el estado del ENFEN y los titulares de 24 horas sobre carreteras, que son notas de prensa, sin nivel. De la rama data-peru: las muertes por toda causa que contó el equipo del Perú (SINADEF, Minsa). Ver [A2](#a2), [A5](#a5), [A6](#a6). |  |
| **CDC Perú (MINSA): boletines** | Fuentes | Dengue por departamento, de su sala interactiva, y los boletines de diarreas, infecciones respiratorias y leptospirosis. De 1 a 4 personas no se da el número. Las camas de los hospitales del MINSA y regionales se leen de su tablero público. | Shiny, PDF |
| **ECMWF, SONICS y SILVIA** | Fuentes | ECMWF: probabilidad de lluvia en 35 ciudades hasta el día 14, con 51 pronósticos. SENAMHI: crecidas de ríos (SONICS, 7 días) y deslizamientos (SILVIA, 3 días). Son modelos, no avisos. | GRIB2, GeoServer |
| **CDC Perú: dengue por distrito** | Fuentes | La sala diaria: casos por distrito y semana del año en curso. En enero, su Observatorio de Clima y Salud completa el año que terminó. | Shiny, Excel |
| **¿Toca enviar?** | Robots | GitHub atrasa u omite muchos turnos: por eso tablero.yml pide cuatro por hora y, los relojes de n8n (cuando esté activo) y de Cloudflare piden los que faltan. Si el Tablero recibió un documento hace menos de 45 minutos, el turno termina sin leer ninguna fuente. _minutos 4, 19, 34 y 49; el reloj, el 7._ Ver [A3](#a3). | tablero-turno.cjs |
| **Datos externos (tablero.yml)** | Robots | Hace 41 lecturas, cada una por su cuenta; otra (daños acumulados del INDECI) sale «sin dato» y se anota a mano. Arma un documento y recuerda el corte de las 07:00, para decir «desde ayer». | externo.py, actions/cache |
| **Boletín lento (tablero-lento.yml)** | Robots | Una vez al día busca una edición nueva del boletín de leptospirosis, que tarda más de 7 minutos en bajar, y deja sus cifras en la caché. Si no hay edición nueva, termina en menos de un minuto. En enero también completa, con el Observatorio del CDC, las semanas de leptospirosis del año anterior. No envía nada. _programado a las 04:34 de Lima._ | ext_lento.py |
| **Lo que viene (tablero-prospectiva.yml)** | Robots | Baja las corridas del ECMWF que falten, lee los dos modelos del SENAMHI y arma los próximos 14 días. La probabilidad de más de 20 mm sale corregida con lo que midieron los pluviómetros. Compara la lluvia dicha con la medida; con pocos días, lo dice. _04:40, 06:25, 16:40 y 18:25 de Lima, por GitHub y por el reloj de n8n._ Ver [A3](#a3). | prospectiva.py |
| **Dengue (tablero-dengue.yml)** | Robots | Comprueba que los distritos sumen el total nacional y calcula dos listas para cuatro semanas: dónde se esperan más casos y dónde puede empezar un brote. Es un pronóstico propio, no una lista oficial. _programado a las 14:20 y 20:40 de Lima._ | dengue.py, den_modelo.py |
| **Contrato de cada documento** | Comprobar y guardar | Un esquema JSON y reglas de sentido: un hueco dice su motivo y no lleva número, ninguna hora es futura, nada «vigente» con datos viejos. Lo que no cumple no se envía ni se guarda. Ver [A14](#a14). | validar.py, JSON Schema |
| **Rama data-ecmwf** | Comprobar y guardar | Cada corrida recortada al Perú, con sus siete umbrales, por 180 días. El ECMWF solo deja en línea las 12 últimas: sin esta copia no se podría comparar un pronóstico con lo que llovió. Si el ECMWF no entrega una corrida, se toma de su copia en Google Cloud. | pro_archivo.py, NPZ |
| **Rama data-dengue** | Comprobar y guardar | Cada lectura (de 1 a 4 casos, sin el número), las dos listas y la primera lista de cada semana, sellada: no se reescribe, y después se compara con los casos que hubo. | den_archivo.py, den_aciertos.py |
| **/api/tablero/ingesta/*** | Tablero | Pide la clave del robot y el SHA-256 del documento. Rechaza lo que pasa de 1,5 MB, no tiene la forma o no es más nuevo; en modo real, también lo que viene marcado como ejemplo. Guarda completos los 2 últimos días y, de antes, un documento por día, hasta 60 días. Las tormentas entran con otra clave, y de ellas queda solo el último cálculo. Ver [A16](#a16). | Pages Functions, D1 TABLERO_DB |
| **Pantallas del Tablero** | Tablero | El «Frente externo» de «Cómo amaneció», «Lo que viene» y la cinta de avisos en rojo. Se entra con cuenta. Cada dato lleva su hora y su fuente, y un hueco dice por qué falta. Si una fuente que da nivel calla, no cuenta como mejora: su último nivel queda en el detalle, con su hora. Ver [A16](#a16). | /tablero/ |
| **Vigilancia** | Tablero | Abre una incidencia si el Tablero pasa 3 horas sin un documento externo, si pasan 24 sin un cálculo de tormentas después del primero, o si la lista de dengue es de un corte de más de 7 días o trae un aviso que pide revisión. La cierra cuando se arregla. Ver [A10](#a10). | tablero-vigila.cjs, dengue-vigila.cjs, watchdog.yml |
| **Listas de dengue publicadas** | Tablero | Cada publicación copia lista.json y resumen.json en /tablero/dengue/, abiertos a cualquiera. La lista es para la página; el resumen, para una línea en «Lo que viene». Ver [A8](#a8). | observatory.yml |
| **Dengue por distrito, sin cuenta** | Tablero | Dónde se esperan más casos, dónde puede empezar un brote y cuánto acierta el modelo, con mapa y tabla. Es un pronóstico propio, no un aviso oficial. En las pruebas, de cada 100 distritos marcados como posible inicio, en 14 empezó un brote. Ver [A16](#a16). | #/publico/dengue, dengue.js |

| N.º | De → a | Qué viaja, cuándo y por qué |
|---|---|---|
| 1 | ¿Toca enviar? → Datos externos (tablero.yml) | **toca: el último envío tiene 45 min o más.** Si la API no responde, también toca. A mano corre siempre. |
| 2 | SENAMHI e INAIGEM: lluvia, ríos, quebradas y lagunas → Datos externos (tablero.yml) | **diez lecturas del GeoServer.** El color de hoy sale del mapa de hoy; el de mañana no lo cambia hasta las 00:00 de Lima. Un aviso que el SENAMHI canceló o reemplazó ya no cuenta, con la misma regla del sitio. |
| 3 | MTC, SUNASS, OSINERGMIN y Defensoría → Datos externos (tablero.yml) | **reportes y registros.** Un reporte ya leído no se baja otra vez. Si un reporte se atrasa, sus hechos no se listan como de hoy. De la SUNASS se pide el mes una vez al día y los 3 últimos días en cada corrida. |
| 4 | Tablas del equipo: agua y vías → Datos externos (tablero.yml) | **detalle de cada corte y vía.** Qué cortes siguen lo decide siempre el registro de la SUNASS; la tabla agrega el detalle. En las vías vale el reporte más nuevo entre la tabla y el libro de Excel del MTC, y la tabla se usa solo si sus totales coinciden con el resumen del MTC. |
| 5 | MINEM, Contraloría, INEI y MIDAGRI → Datos externos (tablero.yml) | **normas, notas y boletines.** Una emergencia de suministro se cierra con otra norma o al vencer su plazo. Donde la Contraloría no visitó, no se sabe si faltan medicinas, y no se dice que haya. |
| 6 | Lo que ya tiene el observatorio → Datos externos (tablero.yml) | **ENFEN, titulares y muertes.** Las muertes se comparan por mes cerrado con el mismo mes del año anterior, sin nivel ni color: no son muertes por lluvias. Si la cuenta nueva no es creíble, no se publica. |
| 7 | CDC Perú (MINSA): boletines → Datos externos (tablero.yml) | **sala de dengue y dos boletines.** La sala va casi al final porque puede gastar el tiempo de las demás; si llega a medias, la corrida siguiente pide solo lo que falta. |
| 8 | CDC Perú (MINSA): boletines → Boletín lento (tablero-lento.yml) | **boletín de leptospirosis.** |
| 9 | Boletín lento (tablero-lento.yml) → Datos externos (tablero.yml) | **sus cifras, por la caché.** |
| 10 | Datos externos (tablero.yml) → Contrato de cada documento | **tablero-externo/1.** |
| 11 | ECMWF, SONICS y SILVIA → Lo que viene (tablero-prospectiva.yml) | **corridas y capas nuevas.** |
| 12 | Lo que viene (tablero-prospectiva.yml) → Rama data-ecmwf | **corrida recortada al Perú.** Se guarda aunque el documento no salga. Si la corrida nueva no llegó, de aquí sale la anterior. |
| 13 | Lo que viene (tablero-prospectiva.yml) → Contrato de cada documento | **tablero-prospectiva/1.** |
| 14 | CDC Perú: dengue por distrito → Dengue (tablero-dengue.yml) | **casos por distrito y semana.** |
| 15 | Dengue (tablero-dengue.yml) → Contrato de cada documento | **listas nuevas y su resumen.** |
| 16 | Contrato de cada documento → /api/tablero/ingesta/* | **POST con la clave y el SHA-256.** Lo externo y lo que viene, cada uno a su ruta. No es una firma: la clave dice quién envía y el SHA-256, que llegó entero. Sin el secreto TABLERO_INGESTA_TOKEN no se envía nada. |
| 17 | /api/tablero/ingesta/* → Pantallas del Tablero | **el último documento.** La pantalla pregunta cada minuto, con la sesión abierta. |
| 18 | /api/tablero/ingesta/* → Vigilancia | **horas sin un documento nuevo.** La cuenta sale de /api/tablero/salud, que es pública y no da ningún dato del Tablero. |
| 19 | Contrato de cada documento → Rama data-dengue | **lectura y listas que cumplen.** Si no cumplen, se deshace todo lo de esa lectura. |
| 20 | Rama data-dengue → Listas de dengue publicadas | **lista.json y resumen.json.** Se copian los dos o ninguno. _en cada publicación._ |
| 21 | Listas de dengue publicadas → Dengue por distrito, sin cuenta | **lista.json.** La lee del sitio, sin pasar por la API. El mapa se pide aparte: si no llega, la tabla sale igual. _al abrir la página._ |

**Si algo falla:**

- **Una fuente no responde, bloquea el pedido o cambia de formato.** Sus indicadores quedan «sin dato» con el motivo y las demás no cambian. Un 403 no se rodea. Los boletines, el mercado, los conflictos y el dengue siguen con la edición anterior y su fecha.
- **Falta la tabla de cortes o de vías, está incompleta o es vieja.** Un corte de agua sale solo con su departamento, y la pantalla lo dice. Las vías salen del libro de Excel que el MTC sube cada mañana. Si la tabla de cortes tiene más de 36 horas, no se publican los cortes anunciados y el robot avisa.
- **El SENAMHI reemplaza un aviso de lluvia y el nuevo no se ve.** El viejo sigue contando y la corrida lo anota (tablero-reemplazo-sin-ver): mientras tanto puede haber un nivel de más.
- **Ninguna fuente responde.** El documento se envía igual, con todo «sin dato», para que la pantalla lo diga; después la corrida falla.
- **GitHub atrasa u omite los turnos.** Pasa: del 25 al 28 de diciembre de 2026 llegaron 13 corridas en 79 horas, una cada 6. El reloj de n8n las pide a su hora cuando está activo. La pantalla dice la hora de cada dato. El vigilante está programado cada 6 horas: si ve más de 3 sin un documento, abre la incidencia.
- **No llega la corrida nueva del ECMWF.** Se usa la anterior, rotulada, hasta las 48 horas; después la lluvia queda «sin dato». Ríos y deslizamientos siguen.
- **El documento no cumple el contrato o la API lo rechaza.** No se guarda y la corrida falla. La pantalla sigue con el anterior, y cada dato vence a su hora.
- **El documento externo pasa de 1,45 MB.** Se quitan los distritos del aviso de lluvia y queda el nivel de su provincia, que es el más alto de los suyos (tablero-recortado).
- **La sala diaria de dengue no responde o no es creíble.** No se toca la lista: queda la anterior con su fecha. Un cambio grande se acepta cuando tres cortes distintos lo repiten. Con más de 10 días desde el corte, o con sus cuatro semanas ya pasadas, la página dice primero que no sirve para decidir hoy.
- **Se pierde la caché entre corridas.** La corrida siguiente tarda uno o dos minutos más, no hay «desde ayer» hasta el otro día y la leptospirosis espera al boletín lento.

</details>

<a id="a16"></a>

#### Anexo A16 · Tablero: datos internos, consola y pantallas

La mitad interna del Tablero: cada área carga su parte en una consola con cuenta, una API propia la guarda sin pisar nada y las pantallas la ponen junto a lo que dicen las instituciones. Sin sesión nadie obtiene un dato interno: lo que se lee sin cuenta son dos páginas con datos públicos, tormentas y dengue.

![Anexo A16: Tablero: datos internos, consola y pantallas](anexos/a16.svg)

_In English: [anexos/a16-en.svg](anexos/a16-en.svg)._

<details><summary>A16 en texto: 23 pasos, 24 conexiones y 11 casos de falla</summary>

| Paso | Dónde | Qué hace | Tecnología |
|---|---|---|---|
| **Áreas que cargan** | Quién entra | Roles canales, mantenimiento, personas, seguridad, gestion_riesgo y seguimiento. Cada uno escribe solo lo suyo: si las sedes abrieron, daños, totales de salud por departamento, turnos y entorno, catálogo e inspecciones, medidas y hechos externos. | tablero-permisos.js |
| **Administrador (rol admin)** | Quién entra | Cambia la configuración y puede corregir el catálogo de sedes y las medidas. Ese rol, por sí solo, no ve las pantallas ni la salud del personal. Las cuentas salen de python -m tools.tablero_cuentas: el secreto lleva solo hashes. | tools.tablero_cuentas |
| **Quien mira las pantallas** | Quién entra | Roles lectura y seguimiento: los únicos que pueden leer los nueve tipos de registro, y el Tablero completo los trae todos. A las demás cuentas la página les dice que no lo ven y las manda a la consola. |  |
| **Robots de lo externo** | Quién entra | GitHub Actions arma dos documentos: el externo, con lo que dicen hoy las instituciones, y la prospectiva, con lo que prevén los modelos de lluvia, ríos y deslizamientos. Su token solo agrega un documento más nuevo: no lee nada. Ver [A15](#a15). | tablero.yml, tablero-prospectiva.yml |
| **Cualquier persona** | Quién entra | Sin cuenta abre «Ver los datos públicos», debajo del ingreso, y lee las páginas de tormentas y de dengue. No ve nada de lo que cargan las áreas. |  |
| **Carga por área** | Consola de carga | Una pestaña por cada tipo que la cuenta puede escribir. «Llenar las N que faltan» y «Llenar las N que vencieron» guardan lo mismo en varias sedes; «Sin cambios desde la última carga» enseña cada valor antes de renovar su hora. Un valor raro se señala antes de guardar. El catálogo de sedes se pega desde Excel, hasta 500 filas, todo o nada. Un total de salud de 1 a 4 sale como «menos de 5». | tablero-campos.js, tablero-lista.js, tablero-pegar.js |
| **Configuración** | Consola de carga | Cuántas horas vale cada tipo de dato, el orden de los peligros y los cortes de las reglas. De entrada: entorno 6 h; continuidad y equipo, 12; infraestructura y salud, 24; inspección, 720. Cada cambio deja en la auditoría el valor anterior y el nuevo. | tablero-config.js |
| **Modo de ejemplo o real** | Consola de carga | La variable TABLERO_MODO de Cloudflare. En demo, las áreas solo cargan sedes con código DEMO- y la consola avisa. Rige solo lo interno: los robots envían lo de afuera siempre como dato real, y en modo real se rechaza un documento de ejemplo. Las pantallas nombran la parte inventada, que nunca cuenta entre los avisos de verdad. | TABLERO_MODO |
| **Ingreso y sesión** | API y base | POST login comprueba el hash y entrega una cookie __Host- de 12 horas; la base guarda solo el hash del token. Tras 8 fallos por usuario o 30 por conexión en 15 minutos responde 429. La auditoría anota ingresos, intentos, cambios y descargas; la IP se borra a los 30 días. «Salir» borra la sesión; la consola y las pantallas dicen que cerró solo si el servidor lo confirma. Ver [A7](#a7). | sesion.js, salida.js |
| **Revisiones y choques** | API y base | Guardar agrega una revisión con autor y hora; nada se pisa. El envío dice sobre qué revisión se escribió (expectedRev): si otra persona guardó antes, responde 409 con lo vigente y no guarda nada. Vuelve a validar todo con la misma tabla de campos que la consola. | registros, registros/lote |
| **Base D1 propia (TABLERO_DB)** | API y base | registros solo se agrega: dos disparadores rechazan cambiar o borrar. registros_salud se borra a los 90 días. vigentes lleva la última revisión de cada registro y publicaciones, los documentos de los robots. Además: configuracion, sesiones, intentos y auditoria. | Cloudflare D1, SQLite |
| **GET estado y GET ayer** | API y base | estado junta el documento externo, el interno y la prospectiva; el interno dice qué venció y qué nunca se reportó. ayer es el interno de hace 24 horas. Los dos llevan ETag: si nada cambió, la respuesta es 304, sin cuerpo. | ETag, tablero-interno/1 |
| **Ingesta de los robots** | API y base | POST ingesta/externo y POST ingesta/prospectiva piden el token TABLERO_INGESTA_TOKEN y el sha256 del cuerpo, de 1,5 MB como máximo. Guarda solo un documento más nuevo que el último y con la forma mínima. Pasados 2 días queda uno por día, hasta 60 días: el primero desde las 07:00 o, si no hubo, el último de la madrugada. POST ingesta/tormentas pide otro token, TABLERO_TORMENTAS_TOKEN, y guarda solo el último cálculo. Ver [A15](#a15). | Bearer, sha256 |
| **GET tormentas y GET salud** | API y base | Las dos rutas que responden sin cuenta. tormentas da el último cálculo, o nada si no llegó ninguno, y se guarda 60 segundos en la caché de Cloudflare. salud dice solo si el Tablero está configurado y hace cuántas horas llegó cada documento. | tablero-tormentas.js, ETag |
| **La página que consulta** | Pantallas | Pide estado cada minuto, mientras alguien mira la pestaña, y ayer cada 30 minutos. Los datos viven solo en la memoria de la página: lo último válido sigue con su hora y lo interno se oculta al vencer la sesión, aunque no haya red. Un pedido sin respuesta se corta a los 20 segundos. La cabecera nombra el aviso oficial más alto, si ninguna fila lo dice. «Modo sala», para un televisor, alterna «Cómo amaneció» y «Lo que viene» cada 30 segundos. | consulta.js, ayer.js, sala.js |
| **La vista de cada persona** | Pantallas | «Personalizar» pliega, ordena y quita secciones y temas, solo en ese navegador: guarda identificadores, nunca cifras ni lugares. También elige hasta cuatro indicadores por tema, con fórmulas armadas, y uno de seis diseños. Lo rojo, lo naranja, un peligro sin dato, los muertos y el ENFEN no se quitan. Lo que sube de nivel vuelve solo, y al pie se lee qué está fuera. El titular, el papel y el Modo sala no la siguen. | preferencias.js, disposicion.js, localStorage |
| **La cinta de avisos y eventos en rojo** | Pantallas | Corre arriba de las pantallas, solo con lo rojo y vigente. Cada rojo dice quién lo puso: una fuente oficial, un modelo, un registro a mano o el criterio del equipo (cortes de más de 8 horas, vías cerradas, emergencias de suministro). Se detiene con un botón. Si una fuente calló, dice qué rojo puede faltar. | cinta.js |
| **«Cómo amaneció»** | Pantallas | Frente externo: cinco temas (enfermedades, inundación pluvial, huaicos, servicios esenciales y sistema sanitario), cada uno con sus números grandes, si subió o bajó y un semáforo por número (relleno: lo puso una institución; contorno: corte propuesto por el equipo). Un mapa por capas muestra dónde coinciden. Frente interno: lo propio, con lo de ayer al lado. Al pie, «Por verificar»: ocho reglas comparan las dos partes. Lo que falta nunca se lee como calma. | modelo1.js, reciente.js, contraste.js, reglas.js |
| **«Lo que viene»** | Pantallas | Los mismos cinco temas hacia adelante: cada número dice qué modelo lo da, su plazo y si está atrasado; un modelo nunca se presenta como aviso y lo que no llegó dice «s/d». Un mapa de lluvia fuerte, crecida de ríos, deslizamientos y dengue, con selector de día; al tocar un departamento, qué está expuesto y sus ciudades. También las medidas, las señales y los agravantes. Ver [A15](#a15). | modelo2.js, pantalla2.js |
| **«Detalle»** | Pantallas | Una subpestaña con dirección propia por tema: trece de afuera, seis de adentro y tres para decidir. Lo de afuera va lugar por lugar con su hora, su fuente y su enlace; los lugares en calma, plegados. «Agua» y «Transporte» tienen además un mapa, con cada corte y cada vía; lo que el robot no puede leer queda como enlace en «Para mirar». | pantalla3.js, detalle.js, mirar.js |
| **«Indicadores»** | Pantallas | Todo lo que se lee, como alerta, riesgo, desempeño o métrica; cada fila abre su ventana. Suma cuatro documentos públicos del sitio: avisos, boletín, series y Memoria. No calcula niveles. Piura y Lima van arriba, con el satélite y el radar en líneas aparte: las del radar dicen lo que marca a 2 horas en Piura. | indicadores.js, lecturas.js |
| **Imprimir** | Pantallas | Dos hojas A4 apaisadas, «Cómo amaneció» y «Lo que viene»; desde «Detalle» o «Indicadores», solo eso. Cada hoja lleva su frase, el día y la hora en que se imprimió, los avisos de falla y qué parte es de ejemplo, si la hay. Siempre con el tema claro. | tablero.css |
| **«Datos públicos»** | Pantallas | Dos páginas que se abren sin cuenta; si una falla, lo dice y la otra sigue. Tormentas, experimental: probabilidad de lluvia fuerte en las próximas 6 horas; los lugares propios se quedan en el navegador. Dengue: dos listas de distritos, con mapa y cuánto aciertan. No son avisos oficiales. Ver [A15](#a15), [A17](#a17). | publico.js, tormentas.js, dengue.js |

| N.º | De → a | Qué viaja, cuándo y por qué |
|---|---|---|
| 1 | Áreas que cargan → Carga por área | **cargan lo de su área.** _cada día o en cada cambio de turno._ |
| 2 | Administrador (rol admin) → Configuración | **vencimientos, peligros y cortes.** |
| 3 | Quien mira las pantallas → Ingreso y sesión | **ingresan en /tablero/.** |
| 4 | Robots de lo externo → Ingesta de los robots | **documento, token y sha256.** Un documento que no es más nuevo, o uno de ejemplo en modo real, recibe 409; uno sin la forma mínima, 400. _externo: 4 turnos por hora; prospectiva: 4 veces al día._ |
| 5 | Carga por área → Ingreso y sesión | **usuario y contraseña.** Es la misma cuenta que en las pantallas; no sirve en la consola de lugares. |
| 6 | Carga por área → Revisiones y choques | **registro y expectedRev.** Una fila o hasta 500 en un envío: entran todas o ninguna. Repetir un envío que ya entró no crea otra revisión. |
| 7 | Configuración → Revisiones y choques | **configuración nueva.** |
| 8 | Modo de ejemplo o real → Ingesta de los robots | **si admite ejemplos.** En modo real se rechaza un documento de ejemplo. Un registro de un área entra solo si es del modo vigente. |
| 9 | Ingreso y sesión → Base D1 propia (TABLERO_DB) | **sesión, intentos y auditoría.** |
| 10 | Revisiones y choques → Base D1 propia (TABLERO_DB) | **revisión nueva y auditoría.** La auditoría dice quién, cuándo y qué registro, sin los valores. |
| 11 | Ingesta de los robots → Base D1 propia (TABLERO_DB) | **documento tal cual.** |
| 12 | Base D1 propia (TABLERO_DB) → GET estado y GET ayer | **vigentes, faltantes y documentos.** |
| 13 | Base D1 propia (TABLERO_DB) → GET tormentas y GET salud | **último cálculo de tormentas.** También la hora del último documento de cada tipo. |
| 14 | GET estado y GET ayer → La página que consulta | **estado y ayer.** La página manda el ETag de lo que ya tiene: sin cambios, 304. _cada minuto y cada 30 minutos._ |
| 15 | La página que consulta → La cinta de avisos y eventos en rojo | **lo rojo y vigente.** Sin sesión no se muestra. El color propio del equipo no cambia el titular ni las reglas de «Por verificar». |
| 16 | La página que consulta → «Cómo amaneció» | **externo, interno y ayer.** |
| 17 | La vista de cada persona → «Cómo amaneció» | **qué se ve y en qué orden.** También en «Lo que viene», donde se pliegan y se ordenan las secciones. |
| 18 | La página que consulta → «Lo que viene» | **prospectiva e interno.** |
| 19 | La página que consulta → «Detalle» | **los mismos datos, abiertos.** |
| 20 | La página que consulta → «Indicadores» | **lo mismo y cuatro documentos del sitio.** feed.json cada 10 minutos, boletin.json, dashboard.json y el resumen de la Memoria. Si uno no llega, sus filas dicen «Sin dato». |
| 21 | La página que consulta → Imprimir | **botón «Imprimir».** |
| 22 | La página que consulta → «Datos públicos» | **sin esperar la sesión.** |
| 23 | GET tormentas y GET salud → «Datos públicos» | **tormentas, sin cuenta.** La página lo pide cuando toca un cálculo nuevo. Las listas de dengue no salen de la API: son archivos del sitio. |
| 24 | Cualquier persona → «Datos públicos» | **lee las dos páginas públicas.** |

**Si algo falla:**

- **Un reporte interno pasa su plazo o nunca llegó.** Sale en faltantes y la pantalla lo cuenta como vencido. Una sede sin reporte vigente es «sin dato», no abierta, y su comparación dice «Falta dato».
- **Los robots dejan de enviar.** Cada dato externo pasa a «Atrasado» al cumplir el plazo de su fuente. Pasadas 3 horas la pantalla lo avisa arriba, y la vigilancia de GitHub, programada cada 6 horas para leer GET salud, abre una incidencia cuando lo ve. Con una proyección de más de 36 horas también avisa, y los días que ya pasaron no se muestran.
- **Una fuente que da nivel deja de llegar.** Si en ese tema no queda otro nivel vigente, su fila dice «Atrasado», en qué nivel estaba, dónde y a qué hora. Si queda otro, la fila muestra ese, o «Incompleto» si es «Sin peligro», y nombra el aviso que falta o la estación que estaba en naranja o rojo; el último nivel queda en el detalle. Si lo que calló estaba peor que su fila e igual o peor que lo peor confirmado, el titular lo dice primero, hasta por tres días.
- **El documento de avisos del sitio no llega o es viejo.** La cabecera dice «Avisos oficiales: sin dato», nunca que no hay avisos.
- **Se cae la red o vence la sesión.** La pantalla dice qué falló y deja lo último con su hora; al vencer la sesión oculta lo interno. En la consola lo escrito sigue en la página; al volver a entrar con la misma cuenta hay que guardarlo de nuevo. Si el dato ya había llegado, el servidor lo reconoce y no crea otra revisión.
- **El servidor no confirma la salida.** Lo interno se oculta en el acto y la página avisa que la sesión puede seguir abierta. La consola deja un botón para cerrarla otra vez; las pantallas insisten solas cada minuto. Al recargar, las dos piden el cierre de nuevo.
- **Dos personas cambian el mismo registro.** La segunda recibe 409 y ve los campos que no coinciden, con las dos versiones; hasta que elige no se guarda nada.
- **Un robot manda un documento roto.** La ingesta lo rechaza y las pantallas siguen con el último bueno, con su hora.
- **La base no responde o llegó a su límite diario.** La API responde 503 y, si es el límite del plan gratuito, dice que vuelve a las 19:00 de Lima. Nada queda guardado a medias.
- **El sitio se publica fuera de Cloudflare.** No hay API: la entrada «Tablero» no aparece en el menú.
- **No hay un cálculo de tormentas vigente.** La página dice que no se sabe si hay tormentas, no dibuja ninguna proyección y envía a los avisos del SENAMHI. Pasa cuando ningún equipo que calcula está encendido y puede enviar: un cálculo vence a los 90 minutos de su imagen.

</details>

<a id="a17"></a>

#### Anexo A17 · Tablero: tormentas, lluvia fuerte en las próximas 6 horas

Cómo se calcula, distrito por distrito, la probabilidad de lluvia fuerte: 5 mm por hora o más a menos de 10 km. Corre cada 15 minutos fuera de GitHub Actions: en Google Cloud, con una Mac del propietario de respaldo. El resultado se lee sin cuenta. Es experimental y no es un aviso oficial: esos los emite el SENAMHI.

![Anexo A17: Tablero: tormentas, lluvia fuerte en las próximas 6 horas](anexos/a17.svg)

_In English: [anexos/a17-en.svg](anexos/a17-en.svg)._

<details><summary>A17 en texto: 20 pasos, 24 conexiones y 13 casos de falla</summary>

| Paso | Dónde | Qué hace | Tecnología |
|---|---|---|---|
| **Propietario** | Propietario y fuentes | Instala el programa con una orden en cada equipo: en la Mac, y en Google Cloud desde su terminal web. Pega la misma clave en Cloudflare y en Google. Una versión nueva también se instala a mano. | --instalar, --clave, instala.sh |
| **GOES-19 (NOAA): lluvia por satélite** | Propietario y fuentes | Una imagen cada 10 minutos, con puntos de unos 2 km; llega unos 11 minutos después de empezar a tomarla. Es una estimación por la temperatura de las nubes y no ve toda la lluvia fuerte. | NetCDF, h5py |
| **GFS (NOAA) e IFS (ECMWF)** | Propietario y fuentes | Dos modelos del tiempo con una corrida cada 6 horas. De los dos se leen la lluvia, la inestabilidad y el agua en el aire; del GFS, también la humedad. Se piden solo esos campos: unos 5 y 3 MB por corrida. | GRIB2, HTTP Range |
| **SENAMHI: radares de Piura, Ica y Lima** | Propietario y fuentes | Una imagen de cada radar cada 5 minutos. La lista solo trae las últimas 3 horas; las anteriores siguen un tiempo en su servidor y se piden por su nombre. Corta los pedidos de GitHub. | PNG |
| **Google Cloud: el principal** | Calcular | Enciende un contenedor, hace la misma vuelta que la Mac en unos 10 segundos y lo apaga. No se duerme. Instalado por el propietario el 28 de diciembre de 2026. Puede haber otro respaldo al lado de un n8n, que se instala a mano. _minutos 3, 18, 33 y 48._ | Cloud Run, Cloud Scheduler, tormentas_nube.py |
| **La Mac: calcula, o queda de respaldo** | Calcular | Cada vuelta calcula, envía, cuenta un día terminado, rehace las horas apagada y ordena lo guardado; si un paso falla, los otros siguen. Dormida no corre. Puesta de respaldo, envía solo si lo publicado se atrasa media hora. _minutos 0, 15, 30 y 45, y al iniciar sesión._ | launchd, tormentas_equipo.py |
| **Movimiento y tormentas** | Calcular | Lleva la lluvia a celdas de 4,4 km y mide hacia dónde se movió en la última media hora. Cada mancha de 5 mm/h o más, de unos 100 km² como mínimo, se sigue hacia atrás; hacia adelante se dibuja solo una hora. | OpenCV, movimiento.py, celulas.py |
| **Rasgos de cada celda** | Calcular | Cuánta lluvia hay a 10, 25, 50 y 100 km de la celda y del lugar de donde viene el aire, si crece o se apaga, la hora de Lima, la región, la altura y lo que dan el GFS y el IFS para esa hora. | rasgos.py, ambiente.py |
| **Probabilidad por ventana** | Calcular | Árboles de decisión sumados, en cuatro ventanas: tres de una hora y una de tres, que empieza 3 h 30 min después de la imagen y es la que da tiempo de actuar. Más lluvia cerca nunca baja el número. El ajuste se rehace a mano. | modelo.py, arboles.py |
| **Archivo de radar: otro programa** | Calcular | Guarda esas imágenes en una computadora en el Perú: una por media hora, y todas cuando llueve. Hasta 5 GB; lo viejo puede pasar a un disco externo o al Google Drive de la persona. No publica ninguna imagen. Sirven para el radar a 2 horas y para medir si el radar mejora el pronóstico de 6 horas. | radar_senamhi.py, radar_archivo.py, launchd |
| **Radar a 2 horas, en la misma computadora** | Calcular | Cada 5 minutos, si llegó una imagen de Piura o de Lima, calcula hacia dónde va la lluvia y envía solo el resultado. De Lima, por ahora, va solo la hora: su radar marca lluvia que el satélite no ve. El 29 de diciembre de 2026 aún no había llegado nada al sitio. | radar_vivo.py, launchd |
| **Documento y su contrato** | Comprobar, guardar y enviar | Lleva la lluvia de ahora, la probabilidad, las tormentas, los distritos según su capital y cuánto acierta. El mapa y la lista tienen que decir lo mismo. Vence a los 90 minutos de la imagen. Ver [A14](#a14). | tablero-tormentas/1, validar.py |
| **Envío con su propia clave** | Comprobar, guardar y enviar | El programa inventa la clave y la guarda en el llavero de macOS: no la imprime ni la escribe en un archivo. En Google va como secreto del proyecto. Abre solo la entrada de las tormentas. Lo que no se pudo enviar espera a la vuelta siguiente mientras no venza. | Llavero de macOS, Secret Manager, ext_envio.py |
| **Lo guardado, en cada equipo** | Comprobar, guardar y enviar | Todos los pronósticos por 21 días y después uno por hora, hasta 500 MB; la cuenta de los aciertos, para siempre. Cada uno con su huella: si cambia, no se cuenta. La Mac lo copia a un disco externo si se conecta; Google, en un depósito privado, con copia de los últimos siete días. | NPZ, comprobacion.jsonl, tormentas.tar |
| **Cuenta diaria de aciertos** | Comprobar, guardar y enviar | Desde las 02:00 de Lima compara el día UTC que terminó con lo que después vio el mismo satélite, no con pluviómetros. Un día sin pronósticos también se anota. Las horas apagada se rehacen en una cuenta aparte, que la página no usa. | comprueba.py, reconstruye.py, recalibra.py |
| **POST ingesta/tormentas y radar** | Tablero | Pide su propio token y el SHA-256. Rechaza lo que pasa de 1,5 MB, no tiene la forma, es de ejemplo, vence más de dos horas después de calculado o no es más nuevo. Guarda solo el último documento. Ver [A16](#a16). | Pages Functions, D1 TABLERO_DB |
| **GET /api/tablero/tormentas y radar** | Tablero | Entrega el último documento de cada uno sin pedir cuenta, o null si nunca llegó uno. Solo puede leer ese tipo: nada de lo que cargan las áreas. La respuesta se guarda un minuto en la caché de Cloudflare. | ETag, Cache API |
| **Página pública de tormentas** | Tablero | Mapa de la lluvia y de cada ventana, capitales de distrito y cuánto acierta. Al abrir marca desde 20 %: de cada 10 de esas marcas con 3 horas, no ven lluvia fuerte ahí 6 en todo el Perú y 8 en la costa. «Lo que viene», que pide cuenta, lleva una línea con el resumen. Trae además el radar a 2 horas de Piura. | #/publico/tormentas, lectura.js |
| **Mis lugares, en el navegador** | Tablero | Hasta 500 lugares, el porcentaje para marcar y el tiempo que se necesita. Nada de eso se envía. La búsqueda baja del sitio la lista del departamento, hecha con OpenStreetMap, y filtra ahí mismo. Avisa solo con la página abierta. | localStorage, CSV |
| **Vigilancia** | Tablero | Abre una incidencia tras 24 horas sin un cálculo nuevo. También si falta un modelo del tiempo, si la cuenta se atrasa más de 3 días o si se acierta menos que diciendo lo habitual a esa hora. La cierra cuando se arregla. Ver [A10](#a10). | tablero-vigila.cjs, watchdog.yml |

| N.º | De → a | Qué viaja, cuándo y por qué |
|---|---|---|
| 1 | Propietario → Google Cloud: el principal | **instala con una orden.** Crea un proyecto aparte, con aviso por correo desde el primer centavo y un tope de 10 dólares al mes. Se puede repetir: así también se actualiza. _una vez, y con cada versión nueva._ |
| 2 | Propietario → La Mac: calcula, o queda de respaldo | **instala el programa.** Queda en su propia carpeta, con sus bibliotecas: la copia del repositorio ya no hace falta. _una vez, y con cada versión nueva._ |
| 3 | Google Cloud: el principal → Movimiento y tormentas | **hay una imagen nueva.** Es el mismo programa. Lo que una vuelta deja para la siguiente se baja del depósito al empezar y se sube al terminar. |
| 4 | La Mac: calcula, o queda de respaldo → Movimiento y tormentas | **hay una imagen nueva.** Si la última imagen ya se usó, la vuelta no calcula y sigue con lo demás. |
| 5 | GOES-19 (NOAA): lluvia por satélite → Movimiento y tormentas | **imágenes de la última hora.** Las ya leídas salen del disco. Hacen falta 3 de las 4 de la última media hora. |
| 6 | GFS (NOAA) e IFS (ECMWF) → Rasgos de cada celda | **la corrida más nueva que sirva.** Si una no se puede leer, se prueba con la anterior: hasta 13 horas y media de edad en el GFS y 20 en el IFS. |
| 7 | Movimiento y tormentas → Rasgos de cada celda | **lluvia y hacia dónde va.** |
| 8 | Rasgos de cada celda → Probabilidad por ventana | **rasgos por celda y ventana.** |
| 9 | Movimiento y tormentas → Documento y su contrato | **tormentas y su recorrido.** Las 80 con más lluvia, como máximo. |
| 10 | Probabilidad por ventana → Documento y su contrato | **probabilidad por ventana.** Un número cada dos celdas, en el Perú y hasta 10 km fuera de su borde. Más allá no se da ninguno. |
| 11 | Documento y su contrato → Envío con su propia clave | **el documento que cumple.** |
| 12 | Documento y su contrato → Lo guardado, en cada equipo | **el pronóstico, antes de enviarlo.** Cambiarlo después de saber qué pasó sería hacer trampa. |
| 13 | Propietario → POST ingesta/tormentas y radar | **pega la clave en Cloudflare.** --clave la copia al portapapeles sin mostrarla; va como secreto TABLERO_TORMENTAS_TOKEN y vale desde la publicación siguiente del sitio. _una vez._ |
| 14 | Envío con su propia clave → POST ingesta/tormentas y radar | **POST con el token y el SHA-256.** Hasta tres intentos. No basta con un 200: la respuesta tiene que nombrar la hora de ese documento. _con cada imagen nueva._ |
| 15 | POST ingesta/tormentas y radar → GET /api/tablero/tormentas y radar | **el último documento.** |
| 16 | GET /api/tablero/tormentas y radar → Página pública de tormentas | **el cálculo, cuando toca uno nuevo.** La página pide unos 14 minutos después del cálculo anterior. Si no llega nada espera cada vez más, hasta 10 minutos entre pedidos. |
| 17 | Página pública de tormentas → Mis lugares, en el navegador | **probabilidad de cada lugar.** El mapa entero viaja en el documento y el lugar se consulta en el navegador. |
| 18 | GET /api/tablero/tormentas y radar → Vigilancia | **horas sin cálculo y último documento.** Las horas salen de /api/tablero/salud. Los otros tres avisos salen del documento, si tiene 3 horas o menos. _cada 6 h y tras cada envío de tablero.yml._ |
| 19 | Lo guardado, en cada equipo → Cuenta diaria de aciertos | **pronósticos e imágenes de un día.** La cuenta vuelve a la carpeta como una línea. Las imágenes que falten se bajan otra vez de la NOAA. _un día por vuelta._ |
| 20 | Cuenta diaria de aciertos → Probabilidad por ventana | **corrección, si de verdad mejora.** Desde 20 días con lluvia fuerte. Mira los últimos 60 días y no se usa si empeora la costa o alguna región. |
| 21 | Cuenta diaria de aciertos → Documento y su contrato | **resumen de los últimos 60 días.** La página dice cuántos pronósticos llegaron de los 96 esperados en un día. |
| 22 | SENAMHI: radares de Piura, Ica y Lima → Archivo de radar: otro programa | **imágenes nuevas.** Un pedido a la vez, con pausa. Si el servidor responde que no, espera 1, 4, 16 y 24 horas. _cada 5 minutos._ |
| 23 | Archivo de radar: otro programa → Radar a 2 horas, en la misma computadora | **imagen nueva.** Lee las imágenes guardadas; no pide nada al SENAMHI. _cada 5 minutos._ |
| 24 | Radar a 2 horas, en la misma computadora → POST ingesta/tormentas y radar | **POST del radar.** A /api/tablero/ingesta/radar, con la misma clave de las tormentas. Va la lluvia en celdas, nunca la imagen. _con cada imagen nueva._ |

**Si algo falla:**

- **El equipo que calcula está apagado, dormido o sin internet.** Con Google y la Mac instalados, la Mac envía en cuanto lo publicado se atrasa media hora. Si no calcula ninguno, a los 90 minutos de la última imagen la página quita la proyección, dice desde qué hora no hay datos y manda a los avisos del SENAMHI. Mientras solo esté la Mac, lo más probable es que falte de noche, que es cuando más llueve en la costa norte.
- **Pasan más de 24 horas sin un cálculo nuevo.** El vigilante, programado cada 6 horas, abre «No se calculan las tormentas» y la cierra cuando vuelve a llegar uno. Antes no avisa: de noche es normal que la Mac duerma. Si se detuvo a propósito, el aviso se cierra con la variable TORMENTAS=no.
- **El programa no está instalado (lo está desde el 28-12-2026).** La página dice que no llega ningún cálculo y que no se sabe si hay tormentas. No se abre ninguna incidencia. Al empezar a usarlo se abre una, porque aún no se contó ningún día: se cierra sola cuando se cuenta el primero.
- **El GOES-19 se atrasa o una imagen no se puede leer.** Se prueba tres veces en 3 minutos y, si no, en la vuelta siguiente. Una imagen dañada se salta. Sin la más nueva, o si esa tiene más de 45 minutos, no se calcula.
- **El satélite dejó un hueco en la imagen.** La cuenta se hace dos veces, con el hueco seco y con lluvia fuerte en él. Donde no coinciden, o falta más del 5 % a menos de 50 km, dice «sin dato», que no es lo mismo que sin lluvia.
- **Falta el GFS, el IFS o los dos.** El cálculo sigue con un ajuste hecho para cada caso, también sin ninguno. La página avisa que a 3 horas o más acierta menos y se abre una incidencia.
- **Una fuente cambia de formato.** Antes de usar cada archivo se revisan su hora, su grilla y que sus valores sean posibles; en el GOES-19 y el IFS, también la unidad. Si cambió el GOES-19 no se publica nada; si cambió un modelo del tiempo, se usa su corrida anterior mientras sirva y después se calcula sin él.
- **El documento no cumple el contrato.** No se guarda ni se envía, y la vuelta siguiente lo intenta otra vez. La página sigue con el anterior hasta que vence.
- **El Tablero no responde, o la clave falta o no es la misma.** El documento espera a la vuelta siguiente, hasta que vence o sale uno nuevo. En esa Mac, tormentas_equipo.py --estado dice qué falló.
- **Faltan imágenes para contar un día.** Se intenta cada 3 horas sin detener a los días que siguen. Después de 40 intentos se cuenta con las que haya. Con más de 3 días de atraso se abre una incidencia.
- **Se pierde lo guardado en un equipo.** En Google queda una copia de cada uno de los últimos siete días, y sigue sola con la más nueva. En la Mac, solo la del disco externo, si se conecta. Sin copia, la cuenta de los aciertos y la corrección empiezan de cero. Nadie de afuera puede revisar un pronóstico viejo.
- **Google no puede leer o guardar lo suyo.** El pronóstico sale igual, sin la cuenta de los aciertos, y esa vuelta no guarda nada: nunca escribe encima de lo que no pudo leer.
- **El gasto de Google llega a 10 dólares en un mes.** Google detiene el cálculo en ese proyecto hasta el mes siguiente y avisa solo la Mac. Un mes normal no paga nada. Google no aclara si ese tope alcanza a los trabajos programados, como este: por eso avisa también por correo desde el primer centavo.

</details>

<!-- anexos:fin -->

### Lo esencial

- **Tres recolectores leen la misma lista.** `registry/sources.json` dice
  quién pide cada URL. GitHub Actions baja casi todo a las 23:37 y otra vez a
  las 12:17; n8n en la nube baja cada noche (22:50) una segunda copia de todo
  lo que no está prohibido ni bloqueado, haya fallado Actions o no, salvo las
  fuentes con `n8n: false`; si nadie leyó el `robots.txt` de una URL
  (`unknown`), lo lee antes y la pide solo si lo permite; el equipo en el Perú (21:00) baja lo que no responde fuera del país y el
  resto de su lista fija. La corrida diaria no usa un navegador: sigue el
  registro, que el sondeo semanal arma con lo que mide (y ahí se lee
  `robots.txt`). Antes de pedir directo una URL cuyo `robots.txt` no leyó
  el sondeo (fuera del registro, asignada a otro canal o `unknown`), la
  corrida lo lee: si no la permite, o no responde y el registro no la da
  por permitida, no la pide. La
  escalera de extracción (`scrape-ladder.yml`: `robots.txt` → petición
  simple → cabeceras de navegador → Chromium → Firecrawl, que se detiene
  ante cualquier verificación anti-robots) es una herramienta para
  investigar fuentes nuevas, no un paso de la corrida.
- **Nada se publica a medias.** Si algo falla antes del despliegue sigue
  publicado el sitio anterior, y cada dato muestra su fecha real.
- **Servidor y base de datos, solo para las consolas, el boletín por correo,
  los contadores anónimos y el Tablero.** El sitio es estático. Con el sitio en
  Cloudflare, funciones de Cloudflare Pages atienden la consola de lugares
  (`/api/geo/`, con la base D1 `GEO_DB`), la consola de documentos
  (`/api/docs/`: guarda el PDF subido en la rama `data-manual` con el
  secreto `DOCS_GITHUB_TOKEN` y pide una actualización con
  `repository_dispatch` `enso-refresh`), la suscripción al boletín
  (`/api/boletin/`: doble confirmación, preferencias y baja, en la misma base;
  el correo lo manda n8n con Gmail, [anexo A13](#a13)), los contadores
  anónimos de las versiones de los mapas, del boletín y del sitio y del uso de
  cada pestaña (`/api/ab/` y `/api/uso/`, en la misma base, sin IP ni
  cookies) y el Tablero (`/api/tablero/`, con su propia base D1 `TABLERO_DB` y
  sus propias cuentas; sin cuenta solo da el cálculo de tormentas y hace
  cuántas horas llegó cada documento; anexos A15 a A17). En GitHub Pages no hay API: las
  consolas y el Tablero quedan sin servidor, el boletín no ofrece suscripción
  y el sitio no manda nada.
- **Los datos personales se guardan poco tiempo.** La IP de cada ingreso a las
  consolas se borra del registro a los 30 días y los contadores de intentos, a
  las 24 horas (`functions/_lib/sesion.js`). Darse de baja del boletín borra la
  fila con el correo, y una suscripción sin confirmar se borra a los 7 días
  (`functions/_lib/boletin-subs.js`).
- **El color de un aviso es el nivel que dio su institución, para hoy.** El
  observatorio decide qué lugares se pintan, no el nivel: el de los avisos meteorológicos del SENAMHI
  sale, desde el 17 de diciembre de 2026, de los mapas diarios de su GeoServer
  (IDESEP), distrito por distrito; el sitio pinta el nivel de los días ya
  empezados en Lima y raya encima uno más alto que viene. Un aviso sin nivel
  dice por qué ([anexo A12](#a12), [niveles de aviso](niveles-de-aviso.md)).
- **Una lectura que funciona no prueba que sea correcta.** Cada corrida
  compara cada serie con la publicación anterior, controla rangos en dos
  niveles (lo imposible se descarta, lo récord se publica con aviso),
  comprueba la base declarada y contrasta las fuentes entre sí; antes de
  fusionar un cambio, el simulador de deriva y la prueba de estrés corrompen a
  propósito las respuestas reales; y cada lunes la auditoría de deriva relee
  las copias de la semana con el código de hoy ([anexo A14](#a14)).
- **Cada cambio se prueba antes de fusionarlo.** `ci.yml` corre en cada PR,
  también en borrador: complejidad, pruebas sin navegador, recorridos y
  accesibilidad, en paralelo. `revision-ia.yml` comenta como consejo y nunca
  bloquea ([revisión automática](revision-ia.md)); quién revisa y quién puede
  vetar está en [REVIEW_ROLES](process/REVIEW_ROLES.md). Las acciones de los
  flujos van fijadas por commit y Dependabot propone las nuevas cada mes.
- **Alguien mira lo que corre solo.** El vigilante (`watchdog.yml`, cada 6
  horas) revisa el sitio, los recolectores, el sondeo semanal, los demás flujos
  programados, el Tablero y el cálculo de tormentas, y abre un issue si algo
  falla o deja de correr ([anexo A10](#a10)).

## Pipeline (`python/enso/`)

| Módulo | Función |
|---|---|
| `drift.py` | Guardia de regresión entre corridas: compara cada lectura de una fuente con su publicación anterior y anota `history-rewritten` (valores antiguos reescritos; no se cierra solo), `history-point-changed` (un valor antiguo que cambia más de 1,0), `series-hole` (un periodo que falta en medio), `recent-sign-flip` (un valor publicado que vuelve como su espejo), `series-shrunk`, `series-regressed` y `series-missing`; `base_offsets` comprueba que una serie de base fija promedie cero en esa base (`base-mismatch`) y `drop_future` quita los periodos de más de 45 días adelante. Función pura; `tools/drift_audit.py` la aplica a todas las versiones de `data-archive` ([auditoría de deriva](auditoria-deriva-fuentes.md)) |
| `fetch.py` | Descarga con reintentos, plazos de tiempo (no de tamaño: el tope de 5 MB por feed lo aplica `feedparse.py` al leer y el de 20 MiB por copia, `archive.py`) y respaldo en el Internet Archive (CDX y, si se activa con `ENSO_ARCHIVE_SAVE=1`, Save Page Now, solo para una URL que su `robots.txt` permite: `Fetcher._may_save`). Antes de pedir directo una URL que el sondeo semanal no cubrió (fuera del registro, asignada a otro canal o con `robots.txt` `unknown`), lee su `robots.txt` (15 s y un reintento si falla): si no la permite, o no responde y el registro no la da por permitida, no la pide (`Fetcher._robots_skip`). El tiempo está acotado: conectar, 15 s; cada pedido, 5 min las fuentes oficiales y 1 min cada feed en total (el plazo del cliente es por lectura y un servidor que manda la respuesta de a pocos bytes no lo agota), sin reintento si se agota; cada servidor lleva la cuenta de sus fallos seguidos (un pedido sin respuesta suma uno, una respuesta que no termina a tiempo dos, una URL que solo recibió 429 o 5xx uno, y cualquier otra respuesta la pone en cero; Save Page Now lleva la suya): con 3 recibe un solo intento por URL, y con 5 ya no se le pide nada en la corrida; tras el último intento no se espera. Todas las fuentes oficiales juntas, 8 min (`OFFICIAL_BUDGET_S`), empezando por el ENFEN (listado y último comunicado), el ICEN y la ENSO Diagnostic Discussion (`OFFICIAL_FIRST`); pasado ese tiempo, las que falten siguen solo con las copias del Perú y de n8n o con su dato anterior (ya no se pide al Internet Archive). Una respuesta rota (gzip mal declarado, redirecciones sin fin) es una URL fallida más, no un error que detenga la corrida |
| `feeds/__init__.py` | Lo común a los lectores: la huella del formato (`fingerprint`, `FormatChanged`), tablas de meses sin depender del idioma del sistema y el control de rango en dos niveles (`check_series`, WMO-No. 488): solo se descarta lo físicamente imposible (ICEN y Niño 1+2 fuera de −8 a +12 °C, `COASTAL_SST_HARD`); un valor más allá del récord se conserva con `value-beyond-record`, y también avisan `step-beyond-record` (un salto mayor que cualquiera de la serie) y `zero-fill` (ceros finales de relleno, que se quitan) |
| `feeds/cpc.py` | Lectores de los archivos de texto de NOAA/CPC: semanal OISST, mensual por región, RONI/ONI, matrices año×mes (SOI, presiones, vientos), contenido de calor y la ENSO Diagnostic Discussion |
| `feeds/peru.py` | Lectores del ICEN del IGP, del listado de comunicados del ENFEN (HTML y WordPress JSON) y del texto de cada comunicado (PDF) |
| `signals.py` | Categorías ICEN 2024, eventos ICEN, categorías ONI/RONI y la señal del equipo GRD |
| `observatory.py` | Catálogo de fuentes, adquisición con respaldo, armado de la publicación, registro de incidencias y CLI |
| `cenepred_escenario.py` | Escenario de riesgo por lluvias del CENEPRED por distrito («Mi zona»): lee la lista pública de escenarios del SIGRID y el ZIP del vigente hoy (lector de Excel sin dependencias), detiene la lectura ante un cambio de formato, conserva el anterior si nada llega (incidencias `escenario-*`), publica `escenario-distritos.json` con la copia del ZIP en el archivo y da su fila del panel de vigencia (`freshness_item`). La regla `FOLLOW` es la que siguen n8n y el Perú |
| `boletin.py` | Boletín de eventos El Niño (pestaña Boletín y correo de n8n): con los avisos oficiales del mapa de alertas, el estado y las probabilidades del ENFEN y el escenario del CENEPRED arma `boletin.json` con el nivel de cada departamento, los diez más críticos, la edición, sus cambios y la regla de aviso de cada uno; también el correo (`boletin-correo.html`), el texto para WhatsApp y dos CSV ([boletin](boletin.md)) |
| `correcciones.py` | Las correcciones de un aviso que el boletín ya mandó mal (`config/correcciones-boletin.json`): las valida, abre una edición con la línea «Corrección», marca lo que estaba mal en las ediciones guardadas y le da a n8n el correo ([operaciones](operaciones.md)) |
| `n8n_flujos.py` | Compara la versión con que corren en n8n el recolector y el boletín con la del repositorio (`n8n/dist/versiones.txt`) y abre `n8n-flow-old` si no son iguales ([n8n](n8n.md#cambios-y-actualizaciones)) |
| `boletin_img.py` | La imagen del boletín para compartir (`boletin.png`, 1200 × 630: mosaico, contadores, ENFEN y qué cambió), dibujada sin dependencias, y su página con Open Graph (`boletin-compartir.html`) para la vista previa en WhatsApp, Slack o Teams ([boletin](boletin.md#imagen-para-compartir-y-vista-previa)) |
| `nombre.py` | El nombre con que cada programa se presenta a las fuentes, uno solo para todos y sin datos de nadie: `proyecto-datos-abiertos/1.0 (programa automatico)`; también los nombres con que se busca nuestro grupo en `robots.txt` (el de hoy y el anterior). `n8n/nombre.mjs` lo lee de aquí |
| `vias_puntos.py` | Dónde está cortada una vía nacional, según las listas que cargan los mapas de Provías Nacional y del MTC. Las baja el recolector del Perú. Una lista vacía, corta o que cambió de forma es «no se sabe» (`NoSeSabe`), nunca cero cortes. Aún no se muestra en el tablero |
| `desvios_escritos.py` | El desvío que Provías Nacional escribe para cada vía cortada, con su fecha y sin datos de contacto. Lo lee el recolector del Perú, que sube solo un resumen. Lo que no se entiende queda «dudoso», y ninguna clase dice que una ruta esté abierta. Aún no se muestra en el tablero |
| `error_con_200.py` | Reconoce un error que llega con código 200: un cuerpo que es el objeto de error de su servidor (JSON o XML), cortado o ilegible. Lo usan `reach.judge` y el recolector del Perú para no guardarlo encima de la última copia buena; su gemelo está en `n8n/lib/classify.js` |
| `reach.py` | `robots.txt` según RFC 9309 (la regla más larga gana), que leen el sondeo semanal y, antes de pedir directo lo que el sondeo no cubrió, la corrida diaria; y clases de alcance por red (Actions, n8n, Perú): `judge` sigue a `n8n/lib/classify.js` y `tests/fixtures/reach-parity.json` lo comprueba en los dos |
| `causas.py` | Por qué no nos responde una fuente, con una causa de una lista corta, a quién le toca y qué hacer. Compara lo que respondió fuera del Perú con lo que respondió en el Perú; con una sola medición, un rechazo queda sin diagnóstico ([operaciones](operaciones.md#cuando-una-fuente-no-responde)) |
| `candidatas.py` | Fuentes que alguna vez rechazaron un pedido y no están en el registro (`registry/candidatas.json`): qué se usa en su lugar, el respaldo y la prueba. Las que se pueden medir se miden cada semana desde GitHub y cada noche desde el Perú |
| `rutas.py` | Arma `registry/RUTAS.md`, la tabla de rutas de las fuentes que no responden en todas partes: causa, ruta, último día que respondió y a quién le toca. La escribe `tools/build_registry.py` |
| `mudanza.py` | A dónde se mudó una dirección que todavía contesta: otro servidor, o una página corta que solo lleva a otra parte. La sonda lo anota (`lleva_a`) y `registry/RUTAS.md` lo dice, para cambiarla en el registro antes de que apaguen la vieja |
| `feedparse.py` | Lector tolerante de RSS 2.0/1.0, Atom, JSON Feed y listados de gob.pe: repara XML mal formado, fechas y codificaciones |
| `hazardparse.py` | Lectores de alertas sin RSS: GeoJSON de USGS, boletines y avisos especiales de la DHN, mensajes del PTWC, boletines del CENVUL, canal de Telegram y capas del SENAMHI (su GeoServer IDESEP por WFS y, de respaldo, la copia del INDECI en GEOSINPAD por ArcGIS REST: `Feed.alt` en `news.py`, con `primaryError` en el estado de la fuente), reportes del COEN y focos de calor de FIRMS |
| `dhn_viento.py` | Los avisos especiales de viento de la DHN: cuánto sopla y en qué tramos de la costa y mar abierto, y qué departamentos toca. Lee el pronóstico entero o dice qué no entendió ([catálogo](catalogo-fuentes.md)) |
| `declaraciones.py` | Lo que una autoridad dijo o decidió sobre un daño que ya ocurre, según los titulares de tres días: quién, tema, titular, medio, hora y enlace. No confirma ni cuenta |
| `documentos.py` | Del aviso a su documento: sigue cada publicación del COEN a su PDF y lee los departamentos, provincias o distritos expuestos, la estación de los avisos hidrológicos, la vigencia y el texto; descarta el PDF de otra publicación ([mapa-alertas](mapa-alertas.md), [prueba hacia atrás](documentos-backtest.md)) |
| `geo.py`, `limites.py`, `geopoly.py`, `geo_overrides.py` | Ubicación por distrito, provincia y departamento (UBIGEO del INEI): por el texto, por los campos de la fuente o por coordenadas (límites del IGN en `limites.py`; departamentos del INDECI en `geopoly.py` para focos de calor y polígonos), más las correcciones de la consola |
| `lugares.py` | Más fino que el distrito: los 103 mil centros poblados del INEI, el IGN y la SDOT (`data/lugares.json.gz`) y las 231 cuencas de la ANA (`data/cuencas.json.gz`), los dos de la IDEP; busca el centro poblado que nombra un texto solo dentro de su distrito y da la cuenca de un punto o de un distrito ([georreferenciación](georreferenciacion.md#más-fino-que-el-distrito-centros-poblados-y-cuencas-pythonensolugarespy)) |
| `aguas.py` | Un paso más fino que el distrito cuando la fuente no nombra un centro poblado: los 47 mil ríos, quebradas, lagunas, nevados y abras con nombre de la Carta Nacional 1:100 000 del IGN (`data/aguas.json.gz`, de la IDEP), por distrito; busca el que nombra un texto («desborde del río Chiguata») solo dentro de su distrito y da su punto, si su tramo es corto, o su cuenca ([georreferenciación](georreferenciacion.md#ríos-quebradas-y-lagunas-pythonensoaguaspy)) |
| `news.py` | Feeds RSS/Atom de noticias: estado de cada feed, filtro de relevancia, agrupación de notas similares, histórico de solo anexar y CSV |
| `retiradas.py` | Las notas de prensa retiradas a pedido de la persona que nombran (`config/noticias-retiradas.json`, con HMAC y sin decir cuáles son): se filtran al leer cada copia, y un aviso oficial nunca se retira ([operaciones](operaciones.md)) |
| `news_equipo.py` | Las notas con un peligro de clima y un lugar, en el esquema del equipo de prevención (`news/eventos-noticias.csv`): una fila por nota y UBIGEO, con el tipo de peligro fino sacado del texto |
| `sourcefeed.py` | Alertas y reportes de peligros de los últimos 7 días (con las fuentes de alertas que no respondieron) y la última novedad de cada fuente oficial, agrupada por tipo. Vigila los niveles: `audit_levels` (`alert-level-unread`, `-norule`, `-conflict`, `-approx`) y `audit_grey_map` (`alert-map-grey`: la mitad o más, y al menos 4, de los avisos de pronóstico vigentes o próximos sin nivel ni zonas, sin contar los que no tienen escala por diseño) |
| `rios.py` | Hasta cuándo rige un aviso hidrológico: rige mientras el SENAMHI lo tenga en su lista; fuera de ella, hasta que lo reemplaza otro posterior de su estación o vence la vigencia que imprime el INDECI. Guarda en `news/feeds.json` qué avisos traía la última lista leída |
| `severity.py` | Nivel, vigencia y tipo de cada aviso de peligro para el mapa de alertas: el nivel es el que dio la institución en su escala (un aviso sin nivel queda «sin nivel»), nunca uno calculado; el sitio solo compara la vigencia con la hora |
| `enlaces.py` | Dos direcciones por cada aviso: la página que abre una persona (`url`) y la respuesta de datos que leyó el observatorio (`dataUrl`). |
| `textnorm.py` | Forma del texto antes de leer un nivel: plegado (tildes, mayúsculas, guiones de corte del PDF), raíz de flexión del español, números romanos y en palabras, y lectura aproximada marcada de una errata; nunca traduce ni adivina (docs/niveles-de-aviso.md). También el largo de un texto que lee una persona (`fit_text`): si no entra, termina en una oración o en una palabra entera y dice «… (sigue en la fuente)» |
| `tsunami.py` | Qué dice de un tsunami un boletín de la DHN o un mensaje del PTWC, con una lista cerrada de frases: solo una frase entera que se conoce termina una alerta; lo demás queda «no leído» y la alerta anterior sigue |
| `sinadef.py`, `zip_corrido.py` | Lo que corre el recolector del Perú sobre el archivo del SINADEF (Minsa, 690 MB, una línea por persona fallecida): cuenta las muertes por mes y departamento mientras llega y descarta las líneas. `zip_corrido.py` lee un ZIP por partes, sin tenerlo entero, y comprueba la suma de cada archivo de adentro. Los totales los lee `tablero/ext_defunciones.py` |
| `senamhi_avisos.py` | Tabla de avisos meteorológicos del SENAMHI (`?p=aviso-meteorologico`), leída de la copia de `data-peru` en sus dos formas (filas `<tr>` hasta el 28-11-2026; `AVMET_FILAS` con la escala de `AVMET_NIVELES` del 29-11 al 16-12): número, emisión, inicio, fin y nivel de cada aviso, para los que llegan por Telegram y por el COEN. Desde el 17-12-2026 la página es la aplicación `observatorio.senamhi.gob.pe`, sin filas en el HTML (su API solo responde desde el Perú): la tabla queda como respaldo y el nivel sale de `senamhi_idesep.py` |
| `senamhi_api.py` | Avisos meteorológicos del SENAMHI con su nivel desde su API: la de interoperabilidad (`interoperabilidad.senamhi.gob.pe/api`, con la clave opcional `SENAMHI_API_KEY`) o, sin clave, la copia del Perú del servicio de la aplicación (`servicios.senamhi.gob.pe/api/risks/weather-warnings`); la tabla de la página (`senamhi_avisos.py`) queda de respaldo |
| `senamhi_copia.py` | Lo que baja el recolector del Perú de la API de interoperabilidad del SENAMHI si su equipo tiene la clave (`tools/senamhi_clave.py`): avisos meteorológicos, de ríos con su hidrograma y de lluvia a corto plazo, última lluvia por estación y periodos del pronóstico climático. El sitio todavía no lee esa copia |
| `senamhi_idesep.py`, `zonas.py` | Nivel y zonas de cada aviso meteorológico del SENAMHI desde su GeoServer (IDESEP, capa `g_aviso:view_aviso`, que responde fuera del Perú): el nivel más alto de sus mapas diarios y, por día, el nivel de cada distrito (el más alto que cubre al menos el 5 % de su superficie, en una grilla de 0,02°). También las zonas de los boletines de corto plazo del COEN («Varios niveles») desde la capa del SENAMHI del mismo día. El número de un mensaje de Telegram que no lo cita sale del boletín del COEN del mismo aviso o de sus fechas y su fenómeno (`find_number`); un mapa que no responde descarta el aviso entero. El mapa, el boletín y Mi zona pintan cada departamento con el nivel más alto de sus distritos para los días ya empezados (hora de Lima) y rayan uno más alto que viene (`split_levels`; `zoneSplit` en `public/assets/js/lib/zones.js`) ([anexo A12](#a12), docs/niveles-de-aviso.md) |
| `avisos_mapas.py` | Los avisos del SENAMHI que ya tienen mapas en su GeoServer y que la lista copiada anoche no trae: pregunta en cada corrida por los números siguientes y los publica con su nivel, sus zonas y sus días hasta que la lista los traiga; si unos mapas no se leen, conserva lo que ya se había publicado |
| `disco.py` | Guardar un archivo entero o nada, y pasar los viejos a un disco externo comprobando cada copia antes de borrar. Lo usan los programas que corren solos en una computadora (radar y tormentas) |
| `avisos_cerrados.py` | Los días de un aviso que el SENAMHI canceló o reemplazó por los de otro (`pub` de cada mapa): los quita de sus zonas y de su vigencia, los reemplazados solo cuando ya se ve el aviso nuevo, y marca como cerrado el que no tiene ninguno |
| `plazos.py` | El nivel de un aviso en un departamento y en un momento: parte cada aviso en tramos (desde, hasta, nivel) por departamento. De ahí lee el Boletín el nivel de hoy, hasta cuándo sigue allí, los cuatro plazos y los cambios de las 72 horas siguientes (`moments`) |
| `pronosticos.py` | Los pronósticos de 24 horas del SENAMHI (lluvia y quebradas): qué avisos son de cada uno, contando los boletines del COEN que lo repiten, cuáles terminaron hace poco, y qué cambió en un departamento desde el último nivel que dijo el Boletín, mientras falta el siguiente (`Step`). Lo usan el Boletín, para no decir que el peligro bajó, y `sourcefeed.py`, para no sacarlos de la lista |
| `huella.py` | Huellas de contenido: la de un programa cambia con lo que hace y no con sus comentarios (el lector del ENFEN, el del COEN y la cuenta del SINADEF vuelven a leer cuando cambia), y la de un ZIP cambia con los archivos que trae y no con sus fechas (`tools/build_historico.py`) |
| `partes.py` | Archivos que crecen cada día (`news/items.jsonl`, `items.csv`, `eventos-noticias.csv`) publicados en partes de hasta 10 MiB con un índice (`news/partes.json`, sha256 por parte), bajo el límite de 25 MiB por archivo de Cloudflare Pages; la publicación anterior se reúne y comprueba parte por parte, y `functions/data/news/*.js` las une en la URL de siempre |
| `red_publica.py` | Lo que el recolector pide desde la red de una persona va solo a direcciones de internet: consulta cada nombre una vez, mira sus direcciones y abre la conexión con una de las que miró. Si el equipo sale por un proxy, el nombre lo resuelve el proxy: ahí solo se rechaza lo que ya se ve en la URL |
| `registry.py` | Registro único de fuentes (`registry/sources.json`): junta los catálogos del código con las mediciones de `registry/reachability.json` y da a cada URL su estado, sus canales (`actions`, `n8n`, `peru-server`) y lo que se sabe de su `robots.txt` (`allowed`, `disallowed` o `unknown`); ver «Canales por URL» |
| `catalogo.py` | La lista de todas las fuentes que se muestra en Metodología: junta las entradas del registro que lee el pipeline, las de la Memoria (`data/historico/fuentes.json`) y las fijas (cartografía, validación, estudios), con el estado de la corrida |
| `vigilancia.py` | La vigilancia de 14 días de fuentes que podrían reemplazar o respaldar a las de hoy: compara cada respuesta con la fuente de hoy y aplica los criterios de `data/vigilancia/fuentes.json`. No cambia nada del sitio; la corre `python/tools/vigila_fuentes.py` ([detalle](vigilancia-fuentes.md)) |
| `reports.py` | Informes en texto libre del ENFEN: el informe técnico de cada comunicado (ICEN temporal y probabilidades mensuales, con la página y la cita) y la perspectiva por región del comunicado. Si el lector fijo falla y está `ENSO_LLM_EXTRACT_URL`, pide al extractor de n8n una propuesta, que solo queda para revisión |
| `persistent.py` | Degradación persistente: lee `data/degraded.json` de la publicación anterior, cuenta desde cuándo y en cuántas corridas cada fuente o feed está degradado (solo por copia de un recolector aunque el registro lo asigna a Actions, solo por el Internet Archive, lectura arrastrada, caído, ilegible o inactivo) y, pasado el umbral de su cadencia (`enso/data/degradacion.json`), anota `degraded-persistent`; se cierra tras 24 h y dos corridas bien |
| `manual.py` | Documentos que hay que bajar a mano: arma `data/manual-needed.json` y la incidencia `manual-download-needed`; la copia subida en la consola de documentos (rama `data-manual`, canal `relay-manual`) vale `MAX_AGE_DAYS` (120 días) |
| `freshness.py` | Vigencia de cada dato que muestra el sitio (al día, atrasado, vencido o sin dato) según el calendario de su institución, agrupada por vista en el bloque `freshness` de `dashboard.json`; anota `late-<dato>` |
| `archive.py` | Copias archivadas que publica el propio sitio (el enlace «copia archivada»): `data/archive/` con la respuesta original de cada fuente oficial, cada feed bajado y una página por día de noticias; tope de 20 MiB por copia |
| `enlaces.py` | Las dos direcciones de cada aviso: la página que abre una persona (`url`) y, si lo que se leyó es un archivo de datos, esa respuesta (`dataUrl`) con la página de la institución (`urlOf`). La usan `news.py`, `sourcefeed.py`, `boletin.py` y `archive.py` |
| `feeds/godas.py` | D20 (profundidad de la isoterma de 20 °C) calculado con los GRIB mensuales de NCEP GODAS, pedidos por rango HTTP, en Niño 1+2 y Niño 3.4; el directorio y cada archivo, solo si su `robots.txt` lo permite |
| `feeds/imarpe_repo.py` | API REST del repositorio institucional del IMARPE (DSpace): ruta oficial y sin verificación humana para los comunicados y los informes técnicos del ENFEN, unos días después de publicados; sus búsquedas están en el registro con `n8n: false` |
| `feeds/gobpe_enfen.py` | Comunicados e informes técnicos del ENFEN que el SENAMHI publica en gob.pe: una búsqueda RSS y el PDF en `cdn.www.gob.pe`, sin verificación humana y al alcance de GitHub Actions; la ruta directa cuando la DHN pide verificación y el recolector del Perú no subió la copia |
| `feeds/imarpe_bsobp.py` | Boletín semanal del IMARPE (BS-OBP), por la misma API: anomalía subsuperficial frente a Paita y Chicama, con su cita (`imarpe-bsobp.json`) |
| `historico/` | El catálogo de la Memoria de desastres (desde 1970, con registros de archivo desde 1559): lectores de DesInventar, SINPAD, COEN, decretos y prensa, unión de los que cuentan el mismo evento, fase ENSO de cada mes e indicadores de recurrencia. No corre en la actualización diaria: lo arman `tools/build_historico.py` y la cosecha de `memoria-cosecha.yml` ([memoria-desastres](memoria-desastres.md)) |

El Tablero tiene sus propios módulos en `python/enso/tablero/`. No corren en la
actualización diaria, sino en cuatro flujos aparte: si uno falla, el sitio sigue
publicando (anexos A15 a A17). El cálculo de tormentas
(`python/enso/tormentas/`) no corre en GitHub, sino en una Mac del propietario y,
cuando se instale ahí, en Google Cloud (`nube/tormentas/`).

| Módulo | Función |
|---|---|
| `externo.py`, `ext_*.py` | El documento `tablero-externo/1`: lo que dicen hoy las instituciones, cada una con su lector (SENAMHI, dengue y boletines del CDC, SUNASS, MTC, MINEM, Contraloría, INEI, MIDAGRI, Defensoría, SINADEF) más lo que ya publica el sitio (`ext_sitio.py`). `ext_corte.py` guarda el corte de las 07:00 y `ext_envio.py` lo manda a `/api/tablero/ingesta/externo`. Lo corre `tablero.yml`; el boletín que no cabe en esa corrida (leptospirosis) lo lee `ext_lento.py` en `tablero-lento.yml` ([externo](tablero/externo.md)) |
| `prospectiva.py`, `pro_*.py`, `verificacion.py` | El documento `tablero-prospectiva/1`: probabilidad de lluvia del ECMWF por ciudad a 14 días, y crecidas (SONICS) y deslizamientos (SILVIA) del SENAMHI. Las corridas se archivan en la rama `data-ecmwf` para comparar después el pronóstico con lo que midió cada pluviómetro. Lo corre `tablero-prospectiva.yml` ([prospectiva](tablero/prospectiva.md)) |
| `dengue.py`, `den_*.py` | Lee la sala diaria de dengue del CDC, archiva los casos en la rama `data-dengue` y arma dos listas por distrito: dónde se esperan más casos en cuatro semanas y dónde puede empezar un brote, con sus aciertos anteriores. Lo corre `tablero-dengue.yml` ([dengue](tablero/dengue.md)) |
| `python/enso/tormentas/` | El documento `tablero-tormentas/1`: la probabilidad de lluvia fuerte en las próximas 6 horas, con el satélite GOES-19 y los modelos GFS e IFS, y la cuenta de lo que acertó. Lo corre `python/tools/tormentas_equipo.py` cada 15 minutos en una Mac (o `tormentas_nube.py`, en Google Cloud), y lo manda a `/api/tablero/ingesta/tormentas`; `tablero-tormentas.yml` solo lo prueba ([tormentas](tormentas.md)) |

Cada lector devuelve los datos junto con una **huella del formato**
(cabeceras, columnas y patrón de filas). Si la huella cambia respecto de
la publicación anterior, y la dio la misma URL, se registra `format-drift`
(una fuente con varias URL, como la API de WordPress del ENFEN y su listado
del portal, tiene una huella por formato); si el formato ya no se puede
leer se lanza `FormatChanged` y el dato no se publica.

### Canales por URL

`registry/sources.json` dice, para cada URL de cada fuente (la principal y sus
réplicas, campo `by_url`), qué recolector la pide: `actions`, `n8n` o
`peru-server`. Una URL va al servidor del Perú si y solo si no responde desde
ninguna red de EE. UU. que la midió (GitHub Actions en Azure, n8n en AWS) y
además responde desde el Perú, o falla allá por bloqueo (403, tiempo,
conexión, desafío anti-robots o DNS) y aún no se midió desde el Perú; los
canales de la fuente son la unión. En la red de Actions cuenta la medición
del sondeo semanal desde Actions (`github-actions`, `probe-sources.yml`) si
la hay: la corrida diaria no cambia el registro. Una medición de más de
45 días (`STALE_DAYS`) no cuenta si su red tiene otra más reciente (los días
se cuentan desde la medición más reciente, no desde el reloj). Una fuente
con `n8n: false` (las búsquedas del repositorio del IMARPE, cuyo certificado
n8n no verifica) no va por n8n. Cada URL lleva además lo que se sabe de su
`robots.txt` (`robots`): `allowed`, `disallowed` o `unknown` (nadie pudo
leerlo; n8n lo lee antes de pedirla, el del destino si la URL trae `hop`). El pipeline lee el registro en cada corrida:

- una URL que el registro no da a Actions, o cuyo `robots.txt` está
  `unknown`, se lee de la copia del Perú o de n8n; solo si no hay copia se
  pide directo (una sola vez si no es de Actions);
- antes de pedir directo una URL que el sondeo no cubrió (fuera del
  registro, de otro canal o `unknown`), la corrida lee su `robots.txt`: si
  no la permite no se pide, y si no responde solo se pide si el registro la
  da por `allowed`;
- una URL cuyo `robots.txt` lo prohíbe no se pide (sin canales), salvo los
  feeds de noticias marcados `reader` (cualquier feed de noticias que su
  `robots.txt` prohíba; cuáles son sale de la medición y está en
  `registry/sources.json`): se leen como un lector de feeds, solo desde las corridas de
  `observatory.yml` en `main` y como mucho una vez cada 20 horas desde el
  último pedido, haya respondido o no, sin reintento; entre dos pedidos
  queda el estado del último, y las notas de la última lectura buena se
  guardan con él en la caché de Actions por si esa corrida no llega a
  publicar;
- si hay varias copias de una URL (Perú, n8n o la consola de documentos),
  gana la más reciente, también para las noticias y las alertas.

El recolector del Perú baja las fuentes `peru-server` y n8n las `n8n` (salvo
las de `n8n: false`; de las `unknown` lee antes el `robots.txt`), así que los tres canales leen la misma
lista. `probe-sources.yml` mide cada semana desde Actions, suma lo que
bajaron el Perú y n8n, y regenera en el mismo commit el registro y los
flujos de n8n (`n8n/dist`); en main, también la corrida programada, lo sube
a main. Si no termina bien en main en 8 días, el vigilante la relanza.

### Orden de respaldo por fuente

1. URL oficial (si el sondeo no leyó su `robots.txt`, la corrida lo lee
   antes de pedirla; ver «Canales por URL») y, si no responde, la copia de
   esa misma URL que bajaron el recolector del Perú o n8n, o que se subió en
   la consola de documentos (gana la más reciente). Una URL que según el
   registro no da a Actions se lee de esas copias y, solo si no hay, se pide
   directo una vez.
2. Lo mismo con cada espejo oficial, en orden (por ejemplo, la réplica del
   ENFEN en la DHN, cuyos PDF piden verificación humana a los servidores: se
   anota y nunca se evade).
3. Para los comunicados y los informes técnicos del ENFEN, el repositorio
   institucional del IMARPE (`feeds/imarpe_repo.py`): oficial, sin
   verificación humana, con unos días de atraso. Sus búsquedas de listado
   están en el registro como cualquier URL (nunca por n8n: `n8n: false`) y
   lo demás (la búsqueda de un número, el PDF) se pide directo, después de
   leer su `robots.txt`.
4. Copia más reciente del Internet Archive.
5. Copia nueva pedida al Internet Archive (Save Page Now): solo para el
   listado y el PDF de los comunicados del ENFEN (no para los números que
   se sondean antes de que aparezcan), en las corridas de Actions con
   `ENSO_ARCHIVE_SAVE=1` (todas salvo una manual con `archive_save`
   desmarcado), cuando la copia existente tiene más de un día y solo si el
   `robots.txt` de la URL lo permite (leído en la corrida; si no responde,
   vale lo que leyó el sondeo).
6. Último dato válido de la publicación anterior, marcado `carried: true`.

La copia de la consola de documentos es el PDF que un administrador bajó en
su navegador y subió porque ninguna de esas rutas lo trajo (está en
`data/manual-needed.json`). Queda en la rama `data-manual` (canal
`relay-manual`), vale `MAX_AGE_DAYS` (120 días, `manual.py`) y se valida
como cualquier otra copia: si no es el documento esperado no se publica y
sigue pendiente con el motivo. Un informe técnico sin URL conocida se busca
en esa rama por `manual://enfen-informe/<id>`.

Cuando todo falla para una fuente crítica, la corrida termina en
`critical` y no se despliega.

## Contrato de la publicación (`public/data/`)

Todos los JSON llevan el mismo `publicationId` (`AAAAMMDDTHHMMZ-hash8`).
El navegador compara el de cada archivo con el de `dashboard.json` y,
si no coinciden, muestra un aviso en lugar de mezclar datos.

| Archivo | Contenido |
|---|---|
| `dashboard.json` | Estado oficial (ENFEN, NOAA), último valor de cada serie con su categoría y antigüedad, señal GRD, eventos ICEN y salud de la corrida. El bloque `freshness` dice, por vista, la vigencia de cada dato (al día, atrasado, vencido o sin dato) según el calendario de su institución (`freshness.py`) |
| `manual-needed.json` | Documentos que ninguna ruta automática pudo bajar (se escribe siempre, vacío si no falta nada): cada uno con las URL para abrirlo en un navegador, las URL con que el pipeline lo busca, el motivo, desde cuándo falta y, si una copia subida no sirvió, por qué; también lo que se leyó de una copia subida. Lo lee la consola de documentos |
| `imarpe-bsobp.json` | Los últimos boletines semanales del IMARPE (BS-OBP, hasta 53): la anomalía subsuperficial que el resumen atribuye a Paita y Chicama, tal como la escribe el IMARPE, con su cita y la plataforma que la midió (no es el D20 ni se le aplican sus umbrales) |
| `series.json` | Series mensuales completas |
| `weekly.json` | Anomalías semanales por región Niño (últimas semanas) |
| `sources.json`, `sources/*.json` | Por fuente: URL usada, canal (`direct`, `mirror` si es otra dirección oficial, `relay-peru`, `relay-n8n`, `relay-manual`, `archive`, `archive-fresh` o `previous-publication`), fecha de descarga, SHA-256, huella del formato y datos leídos |
| `catalogo-fuentes.json`, `csv/catalogo-fuentes.csv` | Todas las fuentes del sitio por grupo (índices, documentos, avisos, escenarios, noticias, Memoria, cartografía, cálculo y estudios): para qué se usa cada una, en qué pestañas se ve, sus condiciones y el estado que midió la corrida. La arma `catalogo.py`; se ve en Metodología |
| `run-report.json` | Todas las incidencias de la corrida con severidad, etapa, código y huella |
| `health.json` | Resumen de la corrida (ningún vigilante lo lee hoy: el de GitHub lee `dashboard.json` y el de n8n `manifest.json`) |
| `manifest.json` | Lista de archivos, versión del pipeline, commit (`gitSha`), series y `contentHash` |
| `feed.json` | Alertas de peligros (últimos 7 días, con el estado de cada fuente de alertas) y novedades de las fuentes oficiales agrupadas por tipo: título, fecha, valor, categoría, cambio, enlace en vivo, copia archivada y respuesta original. El enlace (`url`) es una página para personas; si lo que se leyó es un archivo de datos, va aparte en `dataUrl`. Cada aviso lleva el nivel que dio su institución con su base (`severity`), o la razón de no tenerlo (`levelStatus`), su vigencia (`valid`) y, en `detail`, lo que dice con más precisión: zonas por distrito y día (`zones`), distritos con quebradas, estaciones, epicentros, volcanes, focos y centros poblados. El grupo de alertas dice de dónde salieron los niveles (`levelsFrom`) y las zonas (`zonesFrom`) ([anexo A12](#a12)) |
| `boletin.json`, `boletin-correo.html`, `boletin.png`, `boletin-compartir.html`, `boletin.xml`, `csv/boletin-*.csv` | Boletín de eventos El Niño (esquema `enso-boletin/1`): nivel de hoy de cada departamento por peligros de El Niño, los diez más críticos, ENFEN, edición, cambios con su regla y las últimas 14 ediciones; su correo, la imagen para compartir con su página Open Graph, el canal Atom y dos CSV ([boletin](boletin.md), [anexo A13](#a13)) |
| `escenario-distritos.json` | El escenario de riesgo por lluvias del CENEPRED vigente, por distrito («Mi zona» y el boletín) |
| `degraded.json` | Desde cuándo y en cuántas corridas cada fuente o feed está degradado; lo lee la corrida siguiente para escalar lo que persiste (`persistent.py`) |
| `news/feeds.json` | Estado de cada feed de noticias en esta corrida: responde, entradas, relevantes, fecha de la más reciente, activo |
| `news/clusters.json` | Notas de los últimos 14 días agrupadas por similitud del titular: titular más temprano, medios, resumen y enlaces (la primera nota y las siete más nuevas). También `declaraciones`, lo dicho por autoridades en tres días |
| `news/items.jsonl` | Histórico de noticias de solo anexar: cada corrida agrega las notas nuevas al final y no reescribe las anteriores, salvo una retirada a pedido de la persona que nombra. Se publica en partes de hasta 10 MiB con su índice `news/partes.json` (sha256 por parte) y `functions/data/news/` las une en la URL de siempre |
| `news/documentos.json` | Lo leído en el PDF de cada publicación del COEN de los últimos 21 días (lugares, vigencia, umbral de la estación o `no-coincide`), para no volver a pedirlo ([mapa-alertas](mapa-alertas.md#del-aviso-al-documento-pythonensodocumentospy)) |
| `news/items.csv` | El mismo histórico en CSV, protegido contra fórmulas |
| `news/eventos-noticias.csv` | Las notas con un peligro de clima y un lugar, en el esquema del equipo de prevención: una fila por nota y UBIGEO, con las 13 columnas del tablero (Date … Longitud), los metadatos del catálogo histórico y los de la nota (`NoticiaId`, `Medio`, `Relevancia`…). La fecha es la de la nota (`FechaTipo = publicacion`); sin duración, dirección ni punto fino, porque una nota no los da. Lo arma `python/enso/news_equipo.py` |
| `geo/items.json`, `geo/ubigeo.json` | Notas recientes con su lugar (hasta 120 días y 4000 notas) y el nomenclátor de departamentos, provincias y distritos, para la consola de lugares |
| `geo/official.json` | Los identificadores de los avisos oficiales de los últimos 120 días, que la API de la consola lee para no aceptar cambios de una cuenta revisora ([georreferenciacion](georreferenciacion.md)) |
| `geo/overrides.json`, `geo/quality.json` | Correcciones de lugar aplicadas (sin nombres de revisores) y cuántas notas tienen lugar, con qué método y confianza ([georreferenciacion](georreferenciacion.md)) |
| `archive/sources/<fuente>/<sha12>.<ext>` | La respuesta original de cada fuente oficial y los PDF de los comunicados, byte por byte. Excepción: cpc-godas-d20 archiva el D20 calculado por mes (JSON); las URL de los GRIB leídos quedan en `grib` y en attempts |
| `archive/feeds/<feed>.txt` | Cada feed de noticias tal como se bajó en esta corrida (como texto, para que sus scripts no corran en el sitio) |
| `archive/news/<día>.html` | Por día (60 días), lo que dijo el feed de cada noticia vista por primera vez ese día: el enlace «copia archivada» |
| `archive/index.json` | Los archivos copiados con su URL de origen, fecha, canal y SHA-256 |
| `csv/*.csv` | Descargas con cabecera `periodo,valor,unidad,serie,fuente,publicacion`; los textos que empiezan con `=`, `@`, `+` o `-` no numéricos se neutralizan contra inyección de fórmulas |

Cada último valor publicado incluye `period`, `value`, `ageDays`,
`stale` y `carried`. Un valor vencido se muestra como «Dato actual no
disponible», nunca como vigente.

Fuera de `data/`, la corrida copia al sitio las dos listas de dengue del Tablero
desde la rama `data-dengue`: `tablero/dengue/lista.json` y
`tablero/dengue/resumen.json`, las dos o ninguna. No llevan `publicationId`. Los
documentos del Tablero (`tablero-externo/1`, `tablero-prospectiva/1`,
`tablero-interno/1`) no se publican como archivos: los da su API a quien tiene
cuenta. `tablero-tormentas/1` también sale de la API, pero sin cuenta. La forma
de todos está en [`docs/tablero/contrato/`](tablero/contrato/).

## Sitio (`public/`)

- HTML, CSS y módulos ES sin dependencias ni paso de compilación.
- Política de seguridad de contenido estricta (`script-src 'self'`), sin
  scripts en línea; las respuestas del asistente escapan todo el texto.
- Rutas por hash, 13 vistas: Resumen, Boletín, El Niño Costero, Pacífico,
  Océano y atmósfera, Mapa, Historia, Memoria de desastres, Mi zona,
  Noticias, Datos, Metodología y Asistente (más `#variantes`, fuera del menú).
  Cada vista reescribe la dirección solo mientras sigue siendo la que vio o
  escribió (`routeOwner` en `assets/js/lib/dom.js`, el equivalente hecho a
  mano de `NavigateEvent.signal`; [RCA](rca-carrera-direccion-memoria.md)) y
  un puntero quieto no abre tooltips de mapa (`pointerMoved`, por WebKit).
- Metodología lista todas las fuentes que usa el sitio, con buscador y filtro
  por pestaña (`assets/js/fuentes.js`, desde `data/catalogo-fuentes.json`).
- Consola de lugares (`public/admin/`): los revisores corrigen el lugar de
  una nota; el de un aviso oficial (`data/geo/official.json`) solo lo cambia
  una cuenta de administración. En Cloudflare Pages la atiende una función
  (`functions/api/geo/`) con una base D1; en GitHub Pages no hay API y
  solo se mantienen las correcciones ya publicadas
  ([georreferenciacion](georreferenciacion.md)).
- Consola de documentos (`public/admin/documentos.html`): un administrador
  sube el PDF de un documento que ninguna ruta automática trae (los de
  `data/manual-needed.json`), con la sesión de la consola de lugares. La
  función `functions/api/docs/` lo guarda en la rama `data-manual` con el
  secreto `DOCS_GITHUB_TOKEN` y manda `repository_dispatch` `enso-refresh`,
  así que la actualización empieza enseguida. Solo funciona en Cloudflare
  Pages.
- Tablero (`public/tablero/`, con sus módulos en `assets/js/tablero/`): otra
  página, con su propio ingreso. Sin sesión solo muestra dos subpestañas de
  datos públicos, [Tormentas](tormentas.md) y [Dengue por
  distrito](tablero/dengue.md#la-página). Cada área carga lo suyo en
  `public/admin/tablero.html`. Solo funciona en Cloudflare Pages, y la
  cabecera del sitio lo enlaza solo ahí (`assets/js/sitio.js`). Sus
  pantallas y su consola están en el anexo A16, en
  [pantallas](tablero/pantallas.md) y en [interno](tablero/interno.md).
- Mapa de alertas (Noticias, `assets/js/alertmap.js`): pinta cada
  departamento con el nivel que dio la institución para hoy (`severity.py` y
  las zonas por distrito del pipeline; un aviso sin nivel queda «sin nivel»
  con su razón) y raya encima un nivel más alto que viene; el navegador solo
  calcula si cada aviso está vigente, es próximo o venció, comparando su
  vigencia (`valid`) con la hora, y qué días de sus zonas ya empezaron en
  Lima (`assets/js/lib/zones.js`, la misma regla que `zonas.py`; la usan
  también el Boletín y Mi zona). El resumen nombra solo donde el aviso llega
  a su nivel más alto ([anexo A12](#a12)). Tiene cuatro versiones (A a D,
  `assets/js/ab.js`).
- Analítica anónima (solo en Cloudflare): al ocultarse la página se manda un
  aviso por experimento a `/api/ab/e` (mapa, vistas de Noticias y de la
  Memoria, forma del boletín y versión del sitio) y un resumen de la visita a
  `/api/uso/e` (`functions/_lib/ab.js` y `uso.js`: contadores por día en D1,
  sin IP ni cookies; nada con «No rastrear» o Global Privacy Control).
  `/api/ab/defaults` da la versión ganadora, si la hay
  ([mapa-alertas](mapa-alertas.md#analítica-anónima-y-decisión),
  [analitica-uso](analitica-uso.md)); la vista `#variantes` muestra los
  resultados.
- Boletín (`assets/js/boletin.js`): presenta `data/boletin.json` en tres
  formas y ofrece la suscripción por correo, salvo que `/api/boletin/estado`
  diga que está apagada ([boletin](boletin.md)).
- Mi zona (`assets/js/zona.js`): los avisos, el escenario del CENEPRED y la
  memoria de un lugar; un aviso difundido por el SENAMHI y por el INDECI sale
  una vez ([mi-zona](mi-zona.md)).
- Español del Perú, coma decimal, tema claro y oscuro, navegación por
  teclado, enlace para saltar al contenido, tablas alternativas a cada
  gráfico y al mapa.
- `assets/js/assistant.js` responde con reglas deterministas a partir de
  la publicación y cita la evidencia de cada respuesta; no usa un modelo
  de lenguaje ni inventa valores. Funciona en el navegador y no envía a
  ninguna parte lo que escribe la persona. En orden:
  1. `lib/texto.js` lleva cada palabra a cómo suena («huayco», «waico» y
     «HUAICO» son la misma) y perdona una letra mal en las palabras de auxilio.
  2. `lib/urgencias.js` mira antes que nada si la persona está en peligro.
     A quien escribe que quiere morir o hacerse daño le da la Línea 113 del
     Ministerio de Salud (opción 5), el 106 y el 105, sin cifras. A una
     emergencia, el 115, 116, 105 y 106. No usa ningún archivo: responde
     también sin conexión. Ante la duda, da los teléfonos.
  3. `lib/lugar-dicho.js` halla el lugar que nombra la frase; el nombre más
     largo gana («San Martín de Porres» no es San Martín). Si hay varios con
     ese nombre, pregunta cuál.
  4. Las reglas de `assistant.js`, en orden, con las respuestas de
     `lib/respuestas.js` (lo del ENFEN, la NOAA y los índices) y
     `lib/respuestas-avisos.js` (los avisos, con las mismas cuentas que la
     portada y Mi zona).
  5. Si ninguna sirve, dice que no sabe y da los teléfonos.
- Si los avisos no llegan en 6 segundos, dice que no se pudieron leer y
  corrige la respuesta cuando llegan. Nunca dice que no hay avisos.
- La caja de la pregunta queda siempre a la vista, bajo la cabecera, y la
  respuesta nueva sale arriba de las otras.
- Las frases con que se prueba están en `python/tests/js/asistente-frases.json`.
  Para agregar una regla, primero se anota ahí la frase que falló.
- `assets/js/geo.js` contiene la costa de Natural Earth ya proyectada; se
  regenera con `scripts/geo/gen.mjs`.

## Noticias

- **Relevancia:** en medios generales se exige un término del ENSO
  («El Niño», «La Niña», «Niño costero», ENFEN, ICEN, temperatura del
  mar…). En feeds de emergencias o clima (GDACS, ONU, búsquedas de Google
  Noticias) basta un peligro asociado (lluvias intensas, huaicos,
  inundaciones, sequía…) si la nota es del Perú; en un medio general,
  también si el peligro está en el titular.
- **Agrupación:** dos titulares se agrupan si comparten al menos tres
  palabras significativas y el 60 % de las del más corto, dentro de la
  misma región (Perú o mundo). El titular del grupo es el de la nota más
  temprana; el resumen es la primera oración del resumen más largo.
- **Histórico:** `news/items.jsonl` se lee de la publicación anterior y
  se le agregan las notas nuevas (por `id` = hash de enlace y titular).
  Cada corrida archivada guarda en la rama `data-archive` la unión de todo
  lo publicado, comprimida (`sources/news/items.jsonl.gz`: el job
  `archive` le agrega con `python/tools/merge_history.py` las notas de la
  corrida que no tenga y nunca le quita ninguna), y las notas nuevas de
  cada día (`sources/news/<día>.jsonl`, que se suman). La corrida baja
  siempre esa copia y le agrega al histórico publicado, al final, las notas
  que no tenga (p. ej. las de una corrida que no llegó a desplegar:
  `news-history-restored`). Si el histórico publicado no responde tras tres
  intentos, lo rehace con la copia (`news-history-missing`, advertencia).
  Un sitio que no responde (5xx, sin respuesta) no es lo mismo que uno que
  no tiene el archivo (404): solo con 404 en el sitio y en `data-archive`
  se trata como primera publicación. Si no hay histórico ni copia que
  leer, publica solo las notas de hoy y marca el histórico como
  `restarted` en `news/feeds.json` (`news-history-missing`, error, que se
  repite mientras siga así); la corrida siguiente que lea la copia lo
  completa. Una corrida sin noticias (su lectura falló) sirve las de la
  publicación anterior, con `carriedFrom` en `news/feeds.json`, y sus
  alertas son las últimas conocidas, con los lugares corregidos en la
  consola; el sitio avisa que ninguna fuente de alertas se leyó. GitHub no
  acepta archivos de más de 100 MB y Cloudflare Pages no sirve archivos de
  más de 25 MiB: el pipeline avisa (`news-history-large`) cuando
  `items.jsonl` pasa de 20 MiB, y la copia comprimida deja de crecer (con
  aviso) si pasaría de 90 MiB.
- **Derechos:** solo se guarda lo que el medio publica en su feed
  (titular, resumen, fecha y enlace). El sitio enlaza siempre a la nota
  original.

## Pruebas (`python/tests/`)

En cada PR, `ci.yml` corre a la vez `lint`, `non-browser` (todo lo que no usa
navegador, también las pruebas de JavaScript con `node --test`) y `browser`
(recorridos y accesibilidad en Chromium, WebKit y Firefox, en la imagen oficial de
Playwright), repartido en tres equipos: cada prueba corre en uno solo
(`tests/partes.py`). El check `test` exige todos. Dentro de cada equipo las pruebas
se reparten entre los procesadores (`pytest -n auto`). Antes de publicar,
`observatory.yml` corre las marcadas `nucleo`; la suite completa corre sobre lo ya
publicado en `pruebas-del-sitio.yml`, que llama `despues-de-publicar.yml`, en cuatro
equipos, sin las marcadas `proceso` (documentos de trabajo como `AGENT.md`) y con el navegador solo en Chromium.

- `test_feeds_backtest.py`: cada lector contra respuestas reales actuales
  y contra versiones históricas del Internet Archive (2009–2026), para
  detectar a tiempo los cambios de formato de las instituciones.
- `test_signals_and_pipeline.py`: bordes de las categorías, coincidencia
  entre los YAML de umbrales y el código, eventos ICEN frente al registro
  oficial, SOI Troup frente a los valores archivados de BoM, publicación
  completa sin red, respaldo cuando falla una fuente y detección de
  cambios de formato.
- `test_hazards.py`: cada lector de alertas sobre respuestas reales del
  21 de octubre de 2026 y sobre formatos anteriores o mal formados.
- `test_idesep.py`: niveles y zonas de los avisos del SENAMHI desde su
  GeoServer, con los mapas reales del 18 de diciembre de 2026 frente a la
  lista de provincias que publica el propio SENAMHI; el respaldo de las
  capas en GEOSINPAD y la vigilancia del mapa gris.
- `test_niveles_de_aviso.py`, `test_textnorm.py`, `test_zona.py`: el nivel de
  cada fuente por su forma y no por su grafía, las razones de «sin nivel» y
  la regla del color de hoy con rayas de lo que viene, cruzando la medianoche
  de Lima al segundo.
- `test_texto_cortado.py`: ningún texto oficial termina a media palabra ni calla
  que sigue en la fuente, sobre las respuestas guardadas de la DHN, el COEN, el
  ENFEN, gob.pe y Telegram; y un aviso ya publicado no sale como nuevo por eso.
- `test_boletin.py` (y `tests/js/boletin-subs.test.mjs`,
  `n8n/test/boletin.test.mjs`): el boletín con la publicación real del 10 de
  noviembre de 2026, sus reglas de aviso, el correo a cinco anchos en claro y
  oscuro, y la suscripción (doble confirmación, tope atómico, firmas).
- `test_drift.py`, `test_drift_sim.py`, `test_estres_lectura.py`,
  `test_drift_audit.py`, `test_valores_record.py`: la guardia de regresión, el
  simulador de deriva (cada par fuente × mutación termina LOUD o BENIGN), la
  prueba de estrés de los lectores, la auditoría semanal y los valores récord
  ([anexo A14](#a14)).
- `test_complexity.py`: el techo de complejidad ciclomática (v(G) ≤ 10) y su
  línea base, contra radon como oráculo independiente
  ([complejidad](complejidad.md)).
- `test_geopoly.py`: la ubicación por departamento frente a la que asigna
  el INPE de Brasil a los mismos focos de calor.
- `test_browser.py`: recorridos en Chromium a 320, 390, 820 y 1366 px
  (errores, desbordes, paridad de valores, teclado, tema, tutorial, mapa,
  descargas, publicación mezclada y caída de datos).
- `test_accesibilidad_axe.py`: axe-core (WCAG 2.2 A y AA) en las 13 vistas,
  en claro y oscuro, a 390 y 1280 px y con cada versión de las vistas que
  sortea el sitio (98 casos, ninguna violación admitida); y el CLS de cuatro
  vistas en un celular lento emulado (≤ 0,1, el umbral «bueno» de web.dev).
  Más 28 casos de las tres formas del boletín y las cuatro versiones del mapa
  de avisos con un día de alerta (la fixture del 10 de noviembre corrida a hoy),
  porque la publicación de prueba está toda en verde y no pinta cuadros rojos,
  «próx.» ni la línea de tiempo.
- `test_nivel_del_lugar.py`, `test_avisos_mapas.py`: el nivel es el del lugar y
  el del momento en todas las partes del boletín y del mapa, y los avisos que
  ya están en los mapas del SENAMHI y todavía no en su lista.
- `test_catalogo.py`: falla si el código pide datos a un servidor que no está
  en la lista de fuentes de Metodología.
- `test_tablero_*.py`, `test_deriva_tablero.py` y `test_datos_internos.py` (con
  `tests/js/tablero*.test.mjs`): los lectores del Tablero contra respuestas
  archivadas, su API y sus permisos, sus pantallas, la lista de dengue, la
  prospectiva, y que ningún dato interno de una organización entre al
  repositorio.
- `test_tormentas_*.py` (con `tests/js/tablero_tormentas.test.mjs` y
  `tormentas-pagina.test.mjs`) y `test_radar_*.py`: el cálculo de
  tormentas, su comprobación, el programa de la Mac y el de Google Cloud, qué
  pasa si se apagan a la mitad, la página, y el programa que guarda las
  imágenes de radar. Las que calculan piden bibliotecas que el sitio no instala: `ci.yml` y
  `observatory.yml` las saltan, y corren solo en `tablero-tormentas.yml`, en
  los PR que tocan el cálculo.
- `test_watchdog.py`, `test_ci_gate.py`, `test_revision_ia.py`,
  `test_review_roles.py`, `test_higiene_repo.py`: el vigilante, cuándo corren
  las pruebas y qué exigen, las reglas de seguridad de la revisión automática,
  los roles de revisión y que no queden restos de una fusión.
- `test_docs_counts.py`, `test_docs_codes.py`, `test_infraestructura.py`: los
  números, los códigos y los horarios que dicen estos documentos salen del
  código.
