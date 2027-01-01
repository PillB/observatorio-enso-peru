// Las frases de «Todo el camino». Dicen dónde y cuánto, y nunca por qué.
import { html } from '../../lib/dom.js';
import { fmtNumber } from '../../lib/format.js';
import { soles } from '../publico/alimentos-modelo.js';
import { fechaCorta, MES } from '../tiempo.js';
import { cuandoFue, grados } from './chacra-dice.js';
import { aviso } from './origen-caminos.js';
import { cien, SD } from './origen-dice.js';
import { conArticulo, conMayuscula, elKilo } from './origen-nombres.js';

export const NOMBRE = { chacra: 'En la chacra', camino: 'En el camino', llego: 'Llegó a Lima', mayor: 'Al por mayor', puesto: 'En el puesto' };
/** En un teléfono, bajo el nombre de la estación, de qué son sus cifras. */
export const DE_QUE = { chacra: 'de donde hay calor de más', camino: 'donde la vía está cerrada', llego: 'contra lo usual', mayor: '', puesto: '' };
export const CORTO = { chacra: 'Chacra', camino: 'Camino', llego: 'Llegó', mayor: 'Mayorista', puesto: 'Puesto' };
const veces = (v) => `${fmtNumber(v, 1).replace(/,0$/, '')}\u00a0veces`, entero = (v) => `${Math.round(v)}\u00a0%`;
/** «1 veces lo usual» no dice nada. */
const esUsual = (v) => Math.round(10 * v) === 10;
/** En un teléfono una estación mide 66 píxeles: «4,3×». */
const ancho = (largo, corto) => html`<span class="via-largo">${largo}</span><span class="cha-corto" aria-hidden="true">${corto}</span>`;
const alComprar = ({ v }) => (esUsual(v) ? ancho('lo usual', 'usual') : v < 1 ? ancho(`${Math.round(100 * (1 - v))}\u00a0% menos`, cien(100 * (v - 1))) : ancho(veces(v), `${fmtNumber(v, 1)}×`));
const CIFRA = {
  chacra: (x) => (Math.round(x.v) ? html`<span class="cha-corto" aria-hidden="true">${entero(x.v)}</span>` : ancho('sin calor de más', 'sin calor')), // la cifra va al final de su frase
  camino: (x) => (Math.round(x.v) ? entero(x.v) : ancho('vía abierta', 'abierta')),
  llego: ({ v }) => (Math.round(v) ? ancho(`${Math.abs(Math.round(v))}\u00a0% ${v < 0 ? 'menos' : 'más'}`, cien(v)) : ancho('lo usual', 'usual')), mayor: alComprar, puesto: alComprar,
};
/** La cifra de una estación. ``luego``: la que no tiene dato de esa semana, pero sí de hoy, va vacía. */
export const cifra = (e, x, luego = false) => (x ? CIFRA[e](x) : luego ? '' : SD);
const cuantoMenos = (v) => `${Math.round(100 * (1 - v))}\u00a0% menos que lo usual`;
/** «papa blanca», si no es el mismo nombre del alimento: en «Alimentos» el precio de la papa junta todas, y los dos parecían no coincidir. Sin lo que va tras la coma («en bolsa»). */
const suVariedad = (x, nombre) => { const v = x.variedad.split(',')[0].toLowerCase(); return v === nombre.toLowerCase() ? '' : v; };
function suKilo(x, nombre) {
  if (!x.soles) return '';
  const v = suVariedad(x, nombre);
  return v ? html`${soles(x.soles)}<span class="visually-hidden"> el kilo</span>, ${v}` : `${soles(x.soles)} el kilo`;
}
/** Lo mismo en un teléfono, al lado del nombre del alimento: «S/ 5,38, blanca». */
export function enCorto(x, nombre) {
  const v = suVariedad(x, nombre);
  return `${soles(x.soles)}${v ? `, ${v.replace(`${nombre.toLowerCase()} `, '')}` : ''}`;
}
const mm = (x) => `${fmtNumber(Math.round(x.mm))}\u00a0mm`;
/** Desde qué parte sin dato, en %, se dice: con «8 %» solo, los lectores entendieron «está bien». */
const CUENTA = 20;
/** En qué meses fueron sus noches. */
const deMeses = ({ desde, hasta }) => [...new Set([desde, hasta].map((f) => MES[Number(f.slice(5, 7)) - 1]))].join(' y ');
/** Primero qué pasa y al final de cuánto: con «72 %» grande adelante, 4 de 4 lectores creían al comienzo que eso se había perdido. */
const delCalor = ({ de, nose, v }) => `${de.siembra ? `Calor de más en ${deMeses(de)}` : 'Ahora hace calor de más'} donde se cosecha el ${entero(v)}${Math.round(nose) >= CUENTA ? `; del ${entero(nose)}, sin dato` : ''}`;
/** Unas palabras bajo la cifra: de qué es. «85 % con la vía cerrada» se leía, sin el titular, como que ese 85 % no llegó. */
const BAJO = {
  chacra: (x) => (!Math.round(x.v) ? '' : x.es === 'lluvia' ? `Ya llovió ${mm(x)} donde se cosecha el ${entero(x.v)}` : delCalor(x)),
  camino: (x) => (Math.round(x.v) ? 'sale de donde la vía está cerrada' : ''),
  llego: (x) => (!Math.round(x.v) ? '' : x.luz ? 'que lo usual' : 'dentro de lo ordinario'), // el mismo «9 % menos» se enciende en un alimento y en otro no
  mayor: suKilo, puesto: suKilo,
};
export const bajo = (e, x, nombre) => (x ? BAJO[e](x, nombre) : '');

const contraLoUsual = (v) => (esUsual(v) ? 'lo usual' : v < 1 ? cuantoMenos(v) : `${veces(v)} lo usual`);
const suPrecio = (x) => `${contraLoUsual(x.v)}${x.soles ? `, ${soles(x.soles)} ${elKilo(x.variedad)}`.replace(/,$/, '') : ''}`;
/** Los grados y sus fechas, de la provincia que más manda de las que pasan. La papa se cosecha meses después de las noches que cuentan: las suyas llevan su propia fecha. El calor de los otros es de
 *  ahora, cuando florecen: toca a lo que se cosechará, y no a lo que ya llegó. */
const cuantoCalor = ({ de, ceso }) => `de ahí, la que más manda es ${de.nombre}, ${de.siembra ? `con noches ${cuandoFue(de)} ` : ''}${grados(de.sobre)} sobre lo que le conviene${de.siembra ? '' : ` en las cuatro semanas al ${fechaCorta(ceso)}; cuenta para lo que se coseche después`}`;
/** Hasta cuatro nombres; si son más, tres, y cuántas son las demás. */
const suyas = (l) => (l.length ? `: ${l.length > 4 ? `${l.slice(0, 3).join(', ')} y otras ${l.length - 3}` : l.join(', ')}` : '');
const sinSaber = ({ nose, sinDecir = [] }) => (Math.round(nose) ? `; del ${Math.round(nose)} %, sin dato${suyas(sinDecir)}` : '');
const laChacra = (x) => (!Math.round(x.v) ? 'nada sale de donde hace más calor del que le conviene' : x.es === 'lluvia' ? `el ${Math.round(x.v)} % sale de ${x.lugar}, donde ya llovió ${mm(x)}` : `el ${Math.round(x.v)} % sale de donde ${x.de.siembra ? 'hubo' : 'ahora hace'} más calor del que le conviene; ${cuantoCalor(x)}`);
const ENTERA = {
  chacra: (x) => `${laChacra(x)}${sinSaber(x)}`,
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
export const despues = (x) => `${x?.es === 'calor' && Math.round(x.v) ? `; ${cuantoCalor(x)}` : ''}${x?.luz ? ', fuera de lo ordinario' : ''}`;

// --- El titular -------------------------------------------------------------------------------------------------------------------

/** «4,8 veces», para los tramos de las 26 semanas. */
export const pico = ({ v }) => veces(v);
const DONDE = { mayor: 'al por mayor', puesto: 'en los puestos de Lima' };
const elPrecio = ({ a, e, x }, hoy) => ['', conMayuscula(conArticulo(a.nombre)), ` ${hoy ? 'cuesta' : 'costó'} ${DONDE[e]} `, x.v < 1 ? cuantoMenos(x.v) : veces(x.v), x.v < 1 ? '.' : ' lo usual.'];
/** La de las vías es la misma frase de «De dónde llega». */
const laLlegada = ({ a, e, x }) => (e === 'camino' ? aviso(a.cortes, a.nombre).titulo : `En cuatro semanas llegó a Lima ${Math.abs(Math.round(x.v))}\u00a0% ${x.v < 0 ? 'menos' : 'más'} ${a.nombre.toLowerCase()} que lo usual.`);
export const pregunta = (hoy) => (hoy ? '¿Dónde está el problema hoy, y de qué alimento?' : '¿Dónde estaba el problema, y de qué alimento?');
/** Un pedazo sí y uno no resalta, desde el segundo. Arriba va el precio más caro contra lo usual; si ninguno lo está, lo que no llega; si llega bien, el más barato; y si nada se sale de lo ordinario, eso. */
export function titular({ caro, llegada, barato, sobra, chacra }, hoy) {
  if (caro) return elPrecio(caro, hoy);
  if (llegada) return ['', laLlegada(llegada), ''];
  if (barato) return elPrecio(barato, hoy);
  return chacra.length || sobra ? ['Los cinco precios, ', 'dentro de lo ordinario', '.'] : ['Los cinco, ', 'dentro de lo ordinario', '.'];
}
/** Con los precios en calma, lo que llegó de más también se dice: está encendido en el dibujo. */
export const segunda = ({ caro, llegada, barato, sobra }) => (caro && llegada ? laLlegada(llegada) : !caro && !llegada && !barato && sobra ? laLlegada(sobra) : '');
/** Si hay cómo llegar por otro lado: sin esto, «cerrada» se leía como que no llega nada. */
export const gris = ({ llegada }) => (llegada?.e === 'camino' ? aviso(llegada.a.cortes, llegada.a.nombre).otra : '');
export const enFrase = (n, hoy) => [titular(n, hoy).join(''), segunda(n)].filter(Boolean).join(' ');

// --- De cuándo es cada cifra --------------------------------------------------------------------------------------------------------

/** La última fecha de una estación, entre los cinco. */
const ultima = (l, e, k) => l.map((a) => a.cuadros[k][e]?.hasta).filter(Boolean).sort().at(-1);
export function fecha({ l }, e, k) {
  const hoy = k === l[0].cuadros.length - 1, dia = ultima(l, e, k);
  if (!dia) return ultima(l, e, l[0].cuadros.length - 1) ? 'sin dato' : ''; // de esas semanas no se sabe: con la fecha de hoy encima, el tubo vacío se leía como que no pasó nada
  if (['chacra', 'llego'].includes(e)) return `4 semanas al ${fechaCorta(dia)}`;
  return hoy ? `al ${fechaCorta(dia)}` : `semana al ${fechaCorta(dia)}`;
}
export const cuando = ({ l, fechas }, k) => (fechas[k] ? `Semana al ${fechaCorta(fechas[k])}` : `Al ${fechaCorta(['camino', 'mayor', 'puesto', 'llego'].map((e) => ultima(l, e, k)).filter(Boolean).sort().at(-1))}`);
