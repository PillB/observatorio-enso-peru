# Tablero estratégico: datos internos y consola de carga

Cada área carga su parte en `/admin/tablero.html`. Las pantallas leen un solo documento, `tablero-interno/1`, con lo
vigente, lo vencido y lo que falta. Sin sesión nadie obtiene un dato de las áreas: sin cuenta la API solo da `salud` y
`tormentas`. El contrato está en [contrato/](contrato/); este documento dice cómo se usa la API, qué se decidió y cómo se
pone en marcha.

**El repositorio y el sitio son públicos.** Aquí no va ningún dato de una organización: los ejemplos usan `DEMO-01`.

## La API

Todo bajo `/api/tablero/`. Las respuestas llevan `Cache-Control: no-store`, salvo `GET tormentas`; los errores,
`{"error": "…"}` en español, y nunca repiten lo enviado.

| Ruta | Quién | Responde |
|---|---|---|
| `POST canal` `{kem, punto}` | Cualquiera | `{kem, punto, boleto}`, para cifrar lo que sigue; `{canal: null}` si no hay `TABLERO_CIFRADO` ([cifrado](cifrado.md#el-viaje-entre-el-navegador-y-el-sitio)). Con canal, los cuerpos de ida y vuelta van en `application/octet-stream`, y de `estado` solo `interno` e `indicadores` |
| `POST login` `{username, password}` | Cualquiera con cuenta | `{usuario, roles, modo, hechos, veTablero, leer, escribir, expiresAt}` y la cookie de 12 horas |
| `GET me`, `POST logout` | Con sesión | Lo mismo que el ingreso; cierra la sesión |
| `GET estado` | Quien tiene alguna pantalla | `{externo, interno, indicadores, hechos, prospectiva, acceso}` y `ETag`, solo con lo que usan sus pantallas ([cuentas](#las-cuentas)); `null` si nunca llegó o no le toca. Con `If-None-Match` igual, 304 |
| `GET ayer` | Quien además ve lo interno | El documento interno como era hace 24 horas, con `ETag`: de cada registro, la última revisión cuya hora del dato ya había llegado. El catálogo y la configuración son los de hoy. Lo que nadie reportó ese día va en `faltantes` |
| `GET actualizacion`, `POST actualizacion` | Quien tiene `pedir_datos` y alguna pantalla | Pedir una lectura de las fuentes de afuera, o por qué ahora no se puede ([pedir datos](pedir-datos.md)) |
| `GET externo` | Quien escribe `registro_externo` | El documento oficial tal cual, con `ETag`, para que la consola compare antes de guardar. Pide *escribir* y no *leer*: nadie más lo necesita |
| `GET registros?tipo=` | Quien lee ese tipo | `{registros, faltantes, confirmaciones, maxHoras, puedeEscribir}`. Con `&demo=1`, los ejemplos de un tipo que ya se carga de verdad |
| `POST registros` `{tipo, demo, expectedRev, registro, clave?, revisado?}` | Quien escribe ese tipo | 201 `{registro}`; 200 si repite un envío ya guardado. Con `soloHistorial: 1`, el dato era de una hora anterior a la del vigente: quedó en el historial y no cambia lo que se ve ([cuál vale](#cuál-versión-vale)) |
| `POST registros/lote` `{tipo, demo, filas: [{expectedRev, registro, clave?, revisado?}]}` | Quien escribe ese tipo | Hasta 500 filas, todas o ninguna. `soloHistorial` dice cuántas no cambiaron lo que se ve |
| `GET historial?id=&antes=`, `GET exportar?tipo=` | Quien escribe ese tipo | Las revisiones con autor y hora, de a 200: si `sigue` no es nulo hay más, y se piden con `antes=` y ese número; un CSV, con las horas en UTC y el título de esas columnas que lo dice |
| `GET cuentas`, `POST cuentas` `{accion, usuario, expectedRev, cuenta?}`, `GET cuentas/ingresos?usuario=`, `GET cuentas/registro`, `GET cuentas/exportar?que=` | `admin` | Las cuentas, sus cambios, desde dónde entra cada una, el registro de uso y su CSV ([cuentas](#las-cuentas)) |
| `POST invitacion` `{token, crear?}` | Quien tiene el enlace | De quién es la invitación; con `crear: true`, la contraseña, una sola vez |
| `GET cifrado`, `POST cifrado` `{huella}` | `admin` | Cómo van los indicadores cifrados y con qué conexión se entra; con la huella de la copia guardada, cifra hasta 100 de los que ya estaban. Con `{empezar, huella, faltan}`, aparta lo que ya no se puede leer ([cifrado](cifrado.md)) |
| `GET config`, `POST config` `{expectedRev, config}` | `admin` | Vencimientos, peligros, reglas y cortes de acción |
| `POST ingesta/externo`, `POST ingesta/publico`, `POST ingesta/prospectiva`, `POST ingesta/tormentas`, `POST ingesta/radar` | El robot | 201 si es más nuevo; 200 si es idéntico; 409 si no es más nuevo. Los tres primeros dicen con `demo` si son un ejemplo, que en modo `real` se rechaza; el de tormentas y el de radar, siempre `false`: son datos públicos y de verdad en cualquier modo. Al guardar esos y el público se borra el anterior |
| `GET salud` | Público | `{"configurado", "horasDesdeExterno", "horasDesdeProspectiva", "horasDesdePublico", "horasDesdeTormentas", "horasDesdeRadar", "horasDesdeAlimentos", "indicadoresLegibles"}` |
| `GET tormentas` | Público | El último documento `tablero-tormentas/1` ([tormentas](../tormentas.md)) o `null`; se guarda 60 s en la caché de Cloudflare |
| `GET radar` | Público | El último documento `tablero-radar/1` ([tormentas](../tormentas.md#radar-a-2-horas-qué-se-dice-y-qué-no)) o `null`; con la misma caché |
| `GET publico` | Público | El último `tablero-publico/1` tal cual: agua, vías, combustible, medicinas, precios y protestas. Lo arma el robot (`ext_publico.py`) y, al recibirlo, se rechaza entero si trae una fuente fuera de la lista de `functions/_lib/tablero-publico.js`, algo anotado a mano o un campo fuera del contrato. `null` si no hay documento; se guarda 60 s |

`registro` lleva solo lo que escribe la persona (`corte`, `nota` y los campos del tipo). El servidor pone `tipo`, `id`,
`rev` y `autor`. `clave` hace falta en `medida` y `registro_externo`, que no cuelgan de una sede: de 1 a 40 letras
minúsculas, números o guiones.

| Código | Cuándo |
|---|---|
| 400 | Datos por corregir: `fallas: [{fila, campo, mensaje}]`. No se guardó nada |
| 401 / 403 | Sin sesión / la cuenta no tiene ese permiso, o la petición viene de otro sitio |
| 409 | Otra persona guardó antes (`vigente` y `conflictos` traen lo suyo), o el registro no corresponde al modo |
| 413 | Más de 32 KB por envío, 768 KB en `registros/lote` o 1,5 MB en la ingesta |
| 422 | Se confirmó tres veces seguidas sin cambios: hay que revisar campo por campo y enviar `revisado: true` |
| 428 | Falta `expectedRev` (0 si el registro es nuevo) |
| 429 | Tras 8 ingresos fallidos por usuario o 30 por IP en 15 minutos, o si una cuenta guardaría más de 5000 filas en una hora |
| 503 | La base no responde, llegó a su límite diario o falta configurarla |

### La ingesta

```
POST /api/tablero/ingesta/externo
Authorization: Bearer <TABLERO_INGESTA_TOKEN>
X-Tablero-Sha256: <sha256 en hexadecimal del cuerpo, byte por byte>
```

El cuerpo es el documento, de 1,5 MB como máximo, guardado tal cual. `demo` dice solo si los datos de ese
documento son inventados: en modo `demo` entran los dos y se lee el más nuevo; en modo `real`, un ejemplo se rechaza (409). También se rechaza
si `generadoEn` no es más nuevo que el último (409), si está más de 2 minutos en el futuro (un reloj adelantado frenaría a
los siguientes) o si le falta la forma mínima (400): `fuentes` e `indicadores`, o `corridas`, con algo adentro, estados
conocidos y rangos de 0 a 3 o `null`. Así un robot roto no reemplaza al último documento bueno. El esquema completo lo
valida cada robot antes de enviar. El token no lee nada ni toca lo que cargan las áreas.

`ingesta/alimentos` recibe los archivos de «Alimentos» en un solo documento, y se conserva solo el último. La abre `TABLERO_NUBE_TOKEN`, el token de las lecturas de
[Google Cloud](nube.md), que además abre `externo` y `publico`, y ninguna otra.

`ingesta/tormentas` e `ingesta/radar` tienen su propio token, `TABLERO_TORMENTAS_TOKEN`: vive en la computadora que las calcula
([tormentas](../tormentas.md#el-reloj)) y no abre las otras dos. `ingesta/tormentas` acepta además `TABLERO_TORMENTAS_RESPALDO_TOKEN`, el del
[respaldo al lado de n8n](../tormentas.md#el-respaldo-al-lado-de-n8n): está en un servidor ajeno y se puede anular sin parar a los otros. Un secreto que se borra deja de valer al terminar la
publicación siguiente. En la dirección de un despliegue (`<código>.enso-peru.pages.dev`) la ingesta responde 403: ese despliegue recuerda los secretos de su día. Si faltan, solo esa entrada
responde 503.

### Cuál versión vale

Vale el dato más nuevo **por su hora** (`corte`), no el último que se guardó:

- Uno de antes, guardado después, queda en el historial y no cambia lo que se ve. La consola lo avisa antes de enviarlo y lo dice al guardar.
- Con la misma hora, o hasta 5 minutos antes, vale el último que se guardó: es una corrección o un reloj atrasado.
- Si lo que vale tiene mal la hora, se corrige guardándolo de nuevo con la hora de ahora. No puede quedar uno con fecha futura: más de 5
  minutos adelante se rechaza.
- Si un formulario pasó más de una hora abierto y nadie tocó la hora del dato, la consola pregunta antes de ponerle la de ahora.

### Cómo leer `faltantes`

El `id` de un registro es `tipo:ambito`. Un registro **vencido sigue en `registros`** y además está en `faltantes` con
su `ultimoCorte`; uno que nunca se reportó está solo en `faltantes`, con `ultimoCorte: null`. Quien dibuja debe mirar
`faltantes` antes de dar un registro por vigente. Los registros de una sede inactiva no salen.

Pasados 2 días (12 horas el externo, que llega cada 15 minutos) se conserva un documento por día, hasta los 60: el primero desde las 07:00 de Lima, que ya trae el corte de las 07:00.
El más nuevo no se borra nunca. La ingesta responde en `baseMB` cuánto ocupa la base, y `tablero-vigila.cjs` abre una incidencia si pasa de 350 MB.

En salud, `suprimidos` lista los totales que son de 1 a 4: su `null` se lee «menos de 5». Un `null` que no está en la
lista se lee «no se sabe». `suprimido` dice si la lista lleva algo. Los registros de antes del 25 de diciembre de 2026 no
guardaron la lista: al leerlos, todos sus `null` cuentan como «menos de 5» si `suprimido` era `true` (T96). El
documento entero siempre sale con la lista; una copia guardada antes de ese día no la trae, y `validar.py` la rechaza.

### Levantarlo en local

`node python/tests/js/dev-server.mjs --site public --port 8788` atiende también `/api/tablero/*`, con una base en
memoria. Lee del entorno `TABLERO_USERS`, `TABLERO_INGESTA_TOKEN`, `TABLERO_NUBE_TOKEN` y `TABLERO_TORMENTAS_TOKEN` (32 caracteres o más cada uno) y
`TABLERO_MODO` y `TABLERO_HECHOS`.

## La consola

`/admin/tablero.html`. Cada cuenta ve solo lo que puede cargar. Al salir vacía la página, y dice «Sesión cerrada» solo si
el servidor lo confirma. Mientras no lo confirme queda en el navegador la marca `salida-pendiente-tablero`, sin cuenta ni
datos: con ella, al recargar se cierra la sesión. No guarda nada más.

| Situación | Qué hace |
|---|---|
| La mañana de muchas agencias | «Llenar las N que faltan» guarda lo mismo en todas; se quitan las que están distinto y se llenan aparte. Diez agencias con una cerrada: 9 acciones solo con teclado, medidas en `test_tablero_carga.py` |
| El día siguiente | «Llenar las N que vencieron» es el mismo formulario; las que la última vez decían otra cosa que la mayoría empiezan sin marcar |
| Nada cambió | «Sin cambios desde la última carga» enseña cada valor antes de renovar la hora. A la cuarta vez seguida, esas filas van aparte con todos sus campos y piden una marca, «Revisé cada campo y siguen igual» |
| Dos personas a la vez | La segunda ve los campos que no coinciden, con las dos versiones, y elige; hasta entonces no se guarda nada |
| Se guardó, pero la respuesta no volvió | Guardar otra vez lleva la hora del primer intento y el servidor lo reconoce: «Ya estaba guardado». No se presenta como un cambio de otra persona |
| Se agrega algo que ya existe | «Tumbes ya tiene un registro…» o «Ese código ya existe», con un botón para abrirlo. No ofrece reemplazarlo |
| Un valor raro (reapertura pasada, abierta con clientes sin atender, más clientes que en un día normal, «Sin daño» con daños, un año equivocado) | Lo enseña una vez y se puede guardar así. No es una regla del servidor |
| Se cae la red o vence la sesión | Lo escrito sigue en la página, también al cambiar de pestaña sin red. Solo lo recupera la misma cuenta: con otra, se borra |
| Cambiar de pestaña, «Atrás», «Volver sin guardar», «Salir» o recargar con algo escrito | Pregunta antes. «Atrás» vuelve a la lista, no se va de la consola |
| Otra pestaña entró con otra cuenta | No se guarda: cada envío dice qué cuenta muestra la página (`X-Tablero-Usuario`) y el servidor responde 409 si la sesión es de otra |
| De 1 a 4 en un total de salud del personal | El campo pasa a «menos de 5» y el número no sale del navegador |
| Catálogo de sedes | Se pega desde Excel o desde el CSV que la misma consola descarga. Las columnas se unen por nombre; antes de guardar se ve qué es nuevo, qué cambia y qué está mal. Una columna que no viene deja el valor como está; una que no se reconoce no se envía. Se guarda todo o nada, hasta 500 filas |

Guías de una página: [canales](guias/canales.md), [mantenimiento](guias/mantenimiento.md), [personas](guias/personas.md),
[seguridad](guias/seguridad.md), [gestión del riesgo](guias/gestion-riesgo.md) y [seguimiento](guias/seguimiento.md).

Una sede cuyo punto cae fuera de su distrito recibe un aviso, no un rechazo. Se compara con el rectángulo del distrito
(`public/admin/tablero-distritos.json`, que genera `python -m tools.tablero_distritos`): detecta 9 de cada 10 sedes puestas
en el distrito vecino, sin falsas alarmas y con 25 KB. Los polígonos detectaban casi todas, pero daban entre 4 % y 11 %
de falsas alarmas por la simplificación.

En un campo con decimales, un número con dos lecturas posibles, como «3,800», se devuelve para que la persona lo escriba sin
separar los miles. En un campo entero se lee 3800.

## Los indicadores que se escriben directamente

Un total del frente interno («Locales cerrados») se puede escribir sin pasar por las agencias, en la pestaña «Frente interno: indicadores» de la consola: tema,
indicador de la lista o uno nuevo, valor, unidad si hace falta, fecha y hora, y comentario. «Pegar varios a la vez» acepta una fila por valor, con las columnas
en ese orden, separadas por punto y coma o copiadas de Excel.

- **Son siempre de verdad.** Se guardan con `demo: false` aunque `TABLERO_MODO` siga en demostración; con `demo: true` se rechazan (409). Aquí tampoco va
  ninguna cifra: los ejemplos de las pruebas son inventados.
- **No vencen.** El último valor, por su fecha y hora, queda en el tablero hasta que alguien escriba otro, siempre con su fecha.
- **No se borran.** Tampoco los de salud, que aquí no siguen la regla de los 90 días ni la de la segunda aprobación (T1532).
- **Se guardan cifrados** cuando `TABLERO_CIFRADO` tiene una llave. Sin la que toca, `indicadores.ilegibles` dice cuántos no se pudieron leer y no sale ningún número de ellos ([cifrado](cifrado.md)).
- **Cada hora es un valor.** Uno pasado entra en su lugar y no cambia el último. Guardar a la misma hora corrige, y «Quitar» deja esa hora sin valor. En el
  historial queda todo.
- **El cambio dice contra qué.** «+5 % (vs semana anterior)» si hay un valor de entre 7 y 14 días antes; si no, contra el anterior, con su fecha. Desde cero dice
  «De 0 a 5».
- **Reemplazan a la cuenta por agencia de su tema** en «Cómo amaneció». Los temas sin ningún dato van juntos en una línea.
- **Quién los recibe.** Quien ve el frente interno entero. Una cuenta sin él, o con solo «Lo que viene», recibe `indicadores: null`.

**Cómo viajan.** En `estado.indicadores` (`tablero-indicadores/1`: `{schema, generadoEn, indicadores: [{id, tema, nombre, unidad, sentido, corte, valor, comentario,
serie}]}`), sin autor. `serie` trae los valores en orden, hasta 30 de cada uno: los 8 más nuevos, el que se compara con el último y, hacia atrás, el último de cada día. Se eligen entre las 120 revisiones más nuevas. Lo arma `functions/_lib/tablero-indicadores.js`.

Donde llegan, el frente interno de ejemplo deja de dibujarse junto a lo de verdad: sus bloques quedan sin dato (`sinInventado`, en `afuera.js`).

## Los hechos externos a mano

Lo que dijo una fuente pública y el tablero no lee solo, o los detalles que le faltan a un dato oficial. Los campos están en
`public/admin/tablero-campos.js` y en [el esquema](contrato/interno.schema.json).

| Campo | Regla |
|---|---|
| `fuenteClase` | `campo`, lo que vio el equipo, puede ser interno: solo lo ve quien ve lo interno y quien lo escribió, en las pantallas y en la consola |
| `fuente`, `vigenteHasta` | Siempre. Un hecho sin fuente no entra, y ninguno queda para siempre |
| `ambito` | El lugar se busca por su nombre y la consola pone el código. El servidor rechaza un código que el INEI no tiene |
| `confirmacion` | `confirmado` o `por_confirmar`. Lo que está por confirmar se ve, pero no sube el color de un tema: por eso no admite `rango` |
| `valor` y `unidad` | Un conteo. Va con su unidad y **nunca se suma** a una cifra oficial |
| `danos` | Solo con fuente `institucion` o `medio`. Siete cifras, con las definiciones del [EDAN Perú](https://faolex.fao.org/docs/pdf/per182784anx.pdf): vacío es «no se sabe» y 0, que no hubo |
| `detalle` | Lo leen las pantallas. La `nota`, no: queda en la consola |
| `situacion` | `en_curso`, `termino` o `anulado`. Lo anulado sale de las pantallas y sigue en el historial |
| `referencia` | El `id` del dato oficial que detalla. La consola lo sugiere; decide la persona |
| `enlace` | Solo `https://`. No se suben archivos |

**Dónde se ven.** En el detalle de cada tema, arriba, en «Anotado por el equipo»: quién lo dijo, si está confirmado, desde
cuándo, hasta cuándo vale, los daños y el dato oficial al que se refiere. Lo oficial va debajo, aparte.

**Cómo viajan.** En `estado.hechos` (`tablero-hechos/1`: `{schema, generadoEn, total, hechos}`), aparte de `interno` y sin
autor, revisión ni nota: los campos que salen están nombrados uno por uno en `functions/_lib/tablero-hechos.js`. Así los recibe también
quien no puede ver lo interno. Van los 300 más nuevos y `total` dice cuántos hay de los que esa cuenta puede ver.

**La nota y el autor.** En `registros`, `historial`, `exportar` y el choque entre dos personas, solo los recibe quien ve lo interno o quien
escribió esa revisión; los demás reciben `autor: null` y la nota vacía. Si otra cuenta edita el hecho, la nota de antes queda en el historial.

**Códigos de agencia.** `hecho`, `detalle`, `fuente`, `unidad` y el nombre del lugar se rechazan si, después de «agencia», «sede», «cajero»,
«almacén» u «oficina», viene una palabra con cifras, exista o no. A quien ve lo interno se le compara además con el catálogo. A quien no lo ve, nunca:
el rechazo le diría qué códigos existen.

**Una página de antes de estos campos** recibe 409 si va a escribir sobre un hecho que ya los tiene: los borraría.

**`TABLERO_HECHOS`.** En modo `demo` todo lo que se carga es inventado y las pantallas no lo muestran junto a datos oficiales
de verdad. Con `TABLERO_HECHOS` = `real`, los hechos externos se guardan como reales aunque `TABLERO_MODO` siga en `demo`; las
agencias, las personas y lo demás siguen siendo inventados. Sin la variable, o con otro valor, todo queda como antes. Quitarla
los esconde sin borrarlos. Con ella y `TABLERO_MODO` = `demo`, un hecho de verdad con
`fuenteClase` `campo` se rechaza y el formulario no lo ofrece: puede ser interno. Con ella, cada envío dice `demo: false` o `demo: true`; si falta, 409. `GET me` dice en `hechos` cuál rige, y la consola lo muestra en la franja de arriba.

**Posibles repetidos.** Antes de guardar, el navegador compara el hecho con lo oficial y con lo ya anotado: mismo tema, lugares que se
contienen y no más de 3 días de diferencia. Solo avisa: no une, no borra y no impide guardar. Si no pudo comparar, dice por qué.

**Los registros de antes** se leen con el formulario nuevo: siguen en curso, sin detalle ni daños, y «por confirmar» salvo que
trajeran un nivel de la institución. Uno con cifra y sin unidad se lee, pero para volver a guardarlo hay que escribir la unidad.

**Volver a la versión anterior** con hechos ya guardados (probado contra la de `cb0f9b89`, con un hecho en cada tema nuevo): nada falla ni se
borra. Con `TABLERO_MODO` = `demo` esa versión no los muestra ni deja editarlos, y al volver a publicar esta reaparecen. Con `real` los muestra
como los de antes, también en los temas nuevos, pero no entiende `situacion` ni `confirmacion`: los anulados vuelven a verse y los que están por
confirmar no lo dicen. Lo que se edite ahí pierde los campos nuevos, que quedan en el historial. Antes de volver atrás en `real`, conviene poner a los
anulados una fecha de `vigenteHasta` que ya pasó.

**Lo que el esquema no dice.** Un nivel «por confirmar», una cifra sin unidad y daños con otra clase de fuente cumplen el esquema; los rechazan
el formulario y el servidor.

## Quién lee y quién escribe

La tabla está en `functions/_lib/tablero-permisos.js` y es la única. Una cuenta puede tener varios roles.

| Tipo | Escribe | Lee además |
|---|---|---|
| `sede` | gestion_riesgo, admin | todos |
| `continuidad` | canales, gestion_riesgo | lectura, seguimiento, seguridad |
| `infraestructura` | mantenimiento | lectura, seguimiento, gestion_riesgo, canales |
| `salud_personal` | personas | lectura, seguimiento |
| `equipo_seguridad` | seguridad | lectura, seguimiento |
| `entorno` | seguridad, gestion_riesgo, canales | lectura, seguimiento |
| `inspeccion` | gestion_riesgo | lectura, seguimiento, mantenimiento |
| `medida` | seguimiento, admin | todos |
| `indicador` | seguimiento, admin | lectura, y toda cuenta con lo interno en «Cómo amaneció», «Detalle» o «Indicadores» |
| `registro_externo` | externo; en las cuentas del secreto, también seguimiento y gestion_riesgo | todos |

`pedir_datos` no lee ni escribe ningún tipo: solo da el botón [«Pedir datos»](pedir-datos.md) en las pantallas que la cuenta ya ve.

`admin` configura, pero no ve la salud del personal, salvo los totales del país que se escriben como `indicador`. La leen `personas`, `seguimiento` y toda cuenta con lo interno en «Cómo amaneció»,
«Detalle» o «Indicadores». Al dar uno de esos permisos la consola lo avisa, la cuenta queda con la marca «Lee salud del personal» y el registro lo dice.
Eso alcanza en `demo`. Con `TABLERO_MODO=real` haría falta que lo apruebe una segunda persona, y mientras eso no esté hecho el servidor no la da a nadie desde la consola: ni al
crear, cambiar, alargar, reactivar o invitar, ni al abrir una invitación que quedó pendiente. Una cuenta de la consola que la tenga desde `demo` queda cerrada: no entra, su sesión deja de valer y sale en «Por atender» hasta que se le
quite ese permiso, lo que siempre se puede. Las de `TABLERO_USERS` siguen igual, y las que la leen no se pueden pasar a la consola. **Antes de pasar a `real`**,
revisar el filtro «Lee salud del personal» para que nadie se quede afuera sin saberlo.

## Las cuentas

Hay dos orígenes, y conviven:

| Origen | Dónde está | Quién la cambia |
|---|---|---|
| Secreto | `TABLERO_USERS`, en Cloudflare. Las de siempre: misma contraseña y mismos permisos | Quien entra a Cloudflare. Las que ahí tienen `admin` son las **cuentas de rescate**: el sitio no las cambia nunca |
| Consola | La tabla `cuentas` de `TABLERO_DB` | Quien administra, en la pestaña «Cuentas». Nadie cambia la suya |

Si un usuario está en los dos, vale la consola, salvo que sea de rescate. Cambiar desde la consola una cuenta del secreto la
pasa a la tabla con la misma contraseña.

**Qué lleva una cuenta:** usuario, nombre y correo (opcionales, cada uno por separado), `permisos` `{roles, pantallas, interno}`, desde cuándo y hasta cuándo
(`desde`, `vence`) y estado (`activa`, `suspendida`, `baja`). Las pantallas son `amanecio`, `viene`, `detalle` e `indicadores`;
lo público no pide cuenta. Sin pantallas no se ve ninguna. Lo externo va entero a cualquier pantalla, porque son datos
oficiales ya publicados y la cinta de alertas no se le puede esconder a nadie. La proyección va solo con `viene`, y lo interno, solo con `interno` y
solo los tipos que usan esas pantallas.

| Tabla | Una fila por | Para qué |
|---|---|---|
| `cuentas` | usuario | Lo de ahora. El correo, si lo hay, no se repite entre las que no son baja. Sin nombre o sin correo se guarda nulo |
| `cuentas_historia` | (usuario, `rev`) | Cada cambio de permisos. Solo se agrega: dos disparadores rechazan cambiar o borrar. No lleva nombre ni correo |
| `cuentas_guardia` | una sola | Su `CHECK` anula el cambio que dejaría a nadie administrando sin plazo |
| `invitaciones` | usuario | La huella del enlace y hasta cuándo sirve: 72 horas, una vez |
| `vistos` | (sesión, qué) | Para anotar una vez por sesión, y no en cada consulta, qué se miró |
| `actualizaciones` | pedido de datos | Los del último día, para que haya uno a la vez y se respeten las pausas ([pedir datos](pedir-datos.md)) |

Son tablas nuevas: ninguna de las que existían cambia. Se crean solas en el primer uso.

**Lo que ve cada quien en la página.** Solo sus pestañas; un enlace a una pantalla que no incluye queda como texto, y una dirección guardada
lleva a la primera que sí, con el motivo. Sin lo interno, «Frente interno» no sale ni en «Personalizar», y lo demás toma su ancho. El permiso
manda sobre la vista guardada en el navegador, que no se borra: ahí puede entrar después otra persona. Un cambio de permisos se nota en la
consulta siguiente, en menos de un minuto.

**Antes de publicarlo por primera vez.** Crear los tres índices de `auditoria` escribe 3 filas por cada fila que ya tiene, y el plan gratuito da
100 000 al día. Contarlas en la consola de D1 con `SELECT COUNT(*) FROM auditoria`; si pasan de 10 000, crear antes un índice por día con
las órdenes `CREATE INDEX` de `functions/_lib/tablero-base.js`.

**Volver atrás sin dejar a nadie afuera.** Al publicar la versión anterior:

| Cuenta | ¿Entra? |
|---|---|
| Del secreto, nunca cambiada en la consola | Sí, como siempre |
| De rescate | Sí. Solo si antes tuvo una fila en `cuentas`, no: ver abajo |
| Creada en la consola | No, hasta que se vuelva a publicar esta versión: la anterior no la conoce |
| Del secreto que ya pasó a la consola | No, a propósito: ahí tendría los permisos que se le quitaron. Lo impide el disparador `sesiones_solo_del_panel` |

Para que entren también las que pasaron, en este orden:

1. Sacar de `TABLERO_USERS` las cuentas suspendidas, vencidas o dadas de baja en la consola. Si no, vuelven a entrar.
2. Publicar la versión anterior. Mientras esta siga publicada, su limpieza de cada hora repone el disparador.
3. En la consola de D1: `DROP TRIGGER sesiones_solo_del_panel`.

Al volver a esta versión el disparador se repone solo, a más tardar una hora después del primer ingreso o envío. Para no esperar, se pega en la
consola de D1:

```sql
CREATE TRIGGER IF NOT EXISTS sesiones_solo_del_panel BEFORE INSERT ON sesiones
  WHEN NEW.role NOT LIKE 'panel:%' AND NEW.role NOT LIKE 'rescate:%' AND EXISTS (SELECT 1 FROM cuentas WHERE usuario = NEW.username)
  BEGIN SELECT RAISE(ABORT, 'la cuenta se maneja desde la consola'); END;
```

No hace falta borrar ninguna tabla.

**Solo en la dirección del sitio.** Cloudflare deja abierto cada despliegue anterior en su propia dirección. Ahí solo responde lo público:
entrar, abrir una invitación o usar una sesión da 403 y dice cuál es la dirección.

### Quién entró, cuándo y desde dónde

De cada ingreso, bueno o fallido, y de cada contraseña creada, se guardan la hora, la IP, el país, la región y la ciudad que calcula Cloudflare, la red (por ejemplo, el
operador) y el navegador con su sistema. Nada de eso le pide permisos ni pasos a quien entra, y no se usan huellas del equipo ni la ubicación del
teléfono. «Ver ingresos» muestra, por cuenta, cuántas veces y en cuántos días distintos entró, y si entró desde un país donde no se la
había visto en 30 días: sale en la lista, en «Por atender». Cada persona ve al entrar cuándo y desde dónde fue su ingreso anterior.

La IP, el lugar, la red y el navegador se borran a los 30 días. Quién entró y cuándo, no. La ubicación por IP es aproximada: con datos móviles o una VPN
puede salir otra ciudad o país. Por eso avisa y no bloquea.

**¿Alcanzaba con ajustes de Cloudflare?** No, por dos motivos: Cloudflare no sabe qué cuenta entró, solo desde qué IP; y el cortafuegos, el
límite de solicitudes y el modo contra robots se aplican a un dominio propio, no a `pages.dev`
([dominios en Pages](https://developers.cloudflare.com/pages/configuration/custom-domains/)). Lo que sí se puede sumar con ajustes es
[Cloudflare Access](https://developers.cloudflare.com/pages/platform/known-issues/#enable-access-on-your-pagesdev-domain) delante de la consola: un segundo candado, con un paso más al entrar.
Contra robots ya están el bloqueo de 15 minutos tras los intentos fallidos y las contraseñas generadas al azar.

La tabla `auditoria` anota ingresos, intentos fallidos, salidas, descargas y cambios: cuenta, hora, registro e IP, nunca los
valores guardados. La excepción es la configuración, que queda con lo anterior y lo nuevo. La IP se borra a los 30 días.

«Descargar CSV» baja el registro entero con el filtro puesto. El servidor lo da en partes de 5000 filas y la consola las junta; cada parte
queda anotada como una descarga. Si una parte falla, no se guarda ningún archivo y la pantalla lo dice. Quien pide `cuentas/exportar?que=registro` por
su dirección recibe una parte: si faltan filas, la última línea del archivo lo dice y `X-Tablero-Sigue` trae el `antes=` de la siguiente.

## Decisiones y lo que se cede

| Decisión | Por qué | Qué se cede |
|---|---|---|
| La salud va en `registros_salud`, aparte de `registros` | `registros` solo se agrega (dos disparadores de la base rechazan cambiar o borrar) y la salud se borra a los 90 días: las dos reglas no caben en una tabla | Una tabla más |
| `demo` es parte de la clave de cada tabla | Al pasar a datos reales, lo inventado deja de verse sin borrar nada | Las filas de demostración siguen ocupando espacio |
| En modo `demo`, los códigos de sede deben empezar con `DEMO-` | La marca `demo: true` la pone la consola: por sí sola no frena a quien escriba una sede real | Nada: es sintético |
| Un total de enfermos, internados o críticos que deja a menos de 5 personas fuera no se guarda | «6 enfermos de 6» señala a los seis. La ausencia sí se guarda: es lo que se necesita para decidir | En un departamento muy chico el tablero dice «no se sabe» |
| Un departamento de 1 a 4 personas no guarda ningún total | Con una sola persona, «menos de 5 enfermos» dice que es ella | De ese departamento el tablero solo muestra la dotación |
| Los textos libres rechazan 8 dígitos seguidos o un celular | Es la forma de un DNI o de un teléfono | No detecta nombres: la ayuda del campo pide no escribirlos |
| Salud sin nota | Una frase puede señalar a una persona | Se pierde el comentario |
| El CSV y el historial son solo para quien escribe el tipo | Con una cuenta de lectura robada no se descarga todo ni se comparan días | Quien solo lee pide el CSV al área |
| Una tabla de campos (`public/admin/tablero-campos.js`) para el navegador y el servidor | Un campo nuevo se dibuja, se valida y se guarda con una línea | El nombre de las preguntas es público |
| Las 500 filas viajan como un parámetro JSON que abre `json_each` | D1 admite 100 parámetros por consulta: así son 4 sentencias en una transacción, en vez de más de 1000 | El SQL es menos obvio |

Provisional hasta que alguien lo confirme: los vencimientos, el orden de los peligros, la tabla de permisos, que los
cajeros no reporten por su cuenta, y que un hecho externo vencido se vea dos días y una medida terminada, treinta.

## Cuánto ocupa

Límites del plan gratuito de D1 consultados el 24 de diciembre de 2026
([límites](https://developers.cloudflare.com/d1/platform/limits/),
[precios](https://developers.cloudflare.com/d1/platform/pricing/)): 500 MB por base, 100 000 filas escritas y 5 millones
leídas al día. Tamaño medido en SQLite con una nota de 60 caracteres e índices: 409 bytes por fila de continuidad, 289
de entorno y 357 de infraestructura.

| Qué | A 180 días |
|---|---|
| 500 sedes al ritmo de los vencimientos (2 de continuidad, 4 de entorno y 1 de infraestructura al día) | 210 MB |
| El documento externo: unos 50 de las últimas 12 horas y 60 cortes, a 1,1 MB (el 28 de diciembre pesaba eso) | 121 MB |
| La prospectiva: 8 y 58, a 370 KB | 25 MB |
| **Total** | **356 MB de 500** |

Hasta el 28 de diciembre se contaba con 100 KB por documento, y se guardaban 7 días completos y un corte diario sin fin: con 1,1 MB
eran 375 MB a los 180 días, 585 con lo de las áreas, y crecía. Ahora los documentos dejan de crecer a los 60 días; lo que sigue
creciendo es lo de las áreas. Con el documento en su tope (1,45 MB) serían 395 MB. **Se cede** la historia de hace más de 60 días y las horas de hace más de
2: ninguna pantalla las lee, y lo que se borre se recupera solo 7 días (*Time Travel*). En filas son unas 14 000 escritas al día de 100 000.

## Puesta en marcha

La hace quien administra la cuenta de Cloudflare. Hasta tener la aprobación de Seguridad de la Información,
`TABLERO_MODO` queda en `demo`.

1. **Base.** *Storage & Databases → D1 → Create*, nombre `enso-tablero`. Las tablas se crean solas al primer uso.
2. **Vínculo.** *Workers & Pages → el proyecto → Settings → Bindings → Add → D1*: nombre `TABLERO_DB`, base `enso-tablero`.
3. **Cuentas.** `cd python && python -m tools.tablero_cuentas --out <carpeta fuera del repositorio> --cuenta canales1=canales …`
   escribe `TABLERO_USERS.json` (solo hashes) y las contraseñas aparte. Pegar el JSON en *Variables and Secrets* como
   secreto `TABLERO_USERS`.
4. **Token del robot.** Un valor al azar de 32 caracteres o más (`openssl rand -hex 32`), el mismo en dos lugares:
   secreto `TABLERO_INGESTA_TOKEN` en Cloudflare y secreto `TABLERO_INGESTA_TOKEN` en GitHub Actions.
5. **Modo.** Variable `TABLERO_MODO` = `demo`. Rige lo que cargan las áreas; lo de afuera es de verdad en los dos modos. Para que
   los [hechos externos a mano](#los-hechos-externos-a-mano) también lo sean, variable `TABLERO_HECHOS` = `real`.
6. Volver a desplegar y abrir `/api/tablero/salud`: debe decir `"configurado":true`.
7. **Tormentas** (opcional). Se calculan en una Mac, con su propio secreto, `TABLERO_TORMENTAS_TOKEN`: cómo se instala y dónde
   se pega, en [tormentas](../tormentas.md#el-reloj). Mientras no llegue un cálculo, su página dice que no hay ninguno.

Para llenar las pantallas con datos inventados: una cuenta con los roles `canales`, `mantenimiento`, `personas`,
`seguridad`, `gestion_riesgo` y `seguimiento`, y

    cd python && TABLERO_DEMO_CLAVE=… python -m tools.tablero_demo --url https://<el sitio> --usuario <la cuenta>

Carga diez agencias `DEMO-…` con el corte de ayer y el de hoy, y solo funciona con `TABLERO_MODO` = `demo`. Los cortes
vencen: conviene repetir la orden el día que se vaya a mostrar.

Opcional: Cloudflare Access delante de `/admin/tablero*`, `/tablero*` y `/api/tablero*`, dejando fuera
`/api/tablero/ingesta/*`, `/api/tablero/salud`, `/api/tablero/publico` y `/api/tablero/tormentas`, con `TABLERO_ACCESS_EQUIPO` y `TABLERO_ACCESS_AUD`. La API comprueba la firma del pase.

## Respaldo, restauración y salida

```
npx wrangler d1 export enso-tablero --remote --output tablero.sql   # respaldo completo, con la auditoría
npx wrangler d1 execute otra-base --remote --file tablero.sql       # restaurar en una base vacía
npx wrangler d1 delete enso-tablero                                 # borrar todo
```

El respaldo lleva datos de salud y hashes de sesión: se guarda cifrado y se borra a los 90 días. D1 conserva además
copias propias (*Time Travel*) por 7 días en el plan gratuito y 30 en el de pago.

El archivo es SQL de SQLite. Para mudarse se copian `functions/_lib/tablero*.js`, `functions/_lib/sesion.js`,
`functions/api/tablero/` y `public/admin/tablero*`. La consola usa además `public/admin/admin.css`, `public/admin/consola.js`,
`public/admin/salida.js`, `public/assets/css/app.css` y el archivo publicado `data/geo/ubigeo.json`; las pantallas son `public/tablero/`, `public/assets/js/tablero/`,
`public/assets/js/lib/` y `public/assets/css/tablero.css`. Las dos subpestañas públicas usan además `public/assets/css/tablero/`,
`public/assets/peru-map.json`, `public/assets/distritos/`, `public/assets/tablero/lugares/` y los archivos publicados
`tablero/dengue/lista.json` y `tablero/dengue/resumen.json`, que cada publicación copia de la rama `data-dengue`.
