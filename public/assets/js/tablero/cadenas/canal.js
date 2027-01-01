// El canal que riega una parte de un alimento, en los días en que casi no lleva agua. Un hecho al lado de la lluvia: no toca el dibujo de la cosecha, y nada va de uno a otro.
import { html } from '../../lib/dom.js';
import { fmtNumber } from '../../lib/format.js';
import { enlace } from '../piezas.js';
import { fechaCorta } from '../tiempo.js';

const DIA = 864e5, SEMANA = 7, ALTO = 100;
/** El de ese alimento, mientras lo último medido valga: una semana después ya puede llevar agua. */
export const suCanal = (l, id, hoy) => l?.find((x) => x.alimento === id && hoy <= x.vence) ?? null;

// --- El dibujo -----------------------------------------------------------------------------------------------------------------

const n = (v) => Math.round(v * 100) / 100;
const dias = (a, b) => Math.round((Date.parse(b) - Date.parse(a)) / DIA);
/** Una barra por día, con aire entre una y otra. El día que no se midió queda en blanco: un cero diría que no llevó nada. */
const barra = (y) => ([, v], i) => (v === null ? '' : html`<rect class="can-agua" x="${i + 0.12}" y="${n(y(v))}" width="0.76" height="${n(ALTO - y(v))}"/>`);
/** Lo usual de los siete días que terminan en su fecha; el primero y el último se cortan con el dibujo. */
function banda({ serie, usuales }, y) {
  const de = serie[0][0];
  return usuales.map(([fecha, desde, hasta]) => { const fin = dias(de, fecha) + 1, x = Math.max(0, fin - SEMANA); return html`<rect class="can-usual" x="${x}" y="${n(y(hasta))}" width="${fin - x}" height="${n(y(desde) - y(hasta))}"/>`; });
}
const llevo = (v) => fmtNumber(v, 1);
/** «9 a 17»: como en la frase, sin decimales. */
const entre = ({ desde, hasta }) => `${fmtNumber(Math.round(desde))} a ${fmtNumber(Math.round(hasta))}`;
function dibujo(x) {
  const { serie, usuales, hoy, bajo, normal } = x, tope = Math.max(...serie.map(([, v]) => v ?? 0), ...usuales.map((u) => u[2])), y = (v) => ALTO * (1 - v / tope), corte = dias(serie[0][0], bajo.desde);
  const pc = (v) => `${n(y(v))}%`, primero = serie.find(([, v]) => v !== null);
  return html`<div class="can-marco"><svg class="can-dibujo" role="img" aria-label="Agua del canal, día por día, del ${fechaCorta(primero[0])} al ${fechaCorta(hoy.fecha)}: pasó de ${llevo(primero[1])} a ${llevo(hoy.valor)} ${x.unidad}"><svg viewBox="0 0 ${serie.length} ${ALTO}" width="100%" height="100%" preserveAspectRatio="none">${banda(x, y)}${serie.map(barra(y))}<path class="can-corte" d="M${corte} 0V${ALTO}"/></svg></svg>
    <svg class="can-dice" aria-hidden="true"><text x="0" y="${pc((normal.desde + normal.hasta) / 2)}" dy="0.35em">lo usual: ${entre(normal)}</text><text class="can-hoy" x="0" y="100%" dy="-0.25em">${fechaCorta(hoy.fecha)}: ${llevo(hoy.valor)}</text></svg>
    <svg class="can-fechas" aria-hidden="true"><text x="0" y="1em">${fechaCorta(serie[0][0])}</text><text x="${n((100 * corte) / serie.length)}%" y="1em">${fechaCorta(bajo.desde)}</text></svg></div>`;
}
const clave = ({ unidad }) => html`<p class="cad-clave" data-desde="1"><span><i class="can-c-agua"></i>lo que llevó cada día, ${unidad}</span><span><i class="can-c-usual"></i>lo usual de esas semanas</span></p>`;

// --- En la página -----------------------------------------------------------------------------------------------------------------

/** Quién lo mide y, si se sabe por qué se cortó, quién lo cuenta y qué día. */
const deQuien = ({ fuente, causa }) => [enlace(fuente.url, fuente.institucion), ...(causa?.fuentes ?? []).map((f) => html`${enlace(f.url, f.institucion)}, ${fechaCorta(f.fecha)}`)];
/** Las dos frases van siempre juntas y a la vista: sin la segunda, se leería que al limón le falta agua. */
export function canal(x) {
  if (!x) return '';
  const son = deQuien(x);
  return html`<section class="tb-panel cad-panel can-panel"><div class="cad-dice"><p class="cad-semana" data-desde="1">Hasta el ${fechaCorta(x.hoy.fecha)}</p><h3>Cuánta agua lleva el canal</h3></div><div class="can-junto"><div>${dibujo(x)}${clave(x)}</div><div><p data-desde="1">${x.frases.lleva}</p><p data-desde="1">${x.frases.riega}</p></div></div>
    <p class="tb-nota" data-desde="2">${son.length > 1 ? 'Fuentes' : 'Fuente'}: ${son.map((f, i) => html`${i ? '; ' : ''}${f}`)}.</p></section>`;
}
