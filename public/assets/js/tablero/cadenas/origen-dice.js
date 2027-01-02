// Las frases de «¿De dónde dejó de llegar?»: el titular, su segundo renglón, los días sueltos y lo que viene. Cada una sale de la cuenta de
// origen-modelo.js. Ninguna dice por qué llegó menos: la cuenta no lo sabe.
import { fmtNumber, MESES } from '../../lib/format.js';
import { soles, toneladas } from '../publico/alimentos-modelo.js';
import { diaSemana, fechaCorta, sumaDias } from '../tiempo.js';
import { caso, contraSuDia, deUno, falto, feriado, salto, usualDe } from './origen-modelo.js';
import { conArticulo, elKilo, esLima, laZona, quien, quienes } from './origen-nombres.js';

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
const contraste = (hoy, usual, antes) => (usual ? contraEl(hoy, usual, 'lo usual') : antes ? contraEl(hoy, antes, 'lo de un año antes') : '');
const unAnioAntes = (nodo, fecha) => new Map(nodo.serie).get(sumaDias(fecha, -364));
/** El precio de una semana contra lo usual; sin tres años con qué comparar, contra la de un año antes. El índice junta todas las variedades y nadie lo
 *  pagó: sirve para comparar y no se escribe en soles. */
export function comparado(nodo, fecha) {
  const hoy = new Map(nodo.serie).get(fecha);
  return hoy ? contraste(hoy, usualDe(nodo, fecha), unAnioAntes(nodo, fecha)) : '';
}
/** El último día contra lo usual de esa variedad en la época de ese día. Va junto a su precio: con lo de la semana al lado, uno que saltó se leía como uno de
 *  siempre. */
export const delDia = ({ reciente: r }) => (r?.normal ? contraEl(r.valor, r.normal.valor, 'lo usual') : '');

/** Con qué se compara cada cosa. Lo dice el documento: las toneladas van contra un promedio y el precio contra una mediana, y uno no se lee como el otro. */
export function loUsual(nodo, precio) {
  const partes = [nodo.normal?.como && `en toneladas, ${nodo.normal.como}`, precio.normal?.como && `en el precio, ${precio.normal.como}`].filter(Boolean);
  return partes.length ? `«Lo usual» es, ${partes.join('; ')}. La época son dos semanas a cada lado.` : '';
}

const cuanto = ({ cambio }) => `${cien(cambio).slice(1)} ${cambio < 0 ? 'menos' : 'más'}`;
const masOMenos = (c) => (c.cambio === null ? 'no se sabe si más o menos que lo usual' : Math.round(c.cambio) === 0 ? 'lo usual' : `${cuanto(c)} que lo usual`);
const suPrecio = ({ reciente: r }) => `el ${fechaCorta(r.fecha)}, ${soles(r.valor)} ${elKilo(r.variedad)}`.replace(/,$/, '');
/** Lo que oye quien no ve la pantalla al cambiar de semana. ``alFinal``: es la última, y el precio es el del último día. */
export const enFrase = (c, precio, fecha, alFinal) => `a Lima llegaron ${t(c.hay)}, ${masOMenos(c)}. ${alFinal && precio.reciente ? `Precio al por mayor: ${suPrecio(precio)}, ${delDia(precio) || SD}` : `El precio, ${comparado(precio, fecha) || SD}`}.`;

// --- El titular -----------------------------------------------------------------------------------------------------------

const CUANTAS = { 4: 'cuatro' };
const lapso = (n) => (n === 1 ? 'en la semana' : `en ${CUANTAS[n]} semanas`);
const mandaron = (l, cuanto) => `${quienes(l)} ${l.length > 1 || esLima(l[0]) ? 'mandaron' : 'mandó'} ${cuanto}`;
const masDe = (c) => (c.subieron.length ? `${mandaron(c.subieron, `${t(c.demas)} más que de costumbre`)}.` : 'Nadie mandó más que de costumbre.');
/** Quien más bajó y, aparte, los otros que bajaron: con «solo» se leía que era el único. */
function losQueBajaron({ bajaron: [z, ...mas], faltaron }) {
  const resto = Math.round(faltaron - z.falta), otros = resto ? `; ${mas.length > 1 ? `otros ${mas.length} lugares` : laZona(mas[0])}, ${t(resto)} menos` : '';
  return `${sube(laZona(z))} mandó ${t(z.falta)} menos${otros}; `;
}
/** La cuenta que cierra: lo que faltó en total, lo de quien más bajó y lo que pusieron otros. Un solo lugar puede bajar más que lo que faltó: por eso van las
 *  tres en toneladas y ninguna como parte de otra. */
function elHueco(c) {
  const total = caso(c) === 'falta' ? `Faltaron ${t(c.usual - c.hay)}. ` : '', uno = deUno(c) ? losQueBajaron(c) : '';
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
  sobra: (c) => ['Llegó de más', `${t(c.hay)}, y suelen ser ${t(c.usual)}`, `${sube(masDe(c))}${quienBajo(c)}`],
  igual: (c) => [deSiempre(c), `${t(c.hay)}, y suelen ser ${t(c.usual)}`, ''],
  'sin-dato': (c) => ['Faltan días', `el mercado no los reportó todos ${lapso(c.n)}`, ''],
};
/** «Hace 13 semanas que llega menos que lo usual»: desde el doble de las que se miran juntas. Sin esto, lo que viene así desde julio se lee como de ahora; y sin
 *  «llega», al lado del precio, se leía que era el precio. */
const LARGA = 8;
const vanAsi = ({ cambio, seguidas: { n, va, todas } }) => (n >= LARGA && va * cambio > SIEMPRE ? ` Hace ${n} semanas${todas ? ' o más' : ''} que llega ${va > 0 ? 'más' : 'menos'} que lo usual.` : '');
/** Contra qué es raro: «En épocas tranquilas llega hasta 9 % más.» Con «Llegó lo de siempre» no va: diría lo contrario. Y va solo si el cambio, como se escribe, se sale de ahí; si no, el titular ya dice «dentro de lo
 *  ordinario». */
function enCalma({ suele, cambio }) {
  const c = Math.round(cambio);
  if (!suele || cambio === null || (c >= suele[0] && c <= suele[1])) return '';
  const menos = c < suele[0], hasta = Math.round(menos ? -suele[0] : suele[1]), va = menos ? 'menos' : 'más';
  return ` En épocas tranquilas ${hasta > 0 ? `llega hasta ${hasta}\u00a0% ${va}` : `casi nunca llega ${va} que lo usual`}.`;
}
const conFeriado = (c, fecha) => (c.n === 1 && feriado(fecha) ? ` Es la semana de ${feriado(fecha)}: un feriado mueve lo que entra. Mejor mire cuatro.` : '');
/** La respuesta en tres partes: el titular, su cifra y la cuenta. ``fecha``: el domingo en que termina lo que se mira. */
export function respuesta(c, fecha) {
  const cual = caso(c), [grande, cifra, cuenta] = DICE[cual](c);
  return [grande, cifra, `${cuenta}${vanAsi(c)}${cual === 'igual' ? '' : enCalma(c)}${conFeriado(c, fecha)}`.trim()];
}

const EPOCA = ' en esta época';
/** Lo que se pregunta arriba. «Dejó de llegar» solo si en algún lado faltó: en una semana tranquila la pregunta no anuncia una escasez. Y si la noticia es
 *  del precio, no se pregunta por lo que llega. ``c``: la cuenta de la última semana. */
export function pregunta(alimento, c, precio) {
  if (salto(precio)) return `¿Qué pasó con ${conArticulo(alimento)}?`;
  return `¿De dónde ${falto(c) ? 'dejó de llegar' : 'llega'} ${conArticulo(alimento)}?`;
}
/** El precio saltó después de la última semana entera: esa es la noticia, y va primero. Las cuatro semanas antes van solo si cuentan lo mismo: un precio puede
 *  caer en dos días y seguir más caro que hace un mes. */
function saltoArriba({ reciente: r, ...nodo }) {
  const sube4 = r.valor > r.antes.valor, subio = salto({ ...nodo, reciente: r }) > 0;
  return [`El precio ${subio ? 'subió' : 'bajó'} de golpe`, `${soles(r.valor)} el kilo el ${fechaCorta(r.fecha)}${sube4 === subio ? `; cuatro semanas antes, ${soles(r.antes.valor)}` : ''}`];
}
/** El titular de la semana que se mira: lo que llegó o, en la última, el salto del precio si lo hubo. */
export function titular(c, precio, fecha, alFinal) {
  const [grande, cifra, cuenta] = respuesta(c, fecha);
  return alFinal && salto(precio) ? [...saltoArriba(precio), cuenta] : [grande, cifra, cuenta];
}
/** Cuánto cuesta: en la última semana, el último día; en otra, el de esa semana. ``vara``: se comparó con lo usual. */
function cuesta(precio, fecha, alFinal, pasado) {
  const dia = alFinal && delDia(precio), dice = dia || comparado(precio, fecha), vara = Boolean(dia || usualDe(precio, fecha));
  return dice ? { dice: `${alFinal && !pasado ? 'cuesta' : 'costaba'} ${dice}${vara ? EPOCA : ''}`, vara } : {};
}
/** Cuánto llega, si faltó en algún lado. ``vara``: el precio va detrás contra lo mismo, y «que lo usual» se dice una vez. */
function cuantoLlega(c, vara, ahora) {
  const llega = ahora ? 'Llega' : 'Llegó', igual = !Math.round(c.cambio), dentro = c.suele && caso(c) === 'otro-origen' && !igual ? ', dentro de lo ordinario,' : '';
  return `${llega} ${vara && !igual ? cuanto(c) : `${masOMenos(c)}${vara ? '' : EPOCA}`}${dentro}`;
}
/** Con el precio en el titular, lo que llegó va detrás y con su fecha: es de antes del salto. */
const loDeAntes = (c, fecha) => (c.cambio === null ? '' : ` En ${c.n === 1 ? 'la semana' : `las ${CUANTAS[c.n]} semanas`} al ${fechaCorta(fecha)} llegó ${masOMenos(c)}.`);
/** El segundo renglón: cuánto llega y cuánto cuesta, uno al lado del otro. Juntos no dicen que uno traiga al otro. ``pasado``: los datos son viejos. */
export function segunda(c, precio, fecha, alFinal, pasado = false) {
  const p = cuesta(precio, fecha, alFinal, pasado);
  if (alFinal && salto(precio)) return `${p.dice ? `El ${fechaCorta(precio.reciente.fecha)} ${p.dice.replace(/^cuesta/, 'costaba')}.` : ''}${loDeAntes(c, fecha)}`.trim();
  const junto = [falto(c) ? cuantoLlega(c, p.vara, alFinal && !pasado) : '', p.dice].filter(Boolean).join(' y ');
  return junto && `${sube(junto)}.`;
}

// --- Después de la última semana ------------------------------------------------------------------------------------------

export const CONTRA_SU_DIA = { menos: 'menos', mas: 'más', igual: 'como siempre', 'sin-dato': 'sin con qué comparar' };
export const unDia = (d) => `${diaSemana(d.fecha)}, ${t(d.valor)}, ${CONTRA_SU_DIA[contraSuDia(d)]}`;
/** «Contra ese mismo día en las cinco semanas anteriores: lun 28, 544 t, menos; …»: todos los días, también el que no encaja con los otros. */
export const enDias = (l) => `Contra ese mismo día en las cinco semanas anteriores: ${l.map(unDia).join('; ')}.`;

// --- Lo que viene ---------------------------------------------------------------------------------------------------------

/** «entre 41 % menos y 25 % más»: los dos extremos de la franja contra el último precio que se sabe. */
function extremos([abajo, arriba], contra) {
  const [a, b] = [abajo, arriba].map((v) => Math.round(100 * (v / contra - 1))), va = (v) => `${Math.abs(v)}\u00a0%`;
  if (a < 0 && b > 0) return `entre ${va(a)} menos y ${va(b)} más`;
  return b > 0 ? `entre ${va(a)} y ${va(b)} más` : `entre ${va(b)} y ${va(a)} menos`;
}
/** De un alimento con una sola variedad el rango es de un precio que alguien paga, y va en soles; de los otros, en por ciento contra el último precio. */
function hastaDonde(p, puntas, r) {
  if (r && r.indice === r.valor) return `entre ${puntas.map(soles).join(' y ')} el kilo`;
  const [contra, dia] = r?.fecha > p.corte ? [r.indice, r.fecha] : [p.semanas[0].base, p.corte];
  return `${extremos(puntas, contra)} que el ${fechaCorta(dia)}`;
}
/** Lo que cuesta de costumbre en el mes de la última semana que viene: su nombre y el promedio de sus semanas. */
export function usualDelMes(r) {
  const l = r?.usualesQueVienen ?? [], mes = l.at(-1)?.[0].slice(0, 7), v = l.filter(([f, q]) => f.startsWith(mes) && q !== null).map(([, q]) => q);
  return v.length ? { mes: MESES[Number(mes.slice(5)) - 1], valor: v.reduce((a, b) => a + b, 0) / v.length } : null;
}
/** «en enero, cerca de S/ 1,56 el kilo»: el promedio de las semanas de ese mes, de la variedad del precio grande. Va con el gris, que es de otros años: junto a «Lo
 *  que viene» se leería que el precio vuelve ahí. */
export function loUsualQueViene({ reciente: r }) {
  const u = usualDelMes(r);
  return u ? `: en ${u.mes}, cerca de ${soles(u.valor)} ${r.indice === r.valor ? 'el kilo' : elKilo(r.variedad)}`.replace(/,$/, '') : '';
}
const MAS_ANCHA = ' La franja va más ancha: en estas semanas el precio se mueve más que de costumbre.';
/** Lo que viene: entre qué y qué. Sin «cae entre», que se leía como que el precio baja. Cuántas veces queda ahí va en «La tabla y cómo se cuenta», con ``rango``: a
 *  6 de 6 lectores «8 de cada 10 veces» los frenó en seco («¿veces de qué?»). Cuánto acertó y por qué no
 *  hay pronóstico van en lecturas.md. */
/** ``veces``: de cada 10, las que el precio queda en el rango; en el puesto son 7 u 8. */
export const rango = (veces = '8') => `«Lo más probable» es un rango: el precio queda ahí ${veces} de cada 10 veces.`;
export function loQueViene(p, r) {
  const fin = p.semanas.at(-1);
  return `Lo más probable el ${fechaCorta(fin.fecha)}: ${hastaDonde(p, [fin.p10, fin.p90], r)}.${p.viejo ? ` Sale de los precios hasta el ${fechaCorta(p.corte)}.` : ''}${p.rangoAncho ? MAS_ANCHA : ''}`;
}
