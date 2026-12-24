# Cómo agregar una subpestaña al tablero

El sitio tiene una sola entrada «Tablero», que abre `/tablero/`. Ahí conviven dos clases de contenido:

| Clase | Dirección | Quién la ve | Dónde se agrega |
|---|---|---|---|
| Pública | `#/publico/<id>` y `#/publico/<id>/<resto>` | Cualquiera, sin cuenta | Una línea en `subpestanas.js` y un módulo en `publico/` |
| Con cuenta | `#/`, `#/viene`, `#/detalle/<tema>` | Quien ingresó | `pantalla3.js` (`DIMENSIONES`, `BLOQUES` o `DECIDIR`) y `tema()` en `app.js` |

Un dato va en una pública solo si ya es público en su fuente. Ante la duda, va con cuenta.

## Una subpestaña pública, en tres archivos

1. **El módulo:** `public/assets/js/tablero/publico/<id>.js`.

   ```js
   import { html } from '../../lib/dom.js';

   const DATOS = new URL('../../../tablero/<carpeta>/', import.meta.url);

   export async function montar(caja, { resto }) {
     const r = await fetch(new URL('indicadores.json', DATOS));
     if (!r.ok) throw new Error(`indicadores.json: HTTP ${r.status}`);
     const doc = await r.json();
     if (!caja.isConnected) return; // la persona ya cambió de pestaña
     caja.innerHTML = String(html`<h2>${resto || 'Panorama'}</h2>…`);
   }
   ```

2. **La línea en la lista:** `public/assets/js/tablero/subpestanas.js`. El orden de la lista es el del menú.

   ```js
   { id: 'fen', nombre: 'Foto del 24 de diciembre', carga: () => import('./publico/fen.js'), estilo: 'fen.css' },
   ```

3. **Su hoja de estilo, si la necesita:** `public/assets/css/tablero/<id>.css`, con cada regla bajo `[data-subpestana=<id>]`.

No hace falta tocar `app.js`, `publico.js`, `sitio.js`, `tablero.css` ni `index.html`. Si algo no alcanza, conviene cambiar el anfitrión (`publico.js`) para todas, no rodearlo en una.

## Lo que hace el anfitrión

* Escribe el título (`h1`), el menú de subpestañas y los avisos. El módulo empieza en `h2`.
* Llama a `montar` una vez por dirección, con una caja nueva y vacía. La consulta de cada minuto no toca la caja: una búsqueda a medio escribir se conserva.
* `resto` es lo que sigue al id: en `#/publico/fen/agua` vale `agua`. Así una subpestaña tiene sus propias secciones con dirección.
* Si algo falla, dice cuál subpestaña, en qué paso y por qué, y lo deja en la consola. A los 15 segundos sin terminar, también lo dice. Las demás pestañas siguen.
* Pide recargar en vez de reintentar solo: no todos los navegadores vuelven a pedir un módulo que falló.

## Lo que rompe una vista traída del sitio principal

Se comprobó montando aquí la vista `#/tablero` del PR 231:

| Qué pasa | Por qué | Cómo se escribe |
|---|---|---|
| Los datos dan 404 | `assets/…` se resuelve desde `/tablero/` | `new URL('…', import.meta.url)` |
| El mapa sale todo negro, que se lee como el nivel más alto en todo el país | La política de esta página prohíbe `style="…"`; no se relaja | El atributo `fill="…"` de SVG, o una clase |
| Todas las opciones del menú salen marcadas | `tablero.css` también usa `tb-` | Otro prefijo (el id) y `aria-current` solo en la opción actual |
| Una tabla que se desplaza no se alcanza con el teclado | Falta el foco | `role="region" tabindex="0"` y un nombre (`aria-label`) |
| Los enlaces al sitio no llevan a nada | `#/noticias` es de la otra página | `../#/noticias` |

## La prueba que ya la revisa

`test_cada_subpestana_registrada_cumple_la_vara` abre cada subpestaña de la lista, sin cuenta y a 390 px, y falla si muestra menos de una línea, pide algo que no existe, incumple la política de seguridad, llama a la API con cuenta, se desborda a lo ancho o incumple WCAG 2.2 A o AA. No hay que escribirla: basta con la línea en la lista. Lo propio de cada subpestaña (sus cálculos, qué dice cuando falta un dato) sí necesita sus pruebas.

    cd python && python -m pytest tests/test_tablero_publico.py

Esa prueba mira la página en claro y al abrirla. No reemplaza la revisión: el módulo corre en la misma página que las pantallas, así que un cambio en `publico/` se lee con el mismo cuidado que uno en `app.js`.

## Por qué así

| Ruta | A favor | Por qué no |
|---|---|---|
| Dos entradas «Tablero» en el menú | Nada que cambiar | Mismo nombre para dos cosas; git no lo avisa |
| La vista pública en el sitio y, desde ahí, un enlace a las pantallas | La pública no se mueve | Una foto fija sería la portada del tablero, y las pantallas quedarían a un clic más |
| Todo detrás del ingreso | Un solo permiso | Esconde datos públicos, y mientras no haya cuentas creadas nadie la vería |
| Un marco (`iframe`) por subpestaña | Aísla de verdad estilos y código | Repite la carga y complica el foco, la impresión y las direcciones; se justificaría con código de terceros |
| **Una entrada, una lista y una caja por subpestaña** | Dos personas trabajan en archivos distintos; una falla no arrastra al resto | Lo que cuesta está abajo |

Lo que cuesta: la pública queda a un clic del ingreso, no en el menú principal; no cuenta en las estadísticas de uso del sitio; y en una copia del sitio sin servidor la entrada «Tablero» no aparece.
