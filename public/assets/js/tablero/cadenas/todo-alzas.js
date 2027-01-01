// Qué alimentos tienen esta semana más probabilidad de costar más en el puesto que en una semana cualquiera (pronostico-alza.md, K23). Solo se nombra a los que pasan de lo usual por bastante, y siempre con lo usual al lado: sin él, «30 de 100» no dice si es mucho.
import { html } from '../../lib/dom.js';
import { diaLima, sumaDias } from '../tiempo.js';
import { mesDe } from './chacra-dice.js';
import { conArticulo } from './origen-nombres.js';

/** Más arriba de esto la cuenta exagera: en su examen, los que decían 46 subieron 31 veces. Por eso no se da la cifra, sino «unas 40». */
const TOPE = 40;
/** «del 4 al 10 de enero», o «del 28 de diciembre al 3 de enero». */
const dia = (d) => `${Number(d.slice(8))}`, suSemana = (de, a) => `del ${dia(de)}${mesDe(de) === mesDe(a) ? '' : ` de ${mesDe(de)}`} al ${dia(a)} de ${mesDe(a)}`;
const de100 = (v) => Math.round(v * 100);

/** Los que se nombran, del más probable al menos, y de qué semana se habla. ``null``: ninguno trae la cuenta o ya pasó su día, y entonces no se dice nada: no es que no vayan a subir, es que no se sabe. */
export function losQueDestacan({ pronosticos = [] }, son, ahora) {
  const hoy = diaLima(ahora), con = son.map((a) => ({ id: a.id, nombre: a.nombre, p: pronosticos.find((p) => p.nodo === `consumo-${a.id}` && p.publicable && p.alza && hoy <= p.alza.vale) })).filter((x) => x.p);
  if (!con.length) return null;
  const { corte, alza, semanas: [{ fecha }] } = con[0].p;
  return { mas: alza.corte, semana: suSemana(sumaDias(corte, 1), fecha), l: con.filter(({ p }) => p.alza.destaca).map(({ id, nombre, p }) => ({ id, nombre, dice: de100(p.semanas[0].pasa[p.alza.corte]), usual: de100(p.alza.usual) })).sort((a, b) => b.dice - a.dice) };
}

const cuanto = ({ dice }) => (dice > TOPE ? `unas ${TOPE} de cada 100` : `${dice} de 100`);
const mayuscula = (t) => t[0].toUpperCase() + t.slice(1);
/** Cien posibilidades en una barra: llenas las suyas, y una raya donde llega una semana cualquiera. */
const barra = ({ dice, usual }) => html`<svg class="tod-posibles" aria-hidden="true"><rect class="tod-cien" width="100%" height="100%"/><rect class="tod-suyas" width="${Math.min(dice, TOPE)}%" height="100%"/><line class="tod-cualquiera" x1="${usual}%" x2="${usual}%" y1="-3" y2="100%"/></svg>`;
const fila = (x) => html`<li><b>${mayuscula(conArticulo(x.nombre))}</b>${barra(x)}<span><strong>${cuanto(x)}</strong>; en una semana cualquiera, ${x.usual}</span></li>`;
/** Ninguna fila dice que algo va a subir: dice cuántas posibilidades tiene, y cuántas tendría cualquier semana. */
export function losQueSuben(x) {
  if (!x) return '';
  if (!x.l.length) return html`<p class="tod-suben" data-desde="1">Esta semana ninguno se aparta mucho de lo usual.</p>`; // alguno puede estar de 1 a 9 puntos arriba: «ninguno tiene más» no era cierto
  return html`<div class="tod-suben"><p data-desde="1">Probabilidad de costar en el puesto ${x.mas}\u00a0% más que en la última visita, en la semana ${x.semana}:</p><ul>${x.l.map(fila)}</ul></div>`;
}
