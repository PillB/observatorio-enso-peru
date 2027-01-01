// Las frases de «¿De dónde dejó de llegar?»: el titular, su segundo renglón, los días sueltos y lo que viene. Cada una sale de la cuenta de
// origen-modelo.js. Ninguna dice por qué llegó menos: la cuenta no lo sabe.
import { fmtNumber } from '../../lib/format.js';
import { soles, toneladas } from '../publico/alimentos-modelo.js';
import { diaSemana, fechaCorta, sumaDias } from '../tiempo.js';
import { CRISIS } from './documento.js';
import { caso, contraSuDia, deUno, falto, feriado, salto, usualDe } from './origen-modelo.js';
import { elKilo, esLima, laZona, quien, quienes } from './origen-nombres.js';

export const SD = 's/d';
export const t = (v) => (v === null ? SD : toneladas(v));
export const cien = (v) => (v === null ? SD : `${v > 0 ? '+' : v < 0 ? '−' : ''}${fmtNumber(Math.abs(Math.round(v)))}\u00a0%`);
const sube = (s) => s.charAt(0).toUpperCase() + s.slice(1);

// --- Más o menos que lo usual ---------------------------------------------------------------------------------------------

/** «unas 4 veces lo usual», «12 % más que lo usual» o «igual que lo usual». Las veces van enteras: el decimal promete más de lo que da la vara. */
function contraEl(hoy, antes, que) {
  const v = hoy / antes;
  if (v >= 2) return `unas ${Math.round(v)} veces ${que}`;
  return Math.abs(v - 1) < 0.01 ? `igual que ${que}` : `${cien(100 * (v - 1)).slice(1)} ${v > 1 ? 'más' : 'menos'} que ${que}`;
}
/** El precio de una semana contra lo usual; sin tres años con qué comparar, contra la de un año antes. El índice junta todas las variedades y nadie lo
 *  pagó: sirve para comparar y no se escribe en soles. */
export function comparado(nodo, fecha) {
  const en = new Map(nodo.serie), hoy = en.get(fecha), usual = usualDe(nodo, fecha), antes = en.get(sumaDias(fecha, -364));
  if (!hoy || !(usual || antes)) return '';
  return usual ? contraEl(hoy, usual, 'lo usual') : contraEl(hoy, antes, 'lo de un año antes');
}

/** Con qué se compara cada cosa. Lo dice el documento: las toneladas van contra un promedio y el precio contra una mediana, y uno no se lee como el otro. */
export function loUsual(nodo, precio) {
  const partes = [nodo.normal?.como && `en toneladas, ${nodo.normal.como}`, precio.normal?.como && `en el precio, ${precio.normal.como}, en soles de cada año`].filter(Boolean);
  return partes.length ? `«Lo usual» es, ${partes.join('; ')}. La época son dos semanas a cada lado.` : '';
}

const cuanto = ({ cambio }) => `${cien(cambio).slice(1)} ${cambio < 0 ? 'menos' : 'más'}`;
const masOMenos = (c) => (c.cambio === null ? 'no se sabe si más o menos que lo usual' : Math.round(c.cambio) === 0 ? 'lo usual' : `${cuanto(c)} que lo usual`);
/** Lo que oye quien no ve la pantalla al cambiar de semana. */
export const enFrase = (c, precio, fecha) => `a Lima llegaron ${t(c.hay)}, ${masOMenos(c)}. El precio, ${comparado(precio, fecha) || SD}.`;

/** «lo ordinario, de +1 a +14 %», 8 de cada 10 veces: sin esto no se sabe si un 5 % es noticia. Donde no hay semanas para saberlo, no se dice. */
export const loOrdinario = ({ suele, cambio }) => (suele && cambio !== null ? `lo ordinario, de ${cien(suele[0]).replace('\u00a0%', '')} a ${cien(suele[1])}` : '');

// --- El titular -----------------------------------------------------------------------------------------------------------

const lapso = (n) => (n === 1 ? 'en la semana' : `en ${['', '', 'dos', 'tres', 'cuatro'][n]} semanas`);
const mandaron = (l, cuanto) => `${quienes(l)} ${l.length > 1 || esLima(l[0]) ? 'mandaron' : 'mandó'} ${cuanto}`;
const masDe = (c) => (c.subieron.length ? `${mandaron(c.subieron, `${t(c.demas)} más que de costumbre`)}.` : 'Nadie mandó más que de costumbre.');
/** La cuenta que cierra: lo que faltó en total, lo de quien más bajó y lo que pusieron otros. Un solo lugar puede bajar más que lo que faltó: por eso van las
 *  tres en toneladas y ninguna como parte de otra. */
function elHueco(c) {
  const total = caso(c) === 'falta' ? `Faltaron ${t(c.usual - c.hay)}. ` : '', uno = deUno(c) ? `Solo ${laZona(c.bajaron[0])} mandó ${t(c.bajaron[0].falta)} menos; ` : '';
  const otros = c.subieron.length ? `${quienes(c.subieron)} ${c.subieron.length > 1 ? 'pusieron' : 'puso'} ${t(c.demas)} de más.` : 'nadie mandó de más.';
  return `${total}${uno}${uno ? otros : sube(otros)}`;
}
const contraLoSuyo = (z, q) => `${q.mandan} ${t(z.hay)} y ${q.suelen} mandar ${t(z.usual)}`;
function quienFalto(c) {
  const [z] = c.bajaron, q = quien(z);
  return deUno(c) ? [`De ${q.es}`, contraLoSuyo(z, q), elHueco(c)] : ['De varios lugares', mandaron(c.bajaron, `${t(c.faltaron)} menos que de costumbre`), elHueco(c)];
}
/** Llegó lo de siempre y cambió quién lo manda: eso va primero. Abrir con quien faltó lo contaba como una escasez. */
function cambioDeOrigen(c) {
  const [z] = c.bajaron;
  return [`${deSiempre(c)}, de otros lugares`, deUno(c) ? `${laZona(z)} mandó ${t(z.hay)} y suele mandar ${t(z.usual)}` : mandaron(c.bajaron, `${t(c.faltaron)} menos que de costumbre`), elHueco(c)];
}
/** Hasta aquí, en %, es lo de siempre. Más lejos puede ser ordinario, y entonces se dice así: 12 % más no es «lo de siempre». */
const SIEMPRE = 5;
const deSiempre = ({ suele, cambio }) => (!suele ? 'Llegó casi lo usual' : Math.abs(Math.round(cambio)) <= SIEMPRE ? 'Llegó lo de siempre' : 'Llegó lo ordinario');
const quienBajo = ({ bajaron: [z] }) => (z ? ` Quien más bajó: ${laZona(z)}, ${t(z.falta)} menos.` : '');
const DICE = {
  falta: quienFalto,
  'otro-origen': cambioDeOrigen,
  sobra: (c) => ['Llegó de más', `${t(c.hay)}, y suelen ser ${t(c.usual)}`, `${masDe(c)}${quienBajo(c)}`],
  igual: (c) => [deSiempre(c), `${t(c.hay)}, y suelen ser ${t(c.usual)}`, ''],
  'sin-dato': (c) => ['Sin datos', `el mercado no reportó todos los días ${lapso(c.n)}`, ''],
};
const conFeriado = (c, fecha) => (c.n === 1 && feriado(fecha) ? ` Es la semana de ${feriado(fecha)}: un feriado mueve lo que entra. Mejor mire cuatro.` : '');
/** La respuesta en tres partes: el titular, su cifra y la cuenta. ``fecha``: el domingo en que termina lo que se mira. */
export function respuesta(c, fecha) {
  const [grande, cifra, cuenta] = DICE[caso(c)](c);
  return [grande, cifra, `${cuenta}${conFeriado(c, fecha)}`.trim()];
}

const EPOCA = ' en esta época';
/** Cuánto cuesta. Si saltó después de la última semana, manda el último día: lo de la semana ya es viejo. ``vara``: se comparó con lo usual. */
function cuesta(precio, fecha, ultima) {
  const r = precio.reciente, dice = comparado(precio, fecha), vara = Boolean(usualDe(precio, fecha));
  if (ultima && salto(precio)) return { dice: `el ${fechaCorta(r.fecha)} el kilo costaba ${contraEl(r.valor, r.antes.valor, 'lo de cuatro semanas antes')}` };
  return dice ? { dice: `${ultima ? 'cuesta' : 'costaba'} ${dice}${vara ? EPOCA : ''}`, vara } : {};
}
/** Cuánto llega, si faltó en algún lado. ``vara``: el precio va detrás contra lo mismo, y «que lo usual» se dice una vez. */
function cuantoLlega(c, vara, ultima) {
  const llega = ultima ? 'Llega' : 'Llegó', igual = !Math.round(c.cambio), dentro = c.suele && caso(c) === 'otro-origen' && !igual ? ', dentro de lo ordinario,' : '';
  return `${llega} ${vara && !igual ? cuanto(c) : `${masOMenos(c)}${vara ? '' : EPOCA}`}${dentro}`;
}
/** El segundo renglón: cuánto llega y cuánto cuesta, uno al lado del otro. Juntos no dicen que uno traiga al otro. */
export function segunda(c, precio, fecha, ultima) {
  const p = cuesta(precio, fecha, ultima), junto = [falto(c) ? cuantoLlega(c, p.vara, ultima) : '', p.dice].filter(Boolean).join(' y ');
  return junto && `${sube(junto)}.`;
}

// --- Después de la última semana ------------------------------------------------------------------------------------------

export const CONTRA_SU_DIA = { menos: 'menos', mas: 'más', igual: 'como siempre', 'sin-dato': 'sin con qué comparar' };
export const unDia = (d) => `${diaSemana(d.fecha)}, ${t(d.valor)}, ${CONTRA_SU_DIA[contraSuDia(d)]}`;
/** «Contra ese mismo día en las cinco semanas anteriores: lun 28, 544 t, menos; …»: todos los días, también el que no encaja con los otros. */
export const enDias = (l) => `Contra ese mismo día en las cinco semanas anteriores: ${l.map(unDia).join('; ')}.`;
export const saltoEnSoles = ({ reciente: r }) => `El ${fechaCorta(r.fecha)} ${elKilo(r.variedad)} estaba en ${soles(r.valor)}; cuatro semanas antes, en ${soles(r.antes.valor)}.`;

// --- Lo que viene ---------------------------------------------------------------------------------------------------------

/** Cómo le va ahora, que no es cómo le fue antes. Con pocos casos se cuentan: «2 de 7» no presume lo que «29 %» sí. */
function ahora({ ahora: a }, alimento) {
  if (!a) return ['', ''];
  const bien = Math.round((a.cobertura80 * a.casos) / 100), desde = ` Desde el ${fechaCorta(a.desde)},`;
  return a.cobertura80 < CRISIS ? ['', `${desde} con ${alimento}, solo ${bien} de ${a.casos}.`] : [`${desde} ${bien} de ${a.casos}.`, ''];
}
/** Lo que viene, en tres partes: cómo se lee la franja y cuánto acierta, si ahora le va mal y qué pasó después. Por qué no hay pronóstico va en lecturas.md. */
export function loQueViene(p, alimento) {
  if (!p) return ['Sin pronóstico.', '', ''];
  const { paso, acierto } = p, [bien, mal] = ahora(acierto, alimento), centro = p.clase === 'simple' ? 'El centro es el último precio' : 'El centro es lo más probable';
  return [`${centro}; en la franja${(p.rangos ?? []).includes(50) ? ' ancha' : ''} cayeron ${Math.round(acierto.cobertura80)} de cada 100 precios.${bien}`, mal, paso ? ` El del ${fechaCorta(paso.fecha)} ${paso.dentro ? 'quedó dentro' : 'se salió'}.` : ''];
}
