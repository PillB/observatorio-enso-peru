// «Alimentos y cosechas»: el sello de la página, lo de esta semana y la ficha del alimento que se está viendo. Solo dibujan.
import { DEP_NAMES } from '../../lib/departamentos.js';
import { html } from '../../lib/dom.js';
import { fmtNumber } from '../../lib/format.js';
import { chip, enlace } from '../piezas.js';
import { fechaCorta, sumaDias } from '../tiempo.js';
import { dice, esDelMes, quePeriodo } from './alimentos-periodos.js';
import { clave, diaDe, laVista, lista, pct, porUnidad, sinCosto, soles, toneladas, vigente } from './alimentos-modelo.js';

export const fuente = (doc, id) => doc.fuentes.find((f) => f.id === id);
export const deCuando = (doc, id, ahora) => { const f = fuente(doc, id); return html`${vigente(f, ahora) ? '' : chip('atrasado', 'Atrasado')} ${enlace(f.url, f.institucion)}, al ${fechaCorta(f.datosHasta)}`; };
export const SIN = html`<small>sin dato</small>`;
/** fmtNumber escribe «2» y no «2,0»: en una columna con decimales se repone. */
const enteroConDecimal = (r, decimales) => decimales > 0 && Number.isInteger(r);
/** Una flecha además del color: el sentido no depende de distinguir tonos. ``malo``: hacia dónde aprieta, 1 si es al subir. */
export function cambio(v, malo = 1, decimales = 0) {
  if (v === null || v === undefined) return SIN;
  const r = Number(v.toFixed(decimales)), dicho = enteroConDecimal(r, decimales) ? pct(r).replace('\u00a0%', ',0\u00a0%') : pct(v, decimales);
  if (!r) return html`<span>${decimales ? dicho : 'sin cambio'}</span>`;
  return html`<span class="${r * malo > 0 ? 'ali-aprieta' : 'ali-alivia'}"><span aria-hidden="true">${r > 0 ? '▲' : '▼'}</span> ${dicho}</span>`;
}
export const comparar = (vista, depto, texto) => html`<button type="button" class="tb-link" data-vista="${vista}" data-de="${depto}" title="Comparar en el mapa">${texto}</button>`;

/** Por qué pasó, con quién lo dice y cuándo. Si nadie lo ha dicho, se dice: el alimento que empuja o el lugar que envía menos no son la causa. */
export const motivoDe = ({ motivo: m } = {}) => (m ? html`<small class="ali-motivo"><b>Motivo:</b> ${m.texto} (${enlace(m.url, m.fuente)}, ${fechaCorta(m.fecha)})</small>` : html`<small class="ali-motivo">Motivo sin confirmar</small>`);

// --- El sello ----------------------------------------------------------------------------------------------------------------

/** El título de la página: el día del último precio y no el reloj de quien mira. La fuente da el día, no la hora. */
export const sello = (doc) => { const dia = fuente(doc, 'precio').datosHasta; return `Alimentos: reporte al ${fechaCorta(dia)} ${dia.slice(0, 4)}`; };
/** Debajo, hasta dónde llega cada fuente y quién no tiene dato. */
/** Si el archivo de los periodos no llegó, se ve el último mes y se dice: los botones pedirían otra cosa. */
const sinPeriodos = ({ per, suya }) => (per.falla && suya.periodo !== 'mes' ? html`<b class="ali-viejo">No llegaron los precios de otros periodos (${per.falla}): se ve el último mes.</b> ` : '');
export function titular(e) {
  const { doc, ahora } = e, callados = sinCosto(doc), al = (id) => diaDe(doc, id);
  return html`<p class="tb-nota ali-frase">${vigente(fuente(doc, 'precio'), ahora) ? html`<b>Precios al ${al('precio')}; hoy pueden ser otros.</b>` : html`<b class="ali-viejo">Precios al ${al('precio')}, sin actualizar desde entonces.</b>`} ${sinPeriodos(e)}<b>${quePeriodo(doc)}</b> Ingreso a Lima al ${al('lima')}. Producción al ${al('produccion')}, preliminar.${callados.length ? html` <b>Sin dato: ${lista(callados)}.</b>` : ''}</p>`;
}

// --- Esta semana ----------------------------------------------------------------------------------------------------------------

const MUEVEN = 3, QUIETO = 0.5;
const deSemana = (x) => html`${x.n} ${cambio(x.semana.cambio, 1, 1)}`;
const conComas = (l) => l.map((x, k) => html`${k ? '; ' : ''}${deSemana(x)}`);
/** Lo del mes son series oficiales; esto es lo último, y va aparte con sus propias fechas. */
export function estaSemana({ doc }) {
  const hasta = doc.semanaHasta ?? fuente(doc, 'precio').datosHasta, con = doc.alimentos.filter((x) => x.semana), orden = [...con].sort((a, b) => b.semana.cambio - a.semana.cambio);
  const suben = orden.filter((x) => x.semana.cambio >= QUIETO), bajan = orden.filter((x) => x.semana.cambio <= -QUIETO).reverse();
  const linea = (que, l) => (l.length ? html`<p><b>${que}</b> (${Math.min(MUEVEN, l.length)} de ${l.length}): ${conComas(l.slice(0, MUEVEN))}.</p>` : html`<p><b>${que}:</b> ninguno.</p>`);
  const hechos = doc.hechos.length ? html`<ul class="ali-lista">${doc.hechos.map((h) => html`<li>${h.texto} (${enlace(h.url, h.fuente)}, ${fechaCorta(h.fecha)})</li>`)}</ul>` : html`<p>Hechos de la semana: ninguno registrado todavía con fuente oficial.</p>`;
  return html`<h3>Esta semana, del ${fechaCorta(sumaDias(hasta, -6))} al ${fechaCorta(hasta)}</h3><div class="ali-dos">${linea('Lo que más subió', suben)}${linea('Lo que más bajó', bajan)}${hechos}</div>
    <p class="tb-nota">Precio al consumidor frente a los siete días anteriores. Este cuadro no cambia con el periodo que elija.</p>`;
}

// --- La ficha de un alimento ----------------------------------------------------------------------------------------------------

const partes = (l) => lista(l.map(([c, v]) => `${DEP_NAMES[c]} (${fmtNumber(Math.round(v))}\u00a0%)`));
/** El pescado solo tiene precio publicado en dos sitios, y se comparan los mismos mercados. */
export const enMercados = (x) => x.nota === 'mercados';
const donde = (doc, x) => (enMercados(x) ? 'Mercados de Lima y Callao; el año, solo Lima' : `La ciudad que queda en la mitad de las ${doc.ciudades} con precio`);
/** El precio de cada semana desde noviembre: si sube y ya bajó, un solo porcentaje no lo dice. */
const ALTO = 34, PASO = 26;
function camino(doc, x) {
  const van = doc.semanas?.[x.n]?.filter((v) => v !== null) ?? [];
  if (van.length < 3) return '';
  const min = Math.min(...van), max = Math.max(...van), y = (v) => (max === min ? ALTO / 2 : ALTO - 4 - (ALTO - 8) * (v - min) / (max - min)), puntos = van.map((v, k) => `${4 + k * PASO},${y(v).toFixed(1)}`);
  return html`<figure class="ali-camino" data-explica="alimentos:camino-${clave(x.n)}"><svg viewBox="0 0 ${8 + (van.length - 1) * PASO} ${ALTO}" role="img" aria-label="Precio por semana desde noviembre: de ${soles(van[0])} a ${soles(van.at(-1))}"><polyline points="${puntos.join(' ')}" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="${puntos.at(-1).split(',')[0]}" cy="${puntos.at(-1).split(',')[1]}" r="3" fill="currentColor"/></svg><figcaption>Por semana desde noviembre: ${soles(van[0])} a ${soles(van.at(-1))}</figcaption></figure>`;
}
function dePrecio(doc, x) {
  return html`<p class="ali-grande">${x.precio === null ? SIN : html`<b>${soles(x.precio)}</b> ${porUnidad(x.n)}`}</p><p>${deMayus(dice(doc).enEl)}: ${cambio(x.mes, 1, x.mueve ? 1 : 0)}. En un año: ${cambio(x.anual)}.</p>${x.mayor ? html`<p>Al por mayor en Lima, al ${fechaCorta(doc.mayorHasta)}: <b>${soles(x.mayor.precio)}</b>, ${cambio(x.mayor.cambio)} ${esDelMes(doc) ? 'en cuatro semanas' : dice(doc).enEl}.</p>` : ''}${camino(doc, x)}<p class="tb-nota">${donde(doc, x)}.</p>`;
}
const deMayus = (s) => s[0].toUpperCase() + s.slice(1);
const enQueDias = (doc) => (esDelMes(doc) ? 'en diciembre' : dice(doc).id === 'hoy' ? `el ${diaDe(doc, 'lima')}` : `en 7 días, al ${diaDe(doc, 'lima')}`);
const deVolumen = (doc, { lima: l }) => (l ? html`<p class="ali-grande"><b>${toneladas(l.toneladas)}</b> ${enQueDias(doc)}</p><p>${dice(doc).id === 'hoy' ? 'Frente al mismo día de la semana anterior' : deMayus(dice(doc).frente)}: ${cambio(l.mes, -1)}. En un año: ${cambio(l.anual, -1)}.</p><p class="tb-nota">Llegar menos a Lima no prueba que falte: puede venderse en otro lugar.</p>` : html`<p>La fuente no publica cuánto llega de este alimento.</p>`);
const deOrigen = ({ lima: l }) => (l?.origen.length ? html`<p>${partes(l.origen)} de lo que llegó a Lima en diciembre.</p><p class="tb-nota">La fuente trae los seis alimentos principales de cada departamento: puede faltar alguno.</p>` : html`<p>Sin origen publicado.</p>`);
const deProduccion = ({ produccion: p }) => (p ? html`<p>${cambio(p.cambio, -1)} frente al año anterior, de enero a octubre.</p><p>Los que más producen: ${partes(p.principales)}.</p>` : html`<p>Sin producción publicada para este alimento.</p>`);

/** El alimento que pinta el mapa. Con el costo general en el mapa, el que más subió. */
export const elAlimento = ({ doc, elegida, ficha }) => doc.alimentos.find((x) => x.n === (ficha || laVista(doc, elegida).alimento)) ?? doc.alimentos[0];
export function fichaDeAlimento(e) {
  const { doc, ahora } = e, x = elAlimento(e), bloque = (que, dentro, id) => html`<section class="tb-panel ali-ficha"><h3>${que}</h3>${dentro}<p class="tb-pie">${deCuando(doc, id, ahora)}</p></section>`;
  const precioDe = { mercados: 'pescado', nov18: 'carnes' }[x.nota] ?? 'precio';
  return html`<header class="ali-cab"><h2 tabindex="-1">${x.n}</h2><label>Alimento <select name="alimento">${doc.alimentos.map((y) => html`<option value="${y.n}" ${y === x ? html`selected` : ''}>${y.n}</option>`)}</select></label>${motivoDe(x)}</header>
    <div class="ali-fichas ali-cuatro">${bloque('Precio al consumidor', dePrecio(doc, x), precioDe)}${bloque('Cuánto llega a Lima', deVolumen(doc, x), 'lima')}${bloque('De dónde llega', deOrigen(x), 'lima')}${bloque('Producción', deProduccion(x), 'produccion')}</div>`;
}
