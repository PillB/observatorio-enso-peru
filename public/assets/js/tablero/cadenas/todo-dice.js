// Las frases de «Todo el camino». Dicen dónde y cuánto, y nunca por qué.
import { html } from '../../lib/dom.js';
import { fmtNumber } from '../../lib/format.js';
import { soles } from '../publico/alimentos-modelo.js';
import { fechaCorta } from '../tiempo.js';
import { conMas } from './chacra-dice.js';
import { aviso } from './origen-caminos.js';
import { cien, SD } from './origen-dice.js';
import { conArticulo, conMayuscula, elKilo } from './origen-nombres.js';

export const NOMBRE = { chacra: 'En la chacra', camino: 'En el camino', llego: 'Llegó a Lima', mayor: 'Al por mayor', puesto: 'En el puesto' };
export const CORTO = { chacra: 'Chacra', camino: 'Camino', llego: 'Llegó', mayor: 'Mayorista', puesto: 'Puesto' };
const veces = (v) => `${fmtNumber(v, 1).replace(/,0$/, '')}\u00a0veces`, entero = (v) => `${Math.round(v)}\u00a0%`;
/** «1 veces lo usual» no dice nada. */
const esUsual = (v) => Math.round(10 * v) === 10;
/** En un teléfono una estación mide 66 píxeles: «4,3×». */
const ancho = (largo, corto) => html`<span class="via-largo">${largo}</span><span class="cha-corto" aria-hidden="true">${corto}</span>`;
const alComprar = ({ v }) => (esUsual(v) ? ancho('lo usual', 'usual') : v < 1 ? ancho(`${Math.round(100 * (1 - v))}\u00a0% menos`, cien(100 * (v - 1))) : ancho(veces(v), `${fmtNumber(v, 1)}×`));
const CIFRA = {
  chacra: (x) => (!x.v ? ancho('sin calor de más', 'normal') : x.es === 'lluvia' ? `${Math.round(x.v)}\u00a0mm` : `${conMas(x.v)}\u00a0°C`),
  camino: (x) => (Math.round(x.v) ? entero(x.v) : ancho('vía abierta', 'abierta')),
  llego: ({ v }) => (Math.round(v) ? ancho(`${Math.abs(Math.round(v))}\u00a0% ${v < 0 ? 'menos' : 'más'}`, cien(v)) : ancho('lo usual', 'usual')), mayor: alComprar, puesto: alComprar,
};
/** La cifra de una estación. ``luego``: la que no tiene dato de esa semana, pero sí de hoy, va vacía. */
export const cifra = (e, x, luego = false) => (x ? CIFRA[e](x) : luego ? '' : SD);
const cuantoMenos = (v) => `${Math.round(100 * (1 - v))}\u00a0% menos que lo usual`;
const suKilo = (x) => (x.soles ? `${soles(x.soles)} el kilo` : '');
/** Dos palabras bajo el tubo: de qué es la cifra. */
const BAJO = {
  chacra: (x) => (!x.v ? '' : x.es === 'lluvia' ? x.lugar : html`<span class="via-largo">de más en </span>${x.lugar}`),
  camino: (x) => (Math.round(x.v) ? 'con la vía cerrada' : ''),
  llego: (x) => (Math.round(x.v) ? 'que lo usual' : ''),
  mayor: suKilo, puesto: suKilo,
};
export const bajo = (e, x) => (x ? BAJO[e](x) : '');

const contraLoUsual = (v) => (esUsual(v) ? 'lo usual' : v < 1 ? cuantoMenos(v) : `${veces(v)} lo usual`);
const suPrecio = (x) => `${contraLoUsual(x.v)}${x.soles ? `, ${soles(x.soles)} ${elKilo(x.variedad)}`.replace(/,$/, '') : ''}`;
const ENTERA = {
  chacra: (x) => (!x.v ? 'no hace más calor del que le conviene' : x.es === 'lluvia' ? `${Math.round(x.v)} mm de lluvia en ${x.lugar}` : `${conMas(x.v).replace('+', '')} °C más de lo que le conviene en ${x.lugar}`),
  camino: (x) => (Math.round(x.v) ? `el ${Math.round(x.v)} % sale de donde la vía está cerrada` : 'vía abierta'),
  llego: (x) => `${Math.round(x.v) ? `${Math.abs(Math.round(x.v))} % ${x.v < 0 ? 'menos' : 'más'} que lo usual` : 'lo usual'} en cuatro semanas`,
  mayor: suPrecio, puesto: suPrecio,
};
/** Lo mismo que se ve, para quien lo oye y para la tabla. */
export const entera = (e, x) => (x ? `${ENTERA[e](x)}${x.luz ? ', fuera de lo ordinario' : ''}` : 'sin dato');
/** Lo que en la pantalla se sabe por el sitio, para quien la oye: de qué alimento y estación es la cifra, contra qué va y si se sale de lo ordinario. Lo que se ve queda dentro de lo que se oye, tal cual. */
export const antes = (a, e) => `${a.nombre}, ${NOMBRE[e].charAt(0).toLowerCase()}${NOMBRE[e].slice(1)}: `;
const contra = ({ v }) => (esUsual(v) ? ', ' : v < 1 ? ' que lo usual, ' : ' lo usual, ');
export const entreDos = (e, x) => (!x ? 'sin dato' : 'variedad' in x ? contra(x) : ' ');
export const despues = (x) => `${x?.variedad ? elKilo(x.variedad).replace(/^el kilo/, '').replace(/,$/, '') : ''}${x?.luz ? ', fuera de lo ordinario' : ''}`;

// --- El titular -------------------------------------------------------------------------------------------------------------------

/** «4,8 veces», para los tramos de las 26 semanas. */
export const pico = ({ v }) => veces(v);
const DONDE = { mayor: 'al por mayor', puesto: 'en los puestos de Lima' };
const elPrecio = ({ a, e, x }, hoy) => ['', conMayuscula(conArticulo(a.nombre)), ` ${hoy ? 'cuesta' : 'costó'} ${DONDE[e]} `, x.v < 1 ? cuantoMenos(x.v) : veces(x.v), x.v < 1 ? '.' : ' lo usual.'];
/** La de las vías es la misma frase de «De dónde llega». */
const laLlegada = ({ a, e, x }) => (e === 'camino' ? aviso(a.cortes, a.nombre).titulo : `En cuatro semanas llegó a Lima ${Math.abs(Math.round(x.v))}\u00a0% menos ${a.nombre.toLowerCase()} que lo usual.`);
export const pregunta = (hoy) => (hoy ? '¿Dónde está el problema hoy, y de qué alimento?' : '¿Dónde estaba el problema, y de qué alimento?');
/** Un pedazo sí y uno no resalta, desde el segundo. Arriba va el precio más caro contra lo usual; si ninguno lo está, lo que no llega; si llega bien, el más barato; y si nada se sale de lo ordinario, eso. */
export function titular({ caro, llegada, barato, chacra }, hoy) {
  if (caro) return elPrecio(caro, hoy);
  if (llegada) return ['', laLlegada(llegada), ''];
  if (barato) return elPrecio(barato, hoy);
  return chacra.length ? ['Precio y llegada, ', 'dentro de lo ordinario', ' en los cinco.'] : ['Los cinco, ', 'dentro de lo ordinario', '.'];
}
export const segunda = ({ caro, llegada }) => (caro && llegada ? laLlegada(llegada) : '');
/** Si hay cómo llegar por otro lado: sin esto, «cerrada» se leía como que no llega nada. */
export const gris = ({ llegada }) => (llegada?.e === 'camino' ? aviso(llegada.a.cortes, llegada.a.nombre).otra : '');
export const enFrase = (n, hoy) => [titular(n, hoy).join(''), segunda(n)].filter(Boolean).join(' ');

// --- De cuándo es cada cifra --------------------------------------------------------------------------------------------------------

/** La última fecha de una estación, entre los cinco. */
const ultima = (l, e, k) => l.map((a) => a.cuadros[k][e]?.hasta).filter(Boolean).sort().at(-1);
export function fecha({ l }, e, k) {
  const hoy = k === l[0].cuadros.length - 1, dia = ultima(l, e, k) ?? (hoy ? null : ultima(l, e, l[0].cuadros.length - 1));
  if (!dia) return '';
  if (e === 'llego') return `4 semanas al ${fechaCorta(dia)}`;
  return hoy || !l.some((a) => a.cuadros[k][e]) ? `al ${fechaCorta(dia)}` : `semana al ${fechaCorta(dia)}`;
}
export const cuando = ({ l, fechas }, k) => (fechas[k] ? `Semana al ${fechaCorta(fechas[k])}` : `Al ${fechaCorta(['camino', 'mayor', 'puesto', 'llego'].map((e) => ultima(l, e, k)).filter(Boolean).sort().at(-1))}`);
