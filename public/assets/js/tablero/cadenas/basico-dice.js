// «Comer lo básico»: las frases. La del rango viene firmada y armada de reglas-canasta.js; las otras cuentan lo que ya pasó, siempre con las fechas de sus cuatro semanas.
import { html } from '../../lib/dom.js';
import { fechaCorta, rangoDeDias } from '../tiempo.js';
import { cuentaDe, deMas, LIMA } from './basico-modelo.js';

const MENOS = '\u2212', DURO = '\u00a0';
export const entero = (v) => Math.abs(Math.round(v));
/** «18 % más», «3 % menos», «lo mismo». */
export const cuanto = (v) => (entero(v) === 0 ? 'lo mismo' : `${entero(v)}${DURO}% ${v > 0 ? 'más' : 'menos'}`);
const conSigno = (v) => `${Math.round(v) > 0 ? '+' : Math.round(v) < 0 ? MENOS : ''}${entero(v)}`;
/** «−6 a +5 %»: en su renglón no cabe la frase. */
export const deAa = ([de, a]) => `${conSigno(de)} a ${conSigno(a)}${DURO}%`;
export const corto = (v) => `${conSigno(v)}${DURO}%`;
export const semanas = rangoDeDias;
export const enEl = ({ nombre }) => (nombre === 'Callao' ? 'el Callao' : nombre);

const lugares = (l) => { const { departamentos: n, callao } = cuentaDe(l); return [n && `${n} departamento${n === 1 ? '' : 's'}`, callao && 'el Callao'].filter(Boolean).join(' y '); };
const enTodos = (l) => `los ${lugares(l)}`.replace(/^los (?=1 |el )/, '');
const subio = ({ ya }) => Math.round(ya.pct) > 0;
/** «En cuatro semanas, comer lo básico subió 18 % en Piura y 6 % en Lima». «De 2 % en Apurímac a 18 % en Piura» se leía como que pasó de 2 a 18. Sin lo que ya pasó, la frase firmada del que se mira. */
export function titular(m, x) {
  const [mas] = m.con, lima = m.con.find((y) => y.id === LIMA);
  if (!mas) return x.dicho;
  if (!subio(mas)) return html`En cuatro semanas, comer lo básico <strong>no subió</strong> en ${enTodos(m.con)}.`;
  return html`En cuatro semanas, comer lo básico subió <strong>${entero(mas.ya.pct)}${DURO}% en ${enEl(mas)}</strong>${lima && lima !== mas && subio(lima) ? html` y <strong>${entero(lima.ya.pct)}${DURO}% en Lima</strong>` : ''}.`;
}
/** En cuántos subió y en cuántos más de lo que suele cambiar. */
export function segunda({ con }) {
  const suben = con.filter(subio), fuera = con.filter(({ ya }) => deMas(ya)).length;
  if (!suben.length) return '';
  return `Subió en ${suben.length === con.length ? `${lugares(con)}, ${con.length > 1 ? 'todos los que tienen' : 'el único con'} precio` : `${suben.length} de los ${con.length} lugares con precio`}${fuera ? `; en ${fuera === con.length ? 'todos' : fuera}, más de lo ordinario` : ''}.`;
}
/** Por qué un departamento no dice lo que viene, si es algo que le pasa a sus precios. */
export function calla({ motivo }) {
  const [, fecha] = /último precio es del (\d{4}-\d{2}-\d{2})/.exec(motivo) ?? [];
  return fecha ? `Su último precio es del ${fechaCorta(fecha)}.` : /^su rango mide/.test(motivo) ? 'Sus precios cambian demasiado para decir cuánto costaría.' : '';
}
/** Lo que ya pasó en el que se mira. */
export const yaPaso = (x) => (x.ya ? `En ${enEl(x)}, comer lo básico costó ${cuanto(x.ya.pct)} del ${fechaCorta(x.ya.desde)} al ${fechaCorta(x.ya.hasta)} que en las cuatro semanas de antes.`.replace('lo mismo del', 'lo mismo, del').replace(/(lo mismo, del .+) que en/, '$1, que en') : '');
/** Lo que se oye de un renglón. */
export const enVozAlta = (x) => [x.ya && `costó ${cuanto(x.ya.pct)}${deMas(x.ya) ? ', más de lo ordinario' : ''}`, x.rango ? `cambiaría ${deAa(x.rango)}` : 'lo que viene, sin dato'].filter(Boolean).join('; ');
