# Cómo agregar algo al tablero

El sitio tiene una sola entrada «Tablero», que abre `/tablero/`. Lo nuevo no va por costumbre a una subpestaña: puede ir en la pantalla principal, en el detalle de un tema o en una subpestaña. Lo decide para qué sirve el dato, y se acuerda **antes** de programar.

## Primero, estas preguntas

Quien propone el contenido las responde por escrito, en el PR o en el canal entre equipos. Si falta una respuesta, se pregunta; no se supone.

1. ¿Qué decisión ayuda a tomar, y quién la toma?
2. ¿En qué lugar exacto se quiere ver? Diga la pantalla, el panel y junto a qué: «en Cómo amaneció, en la fila Agua», «en el detalle de Salud, debajo de la tabla».
3. ¿Reemplaza algo que ya está, lo completa o es nuevo?
4. ¿Con qué frecuencia cambia, de qué fuente sale y quién lo mantiene al día?
5. ¿Qué se muestra si el dato falta, si está atrasado y si es de un día malo, con muchos lugares a la vez?
6. ¿Es público en su fuente? Si no, va con cuenta.
7. ¿Cómo se ve? Adjunte un boceto a 1366 × 768 y otro de teléfono, con datos reales o de ejemplo rotulados, y diga qué pasa al tocar cada cosa.

El boceto se hace sobre una captura de la pantalla donde va, no en una hoja en blanco: así se ve qué se mueve para darle lugar. El [mapa interactivo](mapa/LEEME.md) trae una copia de cada pantalla: se toca el lugar, se describe lo que va ahí y se dibuja el recuadro encima.

## Dónde puede ir

| Lugar | Va ahí si | Cómo se agrega | Qué cuidar |
|---|---|---|---|
| **«Cómo amaneció», panel Frente externo** (`#/`) | Cambia lo que se decide hoy, cabe en una línea y se actualiza solo | Un indicador del [contrato](contrato/externo.schema.json) con su `dimension`, desde un lector de `python/enso/tablero/ext_*.py`. La fila del tema lo resume (`modelo1.js`) y el detalle lo lista sin más código | Las diez filas llenan la pantalla sin desplazarse: una más, o una fila más alta, se acuerda antes |
| **«Lo que viene»** (`#/viene`) | Es un pronóstico, con su modelo y su plazo | `python/enso/tablero/prospectiva.py` y `modelo2.js`. Un pronóstico propio se resume en una línea: `tarjetas.js`, como se explica abajo | Siempre dice «modelo» y cuánto ha acertado, si se sabe |
| **Detalle de un tema** (`#/detalle/<tema>`) | Explica o abre un dato de la principal: un mapa, una tabla, una serie | `detalleDimension()` en `pantalla1.js`, entre la tabla y «Para mirar». Un enlace suelto, en `mirar.js` | Usa los mismos datos que la fila, para que no digan dos cosas. La ventana de la principal y esta página muestran lo mismo |
| **«Indicadores»** (`#/indicadores`) | Siempre: es la lista de todo lo que el tablero lee | Un lector `ext_*.py` aparece solo. Un documento del sitio, en `lecturas.js` e `indicadores-sitio.js` | La clase (alerta solo si lo dijo una institución) y qué dice sin dato o atrasado |
| **Una subpestaña con cuenta, nueva** | Es un tema propio que no cabe en los que hay | La lista de `pantalla3.js` y `tema()` en `app.js` | Lo de adentro no se dibuja sin sesión |
| **Una subpestaña pública** (`#/publico/<id>`) | Tiene sentido por sí sola, también para quien no tiene cuenta | Una línea y un módulo, como se explica abajo | No aparece en la principal: quien solo mira esa pantalla no la verá |

Un mismo trabajo puede repartirse: la cifra que decide, en la principal; el mapa, en el detalle; la foto completa, en una subpestaña.

**Una foto fija no entra sola en la principal.** Sus cifras saldrían «atrasado» al vencer su plazo. O se escribe un lector que las actualice, o alguien las anota con su fecha en la consola de carga (`/admin/tablero.html`).

Los archivos de las cuatro primeras filas son compartidos. Quien los cambie avisa en el canal qué toca, y su PR trae la captura de antes y de después.

## Una línea en «Lo que viene»

Para un pronóstico con su propia fuente, como tormentas o dengue. Sale debajo de «Riesgo, capacidad y recuperación», el único espacio libre de esa pantalla a 1366 × 768. Caben **dos** líneas; se probó con tres y la pantalla se desborda. Hoy las ocupan tormentas y dengue: una tercera pide cambiar esa pantalla.

1. **La línea en la lista:** `public/assets/js/tablero/tarjetas.js`.

   ```js
   { id: 'dengue', titulo: 'Dengue, próx. 4 semanas', documento: 'dengue/resumen.json', minutos: 60, carga: () => import('./publico/dengue-tarjeta.js') },
   ```

   `titulo` tiene 24 letras como máximo. `documento` se busca en `public/tablero/`; si empieza con `/`, en la raíz del sitio. `minutos` es cada cuánto se vuelve a pedir, 5 como mínimo.

2. **El módulo**, que solo calcula y no toca la página:

   ```js
   export function tarjeta(doc, sedes, ahora) {
     if (!doc) return { texto: 'Sin dato: no llegó la proyección', hay: false };
     return { texto: 'Más casos en 12 distritos; 3 sedes ahí', hay: true, enlace: '#/publico/dengue' };
   }
   ```

* `doc` es `null` si nunca llegó. Si una descarga falla, queda el documento anterior: el módulo mira su fecha y dice si es viejo. «No hay» se escribe solo con un documento al día.
* `sedes` son las sedes activas, vacías si no hay datos internos. Se cuentan en el navegador: el módulo no las envía ni las guarda.
* `hay` va en `false` cuando no hay nada o no se sabe; el texto distingue los dos casos.
* `texto` lleva hasta 95 letras, para que quede en un renglón. Si el dato es de ejemplo, lo dice.
* Si el módulo falla o devuelve otra cosa, su línea dice por qué y las demás siguen. Lo mismo si su documento no llega en 20 segundos.
* En modo sala estas líneas no salen: con letra de 24 px no entran.

## Una subpestaña pública, en tres archivos

Entre las que ya hay: [Tormentas](../tormentas.md), [Dengue por distrito](dengue.md#la-página), Alimentos y Camas de hospital (`publico/camas.js`: camas ocupadas del país, por zona, en el mapa y por departamento).

1. **El módulo:** `public/assets/js/tablero/publico/<id>.js`.

   ```js
   import { html } from '../../lib/dom.js';

   const DATOS = new URL('../../../tablero/<carpeta>/', import.meta.url); // public/assets/tablero/<carpeta>/

   export async function montar(caja, { resto, anota }) {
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

   Con `desde: 'alimentos'` no sale en ningún menú: se abre desde esa otra subpestaña, y arriba lleva el menú de ella, con su entrada marcada para volver. Así va
   «Ruta de los alimentos», que se abre desde cada alimento de «Alimentos» (lo decidió P el 1 de enero de 2027).

3. **Su hoja de estilo, si la necesita:** `public/assets/css/tablero/<id>.css`, con cada regla bajo `[data-subpestana=<id>]`.

Para una subpestaña pública no hace falta tocar `app.js`, `publico.js`, `sitio.js`, `tablero.css` ni `index.html`. Si algo no alcanza, conviene cambiar el anfitrión (`publico.js`) para todas, no rodearlo en una.

## Una subpestaña con «Personalizar»

Si declara sus secciones, tiene lo mismo que «Cómo amaneció»: bordes que se arrastran o se mueven con las flechas, secciones que se pliegan y se ordenan, y listas
de las que se quita y se ordena. Cada subpestaña guarda lo suyo aparte; el estilo y «Lectura» son de todo el Tablero.

1. **En la lista**, `pantalla`. Las secciones van de izquierda a derecha. `normal` y `minimo` son partes de 100: los normales suman 100. Los identificadores no
   se cambian después, porque con ellos se guarda la vista de cada persona.

   ```js
   { id: 'ejemplo', nombre: 'Ejemplo', carga: () => import('./publico/ejemplo.js'), estilo: 'ejemplo.css', pantalla: {
     secciones: [{ id: 'ej-temas', nombre: 'Temas', normal: 45, minimo: 30 }, { id: 'ej-mapa', nombre: 'Mapa', normal: 30, minimo: 25 }, { id: 'ej-orden', nombre: 'Departamentos', normal: 25, minimo: 15 }],
     listas: [{ id: 'temas', nombre: 'Los temas' }] } },
   ```

2. **En el módulo**, `montar` recibe además `vista`:

   ```js
   export async function montar(caja, { resto, anota, vista }) {
     const doc = await documento();
     if (!caja.isConnected) return;
     vista.dibuja(caja, ({ visibles, plegadas }) => {
       const { son, pie } = visibles('temas', doc.temas); // [{ id, titulo, gravedad, … }]
       return {
         'ej-temas': { junto: '', cuerpo: html`<ul class="tb-temas">${son.map(tema)}</ul>${pie}`, rango: 3, resumen: () => [['2', 'temas en rojo', true]] },
         'ej-mapa': { cuerpo: html`<div class="tb-mapa-y">…</div>`, resumen: () => [['25', 'departamentos']] },
         'ej-orden': { cuerpo: html`<div class="tb-bloques">…</div>`, resumen: () => [['Loreto', 'el peor']] },
       };
     });
   }
   ```

* La función se llama otra vez con cada cambio de la vista: solo devuelve lo que se ve. Si cambian los datos del módulo, `vista.otraVez()`.
* `gravedad` es 0, 1, 2 (rojo) o `null` (sin dato). Lo rojo, lo que no tiene dato y lo que empeoró se ven aunque la persona los haya quitado. `fijo: 'motivo'` impide quitar otra cosa.
* Llame a `visibles` siempre, también con esa sección plegada: una lista que no se pide deja de salir en «Personalizar».
* `pie` nombra lo que la persona quitó y va debajo de la lista. Sin él, no sabría que falta algo.
* `resumen` es lo que se lee con la sección plegada: `[dato, qué es, si alerta]`. Ahí va lo que no se puede dejar de saber.
* `rango` es el peor color de la sección: 3 rojo, 2 naranja o ámbar, 1 amarillo, 0 verde, `null` sin dato. Con dos secciones plegadas, la tira angosta solo muestra ese color y
  lo que `resumen` marca como alerta (si nada lo está, su primer dato). Sin `rango`, sale el texto sin color.
* En un orden propio, lo que está en rojo va primero, y lo que estuvo en rojo y dejó de informar también. El módulo entrega su lista en el orden de siempre.
* Una lista entra hasta 2.000 cosas, con identificadores en minúsculas que empiezan con una letra. Otra cosa no se puede guardar, y «Personalizar» lo dice.
* Las clases `.tb-temas`, `.tb-mapa-y` y `.tb-bloques` hacen que lo que no entra se deslice dentro de su sección.
* No escriba en el módulo bordes, pliegues ni nada en `localStorage`. En papel sale siempre la vista original. El botón «Imprimir» lo pone el marco, como en «Cómo amaneció».
* Un mapa u otra pieza que se llena después lleva `data-aparte`: al redibujar no se vacía.

### Con periodo, indicadores y fórmulas

Hoy los usa [Alimentos y cosechas](alimentos-periodos.md). Las dos cosas son opcionales y se guardan aparte de lo de «Cómo amaneció».

* **Periodo.** Con `periodo: 'mes'` dentro de `pantalla` salen los cuatro botones y ese es el primero. `vista.dibuja` recibe `periodo`: el módulo calcula y dibuja todo con él.
* **Indicadores y fórmulas.** El tercer argumento de `vista.dibuja` dice qué se puede elegir; la ventana y lo guardado los pone `mandos-suyos.js`:

  ```js
  vista.dibuja(caja, ({ visibles, periodo, numeros, formulas, opciones }) => ({ … }), {
    secciones: [{ id: 'generales', nombre: 'Indicadores', caben: 8, minimo: 1, formulas: true, siempre: () => ['g-uno'], opciones: (formulas) => [{ id: 'g-uno', clase: 'listo', numero: { que: 'qué es', grande: '12 %' } }] }],
    metodos: [{ id: 'comparacion', nombre: 'Cómo se cuenta el mes', nota: '…', opciones: [['calendario', 'Mes calendario'], ['semanas4', 'Cuatro semanas']] }],
    formulas: { nuevo, conCampo, conLugar, falta, deBorrador, titulo, calcula, html },
  });
  ```

* `siempre()` son los de quien no eligió nada: eso no se guarda. Un indicador elegido que ya no existe se salta y se dice.
* Una fórmula se guarda como identificadores, números y listas cortas de ellos, hasta 12 partes; nunca texto libre. Qué quiere decir lo revisa el módulo cada vez que la lee.
* Un botón con `data-personalizar="lo que sea"` dentro de la caja abre la ventana.

## Las páginas por tema

Agua, vías, combustible, medicinas, precios y protestas comparten un módulo, `publico/temas.js`. Cada una muestra el resumen del tema, el mismo
detalle que abre «Cómo amaneció» y de cuándo es cada fuente. Al usar las mismas piezas, no pueden decir otra cosa que las pantallas.

Los datos salen de `GET /api/tablero/publico`: la parte pública del documento externo, que el robot arma y envía aparte
(`python/enso/tablero/ext_publico.py`). Para mostrar una fuente más hay que agregarla ahí, en `functions/_lib/tablero-publico.js` y en `TEMAS`;
una prueba falla si las listas difieren, si queda sin página, si no existe o si la llena una persona.

## Una subpestaña en el menú de pantallas

Con `antesDe: 2` en su línea de `subpestanas.js`, la subpestaña sale también en el menú de pantallas, a la izquierda de la que lleva ese
número en `acceso.js`. Al abrirla, la cabecera muestra ese mismo menú (`menu.js`) y no el de los datos públicos. Hoy la usan
[Alimentos y cosechas](alimentos.md) y [Combustibles](combustibles-visor.md), en ese orden. A 1366 px caben en una línea; otra pide cambiar ese menú.
[Cómo se conecta](cadenas/contrato.md) no la usa: va solo entre los datos públicos hasta que quien dirige el proyecto decida si se mira todos los días.

## Lo que hace el anfitrión

* Escribe el título (`h1`), el menú de subpestañas y los avisos. El módulo empieza en `h2`.
* Llama a `montar` una vez por dirección, con una caja nueva y vacía. La consulta de cada minuto no toca la caja: una búsqueda a medio escribir se conserva.
* `resto` es lo que sigue al id: en `#/publico/fen/agua` vale `agua`. Así una subpestaña tiene sus propias secciones con dirección.
* `anota(resto)` cambia lo que sigue al id en la dirección **sin volver a dibujar la caja**. Sirve cuando la persona elige algo adentro, como un departamento: al recargar o al enviar el enlace se ve lo mismo. «Atrás» sale de la subpestaña, no deshace la elección. Si la dirección ya es otra, no escribe ([E26](../rca-carrera-direccion-memoria.md)).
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

## Por qué las subpestañas públicas son así

Esta comparación es solo sobre cómo convive una vista pública y aparte con las pantallas. No dice que lo nuevo deba ir en una subpestaña.

| Ruta | A favor | Por qué no |
|---|---|---|
| Dos entradas «Tablero» en el menú | Nada que cambiar | Mismo nombre para dos cosas; git no lo avisa |
| La vista pública en el sitio y, desde ahí, un enlace a las pantallas | La pública no se mueve | Una foto fija sería la portada del tablero, y las pantallas quedarían a un clic más |
| Todo detrás del ingreso | Un solo permiso | Esconde datos públicos, y mientras no haya cuentas creadas nadie la vería |
| Un marco (`iframe`) por subpestaña | Aísla de verdad estilos y código | Repite la carga y complica el foco, la impresión y las direcciones; se justificaría con código de terceros |
| **Una entrada, una lista y una caja por subpestaña** | Dos personas trabajan en archivos distintos; una falla no arrastra al resto | Lo que cuesta está abajo |

Lo que cuesta: la pública queda a un clic del ingreso, no en el menú principal; no cuenta en las estadísticas de uso del sitio; y en una copia del sitio sin servidor la entrada «Tablero» no aparece.
