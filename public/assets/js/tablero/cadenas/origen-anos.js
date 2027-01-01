// Las mismas semanas de cada año: lo que un lugar mandó ahora al lado de lo que mandó entonces. Con la temporada igual en todas las barras, lo que se ve es si
// viene subiendo o bajando de año en año, y si lo de ahora se sale de eso.
import { html } from '../../lib/dom.js';
import { rangoDeDias, sumaDias } from '../tiempo.js';
import { SD, t } from './origen-dice.js';
import { tramo } from './origen-modelo.js';
import { nombreDe } from './origen-nombres.js';

const ALTO = 60;
/** Del más viejo a este: ``{ ano, v }``. ``atras[0]`` es un año antes, y el año es el de la semana en que termina lo que se mira. */
export function porAno(x, fechas, i, n) {
  const este = Number(fechas[i].slice(0, 4)), antes = (x.atras ?? []).map((l, k) => ({ ano: este - k - 1, v: tramo(l, i, n) })).reverse();
  const desde = antes.findIndex((a) => a.v !== null);
  return desde < 0 ? [] : [...antes.slice(desde), { ano: este, v: tramo(x.serie, i, n) }];
}
/** «De 2019 a 2025, entre 12.300 y 20.900 t»: con esto se sabe si lo de ahora es raro sin contar barras. */
function entreCuanto(antes) {
  const v = antes.map((a) => a.v).filter((q) => q !== null), [menor, mayor] = [Math.min(...v), Math.max(...v)];
  return antes.length < 2 ? `En ${antes[0].ano}, ${t(mayor)}.` : `De ${antes[0].ano} a ${antes.at(-1).ano}, entre ${t(menor)} y ${t(mayor)}.`;
}
/** ``x``: el lugar que se mira, o el total. Sin años con que comparar no hay figura. */
export function anos(x, fechas, i, n) {
  const l = porAno(x, fechas, i, n), este = l.at(-1), tope = Math.max(1, ...l.map((a) => a.v ?? 0));
  if (!l.length) return '';
  const barra = ({ ano, v }, k) => (v === null ? '' : html`<rect class="${ano === este.ano ? 'cad-ano-si' : 'cad-ano'}" x="${k * 10 + 1.5}" width="7" y="${ALTO * (1 - v / tope)}" height="${(ALTO * v) / tope}"/>`);
  return html`<div class="cad-anos"><p class="cad-rotulo" data-desde="1"><b>${nombreDe(x)}, ${rangoDeDias({ desde: sumaDias(fechas[i], -7 * n + 1), hasta: fechas[i] })} de cada año</b><small>${este.ano}: <strong>${este.v === null ? SD : t(este.v)}</strong>. ${entreCuanto(l.slice(0, -1))}</small></p>
    <svg viewBox="0 0 ${l.length * 10} ${ALTO}" preserveAspectRatio="none" aria-hidden="true">${l.map(barra)}</svg>
    <ol class="cad-anos-eje">${l.map(({ ano, v }) => html`<li><span aria-hidden="true">${String(ano).slice(2)}</span><span class="visually-hidden">${ano}: ${v === null ? SD : t(v)}</span></li>`)}</ol></div>`;
}
