// Que la respuesta a un toque se vea. En un teléfono el buscador queda al pie de la pantalla y su respuesta se pintaba
// debajo del borde: parecía que no había pasado nada. Lo usan Mi zona y la Memoria de desastres.

import { $ } from './dom.js';

const AIRE = 8;
const bajoLaCabecera = () => $('.site-header')?.getBoundingClientRect().bottom || 0;

/** Pone ``el``, con su rótulo si es un campo, justo debajo de la cabecera fija. Se mide: la cabecera ocupa una fila en una
 * computadora, dos en un teléfono y tres con la letra al doble. */
export function sube(el) {
  const de = el.labels?.[0] || el;
  de.scrollIntoView({ block: 'start' });
  scrollBy(0, de.getBoundingClientRect().top - bajoLaCabecera() - AIRE);
}

/** Si ``el`` no se ve entero entre la cabecera fija y el borde de abajo (o el teclado), sube la página hasta ``desde``, el
 * control que lo pidió. ``alto``: cuánto de él basta con ver, si es más largo que la pantalla. */
export function aLaVista(el, desde = el, alto = Infinity) {
  const r = el.getBoundingClientRect(), abajo = window.visualViewport?.height || innerHeight;
  if (r.top < bajoLaCabecera() || Math.min(r.bottom, r.top + alto) > abajo) sube(desde);
}
