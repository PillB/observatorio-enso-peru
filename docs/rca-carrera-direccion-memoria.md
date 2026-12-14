# RCA: las publicaciones del 11 y del 14 de diciembre de 2026 no salieron (Memoria reescribía la dirección de Mi zona)

Corridas: [48696001895](https://github.com/PillB/observatorio-enso-peru/actions/runs/48696001895) (11 dic, 02:10 UTC)
y [49196205041](https://github.com/PillB/observatorio-enso-peru/actions/runs/49196205041) (14 dic, 02:07 UTC), las dos
`repository_dispatch` del n8n sobre `main` (efac37f). Cada una construyó los datos bien, falló en «Browser checks
against the built site» y no desplegó: el sitio se quedó con la publicación de la tarde anterior hasta la corrida
siguiente (unas 18 horas).

## Qué falló

Una sola prueba, la misma en las dos corridas (418 pasaron):

```
tests/test_flujos_usuario.py::test_every_tab_agrees_on_the_publication_and_the_official_state
AssertionError: Locator expected to contain text 'Último ICEN publicado: +4,50 °C'
Actual value: Memoria de desastres · 1559–2026 … Castilla (Piura, Piura) … Mostrando 25 de 4939 registros
```

**No es un dato errado.** «+4,50 °C» es el ICEN oficial de setiembre de 2026 del IGP, el que la página muestra bien
en Resumen y El Niño Costero; la prueba solo lo usa como texto esperado. Lo que falló es que, en `#/zona?area=20`, el
`<main>` mostraba **Memoria de desastres filtrada por Piura** («?area=20», el parámetro de Mi zona).

## Causa raíz

Una carrera entre dos dueños de la dirección:

1. La prueba abre `#/memoria` y, en cuanto aparece su título, pasa a `#/zona?area=20`. El catálogo de Memoria
   (`eventos.json`, 4939 registros) sigue llegando.
2. Cambiar la dirección encola el evento `hashchange`; el enrutador (`app.js render`) pinta Mi zona recién cuando ese
   evento corre.
3. Si en ese hueco termina de llegar el catálogo, `historico.js` monta Memoria: su vista **sigue en el documento**
   (la guarda de E25, `root.isConnected`, la deja pasar), lee los filtros de la dirección (los de Mi zona: `area=20`) y
   `writeState` hace `history.replaceState('#/memoria?area=20')`.
4. Corre el `hashchange`, el enrutador lee la dirección **ya reescrita** y pinta Memoria otra vez. Mi zona no aparece.

La ventana es de milisegundos; depende de que la respuesta del catálogo y el `hashchange` caigan en el mismo turno de
la cola de tareas. Por eso falló en 2 de las últimas 10 corridas de publicación y nunca en el PR.

**Por qué E25 no lo cubrió.** E25 (`test_leaving_memoria_before_its_catalog_arrives_keeps_the_new_tab`) suelta el
catálogo *después* de que Mi zona ya está pintada: prueba el caso «la vista ya no está», no el caso «la vista sigue en
el documento pero la dirección ya es otra». La guarda miraba el DOM; la verdad sobre qué pestaña quiere la persona es
la dirección, y durante ese hueco las dos no coinciden.

**El mismo patrón en otra vista.** `boletin.js dropToken` escribía `#/boletin…` tras la respuesta del servidor al
confirmar o dar de baja una suscripción: quien cambiaba de pestaña mientras esperaba volvía al Boletín.

## Lo que dice la norma

En el estándar HTML, cambiar el fragmento (asignar `location.hash`, seguir un enlace `#…`, Atrás/Adelante) cambia la
dirección **en el acto** y encola el `hashchange` como una tarea aparte: «queue a global task on the DOM manipulation
task source … to fire an event named hashchange» ([HTML, *update document for history step
application*](https://html.spec.whatwg.org/multipage/browsing-the-web.html#update-document-for-history-step-application)).
`history.replaceState` cambia la dirección y, por norma, «does not cause a hashchange event to be fired»
([HTML, *URL and history update steps*](https://html.spec.whatwg.org/multipage/browsing-the-web.html#url-and-history-update-steps)).
Entre las dos cosas corre cualquier tarea ya encolada (la respuesta del catálogo, el reparto A/B). La dirección es la
única verdad disponible en ese hueco: el DOM todavía es el de la vista vieja.

La práctica de los enrutadores actuales es la misma idea con otra forma: cada navegación lleva una señal que se aborta
cuando empieza otra, y el trabajo asíncrono de la vista vieja la consulta antes de escribir
([`NavigateEvent.signal`, Navigation API](https://developer.mozilla.org/docs/Web/API/NavigateEvent/signal);
[Chrome: *Modern client-side routing*](https://developer.chrome.com/docs/web-platform/navigation-api)). La Navigation
API es *Baseline 2026, newly available*: los teléfonos con navegadores de antes de 2026 no la tienen, por eso aquí la
señal se construye a mano sobre la dirección.

## Arreglo

- `lib/dom.js`: `routeOwner(route)`. Cada vista que escribe su dirección (Memoria, Boletín, Noticias) crea un dueño
  al pintarse; el dueño recuerda la dirección que vio y escribe **solo si la dirección sigue siendo esa o la que él
  mismo escribió**. Cualquier cambio que no hizo la vista (otra pestaña, otro enlace a la misma pestaña, Atrás, el
  tutorial, el selector de versiones) la deja sin dueño. Es la «señal abortada» de la Navigation API, sin la API.
- `historico.js`: `here()` = la vista está en el documento (E25) **y** su dueño sigue siéndolo. Se mira antes de
  montar, después del reparto A/B y en cada redibujo: Memoria tampoco se monta con los filtros de otra dirección.
- `boletin.js`: `dropToken` (tras la respuesta del servidor al confirmar o dar de baja) y `keepHash` usan el dueño.
- `app.js` (Noticias): `setUrl` usa el dueño.

## Validación

**La carrera, sin trucos.** Un guion abre `#/memoria`, espera un tiempo al azar (0–1,2 s), pasa a `#/zona?area=20`
como la prueba de CI, con la CPU 4 veces más lenta (CDP `Emulation.setCPUThrottlingRate`) y el catálogo retrasado al
azar (0–1,5 s) en el servidor; mira el título y la dirección 4 s después.

| Código | Pruebas | Terminó en Memoria con «#/memoria?area=20» |
|---|---|---|
| `main` (efac37f) | 120 | **23** (19 %) |
| Primer arreglo (solo la pestaña) | 120 | 0 |
| Arreglo final (dueño de la dirección) | 60 | 0 |

(Prueba exacta de Fisher, 23/120 frente a 0/120: p < 10⁻⁷.) En CI la carrera salió 2 de 10 veces: el mismo orden de
magnitud.

## Red team: cinco maneras en que el primer arreglo podía estar mal

| # | Hipótesis | Prueba | Resultado |
|---|---|---|---|
| 1 | Otro enlace a la **misma** pestaña en el hueco (el tutorial va de `#/memoria` a `#/memoria?vista=resumen`; el mapa de alertas enlaza `#/memoria?nivel=distrito&area=…`): mirar solo la pestaña lo deja pasar | `test_a_new_memoria_link_wins_over_the_memoria_that_was_loading`: con servidor (reparto A/B retenido), cambia la dirección y suelta el reparto | **Agujero real**: el primer arreglo dejaba «#/memoria» sobre el enlace nuevo. Arreglado con `routeOwner`; la prueba falla en `main` y en el primer arreglo |
| 2 | El botón **Atrás** abre el mismo hueco | `test_going_back_while_memoria_loads_returns_to_the_previous_tab` | Se sostenía; la prueba falla en `main` (`'#/memoria' == '#/costero'`) |
| 3 | El **Boletín** escribe su dirección tras la respuesta del servidor | `test_confirming_and_leaving_the_bulletin_before_the_server_answers_keeps_the_new_tab` | Falla en `main` (`'#/boletin?area=20'`: además leía los filtros de Mi zona); pasa |
| 4 | Otras vistas leen la dirección después de esperar datos (`zona.js readArea`, `app.js newsParams`, Datos `serie`, Boletín `params`) | Lectura del código | Benigno: solo pintan en su propio DOM, que el enrutador reemplaza; ninguna escribe la dirección. La guarda estática impide que una escritura nueva entre sin dueño |
| 5 | La prueba determinista es inestable o no prueba nada | 15 repeticiones de las 5 pruebas de E25/E26 (75 corridas): 0 fallas; cada una falla en `main`; mutaciones de `routeOwner` (sin comparar la dirección vista, sin recordar lo escrito) hacen fallar `dom-route.test.mjs` | Se sostiene |

## Guardas

| Guarda | Qué atrapa | Mutación con la que se probó |
|---|---|---|
| `test_a_view_finishing_late_never_rewrites_another_tabs_address` (navegador) | La carrera de CI, determinista: retiene los `hashchange` de `window` (envuelve `addEventListener`), suelta el catálogo, espera el reparto A/B y recién entonces entrega el evento | `main`: `'#/memoria?area=20' == '#/zona?area=20'`, el síntoma de CI. Sin la mirada a la dirección en `here()`: falla |
| Las tres pruebas del red team (arriba) | Misma pestaña, Atrás, Boletín | Fallan en `main` |
| `tests/js/dom-route.test.mjs` (`test_direccion_pestanas.py`) | `routeOwner` no escribe sobre otra pestaña, otro enlace a la misma, ni una pestaña que empiece igual; sigue siendo dueño de lo que escribió | Sin comparar la dirección vista; sin actualizar lo escrito: fallan |
| `test_no_view_rewrites_the_address_with_a_fixed_route` | Una llamada nueva a `history.replaceState`/`pushState` fuera de `lib/dom.js` y `sitio.js` (que conserva la pestaña actual, `${path}`, y una prueba lo fija) | — (estática) |

Un oyente de `hashchange` en captura sobre `window` no sirve para retener el evento: en Chromium 1243 corrió después
de un oyente normal registrado antes (medido), por eso la prueba envuelve `addEventListener`. Y la prueba espera las
respuestas con `expect_response`, no con `wait_for_function`, que evalúa texto y la CSP del sitio lo bloquea.

## Lo que queda (compromisos)

- No se usa la Navigation API (`navigate` + `signal`), que sería la solución de la plataforma: no está en los
  navegadores de antes de 2026, que el sitio debe atender en teléfonos viejos. Cuando lo esté, `routeOwner` puede
  apoyarse en ella.
- El enrutador sigue escuchando `hashchange`, no `popstate` (que la norma dispara sin tarea de por medio y cerraría el
  hueco desde el enrutador): Safari viejo disparaba `popstate` al cargar la página, y un cambio de enrutador toca todas
  las vistas. El dueño de la dirección cierra el hueco desde las vistas, que son las que escriben.
- Las pruebas esperan 3 s (Memoria) o 1–1,5 s tras soltar lo retenido; el reparto A/B espera hasta 1,2 s. Si creciera
  por encima, las pruebas dejarían de abrir el hueco en el código viejo; está dicho en sus comentarios.
- La publicación sigue detenida si una prueba de navegador falla: es lo correcto (AGENT.md §7, preferir no publicar lo
  que no se puede avalar). El costo es que una carrera rara en una prueba detiene el sitio unas 18 h; lo que lo baja es
  que las carreras de este tipo ya no pasen por el código, no reintentar la prueba.

## Anexo: la falla de WebKit que apareció en este PR

La corrida de CI de este PR (49389055565, `journeys`) falló en
`test_tours_fit_every_reference_device[webkit]`: «iPhone SE (3.ª generación): Memoria de desastres · paso 7 de 20:
tooltip», el tooltip del mapa encima de la ventana del tutorial. **No la causó este PR**: la misma falla salió el mismo
día en otra rama sin cambios en el código del sitio (`claude/project-thread-3fa7dm`, 6dd03bb y fa6180f), y es
intermitente (pasó en `e1a1e38`).

**Causa raíz** (medida con WebKit local y un espía de eventos): el tooltip se abría con un `pointermove` **de verdad**
(`isTrusted`, `pointerType` «mouse») en el punto exacto donde la prueba tocó «Siguiente» (304, 627). Tras el toque, el
tutorial mueve su ventana y el mapa se redibuja debajo del puntero quieto; WebKit (y Chromium ante un movimiento sin
desplazamiento) manda entonces un `pointermove` al elemento nuevo bajo el puntero, y el mapa lo tomaba como «pasar el
puntero». Con el código anterior, 2 de 4 recorridos abrieron el tooltip en el paso 7; con el arreglo, 0 de 5.

**Arreglo**: `pointerMoved(e)` (lib/dom.js) anota en captura dónde estaba el puntero en cada evento y devuelve falso si
un evento llega al mismo punto que el anterior (el puntero no se movió); los eventos que arma la página (la
demostración del tutorial, `isTrusted` falso) siempre cuentan. Lo usan los tooltips de la Memoria y del mapa de
alertas, y la analítica «pasó el cursor» del Boletín, que contaba esos mismos eventos como pasadas.

**Pruebas**: `tests/js/dom-pointer.test.mjs` (casos a mano) y `test_a_still_pointer_does_not_open_the_memoria_tooltip`
(Chromium: llegar moviendo abre el tooltip; tocar y repetir el mismo punto no; mover 3 px lo vuelve a abrir). Falla
con el código de `main`.

**Compromisos**: el tooltip del mapa de alertas usa el mismo código pero no tiene su propia prueba de navegador (sus
puntos dependen de la fecha de los avisos); lo cubre la prueba de la función. Un puntero que de verdad vuelve
exactamente al mismo píxel entre dos eventos no abriría el tooltip hasta moverse un píxel más.
