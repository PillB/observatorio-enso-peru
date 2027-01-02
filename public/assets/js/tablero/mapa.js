// El mapa de una capa: el país por departamento o por provincia y distrito, y un departamento de cerca. Solo dibuja; qué
// color va lo decide capas.js. Un nivel nunca va solo por su color: lleva una marca, y sin dato va una trama.
import { DEP_NAMES } from '../lib/departamentos.js';
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { enDistrito, quinto } from './capas.js';
import { PALABRA } from './cifras.js';
import { caja, separa } from './cortes-geo.js';
import { loDelMapa } from './donde.js';
import { PROVINCIA } from './lugares-peru.js';
import { nivelesDe } from './niveles.js';

/** Una marca por nivel: se distingue en blanco y negro y con daltonismo. */
export const MARCA = ['', '●', '◆', '▲'];
/** El dibujo de la trama está en tablero/index.html y no en cada mapa: con uno por mapa y el mismo id, el navegador toma el primero, y si ese está en la
 * hoja oculta no pinta nada. El gris de después es por si la página quedó guardada sin él. */
const TRAMA = html`fill="url(#tb-trama-m) #c3ccd6"`;

/** ``aMedias``: a su verde le faltan días, y se pinta como lo que no se sabe. */
const sinSaber = (v) => !v || Boolean(v.aMedias);
/** La clase de color de un valor: su nivel, su tramo o la trama. */
export const tinta = (v) => (sinSaber(v) ? 'tb-zsd' : v.rango === undefined ? `tb-zt${v.tramo}` : `tb-z${v.rango}`);
/** Con algo que decir y sin nivel no se dice «sin aviso»: «Cusco: sin aviso, 1 corte» se contradecía. */
const dichoNivel = (v) => (v.rango ? PALABRA[v.rango] : v.dice ? '' : 'Sin aviso');
/** «Piura: rojo, 39 distritos en aviso». Es también lo que oye quien no ve el mapa. */
export function dicho(nombre, v) {
  if (!v) return `${nombre}: sin dato`;
  return `${nombre}: ${[v.rango === undefined || v.aMedias ? '' : dichoNivel(v).toLowerCase(), v.dice].filter(Boolean).join(', ')}`;
}

/** La trama de lo que no se sabe, para quien pinta su propio trazo. */
export const trama = (v) => (sinSaber(v) ? TRAMA : '');
const trazo = (d, v, mas = '') => html`<path d="${d}" class="${tinta(v)}${mas}" ${sinSaber(v) ? TRAMA : ''}/>`;
/** El departamento encima, sin relleno si debajo va el detalle: su borde, su nombre al pasar y donde se toca para acercarse. */
const tocable = (x, v, clase) => html`<path d="${x.d}" class="${clase}" ${sinSaber(v) && clase === tinta(v) ? TRAMA : ''} data-depto="${x.code}"><title>${dicho(DEP_NAMES[x.code], v)}</title></path>`;
const cifraDe = (v) => (v.casos === undefined ? v.valor : fmtNumber(v.casos));
const marca = ([x, y], v, letra) => html`<text x="${x}" y="${y}" font-size="${v.lider ? letra * 1.35 : letra}" class="tb-marca tb-en-${v.rango ?? `t${v.tramo}`}">${v.rango === undefined ? cifraDe(v) : MARCA[v.rango]}</text>`;
/** Con niveles, la marca del naranja y el rojo; juntando temas, la intensidad; y en un pronóstico, su cifra desde el segundo tramo. */
const LLEVA = { casos: (v) => v.tramo >= 1, temas: (v) => v.temas.length > 0, cifras: (v) => v.tramo >= 2, nivel: (v) => v.rango >= 2 };
const llevaMarca = (capa, v) => Boolean(v) && LLEVA[capa.porCasos ? 'casos' : capa.niveles === 'temas' ? 'temas' : capa.cifras ? 'cifras' : 'nivel'](v);

const marco = ({ width, height }, capa, que, cuerpo) => html`<svg class="tb-mapa-svg" viewBox="0 0 ${width} ${height}" role="img" aria-label="Mapa del Perú por ${que}. ${capa.titulo}. La lista de al lado dice lo mismo.">${cuerpo}</svg>`;

/** El que tiene más va al final: su borde grueso queda encima del de sus vecinos. */
const liderAlFinal = (capa, l) => [...l].sort((a, b) => Boolean(capa.deptos.get(a.code)?.lider) - Boolean(capa.deptos.get(b.code)?.lider));
const claseDe = (v) => `${tinta(v)}${v?.lider ? ' tb-lider' : ''}`;
export const mapaPais = (capa, pais, pines = '', agua = '') => marco(pais, capa, 'departamento', html`${liderAlFinal(capa, pais.departments).map((x) => tocable(x, capa.deptos.get(x.code), claseDe(capa.deptos.get(x.code))))}${agua}
  ${pines || pais.departments.filter((x) => llevaMarca(capa, capa.deptos.get(x.code))).map((x) => marca(x.label, capa.deptos.get(x.code), 22))}`);

/** Con el departamento leído, un distrito que no figura está sin aviso; si no se leyó o le faltan nombres, no se sabe. */
const sinNombrar = (capa, depto) => (capa.deptos.has(depto) && !capa.incompletos?.has(depto) && capa.niveles !== 'temas' ? { rango: 0 } : null);
export const enMapa = (capa, codigo) => enDistrito(capa, codigo) || sinNombrar(capa, codigo.slice(0, 2));

/** ¿Es un río lo que da el nivel del departamento? Se mide en una estación: en el detalle no pinta ningún distrito, y se marca. */
const porRio = (capa) => (x) => capa.id === 'grave' && capa.deptos.get(x.code)?.rango >= 2 && capa.deptos.get(x.code).por.includes('rios');

/** El país por provincia o distrito. Los trazos del mismo color van en uno solo: son 1 891 distritos, y un televisor los redibuja. */
export function mapaDetalle(capa, pais, distritos, pines = '', agua = '') {
  const juntos = new Map();
  for (const suyos of Object.values(distritos)) for (const [codigo, d] of Object.entries(suyos)) {
    const v = enMapa(capa, codigo), t = tinta(v);
    juntos.set(t, { v, d: [...(juntos.get(t)?.d || []), d] });
  }
  return marco(pais, capa, capa.corte, html`${[...juntos.values()].map(({ v, d }) => trazo(d.join(''), v, ' tb-junto-z'))}${pais.departments.map((x) => tocable(x, capa.deptos.get(x.code), 'tb-borde'))}${agua}
    ${pines || pais.departments.filter(porRio(capa)).map((x) => marca(x.label, capa.deptos.get(x.code), 22))}`);
}

/** Lo que se dice al pasar por un distrito. Si la capa solo llega al departamento, se dice: el color es el de todo él. */
const delDistrito = (capa, v, nombre) => (capa.finos.size ? dicho(nombre, v) : `${nombre}. Dato de todo el departamento: ${dicho('', v).slice(2)}`);
/** Un distrito que se puede tocar para acercarse a él. */
export const tocaDistrito = (capa, codigo, d, v, nombre, mas = '') => html`<path d="${d}" class="${tinta(v)}${mas}" ${trama(v)} data-distrito="${codigo}"><title>${delDistrito(capa, v, nombre)}</title></path>`;

/** Un departamento de cerca. ``distritos``: {ubigeo: trazo}. ``nombra``: el nombre de un distrito. */
export function mapaDepto(capa, depto, distritos, pines = '', agua = '', nombra = (c) => PROVINCIA[c.slice(0, 4)] || DEP_NAMES[depto]) {
  const c = caja(Object.values(distritos)), borde = 0.06 * Math.max(c.ancho, c.alto), visto = { x: c.x - borde, y: c.y - borde, ancho: c.ancho + 2 * borde, alto: c.alto + 2 * borde };
  const letra = 0.036 * Math.max(visto.ancho, visto.alto), porProvincia = new Map();
  for (const [k, d] of Object.entries(distritos)) porProvincia.set(k.slice(0, 4), [...(porProvincia.get(k.slice(0, 4)) || []), [k, d]]);
  const fino = capa.finos.size ? enMapa : () => capa.deptos.get(depto) || null;
  const nombres = separa([...porProvincia].map(([p, l]) => { const z = caja(l.map(([, d]) => d)); return { texto: PROVINCIA[p] || p, x: z.x + z.ancho / 2, y: z.y + z.alto / 2 }; }), letra, visto);
  return html`<svg class="tb-mapa-svg" viewBox="${visto.x} ${visto.y} ${visto.ancho} ${visto.alto}" role="img" aria-label="Mapa de ${DEP_NAMES[depto]} por ${capa.corte || 'departamento'}. ${capa.titulo}. La lista de al lado dice lo mismo.">
    ${[...porProvincia.values()].flat().map(([k, d]) => tocaDistrito(capa, k, d, fino(capa, k), nombra(k)))}${agua}
    ${nombres.map((n) => html`<text x="${n.x}" y="${n.y}" font-size="${letra}" class="tb-prov">${n.texto}</text>`)}${pines}</svg>`;
}

// --- Los pines de un número ---------------------------------------------------------------------------------------------

/** Un pin por lugar, con cuántos hay si es más de uno. ``ancho``: lo que mide el dibujo que se ve, para que no crezcan al acercarse. */
export function dibujaPines(pines, id, ancho, conValor) {
  const r = ancho * 0.02, mayor = Math.max(1, ...pines.map((p) => p.valor));
  return html`<g class="tb-pines">${pines.map(({ xy: [x, y], depto, nombre, valor }) => {
    const radio = conValor ? r * (0.6 + 1.9 * Math.sqrt(valor / mayor)) : r * (valor > 1 ? 1.5 : 1);
    return html`<g data-lista="${id}:${depto}"><title>${nombre}: ${fmtNumber(valor)}</title><circle cx="${x}" cy="${y}" r="${radio}"/>${valor > 1 ? html`<text x="${x}" y="${conValor ? y - radio - r * 0.9 : y}" font-size="${r * 2}" class="${conValor ? 'tb-pin-v' : 'tb-pin-n'}">${fmtNumber(valor)}</text>` : ''}</g>`; })}</g>`;
}

// --- Leyenda ------------------------------------------------------------------------------------------------------------

const muestra = (clase, texto, explica) => html`<li>${explica ? html`<button type="button" data-explica="${explica}"><i class="${clase}"></i>${texto}</button>` : html`<span><i class="${clase}"></i>${texto}</span>`}</li>`;
const corteDe = (c) => fmtNumber(c, Number.isInteger(c) ? 0 : 1);
const enTramos = (cortes, primero) => [...cortes.map((c, k) => [k + 1, k === cortes.length - 1 ? primero || `${corteDe(c)} o más` : `${corteDe(c)} a ${corteDe(cortes[k + 1])}`]).reverse(), [0, `menos de ${corteDe(cortes[0])}`]].map(([k, t]) => muestra(`tb-m-t${k}`, t));
const enNiveles = (capa) => [...nivelesDe(capa.id).map((r) => muestra(`tb-m-${r}`, `${MARCA[r]} ${PALABRA[r]}`, `${capa.id}:${r}`)), muestra('tb-m-0', capa.niveles === 'propio' ? 'Sin alerta' : 'Sin aviso', `${capa.id}:0`)];
/** «13 a 15», «10 a 12»… «0»: qué sumas llevan cada tono. */
function enSumas(capa) {
  const son = new Map();
  for (let p = capa.maximo; p >= 0; p -= 1) son.set(quinto(p, capa.maximo), [...(son.get(quinto(p, capa.maximo)) || []), p]);
  return [...son].map(([t, l]) => muestra(`tb-m-t${t}`, l.length > 1 ? `${l.at(-1)} a ${l[0]}` : l[0]));
}
const FILAS = {
  temas: enSumas,
  nota: () => [muestra('tb-m-t3', 'Con nota')],
};
/** El número puesto en el mapa y, debajo, de qué es el color. ``hoy``: se mira un periodo y el color es el de ahora. */
const delNumero = (capa, numero, hoy) => numero && html`<li><span><i class="tb-m-pin"></i>${loDelMapa(numero)}</span></li><li class="tb-unidad">Color, ${capa.titulo.toLowerCase()}${hoy ? ' hoy' : ''}:</li>`;
/** Si la suma tiene que ver con cuánta gente vive ahí y con cuántas camas quedan: esos dos temas ya se miden así. */
const SEGUN = { enfermedades: 'enfermedades, por 100\u00a0000 habitantes', sanitario: 'sanitario, por % de camas ocupadas' };
function segunQue({ niveles, activos = [] }) {
  const van = niveles === 'temas' ? activos.map((t) => SEGUN[t]).filter(Boolean).join('; ') : '';
  return van && html`<li class="tb-unidad tb-segun" data-desde="2">${van[0].toUpperCase()}${van.slice(1)}.</li>`;
}
/** Lo que de verdad puede salir en esa capa, del peor al menor, y siempre «sin dato». */
export function leyendaMapa(capa, numero = null, hoy = false) {
  const { niveles } = capa, unidad = niveles === 'temas' ? `Intensidad, de 0 a ${capa.maximo}. Cada tema en rojo suma 3; en ámbar o naranja, 2; en amarillo, 1:` : capa.unidad;
  const filas = Array.isArray(niveles) ? enTramos(niveles, capa.primero) : (FILAS[niveles] || enNiveles)(capa);
  return html`<ul class="tb-leyenda-m" aria-label="Leyenda del mapa"><li class="tb-unidad"><strong>Leyenda</strong></li>${delNumero(capa, numero, hoy) || ''}${unidad ? html`<li class="tb-unidad">${unidad}</li>` : ''}${filas}${muestra('tb-m-sd', 'Sin dato', `${capa.solo || capa.id}:sd`)}${segunQue(capa)}</ul>`;
}
