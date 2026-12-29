// Redibujar una parte de la página sin que la persona lo haya pedido (llegó, o no, algo que faltaba): lo que lee no se mueve, lo que
// abrió sigue abierto y el foco del teclado no cambia. Lo usan los mapas de Noticias y de la Memoria.

import { $$ } from './dom.js';
import { viewReady } from '../sitio.js';
import { sostenido } from './lugar.js';

/** Con qué reconocer un control en la página redibujada: su id, su nombre, la clave que se le puso (``data-key``) o, si no tiene
 * nada de eso, sus datos, los del recuadro en que está (las guías «Cómo leer esto» se llaman todas igual) y su texto. */
const keyOf = (el) => el.id || el.name || el.dataset.key || `${el.tagName} ${JSON.stringify([el.dataset, el.parentElement.dataset])} ${el.textContent}`;
const alike = (root, key) => $$('a, button, input, select, summary, [tabindex]', root).filter((x) => keyOf(x) === key);

/** Recuerda qué recuadros están abiertos y cuáles cerrados; devuelve la función que los deja igual después de redibujar. */
export function keepFolds(root) {
  const summaries = () => $$('details > summary', root);
  const folds = new Map(summaries().map((x) => [keyOf(x), x.parentElement.open]));
  return () => summaries().forEach((x) => { x.parentElement.open = folds.get(keyOf(x)) ?? x.parentElement.open; });
}

/** Recuerda el control enfocado; devuelve la función que lo enfoca otra vez, con lo que llevaba escrito. Contesta si pudo. */
function keepFocus(root) {
  const at = root.contains(document.activeElement) ? document.activeElement : null;
  if (!at) return () => true;
  const key = keyOf(at), nth = alike(root, key).indexOf(at);
  // Quitar de la página un campo a medio escribir lo aplica en mitad del dibujo, y el mapa salía sin ese filtro: se aplica antes.
  if (at.matches('input')) at.blur();
  return () => {
    const same = alike(root, key), to = same[nth] || same[0];
    if (!to) return false;
    if (to.matches('input')) to.value = at.value;
    to.focus({ preventScroll: true });
    return document.activeElement === to;
  };
}

/** El título que la persona tiene a la vista; si no hay ninguno, el de la sección que está leyendo. */
function titleInView(root, top) {
  const all = $$('h2[id], h3[id]', root).map((h) => [h.id, h.getBoundingClientRect().top]);
  return (all.find(([, y]) => y >= top && y < innerHeight) || all.filter(([, y]) => y < top).pop())?.[0];
}

/**
 * Lo que va a cambiar de alto es ``block``. Si la persona ya lo pasó (a lo más queda a la vista su final, en el tercio de arriba),
 * lo que lee después no se mueve de su lugar en la pantalla: devuelve la función que la desplaza lo que haga falta. No todos
 * los navegadores lo compensan solos, ni siempre (CSS «scroll anchoring»), y nunca si se cambió también lo que se lee.
 * ``root``: lo que se redibuja entero; sin él, lo que viene después de ``block`` se queda.
 */
export function holdBelow(block, root = null) {
  const top = document.querySelector('.site-header')?.getBoundingClientRect().bottom || 0;
  const id = root && titleInView(root, top);
  const mark = () => (root ? document.getElementById(id) : block.nextElementSibling);
  const y = mark()?.getBoundingClientRect().top;
  // Un lugar todavía vacío no ocupa nada (``display: none``) y mide cero desde arriba, como si ya se hubiera pasado: está donde
  // empieza lo que sigue.
  const { top: start, bottom: end } = block.getClientRects()[0] || { top: y, bottom: y };
  if (y === undefined || start >= top || end > top + innerHeight / 3) return () => {};
  return () => {
    // Al volver con Atrás la página ya se está llevando a su lugar (lib/lugar.js): si los dos la mueven, se pasa de largo.
    if (!sostenido()) scrollBy({ top: (mark()?.getBoundingClientRect().top ?? y) - y, behavior: 'instant' });
  };
}

/**
 * Redibuja ``root`` (``redraw``) y deja todo como estaba. ``fallback``: a dónde va el foco si su control ya no existe. ``hold``: la
 * función de ``holdBelow``. Las guías y las secciones plegadas de la versión B van en el mismo paso (``viewReady``): el sitio las
 * ponía un momento después, el foco no las encontraba y volvían a mover la página. Lo que se llena después del dibujo, con
 * archivos que ya llegaron, se acomoda en una segunda vuelta.
 */
export function keepingPlace(root, fallback, hold, redraw) {
  const reopen = keepFolds(root), refocus = keepFocus(root);
  redraw();
  viewReady();
  reopen();
  const spare = refocus() ? null : root.querySelector(fallback);
  spare?.focus({ preventScroll: true });
  hold();
  setTimeout(() => {
    viewReady();
    reopen();
    // El control no estaba todavía, o el relleno lo borró.
    if ([spare, document.body].includes(document.activeElement)) refocus();
    hold();
  });
}
