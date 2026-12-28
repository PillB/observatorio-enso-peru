// El mapa de una capa: el país por departamento y, al acercarse, un departamento por provincia o distrito. Solo dibuja; qué
// color va lo decide capas.js. El color nunca va solo: lleva una marca por nivel, y sin dato va una trama.
import { DEP_NAMES } from '../lib/departamentos.js';
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { caja, separa } from './cortes-geo.js';
import { PALABRA } from './cifras.js';
import { PROVINCIA } from './lugares-peru.js';
import { nivelesDe } from './niveles.js';

/** Una marca por nivel: se distingue en blanco y negro y con daltonismo. */
export const MARCA = ['', '●', '◆', '▲'];
const TRAMA = html`<defs><pattern id="tb-trama-m" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect class="tb-tr-f" width="7" height="7"/><rect class="tb-tr-l" width="2.4" height="7"/></pattern></defs>`;

/** La clase de color de un valor: su nivel, su tramo o la trama. */
export function tinta(v) {
  if (!v) return 'tb-zsd';
  return v.rango === undefined ? `tb-zt${v.tramo}` : `tb-z${v.rango}`;
}
const dichoNivel = (v) => (v.rango ? PALABRA[v.rango] : 'Sin aviso');
/** «Piura: rojo, 39 distritos en aviso». Es también lo que oye quien no ve el mapa. */
export function dicho(nombre, v) {
  if (!v) return `${nombre}: sin dato`;
  return `${nombre}: ${[v.rango === undefined ? '' : dichoNivel(v).toLowerCase(), v.dice].filter(Boolean).join(', ')}`;
}

const zona = (d, v, codigo, titulo, elegida) => html`<path d="${d}" class="${tinta(v)}${elegida ? ' tb-elegida' : ''}" ${v ? '' : html`fill="url(#tb-trama-m)"`} data-zona="${codigo}"><title>${titulo}</title></path>`;
const marca = ([x, y], v, letra) => (v?.rango >= 2 ? html`<text x="${x}" y="${y}" font-size="${letra}" class="tb-marca">${MARCA[v.rango]}</text>` : '');

/** El país. ``elegido``: el departamento resaltado desde la lista. */
export function mapaPais(capa, { departments, width, height }, elegido = '') {
  const con = departments.map((x) => ({ ...x, v: capa.deptos.get(x.code) }));
  return html`<svg class="tb-mapa-svg" viewBox="0 0 ${width} ${height}" role="img" aria-label="Mapa del Perú por departamento. ${capa.titulo}. La lista de al lado dice lo mismo.">${TRAMA}
    ${con.map((x) => zona(x.d, x.v, x.code, dicho(DEP_NAMES[x.code], x.v), x.code === elegido))}${con.map((x) => marca(x.label, x.v, 22))}</svg>`;
}

/** Lo que se sabe de un distrito: lo suyo o, si la fuente no llega hasta ahí, lo de su provincia. */
const enDistrito = (capa, codigo) => capa.finos.get(codigo) || capa.finos.get(codigo.slice(0, 4)) || null;
/** Con el departamento leído, un distrito que no figura está sin aviso; si no se leyó, no se sabe. */
const sinNombrar = (capa, depto) => (capa.deptos.has(depto) && capa.finos.size && capa.deptos.get(depto).rango !== undefined ? { rango: 0 } : null);

/** Un departamento por dentro. ``distritos``: {ubigeo: trazo}. */
export function mapaDepto(capa, depto, distritos) {
  const c = caja(Object.values(distritos)), borde = 0.06 * Math.max(c.ancho, c.alto), marco = { x: c.x - borde, y: c.y - borde, ancho: c.ancho + 2 * borde, alto: c.alto + 2 * borde };
  const letra = 0.034 * Math.max(marco.ancho, marco.alto), base = sinNombrar(capa, depto), porProvincia = new Map();
  for (const [k, d] of Object.entries(distritos)) porProvincia.set(k.slice(0, 4), [...(porProvincia.get(k.slice(0, 4)) || []), d]);
  const nombres = separa([...porProvincia].map(([p, l]) => { const z = caja(l); return { texto: PROVINCIA[p] || p, x: z.x + z.ancho / 2, y: z.y + z.alto / 2 }; }), letra, marco);
  return html`<svg class="tb-mapa-svg tb-cerca" viewBox="${marco.x} ${marco.y} ${marco.ancho} ${marco.alto}" role="img" aria-label="Mapa de ${DEP_NAMES[depto]} por ${capa.corte}. ${capa.titulo}.">${TRAMA}
    ${Object.entries(distritos).map(([k, d]) => { const v = enDistrito(capa, k) || base; return zona(d, v, k, dicho(PROVINCIA[k.slice(0, 4)] || k, v)); })}
    ${nombres.map((n) => html`<text x="${n.x}" y="${n.y}" font-size="${letra}">${n.texto}</text>`)}</svg>`;
}

const muestra = (clase, texto) => html`<li><i class="${clase}"></i>${texto}</li>`;
const enTramos = (cortes) => [...cortes.map((c, k) => [k + 1, k === cortes.length - 1 ? `${fmtNumber(c)} o más` : `${fmtNumber(c)} a ${fmtNumber(cortes[k + 1])}`]).reverse(), [0, `menos de ${fmtNumber(cortes[0])}`]];
/** La leyenda dice lo que de verdad puede salir en esa capa, del peor al menor, y siempre «sin dato». */
export function leyendaMapa(capa) {
  const { niveles, unidad } = capa;
  const filas = Array.isArray(niveles) ? enTramos(niveles).map(([k, t]) => muestra(`tb-m-t${k}`, t))
    : niveles === 'nota' ? [muestra('tb-m-t3', 'Con nota')]
      : [...nivelesDe(capa.id === 'grave' ? 'quebradas' : capa.id).map((r) => muestra(`tb-m-${r}`, `${MARCA[r]} ${PALABRA[r]}`.trim())), muestra('tb-m-0', niveles === 'propio' ? 'Sin reporte' : 'Sin aviso')];
  return html`<ul class="tb-leyenda-m" aria-label="${unidad || 'Qué dice cada color'}">${unidad ? html`<li class="tb-unidad">${unidad}</li>` : ''}${filas}${muestra('tb-m-sd', 'Sin dato')}</ul>`;
}
