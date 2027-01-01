// Las frases de «En el camino». Hablan del diésel de un viaje, nunca del precio del alimento: el kilo lleva unos céntimos más cuando el viaje gasta más del doble.
// ``x`` dice qué está pasando: ``{ via, diesel }``, en 0 o en 1.
import { fmtNumber } from '../../lib/format.js';
import { precio, soles } from '../publico/alimentos-modelo.js';
import { fechaCorta } from '../tiempo.js';
import { elPorciento, laVia, losQue } from './origen-caminos.js';
import { conArticulo, conMayuscula, deSu } from './origen-nombres.js';
import { alReabrir, centimos, cualEs, total } from './viaje-modelo.js';

const LARGOS = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'setiembre', 'octubre', 'noviembre', 'diciembre'], enMes = (f) => LARGOS[Number(f.slice(5, 7)) - 1];
const pct = (v) => `${Math.round(v)}\u00a0%`;
/** «con la Panamericana Sur cerrada»; si son varias, «con vías cerradas», que las nombra la otra pantalla. */
const cerradas = ({ cortes }) => (new Set(cortes.map((c) => c.via)).size > 1 ? 'con vías cerradas' : `con ${laVia(cortes[0].via)} cerrada`);
/** Con la llave del camino cerrada, la vía ya no está en la pregunta: la respuesta es por el camino de siempre. */
export const pregunta = (o, x = { via: 1 }) => `¿Cuánto más gasta en diésel un camión de ${o.nombre} a Lima${x.via ? `, ${cerradas(o)}` : ''}?`;
/** «Más del doble» se entiende de una; cerca del doble o por debajo, va en %. */
const veces = (mas) => (mas >= 105 ? 'Más del doble' : `${pct(mas)} más`);
const COMO = {
  juntos: (v, mas) => (mas >= 105 ? `${pct(mas)} más que el ${fechaCorta(v.antes.fecha)}, antes de que subiera` : `que el ${fechaCorta(v.antes.fecha)}, por el camino largo y al precio de hoy`),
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
export function segunda(v, x, { nombre }, o) {
  const cual = cualEs(x), abierta = cual === 'juntos' ? `; con la vía abierta, ${enCentimos(alReabrir(v))} menos` : '';
  return cual ? `Traer de ${o.nombre} un kilo de ${nombre.toLowerCase()} lleva ${enCentimos(centimos(v, x))} más de diésel${abierta}.` : '';
}
/** Cuánto de lo que llega a Lima viene de ahí: sin eso, «la papa» se leía como toda la papa. */
export const deAhi = (o, { nombre }) => (Number.isFinite(o.ahora) ? `De ahí llegó ${elPorciento(o.ahora)} ${deSu(nombre)} en cuatro semanas.` : `De ahí suele llegar ${elPorciento(o.parte)} ${deSu(nombre)} en esta época.`);
/** Cómo va el galón: si baja, hasta dónde llegó; y si no subió, a cuánto está y a cuánto estaba. */
function delGalon({ sola, antes, hoy }, cima) {
  if (sola) return `El galón está a ${soles(hoy.valor)}; el ${fechaCorta(antes.fecha)}, a ${soles(antes.valor)}.`;
  return cima ? `El galón viene bajando: ${soles(cima.valor)} en ${enMes(cima.fecha)}, ${soles(hoy.valor)} el ${fechaCorta(hoy.fecha)}.` : '';
}
/** Cuánto viene de ahí y cómo va el galón. Que juntos son más que la suma lo dice el dibujo. */
export function gris(v, x, f, o, cima) {
  return [deAhi(o, f), x.diesel || v.sola ? delGalon(v, cima) : ''].filter(Boolean).join(' ');
}
export const km = (v) => `${fmtNumber(v)}\u00a0km`;
/** Lo que entra por cada tubo: su nombre, sus dos cifras y, donde cabe, algo más. */
export const entra = {
  antes: (v) => (v.sola ? ['El diésel de un viaje sin desvío, hoy', `${km(v.km)}, a ${soles(v.hoy.valor)} el galón`, ''] : [`El diésel de un viaje, el ${fechaCorta(v.antes.fecha)}`, `${km(v.km)}, a ${soles(v.antes.valor)} el galón`, '']),
  via: (v, { cortes: l, desvioRestringido: aMedias }) => ['Camino largo', `${km(v.kmLarga)} en vez de ${fmtNumber(v.km)}`, `${l.length > 1 ? `: ${l.length} cortes en su camino` : `, desde el ${fechaCorta(l[0].desde)}`}${aMedias ? `; ${aMedias} ${aMedias === 1 ? 'tramo' : 'tramos'} de paso restringido` : ''}`],
  diesel: (v) => ['Diésel caro', `${soles(v.hoy.valor)} el galón`, `; antes, ${precio(v.antes.valor)} (${fechaCorta(v.hoy.fecha)} y ${fechaCorta(v.antes.fecha)})`],
};
/** Lo que oye quien no ve la pantalla. */
export const enVoz = (v, x, f, o, cima) => `${titular(v, x).join(': ')}. ${segunda(v, x, f, o)} ${gris(v, x, f, o, cima)}`.trim();
/** El letrero de la barra: lo que cuesta el kilo, y cuándo. */
export const delKilo = ({ nombre, kilo }) => `El kilo de ${nombre.toLowerCase()}, ${soles(kilo.valor)} al por mayor el ${fechaCorta(kilo.fecha)}`;

// --- Un alimento sin vuelta que dar ----------------------------------------------------------------------------------------

/** «El 77 % restante no cruza ese tramo.» Sin eso se leía que no llega nada. Es «el restante» solo si entre los dos hacen cien: de una parte puede no saberse de dónde viene. */
function losDemas({ libre, cortes }) {
  const va = Math.round(libre), quien = Math.round(cortes.parte) + va === 100 ? `El ${pct(va)} restante` : `Otro ${pct(va)}`;
  return va >= 1 ? `${quien} no cruza ese tramo.` : '';
}
/** Con su vía cortada y sin otra por donde ir, o sin ninguna vía cortada: no hay viaje más caro que contar, y se dice cuál de las dos es. */
export function sinVuelta(f) {
  const { nombre, fecha, cortes } = f;
  if (!cortes) return { pregunta: `¿Algún camión que trae ${conArticulo(nombre)} tiene que dar la vuelta?`, grande: 'Ninguno', cifra: `sus vías no tienen cortes en el reporte del ${fechaCorta(fecha)}`, demas: '' };
  const vias = new Set(cortes.cierres.map((c) => c.via)), una = vias.size === 1, otra = cortes.origenes.every((o) => o.desvio === 'no-hay') ? 'no hay otra ruta conocida' : 'la otra ruta también tiene cortes';
  return { pregunta: `¿Por dónde pueden dar la vuelta los camiones que traen ${conArticulo(nombre)}?`, grande: `${conMayuscula(conArticulo(nombre))} de ${losQue(cortes.nombres)}, por ninguna parte`, cifra: `${una ? `${laVia([...vias][0])} está cerrada` : 'hay vías cerradas en su camino'} y ${otra}`, demas: losDemas(f) };
}
