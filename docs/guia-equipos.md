# Cómo trabajar y montar cada pieza

Guía para quien se suma al proyecto y quiere trabajar igual que el equipo de PillB: órdenes en la terminal y en Google Cloud Shell, Cloudflare, GitHub, n8n
y los recolectores. Dice qué es cada pieza, cómo se monta, dónde va cada clave y cómo se conecta con las demás.

Los pasos largos ya están escritos en otra página, y aquí se enlazan. Qué corre hoy, a qué hora y en qué rama: [infraestructura](infraestructura.md).

**El repositorio es público.** Aquí van los nombres de las claves, nunca sus valores. Tampoco correos, códigos de cuenta ni direcciones de servidores.

## 1. El mapa

```mermaid
flowchart LR
  subgraph leen["Leen las fuentes"]
    PE["Computadora en el Perú"]
    N8["n8n"]
    GA["GitHub Actions"]
    GC["Google Cloud Run"]
  end
  subgraph gh["GitHub"]
    RD["Ramas data-*"]
    OB["observatory.yml<br/>arma y publica"]
  end
  subgraph cf["Cloudflare"]
    PA["Pages: el sitio"]
    FN["Functions: /api/*"]
    D1[("Bases D1")]
    WK["Worker: el reloj"]
  end
  PE --> RD
  N8 --> RD
  GA --> RD
  RD --> OB --> PA
  GA --> FN
  GC --> FN
  PE --> FN
  FN <--> D1
  PA <--> FN
  WK -- "pide una corrida" --> GA
  N8 -- "pide una corrida" --> GA
```

Un dato llega al sitio por uno de dos caminos:

| Camino | Cómo va | Cuándo conviene |
|---|---|---|
| **Por una rama `data-*`** | Un programa deja archivos en la rama, y una corrida de GitHub Actions los lee y los valida | Casi siempre. Queda historia, no gasta la base y, si algo falla, sigue el último dato bueno |
| **Por `/api/tablero/ingesta/<tipo>`** | Un programa envía el documento con su clave, y queda en D1 | Lo que cambia cada pocos minutos: lecturas del Tablero, tormentas y radar |

### Con qué clave habla cada pieza con otra

El nombre puede cambiar de un lado a otro. El valor tiene que ser el mismo en los dos.

| De → a | Para qué | Dónde está en quien llama | Dónde está en quien recibe |
|---|---|---|---|
| GitHub Actions → Cloudflare Pages | Publicar el sitio | Secretos de GitHub `CLOUDFLARE_API_TOKEN` y `CLOUDFLARE_ACCOUNT_ID` | El token se crea en el perfil de Cloudflare |
| GitHub Actions → Tablero | `externo`, `publico` y `prospectiva` | Secreto de GitHub `TABLERO_INGESTA_TOKEN` | Secreto de Cloudflare `TABLERO_INGESTA_TOKEN` |
| Google Cloud (lecturas) → Tablero | `externo`, `publico`, `alimentos` | Secret Manager de ese proyecto | Secreto de Cloudflare `TABLERO_NUBE_TOKEN` |
| Google Cloud o la Mac (tormentas) → Tablero | `tormentas`; la Mac, también `radar` | Secret Manager, y el llavero de la Mac | Secreto de Cloudflare `TABLERO_TORMENTAS_TOKEN` |
| Respaldo al lado de n8n → Tablero | `tormentas` | `.env` de ese servidor, con el nombre `TABLERO_TORMENTAS_TOKEN` | Secreto de Cloudflare `TABLERO_TORMENTAS_RESPALDO_TOKEN` |
| n8n → GitHub | Escribir `data-*` y pedir corridas | Credencial «GitHub API» de n8n | Token de GitHub, *Contents: Read and write* |
| Recolector del Perú → GitHub | Escribir `data-peru` y pedir la publicación | `.env` de la instalación | Token de GitHub, *Contents: Read and write* |
| Consola de documentos → GitHub | Escribir `data-manual` | Secreto de Cloudflare `DOCS_GITHUB_TOKEN` | Token de GitHub, *Contents: Read and write* |
| Reloj de Cloudflare → GitHub | Pedir corridas | Secreto `GITHUB_TOKEN` **del Worker**, no del sitio | Token de GitHub, *Actions: Read and write* |
| Sitio → reloj de Cloudflare | El botón «Pedir datos» | Vínculo de servicio `RELOJ`, sin clave | No tiene dirección en internet |
| n8n → sitio | Leer la lista del boletín | Credencial «Header Auth»: `Authorization` = `Bearer` y la clave | Secreto de Cloudflare `BOLETIN_LIST_TOKEN` |
| Sitio → n8n | Enviar el correo de confirmación | Secretos de Cloudflare `BOLETIN_MAIL_WEBHOOK` (la dirección) y `BOLETIN_MAIL_WEBHOOK_SECRET` | Credencial «Header Auth» `X-Enso-Secret` |

Cada programa tiene su propia clave, que abre solo lo suyo: si una se filtra, se anula sin parar a los demás.

## 2. Quién puede hacer qué

| Qué | Quién |
|---|---|
| Ramas, PR, pruebas y documentos | Cualquiera de los equipos |
| Unir a `main` | Según [INTEGRAR](process/INTEGRAR.md#1-quién-aprueba) |
| **Cuentas, papeles, secretos, tokens, bases de datos, Cloudflare y Google Cloud de producción** | Solo cambian con el sí de la persona a cargo, para ese paso. El de una PR no alcanza |
| Una tabla o una base nueva | Se pide en la [PR 234](https://github.com/PillB/observatorio-enso-peru/pull/234) antes de programar. Qué debe decir el pedido: «Si necesitas una tabla» en [las reglas del canal](https://github.com/PillB/observatorio-enso-peru/blob/claude/project-thread-rk286m/docs/tablero/canal/LEEME.md) |
| Abrir una cuenta, aceptar condiciones o poner una tarjeta | Solo la persona dueña de esa cuenta, nunca un agente |

Dos límites de GitHub para quien colabora en un repositorio personal de otra persona:

- **No puede crear un token de grano fino para este repositorio** ([GitHub](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens)). Lo crea la persona a cargo y lo entrega por un
  medio privado. No conviene reemplazarlo por un token clásico, que abre todos los repositorios de su dueño.
- **Puede crear secretos del repositorio, pero no de un entorno** como `revision-ia` ([GitHub](https://docs.github.com/actions/security-guides/using-secrets-in-github-actions)). Que GitHub lo permita no reemplaza el sí de la persona a cargo.

Para `git push` y `gh` en la computadora propia no hace falta un token: basta `gh auth login` con la cuenta propia.

## 3. La forma de trabajar

El agente prepara y comprueba. La persona corre lo que necesita su cuenta, su tarjeta o su computadora.

1. **El agente escribe el programa en el repositorio,** con sus pruebas, y no en un chat. Así se revisa y se puede repetir.
2. **Le da a la persona una sola orden para pegar.** Dice dónde va, cuánto tarda, qué debe salir y cuándo parar.
3. **La persona la corre** y devuelve lo que salió, sin claves, correos ni nombres de proyecto.
4. **El agente comprueba desde afuera** que funcionó: una dirección pública, una rama o una corrida. «Terminó sin error» no alcanza.

Una orden bien dada se ve así:

> **Dónde:** Google Cloud Shell, con la cuenta que tiene la facturación. **Tarda:** unos 15 minutos.
>
> ```bash
> d=$(mktemp -d) && git clone -q --depth 1 https://github.com/PillB/observatorio-enso-peru "$d" && bash "$d/nube/tablero/instala.sh" --estado
> ```
>
> **Debe salir:** una línea por vuelta, con `INFO`. **Pare si dice** «No se pudo», y copie esa línea sin el nombre del proyecto.

Cómo se escribe un programa que va a correr otra persona (`nube/comun.sh` es el ejemplo):

- Se puede repetir: si algo falló a la mitad, la misma orden sigue desde ahí.
- La clave la pide con `read -rsp`, que no la muestra. Nunca va dentro de la orden, porque queda en el historial.
- Crear algo nuevo pide una opción aparte, como `--nuevo`. Sin ella, actualiza lo que hay.
- Tiene `--estado` para mirar y `--quitar` para deshacer, y borrar pide escribir una palabra.
- Si falla, dice qué pasó y qué hacer.

### Dónde se corre cada cosa

| Tarea | Dónde |
|---|---|
| Editar, probar, subir una rama | Terminal de la computadora propia |
| Instalar o mirar lo de Google Cloud | [Cloud Shell](https://shell.cloud.google.com) |
| `wrangler`: el reloj, un respaldo de D1, un secreto | Terminal propia, con la cuenta de Cloudflare del sitio |
| Leer una fuente que solo responde desde el Perú | Una computadora en el Perú |
| Publicar el sitio | GitHub Actions, `observatory.yml`. Nunca a mano desde una computadora: se salta las pruebas y puede dejar el sitio sin sus funciones |

## 4. La computadora

| Programa | Versión | Para qué |
|---|---|---|
| Git | Reciente. En Windows, [Git for Windows](https://git-scm.com/download/win), que trae **Git Bash** | Todo |
| Python | 3.12, como las pruebas de GitHub | Lectores y pruebas |
| Node | 22 o más | Pantallas, funciones y flujos de n8n |
| [GitHub CLI](https://cli.github.com) (`gh`) | Reciente | PR y corridas |
| Docker | Opcional | Probar los contenedores y n8n |

**En Windows, las órdenes de esta guía van en Git Bash,** no en `cmd` ni en PowerShell: los programas `.sh` no corren ahí.

```bash
gh auth login
git clone https://github.com/PillB/observatorio-enso-peru && cd observatorio-enso-peru
python3.12 -m venv .venv          # en Windows: py -3.12 -m venv .venv
source .venv/bin/activate         # en Windows: source .venv/Scripts/activate
pip install -r python/requirements-dev.txt
```

Las pruebas que se corren antes de una PR están en [INTEGRAR](process/INTEGRAR.md#3-preparar-la-pr).

### El Tablero en la computadora, sin tocar producción

`dev-server.mjs` corre las funciones de verdad con una base en memoria, que se borra al cerrarlo. Desde la raíz del repositorio:

```bash
(cd python && python -m tools.tablero_cuentas --out ~/claves-de-prueba --cuenta prueba1=admin)
export TABLERO_USERS="$(cat ~/claves-de-prueba/TABLERO_USERS.json)" TABLERO_MODO=demo
export TABLERO_INGESTA_TOKEN="$(openssl rand -hex 32)"
node python/tests/js/dev-server.mjs --site public --port 8788
```

La consola queda en `http://localhost:8788/admin/tablero.html`, con la cuenta `prueba1` y la contraseña que está en esa carpeta. `http://localhost:8788/api/tablero/salud` debe decir `"configurado":true`.

Para probar con la D1 local de Cloudflare, que sí se conserva:

```bash
npx wrangler@4.177.0 pages dev public --d1 TABLERO_DB --compatibility-date 2026-12-01
```

Las claves de prueba van en un archivo `.dev.vars`, una por línea (`TABLERO_MODO="demo"`). Git no lo sube. Nunca van ahí las de producción.

## 5. Las claves

**Crear una.** Al azar, de 32 caracteres o más. Esta orden la deja en el portapapeles sin mostrarla:

| Sistema | Orden |
|---|---|
| macOS | `openssl rand -hex 32 \| tr -d '\n' \| pbcopy` |
| Windows, en Git Bash | `openssl rand -hex 32 \| tr -d '\n' \| clip` |

Las contraseñas de las consolas no se inventan: las hacen `tools.geo_users` y `tools.tablero_cuentas`.

**Ponerla en GitHub.** La orden la pide y no la muestra:

```bash
gh secret set TABLERO_INGESTA_TOKEN --repo PillB/observatorio-enso-peru
```

**Ponerla en Cloudflare.** En el panel, *Workers & Pages → enso-peru → Settings → Variables and Secrets → Production → Add*, tipo *Secret*. O en la terminal, que también la pide:

```bash
npx wrangler@4.177.0 login
npx wrangler@4.177.0 pages secret put TABLERO_INGESTA_TOKEN --project-name enso-peru
npx wrangler@4.177.0 pages secret list --project-name enso-peru     # solo los nombres
```

**En Cloudflare, un secreto o un vínculo vale desde la publicación siguiente.** Hasta entonces el sitio responde como si no estuviera. Para no esperar la corrida diaria:

```bash
gh workflow run observatory.yml --repo PillB/observatorio-enso-peru --ref main
```

Antes de lanzarla, mirar que no haya una en curso y que nadie haya pedido en la PR 234 dejar `main` quieta.

**Reglas**

- Una clave no va en un comentario, una PR, un chat, una captura ni un archivo del repositorio. Se entrega por un medio privado, a una sola persona.
- Cada clave se anota con su fecha de vencimiento y con los dos lugares donde está.
- **Para cambiar una que recibe Cloudflare:** ponerla ahí, publicar, y después ponerla en quien llama. Entre una cosa y otra ese envío falla, y es normal.
- **Para cambiar un token de GitHub:** crear el nuevo, ponerlo donde se usa, comprobar una corrida y recién ahí borrar el viejo.
- **Las cuatro de `BOLETIN_*` que también están en GitHub** se copian a Cloudflare en cada publicación. Si se cambian solo en Cloudflare, vuelve la anterior.
- **Si se vio donde no debía, se anula y se crea otra.** Borrar el mensaje no alcanza. Se avisa a la persona a cargo.

### Dónde va cada una

| Lugar | Secretos | Variables |
|---|---|---|
| **GitHub**, *Settings → Secrets and variables → Actions* | Publicar: `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`. Tablero: `TABLERO_INGESTA_TOKEN`. Correo de avisos: `ALERT_EMAILS`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`. Notas retiradas: `RETIRADAS_CLAVE`. Imágenes de radar, opcional: `ENSO_DRIVE_URL`, `ENSO_DRIVE_CLAVE_LEE` ([cómo se ponen](drive.md#de-drive-a-github)). Boletín, los mismos valores de Cloudflare: `BOLETIN_SECRET`, `BOLETIN_LIST_TOKEN`, `BOLETIN_MAIL_WEBHOOK`, `BOLETIN_MAIL_WEBHOOK_SECRET`. Opcionales: `ENSO_LLM_EXTRACT_URL`, `ENSO_LLM_EXTRACT_TOKEN`, `FIRECRAWL_API_KEY`, `IDMC_CLIENT_ID` | `DEPLOY_TARGET`, `CLOUDFLARE_PROJECT`, `SITE_URL`, `GEO_OVERRIDES_URL`, `ALERT_FROM`, `TORMENTAS`, `RADAR`, `REVISION_IA_MODELO` |
| **GitHub**, entorno `revision-ia` | `CLAUDE_CODE_OAUTH_TOKEN` | — |
| **Cloudflare**, proyecto `enso-peru` | Consolas: `GEO_USERS`, `TABLERO_USERS`, `DOCS_GITHUB_TOKEN`. Ingesta: `TABLERO_INGESTA_TOKEN`, `TABLERO_NUBE_TOKEN`, `TABLERO_TORMENTAS_TOKEN`, `TABLERO_TORMENTAS_RESPALDO_TOKEN`. Cifrado: `TABLERO_CIFRADO`. Boletín: `BOLETIN_SECRET`, `BOLETIN_LIST_TOKEN`, `BOLETIN_MAIL_WEBHOOK`, `BOLETIN_MAIL_WEBHOOK_SECRET`, o `RESEND_API_KEY`. Reportes: `QA_SECRETO`, `QA_AVISOS` | `TABLERO_MODO`, `TABLERO_HECHOS`, `TABLERO_ACCESS_EQUIPO`, `TABLERO_ACCESS_AUD`, `QA_PUBLICO`, `DOCS_GITHUB_REPO`, `DOCS_UPLOAD_ROLES`, `BOLETIN_FROM`, `BOLETIN_DAILY_CAP`, `SITE_URL` |
| **Cloudflare**, Worker `enso-reloj-tablero` | `GITHUB_TOKEN` | `ACTIVO`, en `wrangler.toml` |
| **Google Secret Manager** | `clave-del-tablero`, uno en cada proyecto. Lo crea el instalador | — |
| **n8n**, *Credentials* | GitHub API, Gmail (OAuth2), «Header Auth» del boletín y, si se usa un modelo, la suya | En el nodo «Configuración» de cada flujo |
| **Recolector del Perú**, `.env` de la instalación | El token de GitHub; opcional, `SENAMHI_API_KEY` | — |

El secreto `GITHUB_TOKEN` que usan los flujos de GitHub Actions lo pone GitHub solo.

## 6. Cloudflare

Tres piezas: el sitio y sus funciones (**Pages**, proyecto `enso-peru`), las bases (**D1**) y el reloj (**Worker**).

**El sitio.** Lo publica `observatory.yml` al unir algo a `main` y dos veces al día. El token que usa tiene un solo permiso, *Cloudflare Pages · Edit*. Montarlo desde cero: [despliegue-cloudflare](despliegue-cloudflare.md#pasos-una-sola-vez).

**Las funciones.** `functions/api/<ruta>/[[path]].js` es la puerta, y la lógica está en `functions/_lib/`. Se publican con el sitio. Leen sus claves y bases de `env`, por el nombre exacto del secreto o del vínculo.

**Las bases D1**

| Vínculo | Base | Qué guarda | Montarla |
|---|---|---|---|
| `GEO_DB` | `enso-geo` | Consola de lugares, documentos, boletín y contadores de uso | [Pasos](georreferenciacion.md#puesta-en-marcha-en-cloudflare-una-sola-vez) |
| `TABLERO_DB` | `enso-tablero` | Tablero: documentos, cuentas e indicadores | [Pasos](tablero/interno.md#puesta-en-marcha) |
| `QA_DB` | Una propia | Reportes de problemas | [Pasos](qa-reportes.md#encenderlo) |

Para una base nueva, con el pedido ya aprobado en la PR 234:

1. Crearla: *Storage & Databases → D1 SQL Database → Create*.
2. Vincularla: *Workers & Pages → enso-peru → Settings → Bindings → Add → D1 database*. El nombre del vínculo es el que el código lee en `env`.
3. Las tablas las crea el código al primer uso, con `CREATE TABLE IF NOT EXISTS`. No se escriben a mano.
4. Publicar el sitio: el vínculo vale desde ahí.
5. Sin el vínculo, la función tiene que decir que está apagada, no fallar.
6. Nombrar las tablas y el vínculo en [infraestructura](infraestructura.md) y en [despliegue-cloudflare](despliegue-cloudflare.md). Una prueba lo exige.

**No agregar un `wrangler.toml` en la raíz:** reemplazaría los vínculos del panel, y el sitio perdería sus bases.

Mirar las tablas, y sacar un respaldo:

```bash
npx wrangler@4.177.0 d1 execute enso-tablero --remote --command "SELECT name FROM sqlite_master WHERE type = 'table'"
npx wrangler@4.177.0 d1 export enso-tablero --remote --output tablero.sql
```

El respaldo trae datos internos: se guarda cifrado, fuera del repositorio. Con `--remote` se trabaja en la base de verdad: ahí no se cambia ni se borra nada sin el sí de la persona a cargo.

El plan gratuito tiene cupo diario y es de toda la cuenta: una tabla pesada puede parar otras partes del sitio. Las cuentas están en las reglas del canal.

**El reloj.** Cada 15 minutos mira si falta una lectura del Tablero y se la pide a GitHub. Se instala con `wrangler`, desde `cloudflare/reloj-tablero`: [reloj-respaldo](tablero/reloj-respaldo.md#instalarlo). Ya está encendido, y unir un cambio a `main` no lo actualiza.

## 7. GitHub

**Los tokens.** Todos de grano fino, *Only select repositories* → este repositorio, con vencimiento y uno por programa.

| Para | Permiso |
|---|---|
| n8n, recolector del Perú, consola de documentos | *Contents: Read and write*. Alcanza también para pedir una corrida |
| Reloj de Cloudflare | *Actions: Read and write* |

*Contents* deja escribir en cualquier rama sin proteger, no solo en las de datos. Por eso cada token va en un solo lugar.

**Pedir una corrida desde otro programa.** Es un `POST` a `https://api.github.com/repos/PillB/observatorio-enso-peru/dispatches` con `{"event_type": "<nombre>"}`:

| `event_type` | Qué corre |
|---|---|
| `enso-refresh` | `observatory.yml`: lee todo y publica |
| `enso-tablero` | `tablero.yml`: lecturas del Tablero |
| `enso-prospectiva` | `tablero-prospectiva.yml`: pronósticos |

**Las ramas `data-*`.** Solo datos; nunca se unen a `main`. Cada una la escribe un solo programa. La lista está en [infraestructura](infraestructura.md#ramas-con-datos).

**Un flujo nuevo de Actions** lleva permisos mínimos, plazo (`timeout-minutes`) en cada paso que sale a la red, acciones fijadas por commit, y su fila con el horario en `infraestructura.md`. GitHub atrasa los horarios, a veces horas: lo que deba ser puntual se pide desde n8n, Google o el reloj.

## 8. Google Cloud y Cloud Shell

Cloud Shell es una terminal de Google en el navegador, ya con `gcloud`, `git` y `docker`. No instala nada en la computadora.

1. Entrar a <https://console.cloud.google.com> con la cuenta que tiene la facturación y pulsar **>_** arriba a la derecha.
2. Mirar el nombre antes de `@cloudshell`: con dos cuentas abiertas en el navegador puede abrirse la otra.
3. Si pide autorizar, aceptar.
4. Pegar la orden y no cerrar la ventana hasta que termine.

Se corta a los 40 minutos sin uso. La carpeta personal guarda 5 GB y se borra a los 120 días sin entrar ([límites](https://docs.cloud.google.com/shell/docs/quotas-limits)). Por eso las órdenes bajan el repositorio cada vez, y nada importante vive solo ahí.

| Programa | Qué hace | Instalarlo |
|---|---|---|
| `nube/tablero/instala.sh` | Lecturas del Tablero y «Alimentos», cada 15 minutos | [nube](tablero/nube.md#instalarlo) |
| `nube/tormentas/instala.sh` | Pronóstico de tormentas, cada 15 minutos | [tormentas](tormentas.md#en-google-cloud-y-la-mac-de-respaldo) |

Los dos aceptan `--nuevo`, `--clave`, `--estado` y `--quitar`, y sin nada actualizan. Cada uno crea su propio proyecto, con una cuenta que corre el programa y otra que solo lo enciende, e intenta poner un aviso y un tope de gasto. El del Tablero no enciende nada sin ellos.

**Uno solo de cada uno en producción.** No usar `--nuevo` desde otra cuenta de Google si ya está instalado: quedarían dos programas enviando lo mismo.

Para llevar otro programa a Google, copiar esa forma: `nube/<nombre>/` con `Dockerfile`, `instala.sh` (que lee `nube/comun.sh`), `limpieza.json` y `prueba.sh`. Antes de encender el horario, un ensayo que lea todo y no envíe nada.

## 9. n8n

El n8n del proyecto está en AWS. Un flujo propio se prueba en un n8n local. Instalación completa de los flujos del proyecto: [n8n](n8n.md#puesta-al-día-en-una-sola-sesión).

**El flujo vive en el repositorio, no en n8n.** El código está en `n8n/lib/` y `n8n/nodes/`, y `build.mjs` arma los JSON.

1. Cambiar el código y probar: `node --test n8n/test/*.test.mjs`.
2. Armar: `node n8n/build.mjs`. Comprobar: `node n8n/build.mjs --check`.
3. Importar en n8n: *⋯ → Import → From file*. **Si el flujo ya existe, anotar antes su «Configuración» y borrar todos sus nodos.** Importar no reemplaza: deja dos copias.
4. Elegir la credencial en cada nodo que la pide. El JSON no la trae.
5. En *Settings → Error workflow*, elegir un flujo que avise. Sin eso, una falla no la ve nadie.
6. Correrlo a mano con **Execute workflow**, apuntando a una rama de prueba.
7. Activarlo: **Active** en n8n 1.x, **Publish** en 2.x.

**La credencial de GitHub:** *Credentials → Add credential → GitHub API*, servidor `https://api.github.com` y el token de grano fino que da la persona a cargo. El nombre que esperan los flujos es `GitHub ENSO (n8n)`.

**Un flujo que escribe una rama de datos** hace esto (`n8n/cortes-luz/` es un buen ejemplo):

1. Lee la rama y lo ya publicado, del mismo commit.
2. Pide a la fuente con el nombre genérico del proyecto y a ritmo bajo. Un 403 o una verificación es un alto: no se evade.
3. Comprueba que lo que llegó tiene sentido. Si no, termina en error y no publica.
4. Sube todo en un commit, con su padre y sin forzar. Con él va `estado.json`: hora, resultado y cuántas filas.
5. Falla si otra corrida publicó mientras tanto.

Un n8n en una computadora solo corre mientras está encendida. No dejar dos equipos escribiendo la misma rama: al pasar un flujo de lugar, primero se apaga en el de antes.

## 10. Los recolectores

| | En la nube | En el Perú |
|---|---|---|
| Qué lee | Lo que responde desde cualquier lugar | Lo que rechaza a los servidores de fuera: páginas del SENAMHI, ANA y otras |
| Dónde corre | Google Cloud Run, con GitHub Actions de respaldo | Una Mac, PC o Raspberry Pi con conexión peruana, sin VPN |
| Cada cuánto | 15 minutos | Cada noche a las 21:00, y al encender si se perdió una |
| Por dónde entra | Directo al Tablero, en D1 | Rama `data-peru`, y de ahí a la publicación |
| Montarlo | Sección 8 | [servidor-peru](servidor-peru.md): bajar el kit, `INSTALAR` y `VERIFICAR` |

En el Perú basta **un** recolector por rama. Para mirar si una conexión sirve, sin instalar ni subir nada:

```bash
cd python && python -m tools.peru_collector --probe
```

El archivo de radar y el respaldo de tormentas son otros dos programas, que corren en la Mac: [radar](servidor-peru.md#radar-del-senamhi-aparte-del-recolector) y [tormentas](tormentas.md#el-reloj).

Antes de decir que una fuente bloquea un lugar, probarla desde otro con el mismo nombre de programa. Las fuentes que n8n y Google no alcanzan son las que le tocan al Perú.

## 11. Conectar algo nuevo, de punta a punta

1. **Avisar en la PR 234** qué dato es, de qué fuente y dónde se vería. Si es visible, acordar el lugar ([subpestanas](tablero/subpestanas.md)).
2. **Leer las condiciones de la fuente** y guardar una respuesta real en `python/tests/fixtures/`.
3. **Elegir quién lo lee:** GitHub Actions si alcanza con una vez al día; n8n o Google si debe ser puntual; el Perú si solo responde ahí.
4. **Elegir el camino:** una rama `data-*` salvo que cambie cada pocos minutos.
5. **Escribir el lector** en `python/enso/`, que valida y guarda la fuente y la hora del dato. Sin dato dice «s/d», nunca 0.
6. **Pedir las claves que falten** a la persona a cargo: el nombre, los dos lugares donde va y el permiso exacto.
7. **Probar sin tocar producción:** rama de prueba, servidor local y datos inventados con `"demo": true`.
8. **Anotar la pieza** en [infraestructura](infraestructura.md): el flujo, la rama, la tabla y el secreto. Una prueba falla si falta.
9. **Abrir la PR**, unir según [INTEGRAR](process/INTEGRAR.md) y mirar el dato en el sitio.

## 12. Saber si todo anda

Se puede mirar sin cuenta:

| Dirección | Está bien si |
|---|---|
| <https://enso-peru.pages.dev/api/tablero/salud> | `configurado` es `true`; `horasDesdeExterno` es menor que 2 y `horasDesdeTormentas`, menor que 1 |
| <https://enso-peru.pages.dev/api/boletin/estado> | `enabled` es `true`. `flujo.visto` dice cuándo leyó la lista n8n |
| <https://enso-peru.pages.dev/data/manifest.json> | `generatedAt` tiene menos de 30 horas |
| [Corridas de GitHub](https://github.com/PillB/observatorio-enso-peru/actions) | `observatory` y `tablero` en verde |
| [Incidencias](https://github.com/PillB/observatorio-enso-peru/issues?q=is%3Aopen+label%3Aincidente-datos) | Las abre y cierra el vigilante |

| Qué se ve | Qué suele ser |
|---|---|
| 401 al enviar al Tablero | La clave no es la misma en los dos lados, se copió con un espacio, o no se publicó el sitio desde que se puso en Cloudflare |
| 503 al enviar al Tablero | En Cloudflare no hay ninguna clave para ese tipo de documento, o tiene menos de 32 caracteres |
| 403 al enviar a una dirección `<código>.enso-peru.pages.dev` | Esa es la de un despliegue. Se usa la del sitio |
| 409 al enviar al Tablero | Ya hay un documento igual o más nuevo, o es de ejemplo y el modo es `real` |
| 401 de GitHub en n8n o en el recolector | El token venció |
| 403 de GitHub al pedir una corrida | Al token le falta el permiso |
| `Credentials not found` en n8n | No se eligió la credencial en ese nodo |
| «no hay nada instalado en esta cuenta de Google» | Cloud Shell se abrió con otra cuenta |

Qué hacer con cada incidencia: [operaciones](operaciones.md).
