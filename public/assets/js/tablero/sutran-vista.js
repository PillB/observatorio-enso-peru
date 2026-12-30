// Cómo se ven las alertas de la SUTRAN en el detalle de «Transporte»: su propio recuadro, sus rombos en el mapa y su tabla. Solo
// dibuja; qué dicen lo decide sutran.js.
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { chip, enlace } from './piezas.js';
import { cuandoFue, fechaConAno } from './tiempo.js';
import { puntos } from './vias.js';

const PASO = { 3: 'Interrumpida', 2: 'Restringida' };
const cuantas = (l, rango) => l.filter((x) => x.rango === rango).length;
const n = (k, uno) => `${fmtNumber(k)} ${uno}${k === 1 ? '' : 's'}`;
const cuentas = (l) => `${n(cuantas(l, 3), 'interrumpida')} · ${n(cuantas(l, 2), 'restringida')}`;

/** De cuándo es, cómo se leyó y por qué no se suma. ``detalle`` ya dice que está atrasada, si lo está. */
const nota = (s, ahora) => html`<p class="tb-nota">Corte: ${cuandoFue(s.corte, ahora)}. ${s.detalle}. ${s.vencida ? 'Sus alertas ya no se listan: el paso pudo cambiar.' : 'No se suman a los tramos del MTC, porque pueden ser los mismos cierres.'} Fuente: ${enlace(s.enlace, 'alertas viales de la SUTRAN')}.</p>`;

const fila = (ahora) => (x) => html`<tr data-id="${x.id}"><td>${chip(`r${x.rango}`, PASO[x.rango])}</td><th scope="row">${x.lugar}<span class="tb-linea">${enlace(x.enlace, x.via) || x.via}</span></th><td>${x.causa.charAt(0).toUpperCase()}${x.causa.slice(1)}</td><td>${x.desde ? fechaConAno(x.desde, ahora) : 'sin fecha'}</td></tr>`;
const tabla = (l, ahora) => html`<table class="tb-tabla tb-vias-tabla"><thead><tr><th scope="col">Paso</th><th scope="col">Lugar</th><th scope="col">Causa</th><th scope="col">Desde</th></tr></thead><tbody>${l.map(fila(ahora))}</tbody></table>`;

/** Las interrumpidas a la vista y las restringidas plegadas. Sin ninguna entrega no sale nada. */
export function resumenSutran(s, ahora) {
  if (!s) return '';
  const cerradas = s.alertas.filter((x) => x.rango === 3), otras = s.alertas.filter((x) => x.rango !== 3);
  return html`<section class="tb-sutran"><h3>Alertas de la SUTRAN ${s.vencida ? '' : html`<span class="tb-nota">${cuentas(s.alertas)}</span>`}</h3>${nota(s, ahora)}
    ${cerradas.length ? tabla(cerradas, ahora) : ''}${otras.length ? html`<details><summary>Ver ${n(otras.length, 'restringida')}</summary>${tabla(otras, ahora)}</details>` : ''}</section>`;
}

/** Junto al mapa va toda plegada: la lista de al lado es la del MTC. */
export const tablaSutran = (s, ahora) => (s?.alertas.length ? html`<details class="tb-resto"><summary>Ver las alertas de la SUTRAN: ${cuentas(s.alertas)}</summary>${nota(s, ahora)}${tabla(s.alertas, ahora)}</details>` : '');

/** Si no llegó el reporte del MTC, las de la SUTRAN se ven igual. */
export const soloSutran = (s, ahora) => (s ? html`<div class="tb-vias">${resumenSutran(s, ahora)}</div>` : '');

const LADO = 11;
/** Un rombo sin relleno por distrito, más grande que el punto del MTC: donde coinciden se ven los dos. */
export const rombos = (pais, s) => (s ? puntos(pais, s.alertas).map((p) => html`<path class="tb-rombo tb-rombo-${p.rango}" d="M${p.x} ${p.y - LADO}l${LADO} ${LADO}-${LADO} ${LADO}-${LADO}-${LADO}Z"><title>SUTRAN: ${p.lugar}, ${n(p.cuantos, p.rango === 3 ? 'interrumpida' : 'restringida')}</title></path>`) : '');
