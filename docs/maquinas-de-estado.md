# Máquinas de estado implícitas

El sitio no tiene una biblioteca de estado: cada parte guarda su estado en variables, en el enlace (`#/ruta?…`), en
`localStorage`/`sessionStorage`, en atributos del DOM (`aria-pressed`, `hidden`, `data-*`) o en la base de datos de la
consola. Este documento las reúne como máquinas de estado: qué estados tiene cada una, qué la hace cambiar, dónde se
guarda y con qué otras choca. Sirve para revisar un cambio («¿qué estado nuevo crea esto?») y para depurar un estado
raro («¿cómo se llega aquí?»).

Al final están los [estados errados que se encontraron](#diagnóstico-estados-errados-y-sus-causas), su causa, la
corrección y la prueba que la cuida, las [cuatro revisiones adversarias](#cuatro-revisiones-adversarias) de esos
cambios y la [simulación de uso](#simulación-de-uso-noviembre-de-2026-segunda-revisión) (primera visita, uso diario,
semanal y mensual, con todas las pestañas revisadas después de cada paso) con sus propias revisiones.

Los diagramas son Mermaid (GitHub los dibuja). Las rutas de archivo son del repositorio.

## Inventario

| # | Máquina | Dónde | Estados | Se guarda en | Lo cambian |
|---|---|---|---|---|---|
| 1 | [Arranque y publicación](#1-arranque-y-publicación) | `public/assets/js/app.js` `boot`, `load` | cargando → lista · error de carga; por archivo: sin pedir → pidiendo → leído · de otra publicación · fallo de red | memoria (`S`) | la red, el pipeline |
| 2 | [Ruta y ciclo de una vista](#2-ruta-y-ciclo-de-una-vista) | `app.js` `render`, `onAddress`; `lib/ruta.js`, `lib/lugar.js`; `sitio.js` `enterView`/`viewReady` | entrar → pintada → `after` (datos) → lista (`view:ready`) · reemplazada; cómo llega la persona: nueva · estado · vuelve · repinta | el enlace (`#/ruta`), contador `rendering`, `history.state`; en `sessionStorage` `enso-lugares`, la altura de cada paso, y nada más | la persona, el tutorial, el selector de versiones |
| 3 | [Vigencia de cada dato](#3-vigencia-de-cada-dato) | `python/enso/freshness.py`, `app.js` `freshnessPanel` | al día · atrasado · vencido · sin dato (+ no aplica) | `dashboard.json` | el calendario de cada institución |
| 4 | [Versión de un experimento](#4-versión-de-un-experimento) | `public/assets/js/ab.js` `Session` | sin asignar → asignada → (vista previa) → elegida; eventos por visita | `localStorage` (`enso-*-version`, `enso-vista-*`), el enlace (`?sitio=`, `?version=`, `?vista=`) | la persona, un enlace, el tutorial, `/api/ab/defaults` |
| 5 | [Versión del sitio y selector](#5-versión-del-sitio-y-selector) | `public/assets/js/sitio.js` | A · B (· vista previa); panel cerrado · abierto | `localStorage` `enso-version-sitio`, `data-sitio` en `<html>` | el selector, `?sitio=` |
| 6 | [Medición anónima del uso](#6-medición-anónima-del-uso) | `sitio.js` `usage` | sesión nueva · seguida; reloj en uso · inactivo · oculto; envío | `sessionStorage` `enso-uso-sesion`, `localStorage` `enso-uso-visitas`, `enso-medicion-no` | el tiempo, la visibilidad, la casilla, DNT/GPC |
| 7 | [Menús y plegado de la versión B](#7-menús-y-plegado-de-la-versión-b) | `sitio.js` `openMenu`, `foldSections`, `clipLists` | menú cerrado · abierto; sección plegada · abierta; lista cortada · completa | DOM (`aria-expanded`, `.folded`, `.clipped`) | clic, teclado, foco, el tutorial (`fold:reveal`) |
| 8 | [Tutorial guiado](#8-tutorial-guiado) | `public/assets/js/tour.js` | inactivo · en curso · en pausa · completado; por paso: navegando → preparando → buscando → listo · demostrando | `localStorage` `enso-tour`, contador `gen` | la persona, la ruta, Esc, recargar |
| 9 | [Mapa de alertas de Noticias](#9-mapa-de-alertas-de-noticias) | `public/assets/js/alertmap.js` | vista resumen (A–D) · detalle (cuencas, distritos); detalle sin pedir → cargando → listo · falló; filtros | el enlace (`#/noticias?…`), `ab('mapa')`, `ab('noticias')` | la persona, el reloj (cada 5 min), el tutorial |
| 10 | [Fase de cada aviso](#10-fase-de-cada-aviso) | `alertmap.js` `phaseOf` | próxima → vigente → vencida; en curso → reciente; ocurrido | se calcula con el reloj | el reloj |
| 11 | [Pestañas y filtros de Noticias](#11-pestañas-y-filtros-de-noticias) | `app.js` `VIEWS.noticias` | oficial · Perú · mundo, con tipo, departamento y peligro | el enlace (`replaceState`) | la persona, el mapa |
| 12 | [Memoria de desastres](#12-memoria-de-desastres) | `public/assets/js/historico.js` `mount` | vista (resumen, cuencas, puntos, riesgo), área, filtros; datos de detalle sin pedir → cargando → listos · fallaron | el enlace (`#/memoria?…`), `ab('memoria')` | la persona, el tutorial |
| 13 | [Animación del mapa](#13-animación-del-mapa) | `public/assets/js/map.js` | en pausa · reproduciendo | el temporizador | la persona, la ruta, el fin de la serie |
| 14 | [Mi zona](#14-mi-zona) | `public/assets/js/zona.js` | sin lugar (con o sin «Volver a…») · lugar · código que no existe; ubicación: pidiendo → cercanos · error | el enlace (`#/zona?area=`), `localStorage` `enso-mi-zona` (y su nombre, que lee la tarjeta del Resumen) | la persona, el GPS, el tutorial (su ejemplo no se guarda) |
| 15 | [Boletín](#15-boletín) | `public/assets/js/boletin.js` | mapa · mosaico; departamento elegido | `ab('boletin')`, memoria | la persona |
| 16 | [Tema](#16-tema) | `app.js` `shell` | sistema · claro · oscuro | `localStorage` `enso-theme`, `data-theme` | el botón |
| 17 | [Consola: sesión y vista](#17-consola-sesión-y-vista) | `public/admin/admin.js`, `public/admin/salida.js` | sin API · sin sesión → ingresando → en la consola → cerrando → sin sesión · salida pendiente; pestaña; filtros | cookie `HttpOnly`, memoria, `localStorage` `salida-pendiente-tablero` y `salida-pendiente-lugares` | la persona, el vencimiento de la sesión |
| 18 | [Consola: correcciones de una nota](#18-consola-correcciones-de-una-nota) | `functions/_lib/geo-console.js` | automática → corregida/confirmada/nacional/extranjera (rev n) → deshecha; ingreso: libre → bloqueado | D1 (`corrections`, `current`, `attempts`) | revisores, el tiempo |
| 19 | [Suscripción al boletín](#19-suscripción-al-boletín) | `functions/_lib/boletin-subs.js`, `boletin.js` `wireToken` | (sin fila) → pendiente → activa → (borrada); pendiente → vencida a los 7 días; topes por dirección, conexión y día | D1 (`boletin_subs`, `boletin_limits`), la clave en el enlace (`#/boletin?confirmar=`, `?baja=`, `?preferencias=`) | la persona, el correo, el tiempo, la lectura de la lista |
| 20 | [Envío del boletín (n8n)](#20-envío-del-boletín-n8n) | `n8n/lib/boletin.js` `decide`/`nextState`/`settle`, nodos `boletin*.js` | por vía (principal, diaria, semanal, bienvenida): puntero de edición y período revisado; bandeja de salida (enviados, intentos, perdidos) | datos estáticos del flujo de n8n | el reloj de Lima, las ediciones del boletín, Gmail, la lista |
| 21 | [Página abierta y publicación nueva](#21-página-abierta-y-publicación-nueva) | `app.js` `checkPublication`, `renderBanner`, `freshnessPanel` | al día → vieja (más de 36 h); misma publicación → hay una más reciente | memoria (`S.newer`, `S.checkedAt`) | el reloj, la visibilidad de la pestaña, el pipeline |
| 23 | [Tormentas: cálculo y lugares propios](#23-tormentas-cálculo-y-lugares-propios) | `public/assets/js/tablero/tormentas/lectura.js` `vigencia`, `decide`, `espera`; `lugares.js`; `publico/tormentas.js` | cálculo: sin → normal → con demora → vencido; lugar: fuera · sin dato · tranquilo · a tiempo · ya | `localStorage` `tormentas-lugares/1`; el documento, en memoria | el reloj (cada minuto), la llegada de un cálculo, la persona |
| 24 | [Tablero: ingreso y sesión](#24-tablero-ingreso-y-sesión) | `public/assets/js/tablero/app.js` `retoma`, `entra`; `consulta.js`; `regreso.js`; `salida.js` | sin saber → ingreso · con sesión → vencida · sin permiso · otra cuenta → con sesión; saliendo → cerrada · la de otra sigue abierta · pendiente | cookie `HttpOnly`, memoria (`cuenta`, `expira`), `localStorage` `salida-pendiente-tablero` | la persona, el servidor, la hora de vencimiento, otra pestaña |
| 25 | [Tablero: consulta de cada minuto](#25-tablero-consulta-de-cada-minuto) | `tablero/consulta.js` `consultor`; `lecturas.js`, `avances.js`, `ayer.js` | quieto → pidiendo → al día · falló (queda lo anterior); por archivo: sin pedir → pidiendo → leído · falló | memoria | el reloj, la visibilidad, la red |
| 26 | [Tablero: qué pantalla se ve](#26-tablero-qué-pantalla-se-ve) | `app.js` `reparte`, `pantallaActual`; `acceso.js`; `publico.js` | ingreso · una de cuatro pantallas · una página pública; la pedida · otra porque no le toca · otra porque no existe | el enlace (`#/…`), el permiso | la persona, quien administra |
| 27 | [Tablero: modo sala](#27-tablero-modo-sala) | `tablero/sala.js` | fuera · girando · en pausa · esperando detrás del ingreso; controles a la vista · guardados | `localStorage` `tablero-sala`, clases `tb-sala` y `tb-quieta` | la persona, 30 s, 15 min sin uso, la pantalla completa |
| 28 | [Tablero: vista de cada persona](#28-tablero-vista-de-cada-persona) | `tablero/personalizar.js`, `preferencias.js`, `disposicion.js`, `pantalla-suya.js` | original · propia (guardada · sin poder guardar); comparando diseños; tema a la vista · quitado · quitado que vuelve porque empeoró | `localStorage` `enso-tablero-preferencias-v1` | la persona, otra pestaña, el dato |
| 29 | [Tablero: mapas](#29-tablero-mapas) | `tablero/mapa-vivo.js`; `app.js` `previsto`; `publico/tormentas.js` | capa · número elegido · departamento; dibujo: sin dato · espera · falló · país · detalle · departamento | memoria | la persona, los límites que llegan |
| 30 | [Tablero: «Pedir datos»](#30-tablero-pedir-datos) | `tablero/pedido.js`; `functions/_lib/tablero-actualizacion.js`; `cloudflare/reloj-tablero` | lista → reservada → pedida · programada · en curso · falló · incierta · apagado; en espera (persona, todos, fallo) | D1 (`actualizaciones`) | la persona, el reloj de Cloudflare, GitHub |
| 31 | [Tablero: cuentas e invitaciones](#31-tablero-cuentas-e-invitaciones) | `functions/_lib/tablero-cuentas.js`, `tablero-cuentas-admin.js`, `tablero-invitaciones.js` | pendiente · futura · activa · vencida · suspendida · de baja; invitación: vigente → usada · vencida · reemplazada | D1 (`cuentas`, `invitaciones`, `cuentas_historia`) | quien administra, la persona, el reloj |
| 32 | [Tablero: un registro cargado](#32-tablero-un-registro-cargado) | `functions/_lib/tablero-registros.js` `clasificar`; `public/admin/tablero*.js` | nueva · repetida · igual · por revisar · conflicto · oculta · de una página anterior | D1 (revisiones, sin borrar) | cada área, otra persona, otra pestaña |
| 33 | [Reportes de problemas](#33-reportes-de-problemas) | `public/assets/js/reportar/ventana.js`; `functions/_lib/qa-cambios.js`; `public/admin/reportes-estados.js` | borrador → guardado aquí → enviado · faltan imágenes; en el servidor: nuevo → aceptado → en curso → por probar → cerrado | IndexedDB del navegador, D1 (`reportes`) | quien prueba, quien clasifica, el plazo de borrado |

## Cómo se tocan entre sí

Las colisiones están casi todas en tres puntos: la ruta (todas las vistas viven en `#main` y se vuelven a pintar al
cambiarla), las sesiones de `ab.js` (la misma sesión la usan el selector, el mapa y el tutorial) y los
temporizadores que siguen vivos después de que su vista se fue.

```mermaid
flowchart LR
  subgraph Persona
    clic[clic, teclado]
    enlace[enlace compartido]
  end
  ruta((ruta #/…)) -->|hashchange| vista[2 · vista]
  selector[5 · selector de versiones] -->|repaint sin cambiar de ruta| vista
  tutorial[8 · tutorial] -->|navega| ruta
  tutorial -->|clic con data-tour-demo| sesiones[4 · sesiones ab.js]
  tutorial -->|fold:reveal| plegado[7 · plegado B]
  vista -->|view:ready| tutorial
  vista -->|load| datos[1 · publicación]
  selector -->|choose| sesiones
  enlace -->|?sitio= ?version= ?vista=| sesiones
  sesiones -->|variant| mapa[9 · mapa de alertas]
  sesiones -->|variant| memoria[12 · memoria]
  sesiones -->|variant| boletin[15 · boletín]
  sesiones -->|preview, own| uso[6 · medición]
  vista -->|enterView| uso
  animacion[13 · animación] -.->|temporizador escribe en #map-date| vista
  mapa -.->|temporizador 5 min| mapa
  clic --> ruta
  clic --> selector
  datos -.->|cada 15 min y al volver a la pestaña| abierta[21 · página abierta]
  zona[14 · Mi zona] -->|guarda el último lugar, salvo con el tutorial| zona
  formulario[19 · suscripción] -->|lista cada hora| envio[20 · envío n8n]
  envio -->|enlaces de baja y preferencias| formulario
```

El Tablero no comparte `#main`, la ruta ni las sesiones de `ab.js`. Ahí se tocan la sesión, que es una sola para todas las pestañas del
navegador, y la vista de cada persona, que comparten la pantalla, la sala y el papel:

```mermaid
flowchart LR
  otra[otra pestaña] -->|cambia la cookie| sesion[24 · sesión]
  otra -->|evento storage| vista[28 · vista de cada persona]
  consola[32 · consola de carga] -->|misma marca de salida| sesion
  sesion -->|401, 403, 409| consulta[25 · consulta]
  consulta -->|acceso| pantalla[26 · qué pantalla]
  enlace((enlace #/…)) --> pantalla
  sala[27 · sala] -->|cambia el enlace cada 30 s| enlace
  sala -->|tapa la vista propia| vista
  papel[imprimir] -->|tapa la vista propia| vista
  vista -->|qué números hay| mapas[29 · mapas]
  pantalla --> mapas
  consulta -->|llegó un documento| pedir[30 · Pedir datos]
  sesion -->|de quién es el turno| pedir
  cuentas[31 · cuentas] -->|permiso, plazo, baja| sesion
```

## Diagramas

### 1. Arranque y publicación

`boot()` lee `dashboard.json`; cada vista pide después sus archivos con `load(name)`. Un archivo de otra publicación
(el pipeline publicó mientras la página estaba abierta) no se mezcla: se avisa en la franja superior.

```mermaid
stateDiagram-v2
  [*] --> Cargando
  Cargando --> Lista: dashboard.json
  Cargando --> ErrorDeCarga: red o HTTP
  ErrorDeCarga --> [*]: «Datos en proceso de validación» (recargar)
  state "Por archivo (load)" as Archivo {
    [*] --> SinPedir
    SinPedir --> Pidiendo: load(name)
    Pidiendo --> Pidiendo: otra vista lo pide (comparte la promesa)
    Pidiendo --> Leido: misma publicationId
    Pidiendo --> OtraPublicacion: publicationId distinta dos veces
    Pidiendo --> SinPedir: fallo de red (no se guarda: se reintenta)
    OtraPublicacion --> OtraPublicacion: franja de aviso, una vez por archivo
  }
```

La página abierta mucho tiempo (la pantalla de un equipo de turno) es la máquina 21: al volver a la pestaña y cada
15 minutos pregunta si hay una publicación nueva.

Antes de esta revisión el fallo de red se guardaba como `null` y el archivo quedaba «no disponible» hasta recargar
(E5), y dos pedidos simultáneos del mismo archivo bajaban dos veces y podían repetir su nombre en la franja.

### 2. Ruta y ciclo de una vista

```mermaid
stateDiagram-v2
  [*] --> Entrando: hashchange o repaint
  Entrando --> Pintada: enterView (nav, medición), render() en #main
  Pintada --> Despues: viewReady (pliega la B), after() pide datos
  Despues --> Lista: termina y sigue siendo la actual
  Lista --> [*]: view:ready (el tutorial, el botón «Cómo se usa»)
  Despues --> Reemplazada: otra ruta o repaint mientras espera
  Reemplazada --> [*]: no anuncia nada, sus errores se callan
```

Un contador (`rendering`) marca la vista actual. La rama **Reemplazada** no anunciaba nada distinto: también
disparaba `view:ready` con su nombre viejo, y el tutorial, que espera ese evento para seguir, buscaba el paso en la
pestaña que se estaba yendo (E4).

Una dirección pide tres cosas distintas (`lib/ruta.js`), y cada una deja a la persona en un sitio distinto:

```mermaid
stateDiagram-v2
  [*] --> Nueva: la primera, u otra pestaña
  Nueva --> Nueva: arriba, con el foco en su contenido
  Nueva --> Estado: otra dirección de la misma pestaña (otro lugar en Mi zona)
  Estado --> Estado: la página se queda como está
  Nueva --> Parte: «Saltar al contenido», «#bol-privacy»
  Parte --> Nueva: Atrás
  Estado --> Vuelve: Atrás, Adelante, recargar
  Vuelve --> Estado: a la altura, lo abierto, lo escrito y el foco de antes
```

`history.state` lleva dos señas: `lugar`, una por paso del historial, y `pagina`, la misma para los pasos que comparten
lo pintado. El lugar de la persona (`lib/lugar.js`) es el título o el control que tiene delante y a qué altura; se
sostiene mientras llegan los datos y se suelta con su primer gesto. Al recargar solo queda la altura: lo escrito no se
guarda. Una dirección que no existe muestra el Resumen y lo dice.

### 3. Vigencia de cada dato

La calcula el pipeline (`freshness.py`) y el sitio solo la muestra. El peor estado de una vista colorea su panel.

```mermaid
stateDiagram-v2
  [*] --> SinDato: la fuente no lo dio
  [*] --> AlDia
  AlDia --> Atrasado: pasó la fecha esperada + margen, o se conservó el anterior, o vino del Internet Archive
  Atrasado --> Vencido: supera la antigüedad máxima (stale)
  AlDia --> Vencido: stale
  Atrasado --> AlDia: llega el siguiente
  Vencido --> AlDia: llega el siguiente
  note right of Vencido: el sitio no lo muestra como actual («Dato actual no disponible»)
```

Orden para el peor: al día < sin dato < atrasado < vencido. Un dato `optional` («no aplica») no cuenta. Si todos los
datos de una vista fueran «no aplica», el panel decía «Al día: los 0 datos de esta vista…»; ahora no se muestra (E9).

### 4. Versión de un experimento

Cinco experimentos comparten la misma máquina (`mapa`, `memoria`, `noticias`, `boletin`, `sitio`).

```mermaid
stateDiagram-v2
  [*] --> Asignada: primera visita (al azar, la ganadora 4 de 5, o la A sin servidor para «sitio»)
  Asignada --> Elegida: choose(v) de la persona
  Elegida --> Elegida: choose(otra)
  Asignada --> VistaPrevia: enlace (?version= ?sitio= ?vista=) o clic del tutorial
  Elegida --> VistaPrevia: enlace o clic del tutorial
  VistaPrevia --> Elegida: choose(la propia) o choose(la que se ve) — adoptar
  VistaPrevia --> Elegida: choose(otra)
  VistaPrevia --> Asignada: recargar sin el parámetro
  note right of VistaPrevia: se ve otra versión, no se cuenta en sus totales (mark() calla), la propia no cambia
```

Eventos por visita (se mandan al ocultarse la página; cada uno **una sola vez por visita**, aunque la página se oculte
y vuelva varias veces): `view`, `hover`, `select`, `detail`, `use`, `choose`, `chosen`, `keep`, `leave`. La primera
visita sorteada (`Asignada` desde el sorteo parejo, sin parámetros en el enlace y guardada en `localStorage`) manda además `rview` y `ruse` a la
versión sorteada, aunque en esa visita haya vista previa o se elija otra: es lo único que decide (intención de tratar).
Con «No rastrear», GPC, la casilla del selector, sin servidor o en un navegador que no deja guardar no se manda nada
(`whyNotMeasured`, `ab.js`). En ese último caso no hay `Asignada`: se ve la primera versión en cada visita. Quien desmarca la
casilla vuelve a contar al cargar otra vez la página, y no antes: lo que hizo mientras valía el «no» no se manda.

Antes, un evento se volvía a mandar en cada ocultamiento de la página: quien filtraba, cambiaba de pestaña y volvía a
filtrar sumaba dos «use» con una sola «view».

Antes, `choose(v)` con `v` igual a la versión que se veía no hacía nada, aunque fuera una vista previa: no había forma
de quedarse con la versión de un enlace ni con la que dejó el tutorial (E2).

### 5. Versión del sitio y selector

```mermaid
stateDiagram-v2
  state "Versión" as V {
    [*] --> A
    A --> B: elegir B
    B --> A: elegir A
    A --> PreviaB: ?sitio=B
    PreviaB --> B: «Quedarme con la versión B» (nuevo)
    PreviaB --> A: elegir A
  }
  state "Panel" as P {
    [*] --> Cerrado
    Cerrado --> Abierto: botón «Versión»
    Abierto --> Abierto: elegir (repaint: la vista se pinta de nuevo, el panel queda y se rehace)
    Abierto --> Cerrado: Esc, ×, clic fuera, cambiar de ruta
  }
```

Al elegir se quitan del enlace los parámetros de vista previa `sitio` y `version` (en la ruta y en `?…` antes del
`#`): antes `?sitio=B` seguía en la barra y al recargar volvía a mandar sobre lo elegido (E2). `?vista=` no se quita
sino que pasa a decir la elegida: en la memoria, un enlace con filtros y sin vista abre el resumen. El panel
se rehace al elegir para que su aviso «desde un enlace» no quede desactualizado.

### 6. Medición anónima del uso

```mermaid
stateDiagram-v2
  [*] --> SesionNueva: sin sesión o más de 30 min sin uso
  [*] --> SesionSeguida: sesión de menos de 30 min
  SesionNueva --> Midiendo
  SesionSeguida --> Midiendo
  state Midiendo {
    [*] --> EnUso
    EnUso --> Inactivo: 60 s sin tocar nada
    Inactivo --> EnUso: puntero, tecla, desplazamiento
    EnUso --> Oculta: visibilitychange hidden (envía y vacía)
    Oculta --> EnUso: visible
  }
  Midiendo --> Midiendo: cambio de versión del sitio (envía lo de la anterior)
  Midiendo --> [*]: pagehide (envía)
```

No se envía nada en una vista previa (`site().preview`) ni con la persona fuera de la medición.

### 7. Menús y plegado de la versión B

```mermaid
stateDiagram-v2
  state "Menú de una sección" as M {
    [*] --> Cerrado
    Cerrado --> Abierto: clic o flecha abajo
    Abierto --> Cerrado: Esc, clic fuera, foco fuera, elegir pestaña, abrir otro menú
  }
  state "Sección de consulta" as F {
    [*] --> Plegada: al pintar la vista (FOLD)
    Plegada --> Abierta: «Mostrar toda la sección», foco dentro, fold:reveal del tutorial
    Abierta --> Plegada: «Plegar la sección»
  }
  state "Lista larga" as L {
    [*] --> Cortada: más de 15 entradas
    Cortada --> Completa: «Ver N más», foco en una entrada oculta, fold:reveal
  }
```

### 8. Tutorial guiado

```mermaid
stateDiagram-v2
  [*] --> Inactivo
  Inactivo --> EnCurso: start(recorrido)
  EnCurso --> EnPausa: Esc, ×, la persona va a otra pestaña, recargar
  EnPausa --> EnCurso: «Reanudar»
  EnCurso --> Completado: «Terminar» en el último paso
  Completado --> EnCurso: «Seguir: …» (el recorrido siguiente)
  EnPausa --> Inactivo: «Borrar progreso»
  state EnCurso {
    [*] --> Navegando: la pestaña del paso
    Navegando --> Preparando: view:ready de esa pestaña (o 10 s)
    Preparando --> Buscando: ensure (filtros, vista) en silencio
    Buscando --> Listo: encontró el elemento
    Buscando --> Saltando: no está y el paso es opcional
    Saltando --> Navegando: paso vecino en la dirección en que iba (o hacia adelante si no hay)
    Saltando --> [*]: no hay paso siguiente: termina
    Buscando --> SinElemento: no está y no es opcional (lo dice la ventana)
    Listo --> Demostrando: el paso tiene demo
    Demostrando --> Listo
  }
```

Cada paso nuevo sube un contador (`gen`); lo que quedó esperando de un paso anterior ve que ya no es el actual y se
detiene. Lo que pulsa el tutorial lleva `data-tour-demo` en `<html>` mientras dura el clic, y `ab.js` lo trata como
vista previa.

Con dos pestañas, los recorridos completados se suman (`sync`); el que está a medias es uno solo, el último que avanzó.

Antes: la dirección («Anterior») no se reiniciaba al empezar otro recorrido, y saltar un paso opcional hacia atrás
desde el primero no iba a ningún lado: la ventana quedaba «cargando» para siempre. Pasaba en el recorrido de la
Memoria, cuyo primer paso solo existe con un Niño en curso (E1). Y mientras navegaba, el tutorial ignoraba que la
persona se fuera a otra pestaña (E4).

### 9. Mapa de alertas de Noticias

```mermaid
stateDiagram-v2
  [*] --> Resumen: vista del enlace o la de la persona
  Resumen --> Detalle: cuencas o distritos
  Detalle --> Resumen
  state Detalle {
    [*] --> SinPedir
    SinPedir --> Cargando: primer dibujo
    Cargando --> ConDatos: llegaron distritos, cuencas e historia
    Cargando --> Fallo: falta alguno (la vista elegida sigue elegida y se dice)
    Fallo --> Cargando: «Reintentar», o volver a elegir una vista de detalle
  }
  Resumen --> Resumen: versión A–D, filtros (dep, fase, nivel, edad), reloj cada 5 min
```

`det` era `null` tanto «sin pedir» como «cargando»: cada dibujo durante la carga (un filtro, el reloj) encadenaba otra
espera y otro dibujo al llegar los datos (E8). Ahora hay un estado «cargando» propio.

Antes, `Fallo` pasaba a «Resumen» sin decirlo, y como el archivo que faltó quedaba recordado como «nada», el segundo
intento no salía de «Cargando…». Ahora el aviso (`lib/reintento.js`) ocupa el lugar del mapa: alerta una vez, no se repite
con cada redibujo, y al reintentar se pide solo lo que faltó. La vista elegida y la del enlace no cambian.

La lista de avisos oficiales no espera a las noticias de los medios, y espera al mapa 4 segundos (`MAP_WAIT_MS`). «Resumen» espera 2
segundos al contorno y a los nombres de los distritos (`DETAIL_WAIT_MS`), que se agregan al llegar sin cerrar ni mover nada
(`keepingPlace`). Sin `peru-map.json` no hay mapa: se dice, y al volver a la pestaña se pide de nuevo. Sin límite quedan
`feed.json`, del que sale todo lo oficial, y los datos de las vistas de detalle, que dicen «Cargando…» mientras llegan.

### 10. Fase de cada aviso

```mermaid
stateDiagram-v2
  [*] --> Proxima: pronóstico antes de su inicio
  Proxima --> Vigente: empieza
  Vigente --> Vencida: termina, o AVISO CANCELADO
  [*] --> EnCurso: evento o detección dentro de su ventana (24 h por defecto)
  EnCurso --> Reciente: pasa la ventana
  [*] --> Ocurrido: reporte de daños
```

Es una función pura del reloj (`phaseOf`): el mapa la recalcula cada 5 minutos.

### 11. Pestañas y filtros de Noticias

Todo vive en el enlace (`#/noticias?tab=&tipo=&dep=&peligro=&fase=&nivel=&edad=&vista=`) y se valida al leerlo: un
valor desconocido vuelve al de por defecto en vez de dejar la lista vacía sin explicación. «Mundo» no tiene
departamento; filtrar en el mapa lleva a «oficial».

`vista` está siempre que haya mapa, también con «Resumen» o con la vista propia: el mapa la anota al montarse, con
`replaceState` (no suma un paso a «Atrás») y con el dueño de la dirección de la página (`noteInRoute`, lib/dom.js; E26). Sin
ella, quien recibía el enlace veía su propia vista. Un enlace sin `vista` sigue abriendo la de quien lo sigue. Tocar en el
menú la pestaña en la que ya se está la abre de nuevo sin sumar un paso (`sameTab`, sitio.js), salvo que haya filtros
puestos o la vista sea la de un enlace y no la propia: ahí «Atrás» los devuelve. La vista que deja el tutorial queda en la
dirección y sigue al recargar; el selector de versión dice que es la de la dirección y cuál es la propia. `tab=oficial`, la
pestaña por defecto, no se anota.

La lista de avisos oficiales no depende del mapa: si sus contornos no llegan, o llegan con otra forma, el lugar del mapa lo
dice y la lista sale igual; si a los 4 segundos (`MAP_WAIT_MS`) no han llegado ni fallado, la lista sale primero y el mapa
aparece cuando llega.

### 12. Memoria de desastres

```mermaid
stateDiagram-v2
  [*] --> LeerEnlace
  LeerEnlace --> Resumen: ?vista=resumen o enlace con filtros sin vista
  LeerEnlace --> VistaPropia: sin parámetros (la de la persona)
  Resumen --> Detalle: cuencas, puntos o riesgo
  Detalle --> Resumen
  state Detalle {
    [*] --> Cargando: primer dibujo sin datos de detalle
    Cargando --> Lista: llegaron (un solo redibujo)
    Cargando --> Fallo: falta un archivo que la vista usa (sigue elegida y se dice)
    Fallo --> Cargando: «Reintentar», o elegir esa vista otra vez
  }
```

Cada dibujo escribe el estado en el enlace (`writeState`, sin los valores por defecto, salvo la vista, que va siempre). El
mismo arreglo de E8. Cada vista pide solo los archivos que usa (`USES`) y lleva su propia cuenta (`pedidos`,
lib/reintento.js): «Daños y pobreza» no espera los de los ríos, y si le faltan las manzanas se dibuja sin ellas y lo dice,
también mientras reintenta. Al llegar los datos se aplica lo que la persona estaba escribiendo, siguen abiertas las guías, las
tablas y las descripciones que abrió, el foco vuelve al mismo control (si ya no está, a la vista elegida) y lo que lee más abajo
no se mueve (`keepingPlace` y `holdBelow`, lib/redibujo.js, que también usa el mapa de Noticias). En la versión B, las
secciones que abrió las recuerda sitio.js (`OPENED`) hasta recargar la página; las que abre el tutorial, no. Un archivo que
llega con otra forma cuenta como uno que no llegó y «Reintentar» lo pide de nuevo; si es uno de los de base (`loadAll`),
sale el aviso de que no se pudo cargar el catálogo.

### 13. Animación del mapa

```mermaid
stateDiagram-v2
  [*] --> Pausa
  Pausa --> Reproduciendo: «Reproducir» (desde el principio si está al final)
  Reproduciendo --> Pausa: «Pausar», mover el deslizador, cambiar de ruta, llegar al final
  Reproduciendo --> Pausa: la vista se pintó de nuevo (nuevo)
```

Antes, volver a pintar la vista sin cambiar de ruta (el selector de versiones) dejaba la animación vieja corriendo y
escribiendo la fecha y la tabla en el mapa nuevo (E3).

### 14. Mi zona

```mermaid
stateDiagram-v2
  [*] --> SinLugar
  SinLugar --> Lugar: buscador, listas, enlace, ubicación o «Volver a…» (el último lugar guardado)
  Lugar --> Lugar: otro lugar (cambia la ruta y el informe; el buscador, las listas y el foco siguen donde estaban)
  Lugar --> SinLugar: «Elija…» (no vuelve solo al lugar guardado: ofrece «Volver a…» y «Olvidarlo»)
  note right of Lugar: al mostrarse se guarda como «su último lugar», salvo el de ejemplo del tutorial (ejemplo=1)
  [*] --> CodigoInexistente: ?area= que no está en el catálogo
  state "Ubicación" as G {
    [*] --> Libre
    Libre --> Pidiendo: «Usar mi ubicación» (el botón se desactiva)
    Pidiendo --> Cercanos: posición en el Perú
    Pidiendo --> Mensaje: fuera del Perú, sin permiso, sin señal, demasiado lento
  }
```

### 15. Boletín

Variante (`mapa` · `mosaico` · `ficha`, de `ab('boletin')`) y un departamento elegido (se elige y se suelta con el mismo
clic). La edición pasa sola del corte al momento siguiente cuando llega la hora en que cambia un nivel (`alMomento`, con
los momentos que ya trae `boletin.json`); un departamento cuyo aviso venció queda marcado como vencido, no en verde.
El aviso «esta edición es del …» aparece cuando la actualización diaria no corrió.

### 16. Tema

`sistema` (sin nada guardado, sigue `prefers-color-scheme`) → `claro` · `oscuro` con el botón; una vez elegido ya no
sigue al sistema. En un navegador que no deja guardar, el tema elegido vale hasta cerrar o recargar la página: se dice junto
al botón la primera vez (`sayThemeNotKept`).

### 17. Consola: sesión y vista

```mermaid
stateDiagram-v2
  [*] --> Comprobando: GET /api/geo/me
  Comprobando --> SinAPI: 404 u otro (GitHub Pages)
  Comprobando --> SinConfigurar: 503
  Comprobando --> Ingreso: 401
  Comprobando --> Cargando: sesión válida
  Ingreso --> Cargando: usuario y contraseña
  Ingreso --> Ingreso: incorrectos, o bloqueado (429)
  Cargando --> Consola: notas, nomenclátor y correcciones
  Cargando --> Ingreso: 401
  Consola --> Ingreso: la sesión venció (401 al guardar)
  Consola --> Cerrando: «Salir» (los datos se tapan al instante)
  Cerrando --> Ingreso: el servidor confirma, o ya no había sesión (401)
  Cerrando --> SalidaPendiente: un error, o 8 s sin respuesta
  SalidaPendiente --> Cerrando: «Cerrar la sesión otra vez», o recargar la página
  SalidaPendiente --> Cargando: alguien ingresa
  state Consola {
    [*] --> PorRevisar
    PorRevisar --> Todas
    Todas --> Corregidas
    Corregidas --> Registro
    Registro --> PorRevisar
  }
```

La salida es de `public/admin/salida.js` y la usan las cuatro consolas (lugares, documentos, analítica y la carga del tablero).
Dice «Sesión cerrada» solo cuando el servidor lo confirma. Mientras tanto queda en el navegador una marca sin cuenta ni datos, y
con ella la página cierra la sesión al recargar en vez de entrar. Las pantallas de `/tablero/` tienen su propio «Salir», que no la
usa: si el servidor no responde no lo dicen, y la sesión sigue abierta.

Antes, «Salir» no limpiaba la vista: quien ingresaba después en la misma pestaña empezaba en la pestaña, la búsqueda y
el registro de la persona anterior, y cada ingreso volvía a agregar los 25 departamentos al filtro (E6).

### 18. Consola: correcciones de una nota

```mermaid
stateDiagram-v2
  [*] --> Automatica: rev 0
  Automatica --> Corregida: set (rev+1)
  Automatica --> Confirmada: confirm
  Automatica --> Nacional: none
  Automatica --> Extranjera: foreign
  Corregida --> Deshecha: clear
  Confirmada --> Deshecha: clear
  Nacional --> Deshecha: clear
  Extranjera --> Deshecha: clear
  Deshecha --> Corregida: set
  Deshecha --> Deshecha: clear (rechazado, 400)
  note right of Corregida: cada cambio exige expectedRev (sin ella, 428); otro revisor en medio → 409 con la vigente; el mismo envío repetido → 200 con lo guardado. Un aviso oficial solo cambia de estado con la cuenta que administra (403 a las demás)
```

Cómo se protege cada escritura (bloqueo optimista, idempotencia, bandeja de salida de la subida de documentos,
reintentos) está en [fiabilidad-datos.md](fiabilidad-datos.md).

Antes se aceptaba deshacer una nota ya deshecha: sumaba una revisión vacía al historial y gastaba una escritura (E7).
El ingreso tiene su propia máquina por IP y por usuario: libre → fallos contados en una ventana de 15 minutos →
bloqueado (429) hasta que vence la ventana; un ingreso correcto borra el contador del usuario.

### 19. Suscripción al boletín

Doble confirmación (nada se manda hasta pulsar «Confirmar» en la página: un GET del enlace no confirma, porque los
filtros de correo abren los enlaces solos), baja en un clic (RFC 8058) y preferencias por enlace firmado. La fila es
el estado; la clave del enlace es HMAC(secreto, uso:id:correo), así que cambiar el secreto o el correo invalida los
enlaces viejos.

```mermaid
stateDiagram-v2
  [*] --> Pendiente: suscribir (fila nueva; INSERT … ON CONFLICT DO NOTHING)
  Pendiente --> Pendiente: suscribir otra vez (nuevo correo, renueva el plazo de 7 días)
  Pendiente --> Activa: «Confirmar» (POST, mismo origen)
  Pendiente --> [*]: 7 días sin confirmar (se borra al suscribir o al leer la lista)
  Activa --> Activa: suscribir otra vez («ya está suscrito», nada cambia)
  Activa --> Activa: preferencias (frecuencia válida o 422)
  Activa --> [*]: baja (página, preferencias o RFC 8058)
  note right of Pendiente: confirmar con más de 7 días → 404 aunque la limpieza no haya pasado
  note right of Activa: baja con una clave dañada, ya usada o de una suscripción anterior → 404, «ya no tiene una suscripción que borrar»
```

En la página, el panel del enlace (`wireToken`) tiene su propia máquina: enlace incompleto · listo → enviando → hecho
· error. Al terminar «Confirmar» o «Darme de baja», la clave sale de la dirección (`dropToken`); las preferencias se
quedan, porque se pueden volver a cambiar. Antes de «listo», las preferencias se piden (`askPrefs`): pidiendo → listo · no
hay suscripción (solo un 404 del propio servicio) · no contestó → «Reintentar» → pidiendo.

El formulario (`subState`, `showSub`) tiene cuatro: abierta · apagada (`enabled: false`) · sin servicio (GitHub Pages, local) ·
sin respuesta (también un 404 que no es del servicio). Las tres primeras se guardan toda la visita. «Sin respuesta» no cierra el formulario ni se guarda: se
vuelve a preguntar al entrar otra vez, y «Suscribirme» no espera a saberlo. Antes era un solo «no», y un corte de un segundo lo
dejaba apagado hasta recargar (la misma causa de E5).

### 20. Envío del boletín (n8n)

Cada hora, «Decidir envío» compara la edición publicada (`data/boletin.json`) con lo que este n8n ya mandó, por vía.
Los punteros solo avanzan cuando Gmail contestó por cada correo (o, sin correos que mandar, en «Decidir envío»).

```mermaid
stateDiagram-v2
  state "Vía principal (lista fija, «todo», «importantes»)" as P {
    [*] --> AlDia
    AlDia --> Pendiente: edición nueva solo con cambios menores
    Pendiente --> Enviando: hora del resumen (día no revisado)
    AlDia --> Enviando: cambio inmediato (cualquier hora)
    AlDia --> AlDia: hora del resumen sin novedades (el día queda revisado)
    Enviando --> AlDia: Gmail contestó por todos
  }
  state "Vías diaria y semanal" as D {
    [*] --> Esperando
    Esperando --> Revisado: hora del resumen (lunes, la semanal) sin novedades
    Esperando --> EnviandoD: hora del resumen con novedades
    EnviandoD --> Revisado
    Revisado --> Esperando: día (o semana) siguiente
  }
  state "Una corrección, por persona y departamento" as K {
    [*] --> SinCorreccion
    SinCorreccion --> Contada: recibió una edición equivocada (por fecha) y el sitio publica la corrección
    SinCorreccion --> Tratada: no la recibió (tampoco la recibirá si se suscribe después)
    Contada --> Contada: se sabe otra cosa de ese departamento (duda → error, error → duda…)
  }
  state "Una corrección, en el sitio" as S {
    [*] --> Escrita
    Escrita --> Espera: el sitio todavía muestra de más (correccion-sin-arreglo)
    Escrita --> Vieja: después de escribirla se dijo algo peor (correccion-vieja)
    Escrita --> Publicada
    Espera --> Publicada: se arregló el dato
    Espera --> Vieja: se dijo algo peor
    Espera --> Reemplazada: sale otra del mismo aviso
    Vieja --> Reemplazada: se repite la orden y sale la nueva
    Publicada --> Retirada: el aviso volvió a ese nivel, sale otra del mismo aviso, o pasaron 14 días
  }
  state "Bandeja de salida" as B {
    [*] --> Vacia
    Vacia --> Parcial: Gmail falló en algunos (se anotan los que salieron)
    Parcial --> Parcial: la hora siguiente solo los que faltan
    Parcial --> Vacia: salieron todos
    Parcial --> Vacia: fallaron MAX_TRIES (3) revisiones seguidas → «perdidos» (dead)
  }
```

Los dos nodos leen y guardan el estado entero, no una lista de campos: con una lista faltaba `partial`, que se guardaba y nunca se leía.

**Las correcciones** (`corrections` del boletín) no esperan a ninguna hora y salen antes que lo demás, con los punteros de antes de
esa revisión, que dicen quién recibió qué. El flujo guarda en `corrections` lo último que contó de cada aviso y departamento
(`aviso|departamento:lo que dijimos:lo que decía:desde cuándo`), y solo escribe si cambia. El id del correo lleva esas mismas
anotaciones: si la revisión no termina porque falló el correo de otra persona, se sabe qué se le contó ya a cada una. Cuando una
revisión a medias termina sin mandar esa edición, porque ya estaba corregida, sus correos quedan anotados dos semanas en
`partial`: esa persona recibió el error aunque su puntero no se haya movido. Por la misma razón, a cada persona el cambio se le cuenta
desde la última edición que le llegó, y no desde el puntero de todos. El flujo anota además la edición más nueva que vio (`seenAt`): si ya
no está entre las del sitio, se volvió a una publicación anterior (`backAt`), y el primer correo de cada vía dice los niveles de ahora. Una vieja nunca sale, y no se corrige sola: el nivel más alto pudo
ser cierto, y eso lo sabe quien mira el aviso. Lo recorre, por los mismos nodos que se importan en n8n, con secuencias al azar
`python/tests/test_correcciones_simuladas.py`.

Cada correo lleva un id (vía, suscripción y edición). «Enviar por Gmail» sigue con los demás si uno falla
(`onError: continueRegularOutput`); «Guardar estado» anota la bandeja y termina bien, y el nodo siguiente, «Avisar
fallas», termina la ejecución en error para que avise el «Error workflow». Van en dos nodos porque, medido con n8n
2.44.4, un nodo Code que lanza un error pierde lo que escribió en los datos estáticos, mientras que lo escrito por un
nodo anterior que terminó bien se guarda aunque la ejecución falle después (`n8n/test/e2e-boletin.sh` lo comprueba
exportando el flujo). En el flujo del correo de confirmación, en cambio, Gmail no sigue ante un fallo: el sitio solo
da el correo por enviado con el 202 de «Responder».

### 21. Página abierta y publicación nueva

```mermaid
stateDiagram-v2
  [*] --> Vigente: boot (dashboard.json)
  Vigente --> Vieja: pasan 36 h (la franja lo dice al volver a la pestaña o cada 15 min)
  Vigente --> HayOtra: dashboard.json trae otra publicationId
  Vieja --> HayOtra: dashboard.json trae otra publicationId
  HayOtra --> [*]: «Ver los datos nuevos» (recarga)
  note right of Vieja: el panel de vigencia dice «Sin revisar» y «según la publicación del …», no «Al día»
```

Antes, la página solo calculaba su antigüedad al abrir y nunca volvía a mirar `dashboard.json`: una pestaña abierta
de un día para otro seguía sin aviso con la publicación vieja, y la primera vista que pedía un archivo nuevo mostraba
«pertenecen a otra publicación» (E21).

## Diagnóstico: estados errados y sus causas

| | Máquina | Estado errado | Causa raíz | Impacto | Corrección | Prueba |
|---|---|---|---|---|---|---|
| E1 | 8 Tutorial | La ventana queda «cargando» para siempre en un paso vacío | La dirección del último «Anterior» (`lastDir`) se heredaba entre recorridos, y saltar un paso opcional hacia atrás desde el primero no tenía destino | El recorrido de la Memoria (primer paso opcional, sin Niño en curso) se trababa al usar «Anterior» o tras usarlo en otro recorrido | `start`/`resume` reinician la dirección; sin vecino hacia atrás se sigue hacia adelante | `test_maquinas_estado.py::test_tour_back_into_a_missing_optional_first_step_does_not_hang` |
| E2 | 4, 5 Versiones | Una vista previa no se puede adoptar; el enlace sigue mandando tras elegir | `choose(v)` comparaba con la versión que se ve, no con la propia; el panel marca la que se ve; `?sitio=` no se quitaba | Quien recibe un enlace a la B no puede quedarse con la B; al recargar vuelve el aviso «desde un enlace» | `choose` adopta la vista previa; botón «Quedarme con…» en el panel; se quitan `sitio`/`version` del enlace y `vista` pasa a ser la elegida; el panel se rehace | `js/ab-session.test.mjs`, `test_a_previewed_site_version_can_be_kept…`, `test_choosing_a_map_view_from_the_panel…` |
| E3 | 13 Animación | Dos animaciones; la vieja escribe en el mapa nuevo | El temporizador solo se detenía con `hashchange`, y el selector vuelve a pintar sin cambiar de ruta; `after` conectaba controles aunque la vista ya se hubiera reemplazado | La fecha y la tabla saltan solas; dos montajes conectaban dos animaciones al mismo botón | La animación se detiene si su mapa ya no está; `after` no conecta nada si la vista se reemplazó mientras esperaba | `test_map_animation_stops_when_the_view_is_painted_again` |
| E4 | 2 Ruta, 8 Tutorial | `view:ready` de una vista que ya se fue; el tutorial no se pausa si la persona se va mientras navega | `render` anunciaba también las vistas reemplazadas; el tutorial aceptaba cualquier `view:ready`; `onHash` ignoraba los cambios mientras navegaba | El tutorial podía buscar el paso en la pestaña equivocada y esperar 10 s antes de decir «no disponible» | Solo la vista actual anuncia; el tutorial espera la de su paso; se pausa al irse a otra pestaña también mientras navega | `test_only_the_current_view_announces_it_is_ready` |
| E5 | 1 Publicación | Un archivo queda «no disponible» hasta recargar | El caché de `load` guardaba `null` también por un fallo de red; no había estado «pidiendo» | Un corte de un segundo dejaba Noticias, los gráficos o el mapa sin datos toda la visita | Promesa compartida mientras se pide; un fallo de red no se guarda; el nombre de otra publicación se avisa una vez | `test_a_network_blip_does_not_leave_a_file_unavailable_until_reload` |
| E6 | 17 Consola | La persona siguiente hereda la vista de la anterior; departamentos repetidos | `start()` agregaba opciones en cada ingreso; `showLogin` no reiniciaba la vista; un 409 dejaba la tarjeta vieja | Filtro con 50, 75… departamentos; registro de cambios de otra sesión visible | `fillNames` rehace la lista; `resetView` al salir; tras un 409 la tarjeta se rehace con la revisión nueva | `test_geo_console.py::test_reviewer_logs_in_corrects_a_place_and_sees_the_history` |
| E7 | 18 Correcciones | Deshacer una nota ya deshecha | La regla solo miraba si había revisiones, no la acción vigente | Revisiones vacías en el historial, escrituras gastadas | 400 si la acción vigente ya es `clear` | `js/geo_console.test.mjs` |
| E8 | 9, 12 Mapas | Varias esperas y redibujos por la misma carga | «Sin pedir» y «cargando» eran el mismo estado (`null` / sin datos) | Redibujos de más al llegar los datos (los archivos ya se pedían una vez) | Estado «cargando» propio (`pedidos`, lib/reintento.js) | recorridos existentes de los mapas |
| E9 | 3 Vigencia | «Al día: los 0 datos de esta vista…» | El peor de una lista vacía es «al día» | Panel contradictorio | No se muestra el panel sin datos que cuenten | revisión de código |
| E10 | 18 Correcciones | Escritura a ciegas que pisa la de otro revisor | `expectedRev` era opcional en la API: sin ella no se comparaba la revisión | Un cliente que no la mandara (script, n8n) perdía cambios ajenos sin aviso | 428 sin `expectedRev` | `js/geo_console.test.mjs` |
| E11 | 18 Correcciones | 409 falso «otra persona corrigió esta nota» tras un corte de red | Repetir un envío que ya se había guardado chocaba con su propia revisión | La persona recargaba y dudaba de si su cambio estaba | El mismo cambio de la misma persona, una revisión arriba, es una repetición: 200 con lo guardado; la consola repite una vez si la red falló | `js/geo_console.test.mjs`, `test_geo_console.py::test_a_correction_whose_reply_is_lost_is_retried_once_and_saved_once` |
| E12 | Subida de documentos | Commit en la rama sin registro en D1; commits repetidos | Se pedía la actualización antes de anotar la subida, y un fallo de red en ese paso respondía 500 | Un PDF subido no aparecía en la consola; al reintentar, otro commit | Bandeja de salida: se anota con la actualización pendiente y se pide después; el relevo la pide al abrir la consola; la subida es idempotente por sha256 | `js/doc_uploads.test.mjs` |
| E13 | Pipeline | La publicación del día sale con las correcciones de ayer | Un solo pedido a `/api/geo/overrides` | Un 503 pasajero retrasaba un día las correcciones | 3 intentos con espera exponencial y `Retry-After` | `test_geo.py` |
| E14 | 19 Suscripción | Un enlace de confirmación de 8 días todavía confirma | La limpieza de pendientes solo corría al suscribirse alguien; `confirmar` no miraba la edad | El correo promete «se borra en 7 días» (Ley 29733: datos solo el tiempo necesario) y no se cumplía | `confirmar` rechaza la pendiente vencida | `js/boletin-subs.test.mjs` E14 |
| E15 | 19 Suscripción | Pendientes vencidas y topes del día anterior (con el hash de la conexión) guardados días o semanas | Igual que E14: sin suscripciones nuevas, nadie limpiaba | Datos guardados más de lo prometido | `purge` también al leer la lista (n8n, cada hora) | E15 |
| E16 | 19 Suscripción | La persona pide de nuevo el correo de confirmación el día 6 y su fila se borra al día siguiente | El segundo pedido no renovaba `created_at` | El enlace del correo nuevo, que promete 7 días, daba «venció» | El pedido nuevo renueva el plazo y el consentimiento | E16 |
| E17 | 19 Suscripción | Doble clic en «Suscribirme» → 500 | Dos INSERT para el mismo correo; el segundo chocaba en UNIQUE | «Error del servidor» a quien sí quedó anotado | `INSERT … ON CONFLICT DO NOTHING` y se lee la fila; el tope por dirección se suma en SQL | E17 |
| E18 | 19, 20 Frecuencia | «mensual» (o cualquier frecuencia desconocida) se guardaba como «todo»; la semanal salía el martes; el «resumen diario» salía a las 15:00 | `cleanFreq` cambiaba lo desconocido por la opción más frecuente; un período solo se daba por revisado si se mandaba algo | Quien pidió menos correos recibía más; correos a deshora, contra lo que dice el formulario («los lunes a las 7:00») | 422 con la frecuencia inválida; el período queda revisado a su hora aunque no haya nada, y «Decidir envío» lo guarda | `js/boletin-subs.test.mjs`, `n8n/test/boletin.test.mjs` E18 |
| E19 | 20 Envío | Si Gmail fallaba en uno de 40 correos, la hora siguiente se reenviaban los 40 | El estado se guardaba todo o nada después de Gmail; sin id por correo | Duplicados cada hora mientras durara la falla (y cuota de Gmail gastada en repetir) | Bandeja de salida con id por correo; reintento solo de lo que falta; tras 3 revisiones, «perdido» y los punteros avanzan | `n8n/test/boletin.test.mjs` E19, `e2e-boletin.sh` |
| E20 | 3, 21 Vigencia | Con la publicación de hace 8 días, la franja decía «8 días sin actualizarse» y el panel «Al día» | El estado de vigencia se calcula al publicar y la página no lo matiza | Una afirmación («los más recientes que publicaron sus fuentes») que nadie revisó en 8 días | Pasadas 36 h, el panel dice «Sin revisar» y «según la publicación del …»; la franja cuenta horas hasta 3 días (37 h eran «2 días») | `test_flujos_usuario.py::test_a_returning_visitor_sees_the_same_age_on_every_tab` |
| E21 | 1, 21 Publicación | La pestaña abierta de un día para otro no se entera de nada | La antigüedad y la publicación se leían solo al abrir | La pantalla de turno muestra datos de ayer sin aviso; luego, «pertenecen a otra publicación» | Al volver a la pestaña y cada 15 min: `dashboard.json`; aviso «Hay una actualización más reciente» con botón | `test_a_tab_left_open_notices_a_new_publication` |
| E22 | 14 Mi zona | El ICEN de Mi zona no era el de Resumen: escrito de otra forma («4,5 °C (2026-09)») y, con el catálogo histórico atrasado, otro valor (CI: +4,50 de setiembre frente a +3,98 de agosto) | Mi zona formateaba a mano y leía el ICEN del catálogo histórico (`resumen.json`, que se reconstruye de vez en cuando), no de la publicación del día | Dos pestañas con dos ICEN | `fmtValue`/`fmtMonth`, y el ICEN de la publicación (`lastIcen`; el del catálogo solo si falta) | `test_every_tab_agrees_on_the_publication_and_the_official_state`, `js/zona.test.mjs` |
| E23 | 19 Suscripción | Al recargar tras confirmar, «Falta un paso: confirme…»; la clave de baja en la barra de direcciones | El enlace del correo quedaba en la dirección | Confusión («¿no se guardó?») y quien copia la barra comparte la baja de esa persona | `dropToken` con `replaceState` al terminar | `test_subscribe_confirm_change_to_weekly_and_leave` |
| E24 | 14 Mi zona | Quien mira su lugar cada día lo elige de nuevo cada vez (tres listas) | El lugar solo vivía en el enlace | Tres pasos por visita para la tarea más repetida | El último lugar se guarda en el navegador y «Volver a…» lo abre en un clic; no se abre solo («Elija…» lleva a propósito a la página sin lugar) y el tutorial no lo cambia | `test_the_daily_visitor_returns_to_their_place_in_one_click` |
| E25 | 12 Memoria, 2 Ruta | Con el catálogo lento, quien pasaba de Memoria a Mi zona veía la barra volver a «#/memoria?area=20»; al recargar o copiar el enlace, Memoria. En CI, Mi zona llegó a mostrar el texto de Memoria | `mount` seguía tras `loadAll` y `abReady` aunque la vista ya no estuviera en pantalla, y `writeState` escribe la dirección sin mirar qué pestaña se ve | Dos dueños de la dirección: la vista que se fue y la que llegó | `after`, `mount` y `draw` se detienen si su raíz ya no está en el documento (`root.isConnected`) | `test_leaving_memoria_before_its_catalog_arrives_keeps_the_new_tab`: retiene `eventos.json`, pasa a Mi zona, lo suelta; falla con el código anterior. Noticias y Boletín escriben la dirección solo tras un clic de la persona en su propia vista: no se tocaron |
| E26 | 12 Memoria, 2 Ruta | Las publicaciones del 11 y 14 dic 2026 no salieron: en `#/zona?area=20` se veía Memoria filtrada por Piura. Igual con Atrás, con otro enlace a la Memoria (tutorial, mapa de alertas) y al confirmar en el Boletín | Entre el cambio de dirección y el `hashchange` (que la norma encola como tarea aparte), la vista vieja seguía en el documento (la guarda de E25 la dejaba pasar): leía los filtros de la dirección nueva y la reescribía; el enrutador pintaba lo reescrito | La guarda miraba el DOM, no la dirección | `routeOwner` (lib/dom.js): cada vista que escribe su dirección recuerda la que vio y escribe solo si sigue siendo esa o la que ella escribió; `here()` en Memoria exige DOM y dueño; Boletín y Noticias también | `test_a_view_finishing_late_never_rewrites_another_tabs_address`, `test_going_back_while_memoria_loads_returns_to_the_previous_tab`, `test_a_new_memoria_link_wins_over_the_memoria_that_was_loading`, `test_confirming_and_leaving_the_bulletin_before_the_server_answers_keeps_the_new_tab`, `dom-route.test.mjs`, guarda estática. Ver `docs/rca-carrera-direccion-memoria.md` |
| E27 | 24 Ingreso, 25 Consulta | El ingreso dice «El servidor del tablero no responde. Se vuelve a intentar cada minuto.» con el servidor funcionando y sin que nadie vuelva a intentar | El texto se escribía al fallar y nada lo quitaba al contestar: era un recuerdo del fallo, no el estado | Quien llega después de un corte cree que no puede entrar | El texto sale del estado (`caido`, `fallo`) y se quita cuando el servidor contesta, sin tocar lo que respondió a quien ingresa | `test_tablero_estados.py::test_volver_a_intentar_se_dice_solo_mientras_sea_cierto` |
| E28 | 24 Sesión, 17 Consola | Beto entra en otra pestaña y la de Ana pasa a mostrar lo de Beto sin decirlo. «Salir» ahí decía «Sesión cerrada» y la de Beto seguía abierta | La cookie es de todo el navegador y la página recordaba su propia `cuenta`: solo la usaban «Salir» y «Pedir datos», no la consulta. El 409 de «otra cuenta» se tomaba por cerrado | En una computadora compartida, la persona siguiente entra con la cuenta de otra después de leer «Sesión cerrada» | La consulta dice de quién es lo que muestra; con otra cuenta borra lo anterior, vuelve a preguntar quién hay y sigue con ella. Si el cierre encuentra otra cuenta, lo dice, también en las consolas | `test_tablero_estados.py::test_lo_que_se_ve_es_de_quien_dice_ser_y_salir_cierra_esa_sesion`, `js/salida-consolas.test.mjs`, `js/tablero-vivo.test.mjs`, `js/tablero_recorridos.test.mjs` |
| E29 | 24 Sesión, 29 Mapas | Quien entra después de otra persona encuentra el número, la capa y el día que esta miraba | Lo mismo que E6, en el Tablero: lo elegido vive en la memoria de la página y salir no lo reinicia | La segunda persona lee un mapa que no eligió | Al cambiar de cuenta se empieza de cero; la misma persona sigue donde estaba | `test_tablero_estados.py::test_otra_persona_empieza_con_el_mapa_de_siempre` |
| E30 | 28 Vista, 29 Mapas | Con el mapa plegado, tocar un número no hace nada | Se buscaba cualquier `.tb-mapa-caja`: la de «Lo que viene» está siempre en la página, escondida para el papel | El botón principal de cada tarjeta parece roto | Se busca el mapa de la pantalla que se ve; si no está, abre la lista | `test_tablero_estados.py::test_con_el_mapa_plegado_un_numero_abre_su_lista` |
| E31 | 27 Sala, 28 Vista, 29 Mapas | Imprimir, o pasar por la sala, quita del mapa el número que la persona eligió | El papel y la sala llevan los números de siempre, y `mapa.deja` limpiaba el estado con lo que se dibujaba en ese momento: mostrar cambiaba lo elegido | La hoja sale sin círculos y al volver el mapa es otro | Solo la vista de la persona puede quitar su número | `test_tablero_estados.py::test_imprimir_o_pasar_por_la_sala_no_cambia_lo_que_se_mira` |
| E32 | 28 Vista | Mientras se comparan diseños, «Personalizar» marca uno y se ve otro; elegir no cambia nada | Dos estados para lo mismo (`prueba` y `pref.diseno`), y al dibujar gana el primero | «Cada cambio se ve al momento» no era cierto | Abrir «Personalizar» termina la comparación | `test_tablero_estados.py::test_al_abrir_personalizar_se_ve_el_diseno_que_esta_marcado` |
| E33 | 26 Pantalla | Un enlace mal copiado abre «Cómo amaneció», o el primer tema de «Detalle», como si fuera lo pedido | Lo desconocido se convertía en lo primero, sin distinguir «no pidió nada» de «pidió algo que no hay» | Se lee una pantalla creyendo que es otra | Se dice que la dirección no existe y cuál se muestra | `test_tablero_estados.py::test_una_direccion_que_no_existe_se_dice` |
| E34 | 29 Mapas | En el mapa de tormentas, con todo el Perú a la vista, las cuatro flechas y «Alejar» parecen encendidas y no hacen nada | El límite se aplicaba al calcular el recuadro y el botón no lo sabía | Cinco botones que parecen rotos al entrar | Cada botón calcula a dónde llevaría; si es a lo mismo, se ve apagado y conserva el foco | `test_tablero_estados.py::test_en_el_mapa_de_tormentas_cada_boton_hace_algo_o_se_ve_apagado` |
| E35 | 33 Reportes | Guardar un reporte mientras se lee la imagen elegida lo guarda sin ella, y la imagen aparece en el borrador siguiente | Leer la imagen tarda y guardar no lo espera | Un reporte sin su captura | Lo corrigió el #578: guardar espera la imagen, y si no se puede leer el formulario queda abierto y lo dice | `test_reportes_consola.py::test_la_imagen_que_aun_carga_va_en_su_reporte_y_no_en_el_siguiente` |
| E36 | 30 Pedir datos | El botón queda en «Pidiendo…» sin haber pedido nada | La pregunta que dejó programada la ventana anterior ocupa el turno; el pedido se descarta y la respuesta, igual a la que había, no se vuelve a escribir | Hay que cerrar la ventana para pedir | Lo corrigió el #514: lo programado no ocupa el turno | `js/tablero-pedido.test.mjs` |
| E37 | 26 Pantalla | Con Atrás, el Tablero volvía siempre arriba; al recargar una página pública, también. Lo hallaron quienes leen «Alimentos» en un teléfono | Cada cambio de dirección hacía `scrollTo(0, 0)` y la página se dibujaba de nuevo, sin distinguir «va a otra» de «vuelve» | Hay que buscar otra vez el alimento que se miraba | Lo mismo que el sitio (`lib/ruta.js`, `lib/lugar.js`), desde `tablero/volver.js`: cada paso del historial recuerda su lugar, y se sostiene hasta que la página termina de cargar o la persona la mueve | `test_tablero_estados.py::test_atras_y_adelante_vuelven_a_donde_se_estaba` |

## Lo que se revisó y se deja así

- **Vista previa del tutorial en las sesiones de `ab.js`.** Tras un recorrido, el mapa sigue en la vista que dejó el
  tutorial y no se cuenta como uso de la persona hasta que vuelve a montar la pestaña (lee el enlace o su vista).
  Es lo que la persona acaba de ver; con E2 puede adoptarla. Cambiarlo haría saltar la vista al terminar el paso.
- **Una nota deshecha sigue fuera de «Por revisar» hasta la próxima actualización.** La publicación todavía trae la
  revisión aplicada (`geo.review`). La tarjeta lo dice: «Se aplicará en la próxima actualización del sitio».
- **El tema no sigue al sistema después de elegirlo.** Es a propósito: la elección de la persona manda.
- **Al cambiar de versión, el orden de la vista puede cambiar.** Desde el 28 de diciembre de 2026 la página ya no sube
  al principio: la persona sigue delante del mismo título, aunque la versión B lo ponga a otra altura (T268).

- **Tablero: hasta 2 segundos en blanco al cargar.** Mientras no se sabe si hay sesión no se muestra ni el ingreso ni un dato. Pasado ese
  tiempo sale el ingreso y dice que el servidor tarda. También pasa cuando una página de más de una hora se vuelve a cargar sola.
- **Tablero: al ir a otra pantalla el foco del teclado empieza arriba**, como al abrir otra página. Con Atrás vuelve a donde estaba.
- **Tablero: la marca de la sala es del navegador y no de la persona**: es el televisor el que vuelve a la sala.
- **Tablero: la vista personal es del navegador y no de la cuenta.** Dos personas en la misma computadora comparten orden y diseño, nunca
  datos ni permisos.

## Cuatro revisiones adversarias

Cada cambio se revisó cuatro veces buscando cómo romperlo, con preguntas distintas en cada vuelta. Lo que encontró
cada vuelta y se corrigió está marcado con ✔.

1. **Estados nuevos que crea el arreglo.** ✔ El botón «Quedarme con…» rehacía el panel durante su propio clic; el
   clic llegaba al documento con su botón ya fuera de la página y el panel se cerraba («clic fuera»). Ahora un clic
   cuyo destino ya no está en la página no cierra el panel. Sin otro hallazgo en `load` (la promesa se borra al
   terminar, después de guardar el resultado), en el tutorial (sin vecino hacia atrás siempre hay uno hacia adelante
   o se termina) ni en la consola (`resetView` corre también en el primer ingreso, antes de que haya datos).
2. **Carreras y orden de eventos.** El cambio de los radios ocurre después de que el clic recorrió el documento, así
   que rehacer el panel ahí no lo cierra. `view:ready` del tutorial: el temporizador de 10 s llama sin evento y sigue
   resolviendo. `onHash` sin la guarda de navegación: el `hashchange` que provoca el tutorial va a la ruta del paso y
   no pausa; los `ensure` de Mi zona cambian el área dentro de la misma ruta. Un `load` que falla mientras otra vista
   lo espera: las dos reciben `null` y la siguiente lo pide de nuevo.
3. **Efectos en las partes integradas.** `load` sigue devolviendo una promesa (lo usan `zona.js` con `.catch`,
   `map.js`, el asistente). La medición: adoptar una versión del sitio pasa por `chooseSite`, que envía lo medido con
   la versión anterior antes de cambiar, como al elegir. Los parámetros se quitan con `replaceState`: no hay
   `hashchange` ni se vuelve a pintar dos veces. El servidor de la consola: la consulta pide una columna más de la
   misma fila (sin escrituras ni lecturas nuevas).
4. **Pruebas que no prueban.** ✔ La prueba de la animación pasaba también sin el arreglo: esperaba hasta 10 s, el
   tiempo en que la animación vieja llega sola al final. Ahora espera 2 s. Las demás pruebas nuevas se corrieron sin
   los arreglos y fallan (E1, E2, E4, E5, E6, E7).

Después, la revisión automática del PR encontró un caso más, corregido: ✔ adoptar la vista de la memoria desde un
enlace con filtros (`#/memoria?vista=cuencas&nivel=departamento`) quitaba `vista` y la memoria abría el resumen, porque
un enlace con filtros y sin vista es de antes de las vistas. Ahora `vista` queda en el enlace con la elegida
(`test_adopting_a_memoria_view_from_a_filtered_link_keeps_showing_it`).

## Simulación de uso (noviembre de 2026, segunda revisión)

Se simularon con Playwright los recorridos de una persona sobre la publicación real del 30 de noviembre de 2026
(artefacto `site` de la corrida diaria) con el código de la rama, y después de cada paso se recorrieron las 13
pestañas para comprobar que dicen lo mismo. Quedaron como pruebas en `python/tests/test_flujos_usuario.py` (todas
fallan con el código de `main`, salvo los dos casos de control sin publicación vieja, que fallan solo por el atributo
nuevo `data-as-of`) y en `n8n/test/boletin.test.mjs`.

| Paso | Qué hace la persona | Qué se comprueba en todas las pestañas | Hallazgo |
|---|---|---|---|
| Primera visita | Abre el sitio sin nada guardado y recorre las 13 pestañas | La misma publicación al pie; el mismo estado del ENFEN en Resumen, El Niño Costero y Boletín; el mismo ICEN en Resumen, El Niño Costero y Mi zona; sin errores en la consola | E22 |
| Configuración | Tema oscuro, versión B del sitio, su lugar en Mi zona | El tema y la versión siguen en cada pestaña y al volver otro día | — |
| Suscripción | Formulario → correo → «Confirmar» → preferencias (semanal) → baja | La clave sale de la dirección; al recargar no vuelve a pedir nada; la lista que lee n8n refleja cada paso | E23 |
| Uso diario | Vuelve al día siguiente (+30 h) | Sin franja de antigüedad; su lugar a un clic | E24 |
| Uso semanal y mensual | Vuelve a los 8 y a los 31 días y el sitio no se actualizó | La franja, el panel de vigencia y el Boletín dicen lo mismo | E20 |
| Pantalla de turno | Deja la pestaña abierta de un día para otro | La antigüedad se recalcula; una publicación nueva se avisa con un botón | E21 |
| Correo diario y semanal | (n8n) un lunes sin novedades, un martes con un aviso, una tarde con un cambio menor | El semanal sale el lunes y el resumen a su hora | E18 |
| Gmail falla en uno | (n8n) 4 correos, falla el tercero | La hora siguiente solo el tercero; nadie lo recibe dos veces; la falla se avisa | E19 |

Se dejan así, con su costo dicho:

- **Dos ejecuciones de n8n a la vez** (una revisión que tarda más de una hora) leen el mismo estado y pueden mandar
  dos veces; n8n no ofrece un bloqueo sobre los datos estáticos. Con menos de 500 correos por revisión no ocurre.
- **Un cambio menor que llega después de la hora del resumen** espera al de mañana (antes salía en un «resumen» a
  cualquier hora). Los importantes salen en la hora siguiente a cada actualización.
- **Si llega una edición nueva mientras un envío parcial se reintenta**, quien ya recibió el correo anterior recibe
  uno que junta los dos, con los cambios del primero otra vez (una vez, no cada hora).
- **Tras 3 revisiones fallidas (3 horas) un correo se da por perdido** para no detener a los demás. Si Gmail agotó su
  cupo diario, esos destinatarios no reciben esa edición (queda en `dead`, y el «Error workflow» avisó cada hora).
- **El último lugar de Mi zona se guarda en el navegador.** En una computadora compartida lo ve quien venga después;
  «Olvidarlo» lo borra. No se manda a ningún servidor.
- **La pestaña abierta pregunta por `dashboard.json` cada 15 minutos** mientras se ve (con ETag: sin publicación nueva,
  el servidor contesta 304 sin cuerpo).

## Cuatro revisiones adversarias de la segunda revisión

1. **Estados nuevos que crea el arreglo.** ✔ El reemplazo que puso `onError: continueRegularOutput` en el Gmail del
   boletín lo puso también en el del correo de confirmación: si Gmail fallaba, el flujo seguía hasta «Responder» y el
   sitio decía «le llegó un correo» sin que saliera nada. Se quitó, y una prueba lo cuida. ✔ «Mi zona» guardaba como
   «su lugar» el de ejemplo del tutorial (Lima): no se guarda con el tutorial abierto (desde el 28 de diciembre de 2026,
   la regla es la marca `ejemplo=1` de la dirección: con el tutorial ya cerrado se guardaba igual). Sin otro hallazgo en
   `dropToken` (las preferencias conservan su clave a propósito) ni en `checkPublication` (con la pestaña oculta no
   pregunta; la franja de antigüedad se calla cuando hay una publicación nueva, que es la que importa).
2. **Carreras y orden de eventos.** ✔ La primera versión de «Guardar estado» lanzaba el error después de anotar la
   bandeja, contando con que n8n guarda los datos estáticos aunque la ejecución falle. Con n8n 2.44.4 de verdad, un
   nodo Code que lanza un error pierde lo que escribió; lo escrito por un nodo anterior sí se guarda. El error pasó a
   «Avisar fallas» y `e2e-boletin.sh` exporta el flujo para comprobar que la bandeja quedó. Dos pedidos de
   suscripción a la vez: el INSERT que no hace nada y el tope sumado en SQL (E17). `visibilitychange` y el intervalo a
   la vez: `checkedAt` se fija antes de esperar la red, así que el segundo no pregunta.
3. **Efectos en las partes integradas.** `cleanFreq` devuelve `null` con una frecuencia desconocida: sus dos usos
   (suscribir, preferencias) responden 422; el formulario solo manda las cuatro válidas. La limpieza en la lista agrega
   dos DELETE por hora (D1 cuenta como escritas solo las filas borradas). `dev-server.mjs` cambió su despacho de rutas
   (lo usan la consola y la analítica: sus pruebas de navegador pasan). El panel de vigencia se partió en
   `freshSummary` con el mismo texto cuando la publicación es reciente. La revisión de la pestaña abierta usa la
   dirección fija de `dashboard.json` con `no-cache` (ETag de Cloudflare Pages, `max-age=0, must-revalidate`), no la
   del arranque, que cambia en cada pedido y no aprovecha el 304.
4. **Pruebas que no prueban.** ✔ La primera prueba de E16 pasaba también con el código viejo (ponía la fecha a mano
   y no corría la limpieza que borraba la fila): ahora corre la limpieza de verdad y falla sin el arreglo. ✔ La
   prueba de la bandeja suponía que n8n guarda los datos de un nodo que falla; la reemplazó la comprobación con n8n de
   verdad. Las demás se corrieron contra `main` y fallan (E14, E15, E17, E18, E19, E20, E21, E22, E23, E24).

## Mantener esto al día

Al agregar una vista, un parámetro del enlace, un temporizador, una clave de `localStorage`, una tabla de D1 o un dato
estático de n8n, ubíquelo en el inventario y pregunte: ¿qué pasa si la vista se vuelve a pintar sin cambiar de
ruta? ¿Si llega un enlace con otro valor? ¿Si la red falla una vez? ¿Si el tutorial lo pulsa? ¿Si la persona vuelve
mañana, en una semana o en un mes, o deja la pestaña abierta? ¿Si dos pedidos llegan a la vez, o el segundo repite
el primero? ¿Qué pasa en un período (día, semana) en que no hay nada nuevo? Las pruebas de
`python/tests/test_maquinas_estado.py`, `python/tests/test_flujos_usuario.py` y, para el Tablero,
`python/tests/test_tablero_estados.py` reproducen esos casos y sirven de modelo.


## 22. Publicación candidata y puerta de accesibilidad (RCA 48372173832)

La corrida programada del 9 de diciembre generó los datos, pero falló 9 de 389 pruebas del navegador: contraste de Boletín (5), contraste de matriz C (2) y nombre accesible de la línea de tiempo D (2). No se desplegó ni archivó. La caché de adquisición de feeds se guardó antes de validar; no debe interpretarse como puntero de publicación. La corrida no guardó capturas de navegador: los contextos de axe son manuales.

```mermaid
stateDiagram-v2
    [*] --> Candidata
    Candidata --> Validando
    Validando --> Rechazada: falla el navegador
    Validando --> Aprobada: todas las puertas pasan
    Aprobada --> Desplegando
    Desplegando --> Publicada: verificación pública correcta
    Desplegando --> FalloDespliegue: fallo o versión incorrecta
    Rechazada --> [*]: conservar publicación anterior
    Publicada --> [*]
    FalloDespliegue --> [*]: investigar y reconciliar
```

Invariante: una matriz con avisos debe mantener contraste de texto >= 4,5:1 en todos los niveles, temas y estados de selección. Las rayas de próximos no deben aclarar el rojo bajo texto blanco. Las pruebas con avisos cruzan ambos temas y anchos; una prueba de CSS fuerza los cinco niveles de matriz aun con datos vacíos. Los fallos axe guardan JSON y captura antes de cerrar el contexto.

Riesgos pendientes, no corregidos por este PR: en `boletin-subs.js` el límite por dirección se comprueba antes del envío y se incrementa después; dos solicitudes simultáneas pueden superar el límite. El UPDATE de preferencias pendientes tampoco condiciona el estado a pendiente, por lo que puede intercalarse con una confirmación. En n8n el outbox de datos estáticos no garantiza exclusión mutua ni atomicidad con Gmail. Separar estos cambios del desbloqueo de publicación; exigir pruebas de concurrencia y migraciones antes de cambiar producción.

## 23. Tormentas: cálculo y lugares propios

El cálculo pasa por sus estados solo con el reloj: se vuelve a mirar cada minuto aunque no llegue nada, y desde `venceEn`
no se dibuja ninguna proyección. Si un pedido falla queda el cálculo anterior con su hora, y cada fallo seguido alarga la
espera hasta 10 minutos. Con el reloj del equipo atrasado no se muestra: se pide corregir la hora.

`tormentas-lugares/1` guarda la lista (nombre y coordenadas) y, para todos, el porcentaje y el tiempo que se necesita. No sale
del navegador. «Borrar todos» quita los lugares (con «Deshacer» mientras la página siga abierta) y deja el porcentaje y los
minutos; al borrar los datos del sitio se va todo. Si el navegador no deja escribir ni borrar, la página lo dice en vez de darlo
por hecho. Con dos pestañas, cada cambio se suma a lo que haya guardado la otra, también lo que esta no pudo guardar
(`junta`, `lugares.js`). Un valor que no se puede leer se toma como una lista vacía. Pruebas: `test_tormentas_pagina.py` y `tormentas-pagina.test.mjs`.

## 24. Tablero: ingreso y sesión

La cookie es del navegador y la comparten todas las pestañas. Cada página recuerda de quién es lo que muestra y lo manda en
`X-Tablero-Usuario`: con otra cuenta el servidor responde 409 y no mezcla nada.

```mermaid
stateDiagram-v2
    [*] --> SinSaber
    SinSaber --> ConSesion: me responde un perfil
    SinSaber --> Ingreso: 401, o pasan 2 s
    SinSaber --> NoResponde: red o 5xx
    NoResponde --> SinSaber: cada minuto
    Ingreso --> ConSesion: usuario y contraseña
    ConSesion --> Vencida: 401, su hora o 12 h sin respuesta
    ConSesion --> OtraCuenta: 409, entró otra en otra pestaña
    ConSesion --> SinPermiso: 403
    OtraCuenta --> ConSesion: pregunta quién hay y empieza de cero
    Vencida --> ConSesion: alguien ingresó, se mira cada 5 min
    ConSesion --> Saliendo: Salir
    Saliendo --> Cerrada: 200 o 401
    Saliendo --> SigueOtra: 409
    Saliendo --> Pendiente: sin respuesta
    Pendiente --> Saliendo: cada minuto y al recargar
    Cerrada --> Ingreso
    SigueOtra --> Ingreso
```

Invariantes: sin sesión no hay un dato interno en la página ni en su memoria; «Sesión cerrada» se dice solo si en ese navegador no queda ninguna;
«se vuelve a intentar» se dice solo mientras haya un intento por venir. Vencida, lo público sigue a la vista con su hora.

## 25. Tablero: consulta de cada minuto

```mermaid
stateDiagram-v2
    [*] --> Quieto
    Quieto --> Pidiendo: ingresa, pasa un minuto o vuelve a mirar
    Pidiendo --> AlDia: 200 o 304
    Pidiendo --> Fallo: red, 5xx o vence el plazo
    Pidiendo --> Quieto: 401, 403 o 409
    AlDia --> Pidiendo: un minuto, si alguien mira
    Fallo --> Pidiendo: un minuto
```

Con un fallo queda a la vista lo último, con su hora. Una respuesta que llega después de salir, o de vencido su plazo, no se usa (`quien`). Los archivos aparte
(`lecturas.js`, `avances.js`, `ayer.js`) distinguen «sin pedir», «pidiendo», «leído» y «falló», que era la causa de E8.

## 26. Tablero: qué pantalla se ve

```mermaid
flowchart TD
  hash((dirección)) --> publica{¿#/publico…?}
  publica -->|sí| pagina[Página pública, con o sin sesión]
  publica -->|no| datos{¿hay sesión o datos de afuera?}
  datos -->|no| ingreso[Ingreso]
  datos -->|sí| existe{¿existe?}
  existe -->|no| avisa[La primera que le toca, y se dice que no existe]
  existe -->|sí| toca{¿su cuenta la incluye?}
  toca -->|no| otra[La primera que sí, y se dice por qué]
  toca -->|sí| pedida[La pedida]
```

Invariante: después de cargar se ve exactamente uno de los tres (ingreso, pantallas, página pública) y, en las pantallas, una sola hoja. «Cómo amaneció» y «Lo que viene» están siempre
en la página, escondidas, para que el papel las lleve: quien busque algo por su clase tiene que decir en qué hoja (E30).

Un enlace nuevo empieza arriba. Atrás, Adelante y recargar devuelven a donde se estaba; en la sala, no (E37).

## 27. Tablero: modo sala

```mermaid
stateDiagram-v2
    [*] --> Fuera
    Fuera --> Girando: Modo sala, o recargar con la marca
    Girando --> Girando: 30 s, otra pantalla
    Girando --> EnPausa: Pausar
    EnPausa --> Girando: Seguir, o 15 min sin uso
    Girando --> Detenida: ventana abierta
    Detenida --> Girando: se cierra, o 15 min sin uso
    Girando --> Esperando: sale el ingreso o una página pública
    Esperando --> Girando: vuelven las pantallas
    Girando --> Fuera: Salir de sala o Escape en pantalla completa
    EnPausa --> Fuera: Salir de sala
```

En la sala se ven los números de siempre, con el mismo periodo. La vista de la persona espera sin cambiar (E31).

## 28. Tablero: vista de cada persona

```mermaid
stateDiagram-v2
    [*] --> Original
    Original --> Propia: cualquier cambio
    Propia --> Propia: otro cambio, u otra pestaña
    Propia --> SinGuardar: el navegador no deja escribir
    SinGuardar --> Propia: el siguiente cambio sí entra
    Propia --> Original: Volver a la vista original
    Original --> Comparando: Compararlos en la pantalla
    Propia --> Comparando: Compararlos en la pantalla
    Comparando --> Propia: Quedarme con este
    Comparando --> [*]: Volver, Personalizar o salir, queda la que tenía
```

Un tema quitado guarda cuánto pesaba ese día:

```mermaid
stateDiagram-v2
    [*] --> ALaVista
    ALaVista --> Quitado: la persona lo quita
    ALaVista --> SigueIgual: lo quita y está en alerta
    SigueIgual --> Quitado: deja de estarlo
    Quitado --> ALaVista: empeora, o la persona lo devuelve
```

Manda el permiso de la cuenta: ninguna preferencia guardada devuelve una sección que no le toca.

## 29. Tablero: mapas

```mermaid
stateDiagram-v2
    state "Todo el Perú" as Pais
    [*] --> Pais: Dónde coinciden
    Pais --> Pais: otra capa
    Pais --> Numero: toca un número con lugares
    Numero --> Pais: otra vez, otra capa, o su vista ya no lo lleva
    Pais --> Departamento: toca un departamento
    Departamento --> Pais: volver
```

Lo que se dibuja sale aparte de lo elegido (`queDibuja`): «sin dato», «cargando», «no cargó», el país, el detalle por provincia o un departamento. Un número
sin lugares, o con el mapa plegado o quitado, abre su lista. «Lo que viene» guarda su capa y su día; un día que ya pasó vuelve a los más cercanos.

## 30. Tablero: «Pedir datos»

```mermaid
stateDiagram-v2
    [*] --> Lista
    Lista --> Reservada: alguien pide, entra uno solo
    Reservada --> Pedida: el reloj la mandó
    Reservada --> Programada: la de siempre ya viene
    Reservada --> EnCurso: ya había una
    Reservada --> Fallo: no llegó a pedir
    Reservada --> Incierta: no se sabe si salió
    Pedida --> Espera: llega el documento o pasan 15 min
    Incierta --> Espera: pasa 1 min
    Fallo --> Lista: 2 min
    Programada --> Lista: llega o pasa su hora
    EnCurso --> Lista: llega o pasa su hora
    Espera --> Lista: 30 min entre todos, 12 h por persona
```

Lo incierto gasta el turno a propósito: si no, cortar la conexión a tiempo daría pedidos sin tope. Reglas en `situacion` y en
[pedir-datos.md](tablero/pedir-datos.md).

## 31. Tablero: cuentas e invitaciones

```mermaid
stateDiagram-v2
    [*] --> Pendiente: crear, con invitación
    Pendiente --> Activa: abre la invitación y recibe su contraseña
    Pendiente --> Futura: la abre antes de su fecha
    Futura --> Activa: llega la fecha
    Activa --> Vencida: pasa su plazo
    Vencida --> Activa: se amplía
    Activa --> Suspendida: suspender
    Suspendida --> Activa: reactivar
    Activa --> Pendiente: invitar de nuevo
    Activa --> Baja: dar de baja
    Suspendida --> Baja
    Baja --> Pendiente: reactivar, con otra invitación
```

«Vencida», «futura» y «pendiente» no se guardan: se calculan en cada solicitud (`situacion`), así que no hace falta que nadie las mueva. Suspender, dar de baja
e invitar cierran las sesiones abiertas. Siempre queda alguien que administra (`cuentas_guardia`). Una invitación sirve una vez, dura 72 horas y la nueva anula la anterior.

## 32. Tablero: un registro cargado

Cada guardado es una revisión y dice sobre cuál se escribió (`expectedRev`):

```mermaid
flowchart TD
  envio[Llega una fila] --> ve{¿Su cuenta ve lo guardado?}
  ve -->|no| oculta[oculta: no se escribe encima]
  ve -->|sí| rev{¿Misma revisión?}
  rev -->|es la anterior y dice lo mismo| repetida[repetida: ya entró, se responde igual]
  rev -->|no| conflicto[conflicto: 409 con lo vigente]
  rev -->|sí| cambia{¿Cambió algo?}
  cambia -->|sí| nueva[nueva revisión]
  cambia -->|no, y no vence| igual[igual: no se agrega nada]
  cambia -->|no, y vence| veces{¿Tres veces seguidas sin leerlo?}
  veces -->|no| confirmada[nueva: se confirma]
  veces -->|sí| revisar[por revisar campo por campo]
```

El lote entra entero o no entra. En la página, un formulario con cambios pregunta antes de irse (`tablero-guardia.js`), y repetir un envío cuya respuesta se
perdió usa la misma hora, para que el servidor lo reconozca (`tablero-envio.js`).

## 33. Reportes de problemas

```mermaid
stateDiagram-v2
    state "En el navegador" as Aqui {
        [*] --> Borrador
        Borrador --> GuardadoAqui: Guardar
        GuardadoAqui --> Enviado: el servidor da su número
        GuardadoAqui --> FaltanImagenes: entró el texto y no todas
        FaltanImagenes --> Enviado: Enviar lo que falta
    }
    state "En el servidor" as Alla {
        [*] --> Nuevo
        Nuevo --> Aceptado
        Nuevo --> Cerrado: con motivo
        Aceptado --> EnCurso
        Aceptado --> PorProbar
        EnCurso --> PorProbar
        PorProbar --> EnCurso: sigue mal
        Aceptado --> Cerrado
        EnCurso --> Cerrado
        PorProbar --> Cerrado
        Cerrado --> Aceptado: se reabre, con motivo
    }
    Enviado --> Nuevo
```

El texto se guarda antes de enviarlo: un fallo no pierde nada y repetir no duplica. En el servidor cada paso lleva la revisión que la persona veía; de dos a la vez
entra una. Los pasos permitidos están en una sola lista, `reportes-estados.js`, para el servidor y la consola.

## Recorrido del 30 de diciembre de 2026 por el Tablero

- **Cada control.** En siete pantallas, con un día real, se apretó hasta tres veces cada clase de control y se miró que algo cambiara, que lo marcado fuera lo que
  se ve y que no saliera «undefined» ni un ancho de más. De ahí salió E30.
- **Al azar.** 24 recorridos de 200 pasos: clics, enlaces, atrás, papel, sala, ventanas, sesión que vence, servidor caído y otros tamaños. Con la versión corregida no apareció
  ningún estado contradictorio.
- **En el sitio publicado**, solo leyendo y sin cuenta: quince páginas públicas. De ahí salió E34. Las pantallas con sesión se probaron con el servidor de prueba.
