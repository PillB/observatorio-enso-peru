// Las frases de «Del mayorista al puesto». Dicen cuánto cambió cada punta y cuándo; ninguna dice que una movió a la otra, ni cuánto «falta» pasar: eso no
// avisa de lo que hará el puesto.
import { fmtNumber } from '../../lib/format.js';
import { precio, soles } from '../publico/alimentos-modelo.js';
import { fechaCorta } from '../tiempo.js';
import { delDia, SD } from './origen-dice.js';
import { conArticulo } from './origen-nombres.js';
import { deGolpe, hasta, porSol } from './puesto-modelo.js';

const centimos = (v) => Math.round(v * 100), verbo = (v) => (centimos(v) > 0 ? 'subió' : 'bajó');
/** «+3,40», «−0,77», «0,00». */
export const conSigno = (v) => (v === null ? SD : `${centimos(v) > 0 ? '+' : centimos(v) < 0 ? '−' : ''}${precio(Math.abs(v))}`);
/** «subió 3,40», «bajó 2,40», «no cambió». */
export const enPalabras = (v) => (centimos(v) ? `${verbo(v)} ${precio(Math.abs(v))}` : 'no cambió');
/** «Lo usual es el de 2021 a 2025.» Una vez, junto a la primera cifra que lo usa. */
export const losAnosDe = ({ nodo }) => { const l = nodo.reciente?.normal?.anos; return l ? ` Lo usual es el de ${l.join(' a ')}.` : ''; };
const EPOCA = ' en esta época';
/** ``viejo``: el último precio ya venció; entonces se pregunta en pasado. */
export const pregunta = (a, viejo = false) => `¿Cuánto ${viejo ? 'costaba' : 'cuesta'} ${conArticulo(a.nombre)} en los puestos de Lima?`;
/** El último día o, en otra visita, lo que costaba ese día. ``alFinal``: es la última. */
export function titular(a, fecha, alFinal) {
  if (!alFinal) { const v = hasta(a.visitas.puesto, fecha); return [`El ${fechaCorta(fecha)}, ${v === null ? SD : `${soles(v)} el kilo`}`, '']; }
  const veces = delDia(a.nodo);
  return [`${soles(a.r.valor)} el kilo`, veces && `${veces}${EPOCA}`];
}
const cambio = (v, donde) => (v === null ? `${donde}, ${SD}` : centimos(v) ? `${verbo(v)} ${soles(Math.abs(v))} ${donde}` : `no cambió ${donde}`);
/** «En cuatro semanas subió S/ 3,40 en el puesto y S/ 4,06 al por mayor.» El primer día nada ha cambiado, y no se dice. */
export function segunda(a, x, fecha, alFinal) {
  if (fecha === a.desde) return '';
  const mismo = x.mayor !== null && x.puesto !== null && centimos(x.mayor) * centimos(x.puesto) > 0, mayor = mismo ? `${soles(Math.abs(x.mayor))} al por mayor` : cambio(x.mayor, 'al por mayor');
  return `${alFinal ? 'En cuatro semanas' : `Desde el ${fechaCorta(a.desde)}`} ${cambio(x.puesto, 'en el puesto')} y ${mayor}.`;
}
/** Cuándo pasó: si la mitad o más fue entre dos visitas. */
export function cuando(a) {
  const g = deGolpe(a);
  const de = g && g.de.slice(0, 7) === g.a.slice(0, 7) ? Number(g.de.slice(8)) : g && fechaCorta(g.de);
  return g ? `Entre el ${de} y el ${fechaCorta(g.a)} ${verbo(g.cambio)} ${soles(Math.abs(g.cambio))} en el puesto.` : '';
}
/** «cerca de S/ 1,10»: al décimo, que es lo que se sabe, y escrito como los precios. */
const cerca = ({ valor }) => `cerca de S/\u00a0${fmtNumber(valor, 1)}0`;
/** Lo que suele pasar con los cinco juntos. Va aparte y nombra al promedio: un alimento solo se aparta mucho de él. */
export function enPromedio(enlaces) {
  const { alza, baja } = porSol(enlaces), pronto = (l) => (l.every((x) => x.pronto) ? ', casi todo en la primera semana' : '');
  const uno = (x, que) => `cuando el mayorista ${que} S/\u00a01, el puesto suele ${que === 'cambia' ? 'cambiar' : que === 'sube' ? 'subir' : 'bajar'} ${cerca(x)}`;
  const dice = alza && baja && cerca(alza) === cerca(baja) ? [uno(alza, 'cambia')] : [alza && uno(alza, 'sube'), baja && uno(baja, 'baja')].filter(Boolean);
  return dice.length ? `En el promedio de los cinco alimentos, ${dice.join('; ')}${pronto([alza, baja].filter(Boolean))}.` : '';
}
/** Lo que oye quien no ve la pantalla. */
export const enVoz = (a, x, fecha, alFinal) => `${a.nombre}. ${titular(a, fecha, alFinal).filter(Boolean).join(', ')}. ${segunda(a, x, fecha, alFinal)}`.trim();
