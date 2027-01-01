// «Comer lo básico»: las frases. La del rango viene firmada y armada de reglas-canasta.js; las otras cuentan lo que ya pasó, siempre con las fechas de sus cuatro semanas.
import { html } from '../../lib/dom.js';
import { fechaCorta, rangoDeDias } from '../tiempo.js';
import { cuentaDe, deMas, LIMA } from './basico-modelo.js';
import { SD } from './origen-dice.js';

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
/** Por qué un departamento no dice lo que viene, si es algo que le pasa a sus precios: en su renglón y, entero, al mirarlo. «s/d» en el que más subió se leía como un descuido. */
function porque({ motivo }) {
  const [, fecha] = /último precio es del (\d{4}-\d{2}-\d{2})/.exec(motivo) ?? [];
  if (fecha) return [`último precio, ${fechaCorta(fecha)}`, `Su último precio es del ${fechaCorta(fecha)}.`];
  return /^su rango mide/.test(motivo) ? ['cambia demasiado', 'Sus precios cambian demasiado para decir cuánto costaría.'] : [SD, ''];
}
export const callaCorto = (x) => porque(x)[0];
export const calla = (x) => porque(x)[1];
/** Qué es «lo básico»: va a la vista, porque nadie lo sabe. */
export const QUE_ES = 'Lo básico: los alimentos que come al menos la mitad de los hogares de cada departamento.';
/** El que tiene lo que viene y no lo que pasó: su cuenta pide precio, en los dos meses, de lo que suma 90 de cada 100 soles. */
const SIN_YA = 'No se sabe cuánto cambió ya: en esas ocho semanas no hay precio de algo que pesa mucho en lo básico.';
/** Lo que ya pasó en el que se mira. */
export const yaPaso = (x) => (!x.ya ? (x.rango ? SIN_YA : '') : `En ${enEl(x)}, comer lo básico costó ${cuanto(x.ya.pct)} del ${fechaCorta(x.ya.desde)} al ${fechaCorta(x.ya.hasta)} que en las cuatro semanas de antes.`.replace('lo mismo del', 'lo mismo, del').replace(/(lo mismo, del .+) que en/, '$1, que en'));
/** Lo que se oye de un renglón. */
export const enVozAlta = (x) => [x.ya && `costó ${cuanto(x.ya.pct)}${deMas(x.ya) ? ', más de lo ordinario' : ''}`, x.rango ? `cambiaría ${deAa(x.rango)}` : 'lo que viene, sin dato'].filter(Boolean).join('; ');
