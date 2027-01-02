// «En lugar de la papa»: el dibujo. Primero, cuánto cuestan las mismas calorías con cada comida. Al lado, lo que falta de papa cae sobre el camote y la yuca: tendrían que traer mucho más de lo que
// trajeron nunca.
import { html } from '../../lib/dom.js';
import { fmtNumber, MESES } from '../../lib/format.js';
import { soles } from '../publico/alimentos-modelo.js';
import { enlace } from '../piezas.js';
import { fechaCorta, MES } from '../tiempo.js';
import { SD } from './origen-dice.js';

const n1 = (v) => (Math.round(v * 10) / 10).toString();
/** A la centena, y escrito como en el resto del Tablero. */
export const miles = (t) => fmtNumber(Math.round(t / 100) * 100);
const mesDe = (fecha) => `${MES[Number(fecha.slice(5, 7)) - 1]} ${fecha.slice(0, 4)}`;
const suNombre = (c) => c.nombre.split(' ')[0].toLowerCase();
/** «camote, yuca, olluco y plátano». */
const enFila = (l) => l.join(', ').replace(/, ([^,]+)$/, ' y $1');

// --- Cuánto hay -----------------------------------------------------------------------------------------------------------------------

/** En letras: el renglón de cada tubo, el tubo, lo que cae de uno a otro y el pie. */
const RENGLON = 1.5, PIE = 3, CAE = 0.42;
/** Dónde va cada cosa, de arriba abajo. ``al``: el alto de cada tubo. */
function sitios(alto, letra) {
  const queda = alto - (RENGLON + PIE) * letra, cae = CAE * queda, al = (queda - cae) / 2, arriba = RENGLON * letra, abajo = arriba + al + cae;
  return { al, arriba, abajo };
}
const caja = (clase, x, y, w, h) => html`<rect class="${clase}" x="${n1(x)}" y="${n1(y)}" width="${n1(w)}" height="${n1(h)}"/>`;
/** Lo que falta de arriba tendría que salir de abajo. Cae y se angosta: alimentan más, y bastan menos toneladas. */
function queCae({ llego, falta, raices, basta }, { al, arriba, abajo }) {
  const a = arriba + al, b = abajo, m = (a + b) / 2, x = raices.reduce((s, v) => s + v, 0), baja = (x0, x1) => `M${n1(x0)} ${n1(a)}C${n1(x0)} ${n1(m)} ${n1(x1)} ${n1(m)} ${n1(x1)} ${n1(b)}`, sube = (x0, x1) => `L${n1(x1)} ${n1(b)}C${n1(x1)} ${n1(m)} ${n1(x0)} ${n1(m)} ${n1(x0)} ${n1(a)}Z`;
  return `${baja(llego, x)}${sube(llego + falta, basta)}`;
}
const enVozAlta = (x) => `${x.suya.nombre}: llegaron ${miles(x.suya.toneladas)} toneladas por semana y faltaron ${miles(x.falta.toneladas)}. Llegaron ${enFila(x.raices.map((c) => `${miles(c.toneladas)} de ${suNombre(c)}`))}: para cubrir lo que falta bastaría que llegaran ${miles(x.basta)}. Lo más que llegó de los dos en cuatro semanas: ${miles(x.falta.record.toneladas)} por semana, en ${MESES[Number(x.falta.record.hasta.slice(5, 7)) - 1]} de ${x.falta.record.hasta.slice(0, 4)}.`;
/** Con la letra al doble, en un teléfono los letreros se montan: van en renglones, bajo el dibujo. ``alto`` y ``letra`` en píxeles. ``quieto``: la persona pidió que nada se mueva. */
export function cuantoHay(x, { alto, letra, quieto }) {
  const { dibujo: d } = x, s = sitios(alto, letra), juntas = d.raices[0] + d.raices[1], centro = n1(s.abajo + s.al / 2 + letra * 0.3);
  const letrero = (en, y, texto, clase = '') => html`<text class="sus-letrero${clase}" x="${n1(en)}%" y="${typeof y === 'number' ? n1(y) : y}">${texto}</text>`;
  return html`<svg class="sus-hay${quieto ? '' : ' sus-cae'}" height="${n1(alto)}" role="img" aria-label="${enVozAlta(x)}"><svg viewBox="0 0 100 ${n1(alto)}" width="100%" height="100%" preserveAspectRatio="none">
    ${caja('sus-llego', 0, s.arriba, d.llego, s.al)}${caja('sus-falta', d.llego, s.arriba, d.falta, s.al)}<path class="sus-baja" d="${queCae(d, s)}"/>
    ${caja('sus-llego', 0, s.abajo, d.raices[0], s.al)}${caja('sus-llego sus-otra', d.raices[0], s.abajo, d.raices[1], s.al)}${caja('sus-falta sus-luego', juntas, s.abajo, d.basta - juntas, s.al)}<path class="sus-record" d="M${n1(d.record)} ${n1(s.abajo - 5)}V${n1(s.abajo + s.al + 5)}"/></svg>
    ${letrero(0, letra, html`<tspan class="cas-mes">${x.suya.nombre}</tspan> llegaron ${miles(x.suya.toneladas)}`)}${letrero(100, letra, html`<tspan class="cas-mes">faltan ${miles(x.falta.toneladas)}</tspan>`, ' sus-fin')}
    ${letrero(d.basta + 1.5, centro, html`<tspan class="cas-mes">bastaría que llegaran ${miles(x.basta)}</tspan>`)}${letrero(d.record, s.abajo + s.al + 1.4 * letra, 'lo más que llegó de los dos')}${letrero(d.record, s.abajo + s.al + 2.5 * letra, html`en cuatro semanas: ${miles(x.falta.record.toneladas)}, ${mesDe(x.falta.record.hasta)}`)}</svg><p class="sus-letras" data-desde="1">${enVozAlta(x)}</p>`;
}
/** Los nombres de las raíces van aparte: bajo el tubo que cae no caben. */
export const raices = (x) => html`<p class="sus-raices" data-desde="1"><span>Ya se consumen:</span> ${x.raices.map((c, i) => html`<span><i class="sus-c-${i ? 'otra' : 'una'}"></i><b>${c.nombre}</b> ${miles(c.toneladas)}</span>`)}</p>`;

// --- Cuánto cuesta ----------------------------------------------------------------------------------------------------------------------

/** Sin descontar lo que se bota, costaría más de lo que dice: callarlo lo haría pasar por cero. */
const conCascara = (c) => (c.bota === null ? html` <small data-desde="2">sin descontar la cáscara</small>` : '');
const fila = (x) => (c) => html`<tr class="${c.id === x.id ? 'sus-suya' : ''}"><th scope="row">${c.nombre}${conCascara(c)}</th><td><div class="sus-cuesta"><svg aria-hidden="true"><rect width="${n1((100 * c.energia) / x.masCara)}%" height="100%"/></svg><b>${soles(c.energia)}</b></div></td></tr>`;
export const precios = (x) => html`<table class="sus-precios"><caption><b>Cuánto cuestan las mismas calorías</b> por 1000 kcal, al por mayor en Lima</caption><thead class="visually-hidden"><tr><th scope="col">Comida</th><th scope="col">1000 kcal</th></tr></thead><tbody>${x.precios.map(fila(x))}</tbody></table>`;
/** Quién lo recomienda y qué día. La página no aconseja. */
export function recomendado({ recomienda: r, comidas, suya }) {
  const dia = `${Number(r.fecha.slice(8))} de ${MESES[Number(r.fecha.slice(5, 7)) - 1]}`;
  return html`<p class="sus-quien" data-desde="2">El ${enlace(r.url, r.institucion)} recomendó el ${dia} alternar la ${suNombre(suya)} con ${enFila(r.comidas.map((id) => suNombre(comidas.find((c) => c.id === id))))}, entre otros.</p>`;
}

// --- La tabla -------------------------------------------------------------------------------------------------------------------------

/** El kilo va solo aquí: es el promedio de las variedades, y arriba chocaría con el de la papa blanca, que es lo que alguien pagó. */
const deTabla = (c) => html`<tr><th scope="row">${c.nombre}</th><td>${fmtNumber(c.kcal, 1)}</td><td>${c.bota === null ? SD : `${fmtNumber(c.bota)}\u00a0%`}</td><td>${soles(c.kilo)}</td><td>${soles(c.ultimo.valor)} (${fechaCorta(c.ultimo.fecha)})</td><td>${soles(c.energia)}</td><td>${c.toneladas === null ? SD : miles(c.toneladas)}</td></tr>`;
export const tabla = (x) => html`<div class="tb-tabla-marco"><table class="tb-tabla"><caption>${x.suya.nombre} y lo que va en su lugar, del ${fechaCorta(x.desde)} al ${fechaCorta(x.hasta)}</caption><thead><tr>${['Comida', 'kcal en 100 g', 'Se bota al pelar', 'El kilo', 'El kilo, último día', '1000 kcal', 'Toneladas por semana'].map((t) => html`<th scope="col">${t}</th>`)}</tr></thead><tbody>${x.precios.map(deTabla)}</tbody></table></div>`;
