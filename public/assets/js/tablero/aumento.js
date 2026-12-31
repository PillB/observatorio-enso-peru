// Cuánto aumentó el dengue, en porcentaje y con su flecha. Son dos cuentas distintas, y cada una dice contra qué: el total del año, contra el corte anterior de la
// sala; lo que va desde noviembre, su última semana completa contra la anterior. Qué parte es confirmada y qué parte probable no es un aumento: va en su ventana.
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { diaLima, fechaCorta, ms } from './tiempo.js';

const SIGNO = { sube: '▲', baja: '▼', igual: '–' };
const haciaDonde = (d) => (d > 0 ? 'sube' : d < 0 ? 'baja' : 'igual');
/** «2,5 %», «11 %», «menos de 0,1 %»: con decimales solo si es chico, que es cuando se notan. */
function enPct(pct) {
  const n = Math.abs(pct);
  return n > 0 && n < 0.1 ? 'menos de 0,1 %' : `${fmtNumber(n, n < 10 ? 1 : 0)} %`;
}
const CASOS = { sube: 'casos más', baja: 'casos menos' };
const OJO = { sube: 'Es lo que se informó en esos días, no lo que enfermó: muchos son de días anteriores.', baja: 'El total bajó en la fuente, que no dice por qué.', igual: '' };

/** Del total de un corte al del siguiente: {rumbo, pct, corto, dice}, o ``null`` si falta el corte anterior. Lo que cuenta son los casos notificados entre los dos. */
export function entreCortes(ahora, antes) {
  if (!ahora || !antes || !(antes.valor > 0) || !(ms(antes.datosHasta) < ms(ahora.datosHasta))) return null;
  const mas = ahora.valor - antes.valor, rumbo = haciaDonde(mas), pct = 100 * mas / antes.valor;
  const [de, a] = [antes, ahora].map((i) => fechaCorta(diaLima(ms(i.datosHasta))));
  const que = rumbo === 'igual' ? 'el total no cambió' : `${SIGNO[rumbo]} ${enPct(pct)}: ${fmtNumber(Math.abs(mas))} ${CASOS[rumbo]}`;
  return { rumbo, pct, corto: `${rumbo === 'igual' ? 'sin cambio ' : ''}desde el ${de}`, dice: [`Del corte del ${de} al del ${a}, ${que}.`, OJO[rumbo]].filter(Boolean).join(' ') };
}

/** La última semana completa contra la anterior, de lo que ya calculó variacion.js; ``null`` si no se sabe. La que todavía se completa no entra. */
export function deLaSemana(v) {
  if (!v) return null;
  const pct = Math.round(v.semana), rumbo = haciaDonde(pct), dia = fechaCorta(v.hasta);
  return { rumbo, pct, corto: `${rumbo === 'igual' ? 'casi igual ' : ''}en la semana al ${dia}`, dice: `En la semana que terminó el ${dia}, ${rumbo === 'igual' ? 'casi sin cambio' : `${SIGNO[rumbo]} ${enPct(pct)}`} contra la anterior: ${fmtNumber(v.ahora)} casos contra ${fmtNumber(v.antes)}.` };
}

/** En la tarjeta: «▲ 2,5 % desde el 29 dic». Un lector de pantalla oye la frase entera, porque una flecha no se oye. */
export const aumentoEnTarjeta = ({ aumento: x }) => (x ? html` <small class="tb-aumento tb-aumento-${x.rumbo}" title="${x.dice}"><span aria-hidden="true"><b>${SIGNO[x.rumbo]}${x.rumbo === 'igual' ? '' : ` ${enPct(x.pct).replace(' ', '\u00a0')}`}</b> ${x.corto}</span><span class="visually-hidden">${x.dice}</span></small>` : '');
