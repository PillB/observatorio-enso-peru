# Mi zona

Una página (`#/zona?area=<UBIGEO>`) que junta, para un departamento (2 dígitos), una provincia (4) o un distrito (6),
lo que la plataforma ya sabe de ese lugar. No calcula nada propio.

| Bloque | De dónde sale |
|---|---|
| Registros, años con daños, «uno cada X años», probabilidad en 5 años, razón con El Niño costero, último registro | `historico-model.js` (`summarize`), el mismo cálculo que los CSV `indicadores-*.csv`, sobre los registros del lugar y las temporadas homogéneas de DesInventar |
| Evento ENSO en curso e ICEN | `resumen.json` (`eventoEnCurso`, `icenUltimo`) |
| Avisos oficiales que tocan el lugar | `feed.json`, grupo `alertas`, con la vigencia de `phaseOf` del mapa de alertas (vigentes y próximos; los vencidos y cancelados no se muestran; primero el de nivel más alto en el lugar, y si son más de ocho solo se cortan los de naranja para abajo y las detecciones: nunca uno rojo, uno con el nivel sin leer ni uno de un tipo sin niveles): un aviso toca el lugar si uno de sus códigos es el lugar, lo contiene o está dentro de él (un aviso de departamento toca todos sus distritos); con el nivel que dio la institución. Un aviso del SENAMHI por zonas (`detail.zones`, del GeoServer del SENAMHI) toca solo los distritos de sus zonas que siguen vigentes, no las regiones que nombra su texto, y dice el nivel **en este lugar** (`levelHere`): el más alto de sus distritos hoy («Naranja aquí»), con «luego Rojo» si un día siguiente del aviso sube, o «Rojo próximo aquí» si hoy no llega (la misma regla y el mismo `zoneSplit` que el mapa de alertas, [mapa-alertas](mapa-alertas.md#zonas-por-distrito-un-aviso-varios-niveles)). Un aviso del SENAMHI que el INDECI difunde con el mismo número («aviso N° 526-2026») se muestra una vez, la publicación del SENAMHI, con «también INDECI» (`avisoKey`, `mergeCopies`) |
| Riesgo esperado por lluvias (todo el país) | `data/escenario-distritos.json`, que la actualización diaria lee del SIGRID (`enso.cenepred_escenario`), o, si falta o no se puede leer, la copia incluida en el sitio (`assets/capas/escenario-distritos.json`): el escenario de riesgo por lluvias del CENEPRED para cada distrito, por movimientos en masa (huaycos y deslizamientos) y por inundaciones, con el periodo de vigencia y el mes en que se elaboró en el título y en la fuente. Un distrito muestra **los dos peligros lado a lado, nunca en pestañas**, con el nivel más alto arriba y el peligro que lo tiene nombrado (`districtScenario`); un departamento o una provincia, cuántos distritos hay en cada nivel por cada peligro (`scenarioSummary`). Las cifras son las del CENEPRED para las áreas de mayor susceptibilidad del distrito, y la página lo dice junto a ellas (por eso un nivel alto puede venir con cero viviendas). No se combina ni se corrige nada: no hay un nivel propio |
| Detalle por manzana ante El Niño 2026-2027 (zonas de Piura, Tumbes y Lambayeque) | `assets/capas/manzanas-riesgo.json`, la capa de manzanas del CENEPRED que ya usa la vista «Daños y pobreza» de la Memoria: manzanas, personas y viviendas (censo 2017) por nivel y los centros poblados con más personas en riesgo alto o muy alto (`expectedRisk`). Solo aparece donde hay manzanas evaluadas |
| Meses críticos | Registros del lugar con mes conocido, por peligro y mes; cada fila se colorea respecto de su propio máximo |
| Descarga | CSV con los registros del lugar en el esquema del tablero del equipo de prevención: las 13 columnas del equipo y 30 de la Memoria, con los mismos valores que `eventos.zip`. Es el mismo archivo que da la tabla de la Memoria con ese lugar elegido (`downloadTeamCsv` en `historico.js`, `historico-tabla.js`; ver [memoria-desastres](memoria-desastres.md#tabla-de-registros-y-descargas)) |

## Elegir el lugar

- **Buscador**: el nombre, con una etiqueta única por lugar. No hace falta elegirlo de la lista: lo escrito y Enter
  (o salir del campo) busca el lugar sin importar tildes ni mayúsculas (`matchPlace`). Un nombre que es a la vez
  departamento, provincia y distrito («piura», «Cusco») abre el más grande, porque los otros quedan a un paso en las
  listas; un nombre de lugares distintos (Castilla en Arequipa y en Piura, los varios «Santa Rosa») muestra las
  opciones como enlaces; sin nombre exacto, desde 3 letras, los que empiezan así (hasta 8; uno solo se abre).
- **Por pasos**: tres listas (departamento, provincia, distrito) que siguen al lugar elegido venga de donde venga
  (`childrenOf`); «Todo el departamento» y «Toda la provincia» vuelven un nivel.
- **Usar mi ubicación**: pide la posición al navegador y ofrece los tres distritos cuyo punto central queda más cerca
  (`nearestDistricts`, con los puntos de `peru-map.json`), para que la persona elija el suyo. Se compara con el punto
  central y no con el límite del distrito (el sitio no publica los polígonos distritales), por eso nunca elige sola.
  La posición no se envía a ningún servidor ni se guarda. A más de 150 km del distrito más cercano dice que la
  posición no parece estar en el Perú. El botón solo aparece si el navegador ofrece la ubicación.

- **Su último lugar**: el último lugar abierto se guarda solo en este navegador (`localStorage` `enso-mi-zona`,
  nunca se manda). Al volver a «Mi zona» sin lugar en el enlace aparece «Volver a <lugar>» (un clic, en vez de
  elegir otra vez departamento, provincia y distrito) y «Olvidarlo». No se abre solo: «Elija…» y un enlace sin lugar
  traen aquí a propósito. El lugar de ejemplo del tutorial (Comas) no reemplaza al de la persona: su enlace lleva
  `ejemplo=1`, y la página dice que es un ejemplo y no lo guarda, tampoco al volver con «Atrás» o al recargar con el
  tutorial ya cerrado. El lugar que la persona elige mientras el tutorial está abierto sí se guarda.
- **En el Resumen**, después de los estados oficiales, «Su lugar: …» dice cuántos avisos oficiales vigentes y
  próximos tocan ese último lugar hoy y el nivel más alto, con las mismas reglas que el bloque «Hoy» de esta página
  (`placeSummary` usa `touches` y `currentAlerts`: las dos cuentas no pueden diferir). Cero avisos dice que eso no
  quiere decir que no haya peligro; un `feed.json` que no se pudo leer lo dice en vez de mostrar cero. Sin lugar, una
  línea lleva a Mi zona; si el navegador no deja guardar, esa línea lo dice en vez de prometer que el lugar aparecerá
  ahí. El nombre se guarda junto al código (`enso-mi-zona-nombre`) porque el Resumen no carga el
  catálogo de lugares; uno guardado antes de eso se muestra sin nombre hasta que se vuelve a abrir.

## Preguntas frecuentes

Al pie, siete preguntas (`FAQ` en `zona.js`) que la página debe responder sin que nadie la explique: que no es una
alerta, de cuándo es cada dato, por qué hay dos niveles de riesgo, qué cuenta como persona o vivienda en
el riesgo esperado, que un nivel bajo no quiere decir seguro, qué pasa con la ubicación y a quién seguir en una emergencia. La
página no da recomendaciones propias: enlaza al INDECI y al CENEPRED.

Los datos se piden con los mismos archivos que Memoria de desastres (`eventos.json`, `resumen.json`), así que la
primera visita a una de las dos pestañas abre la otra sin descargar de nuevo.

## Límites

- Es historia, no pronóstico: dice con qué frecuencia pasó, no cuándo volverá a pasar. La página lo dice al pie.
- La frecuencia usa solo DesInventar (1970-71 a 2014-15), como en la memoria; un lugar con pocos años con registros muestra
  un aviso porque sus intervalos son muy anchos.
- Los avisos de nivel departamento aparecen en todos sus distritos; la página dice que incluye los de la provincia y el
  departamento.
- Los registros sin mes no entran en el cuadro de meses.
- El riesgo esperado es el escenario del CENEPRED **vigente hoy** (el periodo y el mes de elaboración van en la página).
  La actualización diaria lee la lista pública de escenarios del SIGRID y baja el ZIP del vigente: dos pedidos, sin
  inicio de sesión, con el Crawl-delay de 5 s del SIGRID. Entre varios vigentes (el CENEPRED abre cada mes uno de tres
  meses y, aparte, actualiza el del verano) gana el elaborado más recientemente; si ninguno está vigente, el próximo en
  empezar. Si el SIGRID no responde, usa la copia de n8n o del recolector del Perú, que bajan la lista y el ZIP de los
  tres escenarios de número más alto (regla `follow` del registro); si nada llega, conserva el publicado y la página
  dice desde cuándo; si tampoco hay uno publicado, la copia incluida en el sitio. Si el CENEPRED cambia las columnas,
  los niveles o los ubigeos, o llega una página en lugar del ZIP, la lectura se detiene en vez de adivinar. Cada caso
  deja una incidencia `escenario-*` ([operaciones](operaciones.md)), que se vuelve issue y se cierra sola.
- La fuente del bloque dice cuándo se bajó la tabla, enlaza la copia del ZIP en el archivo del sitio y avisa si el
  CENEPRED ya publicó el siguiente escenario. El panel «¿Qué tan recientes son estos datos?» de la página tiene una fila
  para el escenario: **vencido** si terminó su vigencia; **atrasado** si se conservó el anterior o si, quince días
  después del mes siguiente a su inicio, no hay uno más nuevo vigente (`cenepred_escenario.freshness_item`).
- La copia incluida en el sitio se regenera de vez en cuando con `python -m tools.build_escenario_distritos --tablas
  CARPETA`. Los servicios de mapas del SIGRID (`/arcgis/`) piden hoy un token y no se usan.
- En noviembre de 2026 las tablas por distrito de los escenarios N° 102 (noviembre a enero) y N° 103 (enero a marzo)
  son idénticas byte por byte, con otro nombre de archivo: es lo que publicó el CENEPRED, y el sitio muestra el vigente.
- Un distrito que no esté en la tabla del CENEPRED lo dice, y dice que eso no quiere decir que no haya riesgo. Si el
  archivo no carga, el bloque lo avisa y el resto de la página sigue.
- El detalle por manzana cubre solo las zonas que el CENEPRED evaluó así en Piura, Tumbes y Lambayeque
  (`python -m tools.build_capas_mapa --manzanas`; ver [memoria-desastres](memoria-desastres.md)).
- La página no da recomendaciones propias: enlaza al INDECI y al CENEPRED.

Código: `public/assets/js/zona.js`; `python/enso/cenepred_escenario.py`; `python/tools/build_escenario_distritos.py`; pruebas: `python/tests/js/zona.test.mjs`, `python/tests/test_zona.py`, `python/tests/test_escenario_distritos.py`, `python/tests/test_cenepred_escenario.py` y los recorridos `test_zona_*` de `python/tests/test_browser.py`.
