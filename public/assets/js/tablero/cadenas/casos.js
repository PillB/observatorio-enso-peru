// «En la chacra», los próximos meses: la vista. Las cuentas son de casos-modelo.js, las frases de casos-dice.js y el dibujo de casos-vistas.js. Aquí se pasa de un calor a otro.
import { html } from '../../lib/dom.js';
import { antesODespues, aparte, corto, enVoz, esteAnio, gris, laUltimaVez, pregunta, queNoches, segunda, titular } from './casos-dice.js';
import { cabezas, filas, maquina } from './casos-siembras.js';
import { calendario, calores, clave, tabla } from './casos-vistas.js';
import { enlace } from '../piezas.js';
import { cuenta, para } from './reloj.js';

/** Lo que tarda el dibujo de un calor a otro. */
const PASO = 900;
/** ``k`` en null: el último, que tiene algo de cada cosa que hay que explicar. ``lugar`` vacío: donde más se pierde. */
export const QUIETO = Object.freeze({ k: null, de: 0, t: 1, lugar: '' });
export const elegido = (e) => e.proximos.l.find((f) => f.id === e.alimento) ?? e.proximos.l[0];
const enCual = (e, f) => e.caso.k ?? f.nombres.length - 1;
const puestoDe = (e, f) => f.lugares.find((x) => x.lugar === e.caso.lugar) ?? f.lugares[0];

/** Las barras del calendario se reparten el mismo alto que los tubos: con tres provincias son más altas que con nueve. */
const CHICA = 20, GRANDE = 64, CIFRA = 24;
const deBarras = (f, alto) => Math.max(CHICA, Math.min(GRANDE, alto / f.lugares.length - CIFRA));
const queMeses = (f, x) => (f.enSiembras ? `Se cosecha ${x.siembras.length > 1 ? 'de' : 'en'} ${corto(x.siembras.map((s) => s.cosecha))} de ${x.siembras.at(-1).cosecha.slice(0, 4)}` : `${corto(f.meses)} de ${f.meses.at(-1).slice(0, 4)}`);
/** Cómo va este año se queda aquí: arriba, con «hoy, 7; entonces, 3,6», 4 de 4 lectores apostaban a que viene 1983. */
function aquiAbajo(f, x) {
  const ahora = esteAnio(f, x), dice = [f.enSiembras && f.regla.quePasa, aparte(f), ahora].filter(Boolean).join(' ');
  return f.enSiembras || ahora ? html`<details class="cad-datos"><summary>${f.enSiembras ? 'La tabla' : 'Cómo va este año'}</summary>${tabla(f)}<p data-desde="3">${dice}</p></details>` : '';
}
/** La papa: los dos años a la vez, y nada que escoger salvo la provincia. Lo de una hectárea va al pie de sus tubos: arriba, junto a lo de Lima, cada porcentaje era de otra cosa y nadie sabía de cuál. ``mide``: los píxeles del dibujo, del renglón y de lo que va sobre cada tubo. */
function deLaPapa(f, x, mide) {
  const par = antesODespues(f, x), de = queNoches(f, x), antes = laUltimaVez(f);
  return { dos: html`${antes.map((t) => html`<span class="cas-antes">${t}</span> `)}`, hay: antes.length > 0, dibujo: html`${de ? html`<p class="cas-ahora" data-desde="1">${de}</p>` : ''}<div class="cas-junto">${filas(f, x.lugar)}<div>${cabezas(f, x)}${maquina(f, x, mide)}${par.length ? html`<p class="cas-suyas" data-desde="1">${par.map((t) => html`<span>${t}</span> `)}</p>` : ''}</div></div>` };
}
/** Los que van por mes: un calor a la vez, que se escoge. */
function porMeses(e, f, x, { alto }) {
  const k = enCual(e, f);
  return { hay: true, dos: html`<strong>${segunda(f, x, k)}</strong> <span data-desde="2">${gris(f)}</span>`, dibujo: html`<p class="cas-ahora" data-desde="1"><b>Elija un calor.</b></p>${calores(f, x, k)}${calendario(f, x.lugar, { ...e.caso, k }, deBarras(f, alto))}` };
}
/** De quién son los datos, sin el nombre de su serie: 2 de 4 lectores preguntaron qué es PISCOt. */
const deQuien = ({ casos, fuente: otra }) => { const x = casos.fuente ?? otra; return { ...x, institucion: x.institucion.split(',')[0] }; };
/** Lo que manda cada lugar a Lima es del mercado, y no de quien midió las noches. */
const susFuentes = (e, f) => [deQuien(f.regla), ...(f.regla.casos.abasto ? [e.son?.find((a) => a.id === f.id)?.nodo.fuente] : [])].filter(Boolean);
const losDatos = (l) => html`${l.length > 1 ? 'Fuentes' : 'Fuente'}: ${l.map((x, i) => html`${i ? '; ' : ''}${enlace(x.url, x.institucion)}`)}`;
export function pagina(e, mide) {
  const f = elegido(e), x = puestoDe(e, f), { dos, hay, dibujo } = f.enSiembras ? deLaPapa(f, x, mide) : porMeses(e, f, x, mide);
  return html`<section class="tb-panel cad-panel cas-panel"><div class="cad-dice"><p class="cad-semana" data-desde="1">${queMeses(f, x)}</p><h2 class="cad-pregunta">${pregunta(f, x)}</h2><p class="cad-respuesta" data-desde="1">${titular(f, x).map((s, i) => (i % 2 ? html`<strong>${s}</strong>` : s))}</p>${hay ? html`<p class="cad-segunda" data-desde="1">${dos}</p>` : ''}</div><p class="visually-hidden" role="status" data-desde="1">${enVoz(f, x, enCual(e, f))}</p>
    ${dibujo}${clave(f)}</section>
  ${aquiAbajo(f, x)}
  <p class="tb-nota" data-desde="1">${losDatos(susFuentes(e, f))}.</p>`;
}

// --- De un calor a otro -------------------------------------------------------------------------------------------------------

export const aQuieto = (e) => { para(e); e.caso = QUIETO; };
const suave = (t) => t * t * (3 - 2 * t);
/** ``que``: el número del calor. ``quieto``: la persona pidió que nada se mueva. */
export function alTocar(e, que, pinta, { quieto = false, reloj } = {}) {
  const k = Number(que), de = enCual(e, elegido(e)), pone = (ms) => { const t = Math.min(1, ms / PASO); e.caso = { ...e.caso, k, de, t: suave(t) }; return t < 1; };
  para(e);
  if (quieto || k === de) { pone(PASO); pinta(); } else cuenta(e, pone, pinta, reloj);
}
export const alLugar = (e, lugar, pinta) => { para(e); e.caso = { ...e.caso, t: 1, lugar }; pinta(); };
