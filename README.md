# Observatorio ENSO Perú

Sitio público que reúne, cada día, los indicadores oficiales de El Niño y
La Niña que importan para el Perú: el estado del ENFEN, el ICEN, la
temperatura del mar en las regiones Niño, el RONI de NOAA, los vientos
alisios, el Índice de Oscilación del Sur y el contenido de calor del
océano. Está pensado para el público general y para equipos de gestión
del riesgo de desastres.

**Sitio:** https://enso-peru.pages.dev/ (Cloudflare Pages; ver
[despliegue-cloudflare](docs/despliegue-cloudflare.md)).

> El observatorio no emite alertas. Los avisos oficiales en el Perú son
> los comunicados del ENFEN; ante una emergencia siga a INDECI y a su
> gobierno local. Los pronósticos propios del Tablero, de tormentas y de
> dengue por distrito, tampoco son avisos oficiales.

## Descargar los datos

Todo con las 13 columnas del tablero del equipo de prevención primero (Date, DangerType, Ubicacion, Distrito,
Provincia, Departamento, Descripción, DuraciónEvento, Ubigeo, TipoEvento, Fuente, Latitud, Longitud) y después los
metadatos. Lea Ubigeo como texto.

| Qué | Dónde | Se actualiza |
|---|---|---|
| Desastres pasados, completo | `assets/historico/eventos.zip` (pestaña Memoria de desastres, «Descargar los datos») | Al aceptar el PR de la cosecha del catálogo |
| Desastres pasados, filtrado | Tabla «Registros del catálogo» al final de Memoria de desastres: sigue los filtros del mapa; también Mi zona para un lugar | Con el catálogo |
| Lo más nuevo: noticias | `data/news/eventos-noticias.csv` (pestaña Noticias), una fila por nota y lugar | Cada día |
| Qué dice cada columna | `assets/historico/diccionario.csv` | Con el catálogo |

Detalle en [memoria-desastres](docs/memoria-desastres.md#tabla-de-registros-y-descargas).

### Leer los datos desde Python

Cloudflare responde 403 («error code: 1010») a todo `*.pages.dev` cuando la petición llega con el User-Agent por
omisión de Python, `Python-urllib/3.x`: es una regla de la plataforma, no del sitio, y corta también a
`pandas.read_csv(url)`. curl, wget, R y `requests` no tienen ese problema. Basta con decir quién pide:

```python
import pandas as pd

ua = {"User-Agent": "mi-analisis"}  # cualquier nombre
icen = pd.read_csv("https://enso-peru.pages.dev/data/csv/icen.csv", storage_options=ua)
```

Con `urllib` es `urllib.request.Request(url, headers=ua)`.

## Qué hay en el repositorio

| Carpeta | Contenido |
|---|---|
| `python/enso/` | Pipeline: descarga, valida, clasifica y publica los datos |
| `python/enso/feeds/` | Lectores de cada formato (NOAA/CPC, IGP, ENFEN) |
| `python/enso/historico/` | Catálogo de la Memoria de desastres |
| `python/enso/tablero/` | Lo que alimenta el Tablero: indicadores externos, prospectiva y dengue por distrito |
| `python/enso/tormentas/` | El cálculo de lluvia fuerte de las próximas 6 horas. Corre en una Mac y puede correr en Google Cloud (`nube/tormentas/`), no en GitHub ([tormentas](docs/tormentas.md)) |
| `python/tests/` | Pruebas unitarias, backtesting de formatos y recorridos de navegador |
| `python/tests/fixtures/` | Respuestas reales capturadas de las fuentes, actuales e históricas |
| `python/tools/` | Captura de fuentes, verificación del sitio en vivo, sincronización de incidencias |
| `public/` | Sitio estático (HTML, CSS y JavaScript sin dependencias), el Tablero (`tablero/`) y las consolas (`admin/`) |
| `functions/` | API en Cloudflare Pages Functions: consolas, boletín, contadores anónimos y Tablero |
| `n8n/` | Flujos de n8n (segundo recolector, vigilante, correo del boletín) y el código que los arma |
| `registry/` | Registro de fuentes: qué recolector pide cada URL |
| `data/` | Datos versionados: catálogo de la Memoria de desastres y la foto de datos del 24 de diciembre de 2026 ([detalle](docs/tablero/datos-fen-2026-12.md)) |
| `config/complexity-baseline.json` | Funciones que ya pasaban el techo de complejidad ciclomática (10), con su número: solo puede bajar ([complejidad](docs/complejidad.md)) |
| `scripts/lint/` | ESLint con versión fija para medir la complejidad del JavaScript |
| `scripts/review/` | Lee el resultado de cada revisor (`REVIEW-RESULT`) y combina las corridas repetidas ([roles](docs/process/REVIEW_ROLES.md)) |
| `config/threshold-policies/` | Umbrales ICEN 2024 y la tabla del equipo GRD, con su imagen original |
| `collector/` | Recolector desde el Perú: instaladores para Windows, macOS y Linux, lanzadores de doble clic, Docker y systemd |
| `.github/workflows/` | Actualización diaria, Tablero, vigilante, CI y captura de fuentes |
| `docs/` | Documentación (ver abajo) |

`public/data/` no se versiona: lo genera el pipeline en cada corrida.

## Ejecutar en local

```bash
cd python
pip install -r requirements-dev.txt

# Publicación sin red, a partir de las respuestas capturadas
python -m enso.observatory --out ../public/data --previous '' --fixtures tests/fixtures/sources

# Publicación con datos en vivo (los feeds de noticias que robots.txt no permite y
# se leen una vez al día no se piden: solo los lee observatory.yml en main, con --reader-state)
python -m enso.observatory --out ../public/data

# Servir el sitio
python -m http.server -d ../public 8000
```

Pruebas:

```bash
cd python
pytest -q                                   # unitarias y backtesting
python -m playwright install chromium
pytest -q -m browser --site-dir=../public   # recorridos de navegador

npm ci --prefix ../scripts/lint             # una vez: ESLint para medir el JavaScript
python -m tools.complexity                  # techo de complejidad (--update al bajarla)
```

## Documentación

- [Cómo trabajar y montar cada pieza](docs/guia-equipos.md): para quien se suma al proyecto; la terminal, Cloud Shell, Cloudflare, GitHub, n8n y los recolectores, qué clave va en cada lugar y cómo se conecta todo
- [Dónde corre cada cosa](docs/infraestructura.md): el sitio, el backend, la base D1, los trabajos programados, los recolectores, las ramas de datos y dónde está cada secreto, en una página
- [Arquitectura y contrato de datos](docs/arquitectura.md): diagrama simple, completo y diecisiete anexos de detalle (A1 a A17, entre ellos el nivel y las zonas de cada aviso, el boletín por correo, la calidad de los datos y el Tablero), en estático y en el explorador interactivo (`/arquitectura.html`)
- [Versiones A y B del sitio, selector y analítica de uso](docs/analitica-uso.md)
- [Metodología e indicadores](docs/metodologia.md)
- [Catálogo de fuentes](docs/catalogo-fuentes.md)
- [Auditoría de deriva de las fuentes (noviembre de 2026)](docs/auditoria-deriva-fuentes.md): cada fuente leída en vivo contra su lector, qué había cambiado sin avisar y qué guardias lo detectan ahora
- [Errores y observaciones en las fuentes (diciembre de 2026)](docs/informe-fuentes-2026-12.md): errores en documentos del ENFEN y de NOAA PSL, con capturas, para el equipo técnico y para informar a cada institución
- [Niveles de aviso (noviembre y diciembre de 2026)](docs/niveles-de-aviso.md): por qué un aviso del mapa queda sin nivel, cuándo eso es un error de lectura y la incidencia que lo avisa; desde el 17-12-2026, nivel y zonas por distrito leídos del GeoServer del SENAMHI y el color de hoy con rayas de lo que viene
- [Informes en texto libre y vigencia de los datos](docs/informes-texto.md): comunicado e informe técnico del ENFEN leídos del PDF, con su validación y procedencia
- [Operación diaria, incidencias y recuperación](docs/operaciones.md)
- [Recolector desde el Perú (mini servidor)](docs/servidor-peru.md): kit descargable, instalación en Windows y macOS, verificación y alarmas
- [Radar en Google Drive](docs/drive.md): qué baja la Mac, cómo pasan las imágenes viejas a Google Drive sin perder ninguna, y qué hacer si algo falla
- [Recolector en n8n](docs/n8n.md): segundo canal en la nube y validación semanal
- [Documentos que hay que bajar a mano](docs/documentos-manuales.md): consola de documentos para los PDF que ninguna ruta automática trae
- [Publicar en Cloudflare Pages sin enlace al repositorio](docs/despliegue-cloudflare.md)
- [Georreferenciación y consola de lugares](docs/georreferenciacion.md): dónde ocurre cada noticia, con qué confianza, y cómo corregirlo
- [Lugares de los PDF del COEN: prueba hacia atrás](docs/documentos-backtest.md): qué tan bien se leen los lugares de los avisos y reportes del COEN, y qué se corrigió
- [Estaciones que marcan cero y ríos que se desbordan](docs/estaciones-y-rios.md): qué pluviómetros marcan cero mientras
  llueve a su lado, y con cuánta agua se desbordó cada río frente al umbral rojo del SENAMHI
- [Vigilancia de fuentes nuevas](docs/vigilancia-fuentes.md): qué capas y mapas oficiales se prueban dos semanas antes de usarlos, y con qué criterio
- [Mapa de alertas](docs/mapa-alertas.md): nivel y vigencia de cada aviso según su institución, zonas por distrito, versiones A–D y su analítica anónima
- [Memoria de desastres](docs/memoria-desastres.md): catálogo de desastres de origen climático por distrito, desde 1970 y con registros de archivo desde 1559, con fuentes, indicadores de recurrencia y la evidencia sobre la prevención desde los años 90
- [Boletín de eventos El Niño](docs/boletin.md): una hoja en tres formas (mapa, mosaico y ficha de impacto) con el mapa por nivel, qué se viene y los diez departamentos más críticos; la suscripción por correo con doble confirmación, el correo por n8n y Gmail, sus reglas de aviso, el canal Atom y la decisión sobre WhatsApp
- [Revisión del boletín](docs/boletin-revision.md): seis problemas por sección con su arreglo, y la investigación (NOAA, BoM, Met Office, OMM, Gmail) que dio la forma C
- Tablero estratégico: [datos externos](docs/tablero/externo.md), [pedir datos nuevos](docs/tablero/pedir-datos.md), [lo que viene](docs/tablero/prospectiva.md), [dengue por distrito](docs/tablero/dengue.md), [señal de GLP vehicular](docs/tablero/glp-senal.md), [datos internos y consola de carga](docs/tablero/interno.md), [pantallas](docs/tablero/pantallas.md) y [cómo agregar algo](docs/tablero/subpestanas.md)
- [Mi zona](docs/mi-zona.md): para un departamento, provincia o distrito, su historia, los meses críticos y los avisos oficiales de hoy en una página
- [Tutorial guiado](docs/tutorial-guiado.md): un recorrido interactivo por pestaña, que nunca tapa lo que muestra, y sus pruebas
- [Máquinas de estado implícitas](docs/maquinas-de-estado.md): cada estado que guarda el sitio (ruta, versiones, tutorial, mapas, consola), sus diagramas, los estados errados que se encontraron y su corrección
- [Fiabilidad de las escrituras y de la red](docs/fiabilidad-datos.md): qué pasa si una escritura se repite, choca con otra o se corta a la mitad (bloqueo optimista, idempotencia, bandeja de salida, reintentos) y qué patrones no aplican
- [Tormentas](docs/tormentas.md): la proyección de lluvia fuerte de las próximas 6 horas, cómo se calcula, cuánto acierta, qué se descartó y qué hacer si se detiene
- [Reportar problemas desde la pantalla](docs/qa-reportes.md): qué se trae del módulo de QA de PyArcana, los estados y permisos, los riesgos y el diseño. La ventana ya está, con `?pruebas=1`. El servidor y la consola están hechos, con volver a probar, y apagados hasta que se configuren
- [Techo de complejidad ciclomática](docs/complejidad.md): por qué 10, cómo se mide en Python y JavaScript, el trinquete de la lista de excepciones y qué hacer cuando falla
- [Revisión automática de PR](docs/revision-ia.md): Claude comenta los PR de los colaboradores de una lista; cómo se configura, qué la hace segura y qué se probó
- [RCA: el sitio sin publicar del 30 de noviembre al 3 de diciembre](docs/rca-build-47033467026.md): letras del sistema distintas entre el PR y la publicación, el arreglo y las guardas
- [RCA: las publicaciones del 11 y 14 de diciembre](docs/rca-carrera-direccion-memoria.md): Memoria reescribía la dirección de Mi zona entre el cambio de pestaña y el `hashchange`, el arreglo y las guardas
- [Roles y puertas de revisión](docs/process/REVIEW_ROLES.md) (en inglés): quién decide, quién puede vetar y quién hace en cada paso de un cambio, y cómo se corre y se comprueba un revisor de IA
- [Rondas](docs/ROUNDS.md), [compensaciones aceptadas](docs/TRADEOFFS.md) y [fuentes consultadas](docs/RESEARCH.md): el registro de cada tarea, lo que se perdió a sabiendas y en qué se basó
- [Limitaciones conocidas](docs/limitaciones.md)
- [Atribución y licencias](docs/atribucion-licencias.md)
- [Requisitos del propietario](docs/requisitos-del-propietario.md)

## Licencia

Código bajo licencia MIT. Los datos pertenecen a sus instituciones de
origen (NOAA es dominio público; ENFEN e IGP requieren atribución). Ver
[atribución y licencias](docs/atribucion-licencias.md).
