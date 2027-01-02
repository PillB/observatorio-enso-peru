# Recolector desde el Perú (mini servidor)

Las páginas del SENAMHI, su lista de avisos, la ANA y el portal del COEN
(INDECI) no responden a GitHub Actions; el portal del ENFEN y el repositorio
del IMARPE hoy sí, pero se cortaron durante semanas
(ver [catálogo de fuentes](catalogo-fuentes.md)).
El recolector (`python/tools/peru_collector.py`) corre en una computadora
en el Perú que sí llega a esas fuentes, guarda cada respuesta original y la
sube a la rama `data-peru`. La actualización diaria la usa como canal
«relay-peru»: cuando una URL no responde, toma la copia que el recolector
bajó de esa misma URL, comprueba su sha256 y su antigüedad, y la marca en
el registro de fuentes y en el sitio («vía recolector en el Perú»).

**En resumen:** crear un [token de GitHub](#1-token-de-github), descargar
el [kit](#2-descargar-el-kit) (un .zip de unos 2 MB), copiarlo a la
computadora en el Perú y hacer doble clic en `INSTALAR` y luego en
`VERIFICAR`. Funciona en Windows 10/11, macOS 12 o más reciente y Linux
(Raspberry Pi incluida).

## Cómo encaja en el día

| Hora (Lima) | Qué pasa |
|---|---|
| 21:00 | La tarea programada descarga el listado y los PDF del ENFEN (con los mismos sondeos de los números siguientes que la actualización diaria: hasta 6, y dos ausencias seguidas cortan), el listado de informes técnicos y los PDF de los dos más recientes (hasta 20 MB cada uno), las páginas de SENAMHI, ANA e IMARPE, la lista de avisos meteorológicos del SENAMHI (`servicios.senamhi.gob.pe/api/risks/weather-warnings`) y la página de su observatorio, los avisos de los últimos 5 días del GeoServer de IDESEP (capa `g_100_01:view_aviso_24horas_5dias_ultimos` y su lista de campos), el SIG del CENEPRED, los dos feeds del COEN del INDECI (emergencias y boletines: el 21-12-2026 dejaron de responder a Actions y a n8n a la vez), sus páginas anteriores hasta 72 horas atrás y la página y el PDF de hasta 80 publicaciones, el ICEN del IGP (por http: su dirección https no responde ni desde el Perú) y, del repositorio del IMARPE, las búsquedas, los paquetes de archivos y los PDF que lee el sitio; cuenta las muertes por mes y departamento en el archivo del SINADEF (Minsa), que no guarda; lee el desvío que Provías escribe para cada vía nacional cortada, y sube la copia a `data-peru`. Luego mide (sin guardarlas) las URL del registro que nadie midió todavía desde el Perú |
| 21:00 + unos minutos | Pide a GitHub la actualización del sitio en el momento (`--dispatch`) |
| 21:30 a 23:30 | Reintentos cada 30 minutos, solo si la de las 21:00 falló |
| 0:20 | En Mac y Linux, cuenta cuántos grifos registraron GLP el día que terminó ([cómo](tablero/combustibles.md#las-cuentas-de-glp-de-cada-noche)). Si la copia de las 21:00 todavía falta, es un reintento más |
| Al encender o iniciar sesión | Si esa noche no hubo copia (equipo apagado o sin internet), la recolecta en ese momento |
| 23:37 | Corrida diaria del sitio; usa la copia si la fuente sigue sin responder desde GitHub |

Al final de la corrida de las 21:00, si queda tiempo, cuenta la **lista de precios
de GLP vehicular** de OSINERGMIN (`enso/tablero/glp_equipo.py`,
[glp-senal](tablero/glp-senal.md#dos-lectores-y-su-orden)). La lista trae una
línea por grifo, con su dueño: no se guarda ni sube, solo suben cuentas por
provincia y día. En la carpeta del recolector queda `.glp-memoria.json`, con los
últimos 45 días de cada grifo bajo un código al azar que solo sirve en esa
computadora; sigue ahí al actualizar y se borra con `DESINSTALAR`. Baja como mucho
300 MB por noche ([cuánto baja](tablero/glp-senal.md#cuánto-baja-el-equipo-del-perú)). Se apaga desde GitHub,
con `"equipo": false` en `config/senal-glp.json`, sin tocar la computadora.

Si la última copia tiene más de 36 horas, la corrida diaria registra la
incidencia `relay-stale` y abre un issue. Copias de más de 7 días no se
usan. Si la rama `data-peru` no existe, el sitio funciona igual que antes.

Las páginas web de SENAMHI, ANA e IMARPE quedan guardadas para construir y
probar sus lectores; todavía no alimentan indicadores del sitio. La **lista de
avisos meteorológicos del SENAMHI** sí se usa: es el servicio de su aplicación
(`servicios.senamhi.gob.pe/api/risks/weather-warnings`), que solo responde desde
el Perú. De esta copia salen el título, el inicio, el fin y el nivel (amarillo,
naranja o rojo) de cada aviso (`enso/senamhi_api.py`,
[niveles-de-aviso](niveles-de-aviso.md)). Las zonas por distrito y día no
dependen de este equipo: salen del GeoServer del SENAMHI (capa
`g_aviso:view_aviso`, `enso/senamhi_idesep.py`), que sí responde desde Actions.
Hasta el 17 de diciembre de 2026 la lista era la tabla de
`?p=aviso-meteorologico`; ese día la página pasó a ser la aplicación
`observatorio.senamhi.gob.pe`, sin filas en el HTML, y queda como último respaldo
(`enso/senamhi_avisos.py`). Si no se lee ni la lista ni la página, la corrida
diaria anota `senamhi-avisos-unread`; si la copia es de hace más de 36 horas
(esa noche no se pudo bajar y se usa la anterior), `senamhi-avisos-stale`. El
sitio publica la copia que usó y cada nivel enlaza el aviso en el SENAMHI y esa
copia; el pie del mapa dice de cuándo es.

La capa `g_100_01:view_aviso_24horas_5dias_ultimos` se guarda con su esquema (`DescribeFeatureType`) para
saber qué campos trae, y el registro dice cuántos avisos trajo y, si el
servidor dice tener más, `truncado: N de M` (se piden hasta 1000). Sus
campos son `gid`, `nivel` (entero), `fecha`, `nro_mapa`, `descripcio`,
`recomendac`, `respons` y `geom` (multipolígono). Llegó vacía
(`totalFeatures` 0) todas las noches del 21 al 26 de octubre de 2026, y también
el 27 de diciembre, con ocho avisos en la lista: el servidor no la alimenta. No
se usa; solo se guarda para ver si vuelve a traer datos.

El repositorio institucional del IMARPE (`repositorio.imarpe.gob.pe`,
DSpace) no siempre alcanza a GitHub Actions (lo mide la sonda de cada lunes).
El recolector le pide lo mismo que
el sitio, con las mismas URL (`enso/feeds/imarpe_repo.py`), y el sitio lo
toma de la copia: las búsquedas de comunicados, informes técnicos y
boletines BS-OBP; los paquetes de archivos (`/bundles?embed=bitstreams`)
de los ítems que lee; y el PDF del paquete ORIGINAL del comunicado y del
informe técnico más recientes (los del repositorio y los números que esa
noche buscó en el ENFEN, por la búsqueda por número) y de cada boletín
BS-OBP listado que no está en el historial del kit (el sitio lee hasta dos
por noche y, tras una pausa, se pone al día en varias), hasta 20 MB cada
uno. El boletín BS-OBP no tiene otra ruta. Un PDF del repositorio con el número del comunicado o del
informe del ENFEN cumple esa meta aunque el portal no lo haya dado. El
servidor no manda su certificado intermedio: el kit lo trae
(`enso/data/ca-intermedios.pem`), y con él se miden también las URL del
registro. Si el repositorio no responde desde el Perú, se deja tras dos
URL, como cualquier servidor caído, y lo pedido queda medido como caído
desde aquí.

Un documento que pide verificación antirobots también desde el Perú no lo
baja el recolector, que no evade esas verificaciones. Cuando eso pasa con
el comunicado o el informe técnico del ENFEN, `index.json` lo dice
(`goals` y, en `goal_detail`, la URL, la clase y el estado del intento,
por ejemplo `challenge` y 403) y el sitio abre `relay-goal-missed`. La
consola de documentos del sitio acepta solo lo que el sitio pide en
`data/manual-needed.json`: el comunicado y el informe técnico del ENFEN y
el boletín BS-OBP del IMARPE. Los demás (los PDF de la DHN, los productos
del SIOFEN) todavía no tienen otra vía.

Si la corrida de las 23:30 sube después de que empezó la de las 23:37, la
actualización que pide al terminar (`--dispatch`) queda en cola: el sitio
corre sus actualizaciones de a una (`concurrency` en
`.github/workflows/observatory.yml`) y esa usa la copia nueva.

## Lo que necesita la computadora

| | |
|---|---|
| Sistema | Windows 10 u 11, macOS 12 o más reciente, o Linux (Debian, Ubuntu, Raspberry Pi OS) |
| Internet | Una conexión **en el Perú** (casa u oficina). Sin VPN hacia otro país |
| Encendida | A las 21:00, o que se encienda después: la recolección se recupera sola |
| Python 3.11+ y Git | El instalador los busca y, si faltan, los instala (winget en Windows; herramientas de Apple o Homebrew en macOS) |
| Espacio | Unos 300 MB |
| Cuenta | La del usuario habitual; no hace falta abrir puertos ni crear cuentas en la nube |

Antes de dejarla funcionando, `VERIFICAR` comprueba que las fuentes
peruanas respondan desde esa conexión: es lo único que no se puede saber
desde afuera.

## 1. Token de GitHub

Lo crea quien mantiene el sitio (la cuenta dueña del repositorio) y se lo
pasa a quien instala, por un canal privado:

1. GitHub → foto de perfil → **Settings** → **Developer settings** →
   **Personal access tokens** → **Fine-grained tokens** →
   **Generate new token**.
2. Nombre: `recolector-peru`. Vencimiento: **1 año** (anotar la fecha).
3. **Repository access** → *Only select repositories* →
   `PillB/observatorio-enso-peru`.
4. **Permissions** → **Repository permissions** → **Contents: Read and
   write**. Ningún otro permiso. Alcanza para subir a `data-peru` y para
   pedir la actualización del sitio.
5. **Generate token** y copiarlo (empieza con `github_pat_`). GitHub no lo
   vuelve a mostrar.

El token nunca se guarda en el repositorio ni aparece en los registros.
Para renovarlo: crear uno nuevo igual, ejecutar `INSTALAR` en la
computadora del recolector, responder «n» a «¿Mantenerlo?» y pegar el
nuevo; luego borrar el viejo en GitHub. La corrida diaria del sitio abre un
issue `relay-token-expiring` 21 días antes del vencimiento, y la
computadora muestra un aviso en el escritorio.

## 2. Descargar el kit

El kit tiene todo lo que la computadora necesita: el programa, sus
dependencias (`python/requirements.txt`), la configuración, los
instaladores, los lanzadores de doble clic, la verificación y este manual.

- **Última versión:** [recolector-peru.zip](https://github.com/PillB/observatorio-enso-peru/releases/download/recolector-kit/recolector-peru.zip)
  ([sha256](https://github.com/PillB/observatorio-enso-peru/releases/download/recolector-kit/recolector-peru.zip.sha256)).
  Lo publica el flujo `recolector-kit` en cada cambio de `main` que toca
  el recolector, después de probarlo en Windows, macOS y Linux. Un sistema
  que GitHub no llegó a probar porque no tenía equipos libres (desde el
  22-12-2026 pasa con macOS) no frena la versión: sus notas dicen cuál
  quedó sin probar (`python/tools/kit_gate.py`). Una prueba que corrió y
  falló sí la frena. Si el
  repositorio pasa a ser privado, este enlace pide iniciar sesión en
  GitHub: compartir el .zip directamente (`ACTUALIZAR` sigue funcionando,
  porque descarga con el token).
- **Antes de que exista esa versión** (o para una rama): en GitHub →
  Actions → `recolector-kit` → la corrida → *Artifacts* →
  `recolector-peru`; o armarlo desde el repositorio:
  `cd python && python -m tools.collector_kit --out ../dist`.

Se puede pasar a la computadora por correo, WhatsApp o USB. Para comprobar
que llegó entero, comparar su huella con el archivo `.sha256`:
`Get-FileHash recolector-peru.zip` (PowerShell) o
`shasum -a 256 recolector-peru.zip` (Terminal de macOS).

| En el kit | Para qué |
|---|---|
| `LEEME.txt` | Los pasos de esta página, en corto |
| `INSTALAR-Windows.cmd`, `INSTALAR-Mac.command` | Instalar o reinstalar (es seguro repetirlo; conserva el token) |
| `VERIFICAR-Windows.cmd`, `VERIFICAR-Mac.command` | Revisar todo y decir qué hacer con cada problema |
| `otras-acciones/` | `PROBAR-TAREA`, `RECOLECTAR-AHORA`, `ACTUALIZAR`, `DESINSTALAR` (Windows y Mac) |
| `collector/instalar.ps1`, `collector/instalar.sh` | Los instaladores que llaman los lanzadores |
| `collector/Dockerfile`, `docker-compose.yml`, `enso-collector.service`, `.timer` | Para [Docker y systemd](#otras-formas-de-correrlo) |
| `python/` | El recolector, la tarea, la verificación y `requirements.txt` |
| `config/`, `docs/servidor-peru.md`, `LICENSE` | Configuración, este manual y la licencia |
| `kit.json` | Versión y sha256 de cada archivo (la verificación detecta archivos faltantes o modificados) |

## 3. Instalar

El instalador hace seis pasos y muestra cada uno: Python, Git, archivos,
entorno de Python con sus dependencias, token y tarea programada. Al final
ejecuta la verificación y ofrece **probar la tarea programada**: la
dispara como lo hará el sistema a las 21:00, recolecta, sube una copia y
muestra el resultado. Si esa prueba da `OK`, quedó todo listo.

### Windows

1. Clic derecho en `recolector-peru.zip` → **Propiedades** → marcar
   **Desbloquear** → Aceptar. Después, clic derecho → **Extraer todo**.
2. Doble clic en `INSTALAR-Windows.cmd`. Si aparece «Windows protegió su
   PC»: **Más información** → **Ejecutar de todas formas**.
3. Si falta Python o Git, responder `S`: se instalan con winget (Windows
   puede pedir permiso).
4. Pegar el token cuando lo pida (clic derecho o Ctrl+V; no se ve) y Enter.
5. Responder `S` a «¿Probar ahora la tarea programada?».

Queda instalado en `%LOCALAPPDATA%\ObservatorioENSO\recolector`, con
accesos en el menú Inicio → **Observatorio ENSO** (Verificar, Probar la
tarea, Recolectar ahora, Registro, Actualizar, Desinstalar).

**Sin sesión iniciada:** de forma normal la tarea corre cuando el usuario
tiene la sesión iniciada (aunque la pantalla esté bloqueada). Para que
corra también después de un reinicio sin que nadie inicie sesión (por
ejemplo, tras las actualizaciones de Windows), ejecutar `INSTALAR` con
clic derecho → **Ejecutar como administrador**, desde la cuenta de uso
habitual. No usar otra cuenta de administrador: la instalación quedaría en
el perfil de esa otra cuenta.

### macOS

1. Doble clic en `recolector-peru.zip` para descomprimirlo.
2. Abrir **Terminal**, escribir `bash` y un espacio, arrastrar
   `INSTALAR-Mac.command` a la ventana y presionar Enter. (El doble clic
   también funciona; si macOS dice que no puede comprobar el desarrollador:
   **Ajustes del Sistema → Privacidad y seguridad → Abrir igualmente**.)
3. Si aparece la instalación de las «herramientas de línea de comandos»
   (trae Git), aceptarla y, cuando termine, repetir el paso 2.
4. Si falta Python 3.11+, el instalador lo instala con Homebrew o abre la
   página de python.org: instalar el paquete y repetir el paso 2.
5. Pegar el token (Cmd+V; no se ve) y Enter. Responder `S` a la prueba.

Queda instalado en `~/Library/Application Support/ObservatorioENSO/recolector`
con un agente de launchd (`io.github.pillb.observatorio-enso.recolector`).
macOS puede avisar «Se añadió un ítem en segundo plano (python)»: es esta
tarea. Para revisar después: doble clic en `VERIFICAR-Mac.command`.

En una MacBook, la tarea no corre con la tapa cerrada sin corriente; corre
al despertar. Para un horario fijo, en **Ajustes del Sistema → Batería →
Opciones** activar «Evitar el reposo automático con el adaptador de
corriente», o programar el encendido: `sudo pmset repeat wakeorpoweron MTWRFSU 20:55:00`.

### Linux o Raspberry Pi

```bash
unzip recolector-peru.zip && bash recolector-peru/collector/instalar.sh
```

Queda en `~/.local/share/observatorio-enso/recolector` con líneas en el
`crontab` del usuario (marcadas `observatorio-enso-recolector`), incluida
una al encender (`@reboot`). Si faltan Python o el módulo venv:
`sudo apt install git python3 python3-venv`. Si dice «no se pudo leer el
crontab», el usuario no tiene permiso para usar cron (`/etc/cron.allow` o
`/etc/cron.deny`): el instalador no toca el crontab ni, al desinstalar,
borra la carpeta hasta que `crontab -l` funcione.

### Opciones

Los lanzadores llaman a `collector/instalar.ps1` (Windows) o
`collector/instalar.sh` (macOS y Linux), que aceptan:

| Windows | macOS y Linux | Qué hace |
|---|---|---|
| *(ninguna)* | *(ninguna)* | Instalar o reinstalar |
| `-Verificar` | `--verificar` | Solo verificar |
| `-ProbarTarea` | `--probar-tarea` | Verificar y disparar la tarea programada (sube una copia real) |
| `-RecolectarAhora` | `--recolectar-ahora` | Recolectar y subir ahora, mostrando el avance |
| `-Actualizar` | `--actualizar` | Descargar la última versión del kit, comprobar su sha256 e instalarla conservando el token |
| `-Desinstalar` | `--desinstalar` | Quitar la tarea y la carpeta de instalación (la tarea es una por usuario: si es de otra instalación que sigue en el equipo, no se toca) |
| `-Token github_pat_...` | `--token github_pat_...` | Dar el token sin preguntarlo (queda en el historial de la terminal: preferir que lo pida) |
| `-Destino CARPETA` | `--destino CARPETA` | Otra carpeta de instalación: nueva o vacía, porque `DESINSTALAR` la borra entera (una carpeta con otros archivos se rechaza) |
| `-Hora 21:00` | `--hora 21:00` | Otra hora de Lima para la recolección |
| `-SinTarea`, `-SinVerificar`, `-NoInteractivo` | `--sin-tarea`, `--sin-verificar`, `--no-interactivo` | Para instalaciones automáticas |
| `-Solo a,b`, `-Omitir a,b` | `--solo a,b`, `--omitir a,b` | Elegir comprobaciones de la verificación |

Ejemplo en PowerShell: `powershell -ExecutionPolicy Bypass -File collector\instalar.ps1 -ProbarTarea`.

## 4. Verificar

`VERIFICAR` revisa todo lo que la recolección necesita y, para cada
problema, dice qué hacer. Cada línea empieza con `OK`, `AVISO` (funciona,
pero conviene revisar), `FALLA` (no va a funcionar) o `INFO`. El informe
queda en la carpeta `logs` de la instalación
(`verificacion-AAAAMMDD-HHMMSS.txt`) para enviarlo a quien mantiene el
sitio; nunca incluye el token.

| Comprobación | Qué revisa |
|---|---|
| `python` | Python 3.11 o más reciente, dentro del entorno de la instalación |
| `dependencias` | httpx, PyYAML, pypdf y, en Windows y macOS, truststore |
| `zona-horaria` | Datos de America/Lima; avisa si el equipo usa otra zona |
| `codigo` | El recolector carga y cada archivo coincide con `kit.json` |
| `git` | Git instalado y respondiendo |
| `internet` | GitHub responde, sin portal cautivo ni reloj desfasado; antigüedad de la última copia en `data-peru` |
| `token` | Presente, aceptado por GitHub, fecha de vencimiento, archivo `.env` privado |
| `escritura` | El token puede subir al repositorio (`git push --dry-run`: no sube nada) |
| `fuentes` | ENFEN, SENAMHI, ANA e IMARPE responden desde esta conexión. Lo que su robots.txt no permite sale con `--` y no se cuenta: no es una falla del equipo |
| `tarea` | La tarea programada existe, está habilitada y apunta a esta instalación |
| `ultima-corrida` | Resultado de la última recolección y fallas seguidas |
| `disco` | Espacio libre |

`PROBAR-TAREA` (o `-ProbarTarea` / `--probar-tarea`) agrega la prueba de
punta a punta: dispara la tarea programada con el mismo entorno que tendrá
a las 21:00 (sin consola, sin las variables de la terminal), espera hasta
15 minutos y muestra si recolectó y subió. No pide la actualización del
sitio. Es la prueba que detecta los problemas que solo aparecen cuando
nadie está mirando.

## Cómo funciona cada día

- **La tarea** corre `python -m tools.collector_service --programado`. En
  Windows es el Programador de tareas (con `pythonw.exe`, sin ventana; se
  despierta el equipo si está suspendido y recupera la corrida perdida al
  encender); en macOS, el agente de launchd (al despertar y al iniciar
  sesión); en Linux, cron.
- **Una copia por noche:** cada disparo comprueba en `estado.json` si ya
  hay copia de las 21:00 de hoy (hora de Lima, aunque el equipo tenga otra
  zona). Si la hay, termina sin hacer nada; si no, recolecta. Así los
  reintentos y la recuperación al encender no repiten trabajo.
- **Antes de recolectar** comprueba el token con GitHub y anota su
  vencimiento. **Después**, si ninguna fuente respondió, sube solo el
  latido (abajo): la última copia buena se conserva en `data-peru`.
- **Qué cuenta como respuesta:** cada respuesta pasa por el mismo
  clasificador que usan GitHub Actions y n8n (`enso.reach.classify`). Una
  página de verificación antirobots (Cloudflare, CAPTCHA) no se guarda
  ni se intenta evadir. Tampoco se guarda una respuesta con otro formato
  que el que el registro espera (`expect`): por ejemplo, una página HTML
  donde debía llegar un PDF o un JSON, que suele ser una página de error
  servida con 200. Tampoco un mensaje de error que llega con 200, como los
  de los servidores de mapas (`{"error": …}` o `ServiceExceptionReport`), ni
  un JSON o un XML cortado: el latido dice qué error fue, y queda la copia
  buena anterior con su fecha. Una capa sin elementos sí se guarda, porque
  puede no haber ningún aviso. Si la URL principal de una fuente del registro no
  sirve, se prueban sus alternativas (`alt_urls`), en orden.
- **Si una fuente falla esta noche,** se conserva su última copia buena
  de las 72 horas anteriores (contadas desde que se bajó), marcada
  `carried: true`, con su fecha original y lo que pasó esta noche en
  `last_attempt`. Es la misma regla que n8n. El sitio la usa con esa
  fecha. No se conserva si otra URL de la misma fuente respondió esta
  noche, ni si robots.txt ya no la permite. Las 72 horas rigen cuando la
  corrida sube una copia nueva (respondió al menos una fuente). Si no
  respondió ninguna, la corrida no toca la copia anterior: sube solo el
  latido, la copia queda con su fecha y el sitio la usa hasta 7 días;
  así `collected_at` no se renueva y, tras 36 horas sin respuestas, se
  abre el aviso `relay-sources-down`.
- **Plazo:** un servidor que no contesta recibe un solo intento por URL
  desde su primer fallo y se deja para la noche siguiente tras el
  segundo. Pasados 25 minutos (`ENSO_COLLECT_BUDGET_MIN` en `.env`) no
  se pide nada más. Así, aunque todas las fuentes estén caídas, la
  corrida termina y sube el latido antes del corte de los 45 minutos.
- **robots.txt:** el equipo lee el robots.txt de cada servidor una vez
  por corrida (RFC 9309, `enso.reach.Robots`) y no pide una ruta que
  prohíba, ni sigue una redirección hacia una: cada salto pasa por el
  robots.txt de su servidor (`enso.reach.get_checked`). Queda anotada
  con la clase `robots`; el registro la marca `robots-disallowed` y nadie
  la pide. Lo de la lista base que el registro ya marca así se vuelve a
  comparar cada noche con el robots.txt actual y se pide solo si ahora lo
  permite; `index.json` anota el resultado en `robots_recheck`
  (`prohibida`, `sin respuesta` o `permitida`), así un cambio del
  servidor llega al registro. Si robots.txt no responde (sin conexión,
  sin respuesta en 15 segundos, un 429, un error 5xx o una verificación
  antirobots en su lugar), esa noche no se pide nada a ese servidor: cada
  URL queda anotada como `robots-sin-respuesta` con la clase del intento
  (`timeout`, `challenge`…), que cuenta como medición desde el Perú, y se
  conserva su última copia buena. Un robots.txt que no existe o no se
  deja leer (cualquier 4xx salvo el 429) o que es una página HTML (un «no
  encontrado» servido con 200, o una redirección a la portada, como el de
  INDECI) no tiene reglas: se permite todo. Los servidores de entidades
  públicas del Perú (`.gob.pe`, `.mil.pe`, `enso.reach.public_peru`) son
  la excepción: su información es pública, así que se piden aunque su
  robots.txt prohíba la ruta o no responda, con una pausa antes de cada
  pedido y cada salto: su `Crawl-delay`, entre 1 y 30 segundos (1 si no
  lo fija). Una verificación antirobots nunca se evade: en lugar de su
  robots.txt, no se pide nada a ese servidor; en lugar de la página, se
  anota y no se guarda. `VERIFICAR` aplica las mismas reglas, también a
  las redirecciones.
- **Lo que sube:** `index.json` (cada URL con su estado, clase, formato,
  tamaño, hora y sha256; qué registro de fuentes usó, de dónde y de qué
  fecha; las mediciones de las URL del registro en `probes`; y un
  diagnóstico del equipo: versión del kit, sistema, Python, Git, fallas
  previas, vencimiento del token), los archivos originales en `files/` y
  `heartbeat.json`. Se puede ver en GitHub, rama `data-peru`. Esa rama es
  pública: el nombre de la computadora no se sube, porque suele llevar el
  de la persona que la usa.
- **Mediciones para el registro:** al final de cada corrida, si quedan al
  menos 3 minutos del plazo, el equipo mide hasta 60 URL del registro con
  estado `unknown`, `suspected-geoblock` o `down`, con el mismo código que
  mide desde GitHub (`tools/probe_sources.py`). No las guarda. La sonda
  semanal de GitHub (los lunes) las lee de `index.json`: si responden desde el Perú y no desde
  EE. UU., pasan a `peru-server` y las recolecta este equipo; si no
  responden desde ningún lado, quedan `down`. `ENSO_PERU_PROBES=0` en
  `.env` lo desactiva.
- **El latido** (`heartbeat.json`) se sube en cada corrida que llega a
  GitHub, aunque ninguna fuente responda: hora, resultado (`ok` o
  `sin-fuentes`), cuántas fuentes respondieron, cuáles fallaron y por qué,
  cuántas copias se conservaron (`carried`), qué registro de fuentes usó
  (`registry`: `github` o `kit`, su fecha y, si no pudo leer el de
  GitHub, el motivo) y el resultado de las mediciones (`probes`).
  Con él el sitio distingue «el equipo no corre» (latido viejo:
  `relay-stale`) de «las instituciones no responden ni desde el Perú»
  (latido reciente: `relay-sources-down`).
- **Protecciones:** un candado impide dos corridas a la vez (el de una
  corrida que ya no está, porque se apagó el equipo o se reinstaló, se
  descarta enseguida); una corrida colgada se corta a los 45 minutos; git
  corre sin ventanas de contraseña ni ayudantes de credenciales (el token no termina en el Llavero ni en el
  Administrador de credenciales) y corta una subida trabada.
- **Registro:** `logs/recolector.log` (rota a los 2 MB y guarda 5),
  `estado.json` (último intento, resultado, motivo y qué hacer),
  `logs/launchd.log` (macOS) o `logs/cron.log` (Linux) para errores de
  arranque, y `logs/instalacion-*.txt`.

## Alarmas

| Dónde | Cuándo | Qué hacer |
|---|---|---|
| Escritorio de la computadora | Dos fallas seguidas (un aviso por día) | Abrir `VERIFICAR` y seguir las indicaciones |
| Escritorio de la computadora | El token vence en menos de 21 días | [Renovar el token](#1-token-de-github) |
| Issue `relay-stale` en GitHub | La última copia y el último latido tienen más de 36 horas: el equipo no está corriendo | Pedir que ejecuten `VERIFICAR` y envíen el informe |
| Issue `relay-sources-down` en GitHub | El equipo funciona, pero hace más de 36 horas que ninguna fuente peruana le responde | Nada en el equipo: son SENAMHI, ANA, IMARPE o el ENFEN. `heartbeat.json` dice qué respondió cada una. El sitio usa la última copia buena hasta 7 días |
| Issue `relay-token-expiring` en GitHub | El token vence en menos de 21 días | Renovarlo y ejecutar `INSTALAR` con el nuevo |
| Issue `relay-missing` en GitHub | `data-peru` no existe todavía, o existe pero su `index.json` no se puede leer | Ver la última subida del recolector |

Los issues se cierran solos cuando el problema desaparece
([operaciones](operaciones.md)).

## Si algo falla

Primero, `VERIFICAR`: casi todos los problemas aparecen ahí con su
solución. Los más frecuentes:

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| `fuentes`: ninguna responde | La conexión no está en el Perú, hay una VPN o las fuentes bloquean esa red | Probar otra conexión en el Perú; desactivar la VPN |
| `fuentes`: el ENFEN no responde, el resto sí | Caída momentánea del ENFEN | Repetir más tarde |
| `token`: GitHub lo rechazó | Vencido, revocado o mal copiado | Crear uno nuevo y ejecutar `INSTALAR` |
| `escritura`: sin permiso | Al token le falta *Contents: Read and write* o el repositorio | Editar el token en GitHub |
| Errores de certificado (`CERTIFICATE_VERIFY_FAILED`, `SSL`) | Fecha y hora del equipo mal, o un antivirus/proxy que inspecciona HTTPS | Activar la hora automática; ejecutar `INSTALAR` otra vez (instala truststore). En Windows, si falla solo la subida: `git config --global http.sslBackend schannel` |
| `internet`: respuesta inesperada | Portal de acceso (wifi de hotel u oficina) o proxy | Abrir un navegador, aceptar el portal y repetir |
| `tarea`: no hay tarea, o apunta a una carpeta que no existe | Se instaló con `-SinTarea`, o se movió la carpeta | Ejecutar `INSTALAR` |
| `PROBAR-TAREA`: la tarea no arrancó (Windows) | Sin sesión iniciada, o la tarea quedó deshabilitada | Ejecutar `INSTALAR` como administrador (ver [Windows](#windows)) |
| `PROBAR-TAREA`: la tarea no arrancó (macOS) | El agente no se cargó (por ejemplo, instalado por SSH) | Ejecutar `INSTALAR` con la sesión gráfica iniciada |
| `PROBAR-TAREA` falla pero `RECOLECTAR-AHORA` funciona | La tarea no ve el proxy o los certificados de la terminal | Ejecutar `INSTALAR` desde esa misma terminal (los copia a `.env`) |
| «Windows protegió su PC» | Archivo descargado de internet | **Más información → Ejecutar de todas formas**, o desbloquear el .zip antes de extraer |
| macOS: «no se puede abrir» | Archivo descargado de internet | Usar el método de Terminal (`bash` + arrastrar el archivo) |
| Linux: «Falta el módulo venv» | Debian y Ubuntu lo separan | `sudo apt install python3-venv` |
| `zona-horaria`: el equipo no usa la hora de Lima | Equipo con otra zona | Funciona igual; si la zona cambia de horario (verano), ejecutar `INSTALAR` otra vez |
| `ultima-corrida`: «ya hay una recolección en curso» | Otra corrida está trabajando | Esperar |
| `ultima-corrida`: «la última recolección se cortó antes de terminar» | Se apagó el equipo o se reinstaló durante la recolección | Nada: se reintenta en la próxima hora programada |
| Dos computadoras recolectando | Ambas suben; gana la última y la otra reintenta | Dejar una sola instalada |

Si sigue sin funcionar, enviar a quien mantiene el sitio el último
`logs/verificacion-*.txt` y `logs/recolector.log`.

## Mantenimiento

- **Actualizar:** `otras-acciones/ACTUALIZAR` descarga la última versión
  del kit, comprueba su sha256, que cada programa sea el de un commit de la
  rama principal y que no falte ninguno (`kit_origin.py` de la instalación
  que ya está), y la instala conservando el token. `kit.json` y
  `registry/sources.json` se arman al publicar: son datos y no se comparan,
  salvo la versión y la fecha, que son las que GitHub da de ese commit.
  Si GitHub no responde, algo no coincide o el kit es más viejo que el
  instalado, no instala nada y el recolector sigue como estaba. También
  se puede descargar el .zip nuevo y ejecutar `INSTALAR`, que no hace esa
  comprobación. Es el camino de vuelta a una versión anterior, y el que
  queda si una instalación se cortó a la mitad o si el kit cambió de
  composición y la instalada no lo sabe: un programa que deja de ir en el
  kit y sigue en el repositorio, otro archivo armado al publicar, otra
  carpeta. La corrida que publica el kit avisa cuando pasa
  («El kit publicado no aceptaría este»). Cada kit anota
  en `index.json` y en el latido lo que sabe recolectar (`contract`, un
  número); cuando el sitio pasa a necesitar algo que solo baja un kit
  nuevo, sube el mínimo (`MIN_COLLECTOR_CONTRACT` en
  `enso/observatory.py`) y la corrida diaria abre `relay-kit-outdated`
  hasta que se ejecute `ACTUALIZAR` en el equipo.
- **Actualizar, paso a paso en la Mac.** De día, para no cruzarse con la corrida de las 21:00.
  1. En Finder, menú **Ir → Ir a la carpeta…**, pegue `~/Library/Application Support/ObservatorioENSO/recolector` y abra
     `otras-acciones`. Haga doble clic en **ACTUALIZAR-Mac**.
  2. Se abre una ventana negra con seis pasos y una verificación. Terminó bien si dice **«Instalación terminada.»**. Si algo falla lo dice
     en rojo, no instala nada y el recolector sigue como estaba.
  3. Para comprobarlo sin esperar a la noche, haga doble clic en **RECOLECTAR-AHORA-Mac**: baja y sube una copia real en unos minutos.

  **Para volver a la versión anterior:** en GitHub, **Actions → `recolector-kit`**, abra la última corrida de `main` con fecha anterior a su
  actualización y baje **recolector-peru** de *Artifacts* (hay que haber entrado a GitHub). Descomprímalo y haga doble clic en su **INSTALAR-Mac**. Si la Mac no
  lo abre, clic derecho y **Abrir**. Conserva el token y la hora. No use una copia de la carpeta instalada: trae el token y se reinstala
  sobre sí misma.
- **Renovar el token:** ver [Token de GitHub](#1-token-de-github).
- **Cambiar de computadora:** `DESINSTALAR` en la vieja (quita la tarea y
  el token) e `INSTALAR` en la nueva.
- **Fuentes:** el equipo baja la lista base (`SOURCES` en
  `peru_collector.py`) más las URL del registro
  (`registry/sources.json`) con el canal `peru-server`, que son las
  geobloqueadas: solo las que no responden desde fuera del Perú pasan por
  este equipo. El canal es por URL (`by_url`): de una fuente con réplicas,
  el equipo baja solo las que no responden a EE. UU. (por ejemplo, el
  portal del ENFEN, no su réplica en la DHN). Lee el registro de GitHub en cada corrida (con el token),
  así que un cambio en el registro llega sin reinstalar; si GitHub no
  responde, usa la copia del kit y lo anota (en `logs/recolector.log`,
  `index.json` y el latido, con el motivo y la fecha de la copia; avisa
  si tiene más de 14 días). El kit lleva el registro regenerado con el
  código de su versión. Una regla `follow` baja además los
  documentos enlazados (por ejemplo, los PDF de un listado), hasta `max`;
  con `template`, arma el enlace con lo capturado (`{1}`), y con
  `order: "desc"` toma primero los de número mayor. Desde el kit 3, la
  lista de escenarios de riesgo por lluvias del SIGRID está en la lista fija
  (grupo `cenepred`) con su regla (`FIXED_FOLLOW`): el equipo baja la lista y
  el ZIP de los tres escenarios más recientes, que la actualización diaria
  usa si el SIGRID no le responde. Un kit anterior no los trae y no pasa
  nada más. Desde el kit 4, el equipo baja también la página y el PDF de las
  publicaciones recientes del COEN (grupo `coen-docs`, los avisos primero, hasta 80
  por noche): el portal del INDECI no responde fuera del Perú desde el 21-12-2026.
  Un PDF que la copia publicada ya tiene desde hace menos de 60 horas no se vuelve a
  bajar: se conserva. Su feed de reportes solo guarda las últimas publicaciones, unas
  4 horas de un día con emergencias, así que el equipo baja también las páginas
  anteriores (grupo `coen-paginas`, `?paged=2` en adelante) hasta 72 horas atrás, con
  un tope de 40. `ENSO_COEN_BACK_HOURS=120` delante de `--recolectar-ahora` amplía ese
  plazo en una sola corrida, para recuperar días perdidos. Un kit anterior no trae esas
  páginas y el sitio lo avisa (`coen-feed-gap`).
  El sitio sí lo exige, porque sin esos PDF los avisos quedan sin departamentos, vigencia ni nivel.
  Desde el kit 6, el equipo cuenta las muertes por mes y departamento en el archivo del SINADEF
  (grupo `minsa-defunciones`). Son 690 MB, porque el Minsa los manda en un ZIP sin comprimir: se cuentan
  mientras bajan, sin guardarlos en la memoria ni en el disco, con un plazo de 10 minutos y un tope de
  2 GB: hacen falta unos 10 Mbit/s sostenidos. Si la descarga se corta, empieza de nuevo dentro del mismo
  plazo. Si llega entera y el programa no sabe leerla, lo dice y no la baja otra vez en esa corrida (le pasó al
  kit 5 el 28-12-2026, con la forma en que el Minsa escribe la carpeta del ZIP). Si el servidor dice que el archivo no cambió desde la última cuenta (`Last-Modified`), se cierra
  al empezar y vale esa cuenta, hasta 72 horas, salvo que el programa que cuenta sea otro. A la rama suben unos 25 kB, 6 comprimidos.
  El sitio también lo exige (`MIN_COLLECTOR_CONTRACT` en 6):
  el Minsa no responde fuera del Perú y sin esa cuenta el tablero no tiene muertes. Si el equipo sube
  su copia pero lleva más de 36 horas sin contarlas, se abre `relay-sinadef-missing`.
  Desde el kit 8, el equipo lee el desvío que Provías Nacional escribe para cada vía cortada (grupo
  `desvios-escritos`, `enso/desvios_escritos.py`): las dos listas de su mapa y la ficha de cada cierre, hasta 80 por
  noche, con 2 segundos entre una y otra y 6 minutos en total. Si el servidor se niega (HTTP 401, 403 o 429, o una
  verificación antirobots), no pide ni una más en esa corrida. Lo leído vale hasta 7 días mientras el cierre siga en el mapa. El
  sitio no lo exige: ninguna página lo muestra. Si el equipo sube su copia pero lleva más de 36 horas sin leerlo, o
  leyéndolo a medias, se abre `relay-desvios-missing`. Para apagarlo sin tocar el equipo basta con quitar del
  registro la lista del mapa de Provías (`GetEmergenciaList`): deja de pedirse todo lo de ese mapa.
  Lo que el registro marca `robots-disallowed` (el robots.txt del servidor
  no permite la ruta) no se pide; si está en la lista base, el equipo
  vuelve a leer ese robots.txt cada noche y la pide solo si ahora lo
  permite (`robots_recheck`).
  Todo se guarda tal cual, salvo el archivo del SINADEF y las fichas de Provías: el análisis se hace en
  GitHub Actions, así que corregir un lector no exige actualizar este equipo.
  El del SINADEF trae una línea por persona fallecida y la rama es pública: se
  cuenta mientras baja, se descarta y solo se suben totales. Si el Minsa cambia sus
  columnas, hay que corregir `enso/sinadef.py` y ejecutar `ACTUALIZAR`. Las fichas de
  Provías traen al contratista y relatos donde puede haber nombres y teléfonos: solo se sube el texto
  del desvío, sin datos de contacto. Las URL deben
  coincidir con las que pide el pipeline (se buscan por URL y alias).
- **Historial:** la rama `data-peru` guarda solo la última copia; el
  historial de git conserva las anteriores y la rama `data-archive`
  archiva lo que se usó.

## Seguridad

- El token solo puede escribir el contenido de este repositorio. Se guarda
  en `.env` dentro de la instalación, legible solo por el usuario
  (permisos 600 en macOS y Linux; en Windows, permisos solo para ese
  usuario). No va en variables de entorno, ni en los registros, ni en los
  informes, ni en los gestores de credenciales del sistema.
- La computadora no abre puertos ni recibe conexiones: solo descarga de
  las fuentes y sube a GitHub.
- Las fuentes ven un nombre genérico, `proyecto-datos-abiertos/1.0
  (programa automatico)`: ni la persona, ni una cuenta, ni la dirección del
  sitio o del repositorio. Es el mismo en todo el proyecto
  (`python/enso/nombre.py`). Una instalación anterior al 31 de diciembre de
  2026 manda el nombre de antes hasta que se actualiza; `ENSO_CONTACT_URL`
  en `.env` ya no cambia nada.
- `kit.json` permite detectar archivos del programa modificados; la
  actualización comprueba el sha256 del kit antes de instalarlo.
- Si la computadora se pierde o se comparte, revocar el token en GitHub
  (Settings → Developer settings → Fine-grained tokens).

## Clave de la API del SENAMHI (opcional)

El SENAMHI entrega una clave para su [API de interoperabilidad](https://observatorio.senamhi.gob.pe/investigadores/interoperabilidad/apis).
Solo la acepta desde las direcciones de internet (IP) registradas en la cuenta. Las de GitHub Actions cambian en cada
corrida y el n8n es de otra persona: el lugar de la clave es este equipo. Para probarla y guardarla, en la Terminal de la Mac:

```bash
cd ~/"Library/Application Support/ObservatorioENSO/recolector" && .venv/bin/python python/tools/senamhi_clave.py
```

La pide sin mostrarla y hace una sola consulta. Si el SENAMHI la acepta, la guarda en el `.env` de la instalación con el
nombre `SENAMHI_API_KEY`; `ACTUALIZAR` la conserva. Con `--quitar` se borra.

| Qué dice | Qué hacer |
|---|---|
| «El SENAMHI aceptó la clave» | Nada más: se usa desde esa noche |
| «no está registrada en la cuenta» (403) | Escribir a atencionsistemas@senamhi.gob.pe y pedir que registren la dirección de este equipo. Si el proveedor de internet la cambia, pasará otra vez: conviene pedirle una IP fija |
| «mal copiada o no existe» (401) | Copiarla otra vez del correo del SENAMHI |

Cada noche el recolector pide ocho listas (avisos meteorológicos vigentes y emitidos, avisos de ríos vigentes y de los
últimos dos días, avisos de lluvia a corto plazo vigentes y emitidos, última lluvia por estación y periodos del pronóstico
climático) y el detalle de cada aviso de río vigente: 48 consultas como mucho, de las 1.000 del día. Las respuestas quedan en
`data-peru`, en el grupo `senamhi-api`. **El sitio todavía no las usa:** primero se comparan con las fuentes de hoy. La clave
no se sube ni aparece en los registros (`enso/senamhi_copia.py`). Al usar estos datos se cita «SENAMHI».

## Otras formas de correrlo

| Opción | Costo | A favor | En contra |
|---|---|---|---|
| **Computadora en el Perú** con el kit (PC, laptop, Mac o Raspberry Pi en casa u oficina) — recomendado | Luz (una Raspberry Pi consume ~5 W) | IP peruana residencial: es lo que las fuentes aceptan; sin cuentas en la nube | Depende de que el equipo esté encendido; se recupera al encender |
| Oracle Cloud Always Free (región Santiago, Bogotá o São Paulo) | Gratis | Siempre encendido | No hay región en Lima; una IP de centro de datos fuera del Perú puede estar bloqueada igual. Usar solo si `VERIFICAR` da `OK` en `fuentes` desde allí. La región de la capa gratuita se fija al crear la cuenta |
| AWS Local Zone Lima | De pago (no entra en la capa gratuita) | IP en Lima | Costo mensual; también es IP de centro de datos |
| Ejecutor propio de GitHub Actions en el Perú | Gratis | Integra con Actions | **No recomendado**: en un repositorio público, cualquier PR podría ejecutar código en esa máquina |

Google Cloud ofrece su máquina gratuita solo en regiones de EE. UU., que
tienen el mismo problema que GitHub Actions.

Para probar el acceso sin instalar nada (desde una copia del repositorio):

```bash
cd python && pip install -r requirements.txt
python -m tools.peru_collector --probe
```

### Docker (cualquier sistema)

```bash
echo "GITHUB_TOKEN=github_pat_..." > collector/.env
docker compose -f collector/docker-compose.yml up -d --build
docker compose -f collector/docker-compose.yml logs -f   # ver la próxima hora de recolección
```

La imagen usa la hora de Lima y se reinicia sola. Para probar una vez:
`docker compose -f collector/docker-compose.yml run --rm enso-collector --once --push`.

### Linux o Raspberry Pi con systemd

Alternativa al instalador (que usa cron), con el servicio a nivel de sistema:

```bash
sudo useradd --system --create-home enso
sudo git clone https://github.com/PillB/observatorio-enso-peru /opt/observatorio-enso-peru
sudo python3 -m venv /opt/observatorio-enso-peru/.venv
sudo /opt/observatorio-enso-peru/.venv/bin/pip install -r /opt/observatorio-enso-peru/python/requirements.txt
echo "GITHUB_TOKEN=github_pat_..." | sudo tee /etc/enso-collector.env && sudo chmod 600 /etc/enso-collector.env
sudo cp /opt/observatorio-enso-peru/collector/enso-collector.{service,timer} /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now enso-collector.timer
systemctl list-timers enso-collector.timer      # próxima corrida
sudo systemctl start enso-collector.service     # probar ahora
journalctl -u enso-collector.service -n 50      # registro
```

El temporizador usa la zona `America/Lima` aunque el equipo tenga otra, y
`Persistent=true` recupera la corrida si estaba apagado a las 21:00.

## Radar del SENAMHI (aparte del recolector)

`python/tools/radar_senamhi.py` junta las imágenes de los radares de Piura, Ica y Lima. El SENAMHI lista solo las últimas 3 horas;
las anteriores siguen en su servidor un tiempo que no anuncia y se pueden pedir por su nombre. Sirve para medir si el radar mejora
el pronóstico de [tormentas](tormentas.md), y de ellas sale el de radar a 2 horas (más abajo). Las imágenes quedan en esa computadora, en un disco externo o en el
[Google Drive de la persona](drive.md): no se publican. El cálculo de tormentas es
otro programa, que puede correr en la misma computadora: cómo se instala, en [tormentas](tormentas.md#el-reloj).

| Para | Escribir (macOS, desde `python/tools`) |
|---|---|
| Instalarlo o actualizarlo | `python3 radar_senamhi.py --instalar` |
| Ver si anda, cuánto ocupa y desde qué día tiene imágenes el SENAMHI | `python3 radar_senamhi.py --estado` |
| Pasar las imágenes a un disco externo cada vez que se conecte | `python3 radar_senamhi.py --disco "/Volumes/NOMBRE"` |
| Que las imágenes pasen solas a Google Drive, paso a paso ([guía](drive.md)) | `python3 radar_senamhi.py --drive` |
| Sacar las imágenes de un día, como PNG | `python3 radar_senamhi.py --sacar PIU 2026-12-22` |
| Volver a pedir después de una pausa | `python3 radar_senamhi.py --reanudar` |
| Quitarlo (las imágenes quedan) | `python3 radar_senamhi.py --quitar` |

- **Qué baja.** De cada media hora mira una imagen por radar. Si dibuja lluvia, baja todas las de esa media hora y las de la
  anterior. «Lluvia» son unos 10 km² con 1 mm/h o más (en Lima, 23 dBZ) que no estén siempre en el mismo sitio: eso es el eco de los
  cerros. Los cerros se aprenden en 24 horas; el primer día se toman por lluvia y se baja de más. Una tormenta que nace y termina
  entre dos miradas se pierde.
- **Cuánto baja.** Unos 100 MB en un día seco y nunca más de 500 MB en 24 horas, contando todo lo que manda el SENAMHI, también lo
  que no sirve. Si llueve tanto que no alcanza, primero deja de recuperar lo viejo (350 MB) y después sigue con
  una imagen por media hora (450 MB). A los 500 MB no baja nada hasta que pasen las 24 horas, y `--estado` lo dice.
- **Si la computadora estuvo apagada,** al volver pide lo que falta por su nombre, de lo más nuevo a lo más viejo: una por media hora del
  último día, una por hora hasta 30 días atrás, y completas las horas con lluvia.
- **Si algo falla,** ese radar o esa imagen se prueba otra vez, cada vez más espaciado, y lo demás sigue. Una imagen se da por
  inexistente solo si el SENAMHI responde que no la tiene: enseguida si se pidió por su nombre, y a la tercera vez, en dos horas, si
  la había listado.
- **Cuánto guarda el SENAMHI.** Una vez al día y por radar lo averigua preguntando si están unas pocas imágenes viejas, sin bajarlas, y
  lo anota. Mientras no lo sepa, recupera hasta 7 días.
  `--estado` dice desde qué día hay imágenes y si antes las había de más atrás. El 30 de diciembre de 2026 había desde el 1 de noviembre en Piura e Ica,
  y desde el 22 de diciembre en Lima, igual que el día anterior. Son fechas de inicio y no un límite de días: todavía no se vio que el
  SENAMHI borre nada, y no se sabe cuánto guarda.
- **Cómo se guarda.** Los primeros dos días, el archivo del SENAMHI tal cual. Después, seis horas juntas en un paquete `.xz`, que ocupa
  la cuarta parte: el dibujo queda igual punto por punto, pero el PNG original no se puede rehacer byte por byte (su huella SHA-256 queda
  anotada). Un original se borra recién cuando el paquete se volvió a abrir y todo coincide. Un día seco queda en unos 17 MB, calculado con seis imágenes seguidas de cada radar.
  Comprimir es lo más lento: un paquete se cierra cuando se acaba el tiempo de la vuelta, con seis imágenes o más, y las otras van en `…-2.xz`, `…-3.xz`. Seis horas
  de lluvia de una vez llevaron 16 minutos en la Mac, y en ese rato no bajó ninguna imagen nueva.
- **Si algo guardado se daña,** `--estado` lo dice en esa vuelta, queda en `registro/`, y lo que se perdió se pide otra vez si el SENAMHI todavía lo tiene. Para
  notarlo a tiempo, cada vuelta lee entero un paquete, primero los nuevos y después el que hace más que no se lee. Un paquete dañado
  queda en su carpeta y no se usa más. Un índice dañado queda como `danado-indice.sqlite` y se rehace leyendo las carpetas de la
  computadora. Lo que ya estaba en un disco externo sigue ahí, pero no se anota de nuevo: `--sacar` no lo encuentra y el
  programa puede volver a bajar lo del último mes.
- **El pronóstico de radar.** `python/tools/radar_vivo.py` mira cada 5 minutos si llegó una imagen de Piura o de Lima, calcula hacia dónde va la lluvia y
  envía al tablero solo el resultado: la lluvia de ahora y la de cada media hora, en celdas de 2 km (500 m en Lima) y 7 niveles, sin la imagen. No pide nada
  al SENAMHI. Se instala al final, con todo de la misma copia del repositorio: `radar_senamhi.py --instalar`, `tormentas_equipo.py --instalar` (de ahí toma
  las bibliotecas y la clave) y `python3.12 python/tools/radar_vivo.py --instalar`. Si las versiones no coinciden, no se instala y dice cuál falta. Mientras
  está puesto se baja una imagen cada 10 minutos de esos dos radares aunque no llueva: unos 235 MB en un día seco. Lo viejo se recupera aparte, hasta 130 MB
  al día. A los 300 MB en 24 horas se dejan las demás imágenes de lluvia, a los 350 MB lo viejo, y a los 420 MB sigue con una por media hora. Por eso conviene
  ponerlo cuando `radar_senamhi.py --estado` diga que ya se recuperó lo de los últimos días y no que conviene esperar. `--estado` dice de cuándo es lo último que se envió, y `--quitar`
  lo saca y deja las bajadas como estaban. Para una prueba, `--instalar --hasta 2027-01-13T10:00` (hora de esa computadora): a esa hora no envía más y se quita
  solo. Si estaba apagada o dormida, es lo primero que hace al volver.
- **Si la Mac se reinicia,** las tareas de radar y de tormentas vuelven solas cuando esa persona inicia sesión, no antes: con FileVault el disco sigue cerrado hasta que se escribe la clave.
  En las máquinas de GitHub se prueba sacando la tarea y cargándola otra vez, que es lo que hace macOS al iniciar sesión. No es un reinicio de verdad.
- **Dónde queda.** `~/Library/Application Support/ObservatorioENSO/radar`, fuera de la carpeta del recolector, porque ACTUALIZAR
  reemplaza ese código: `imagenes/`, `paquetes/`, `indice.sqlite` (qué hay, su huella, cuánta lluvia dibuja y dónde está),
  `registro/` (qué pasó en cada vuelta, 90 días) y `estado.json`. Las horas son UTC.
- **El tope** son 5 GB; al llegar se borra lo más viejo, y a los 4 GB lo avisa en la pantalla una vez por semana. Con [Google Drive](drive.md) puesto no se borra nada que Drive no haya confirmado. Con menos de 15 GB libres en
  el disco no baja nada.
- **Google Drive.** Con `--drive`, los paquetes pasan solos, cada vuelta. Cómo se pone, qué hacer si falla y por qué es así: [drive](drive.md).
- **El disco externo.** Hay que dejarlo conectado unos 10 minutos, hasta que avise que se puede expulsar: una vuelta copia los
  paquetes, y la siguiente los vuelve a leer del disco y recién entonces los borra de la computadora. Desde ahí queda **una sola copia**,
  en el disco. Si se desconecta antes, no se pierde nada. Lo reconoce por una marca que deja ahí, no por el nombre, y se pueden usar
  varios: `--sacar` y `--estado` dicen cuál hay que conectar y qué falta en él. Lo que ya hay en el disco no se pisa: si con ese nombre hay otro distinto,
  el nuevo termina en `-2`, `-3`… La primera vez macOS pide permiso; si se le dijo que no, `--estado` dice dónde darlo.
  Una carpeta de iCloud, Google Drive, OneDrive o Dropbox no sirve como disco: lo que se vuelve a leer es la copia de la misma Mac, que puede no haber subido, y el programa se niega.
  No reconoce la carpeta Documentos cuando iCloud la sincroniza.
- **Trato con el SENAMHI.** Un pedido a la vez, con pausa, y solo lo que falta. Si responde que no, espera 1, 4, 16 y 24 horas antes de
  volver a probar, o lo que el SENAMHI pida si es más; si dice que está ocupado, lo que pida. Hay que citar al SENAMHI; Piura e Ica
  dicen «producto experimental».

## Para quien mantiene el código

| Archivo | Qué hace |
|---|---|
| `python/tools/peru_collector.py` | Descarga y sube (`--probe`, `--once`, `--daemon`; lo usan Docker y systemd): clasificador, alternativas, copias conservadas, plazo y mediciones |
| `python/tools/probe_sources.py` | Mide las URL del registro (en GitHub y, al final de cada corrida, desde este equipo) y lee lo que midió el equipo |
| `python/tools/collector_service.py` | La corrida programada: `.env`, registro, candado, horario, comprobación del token, alarmas, `estado.json` |
| `python/tools/collector_schedule.py` | Horas locales de los disparos, agente de launchd, crontab; estado y disparo de la tarea en los tres sistemas |
| `python/tools/collector_check.py` | La verificación |
| `python/tools/collector_noche.py` | El disparo de las 0:20: decide si toca, baja el Excel de últimos precios y se lo da a `combustibles_noche.py` |
| `python/tools/radar_senamhi.py` | Las imágenes de radar del SENAMHI, sin dependencias y con su propia tarea de launchd: los pedidos y las opciones |
| `python/tools/radar_plan.py`, `radar_archivo.py`, `radar_dibujo.py` | Qué imagen conviene pedir; índice, paquetes, tope y disco externo; leer la lluvia del PNG y juntar varios en un `.xz` |
| `python/tools/radar_drive.py`, `drive.py`, `drive_puerta.js`, `drive_puerta.json` | Los paquetes en Google Drive ([drive](drive.md)): cuándo se sube y qué se avisa; el cliente; la puerta que se pega en script.google.com y sus permisos |
| `python/tools/radar_vivo.py` | El pronóstico de radar a 2 horas ([tormentas](tormentas.md#radar-a-2-horas-qué-se-dice-y-qué-no)): lee las imágenes guardadas, calcula y envía |
| `python/tools/equipo.py` | Lo que comparten el radar y las tormentas: su carpeta, su registro, su turno y su tarea de launchd |
| `python/tools/collector_kit.py` | Arma el kit (zip reproducible, `kit.json`, finales de línea y permisos) |
| `collector/instalar.ps1`, `collector/instalar.sh`, `collector/lanzadores/` | Instaladores y lanzadores de doble clic |
| `.github/workflows/recolector-kit.yml` | Arma el kit, revisa los scripts, instala y prueba la tarea en Windows, macOS y Linux; publica la versión `recolector-kit` desde `main` |

Códigos de salida de `collector_service`: 0 correcto (o nada que hacer),
1 ninguna fuente respondió, 2 falta configuración (token), 3 GitHub
rechazó el token o no responde, 4 la subida falló, 5 otra corrida en
curso, 6 corrida colgada, 9 error inesperado.
