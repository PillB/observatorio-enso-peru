// «En el camino», dibujado: el viaje de antes sigue derecho, y dos tubos más le entran de abajo, el camino largo y el diésel caro. Donde esos dos se tocan se abre una
// cuña que ninguno trae solo. Cada uno tiene su llave. Las alturas son % del viaje de antes, en una sola escala. Todo sale de un alto en píxeles: no mide la página.
import { html } from '../../lib/dom.js';
import { soles } from '../publico/alimentos-modelo.js';
import { fechaCorta } from '../tiempo.js';
import { cien } from './origen-dice.js';
import { enCentimos, entra, km } from './viaje-dice.js';
import { suma, total } from './viaje-modelo.js';

const n1 = (v) => (Math.round(v * 10) / 10).toString();

// --- La geometría ---------------------------------------------------------------------------------------------------------------

/** En % del ancho: la llave, dónde deja el tubo de ir derecho, dónde se tocan, dónde terminó de abrirse la cuña, dónde empieza lo que dice cada parte y dónde acaba el
 *  tronco. En un teléfono los tubos van derechos más rato, porque sus letreros ocupan más del ancho, y no queda sitio para la suma: la dice el titular. */
const ANCHA = { llave: 12, sale: 30, toca: 52, abre: 64, dice: 66, fin: 89 }, ANGOSTA = { llave: 14, sale: 52, toca: 67, abre: 80, dice: 83, fin: 100 };
/** Los tubos que entran: con el diésel sin subir, uno solo. */
export const causas = (v) => (v.sola ? ['via'] : ['via', 'diesel']);
/** Cuántos píxeles mide cada 1 %, para que todo quepa en ``alto``. */
export const escala = (v, { alto, aire }) => Math.max(0.5, (alto - (1 + causas(v).length) * aire) / (100 + causas(v).reduce((s, que) => s + v.pct[que], 0)));
/** Una orilla que pasa por esos puntos y en cada uno va derecha. */
export const orilla = ([[x0, y0], ...l]) => l.reduce(([d, x, y], [a, b]) => [`${d}C${n1((x + a) / 2)} ${n1(y)} ${n1((x + a) / 2)} ${n1(b)} ${n1(a)} ${n1(b)}`, a, b], [`${n1(x0)} ${n1(y0)}`, x0, y0])[0];
export const banda = (arriba, abajo) => `M${orilla(arriba)}L${orilla([...abajo].reverse())}Z`;
/** Dónde va cada tubo a la entrada: uno bajo otro, cada uno con sus dos renglones encima. */
function entradas(v, { k, aire }) {
  const en = { antes: aire }, grueso = { antes: 100 * k };
  let y = aire + grueso.antes;
  for (const que of causas(v)) { en[que] = y + aire; grueso[que] = v.pct[que] * k; y = en[que] + grueso[que]; }
  return { en, grueso, todo: y };
}
/** ``k``: píxeles por cada 1 %. ``aire``: lo que va sobre cada tubo para su letrero. Devuelve cada tubo con su sitio a la entrada y a la salida. El tronco va centrado
 *  como si todo estuviera abierto: al mover una llave, lo de antes no salta. */
export function traza(v, x, { k, aire, ancha = true }) {
  const { llave, sale, toca, abre, fin: hasta } = ancha ? ANCHA : ANGOSTA, s = suma(v, x), { en, grueso, todo } = entradas(v, { k, aire });
  const fin = (todo - (100 + v.pct.juntos) * k) / 2, a = fin + grueso.antes, b = a + s.via * k, c = b + s.extra * k, d = c + s.diesel * k; // dónde termina cada parte a la salida
  const desde = (que) => { const medio = en[que] + grueso[que] / 2; return [medio - (s[que] * k) / 2, medio + (s[que] * k) / 2]; };
  const entraDe = (que, arriba, abajo) => { if (!s[que]) return ''; const [p, q] = desde(que); return banda([[llave, p], [sale, p], ...arriba], [[llave, q], [sale, q], ...abajo]); };
  const bajo = en.antes + grueso.antes;
  return {
    alto: todo + 4, en, grueso, sale: { antes: [fin, a], via: [a, b], extra: [b, c], diesel: [c, d] },
    trazos: {
      antes: banda([[0, en.antes], [sale, en.antes], [toca, fin], [hasta, fin]], [[0, bajo], [sale, bajo], [toca, a], [hasta, a]]),
      via: entraDe('via', [[toca, a], [hasta, a]], [[toca, b], [hasta, b]]),
      diesel: entraDe('diesel', [[toca, b], [abre, c], [hasta, c]], [[toca, b + s.diesel * k], [abre, d], [hasta, d]]),
      extra: s.extra ? banda([[toca, b], [hasta, b]], [[toca, b], [abre, c], [hasta, c]]) : '',
    },
  };
}

// --- El dibujo -------------------------------------------------------------------------------------------------------------------

/** La llave de un tubo, como el interruptor de un teléfono: a la derecha, abierta. Un círculo con una barra se leía «prohibido el paso». Tocarla hace lo mismo que su botón. */
const llave = (que, abierta, x, y) => html`<svg class="via-llave" x="${x}%" y="${n1(y)}" overflow="visible" data-llave="${que}"><circle r="22" class="via-toque"/><rect x="-19" y="-11" width="38" height="22" rx="11" class="${abierta >= 0.5 ? 'via-si' : 'via-no'}"/><circle r="8" cx="${n1(-8 + 16 * abierta)}"/></svg>`;
const letrero = ([grande, chico, largo], y, aire) => html`<text class="via-letrero" x="0" y="${n1(y - aire * 0.55)}">${grande}</text><text class="via-dato" x="0" y="${n1(y - aire * 0.14)}">${chico}<tspan class="via-largo">${largo}</tspan></text>`;
/** Lo más bajo donde cabe un renglón. */
const CABE = 15;
const NOMBRE = { antes: 'sin desvío y con el diésel de antes', via: 'camino largo', extra: 'los km de más, al precio nuevo', diesel: 'diésel caro' };
/** Lo que es cada parte del tronco, con su cifra, que crece con ella. */
const parte = (v, { sale }, s, x) => (que) => { const [a, b] = sale[que]; return b - a < CABE ? '' : html`<text class="via-parte via-t-${que}" x="${x}%" y="${n1((a + b) / 2)}" dy="0.35em">${que === 'antes' ? '' : html`<tspan class="via-cifra">${cien(s[que])}</tspan>`}<tspan class="via-largo"> ${que === 'antes' && v.sola ? 'sin desvío' : NOMBRE[que]}</tspan></text>`; };
/** Lo que suman las partes, a la salida del tronco: crece con ellas. */
function laSuma(v, x, { sale }) {
  const y0 = sale.via[0] + 1, y1 = sale.diesel[1] - 1;
  return y1 - y0 > CABE ? html`<g class="via-suma via-largo"><svg x="${ANCHA.fin}%" overflow="visible"><path d="M6 ${n1(y0)}H13V${n1(y1)}H6"/><text x="20" y="${n1((y0 + y1) / 2)}" dy="0.35em">${cien(total(v, x))}</text></svg></g>` : '';
}
const enVoz = (v, x) => `El diésel de un viaje: ${cien(total(v, x))} contra uno ${v.sola ? 'sin desvío' : `del ${fechaCorta(v.antes.fecha)}`}. ${Object.entries(suma(v, x)).filter(([, n]) => Math.round(n)).map(([que, n]) => `${NOMBRE[que]}, ${cien(n)}`).join('; ')}`;
/** ``x``: cuánto va abierta cada llave. */
export function maquina(v, o, x, { k, aire, ancha }) {
  const van = ancha ? ANCHA : ANGOSTA, t = traza(v, x, { k, aire, ancha }), { en, grueso, trazos } = t, son = causas(v), dice = parte(v, t, suma(v, x), van.dice);
  const vidrio = (que) => html`<rect class="via-vidrio" x="0" y="${n1(en[que])}" width="${van.sale}" height="${n1(grueso[que])}"/><rect class="via-${que}" x="0" y="${n1(en[que])}" width="${van.llave}" height="${n1(grueso[que])}"/>`;
  return html`<svg class="via-maquina" height="${n1(t.alto)}" role="img" aria-label="${enVoz(v, x)}"><svg viewBox="0 0 100 ${n1(t.alto)}" width="100%" height="100%" preserveAspectRatio="none">${son.map(vidrio)}<path class="via-antes" d="${trazos.antes}"/>${[...son, 'extra'].map((que) => (trazos[que] ? html`<path class="via-${que}" d="${trazos[que]}"/>` : ''))}</svg>
    ${['antes', ...son].map((que) => letrero(entra[que](v, o), en[que], aire))}${son.map((que) => llave(que, x[que], van.llave, en[que] + grueso[que] / 2))}${['antes', 'via', 'extra', 'diesel'].map(dice)}${laSuma(v, x, t)}</svg>`;
}
/** Lo que pesa ese diésel en el kilo: la barra entera es lo que cuesta. Lleno, el camión que menos gasta; claro, hasta el que más. */
export function kilo(l, precio, dice) {
  const de = (c) => `${n1(Math.max(0, Math.min(100, c / precio)))}%`;
  return html`<div class="via-kilo"><p class="cad-rotulo" data-desde="1"><b>${dice}</b><small>${l[1] ? `${enCentimos(l)} son el diésel de más, según el camión y si vuelve vacío` : 'sin diésel de más'}</small></p><svg class="via-barra" height="18" aria-hidden="true"><rect class="via-entero" x="0" y="1" width="100%" height="16" rx="3"/><rect class="via-hasta" x="0" y="1" width="${de(l[1])}" height="16"/><rect class="via-de" x="0" y="1" width="${de(l[0])}" height="16"/></svg></div>`;
}

// --- La tabla --------------------------------------------------------------------------------------------------------------------

const porKilo = (l) => (l[1] === l[0] && !l[0] ? '' : `${enCentimos(l)} ${l[0] < 0 || l[1] < 0 ? 'menos' : 'más'}`);
/** Las cuatro situaciones contra la de antes, también si el diésel bajó. */
export function tabla({ todo: v }, o) {
  const camino = { corto: `El de siempre, ${km(v.km)}`, largo: `El largo, ${km(v.kmLarga)}` }, precio = (p) => `${soles(p.valor)}, el ${fechaCorta(p.fecha)}`;
  const fila = (por, p, pct, l) => html`<tr><th scope="row">${camino[por]}</th><td>${precio(p)}</td><td>${cien(pct)}</td><td>${porKilo(l)}</td></tr>`;
  return html`<div class="tb-tabla-marco"><table class="tb-tabla"><caption>El diésel de un viaje de ${o.nombre} a Lima, contra el del ${fechaCorta(v.antes.fecha)}</caption><thead><tr><th scope="col">Camino</th><th scope="col">Galón de diésel</th><th scope="col">Gasta</th><th scope="col">Por kilo</th></tr></thead><tbody>${fila('corto', v.antes, 0, [0, 0])}${fila('largo', v.antes, v.pct.via, v.centimos.via)}${fila('corto', v.hoy, v.pct.diesel, v.centimos.diesel)}${fila('largo', v.hoy, v.pct.juntos, v.centimos.juntos)}</tbody></table></div>`;
}
