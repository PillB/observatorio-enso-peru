// Las piezas que comparten las ventanas de «Personalizar»: la de las pantallas con cuenta y la de una pantalla aparte.
import { html } from '../lib/dom.js';
import { esFijo } from './disposicion.js';

/** Con tantos elementos o más, llevar el último al principio pide un botón propio. */
const LARGA = 6;

/** En el borde el botón no se apaga con ``disabled``: perdería el foco de quien lo está apretando. */
const flecha = (lista, id, nombre, paso, signo, dice, borde) => html`<button type="button" class="tb-btn tb-mueve" data-mueve="${lista}:${id}:${paso}" aria-label="${dice} ${nombre}" title="${dice}" ${borde ? html`aria-disabled="true"` : ''}><span aria-hidden="true">${signo}</span></button>`;

function renglon({ lista, id, nombre, casilla, nota }, k, todos) {
  const n = todos.length;
  return html`<li>${casilla && !esFijo(id) ? html`<label class="tb-ver"><input type="checkbox" data-casilla="${lista}:${id}" ${casilla.puesta ? html`checked` : ''}> <span>${nombre}</span></label>` : html`<span class="tb-ver">${nombre}</span>`}
    ${nota || ''}<span class="tb-lugar"><span class="visually-hidden">lugar </span>${k + 1}<span class="visually-hidden"> de ${n}</span></span>
    <span class="tb-mueven">${n >= LARGA ? flecha(lista, id, nombre, -n, '⤒', 'Llevar al inicio', !k) : ''}${flecha(lista, id, nombre, -1, '↑', 'Subir', !k)}${flecha(lista, id, nombre, 1, '↓', 'Bajar', k === n - 1)}</span></li>`;
}

export const grupo = (titulo, nota, cosas) => html`<section class="tb-grupo-p"><h3>${titulo}</h3><p class="tb-nota" data-desde="2">${nota}</p><ol class="tb-orden">${cosas.map(renglon)}</ol></section>`;

/** Las vistas ya hechas y, para quien no arrastra, un botón de menos y uno de más por cada sección abierta. ``son``: [[id, partes de 100]]. */
export const cajaAnchos = ({ nota, repartos, va, son, nombre }) => {
  const paso = (id, n, signo, dice) => html`<button type="button" class="tb-btn tb-mueve" data-ensancha="${id}:${n}" aria-label="${dice}: ${nombre[id]}"><span aria-hidden="true">${signo}</span></button>`;
  return html`<section class="tb-grupo-p"><h3>Ancho de las secciones</h3><p class="tb-nota" data-desde="2">${nota}</p>
    <div class="tb-disenos" role="radiogroup" aria-label="Ancho de las secciones">${repartos.map((r) => html`<label class="tb-diseno"><input type="radio" name="reparto" data-reparto="${r.id}" ${r.id === va ? html`checked` : ''}> <span><strong>${r.nombre}</strong></span></label>`)}</div>
    ${son.length ? html`<ul class="tb-armadas" aria-label="Ancho de cada sección">${son.map(([id, n]) => html`<li><span>${nombre[id]}: ${Math.round(n)} de 100</span><span class="tb-mueven">${paso(id, -5, '−', 'Más angosta')}${paso(id, 5, '+', 'Más ancha')}</span></li>`)}</ul>` : ''}</section>`;
};

/** Hasta aquí la lista entra junto al titular en un renglón o dos; más larga, ahí se dice cuántos cambios son (tablero.css). */
const ENTRA = 34;
export function botonVista(que) {
  const lista = que.join(', '), larga = que.length > 1 && lista.length > ENTRA;
  return html`<button type="button" class="tb-link tb-personal" data-personalizar="vista" ${larga ? html`title="${lista}"` : ''}>Vista personal: ${larga ? html`<span class="tb-personal-n">${que.length} cambios</span>` : ''}<span class="tb-personal-l">${lista}</span></button>`;
}
