// «Comer lo básico»: las frases. La del rango viene firmada y armada de reglas-canasta.js; las otras cuentan lo que ya pasó, siempre con las fechas de sus cuatro semanas.
import { html } from '../../lib/dom.js';
import { fechaCorta, rangoDeDias, sumaDias } from '../tiempo.js';
import { alturas, cuentaDe, deMas, LIMA, REPITE } from './basico-modelo.js';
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
/** «de Piura», «del Callao», «de los 12 departamentos». Siempre de sus mercados: cuando un departamento se aparta de los demás, sus mercados cambian más que lo que de verdad pagan sus familias (Validación, 1 de enero). */
const del = (quien) => `de ${quien}`.replace(/^de el /, 'del '), enEl = ({ nombre }) => (nombre === 'Callao' ? 'el Callao' : nombre);

const lugares = (l) => { const { departamentos: n, callao } = cuentaDe(l); return [n && `${n} departamento${n === 1 ? '' : 's'}`, callao && 'el Callao'].filter(Boolean).join(' y '); };
const enTodos = (l) => `los ${lugares(l)}`.replace(/^los (?=1 |el )/, '');
const subio = ({ ya }) => Math.round(ya.pct) > 0;
/** «En las últimas cuatro semanas, lo básico costó 18 % más que en las cuatro anteriores en los mercados de Piura, y 6 % más en los de Lima»: firmada. «En cuatro semanas subió» se entendía desde hace un mes hasta hoy, y es un tramo contra otro. «De 2 % en Apurímac a 18 % en Piura» se leía como que pasó de 2 a 18. Sin lo que ya pasó, la frase firmada del que se mira. */
export function titular(m, x) {
  const [mas] = m.con, lima = m.con.find((y) => y.id === LIMA);
  if (!mas) return x.dicho;
  if (!subio(mas)) return html`En las últimas cuatro semanas, lo básico <strong>no costó más</strong> que en las cuatro anteriores en los mercados ${del(enTodos(m.con))}.`;
  return html`En las últimas cuatro semanas, lo básico costó <strong>${cuanto(mas.ya.pct)}</strong> que en las cuatro anteriores <strong>en los mercados ${del(enEl(mas))}</strong>${lima && lima !== mas && subio(lima) ? html`, y <strong>${cuanto(lima.ya.pct)} en los de Lima</strong>` : ''}.`;
}
/** En cuántos subió y en cuántos más de lo que suele cambiar. */
export function segunda({ con }) {
  const suben = con.filter(subio), fuera = con.filter(({ ya }) => deMas(ya)).length;
  if (!suben.length) return '';
  return `Subió en ${suben.length === con.length ? `${lugares(con)}, ${con.length > 1 ? 'todos los que tienen' : 'el único con'} precio` : `${suben.length} de los ${con.length} lugares con precio`}${fuera ? `; en ${fuera === con.length ? 'todos' : suben.length === con.length ? `${fuera} de los ${con.length}` : fuera}, más de lo ordinario` : ''}.`;
}
/** Por qué un departamento no dice lo que viene, si es algo que le pasa a sus precios: en su renglón y, entero, al mirarlo. «s/d» en el que más subió se leía como un descuido. Lo que empieza de otra manera es del trabajo, y no sale. */
const PORQUES = [
  [/último precio es del (\d{4}-\d{2}-\d{2})/, ([, f]) => [`último precio, ${fechaCorta(f)}`, `Su último precio es del ${fechaCorta(f)}.`]],
  [/^su rango mide/, () => ['sin pronóstico', 'Sus precios cambian demasiado para decir cuánto costaría.']],
  [REPITE, () => ['precio repetido', 'Su precio oficial se repite de una semana a otra: puede haber subido o bajado sin que se vea ahí.']],
  [/^menos de cuatro de cada cinco alimentos/, () => ['pocos precios', 'En el último mes, menos de cuatro de cada cinco de sus alimentos básicos tuvieron precio.']],
  [/^en el último mes no hay precio (.+), que es (\d+) de cada 100/, ([, de, n]) => ['pocos precios', `En el último mes no hay precio ${de}, que es ${n} de cada 100 soles de lo básico.`]],
];
function porque({ motivo }) {
  const [como, dice] = PORQUES.find(([x]) => x.test(motivo)) ?? [];
  return como ? dice(como.exec(motivo)) : [SD, ''];
}
export const callaCorto = (x) => porque(x)[0];
export const calla = (x) => porque(x)[1];
/** Qué es «lo básico»: va a la vista, porque nadie lo sabe. */
export const QUE_ES = 'Lo básico: los alimentos que come al menos la mitad de los hogares de cada departamento, a los precios de sus mercados.';
/** El que tiene lo que viene y no lo que pasó: su cuenta pide precio, en los dos meses, de lo que suma 90 de cada 100 soles. */
const SIN_YA = 'No se sabe cuánto cambió ya: en esas ocho semanas no hay precio de algo que pesa mucho en lo básico.';
/** Lo que ya pasó en el que se mira. */
export const yaPaso = (x) => (!x.ya ? (x.rango ? SIN_YA : '') : `En los mercados ${del(enEl(x))}, lo básico costó ${cuanto(x.ya.pct)} del ${fechaCorta(x.ya.desde)} al ${fechaCorta(x.ya.hasta)} que en las cuatro semanas de antes.`.replace('lo mismo del', 'lo mismo, del').replace(/(lo mismo, del .+) que en/, '$1, que en'));
/** «del 4 al 31 ene», o «del 7 dic al 3 ene». */
const delAl = ({ desde, hasta }) => `del ${desde.slice(0, 7) === hasta.slice(0, 7) ? Number(desde.slice(8)) : fechaCorta(desde)} al ${fechaCorta(hasta)}`;
export const deAntes = ({ desde }) => ({ desde: sumaDias(desde, -28), hasta: sumaDias(desde, -1) });
const soles = (v) => html`<strong>S/${DURO}${Math.round(v)}</strong>`;
/** Lo mismo en plata, con palabras firmadas: de dos porcentajes, uno encima del otro, nadie sacaba la cuenta. Sin lo que ya pasó no hay de dónde partir; sin lo que viene, queda la primera mitad. */
export function enSoles(x) {
  if (!x.ya) return '';
  const { ahora, de, hasta } = alturas(x);
  return html`De cada S/${DURO}100 que costaba ${delAl(deAntes(x.ya))}, ${soles(ahora)} ${delAl(x.ya)}${x.rango ? html`, y entre ${soles(de)} y ${soles(hasta)} ${delAl(x)}` : ''}.`;
}
/** Va pegada a los soles, firmada: un locutor dijo «lo que antes le costaba cien soles, ahora le cuesta ciento dieciocho». */
export const LAS_FAMILIAS = 'Lo que pagan las familias suele cambiar menos que los precios de los mercados.';
/** Lo que se oye de un renglón. */
export const enVozAlta = (x) => [x.ya && `costó ${cuanto(x.ya.pct)}${deMas(x.ya) ? ', más de lo ordinario' : ''}`, x.rango ? `cambiaría ${deAa(x.rango)}` : 'lo que viene, sin pronóstico'].filter(Boolean).join('; ');
