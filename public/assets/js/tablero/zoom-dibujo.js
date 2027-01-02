// Un distrito y su ciudad, de cerca: sus límites y los de sus vecinos, los ríos y quebradas, la capital, las manzanas en riesgo del
// CENEPRED, los hospitales y otros sitios de OpenStreetMap y lo que trae cada lista. Solo dibuja. No lleva calles: el Tablero solo tiene las de cada desvío, en su plano.
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { dibujaCauces } from './cauces.js';
import { separa } from './cortes-geo.js';
import { enElPais } from './donde.js';
import { mapaDepto, tocaDistrito } from './mapa.js';
import { distritoDe, junta, marcoDe, regla, valorEn } from './zoom-niveles.js';

const fijo = (v) => Number(v.toFixed(2));
const dentro = ([x, y], m) => x >= m.x && x <= m.x + m.ancho && y >= m.y && y <= m.y + m.alto;
const lado = (m) => Math.max(m.ancho, m.alto);

// --- Los lugares de la lista ------------------------------------------------------------------------------------------------

const NOMBRADOS = 4;
const deUno = (x) => [x.nombre, x.que].filter(Boolean).join(': ');
/** «Tambogrande: río en rojo». Si el punto no es el del hecho, se dice. */
function tituloDe({ lugares, exacto }) {
  const mas = lugares.length - NOMBRADOS;
  return `${lugares.slice(0, NOMBRADOS).map(deUno).join('. ')}${mas > 0 ? `. Y ${fmtNumber(mas)} más` : ''}${exacto ? '' : '. Lugar aproximado: el centro de la zona que da la fuente'}`;
}
/** Una vía cerrada va con su triángulo, como en los demás mapas. Lo demás: un punto lleno es el lugar; un aro, el centro de la zona que da la fuente. */
const forma = (g, [x, y], r) => (g.lugares.every((l) => l.marca === 'via') ? html`<polygon class="tb-senal tb-senal-via" points="${[[0, -1.3], [1.5, 1.3], [-1.5, 1.3]].map(([a, b]) => `${fijo(x + a * r)},${fijo(y + b * r)}`).join(' ')}"/>` : html`<circle cx="${x}" cy="${y}" r="${fijo(r)}"/>`);
function punto(g, r) {
  const [x, y] = g.xy.map(fijo), son = g.lugares.length;
  return html`<g class="${g.exacto ? 'tb-punto' : 'tb-punto tb-punto-a'}" data-punto="${g.lugares[0].distrito || g.lugares[0].depto}"><title>${tituloDe(g)}</title>${forma(g, [x, y], son > 1 ? r * 1.5 : r)}${son > 1 ? html`<text x="${x}" y="${y}" font-size="${fijo(r * 1.9)}">${fmtNumber(son)}</text>` : ''}</g>`;
}
/** ``m``: el marco que se ve; los puntos no crecen al acercarse. */
export function dibujaLugares(lugares, m) {
  const r = lado(m) * 0.017;
  return lugares.length ? html`<g class="tb-puntos">${junta(lugares, r * 1.6).sort((a, b) => b.lugares.length - a.lugares.length).map((g) => punto(g, r))}</g>` : '';
}

// --- Lo que ya se sabía del lugar -------------------------------------------------------------------------------------------

/** De lo que trae OpenStreetMap, lo que sirve en una emergencia, con la letra que lo marca. */
export const SITIOS = { hospital: 'H', clínica: 'H', 'centro de salud': 'S', bomberos: 'B', comisaría: 'P', mercado: 'M', mayorista: 'M', terminal: 'T', aeropuerto: 'A', municipalidad: 'D' };
export const LETRAS = [['H', 'hospital o clínica'], ['S', 'centro de salud'], ['B', 'bomberos'], ['P', 'comisaría'], ['M', 'mercado'], ['T', 'terminal'], ['A', 'aeropuerto'], ['D', 'municipalidad']];
/** Los sitios de una lista de OpenStreetMap: [{nombre, tipo, letra, punto}]. Las demás filas, tiendas y colegios, taparían el mapa. */
export function sitiosDe(doc) {
  if (doc?.schema !== 'lugares-osm/1') return [];
  const letra = doc.tipos.map((t) => SITIOS[t]);
  return doc.lugares.split('\n').map((f) => f.split('\t')).filter((f) => letra[f[1]]).map(([nombre, t, , lat, lon]) => ({ nombre, tipo: doc.tipos[t], letra: letra[t], punto: [lat / 1e4, lon / 1e4] }));
}
const ORDEN = LETRAS.map(([l]) => l).join('');
/** Dos letras no caben en el mismo sitio: queda la que más importa. */
function sinTapar(sitios, hueco) {
  const van = [];
  for (const s of [...sitios].sort((a, b) => ORDEN.indexOf(a.letra) - ORDEN.indexOf(b.letra))) if (!van.some((v) => Math.hypot(v.xy[0] - s.xy[0], v.xy[1] - s.xy[1]) < hueco)) van.push(s);
  return van;
}
/** Los sitios que caben en el marco, ya ubicados, y cuántos se quedaron sin lugar. */
export function sitiosEn(sitios, m, pais) {
  const ven = (sitios || []).map((s) => ({ ...s, xy: enElPais(pais, s.punto) })).filter((s) => dentro(s.xy, m)), van = sinTapar(ven, lado(m) * 0.035);
  return { van, callan: ven.length - van.length };
}
const sitio = (r) => ({ xy: [x, y], nombre, tipo, letra }) => html`<g class="tb-sitio"><title>${nombre} (${tipo})</title><circle cx="${fijo(x)}" cy="${fijo(y)}" r="${fijo(r)}"/><text x="${fijo(x)}" y="${fijo(y)}" font-size="${fijo(r * 1.4)}">${letra}</text></g>`;

/** Las manzanas del marco que el CENEPRED da en riesgo muy alto o alto: [lat, lon, ubigeo, centro poblado, nivel…], con el nivel como lugar en ``levels``: 0 es muy alto y 1, alto. */
export const manzanasEn = (manzanas, m, pais) => (manzanas?.blocks || []).filter((b) => b[4] <= 1).map((b) => ({ alto: b[4] === 0, lugar: b[3], gente: b[5], xy: enElPais(pais, b) })).filter((b) => dentro(b.xy, m));
const manzana = (r) => ({ xy: [x, y], alto, lugar, gente }) => html`<rect class="${alto ? 'tb-manzana tb-manzana-3' : 'tb-manzana'}" x="${fijo(x - r)}" y="${fijo(y - r)}" width="${fijo(2 * r)}" height="${fijo(2 * r)}"><title>${lugar}: manzana en riesgo ${alto ? 'muy alto' : 'alto'} ante El Niño, ${fmtNumber(gente)} habitantes (censo de 2017)</title></rect>`;

// --- El dibujo --------------------------------------------------------------------------------------------------------------

const capitalDe = (d, r, cerca) => html`<g class="tb-capital" ${cerca ? '' : html`data-zoom-ir="${d.codigo}+"`}><title>${d.capital || `Centro de ${d.nombre}`}${d.capital ? ', capital del distrito' : ''}${d.aprox ? '. Punto aproximado' : ''}</title><rect x="${fijo(d.xy[0] - r)}" y="${fijo(d.xy[1] - r)}" width="${fijo(2 * r)}" height="${fijo(2 * r)}"/></g>`;
function escala(m, pais) {
  const { km, largo } = regla(m.ancho, pais), b = lado(m) * 0.03, x = m.x + b, y = m.y + m.alto - b;
  return html`<g class="tb-escala"><path d="M${fijo(x)} ${fijo(y - b / 2)}V${fijo(y)}H${fijo(x + largo)}V${fijo(y - b / 2)}"/><text x="${fijo(x + largo / 2)}" y="${fijo(y - b * 0.9)}" font-size="${fijo(lado(m) * 0.032)}">${fmtNumber(km, km < 1 ? 1 : 0)} km</text></g>`;
}
/** Los nombres que caben: los de los distritos vecinos cuyo centro se ve y, encima de su punto, la capital. */
function rotulos(e, m, { pais, capitales, distritos }) {
  const letra = lado(m) * 0.034, d = distritoDe(capitales, e.distrito);
  const vecinos = e.ciudad ? [] : Object.keys(distritos[e.depto]).filter((c) => c !== e.distrito && pais.points?.[c] && dentro(pais.points[c], m)).map((c) => ({ texto: distritoDe(capitales, c).nombre, x: pais.points[c][0], y: pais.points[c][1], clase: 'tb-vecino' }));
  const suya = { texto: d.capital || d.nombre, x: d.xy[0], y: d.xy[1] - letra, clase: 'tb-suya' };
  return separa([...vecinos, suya], letra, m).map((n) => html`<text class="${n.clase}" x="${fijo(n.x)}" y="${fijo(n.y)}" font-size="${fijo(letra)}">${n.texto}</text>`);
}

/** Los vecinos, más claros, y encima el que se mira, con su borde grueso. */
function losDistritos(e, capa, bordes, capitales) {
  const uno = (c, clase) => tocaDistrito(capa, c, bordes[c], valorEn(capa, c)?.v || null, distritoDe(capitales, c)?.nombre || c, clase);
  return [...Object.keys(bordes).filter((c) => c !== e.distrito).map((c) => uno(c, ' tb-lado')), uno(e.distrito, ' tb-elegida')];
}
/** Un distrito, o su ciudad, con sus vecinos alrededor. ``lugares``: los de la lista, ya ubicados. ``encima``: las marcas propias de quien lo pide. */
export function dibujaCerca(e, capa, geo, lugares, encima = '') {
  const { pais, capitales, rios = {} } = geo, m = marcoDe(e, geo), d = distritoDe(capitales, e.distrito), r = lado(m) * 0.012, bordes = geo.finos?.[e.depto] || geo.distritos[e.depto];
  return html`<svg class="tb-mapa-svg tb-mapa-cerca" viewBox="${[m.x, m.y, m.ancho, m.alto].map(fijo).join(' ')}" role="img" aria-label="Mapa ${e.ciudad ? `de la ciudad de ${d.capital || d.nombre}` : `del distrito de ${d.nombre}`}. ${capa.titulo}. El texto de abajo dice lo mismo.">
    ${losDistritos(e, capa, bordes, capitales)}${dibujaCauces(rios[e.depto])}${manzanasEn(geo.manzanas, m, pais).map(manzana(r * (e.ciudad ? 0.55 : 0.4)))}${e.ciudad ? sitiosEn(geo.sitios?.[e.depto], m, pais).van.map(sitio(r * 1.3)) : ''}${capitalDe(d, r, e.ciudad)}
    ${rotulos(e, m, geo)}${dibujaLugares(lugares.filter((x) => dentro(x.xy, m) && !x.amplio), m)}${encima}${escala(m, pais)}</svg>`;
}
/** Un departamento, con lo que trae la lista encima, menos lo que solo dice el departamento: en su centro taparía a un distrito. Sin ríos: con doscientas quebradas no se leería el color. */
export function dibujaDepto(e, capa, geo, lugares) {
  const suyos = geo.distritos[e.depto];
  return mapaDepto(capa, e.depto, suyos, dibujaLugares(lugares.filter((x) => x.exacto || x.distrito || /^\d{4}$/.test(x.codigo)), marcoDe(e, geo)), '', (c) => distritoDe(geo.capitales, c)?.nombre || c);
}
