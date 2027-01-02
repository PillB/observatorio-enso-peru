# Dónde corre cada cosa (mapa de la infraestructura)

Una sola página para saber **dónde está** cada parte del observatorio: el sitio, el backend, la base de datos, los
trabajos programados, los recolectores, las copias de datos, los secretos y la documentación. El *cómo* funciona cada
parte está en [arquitectura](arquitectura.md) (diagramas y contrato de datos) y el *qué hacer cuando falla* en
[operaciones](operaciones.md). Una prueba (`python/tests/test_infraestructura.py`) falla si esta página deja de
nombrar un flujo de GitHub Actions o su horario, una ruta de `/api/`, una tabla de la base D1 o un secreto o vínculo
que use el backend.

Revisado el 29 de diciembre de 2026.

## En una mirada

| Parte | Dónde corre | Qué es | Cómo se configura | Detalle |
|---|---|---|---|---|
| Sitio público | **Cloudflare Pages**, proyecto `enso-peru` → <https://enso-peru.pages.dev/> | HTML, CSS y JavaScript sin dependencias (`public/`) más los datos que genera el pipeline (`public/data/`, no versionado) | Variables `DEPLOY_TARGET=cloudflare`, `CLOUDFLARE_PROJECT`, `SITE_URL`; secretos `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID` | [despliegue-cloudflare](despliegue-cloudflare.md) |
| Sitio, alternativa | GitHub Pages (`pillb.github.io/observatorio-enso-peru/`) | El mismo sitio, si `DEPLOY_TARGET` no es `cloudflare` | Ajustes de Pages del repositorio | [README](../README.md) |
| Backend (API) | **Cloudflare Pages Functions**, en el mismo proyecto: `functions/api/<ruta>/[[path]].js`, lógica en `functions/_lib/` | Seis rutas bajo `/api/` (tabla de abajo) | Panel de Cloudflare: *Workers & Pages → enso-peru → Settings → Bindings* y *Variables and Secrets* | [despliegue-cloudflare](despliegue-cloudflare.md#pages-functions-consola-de-administración-u-otras-rutas-dinámicas) |
| Base de datos | **Cloudflare D1**, vínculo `GEO_DB` (una base para todas las rutas públicas y las consolas del sitio) y `TABLERO_DB` (solo el tablero) | SQLite gestionado; cada ruta crea sus tablas al primer uso (`CREATE TABLE IF NOT EXISTS`) | Vínculo D1 en el panel; cupo gratuito de 100 000 filas escritas al día, por cuenta | Tabla de abajo |
| Pipeline diario | **GitHub Actions** (`observatory.yml`, Ubuntu, Python 3.12) | Descarga, valida, publica y despliega; sincroniza las incidencias con issues | `.github/workflows/observatory.yml` | [operaciones](operaciones.md#flujos-de-github-actions) |
| Recolector del Perú | **Una computadora en el Perú** (Windows, macOS, Linux o Raspberry Pi), tarea programada a las 21:00 de Lima | Lee las fuentes geobloqueadas y sube las copias a la rama `data-peru`; luego pide la actualización del sitio (`repository_dispatch` `enso-refresh`) | Kit de `collector/` (lo arma `recolector-kit.yml`), token de GitHub de grano fino | [servidor-peru](servidor-peru.md) |
| Recolector n8n | **n8n de un colega en AWS us-east-1** (siete flujos de `n8n/dist/`) | Segundo canal fuera de GitHub para las fuentes no geobloqueadas (rama `data-n8n`), vigilante cada 6 h, extractor de respaldo con OpenAI y envío del boletín por Gmail | Credenciales en ese n8n; flujos generados con `node n8n/build.mjs` | [n8n](n8n.md) |
| Reloj de respaldo del tablero | **Cloudflare Worker** `enso-reloj-tablero` (`cloudflare/reloj-tablero/`), cada 15 minutos | Pide a GitHub una lectura del tablero si la última lleva más de 1 h 15 min: cubre al reloj de n8n y a Google. También hace lo que piden las personas con [«Pedir datos»](tablero/pedir-datos.md) | A mano con `wrangler`; secreto `GITHUB_TOKEN`, que vence el 28 de marzo de 2027 | [reloj-respaldo](tablero/reloj-respaldo.md) |
| Lecturas del tablero cada 15 minutos | **Google Cloud Run**, en su propio proyecto (`nube/tablero/`). Listo para instalar | Lee todo lo de afuera del tablero y «Alimentos», y lo envía a `/api/tablero/ingesta/` (`externo`, `publico` y `alimentos`). GitHub lo cubre si calla 45 minutos | `TABLERO_NUBE_TOKEN` | [nube](tablero/nube.md) |
| Tormentas | **Google Cloud Run** o la Mac de una persona, cada 15 minutos | Calcula hacia dónde van las tormentas y lo envía a `/api/tablero/ingesta/tormentas` | `TABLERO_TORMENTAS_TOKEN` | [tormentas](tormentas.md#el-reloj) |
| Archivo de radar del SENAMHI | **Una Mac en el Perú**, cada 5 minutos, aparte del recolector | Guarda ahí las imágenes de los radares de Piura, Ica y Lima y no las sube. De ellas sale el radar a 2 horas, que envía solo el resultado | `python/tools/radar_senamhi.py --instalar`, sin claves | [servidor-peru](servidor-peru.md#radar-del-senamhi-aparte-del-recolector) |
| Tablas de vías y de cortes | **n8n en la computadora de un colega** (`n8n/vias-mtc/`, `n8n/cortes-agua/`, `n8n/cortes-luz/`) | Escribe tres ramas de datos que lee el tablero. Si se apaga, las vías siguen con el libro del MTC y los cortes de agua quedan sin el detalle de cada uno | Credenciales en ese n8n | El README de cada carpeta |
| Correo del boletín | Gmail del remitente vía n8n (`enso-n8n-boletin*.json`); Resend como alternativa (`RESEND_API_KEY`) | Confirmación doble, envío y baja en un clic | Secretos `BOLETIN_*` en Cloudflare | [boletin](boletin.md) |
| Incidencias | **Issues de GitHub** con la etiqueta `incidente-datos` (una por código de aviso) y correo a las direcciones del secreto `ALERT_EMAILS` | Las abre y cierra `tools/sync_issues.py` después de cada corrida | `despues-de-publicar.yml`, `watchdog.yml` | [operaciones](operaciones.md#registro-de-incidencias) |
| Documentación | Carpeta `docs/` del repositorio (español); `AGENT.md` (inglés, para agentes); la sección Metodología del sitio y el explorador `public/arquitectura.html` | Los diagramas se generan con `python -m tools.architecture` | — | [arquitectura](arquitectura.md) |

## Trabajos programados (GitHub Actions)

Horarios en UTC (como los lee GitHub) y en Lima (UTC−5, sin horario de verano).

| Flujo | Cuándo | Lima | Qué hace |
|---|---|---|---|
| `observatory.yml` | `37 4 * * *` y `17 17 * * *`, al subir a `main`, a pedido y por `repository_dispatch` (`enso-refresh`) | 23:37 y 12:17 todos los días | Control de acceso, lectura de fuentes y de las copias de `data-peru`, `data-n8n` y `data-manual`, listas de `data-dengue`, publicación, revisión corta de los avisos en un navegador, despliegue en Cloudflare, verificación del sitio en vivo y copia cruda a `data-archive` |
| `despues-de-publicar.yml` | Al terminar cada corrida de `observatory.yml` en `main` | Unos minutos después | Incidencias y correo; si se publicó, la suite entera sobre el sitio publicado, con un issue si algo falla ([qué puede frenar una publicación](operaciones.md#qué-puede-frenar-una-publicación)) |
| `pruebas-del-sitio.yml` | Lo llama `despues-de-publicar.yml`, si se publicó | — | La suite entera sobre el sitio publicado, en cuatro máquinas a la vez |
| `watchdog.yml` | `17 */6 * * *` | 01:17, 07:17, 13:17 y 19:17 | Lee el sitio en vivo y abre una incidencia si la publicación está vieja o rota, o si otro flujo programado falló o dejó de correr |
| `tablero-lento.yml` | `34 9 * * *` y a pedido | 04:34 | Baja los boletines que tardan más que la corrida de cada hora del tablero (hoy, el de leptospirosis) y deja sus cifras en la caché que lee `tablero.yml`. No envía nada ni usa secretos |
| `tablero.yml` | `4,19,34,49 * * * *`, por `repository_dispatch` (`enso-tablero`, el reloj de n8n) y a pedido | Minutos 4, 19, 34 y 49 de cada hora | Envía si el último envío tiene 45 minutos o más, así que con [Google](tablero/nube.md) al día calla, salvo una lectura sin enviar cada cinco horas y media. Pide cuatro turnos porque GitHub atrasa u omite muchos. Lee las fuentes externas del tablero estratégico, comprueba el contrato y envía el documento a `/api/tablero/ingesta/externo`; abre una incidencia si el tablero pasa 3 horas sin uno nuevo ([externo](tablero/externo.md)). Aparte, revisa las fuentes de «Alimentos» y guarda lo leído en `data-alimentos` ([cómo se renueva](tablero/alimentos-periodos.md#cómo-se-renueva)), y pide `observatory.yml` si el SENAMHI ya publicó un pronóstico de 24 horas que el sitio no tiene |
| `memoria-cosecha.yml` | `41 */6 * * *` | 01:41, 07:41, 13:41 y 19:41 | Cosecha larga del catálogo de Memoria de desastres; abre un PR desde una rama `bot/memoria-desastres/<inicio>` |
| `probe-sources.yml` | `17 9 * * 1` y a pedido (todas, o solo las que se escriban en «solo») | Lunes 04:17 | Mide qué fuentes responden desde Actions, el Perú y n8n y regenera `registry/sources.json`; si el registro nuevo no pasa las pruebas, lo deja en `bot/registry/main` y abre un issue; si `main` está protegida, lo deja en `bot/registry-pr/main` y abre un issue con el enlace del PR |
| `drift-audit.yml` | `43 10 * * 1` | Lunes 05:43 | Relee la última semana de `data-archive` buscando deriva de formato ([auditoria-deriva-fuentes](auditoria-deriva-fuentes.md)) |
| `tablero-prospectiva.yml` | `40 9 * * *`, `25 11 * * *`, `40 21 * * *` y `25 23 * * *`, y por `repository_dispatch` (`enso-prospectiva`, el reloj de n8n); sus pruebas, en PR | 04:40, 06:25, 16:40 y 18:25 | Baja las corridas nuevas del ECMWF, las guarda en `data-ecmwf` y envía lo que viene al tablero ([prospectiva](tablero/prospectiva.md)) |
| `estaciones.yml` | `17 1 * * *` y a pedido; sus pruebas, en PR | 20:17 | Archiva la lluvia medida del SENAMHI y la del satélite en `data-estaciones` y revisa qué pluviómetros marcan cero cuando debió llover; abre una incidencia si falla o si trae un aviso que alguien deba mirar ([estaciones-y-rios](estaciones-y-rios.md)) |
| `vigilancia-fuentes.yml` | Al terminar en `main` las corridas de `tablero.yml`, `observatory.yml` y otros seis flujos con horario, `26 * * * *` y a pedido; sus pruebas, en PR | Minutos 26 de cada hora; en la práctica, tras esas corridas | Durante 14 días, pide una vez por hora 10 fuentes que podrían mejorar el sitio y las cuatro de hoy con que se comparan, y anota lo que contestan en `data-vigilancia`. No publica nada en el sitio ([vigilancia-fuentes](vigilancia-fuentes.md)) |
| `tablero-tormentas.yml` | En PR | — | Las pruebas del cálculo de tormentas, en Linux. El cálculo no corre en GitHub: [tormentas](tormentas.md#el-reloj) |
| `tablero-tormentas-mac.yml` | En los PR que cambian el programa de tormentas o de radar | — | Las mismas pruebas y la instalación, en una Mac como la que calcula |
| `cadenas-datos.yml` | `20 */3 * * *` y a pedido | 19:20, 22:20, 01:20, 04:20, 07:20, 10:20, 13:20 y 16:20 | Pregunta a cada fuente de [«Ruta de los alimentos»](tablero/cadenas/operacion.md) si trae algo nuevo, junta lo que cambió, sella el pronóstico los lunes y deja en `data-cadenas` un documento que pasó la revisión |
| `tablero-cadenas.yml` | En PR | — | Las pruebas de «Ruta de los alimentos», con las bibliotecas que el sitio no instala |
| `tablero-nube.yml` | En PR | — | El contenedor de las lecturas de cada 15 minutos, entero y con las fuentes de verdad. Las lecturas no corren en GitHub: [nube](tablero/nube.md) |
| `tablero-dengue.yml` | `20 19 * * *` y `40 1 * * *`, y a pedido; sus pruebas, en PR | 14:20 y 20:40 | Lee la sala diaria de dengue del CDC, arma las dos listas de distritos, las sella y las guarda en `data-dengue`; abre una incidencia si la lista envejece o acierta menos que el mapa de casos ([dengue](tablero/dengue.md)) |
| `glp-senal.yml` | `45 3 * * *` y a pedido; sus pruebas, en PR | 22:45 | Toma de `data-peru` las cuentas de la lista de precios de GLP vehicular de OSINERGMIN, o la lee si no llegaron, revisa qué provincias callaron y guarda solo las cuentas en `data-glp`, y desde febrero de 2027 las de cada día. Es una señal a prueba, con su interruptor en `config/senal-glp.json` ([glp-senal](tablero/glp-senal.md)) |
| `n8n.yml` | `17 13 * * 1`, en los PR que cambian `n8n/`, el registro o el código que usa, y a pedido | Lunes 08:17 | Prueba los flujos de n8n de punta a punta con dos versiones de n8n |
| `ci.yml` | En cada pull request | — | Pruebas sin red, complejidad (`lint`) y recorridos de navegador en la imagen de Playwright |
| `revision-ia.yml` | Al abrir o actualizar un PR de Mirloct, y a pedido | — | Claude revisa el PR y comenta ([revision-ia](revision-ia.md)) |
| `capture-fixtures.yml` | A pedido y al cambiar su herramienta en ramas `claude/**` con «[medir]» en el mensaje del commit | — | Captura respuestas reales de las fuentes para las pruebas |
| `device-screens.yml` | A pedido y al cambiar su herramienta en ramas `claude/**` con «[medir]» en el mensaje del commit | — | Capturas de Noticias en los dispositivos de referencia |
| `probe-feeds.yml` | A pedido y al cambiar su herramienta en ramas `claude/**` con «[medir]» en el mensaje del commit | — | Sondea feeds candidatos (medios regionales, radios, entidades) |
| `recolector-kit.yml` | Al subir a `main` cambios del recolector, del pipeline o del registro | — | Arma y prueba el kit del recolector del Perú en Windows, macOS y Linux |
| `scrape-ladder.yml` | A pedido y al cambiar su herramienta en ramas `claude/**` con «[medir]» en el mensaje del commit | — | Prueba la escalera de extracción para fuentes sin lector |

Además, fuera de GitHub: cada noche, el recolector del Perú a las 21:00 de Lima y n8n a las 22:50; y, una vez instalados,
el cálculo de tormentas cada 15 minutos y el archivo de radar cada 5, en sus computadoras.

## Ramas con datos

El código vive en `main`. Los datos que no son código van en ramas propias, para no mezclar su historia con la del
código:

| Rama | Quién escribe | Qué guarda |
|---|---|---|
| `data-archive` | `observatory.yml` | Cada respuesta cruda de las fuentes, por día (la base del backtest y de la auditoría de deriva) |
| `data-peru` | Recolector del Perú | Las copias de las fuentes geobloqueadas y su `index.json` (sha256, hora, clase) |
| `data-ecmwf` | `tablero-prospectiva.yml` (se crea en su primera corrida) | Las corridas del ECMWF de los últimos 180 días, recortadas al Perú, para comparar cada pronóstico con lo que llovió |
| `data-estaciones` | `estaciones.yml` (se crea en su primera corrida) | La lluvia diaria de cada pluviómetro, el satélite recortado al Perú, lo que se señaló cada día y los dos documentos de [estaciones-y-rios](estaciones-y-rios.md) |
| `data-vigilancia` | `vigilancia-fuentes.yml` (se crea en su primera corrida) | Lo que contestó cada fuente en prueba, hora por hora, los campos de cada capa y el resumen con su veredicto ([vigilancia-fuentes](vigilancia-fuentes.md)) |
| `data-dengue` | `tablero-dengue.yml` (se crea en su primera corrida) | La lectura diaria de casos por distrito (de 1 a 4 casos, sin número), las listas publicadas y cada lista sellada, para compararla con lo que pasó |
| `data-glp` | `glp-senal.yml` (se crea en su primera corrida) | `senal.json`, cuántos grifos con GLP vehicular callaron por provincia y día; y, desde febrero de 2027, `cuentas.json`, cuántos registraron en dos días seguidos, que no se publica en el sitio. Ni un dato de ningún grifo ([glp-senal](tablero/glp-senal.md)) |
| `data-tablero` | El trabajo `memoria` de `tablero.yml`, cada seis horas (se crea en su primera corrida) | Lo que el robot del Tablero recuerda y ninguna fuente vuelve a publicar ([memoria entre corridas](tablero/externo.md#memoria-entre-corridas)) |
| `data-cortes-luz` | n8n de un colega ([cortes de luz](../n8n/cortes-luz/README.md)) | Los cortes de luz del OSINERGMIN, uno por fila. La lee `tablero.yml` |
| `data-combustibles` | n8n de un colega ([precios de combustible](tablero/combustibles.md)) | `precios.json`: medianas por provincia de lo que declaran los grifos a OSINERGMIN. La lee `observatory.yml`. Y `glp-noche.json`, que deja `scripts/combustibles-precios.sh`: por provincia y noche, hace cuántos días registró cada grifo con GLP. Solo cuentas, y nada del sitio las lee |
| `data-alimentos` | `tablero.yml`, trabajo `alimentos`, en los turnos que Google no cubre (se crea en su primera corrida) | Lo último que se leyó para [«Alimentos»](tablero/alimentos-periodos.md#cómo-se-renueva) y `estado.json`: cuándo se revisó cada fuente y por qué falló. La sirve la función `/data/alimentos/*`. Un commit por revisión, casi siempre de 2 kB |
| `data-cadenas` | `cadenas-datos.yml`, cada tres horas (se crea en su primera corrida) | Lo leído para [«Ruta de los alimentos»](tablero/cadenas/operacion.md), un archivo por fuente y año, lo que la fuente corrigió después, los pronósticos sellados de cada lunes, el documento y su `estado.json`. La sirve la función `/data/cadenas/*` |
| `data-n8n` | Recolector n8n | Las copias que bajó n8n y su `index.json` |
| `data-sanitario` | n8n de un colega ([datos sanitarios](../n8n/datos-sanitarios/README.md)): el flujo está apagado y la rama se crea cuando se encienda | Casos de dengue y leptospirosis hasta distrito (de 1 a 4 personas, sin número), camas e incidentes por revisar. Nada del sitio la lee todavía |
| `data-cortes-agua` | Un flujo de n8n del equipo ([cortes de agua](../n8n/cortes-agua/README.md)), una vez al día si su computadora está encendida | Los cortes de agua de la SUNASS, uno por fila, con distrito, conexiones y horas. La lee `tablero.yml` |
| `data-vias-mtc` | Un flujo de n8n del equipo ([vías](../n8n/vias-mtc/README.md)), con cada reporte del MTC | Las vías nacionales interrumpidas y restringidas, su histórico y la lista de reportes leídos. La lee `tablero.yml` |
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
| `/api/boletin/*` | Suscripción al boletín por correo | `boletin_subs`, `boletin_limits`, `boletin_flujo` | `BOLETIN_SECRET`, `BOLETIN_LIST_TOKEN`, `BOLETIN_MAIL_WEBHOOK`, `BOLETIN_MAIL_WEBHOOK_SECRET`, `RESEND_API_KEY`, `BOLETIN_FROM`, `BOLETIN_DAILY_CAP`, `SITE_URL` |
| `/api/tablero/*` | Tablero estratégico: carga de datos de cada área (`/admin/tablero.html`) y el documento que leen sus pantallas. Sin cuenta solo se leen `tormentas`, `radar` ([tormentas](tormentas.md)) y `salud`. Ver [interno](tablero/interno.md) | En su propia base, `TABLERO_DB`: `registros`, `registros_salud`, `vigentes`, `publicaciones`, `configuracion`, `sesiones`, `intentos`, `auditoria`, `vistos`, `conexiones`, `indicadores_apartados`, `cuentas`, `cuentas_historia`, `cuentas_guardia`, `invitaciones`, `actualizaciones` | `TABLERO_USERS`, `TABLERO_INGESTA_TOKEN`, `TABLERO_MODO`, `TABLERO_CIFRADO`, `TABLERO_ACCESS_EQUIPO`, `TABLERO_ACCESS_AUD` |
| `/api/qa/*` | Reportes de problemas del sitio y su consola (`/admin/reportes.html`). Apagada hasta que se configure. Ver [qa-reportes](qa-reportes.md#encenderlo) | En su propia base, `QA_DB`: `reportes`, `reporte_imagenes`, `reporte_hechos`, `avisos`, `topes` | `QA_SECRETO`, `QA_AVISOS`, `QA_PUBLICO` |

Todas menos `/api/tablero/*` y `/api/qa/*` usan el vínculo `GEO_DB` (la base D1); todas, `ASSETS` (los archivos del sitio, lo pone Pages). Sin `GEO_DB`, las
rutas de analítica responden sin hacer nada y las consolas no inician sesión.

## Dónde está cada secreto (solo los nombres)

| Dónde | Nombres |
|---|---|
| GitHub → *Settings → Secrets and variables → Actions* | Secretos: `TABLERO_INGESTA_TOKEN` (tablero), `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID` (despliegue); `ALERT_EMAILS`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD` (correo de alertas, [operaciones](operaciones.md#avisos-por-correo-a-otras-direcciones)); `BOLETIN_SECRET`, `BOLETIN_LIST_TOKEN`, `BOLETIN_MAIL_WEBHOOK`, `BOLETIN_MAIL_WEBHOOK_SECRET` (comprobar que el boletín está encendido); `RETIRADAS_CLAVE` (la lista de notas retiradas, [operaciones](operaciones.md#retirar-una-nota-a-pedido-de-una-persona)); `ENSO_LLM_EXTRACT_URL`, `ENSO_LLM_EXTRACT_TOKEN` (extractor de respaldo en n8n); `SENAMHI_API_KEY` (opcional, y hoy no va aquí: la clave de la API del SENAMHI solo vale desde las IP registradas, y se guarda en el [equipo del recolector](servidor-peru.md#clave-de-la-api-del-senamhi-opcional)); `FIRECRAWL_API_KEY` (escalera de extracción); `IDMC_CLIENT_ID` (cosecha de Memoria de desastres). En el entorno `revision-ia`, no en el repositorio: `CLAUDE_CODE_OAUTH_TOKEN` ([revisión automática de PR](revision-ia.md)). Variables: `DEPLOY_TARGET`, `CLOUDFLARE_PROJECT`, `SITE_URL`, `TORMENTAS` (con `no` detiene el cálculo de tormentas), `RADAR` (con `no` cierra el aviso de que falta el pronóstico de radar), `GEO_OVERRIDES_URL`, `ALERT_FROM`, `REVISION_IA_MODELO` (opcional) |
| Cloudflare → *enso-peru → Settings* | Vínculo `GEO_DB`; secretos `GEO_USERS`, `DOCS_GITHUB_TOKEN`, `BOLETIN_*`, `RESEND_API_KEY` |
| n8n (AWS) | Token de GitHub para `data-n8n`, Gmail OAuth2, OpenAI del colega, «Header Auth» del boletín |
| Equipo del Perú | Token de GitHub de grano fino (solo este repositorio, *Contents: Read and write*) en el archivo de configuración del recolector |
| Tablero estratégico (Cloudflare → *enso-peru → Settings*) | Vínculo `TABLERO_DB`; vínculo de servicio `RELOJ`, hacia el Worker `enso-reloj-tablero` ([pedir datos](tablero/pedir-datos.md)); secretos `TABLERO_USERS`, `TABLERO_NUBE_TOKEN` (lo hace `nube/tablero/instala.sh`), `TABLERO_TORMENTAS_TOKEN` (lo inventa la computadora que calcula las tormentas), `TABLERO_CIFRADO` (la llave de los indicadores, con copia en el gestor de contraseñas: [cifrado](tablero/cifrado.md)), `TABLERO_TORMENTAS_RESPALDO_TOKEN` (solo para el respaldo al lado de n8n) y `TABLERO_INGESTA_TOKEN` (este, el mismo valor que en GitHub Actions); variables `TABLERO_MODO`, `TABLERO_HECHOS` (`real`: los hechos externos a mano son de verdad), `TABLERO_ACCESS_EQUIPO` y `TABLERO_ACCESS_AUD` |

Nunca se guardan secretos en el repositorio ni en sus ramas de datos.

## Cómo fluye un día

1. 21:00 Lima: el recolector del Perú sube `data-peru` y pide la actualización.
2. 22:50 Lima: n8n sube `data-n8n`.
3. 23:37 Lima (y cada vez que llega un pedido): `observatory.yml` lee las fuentes directo y, si alguna no responde,
   toma la copia más reciente de `data-peru`, `data-n8n`, `data-manual` o el Internet Archive, marcándola en el sitio.
   Si todo pasa las pruebas, despliega en Cloudflare Pages y comprueba que el sitio en vivo sirve esa publicación; si
   algo falla, queda la publicación anterior.
4. 12:17 Lima: otra corrida de `observatory.yml`, para que los avisos no lleguen a tener un día.
5. Todo el día: `tablero.yml` envía al tablero lo que dicen las instituciones; `tablero-prospectiva.yml`, lo que viene, y
   `tablero-dengue.yml` guarda sus listas, que el sitio recoge en su corrida siguiente. El cálculo de tormentas llega
   cada 15 minutos, mientras un equipo que lo calcula esté encendido.
6. Cada 6 horas, `watchdog.yml` (y el vigilante de n8n) leen el sitio en vivo desde fuera. El de GitHub revisa además los
   recolectores, los otros flujos programados, el tablero y las tormentas.
7. Los lunes se mide de nuevo qué fuente responde desde dónde (`probe-sources.yml`) y se audita la deriva de formato.

Son las horas pedidas. GitHub empieza las corridas programadas con atraso, a veces de varias horas
([operaciones](operaciones.md#flujos-de-github-actions)).
