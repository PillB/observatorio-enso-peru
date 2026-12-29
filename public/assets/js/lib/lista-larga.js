// Una lista larga, por partes: crea solo las filas que se muestran y siempre dice cuántas son de cuántas.
//
// La pestaña «Perú» de Noticias pintaba sus 2419 noticias de una vez: 724 598 px de alto en un teléfono (unas 860
// pantallas) y 57 000 elementos (25-12-2026). La versión B del sitio escondía las que pasaban de 12, pero igual las
// creaba. Aquí las demás no existen hasta que se piden; los filtros y la búsqueda siguen mirando la lista completa,
// porque quien llama filtra antes de llamar.

import { html, $ } from './dom.js';
import { fmtNumber } from './format.js';

/** Filas al abrir y las que agrega cada toque. */
export const PRIMERAS = 20;
export const PASO = 40;

/** «Se muestran 20 de 2419 noticias», y lo mismo cuando se ven todas: nunca un total sin decir cuántas faltan. */
export function cuenta(n, total, [una, varias]) {
  return `Se muestran ${fmtNumber(n)} de ${fmtNumber(total)} ${total === 1 ? una : varias}`;
}

/**
 * Pinta ``items`` en ``el``. ``fila(item)``: su <li> (html de dom.js). ``nombre``: singular y plural. ``cola``: lo que
 * se dice sobre el total («del Perú en los últimos 14 días»). ``quedan(resto)``: una frase sobre las filas que aún no
 * se ven (los avisos rojos que faltan). ``primeras``: cuántas filas al abrir.
 * Devuelve ``verHasta(i)``: muestra las filas necesarias para que exista la ``i`` y la devuelve; y ``vistas()``.
 */
export function ponerLista(el, { items, fila, nombre, cola = '', primeras = PRIMERAS, quedan = () => '' }) {
  let n = 0;
  el.innerHTML = String(html`<p class="muted small lista-n" data-lista-n role="status"></p><ul class="feed" data-clip="1"></ul><div class="lista-mas" hidden><p class="small" data-lista-quedan></p><button type="button" class="btn ghost" data-lista-mas></button></div>`);
  const ul = $('ul', el), pie = $('.lista-mas', el), boton = $('[data-lista-mas]', el);
  const muestra = (hasta) => {
    const tanda = items.slice(n, hasta);
    ul.insertAdjacentHTML('beforeend', String(html`${tanda.map(fila)}`));
    n += tanda.length;
    const resto = items.slice(n);
    $('[data-lista-n]', el).textContent = `${cuenta(n, items.length, nombre)}${cola}.`;
    $('[data-lista-quedan]', el).textContent = resto.length ? quedan(resto) : '';
    boton.textContent = `Ver ${fmtNumber(Math.min(PASO, resto.length))} más`;
    pie.hidden = !resto.length;
  };
  muestra(primeras);
  let pulsado = -Infinity;
  // Las filas nuevas entran donde estaba el botón: el segundo toque de un doble toque abría la noticia que quedó debajo.
  ul.addEventListener('click', (e) => { if (e.timeStamp - pulsado < 500) e.preventDefault(); }, true);
  boton.addEventListener('click', (e) => {
    pulsado = e.timeStamp;
    const primera = n;
    muestra(n + PASO);
    // Quien usa el teclado o un lector sigue desde la primera fila nueva, no desde el final de la página.
    enfoca(ul.children[primera]);
  });
  return { verHasta: (i) => { if (i >= n) muestra(i + 1); return ul.children[i]; }, vistas: () => n };
}

/** El foco a una fila: a su título con enlace, o a la fila misma si no tiene. */
export function enfoca(li, opciones) {
  if (!li) return;
  const t = $('.feed-title a', li) || li;
  if (t === li) li.tabIndex = -1;
  t.focus(opciones);
}
