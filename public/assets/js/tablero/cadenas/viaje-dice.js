// Las frases de «En el camino». Hablan del diésel de un viaje, nunca del precio del alimento: el kilo lleva unos céntimos más cuando el viaje gasta más del doble.
// ``x`` dice qué está pasando: ``{ via, diesel }``, en 0 o en 1.
import { fmtNumber } from '../../lib/format.js';
import { soles } from '../publico/alimentos-modelo.js';
import { fechaCorta } from '../tiempo.js';
import { laVia } from './origen-caminos.js';
import { centimos, cualEs, total } from './viaje-modelo.js';

const pct = (v) => `${Math.round(v)}\u00a0%`;
/** «con la Panamericana Sur cerrada»; si son varias, «con vías cerradas», que las nombra la otra pantalla. */
const cerradas = ({ cortes }) => (new Set(cortes.map((c) => c.via)).size > 1 ? 'con vías cerradas' : `con ${laVia(cortes[0].via)} cerrada`);
export const pregunta = (o) => `¿Cuánto más gasta en diésel un camión de ${o.nombre} a Lima, ${cerradas(o)}?`;
/** «Más del doble» se entiende de una; cerca del doble o por debajo, va en %. */
const veces = (mas) => (mas >= 105 ? 'Más del doble' : `${pct(mas)} más`);
const COMO = {
  juntos: (v, mas) => (mas >= 105 ? `${pct(mas)} más que el ${fechaCorta(v.antes.fecha)}` : `que el ${fechaCorta(v.antes.fecha)}, por el camino largo y al precio de hoy`),
  via: (v) => `por el camino largo, al precio ${v.sola ? 'de hoy' : `del ${fechaCorta(v.antes.fecha)}`}`,
  diesel: () => 'por el camino de siempre, al precio de hoy',
  '': (v) => `por el camino de siempre, al precio ${v.sola ? 'de hoy' : 'de ese día'}`,
};
/** Con qué se compara es el viaje sin ninguna de las dos cosas. */
export function titular(v, x) {
  const cual = cualEs(x), mas = total(v, x);
  return [cual ? `${veces(mas)} en diésel` : v.sola ? 'Lo de un viaje sin desvío' : `Lo mismo que el ${fechaCorta(v.antes.fecha)}`, COMO[cual](v, mas)];
}
/** «de 6 a 23 céntimos»: a un céntimo, que es lo que se sabe. Los dos números son de dos camiones distintos. */
export function enCentimos(l) {
  const [a, b] = l.map((c) => Math.round(Math.abs(c))).sort((p, q) => p - q), son = b === 1 ? 'céntimo' : 'céntimos';
  return !b ? 'menos de un céntimo' : !a ? `hasta ${b} ${son}` : a === b ? `${a} ${son}` : `de ${a} a ${b} céntimos`;
}
/** Lo que eso es en un kilo. Es el diésel de traerlo, no lo que sube su precio. */
export const segunda = (v, x, { nombre }) => (cualEs(x) ? `Traer un kilo de ${nombre.toLowerCase()} lleva ${enCentimos(centimos(v, x))} más de diésel.` : '');
/** Por qué juntos son más que la suma, cuando pasan las dos cosas. Si el diésel no subió, a cuánto está y a cuánto estaba. */
export function gris({ pct: p, sola, antes, hoy }, x) {
  if (sola) return `El galón está a ${soles(hoy.valor)}; el ${fechaCorta(antes.fecha)}, a ${soles(antes.valor)}.`;
  return cualEs(x) === 'juntos' ? `El camino largo solo suma ${pct(p.via)}; el diésel caro solo, ${pct(p.diesel)}. Juntos suman ${Math.round(p.extra)} más: son más kilómetros y cada uno cuesta más.` : '';
}
export const km = (v) => `${fmtNumber(v)}\u00a0km`;
/** Lo que entra por cada tubo: su nombre, sus dos cifras y, donde cabe, algo más. */
export const entra = {
  antes: (v) => (v.sola ? ['El diésel de un viaje sin desvío, hoy', `${km(v.km)}, a ${soles(v.hoy.valor)} el galón`, ''] : [`El diésel de un viaje, el ${fechaCorta(v.antes.fecha)}`, `${km(v.km)}, a ${soles(v.antes.valor)} el galón`, '']),
  via: (v, { cortes: l }) => ['Camino largo', `${km(v.kmLarga)} en vez de ${fmtNumber(v.km)}`, l.length > 1 ? `: ${l.length} cortes en su camino` : `: cerrada desde el ${fechaCorta(l[0].desde)}`],
  diesel: (v) => ['Diésel caro', `${soles(v.hoy.valor)} en vez de ${fmtNumber(v.antes.valor, 2)}`, `: el galón, al ${fechaCorta(v.hoy.fecha)}`],
};
/** Lo que oye quien no ve la pantalla. */
export const enVoz = (v, x, f) => `${titular(v, x).join(': ')}. ${segunda(v, x, f)} ${gris(v, x)}`.trim();
/** El letrero de la barra: lo que cuesta el kilo, y cuándo. */
export const delKilo = ({ nombre, kilo }) => `El kilo de ${nombre.toLowerCase()}, ${soles(kilo.valor)} al por mayor el ${fechaCorta(kilo.fecha)}`;
