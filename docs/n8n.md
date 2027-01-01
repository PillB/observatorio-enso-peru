# Recolector en n8n (canal alternativo, AWS)

El n8n de un colega (licenciado, en AWS us-east) descarga las fuentes que
**no** están geobloqueadas y publica las copias en la rama `data-n8n`. Es un
segundo canal fuera de GitHub Actions: si una fuente no responde a Actions
pero sí a n8n, la actualización diaria usa la copia de n8n (canal
«relay-n8n»). Las fuentes geobloqueadas siguen yendo solo por el
[recolector del Perú](servidor-peru.md).

```
registro de fuentes ──► n8n (AWS) ──► rama data-n8n ──┐
(registry/sources.json)  descarga y clasifica          ├─► actualización diaria ─► sitio
                        servidor del Perú ─► data-peru ─┘   (directo › relay más reciente › Internet Archive)
```

Hay siete flujos, en `n8n/dist/`:

| Archivo | Para qué | Credenciales |
|---|---|---|
| `enso-n8n-validacion.json` | Comprobar qué fuentes responden **desde ese n8n**. Descarga cada fuente del registro una vez y devuelve un informe (también en CSV) | Ninguna |
| `enso-n8n-recolector.json` | Recolectar todos los días a las 22:50 (Lima) y publicar en `data-n8n` | Token de GitHub |
| `enso-n8n-vigilante.json` | Cada 6 horas, revisar que el sitio publicado esté al día (`data/manifest.json`, `generatedAt` de menos de 30 h); si no, la ejecución falla y avisa | Ninguna |
| `enso-n8n-reloj.json` | Pedir a GitHub, a su hora, las corridas del Tablero: lo de afuera cada hora y lo que viene con cada corrida del ECMWF ([Reloj del Tablero](#reloj-del-tablero)) | La misma de GitHub del recolector |
| `enso-n8n-extractor.json` | Respaldo con OpenAI para leer los informes del ENFEN cuando su formato cambia: el pipeline lo llama por un webhook con token y recibe una propuesta en JSON para revisión | OpenAI del colega y un token propio |
| `enso-n8n-boletin.json` | Cada hora, leer el boletín de eventos El Niño del sitio y mandarlo por la API de Gmail a una lista fija y a cada suscripción confirmada del sitio (con su enlace de baja en un clic): en la revisión siguiente si hay un cambio importante, si no en un resumen diario ([boletin](boletin.md)) | Gmail (OAuth2) de quien manda; «Header Auth» con el token de la lista |
| `enso-n8n-boletin-confirmar.json` | Webhook que el sitio llama para mandar el correo de confirmación de una suscripción nueva (doble confirmación). Recibe la dirección, el tipo de correo y la clave del enlace; el texto está en el flujo | Gmail (OAuth2); «Header Auth» con el secreto compartido |

Probados de punta a punta con n8n **2.44** y **1.123** (CI: `.github/workflows/n8n.yml`).

## Puesta al día en una sola sesión

Lo hace el colega que administra el n8n, de arriba abajo. Los pasos 1 a 7, el 9 y el 12 son necesarios; los demás dicen si son opcionales.
El recolector ya corre todas las noches, pero con una versión anterior: se actualiza en el paso 9, junto con el boletín.
Ninguna clave se escribe en un comentario, en el flujo ni en el repositorio.

1. **Comprobar la credencial de GitHub.** En **Credentials**, abrir `GitHub ENSO (n8n)` y pulsar **Retry** o guardar: debe quedar en
   verde. Si no existe o venció, seguir los pasos 2 y 3 de más abajo. No hace falta un token nuevo ni más permisos.
2. **Tener un aviso de fallas.** Sin él, una falla de n8n no la ve nadie. Si ya hay un flujo que avisa, pasar al paso 3. Si no:
   crear un flujo con el nodo **Error Trigger** seguido de uno que mande un correo o un mensaje a quien administra el n8n, y guardarlo
   como `Avisar fallas`. Después, en el recolector: **⋯ → Settings → Error workflow → Avisar fallas**.
3. **Importar el reloj.** Descargar [`enso-n8n-reloj.json`](../n8n/dist/enso-n8n-reloj.json), en un flujo nuevo, **⋯ → Import → From file**
   (en versiones anteriores, **Import from File**), y revisar que «Pedir lo de
   afuera» y «Pedir lo que viene» muestren la credencial `GitHub ENSO (n8n)`; si no, elegirla. En **Settings → Error workflow**, elegir `Avisar fallas`.
4. **Probarlo a mano.** Pulsar **Execute workflow**: los dos nodos terminan en verde. En GitHub →
   [Actions](https://github.com/PillB/observatorio-enso-peru/actions) aparecen, en un par de minutos, una corrida de `tablero` y otra de `tablero-prospectiva`. Pueden
   quedar un rato en cola. Al terminar, en la de `tablero` se comprueba cada parte:

   | Parte | Dónde mirar | Está bien si |
   |---|---|---|
   | Lecturas del Tablero | Trabajo `externo` | Está en verde. En gris también vale: había una lectura de hace menos de 45 minutos |
   | Que el sitio las recibió | [api/tablero/salud](https://enso-peru.pages.dev/api/tablero/salud) | `horasDesdeExterno` es menor que 1 |
   | Pronósticos nuevos del SENAMHI | Trabajo `pronostico`, su único paso con texto | Dice «faltan en el sitio: ninguno», o «Se pidió una publicación» y aparece una corrida de `observatory` |
   | Lo que viene | Corrida de `tablero-prospectiva` | Está en verde |

   Que no se pida una publicación es lo normal: solo se pide cuando el SENAMHI ya tiene un pronóstico que el sitio no muestra.
5. **Activarlo.** En n8n 1.x, interruptor **Active**; en n8n 2.x, botón **Publish**.
6. **Esperar la primera corrida a su hora.** El reloj pide una lectura en el minuto 7 de cada hora. En
   [las corridas de `tablero`](https://github.com/PillB/observatorio-enso-peru/actions/workflows/tablero.yml?query=event%3Arepository_dispatch) debe
   aparecer una de ese minuto que nadie pidió a mano. Copiar su enlace.
7. **Avisarnos** con un comentario en el [PR 234](https://github.com/PillB/observatorio-enso-peru/pull/234). Copiar la primera línea sin cambiarla,
   salvo el enlace, y completar las demás:

   > Reloj de n8n activo. Primera corrida a su hora: (enlace a la corrida)
   >
   > Aviso de fallas: (sí o no). Vigilante: (sí o no). Recolector actualizado: (sí o no).
   >
   > Boletín: (actualizado, sin instalar o pendiente). `send` y `use_list` antes y después: (solo `true` o `false`, sin direcciones)
   >
   > Fuentes: (las cuatro líneas del paso 10; pueden ir después, en otro comentario)

   **No detener nada.** Mientras tanto, una tarea temporal nuestra revisa al SENAMHI cada tarde y publica el sitio. Con el aviso
   comprobamos varias corridas y la detenemos nosotros: con las dos encendidas, el sitio puede publicarse dos veces.
   **Habrá un segundo reloj, en Cloudflare**, para que uno cubra al otro. Lo instalamos nosotros y no reemplaza ninguno de estos pasos: el
   de n8n queda activo siempre, y no hay nada más que hacer ni que avisar. El de Cloudflare solo pide una corrida cuando falta, así que no se
   pisan.
8. **Vigilante del sitio (opcional, recomendado).** Si no está activo: importar
   [`enso-n8n-vigilante.json`](../n8n/dist/enso-n8n-vigilante.json), pulsar **Execute workflow** (termina en verde si el sitio está al día), elegir su «Error workflow» y activarlo.
   Detalles en [Vigilante del sitio](#vigilante-del-sitio-opcional-recomendado).
9. **Actualizar el recolector y el boletín.** Los dos cambiaron el 28 de diciembre y n8n no los actualiza solo. Se hace uno por vez, **dentro del
   flujo que ya existe**. Importar sin borrar antes los nodos deja dos copias en el mismo flujo, y crear un flujo de boletín nuevo le manda el boletín
   completo a todos, porque no sabe qué se envió.

   **El recolector**, `ENSO · Recolector n8n`:
   1. Abrirlo y anotar si algún valor de **Configuración** se cambió a mano.
   2. Pulsar un lugar vacío del lienzo, **Ctrl+A** (Cmd+A en Mac) y **Supr**. El lienzo debe quedar vacío.
   3. **⋯ → Import → From file** con [`enso-n8n-recolector.json`](../n8n/dist/enso-n8n-recolector.json). Ningún nodo debe terminar en «1»: si pasa, quedaron
      dos copias; repetir desde el punto 2.
   4. Revisar que los nodos de GitHub muestren `GitHub ENSO (n8n)`, volver a poner lo anotado, guardar y, en n8n 2.x, **Publish**.
   5. **Execute workflow** (8 a 12 minutos). **Resumen** debe decir `Copia publicada en PillB/observatorio-enso-peru@data-n8n`.

   **El boletín**, `ENSO · Boletín de eventos El Niño por correo (Gmail)`. Si no existe en este n8n, no instalarlo: decirlo en el comentario.
   1. Abrirlo y anotar, en privado, **todos** los valores de **Configuración**, sobre todo `to`, `bcc`, `use_list`, `list_url` y `send`. La importación los borra.
   2. Borrar los nodos como en el recolector, comprobar que el lienzo quedó vacío e importar [`enso-n8n-boletin.json`](../n8n/dist/enso-n8n-boletin.json).
      Deben quedar 12 nodos, y ninguno terminar en «1».
   3. Elegir las credenciales en **Leer suscripciones** (`Lista del boletín ENSO`) y en **Enviar por Gmail** (`Gmail boletín ENSO`).
   4. Volver a poner los valores anotados, con `send` al final y **igual que estaba**. Viene en `false`: si estaba en `true` y se olvida, nadie recibe
      los avisos. Cambiarlo a otro valor lo decide Pablo.
   5. **No pulsar Execute workflow con `send` en `true`**: a mano se comporta como la primera vez y manda el boletín completo. Guardar y, en n8n 2.x, **Publish**.
   6. Pasada una hora, [api/boletin/estado](https://enso-peru.pages.dev/api/boletin/estado) debe mostrar en `flujo` la `version` que da
      [`versiones.txt`](../n8n/dist/versiones.txt) para `enso-n8n-boletin`. Solo aparece si `use_list` es `true`.

   Los demás flujos ya instalados no hay que volver a importarlos por este cambio, tampoco el del correo de confirmación.
10. **Probar tres fuentes desde este n8n (5 minutos).** De esto depende que los cortes de agua, las vías y los cortes de luz pasen a
    este n8n. Importar [`enso-n8n-probar-fuentes.json`](../n8n/probar-fuentes/enso-n8n-probar-fuentes.json), pulsar
    **Execute workflow** y copiar en el comentario del PR 234 las cuatro líneas del nodo **Resultado**, también las que digan
    «NO SIRVE». Hace un solo pedido a cada dirección (Sunass, MTC, un Excel del MTC y Osinergmin), sin credenciales y sin escribir
    nada. **No activarlo**; después se puede borrar. Un bloqueo no se evade: ese flujo correría en el equipo del Perú.
11. **Extractor con OpenAI (opcional).** Tiene costo y necesita dos secretos que pone Pablo en GitHub. Solo si él lo pide:
    [Extractor de informes](#extractor-de-informes-con-openai-opcional).
12. **Respaldo del pronóstico de tormentas (necesario; puede ir otro día).** El pronóstico corre en Google Cloud cada 15 minutos y una computadora nuestra lo
    cubre si está despierta. Falta quien lo cubra cuando las dos fallan: un contenedor con el mismo programa, en el servidor de este n8n, y un flujo que
    le pide una vuelta cada 15 minutos. Envía solo si lo publicado se atrasa media hora, y una vez por semana para probar que puede.
    - **Antes de empezar** hace falta una clave propia, que Pablo entrega por un medio privado. Sin ella, seguir con lo demás y dejar este paso para después.
    - **Si n8n corre en Docker:** instalar el contenedor con los comandos de
      [El respaldo al lado de n8n](tormentas.md#el-respaldo-al-lado-de-n8n), que también dice cuánta memoria y disco usa, cómo se actualiza y cómo se quita.
      No abre ningún puerto del servidor.
    - **La clave no se pega en n8n.** La pide el comando de instalación con `Clave:`, y no se ve nada mientras se pega. Queda en el archivo `.env` de ese servidor
      con el nombre `TABLERO_TORMENTAS_TOKEN`, que el comando escribe solo. En Cloudflare se llama `TABLERO_TORMENTAS_RESPALDO_TOKEN`: si se escribe `.env` a mano con ese
      nombre, Docker contesta «falta en .env la clave del tablero».
    - **Si `fallas` dice `HTTP 401`,** la clave se copió mal: corregir `.env` y repetir `docker compose up --detach`. Si sigue igual, pedirle otra a Pablo, también en privado.
    - Importar, en un flujo nuevo, [`enso-n8n-tormentas-respaldo.json`](../n8n/tormentas-respaldo/enso-n8n-tormentas-respaldo.json) y elegir `Avisar fallas` en **Settings → Error
      workflow**. No lleva credenciales.
    - **Probarlo:** pulsar **Execute workflow** dos veces, una después de que termine la otra. En la salida de «Revisar», `respaldo` debe decir `ensayo` la
      primera vez (envió un pronóstico de verdad y el sitio lo aceptó) y `callo` la segunda. Si en la segunda dice `nada nuevo`, repetir a los 15 minutos. Después, activarlo.
    - **Si no hay Docker, o la red de n8n es `host`:** importar el mismo flujo, dejar vacío `calcula` en **Configuración**, probarlo y activarlo. Así solo mira el sitio y
      avisa si el pronóstico se atrasa: **no lo calcula**, y no cubre una caída.
    - **Avisarnos** en el PR 234, sin claves, direcciones ni nombres del servidor:

      > Respaldo de tormentas: (con contenedor, o solo vigila). n8n (versión), en Docker: (sí o no), red `bridge`: (sí o no).
      >
      > Primera vuelta: (lo que dice `respaldo`). Segunda: (lo que dice `respaldo`). Fallas: (el texto de `fallas`, o ninguna)

    Avisa a la segunda y tercera vuelta con el mismo problema, y después cada 6 horas. No cubre una caída del sitio ni de la NOAA, ni la de este mismo servidor.

Los flujos de cortes de agua (PR 314), de vías (PR 315) y de cortes de luz siguen en revisión: no se instalan en esta sesión.

## Qué mide y cómo decide

Cada respuesta pasa por el clasificador `n8n/lib/classify.js`, en n8n y en
`n8n/tools/probe.mjs`. El pipeline usa su gemelo en Python
(`python/enso/reach.py`); los dos corren la misma tabla de casos
(`python/tests/fixtures/reach-parity.json`) y deben dar la misma clase:

| Veredicto | Significa |
|---|---|
| `ok` | Llegó lo esperado (un feed con entradas, un PDF, texto, JSON, HTML) |
| `blocked` | La fuente respondió con un bloqueo: 403, 429, verificación «soy humano», CAPTCHA, Cloudflare, Imperva, AWS WAF, 202 anti-robots. La columna `bloqueo` dice cuál. **Nunca se evade**: se anota y la fuente se lee por otro canal |
| `timeout`, `connection`, `dns`, `tls` | No hubo respuesta (tiempo agotado, conexión cortada, el nombre no resuelve, certificado inválido) |
| `not_found`, `server_error`, `http_error` | 404/410, 5xx, otros códigos |
| `wrong_type`, `empty`, `parse_error` | Respondió, pero no con lo esperado (p. ej. HTML en lugar de un feed, o un archivo cortado) |
| `error_message` | Respondió 200 con un mensaje de error en lugar del dato, como hacen ArcGIS y GeoServer. `note` dice qué error. No se guarda, y se conserva la copia buena anterior |

`alcance` traduce el veredicto a las clases del registro
(`python/enso/reach.py`: `ok`, `challenge`, `http-403`, `timeout`,
`connect`, `dns`…), para comparar con las mediciones desde Actions y desde
el Perú.

Cada URL pasa sola por el nodo HTTP (bucle «Una por una»): si n8n recibe
muchas a la vez, lanza todas las peticiones y lee los cuerpos al final, y
las respuestas grandes se cortan por inactividad («aborted»).

Las fallas pasajeras (tiempo agotado, conexión cortada, 5xx sin marca de
bloqueo, 429 y respuestas vacías) se reintentan una vez, tras esperar 30 s,
en una segunda pasada. DNS, TLS, 403 y verificaciones no se reintentan. En la misma segunda pasada se bajan los
documentos que el registro indica seguir (`follow`) y los PDF de los
comunicados del ENFEN deducidos de sus listados (los dos últimos y los dos
números siguientes), con el mismo criterio que el pipeline. Una regla
`follow` con `template` arma el enlace con lo que captura el patrón (`{1}`)
y, con `order: "desc"`, toma primero los de número mayor: así se bajan, de
la lista de escenarios del SIGRID (CENEPRED), los ZIP con la tabla por
distrito de los tres escenarios más recientes
(`storage/escenario_trimestral/<número>_tabla.zip`), con el Crawl-delay del
SIGRID entre pedidos. Los ZIP se guardan como `files/<sha>.zip` y el
clasificador los reconoce por su firma (`detectFormat` → `zip`).

### robots.txt

El registro anota, por URL, qué dice su `robots.txt` (`robots`). Si dice
`disallowed`, n8n no la pide. Si dice `unknown` (nadie pudo leerlo, por
ejemplo porque a GitHub Actions le responde una verificación), n8n lee ese
`robots.txt` en la primera pasada, con las reglas de `python/enso/reach.py`
(RFC 9309; `n8n/lib/robots.js`), y pide la URL en la segunda pasada solo si
lo permite. Si la entrada trae `hop` (la URL redirige a otro servidor cuyo
`robots.txt` no respondió al medir), se lee el `robots.txt` de ese destino y
se juzga la ruta del destino:

| Respuesta del `robots.txt` | `robots` | ¿Se pide la URL? |
|---|---|---|
| 2xx con reglas (gana la más larga; ante un empate, `Allow`) | `allowed` o `disallowed` | Según la regla |
| 2xx sin reglas (una página HTML), 3xx o 4xx que no sea una verificación | `absent` (o `allowed`) | Sí |
| 429, 5xx, sin respuesta o una verificación antirobots | `unreachable` | No: sin saber, no se pide nada a ese servidor |

**Entidades públicas del Perú** (`.gob.pe`, `.mil.pe`): por decisión del
responsable del proyecto (información pública, Ley 27806), su `robots.txt`
no decide qué se pide, igual que `PUBLIC_PERU_SUFFIXES` en
`python/enso/reach.py`. El registro ya las marca `allowed` (salvo una
redirección a otro servidor que lo prohíba, o una verificación en lugar del
`robots.txt`, que quedan `disallowed` o `unknown`). Cuando n8n lee el
`robots.txt` de una URL `unknown`, una respuesta `disallowed` o `unreachable` se pide igual
(`robots_public: true` en su entrada de `index.json`), salvo que en lugar del
`robots.txt` haya llegado una verificación antirobots: esa nunca se evade.
Lo que sí se respeta es la frecuencia: n8n intercala los servidores y, entre
dos peticiones al mismo servidor público del Perú, espera su `Crawl-delay`
(el del `robots.txt` que n8n leyó, o `crawl_delay` en `by_url` si el registro lo trae) o 1 segundo, hasta 30
(nodos «Pausa», con `pause_s`).

Con `shard` = `i/n` en «Configuración», el flujo pide solo una de `n` partes de
los servidores. Cada servidor va entero a una parte, así que su pausa se
respeta, y las partes se equilibran por número de URL. Entre todas piden cada
URL una vez. `n8n.yml` corre así la validación en 4 trabajos paralelos (una sola
corrida pasaba de 30 minutos) y junta las partes en `validacion-actions.json`.
Vacío (lo normal), se pide todo.

El veredicto queda en la entrada de `index.json` de la URL pedida (`robots`)
o, si no se pidió, en `not_requested`; en la validación, en la columna
`robots` (fila `NO PEDIDA` si no se pidió). La medición siguiente lo pasa al
registro.

## Paso 1 — Validar (unos 15 minutos, sin credenciales)

Lo hace el colega que administra el n8n:

1. Descargar `n8n/dist/enso-n8n-validacion.json` del repositorio (o pedírselo al propietario).
2. En n8n: **Workflows → Create Workflow → ⋯ (arriba a la derecha) → Import from File** y elegir el archivo.
3. Pulsar **Execute workflow** (o **Test workflow**). Tarda unos 15 minutos: baja las URL de a una y las del Perú (SENAMHI, ANA) esperan 40 s y 60 s antes de darse por perdidas.
4. Abrir el nodo **Informe**: la primera fila es el resumen (`RESUMEN: N/M fuentes responden desde este n8n`), luego una fila por URL, primero las que fallaron.
5. Abrir el nodo **Informe CSV** y descargar `validacion-fuentes-n8n.csv`. Enviárselo al propietario.

Con ese archivo se actualiza el registro: lo que responde desde AWS queda en
los canales `actions` y `n8n`; lo que no responde desde ninguna red de EE. UU.
(GitHub Actions en Azure, n8n en AWS), en `peru-server`. Los canales se deciden
por URL (`by_url` en `registry/sources.json`): en octubre de 2026 el portal del
ENFEN no resolvía desde Azure ni desde AWS y lo pedía solo el servidor del Perú;
hoy lo pide Actions, y su réplica en la DHN, Actions y n8n. Desde entonces, la medición semanal
(`probe-sources.yml`) también lee lo que bajó el recolector de n8n en la rama
`data-n8n`.

## Paso 2 — Token de GitHub (propietario)

GitHub → Settings → Developer settings → **Fine-grained tokens** → Generate new token:

- **Resource owner**: PillB. **Repository access**: Only select repositories → `observatorio-enso-peru`.
- **Permissions → Repository permissions → Contents: Read and write**. Nada más.
- **Expiration**: 1 año. Anotar la fecha.

El token se pega solo en la credencial de n8n (paso 3). No va en el flujo ni
en el repositorio. Con «Contents: read and write» n8n puede leer el
registro y escribir en `data-n8n`; aunque el repositorio pase a privado,
sigue funcionando (todo va por la API, nada por `raw.githubusercontent.com`).

## Paso 3 — Credencial en n8n (colega)

1. **Credentials → Add credential → GitHub API** (la credencial «GitHub API» de n8n, de tipo *Access Token*).
2. **Github Server**: `https://api.github.com` · **User**: `PillB` · **Access Token**: el token del paso 2.
3. Nombre: `GitHub ENSO (n8n)`. Guardar. n8n prueba la credencial al guardar; debe quedar en verde.
4. Copiar el id de la credencial (la parte final de la URL al abrirla) y enviárselo al propietario. Los flujos de `n8n/dist` traen elegida la credencial del n8n del proyecto (`JFHwj9JHLMkHWCLT`); en otro n8n, `N8N_GITHUB_CRED_ID=<id> node n8n/build.mjs` genera flujos con la suya. Si el id no coincide, n8n importa el flujo sin credencial y la corrida se detiene en «Preparar copia» con «Credentials not found», sin publicar nada.

## Paso 4 — Importar y probar el recolector (colega)

1. Importar `n8n/dist/enso-n8n-recolector.json` como en el paso 1.
2. Los nodos que hablan con GitHub (Leer registro, Leer copia anterior, Crear blobs, Crear árbol, Crear commit, Leer rama, Publicar, Avisar al sitio) muestran un aviso de credencial: abrir cada uno y elegir `GitHub ENSO (n8n)` en **Credential for GitHub API**.
3. Revisar el nodo **Configuración** (es el único que se edita en la interfaz):

   | Campo | Valor por defecto | Para qué |
   |---|---|---|
   | `repo` | `PillB/observatorio-enso-peru` | Repositorio |
   | `api` | `https://api.github.com` | API de GitHub |
   | `data_branch` | `data-n8n` | Rama donde se publican las copias (se crea sola) |
   | `registry_ref`, `registry_path` | `main`, `registry/sources.json` | De dónde se lee el registro. Si no se puede leer, se usa la copia incluida en el flujo |
   | `scope` | `n8n` | `n8n`: solo las fuentes que el registro asigna a n8n; `todas`: también mide las del servidor del Perú. En ningún alcance se piden: las URL que `robots.txt` prohíbe según el registro (que ya aplica la excepción de las entidades públicas del Perú, ver «robots.txt»), los feeds `reader` (solo Actions, una vez al día), las URL sin canales y las fuentes con `n8n: false` (las búsquedas del repositorio del IMARPE). Las URL cuyo `robots.txt` nadie pudo leer al medir (`robots: unknown`) se piden solo si n8n lee ese `robots.txt` y lo permite (ver «robots.txt» más arriba) |
   | `host_label`, `egress` | `n8n-aws`, `aws-us-east-1` | Se anotan en cada copia |
   | `carry_hours` | `72` | Si una URL falla, se conserva su última copia válida hasta estas horas |
   | `max_file_mb` | `8` | Respuestas más grandes no se guardan |
   | `only` | vacío | Para pruebas: solo las fuentes cuyo id contiene este texto o cuyo grupo es este |

4. Pulsar **Execute workflow**. Tarda 8 a 12 minutos (las URL se bajan de a una). El nodo **Resumen** debe decir `Copia publicada en PillB/observatorio-enso-peru@data-n8n`.
5. Comprobar en GitHub que existe la rama `data-n8n` con `index.json`, `heartbeat.json` y `files/`.

## Paso 5 — Activar (colega)

- **n8n 1.x**: interruptor **Active** arriba a la derecha.
- **n8n 2.x**: botón **Publish**.

El horario (22:50, hora de Lima) va en el nodo **Cada día 22:50 (Lima)** y la
zona horaria en la configuración del flujo, así que no depende de la zona del
servidor. La actualización diaria del sitio corre a las 23:37 (Lima) y usa
la copia de esa noche.

Necesario en n8n: **Settings → Error workflow** con un flujo que avise por
correo. Sin él, n8n no avisa a nadie cuando el recolector o el vigilante fallan. Además, la actualización diaria
registra `relay-n8n-stale` si la última corrida tiene más de 36 horas,
`relay-n8n-sources-down` si n8n corrió pero ninguna fuente le respondió y
`relay-n8n-missing` si la rama `data-n8n` no existe.

## Vigilante del sitio (opcional, recomendado)

GitHub desactiva los flujos programados de un repositorio sin actividad, y
ya pasó sin que nadie lo notara. El vigilante no depende de GitHub: importar
`enso-n8n-vigilante.json`, revisar que **Configuración → site** sea la
dirección del sitio (viene con `https://enso-peru.pages.dev/`, el sitio en
Cloudflare Pages, igual que la variable `SITE_URL` del repositorio) y
activarlo. Cuando falla, avisa el «Error workflow» de n8n (paso 5).

Reimportar el flujo vuelve a poner la dirección con que se construyó. Si el
sitio pasa a otra dirección (un dominio propio), construir los flujos con
`N8N_SITE_URL=https://<dirección>/ node n8n/build.mjs` o volver a cambiar el
campo después de cada importación.

## Reloj del Tablero

GitHub no cumple la hora de sus corridas programadas: del 25 al 28 de diciembre de 2026 llegó una de `tablero.yml` cada 6
horas, con cuatro turnos pedidos por hora, y las de `tablero-prospectiva.yml` llegaron de 4 a 6 horas tarde. El
recolector de n8n, programado a las 22:50, publicó la copia del 27 a las 22:56. Con este flujo es n8n quien las pide.

Para instalarlo, probarlo y avisarnos: pasos 3 a 7 de [Puesta al día en una sola sesión](#puesta-al-día-en-una-sola-sesión). Usa la credencial
`GitHub ENSO (n8n)` del recolector: el permiso «Contents: Read and write» ya alcanza para pedir una corrida (`repository_dispatch`).

El reloj no publica el sitio directamente. Cada corrida de `tablero` que pide compara los pronósticos de 24 horas del SENAMHI
(lluvia y quebradas) con los del sitio y, solo si hay uno más nuevo y no hay otra publicación en curso o en espera, pide la
publicación ([operaciones](operaciones.md)). Ese permiso es de GitHub Actions: la credencial de n8n no cambia.

Si el token vence o pierde el permiso, la ejecución falla y avisa el «Error workflow». Los turnos de GitHub quedan como respaldo.

## Extractor de informes con OpenAI (opcional)

Cuando el lector de los informes y perspectivas del ENFEN encuentra un
formato que no conoce, el pipeline puede pedir una segunda lectura a un
modelo (`python/enso/reports.py`, `llm_extract`; contrato en
[informes-texto.md](informes-texto.md)). El modelo solo **propone**: el
pipeline vuelve a validar con el esquema y deja el resultado para revisión;
nunca se publica solo. Solo se llama cuando el lector falla, así que el costo
es bajo (unos 30 000 tokens por documento).

El flujo: **Webhook** `POST /webhook/enso-extraer` con autenticación por
cabecera → valida el pedido (`kind`, `schema`, `text`; si no, responde 400) →
OpenAI `chat/completions` con temperatura 0 y `response_format: json_object`
→ responde `{data, model, evidence}`. `evidence` trae, para cada valor, la
cita del documento de donde sale. Si OpenAI falla responde 502 y el pipeline
sigue sin la propuesta.

Lo hace el colega:

1. Generar un token largo y aleatorio (por ejemplo `openssl rand -hex 32`).
2. **Credentials → Add credential → Header Auth**: Name `Authorization`,
   Value `Bearer <token>`. Nombre de la credencial: `Token del extractor ENSO`.
3. **Credentials → Add credential → OpenAI**: la clave de OpenAI. Nombre:
   `OpenAI ENSO (n8n)`.
4. Importar `n8n/dist/enso-n8n-extractor.json`. En **Petición del pipeline**
   elegir `Token del extractor ENSO`; en **Preguntar al modelo**, `OpenAI ENSO (n8n)`.
5. En **Configuración**, `model` trae un modelo de chat económico de OpenAI;
   se puede cambiar por otro que admita `json_object`.
6. Activar (n8n 1.x) o publicar (n8n 2.x). La dirección es la **Production
   URL** del nodo Webhook: `https://<servidor-n8n>/webhook/enso-extraer` (no la
   «Test URL»). Debe ser accesible desde internet por HTTPS.

Lo hace el propietario, en GitHub → Settings → Secrets and variables → Actions:

- `ENSO_LLM_EXTRACT_URL` = la Production URL del paso 6.
- `ENSO_LLM_EXTRACT_TOKEN` = el token del paso 1 (sin «Bearer»).

Prueba rápida (debe responder 400 con `«kind» debe ser …`, señal de que el
token y el flujo funcionan):

```
curl -X POST "$ENSO_LLM_EXTRACT_URL" -H "Authorization: Bearer $ENSO_LLM_EXTRACT_TOKEN" \
  -H 'content-type: application/json' -d '{"kind":"prueba","schema":{},"text":"x"}'
```

Sin el token responde 403. La prueba de punta a punta con n8n real y un
OpenAI falso es `n8n/test/e2e-extractor.sh n8nio/n8n:2.44.4 /tmp/ext`.

## Boletín por correo (Gmail)

Lee `data/boletin.json` del sitio (y, con `use_list = true`, las suscripciones confirmadas de `/api/boletin/lista`) y
decide si manda, a quién y con qué asunto. Viene en simulacro (`send = false`): arma los correos y no los manda hasta
que se configure la credencial de Gmail, las direcciones y `send = true`. Manda con el nodo Gmail de n8n, un correo
por persona. Ese nodo no deja poner cabeceras propias, así que la baja va como enlace en el pie de cada correo. El paso a
paso, las reglas de aviso y la prueba con n8n real están en [boletin.md](boletin.md#correo-con-n8n-y-gmail).

## Qué publica

Rama `data-n8n`, reemplazada en cada corrida (un commit sin padre: la rama
guarda solo la última copia y el repositorio no crece; lo que el sitio usa
se archiva en `data-archive`):

- `index.json` (`enso-relay/1`): una entrada por URL con `status`, `verdict`, `reach`, `block`, `content_type`, `bytes`, `fetched_at`, `sha256`, `git_blob` y `file`. Las entradas que fallaron también están, con su motivo: es la medición desde AWS. `robots` en las URL cuyo `robots.txt` leyó n8n, y `not_requested` con las que no pidió por su `robots.txt` (con `hop` si se leyó el del destino de una redirección).
- `files/<sha256[:16]>.<ext>`: el cuerpo original de cada respuesta válida.
- `heartbeat.json` (`enso-relay-heartbeat/1`, el mismo formato que el recolector del Perú): `result` es `ok` si algo respondió en esta corrida y `sin-fuentes` si nada respondió (n8n funciona, las fuentes no).

Los archivos que no cambiaron desde la corrida anterior no se vuelven a
subir. La primera corrida sube unos 180 archivos (unos 3 minutos, por el
límite de GitHub de 80 escrituras por minuto); las siguientes, solo los que
cambiaron.

## Requisitos del servidor de n8n

- Salida a internet por HTTPS (y HTTP para `met.igp.gob.pe`).
- No hace falta ningún nodo de la comunidad, ni `NODE_FUNCTION_ALLOW_BUILTIN`, ni acceso a variables de entorno desde los nodos.
- Cada corrida maneja unos 15 MB de respuestas. Se recomienda `N8N_DEFAULT_BINARY_DATA_MODE=filesystem` y dejar activa la poda de ejecuciones (`EXECUTIONS_DATA_PRUNE`, activa por defecto).

## Cambios y actualizaciones

Los nodos Code se generan desde `n8n/lib` y `n8n/nodes` y no se editan en
n8n. Para cambiar algo: editar el código, `node --test n8n/test/*.test.mjs`,
`node n8n/build.mjs`, y reimportar: abrir el flujo existente, **borrar todos sus
nodos**, ⋯ → **Import → From file**, revisar credenciales y **Configuración**, y
guardar (y volver a activar/publicar). Importar **no reemplaza**: sin borrar antes,
quedan los nodos viejos y los nuevos, con un «1» al final. Borrar los nodos no borra la
memoria del flujo ni su «Error workflow». Los pasos están en el 9 de
[Puesta al día en una sola sesión](#puesta-al-día-en-una-sola-sesión). La prueba de punta a
punta con n8n real es `n8n/test/e2e.sh n8nio/n8n:2.44.4 /tmp/e2e noaa`
(necesita Docker; usa una API de GitHub falsa).

**Qué versión corre.** `n8n/dist/versiones.txt` da la versión de cada flujo. Cambia solo si cambian sus nodos, no si
cambia el registro de fuentes, que el recolector lee de GitHub en cada corrida. La actualización del sitio compara la del
recolector (que él anota en `data-n8n`) y la del boletín (que él dice al leer la lista, y se ve en
`/api/boletin/estado`) con las del repositorio, y abre la incidencia `n8n-flow-old` si no son iguales. Si el del boletín
lleva más de un día sin leer la lista, abre `n8n-bulletin-quiet`: no está corriendo. Los otros cinco flujos no dicen su versión fuera de n8n: búsquela en el archivo que importó, en `meta.ensoVersion`
(no en uno exportado de n8n: al importar sobre un flujo que ya existe, n8n conserva ahí la versión vieja).

**Al volver a importar el flujo del boletín**, importe en el que ya existe, con sus nodos borrados antes: uno nuevo empieza sin saber qué mandó y le
manda el boletín completo a todos. Antes de guardar, anote lo que haya en **Configuración** (`to`, `bcc`, `use_list`,
`send`), porque la importación lo reemplaza con los valores de fábrica, con `send` en `false`. Si el cambio toca también el
sitio, publique primero el sitio.

## Problemas frecuentes

| Síntoma | Causa y solución |
|---|---|
| `Credentials not found` o el nodo pide credencial | Paso 4.2: elegir `GitHub ENSO (n8n)` en cada nodo de GitHub |
| `Crear blobs` falla con 401 | El token venció o no es del repositorio correcto: generar otro (paso 2) y actualizar la credencial |
| `Crear blobs` falla con 403 «secondary rate limit» | Demasiadas escrituras seguidas en GitHub. El nodo reintenta 3 veces; si persiste, correr de nuevo una hora después |
| `Publicar` falla con 422 | La rama cambió mientras corría (otra corrida a la vez). Volver a correr |
| Muchas fuentes `timeout` o `connection` | La salida a internet del servidor de n8n (proxy, firewall, NAT) |
| Muchas fuentes grandes con `timeout` y nota `aborted` | Flujo anterior a esta versión: n8n lanzaba todas las descargas y leía los cuerpos al final, y las respuestas grandes se cortaban. Reimportar los flujos actuales (bajan las URL de a una) |
| `tls` con `unable to verify the first certificate` (p. ej. `repositorio.imarpe.gob.pe`) | Varios servidores `gob.pe` envían su certificado sin el intermedio. El pipeline agrega los intermedios de `python/enso/data/ca-intermedios.pem`; n8n no. El registro marca esas fuentes con `n8n: false` para que n8n no las pida. Para que n8n también las verifique, el administrador copia ese archivo al servidor y arranca n8n con `NODE_EXTRA_CA_CERTS=/ruta/ca-intermedios.pem` (en Docker: montarlo y pasar la variable con `-e`); los intermedios se suman a las raíces, no las reemplazan. Nunca apagar la verificación TLS |
| Aviso `relay-token-expiring` en la actualización diaria | El token de GitHub del paso 2 vence pronto: el recolector guarda su vencimiento (`collector.token_expires_at` en `index.json`). Crear otro token (paso 2) y actualizar la credencial de n8n (paso 3) |
| `enfen.imarpe.gob.pe` con `dns` (`EAI_AGAIN`) | Los servidores de nombres propios del IMARPE responden mal a los resolvedores de AWS y Azure (sí a 1.1.1.1 y 8.8.8.8). Pasó en octubre de 2026. Hoy el registro da los comunicados de ese portal a Actions, y su listado de informes técnicos, a Actions y a n8n |
| Una fuente `blocked` con `challenge` | Esa institución bloquea a los servidores en la nube. No se evade: si responde desde el Perú, va por el servidor del Perú |
| El informe dice `incluido en el flujo` en `registry` | No se pudo leer el registro desde GitHub (validación: siempre; recolector: revisar credencial y `registry_ref`). Se usó la copia incluida al construir el flujo |
