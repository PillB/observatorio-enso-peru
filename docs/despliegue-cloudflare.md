# Publicar el sitio en Cloudflare Pages, sin enlace al repositorio

El flujo diario (`observatory.yml`) publica el sitio en Cloudflare Pages
(<https://enso-peru.pages.dev/>); sin la variable `DEPLOY_TARGET` lo publicaría
en GitHub Pages. Con Cloudflare:

- la dirección es `https://<proyecto>.pages.dev/` (o un dominio propio), no
  `pillb.github.io/...`;
- el sitio publicado no enlaza al repositorio: el paso
  `tools/prepare_site.py --hide-repo` quita los enlaces de GitHub del pie de
  página, de «Fuentes y metodología» y de la URL canónica, y **detiene la
  publicación** si el código del sitio vuelve a mencionar el repositorio;
- las fuentes consultadas ven la dirección del sitio como contacto en el
  User-Agent, en vez del repositorio;
- el despliegue no crea «deployments» de GitHub (no se pasa `gitHubToken`).

Todo lo demás no cambia: el pipeline, las pruebas, el recolector del Perú
(ramas `data-peru` y `data-archive`), el vigilante y las incidencias siguen
en GitHub Actions. Si una prueba falla no se despliega y queda la
publicación anterior, igual que con GitHub Pages.

## Por qué Cloudflare Pages

| | Cloudflare Pages (subida directa) | Cloudflare Workers (archivos estáticos) | Netlify Free | Vercel Hobby |
|---|---|---|---|---|
| Tráfico y solicitudes de archivos estáticos | Sin límite publicado | Sin límite para archivos estáticos | Plan por créditos mensuales; al agotarlos el sitio se pausa | 100 GB/mes; solo uso no comercial |
| Despliegues | 500/mes | Sin límite práctico | Consumen créditos | 100/día |
| Archivos | 20 000 por sitio, 25 MiB cada uno | 20 000 por versión, 25 MiB cada uno | — | — |
| Necesita conectar el repositorio | No (se sube desde Actions con `wrangler`) | No | No (CLI) | No (CLI) |
| Dirección gratuita | `<proyecto>.pages.dev` | `<nombre>.<cuenta>.workers.dev` (muestra el subdominio de la cuenta) | `<sitio>.netlify.app` | `<proyecto>.vercel.app` |

El sitio tiene unos 470 archivos contando `data/` (unos 170 sin ella) y, sin `data/`, pesa unos 120 MB, casi todo
el catálogo de la Memoria de desastres (`assets/historico/`). Se despliega unas
tres veces al día y con cada fusión en `main`: 91 publicaciones entre el 28 de
noviembre y el 28 de diciembre de 2026, lejos de esos límites.
Pages se eligió porque la subida directa es un solo comando, el subdominio no
revela el nombre de la cuenta y no hay riesgo de pausa por consumo durante un
evento con mucho tráfico (justo cuando el sitio más importa). Fuentes: [límites de Pages](https://developers.cloudflare.com/pages/platform/limits/),
[subida directa desde CI](https://developers.cloudflare.com/pages/how-to/use-direct-upload-with-continuous-integration/).

## Pasos (una sola vez)

Requieren la cuenta del propietario; nada de esto se puede hacer desde el
repositorio.

1. **Cuenta de Cloudflare.** Crear una cuenta gratuita en
   <https://dash.cloudflare.com/sign-up>. Conviene usar un correo que no
   sea el del perfil público de GitHub si se busca que no se relacionen.
2. **Account ID.** En <https://dash.cloudflare.com/>, abrir *Workers &
   Pages*; el *Account ID* aparece en la columna derecha (también está en
   la URL: `dash.cloudflare.com/<account-id>/...`).
3. **Token de API.** En <https://dash.cloudflare.com/profile/api-tokens>,
   *Create Token* → *Create Custom Token*:
   - Permissions: **Account · Cloudflare Pages · Edit** (solo ese).
   - Account Resources: *Include* → la cuenta propia.
   - (Opcional) TTL sin vencimiento, o anotar la fecha para renovarlo.
   Copiar el token: se muestra una sola vez.
4. **Secretos en GitHub.** En
   <https://github.com/PillB/observatorio-enso-peru/settings/secrets/actions>
   → *New repository secret*:
   - `CLOUDFLARE_API_TOKEN` = el token del paso 3
   - `CLOUDFLARE_ACCOUNT_ID` = el ID del paso 2
5. **Variables en GitHub.** En
   <https://github.com/PillB/observatorio-enso-peru/settings/variables/actions>
   → *New repository variable*:
   - `DEPLOY_TARGET` = `cloudflare`
   - `CLOUDFLARE_PROJECT` = nombre del proyecto (opcional; por omisión
     `observatorio-enso`). Es el subdominio: `observatorio-enso.pages.dev`.
     Evite repetir el nombre exacto del repositorio si quiere que no se
     asocien por búsqueda.
   - `GEO_OVERRIDES_URL` (opcional) = de dónde lee el pipeline las
     correcciones de la consola de lugares; por omisión
     `<SITE_URL>/api/geo/overrides`. Solo hace falta si la consola vive en
     otra dirección.
6. **Primera publicación.** En
   <https://github.com/PillB/observatorio-enso-peru/actions/workflows/observatory.yml>
   → *Run workflow* (rama `main`). El flujo crea el proyecto si no existe
   y muestra un aviso con la dirección final, por ejemplo
   `https://observatorio-enso.pages.dev/`. Si el nombre ya estaba tomado,
   Cloudflare añade un sufijo (`observatorio-enso-4xk.pages.dev`).
7. **`SITE_URL`.** Guardar esa dirección (con `/` final) como variable
   `SITE_URL` en la misma página del paso 5. El vigilante la necesita: con
   `DEPLOY_TARGET=cloudflare` y sin `SITE_URL`, el vigilante falla con un
   mensaje que lo pide.
8. **Retirar GitHub Pages.** Cuando el sitio nuevo funcione, en
   <https://github.com/PillB/observatorio-enso-peru/settings/pages> usar
   *Unpublish site*. Mientras siga publicado, `pillb.github.io/observatorio-enso-peru`
   delata el repositorio. Revisar también que el campo *Website* de la
   página principal del repositorio (*About*) esté vacío.

La primera publicación en Cloudflare no encuentra la «publicación anterior»
(el sitio nuevo está vacío), así que en esa corrida no hay respaldo con
los datos del día anterior si una fuente no responde. Desde la segunda
corrida funciona como siempre.

### Dominio propio (opcional)

En Cloudflare: *Workers & Pages* → el proyecto → *Custom domains* → *Set up
a domain*. Si el dominio ya usa los DNS de Cloudflare, se configura solo;
si no, se pide un registro CNAME hacia `<proyecto>.pages.dev`. Después,
cambiar la variable `SITE_URL` al dominio nuevo.

### Volver a GitHub Pages

Borrar la variable `DEPLOY_TARGET` (o ponerla en `github-pages`) y
`SITE_URL`, y volver a activar Pages con origen *GitHub Actions* en
<https://github.com/PillB/observatorio-enso-peru/settings/pages>.

## ¿Y si el repositorio se vuelve privado?

Con Cloudflare, el sitio ya no depende de que el repositorio sea público.
Hacerlo privado oculta el código por completo, pero tiene costos en el
plan gratuito de GitHub:

| Qué | Repositorio público | Repositorio privado (GitHub Free) |
|---|---|---|
| Minutos de Actions | Sin límite | 2 000 min/mes; al agotarlos, **no corre la actualización diaria** hasta el mes siguiente |
| GitHub Pages | Gratis | No disponible (requiere plan de pago) — irrelevante con Cloudflare |
| Recolector del Perú | Token de grano fino con *Contents: write* | Igual; el token ya es privado. Nada cambia |
| Lecturas desde `raw.githubusercontent.com` u otros servicios sin token | Funcionan | Fallan: todo lector externo (por ejemplo n8n) necesita un token |

Los 2 000 minutos ya no alcanzan para la operación diaria. En diciembre de 2026
una corrida que publica usa unos 30 minutos facturables (cada trabajo se
redondea al minuto) y hay unas tres al día: más de 2 600 min/mes, sin contar el
vigilante, los cuatro flujos programados del tablero ni las pruebas de cada PR.
Recomendación: mantener el repositorio público (el sitio igual queda sin enlace
hacia él). Hacerlo privado exige antes un plan de pago o ejecutores propios.

## Pages Functions (consola de administración u otras rutas dinámicas)

El despliegue lleva, además del sitio, la carpeta `functions/` y el archivo
`wrangler.toml` de la raíz del repositorio si existen: `wrangler pages deploy`
los toma del directorio de trabajo, compila las Functions y aplica los
vínculos declarados. Para usarlos:

- `wrangler.toml` en la raíz, con `name` igual al proyecto
  (`CLOUDFLARE_PROJECT`) y `pages_build_output_dir = "./public"`; los
  vínculos van en `[[d1_databases]]` o `[[kv_namespaces]]`. Con ese archivo,
  la configuración del panel de Cloudflare deja de ser editable: el archivo
  manda.
- Las respuestas de las Functions no reciben las cabeceras de `_headers`
  (solo los archivos estáticos); cada Function debe poner las suyas.
- Desplegar Functions y vínculos solo necesita el permiso
  **Cloudflare Pages · Edit**. Crear la base D1 o el espacio KV (una vez,
  con `wrangler d1 create` o desde el panel) necesita **D1 · Edit** o
  **Workers KV Storage · Edit**; conviene hacerlo a mano y no ampliar el
  token del flujo diario.
- Las solicitudes a Functions cuentan contra el plan gratuito de Workers
  (100 000 al día); los archivos estáticos no.

Hay siete Functions, todas bajo `/api/` (`functions/api/<ruta>/[[path]].js`,
con la lógica en `functions/_lib/`). Los vínculos y secretos se cargan en
el panel: *Workers & Pages → el proyecto → Settings → Bindings* (la base
D1) y *Variables and Secrets* (los secretos y variables).

| Ruta | Para qué | Qué necesita en Cloudflare |
|---|---|---|
| `/api/geo/*` | Consola de lugares (`/admin/`): las correcciones de lugar que lee el pipeline | Base D1 `GEO_DB` y secreto `GEO_USERS`. Pasos en [georreferenciacion.md](georreferenciacion.md#puesta-en-marcha-en-cloudflare-una-sola-vez) |
| `/api/docs/*` | Consola de documentos (`/admin/documentos.html`): un administrador sube el PDF que ninguna ruta automática trae; la Function lo guarda en la rama `data-manual` y pide una actualización (`enso-refresh`) | Las cuentas de la consola de lugares y su base `GEO_DB` (tabla `uploads`); el secreto `DOCS_GITHUB_TOKEN` (token de grano fino de GitHub, solo este repositorio, *Contents: Read and write*) y, opcionales, `DOCS_GITHUB_REPO` (por omisión `PillB/observatorio-enso-peru`) y `DOCS_UPLOAD_ROLES` (por omisión `admin`). Pasos en [documentos-manuales.md](documentos-manuales.md#configurar-una-vez) |
| `/api/ab/*` | Analítica anónima de los cinco experimentos (mapa de alertas, vistas de Noticias y de la Memoria, forma del boletín y versión del sitio): suma contadores por día, experimento, versión y evento en la tabla `ab_exp` (`ab_daily` es la anterior: se lee, ya no se escribe) | La misma base `GEO_DB`; sin ella responde sin hacer nada. Resultados en `#/variantes`. Ver [mapa-alertas.md](mapa-alertas.md#analítica-anónima-y-decisión) |
| `/api/uso/*` | Medición anónima del uso por versión del sitio (A clásica, B agrupada): sesiones, visitas repetidas, veces y segundos en cada pestaña y cambios de versión, en la tabla `uso_daily`. Sin IP, cookies ni identificador | La misma base `GEO_DB`; sin ella responde sin hacer nada. La lectura (`/api/uso/stats`) pide una sesión de la consola. Tablero en `/admin/analitica.html`. Ver [analitica-uso.md](analitica-uso.md) |
| `/api/boletin/*` | Suscripción al boletín por correo (`#/boletin`): doble confirmación, preferencias (frecuencia y departamentos), baja en un clic (RFC 8058), la lista de suscritos que lee n8n para enviar y un diagnóstico para quien administra (`#/boletin?diagnostico`, con la clave de la lista: huellas de los secretos y prueba del webhook). Guarda correo, preferencias y fechas en la tabla `boletin_subs`; los topes contra abuso, en `boletin_limits` | La misma base `GEO_DB`; el secreto `BOLETIN_SECRET` (32 caracteres o más, firma los enlaces) y `BOLETIN_LIST_TOKEN` (24 o más, la clave con la que n8n lee la lista). Para enviar el correo de confirmación, o bien `BOLETIN_MAIL_WEBHOOK` y `BOLETIN_MAIL_WEBHOOK_SECRET` (el flujo de n8n que lo manda por Gmail) o bien `RESEND_API_KEY` y `BOLETIN_FROM`. Opcionales: `SITE_URL` (la dirección pública, para los enlaces) y `BOLETIN_DAILY_CAP` (correos de confirmación al día, por omisión 200; el flujo de n8n tiene su propio tope de 250, `max_dia`: por encima, hay que subir los dos). Sin `BOLETIN_SECRET` la página muestra el formulario cerrado y dice que está apagado. Ver [boletin.md](boletin.md#suscripción-por-correo) |
| `/api/tablero/*` | Tablero estratégico: cada área carga su parte en `/admin/tablero.html` y las pantallas leen un solo documento con sesión. En modo demostración solo admite datos inventados | Su **propia** base D1, con el vínculo `TABLERO_DB`; los secretos `TABLERO_USERS` (cuentas, solo hashes) y `TABLERO_INGESTA_TOKEN` (32 caracteres o más, el mismo valor que el secreto de Actions); la variable `TABLERO_MODO` (`demo`; sin ella también es `demo`). Opcionales, juntas: `TABLERO_ACCESS_EQUIPO` y `TABLERO_ACCESS_AUD` para exigir Cloudflare Access. Pasos en [tablero/interno.md](tablero/interno.md#puesta-en-marcha) |

| `/api/qa/*` | Reportes de problemas: los recibe del sitio y los muestra en `/admin/reportes.html`, con las cuentas del tablero. Apagada mientras falten `QA_DB` o `QA_SECRETO` | Su **propia** base D1, con el vínculo `QA_DB`; el secreto `QA_SECRETO` (32 caracteres o más, para los topes). Opcionales: `QA_AVISOS` (secreto: las direcciones que reciben los correos, separadas por comas) y `QA_PUBLICO` (`si` abre los reportes sin cuenta). Pasos en [qa-reportes.md](qa-reportes.md#encenderlo) |

Sin `DOCS_GITHUB_TOKEN`, la consola de documentos dice «La subida no está
configurada» y la API responde 503 al subir. Las rutas, menos la del tablero y la de los reportes, escriben en la
misma base D1, y el cupo gratuito de D1 (100 000 filas escritas al día) es
por cuenta: por eso la analítica tiene un tope de 20 000 sumas al día
(`DAILY_CAP` en `functions/_lib/ab.js`) y la medición del uso uno de 30 000
filas al día (`ROW_CAP` en `functions/_lib/uso.js`), para no dejar sin
escrituras a las consolas. `ASSETS` (los archivos del sitio, con el que las consolas leen
`data/`) lo pone Pages; no se configura.

## Referencias en el código

| Archivo | Qué usa |
|---|---|
| `.github/workflows/observatory.yml` | `DEPLOY_TARGET`, `CLOUDFLARE_PROJECT`, `SITE_URL`, `GEO_OVERRIDES_URL`, secretos `CLOUDFLARE_*` |
| `functions/_lib/geo-console.js` (`/api/geo/*`) | `GEO_DB`, `GEO_USERS`, `ASSETS` |
| `functions/_lib/doc-uploads.js` (`/api/docs/*`) | `GEO_DB`, `DOCS_GITHUB_TOKEN`, `DOCS_GITHUB_REPO`, `DOCS_UPLOAD_ROLES`, `ASSETS` |
| `functions/_lib/ab.js` (`/api/ab/*`) | `GEO_DB` (tablas `ab_exp` y `ab_daily`) |
| `functions/_lib/uso.js` (`/api/uso/*`) | `GEO_DB` (tabla `uso_daily`); `GEO_USERS` para la sesión que pide la lectura |
| `functions/_lib/boletin-subs.js` (`/api/boletin/*`) | `GEO_DB` (tablas `boletin_subs`, `boletin_limits` y `boletin_flujo`), `BOLETIN_SECRET`, `BOLETIN_LIST_TOKEN`, `BOLETIN_MAIL_WEBHOOK`, `BOLETIN_MAIL_WEBHOOK_SECRET`, `RESEND_API_KEY`, `BOLETIN_FROM`, `SITE_URL`, `BOLETIN_DAILY_CAP` |
| `functions/_lib/sesion.js` | Nada propio: recibe la base, la cookie y las cuentas de cada consola |
| `functions/_lib/tablero*.js` (`/api/tablero/*`) | `TABLERO_DB`, `RELOJ` (vínculo de servicio), `TABLERO_USERS`, `TABLERO_INGESTA_TOKEN`, `TABLERO_NUBE_TOKEN`, `TABLERO_TORMENTAS_TOKEN`, `TABLERO_TORMENTAS_RESPALDO_TOKEN`, `TABLERO_MODO`, `TABLERO_HECHOS`, `TABLERO_CIFRADO`, `TABLERO_ACCESS_EQUIPO`, `TABLERO_ACCESS_AUD`, `ASSETS` (la lista de distritos) |
| `functions/_lib/qa*.js` (`/api/qa/*`) | `QA_DB`, `QA_SECRETO`, `QA_AVISOS`, `QA_PUBLICO`; la sesión, de `TABLERO_DB`; el correo, de `BOLETIN_MAIL_WEBHOOK` y `BOLETIN_MAIL_WEBHOOK_SECRET` |
| `python/enso/geo_overrides.py` | `GEO_OVERRIDES_URL` (lo fija el flujo diario con Cloudflare) |
| `.github/workflows/watchdog.yml` | `SITE_URL`, `TORMENTAS` (con `no`, no avisa de las tormentas) |
| `python/tools/cloudflare_pages.py` | Crea el proyecto si falta y devuelve su dirección |
| `python/tools/prepare_site.py` | Reescribe la dirección pública y quita los enlaces al repositorio |
| `python/enso/fetch.py` | `ENSO_CONTACT_URL` para el User-Agent (también se puede definir en el recolector del Perú) |
