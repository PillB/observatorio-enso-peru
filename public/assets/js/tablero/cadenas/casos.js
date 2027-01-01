// «En la chacra», los próximos meses: la vista. Las cuentas son de casos-modelo.js, las frases de casos-dice.js y el dibujo de casos-vistas.js. Aquí se pasa de un calor a otro.
import { html } from '../../lib/dom.js';
import { aparte, corto, enVoz, esteAnio, gris, pregunta, segunda, titular } from './casos-dice.js';
import { cabezas, calendario, calores, clave, filas, maquina, tabla } from './casos-vistas.js';
import { fuente } from './origen-vistas.js';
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
/** ``alto`` y ``aire``: los píxeles del dibujo y del renglón sobre cada tubo. */
export function pagina(e, { alto, aire, ancha }) {
  const f = elegido(e), k = enCual(e, f), x = puestoDe(e, f), camino = { ...e.caso, k }, dice = segunda(f, x, k), ahora = esteAnio(f, x), cuando = f.enSiembras ? `Se cosecha ${x.siembras.length > 1 ? 'de' : 'en'} ${corto(x.siembras.map((s) => s.cosecha))}` : `${corto(f.meses)} de ${f.meses.at(-1).slice(0, 4)}`;
  const dibujo = f.enSiembras ? html`<div class="cas-junto">${filas(f, x.lugar, camino)}<div>${cabezas(x)}${maquina(x, camino, { alto, aire, ancha })}</div></div>` : calendario(f, x.lugar, camino, deBarras(f, alto));
  return html`<section class="tb-panel cad-panel cas-panel"><div class="cad-dice"><p class="cad-semana" data-desde="1">${cuando}</p><h2 class="cad-pregunta">${pregunta(f, x)}</h2><p class="cad-respuesta" data-desde="1">${titular(f, x).map((s, i) => (i % 2 ? html`<strong>${s}</strong>` : s))}</p><p class="cad-segunda" data-desde="1"><strong>${dice}</strong>${gris(f) ? html` <span data-desde="2">${gris(f)}</span>` : ''}</p></div><p class="visually-hidden" role="status" data-desde="1">${enVoz(f, x, k)}</p>
    ${calores(f, x, k)}${ahora ? html`<p class="cas-ahora" data-desde="1">${ahora}</p>` : ''}${dibujo}${clave(f)}</section>
  ${f.enSiembras ? html`<details class="cad-datos"><summary>La tabla</summary>${tabla(f)}<p data-desde="3">${f.regla.quePasa} ${aparte(f)}</p></details>` : ''}
  <p class="tb-nota" data-desde="1">${fuente(f.regla.casos.fuente ? f.regla.casos : f.regla)}.</p>`;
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
