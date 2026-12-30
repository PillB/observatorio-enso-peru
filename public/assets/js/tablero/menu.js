// El menú de pantallas: las que ve la cuenta, y entre ellas las subpestañas públicas que piden un lugar («antesDe»).
// Lo dibujan la cabecera de las pantallas y la de esas subpestañas, para que al pasar de una a otra nada cambie de sitio.
import { html } from '../lib/dom.js';
import { PANTALLAS } from './acceso.js';

/** Los renglones del menú en su orden. ``antesDe``: el número de la pantalla a cuya izquierda va, la vea o no la cuenta. ``enMenu``: su nombre
 * corto, porque el menú de pantallas comparte renglón con la franja y los botones. */
export function renglones(ve, lista) {
  const pantallas = ve.map((n) => ({ orden: n, id: n, href: PANTALLAS[n].href, nombre: PANTALLAS[n].nombre }));
  const entre = lista.filter((s) => s.antesDe).map((s) => ({ orden: s.antesDe - 0.5, id: s.id, href: `#/publico/${s.id}`, nombre: s.enMenu ?? s.nombre }));
  const resto = lista.length ? [{ orden: Infinity, id: 'publico', href: '#/publico', nombre: 'Datos públicos' }] : [];
  return [...pantallas, ...entre, ...resto].sort((a, b) => a.orden - b.orden || 0);
}

export const menu = (ve, lista, actual) => html`<nav class="tb-nav" aria-label="Pantallas">${renglones(ve, lista).map((r) => html`<a href="${r.href}" ${r.id === actual ? html`aria-current="page"` : ''}>${r.nombre}</a>`)}</nav>`;
