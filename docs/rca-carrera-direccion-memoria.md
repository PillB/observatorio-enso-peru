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

## Arreglo

- `lib/dom.js`: `routeOf(hash)` y `replaceRoute(route, query)`, que **solo escribe si la dirección sigue siendo de
  esa pestaña**. Memoria (`writeState`), Boletín (`dropToken`, `keepHash`) y Noticias (`setUrl`) pasan por ahí.
- `historico.js`: `stillHere(root)` = la vista está en el documento **y** la dirección es `#/memoria`. Se mira antes
  de montar, después del reparto A/B y en cada redibujo: Memoria ya no se monta con los filtros de otra pestaña.

## Guardas

| Guarda | Qué atrapa | Mutación con la que se probó |
|---|---|---|
| `test_a_view_finishing_late_never_rewrites_another_tabs_address` (navegador) | Reproduce la carrera de forma determinista: retiene los `hashchange` de `window` (un envoltorio de `addEventListener`), suelta el catálogo, espera el reparto A/B y recién entonces entrega el `hashchange`. Comprueba que la dirección sigue en Mi zona, que Memoria no se montó y que Mi zona se pinta | Código de `main`: falla con `'#/memoria?area=20' == '#/zona?area=20'`. Sin la mirada a la dirección en `stillHere`: falla («Cargando el catálogo» ya no está) |
| `tests/js/dom-route.test.mjs` (`test_direccion_pestanas.py`) | `replaceRoute` no escribe sobre otra pestaña ni sobre una que empiece igual; escribe sin «?» si no hay filtros | Quitar la comparación de pestaña; comparar por prefijo |
| `test_no_view_rewrites_the_address_with_a_fixed_route` | Una llamada nueva a `history.replaceState`/`pushState` fuera de `lib/dom.js` y `sitio.js` (que conserva la pestaña actual) | — (estática) |

Un oyente de `hashchange` en captura sobre `window` no sirve para retener el evento: en Chromium 1243 corre después
de los oyentes normales de `window` (medido), por eso la prueba envuelve `addEventListener`.

## Lo que queda (compromisos)

- La prueba depende del orden «catálogo → reparto A/B (≤ 1,2 s) → dibujo»; espera 3 s después de que el catálogo llegó.
  Si el reparto A/B creciera por encima de eso, la prueba pasaría sin probar nada en el código viejo; el umbral está
  escrito en el comentario de la prueba.
- `sitio.js` sigue llamando a `replaceState` directamente: arma la dirección con la pestaña que ya está (`${path}`),
  y una prueba comprueba que siga siendo así.
