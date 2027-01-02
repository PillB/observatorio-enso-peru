// Los íconos de lo que pasa: cada vía nacional cerrada en su lugar y, en cada departamento, emergencia de combustible, huaico o río en rojo y cosecha en riesgo. Van en el mapa de «Cómo
// amaneció» y en el de «Alimentos», con el mismo dibujo. Aquí están el dibujo, dónde se pone y qué dice cada uno; de dónde sale cada dato lo sabe quien los pide.
import { DEP_NAMES } from '../lib/departamentos.js';
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { lugarDe } from './desvios.js';

/** Un dibujo distinto por señal, de 20 × 20 y centrado en 0: se distinguen sin color. */
const DIBUJO = {
  via: 'M0 -9 L10 9 H-10 Z',
  combustible: 'M-8 -8 H8 V8 H-8 Z',
  agua: 'M0 -10 C5 -3 8 1 8 4 A8 7 0 0 1 -8 4 C-8 1 -5 -3 0 -10 Z',
  cosecha: 'M0 -10 L9 0 L0 10 L-9 0 Z',
};
const icono = (id) => html`<path class="tb-senal tb-senal-${id}" d="${DIBUJO[id]}"/>`;
export const muestraSenal = (id) => html`<svg class="tb-senal-m" viewBox="-12 -12 24 24" aria-hidden="true">${icono(id)}</svg>`;
const PASO = 24, ABAJO = 24;
/** Los íconos van debajo del número de cada departamento, o encima si abajo se acaba el mapa (Tacna). No se tocan: lo que se toca sigue siendo el departamento.
 * ``de(codigo)``: los suyos. */
export function ponIconos(pais, de) {
  return html`<g class="tb-iconos" aria-hidden="true">${pais.departments.map(({ code, label: [x, y] }) => {
    const hay = de(code);
    return html`${hay.map((id, k) => html`<g transform="translate(${x + (k - (hay.length - 1) / 2) * PASO} ${y + (y + ABAJO + 12 > pais.height ? -ABAJO - 6 : ABAJO)})">${icono(id)}</g>`)}`;
  })}</g>`;
}

// --- Cada vía cerrada, en su lugar -------------------------------------------------------------------------------------------

/** Lo que ocupa un triángulo en el dibujo del país. Dos cierres más juntos que esto van en uno solo, y su título los nombra. */
const ANCHO = 15;
const dondeFue = (c) => (c.texto ? `${c.lugar}: ${c.texto}` : `${c.via}, ${c.km}, ${c.lugar}: ${c.que}`);
/** ``escala``: cuánto más chico es lo que se ve que el país entero; así el triángulo mide siempre lo mismo. */
function juntaCierres(pais, cerradas, escala) {
  const van = [];
  for (const c of cerradas) {
    const sitio = lugarDe(c, pais), junto = sitio && van.find((v) => Math.hypot(v.xy[0] - sitio.xy[0], v.xy[1] - sitio.xy[1]) < ANCHO * escala);
    if (junto) { junto.son.push(c); junto.exacto &&= sitio.exacto; } else if (sitio) van.push({ ...sitio, son: [c] });
  }
  return van.sort((a, b) => a.xy[1] - b.xy[1]);
}
const CABEN = 6;
const tituloDe = ({ son, exacto }) => `${son.length > 1 ? `${fmtNumber(son.length)} vías cerradas. ` : 'Vía cerrada. '}${son.slice(0, CABEN).map(dondeFue).join('. ')}${son.length > CABEN ? `. Y ${fmtNumber(son.length - CABEN)} más` : ''}${exacto ? '' : '. Lugar aproximado: el centro del distrito'}`;
/** ``polygon`` y no ``path``: un ``path[data-depto]`` es el departamento mismo. Un triángulo donde está cortada cada vía, con qué la cerró al pasar por encima. Al tocarlo se abre su departamento. ``ancho``: lo que mide lo que se ve. */
export function ponCierres(pais, cerradas, ancho = pais.width) {
  const escala = ancho / pais.width;
  return html`<g class="tb-cierres-m">${juntaCierres(pais, cerradas, escala).map((v) => html`<g transform="translate(${v.xy[0].toFixed(1)} ${v.xy[1].toFixed(1)}) scale(${escala.toFixed(4)})"><polygon class="tb-senal tb-senal-via" points="0,-9 10,9 -10,9" data-depto="${v.son[0].depto}"><title>${tituloDe(v)}</title></polygon></g>`)}</g>`;
}
/** Las cerradas de un departamento o, sin él, de todo el país. */
export const cierresDe = ({ transporte }, depto = '') => transporte.cerradas.filter((c) => !depto || c.depto === depto);

const juntas = (l) => (l.length > 1 ? `${l.slice(0, -1).join(', ')} y ${l.at(-1)}` : l.join(''));
/** «por derrumbe y huaico»: qué cerró las vías de un departamento, de lo que más se repite a lo que menos, como lo escribe el MTC. ``cerradas``: las de capa-vias.js. */
export function porQueCerradas(cerradas, codigo) {
  const van = new Map();
  for (const { depto, que } of cerradas) if (depto === codigo && que) { const causa = que.split(', ')[0].toLowerCase(); van.set(causa, (van.get(causa) || 0) + 1); }
  return van.size ? `por ${juntas([...van].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], 'es')).map(([causa]) => causa))}` : '';
}

// --- El mapa de «Cómo amaneció» ---------------------------------------------------------------------------------------------

const SENALES = [['via', 'vía cerrada', 'Vía nacional cerrada (MTC)', ['transporte']], ['combustible', 'combustible', 'Emergencia de combustible (MINEM)', ['combustible']], ['agua', 'huaico o río', 'Aviso rojo de huaicos o de ríos (SENAMHI)', ['quebradas', 'rios']]];
/** ``null`` si ninguna de sus capas llegó: no es lo mismo que no haya. */
const enRojo = (capas, suyas, codigo) => (suyas.every((id) => capas[id].falta) ? null : suyas.some((id) => capas[id].deptos.get(codigo)?.rango === 3));
/** La vía cerrada va en su lugar (``ponCierres``); aquí, solo si el reporte la cuenta y no dice dónde. */
export const senalesDe = (capas, codigo) => SENALES.filter(([id, , , suyas]) => enRojo(capas, suyas, codigo) && !(id === 'via' && cierresDe(capas, codigo).length)).map(([id]) => id);
const delDia = (capas) => (capas.transporte.tarde ? `, reporte del ${capas.transporte.tarde}` : '');
/** En cuántos departamentos está cada uno. Lo que no llegó dice «s/d». */
export function leyendaIconos(capas) {
  const cuantos = (suyas) => { const son = Object.keys(DEP_NAMES).map((c) => enRojo(capas, suyas, c)); return son.every((x) => x === null) ? 's/d' : fmtNumber(son.filter(Boolean).length); };
  return html`<ul class="tb-leyenda-i" aria-label="Íconos del mapa, en cuántos departamentos">${SENALES.map(([id, nombre, entero, suyas]) => html`<li><span title="${entero}">${muestraSenal(id)}${nombre}: ${cuantos(suyas)}${id === 'via' ? delDia(capas) : ''}</span></li>`)}</ul>`;
}
/** De cerca y por distrito solo van las vías cerradas. */
export const leyendaCierres = (capas, depto) => html`<ul class="tb-leyenda-i" aria-label="Íconos del mapa"><li><span title="Vía nacional cerrada (MTC)">${muestraSenal('via')}vías cerradas: ${fmtNumber(cierresDe(capas, depto).length)}${delDia(capas)}</span></li></ul>`;
export const botonIconos = (m) => html`<button type="button" class="tb-btn" data-iconos aria-pressed="${String(m.iconos)}">Íconos</button>`;
