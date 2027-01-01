// «¿Cómo se adapta el campo?»: lo que ya hacen los agricultores y las empresas, lo que les cuesta cambiar y lo que pasó otras veces. Son hechos firmados que se imprimen tal cual; aquí no se aconseja nada.
import { html } from '../../lib/dom.js';
import { enlace } from '../piezas.js';
import { fechaCorta } from '../tiempo.js';
import { conArticulo, entera } from './arrastre-dice.js';

const QUIENES = [['agricultores', 'Agricultores'], ['empresas', 'Empresas']];
/** En este orden. Lo que cuesta cambiar se lee hasta con el mínimo de texto: ahí está la diferencia entre unos y otras. */
const GRUPOS = [['haciendo', 'Lo que ya hacen', 2], ['cuesta', 'Lo que cuesta cambiar', 1], ['otras-veces', 'Lo que pasó otra vez', 2]];

/** Las cifras de la frase, sin los años. */
const CIFRA = /(\d{1,3}(?:[ \u00a0]\d{3})+(?!\d)|\d+(?:,\d+)?)((?:[ \u00a0]%)?)/g, ANO = /^(?:19|20)\d{2}$/;
function conSusCifras(dice) {
  const l = [], t = entera(dice);
  let va = 0;
  for (const x of t.matchAll(CIFRA)) if (!ANO.test(x[0])) { l.push(t.slice(va, x.index), html`<strong>${x[0]}</strong>`); va = x.index + x[0].length; }
  return [...l, t.slice(va)];
}
/** Quién lo dice y dónde salió, sin el título de lo del medio: «MIDAGRI, en Gestión». */
const suNombre = (quien) => quien.split(', ').filter((x, i) => !i || /^(en|para) /.test(x)).join(', ');
const dia = (f) => (f.length === 10 ? `${fechaCorta(f)} ${f.slice(0, 4)}` : f.slice(0, 4));
const hecho = (caja) => (h) => html`<li${caja && h.caja === caja.id ? html` class="adp-suyo"` : ''}>${conSusCifras(h.dice)} <small>${h.fuentes.map((f, i) => html`${i ? '; ' : ''}${enlace(f.url, suNombre(f.quien))}, ${dia(f.fecha)}`)}</small></li>`;
const celda = (l, [hace, nombre], caja) => { const suyos = l.filter((h) => h.hace === hace); return html`<div>${suyos.length ? html`<h4>${nombre}</h4><ul>${suyos.map(hecho(caja))}</ul>` : ''}</div>`; };
const fila = (l, [grupo, dice, desde], caja) => { const suyos = l.filter((h) => h.grupo === grupo); return suyos.length ? html`<div class="adp-fila" data-desde="${desde}"><h3>${dice}</h3>${QUIENES.map((q) => celda(suyos, q, caja))}</div>` : ''; };
/** ``caja``: la que se tocó en la cadena. Lo suyo se marca y lo demás se queda: la diferencia entre unos y otras solo se ve con las dos columnas. */
export function loQueHacen(l, caja) {
  const marcado = caja && l.some((h) => h.caja === caja.id);
  return html`<section class="tb-panel cad-panel adp-panel"><h2 class="cad-pregunta">¿Cómo se adapta el campo?</h2>${marcado ? html`<p class="adp-marca" data-desde="1"><i></i>Lo que toca ${`a ${conArticulo(caja)}`.replace(/^a el /, 'al ')}</p>` : ''}${GRUPOS.map((g) => fila(l, g, caja))}</section>`;
}
