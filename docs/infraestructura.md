# Dónde corre cada cosa (mapa de la infraestructura)

Una sola página para saber **dónde está** cada parte del observatorio: el sitio, el backend, la base de datos, los
trabajos programados, los recolectores, las copias de datos, los secretos y la documentación. El *cómo* funciona cada
parte está en [arquitectura](arquitectura.md) (diagramas y contrato de datos) y el *qué hacer cuando falla* en
[operaciones](operaciones.md). Una prueba (`python/tests/test_infraestructura.py`) falla si esta página deja de
nombrar un flujo de GitHub Actions o su horario, una ruta de `/api/`, una tabla de la base D1 o un secreto o vínculo
que use el backend.

Revisado el 30 de noviembre de 2026.

## En una mirada

| Parte | Dónde corre | Qué es | Cómo se configura | Detalle |
|---|---|---|---|---|
| Sitio público | **Cloudflare Pages**, proyecto `enso-peru` → <https://enso-peru.pages.dev/> | HTML, CSS y JavaScript sin dependencias (`public/`) más los datos que genera el pipeline (`public/data/`, no versionado) | Variables `DEPLOY_TARGET=cloudflare`, `CLOUDFLARE_PROJECT`, `SITE_URL`; secretos `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID` | [despliegue-cloudflare](despliegue-cloudflare.md) |
| Sitio, alternativa | GitHub Pages (`pillb.github.io/observatorio-enso-peru/`) | El mismo sitio, si `DEPLOY_TARGET` no es `cloudflare` | Ajustes de Pages del repositorio | [README](../README.md) |
| Backend (API) | **Cloudflare Pages Functions**, en el mismo proyecto: `functions/api/<ruta>/[[path]].js`, lógica en `functions/_lib/` | Seis rutas bajo `/api/` (tabla de abajo) | Panel de Cloudflare: *Workers & Pages → enso-peru → Settings → Bindings* y *Variables and Secrets* | [despliegue-cloudflare](despliegue-cloudflare.md#pages-functions-consola-de-administración-u-otras-rutas-dinámicas) |
| Base de datos | **Cloudflare D1**, vínculo `GEO_DB` (una base para todas las rutas públicas y las consolas del sitio) y `TABLERO_DB` (solo el tablero) | SQLite gestionado; cada ruta crea sus tablas al primer uso (`CREATE TABLE IF NOT EXISTS`) | Vínculo D1 en el panel; cupo gratuito de 100 000 filas escritas al día, por cuenta | Tabla de abajo |
| Pipeline diario | **GitHub Actions** (`observatory.yml`, Ubuntu, Python 3.12) | Descarga, valida, publica y despliega; sincroniza las incidencias con issues | `.github/workflows/observatory.yml` | [operaciones](operaciones.md#flujos-de-github-actions) |
| Recolector del Perú | **Una computadora en el Perú** (Windows, macOS, Linux o Raspberry Pi), tarea programada a las 21:00 de Lima | Lee las fuentes geobloqueadas y sube las copias a la rama `data-peru`; luego pide la actualización del sitio (`repository_dispatch` `enso-refresh`) | Kit de `collector/` (lo arma `recolector-kit.yml`), token de GitHub de grano fino | [servidor-peru](servidor-peru.md) |
| Recolector n8n | **n8n de un colega en AWS us-east-1** (seis flujos de `n8n/dist/`) | Segundo canal fuera de GitHub para las fuentes no geobloqueadas (rama `data-n8n`), vigilante cada 6 h, extractor de respaldo con OpenAI y envío del boletín por Gmail | Credenciales en ese n8n; flujos generados con `node n8n/build.mjs` | [n8n](n8n.md) |
| Correo del boletín | Gmail del remitente vía n8n (`enso-n8n-boletin*.json`); Resend como alternativa (`RESEND_API_KEY`) | Confirmación doble, envío y baja en un clic | Secretos `BOLETIN_*` en Cloudflare | [boletin](boletin.md) |
| Incidencias | **Issues de GitHub** con la etiqueta `incidente-datos` (una por código de aviso) y correo a las direcciones de la variable `ALERT_EMAILS` | Las abre y cierra `tools/sync_issues.py` al final de cada corrida | `observatory.yml`, `watchdog.yml` | [operaciones](operaciones.md#registro-de-incidencias) |
| Documentación | Carpeta `docs/` del repositorio (español); `AGENT.md` (inglés, para agentes); la sección Metodología del sitio y el explorador `public/arquitectura.html` | Los diagramas se generan con `python -m tools.architecture` | — | [arquitectura](arquitectura.md) |

## Trabajos programados (GitHub Actions)

Horarios en UTC (como los lee GitHub) y en Lima (UTC−5, sin horario de verano).

| Flujo | Cuándo | Lima | Qué hace |
|---|---|---|---|
| `observatory.yml` | `37 4 * * *` y `17 17 * * *`, al subir a `main`, a pedido y por `repository_dispatch` (`enso-refresh`) | 23:37 y 12:17 todos los días | Pruebas, lectura de fuentes y de las copias de `data-peru`, `data-n8n` y `data-manual`, publicación, recorridos de navegador, despliegue en Cloudflare, verificación del sitio en vivo, copia cruda a `data-archive` e incidencias |
| `watchdog.yml` | `17 */6 * * *` | 01:17, 07:17, 13:17 y 19:17 | Lee el sitio en vivo y abre una incidencia si la publicación está vieja o rota |
| `tablero-lento.yml` | `34 9 * * *` y a pedido | 04:34 | Baja los boletines que tardan más que la corrida de cada hora del tablero (hoy, el de leptospirosis) y deja sus cifras en la caché que lee `tablero.yml`. No envía nada ni usa secretos |
| `tablero.yml` | `4 */1 * * *` y a pedido | Cada hora: 19:04, 20:04, 21:04, 22:04, 23:04, 00:04, 01:04, 02:04, 03:04, 04:04, 05:04, 06:04, 07:04, 08:04, 09:04, 10:04, 11:04, 12:04, 13:04, 14:04, 15:04, 16:04, 17:04, 18:04 | Lee las fuentes externas del tablero estratégico, comprueba el contrato y envía el documento a `/api/tablero/ingesta/externo`; abre una incidencia si el tablero pasa 3 horas sin uno nuevo ([externo](tablero/externo.md)) |
| `memoria-cosecha.yml` | `41 */6 * * *` | 01:41, 07:41, 13:41 y 19:41 | Cosecha larga del catálogo de Memoria de desastres; abre un PR desde una rama `bot/memoria-desastres/<inicio>` |
| `probe-sources.yml` | `17 9 * * 1` y a pedido | Lunes 04:17 | Mide qué fuentes responden desde Actions, el Perú y n8n y regenera `registry/sources.json`; si el registro nuevo no pasa las pruebas, lo deja en `bot/registry/main` y abre un issue; si `main` está protegida, lo deja en `bot/registry-pr/main` y abre un issue con el enlace del PR |
| `drift-audit.yml` | `43 10 * * 1` | Lunes 05:43 | Relee la última semana de `data-archive` buscando deriva de formato ([auditoria-deriva-fuentes](auditoria-deriva-fuentes.md)) |
| `tablero-prospectiva.yml` | `40 9 * * *`, `25 11 * * *`, `40 21 * * *` y `25 23 * * *`; sus pruebas, en PR | 04:40, 06:25, 16:40 y 18:25 | Baja las corridas nuevas del ECMWF, las guarda en `data-ecmwf` y envía lo que viene al tablero ([prospectiva](tablero/prospectiva.md)) |
| `tablero-tormentas.yml` | Se vuelve a pedir sola al terminar, cada 15 minutos, más o menos; `13 */1 * * *` la rearranca si se cortó; a pedido, y sus pruebas en PR | Si se cortó, la siguiente de: 19:13, 20:13, 21:13, 22:13, 23:13, 00:13, 01:13, 02:13, 03:13, 04:13, 05:13, 06:13, 07:13, 08:13, 09:13, 10:13, 11:13, 12:13, 13:13, 14:13, 15:13, 16:13, 17:13, 18:13 | Lee la última imagen de lluvia del GOES-19 y los modelos GFS y ECMWF, calcula la probabilidad de lluvia fuerte de las próximas 6 horas, la guarda en `data-tormentas` y la envía a `/api/tablero/ingesta/tormentas`. La variable `TORMENTAS` con `no` la detiene. Su primer trabajo usa el entorno `reloj-tormentas`: con un temporizador de 10 minutos (*Settings → Environments*) la espera no ocupa una máquina ([tormentas](tormentas.md)) |
| `tablero-tormentas-comprueba.yml` | `41 */6 * * *` y a pedido | 01:41, 07:41, 13:41 y 19:41 | Compara un día de pronósticos ya terminado con lo que vio después el satélite y agrega la cuenta a `data-tormentas` ([tormentas](tormentas.md)) |
| `n8n.yml` | `17 13 * * 1`, en PR y al subir | Lunes 08:17 | Prueba los flujos de n8n de punta a punta con dos versiones de n8n |
| `ci.yml` | En cada pull request | — | Pruebas sin red, complejidad (`lint`) y recorridos de navegador en la imagen de Playwright |
| `revision-ia.yml` | Al abrir o actualizar un PR de Mirloct, y a pedido | — | Claude revisa el PR y comenta ([revision-ia](revision-ia.md)) |
| `capture-fixtures.yml` | A pedido y al cambiar su herramienta en ramas `claude/**` | — | Captura respuestas reales de las fuentes para las pruebas |
| `device-screens.yml` | A pedido y al cambiar su herramienta en ramas `claude/**` | — | Capturas de Noticias en los dispositivos de referencia |
| `probe-feeds.yml` | A pedido y al cambiar su herramienta en ramas `claude/**` | — | Sondea feeds candidatos (medios regionales, radios, entidades) |
| `recolector-kit.yml` | Al subir a `main` cambios del recolector, del pipeline o del registro | — | Arma y prueba el kit del recolector del Perú en Windows, macOS y Linux |
| `scrape-ladder.yml` | A pedido y al cambiar su herramienta en ramas `claude/**` | — | Prueba la escalera de extracción para fuentes sin lector |

Además, cada noche el recolector del Perú corre a las 21:00 de Lima (fuera de GitHub) y n8n a las 22:50 de Lima
(fuera de GitHub).

## Ramas con datos

El código vive en `main`. Los datos que no son código van en ramas propias, para no mezclar su historia con la del
código:

| Rama | Quién escribe | Qué guarda |
|---|---|---|
| `data-archive` | `observatory.yml` | Cada respuesta cruda de las fuentes, por día (la base del backtest y de la auditoría de deriva) |
| `data-peru` | Recolector del Perú | Las copias de las fuentes geobloqueadas y su `index.json` (sha256, hora, clase) |
| `data-ecmwf` | `tablero-prospectiva.yml` (se crea en su primera corrida) | Las corridas del ECMWF de los últimos 180 días, recortadas al Perú, para comparar cada pronóstico con lo que llovió |
| `data-tormentas` | `tablero-tormentas.yml` (se crea en su primera corrida) y `tablero-tormentas-comprueba.yml` | Los pronósticos de tormentas de los últimos 21 días, guardados antes de publicarse, y `comprobacion.jsonl` con lo que ocurrió cada día |
| `data-n8n` | Recolector n8n | Las copias que bajó n8n y su `index.json` |
| `data-manual` | Function `/api/docs/*` (se crea con la primera subida) | Los PDF que un administrador sube a mano desde `/admin/documentos.html` |
| `bot/registry/main` | `probe-sources.yml` | Un registro medido que no pasó las pruebas, para revisarlo |
| `bot/registry-pr/main` | `probe-sources.yml` (se crea la primera vez que GitHub no acepta el push a `main`) | El registro medido que espera un PR |
| `bot/memoria-desastres/<fecha>` | `memoria-cosecha.yml` | Una cosecha del catálogo histórico, para aceptarla por PR |

## Backend: rutas de `/api/`

| Ruta | Para qué | Tablas D1 | Secretos y variables |
|---|---|---|---|
| `/api/geo/*` | Consola de lugares (`/admin/`): correcciones de georreferencia que lee el pipeline | `corrections`, `current`, `sessions`, `attempts`, `audit` | `GEO_USERS` |
| `/api/docs/*` | Consola de documentos (`/admin/documentos.html`): sube a `data-manual` el PDF que ninguna ruta automática trae | `uploads` | `DOCS_GITHUB_TOKEN`, `DOCS_GITHUB_REPO`, `DOCS_UPLOAD_ROLES` |
| `/api/ab/*` | Contadores anónimos de los cinco experimentos A/B (mapa de alertas, vista de Noticias, vista de la memoria, forma del boletín y versión del sitio; ver [mapa-alertas](mapa-alertas.md#analítica-anónima-y-decisión)) | `ab_daily`, `ab_exp` | — |
| `/api/uso/*` | Medición anónima del uso por versión del sitio; tablero en `/admin/analitica.html` | `uso_daily` | `GEO_USERS` (para leer) |
| `/api/boletin/*` | Suscripción al boletín por correo | `boletin_subs`, `boletin_limits` | `BOLETIN_SECRET`, `BOLETIN_LIST_TOKEN`, `BOLETIN_MAIL_WEBHOOK`, `BOLETIN_MAIL_WEBHOOK_SECRET`, `RESEND_API_KEY`, `BOLETIN_FROM`, `BOLETIN_DAILY_CAP`, `SITE_URL` |
| `/api/tablero/*` | Tablero estratégico: carga de datos de cada área (`/admin/tablero.html`) y el documento que leen sus pantallas. Sin cuenta solo se leen `tormentas` ([tormentas](tormentas.md)) y `salud`. Ver [interno](tablero/interno.md) | En su propia base, `TABLERO_DB`: `registros`, `registros_salud`, `vigentes`, `publicaciones`, `configuracion`, `sesiones`, `intentos`, `auditoria` | `TABLERO_USERS`, `TABLERO_INGESTA_TOKEN`, `TABLERO_MODO`, `TABLERO_ACCESS_EQUIPO`, `TABLERO_ACCESS_AUD` |

Todas menos `/api/tablero/*` usan el vínculo `GEO_DB` (la base D1); todas, `ASSETS` (los archivos del sitio, lo pone Pages). Sin `GEO_DB`, las
rutas de analítica responden sin hacer nada y las consolas no inician sesión.

## Dónde está cada secreto (solo los nombres)

| Dónde | Nombres |
|---|---|
| GitHub → *Settings → Secrets and variables → Actions* | Secretos: `TABLERO_INGESTA_TOKEN` (tablero), `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID` (despliegue); `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD` (correo de alertas, [operaciones](operaciones.md#avisos-por-correo-a-otras-direcciones)); `BOLETIN_SECRET`, `BOLETIN_LIST_TOKEN`, `BOLETIN_MAIL_WEBHOOK`, `BOLETIN_MAIL_WEBHOOK_SECRET` (comprobar que el boletín está encendido); `ENSO_LLM_EXTRACT_URL`, `ENSO_LLM_EXTRACT_TOKEN` (extractor de respaldo en n8n); `SENAMHI_API_KEY` (opcional: clave de la API de interoperabilidad del SENAMHI para los avisos meteorológicos, [catálogo](catalogo-fuentes.md)); `FIRECRAWL_API_KEY` (escalera de extracción); `IDMC_CLIENT_ID` (cosecha de Memoria de desastres). En el entorno `revision-ia`, no en el repositorio: `CLAUDE_CODE_OAUTH_TOKEN` ([revisión automática de PR](revision-ia.md)). Variables: `DEPLOY_TARGET`, `CLOUDFLARE_PROJECT`, `SITE_URL`, `TABLERO_MODO` (tablero: `real` cuando deje de ser de ejemplo), `TORMENTAS` (con `no` detiene el cálculo de tormentas), `GEO_OVERRIDES_URL`, `ALERT_EMAILS`, `ALERT_FROM`, `REVISION_IA_MODELO` (opcional) |
| Cloudflare → *enso-peru → Settings* | Vínculo `GEO_DB`; secretos `GEO_USERS`, `DOCS_GITHUB_TOKEN`, `BOLETIN_*`, `RESEND_API_KEY` |
| n8n (AWS) | Token de GitHub para `data-n8n`, Gmail OAuth2, OpenAI del colega, «Header Auth» del boletín |
| Equipo del Perú | Token de GitHub de grano fino (solo este repositorio, *Contents: Read and write*) en el archivo de configuración del recolector |
| Tablero estratégico (Cloudflare → *enso-peru → Settings*) | Vínculo `TABLERO_DB`; secretos `TABLERO_USERS` y `TABLERO_INGESTA_TOKEN` (este, el mismo valor que en GitHub Actions); variables `TABLERO_MODO`, `TABLERO_ACCESS_EQUIPO` y `TABLERO_ACCESS_AUD` |

Nunca se guardan secretos en el repositorio ni en sus ramas de datos.

## Cómo fluye un día

1. 21:00 Lima: el recolector del Perú sube `data-peru` y pide la actualización.
2. 22:50 Lima: n8n sube `data-n8n`.
3. 23:37 Lima (y cada vez que llega un pedido): `observatory.yml` lee las fuentes directo y, si alguna no responde,
   toma la copia más reciente de `data-peru`, `data-n8n`, `data-manual` o el Internet Archive, marcándola en el sitio.
   Si todo pasa las pruebas, despliega en Cloudflare Pages y comprueba que el sitio en vivo sirve esa publicación; si
   algo falla, queda la publicación anterior.
4. Cada 6 horas, `watchdog.yml` (y el vigilante de n8n) leen el sitio en vivo desde fuera.
5. Los lunes se mide de nuevo qué fuente responde desde dónde (`probe-sources.yml`) y se audita la deriva de formato.
