// Los mandos de un mapa que se acerca y lo que se sabe del lugar que muestra. El mapa se toca, y las dos listas hacen lo mismo con el
// teclado. Cada paso dice hasta dónde llega el dato: uno que su fuente da por departamento no cambia al acercarse.
import { DEP_NAMES } from '../lib/departamentos.js';
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { enlace } from './piezas.js';
import { pinesDe } from './donde.js';
import { dibujaPines, dicho, mapaPais } from './mapa.js';
import { dibujaCerca, dibujaDepto, LETRAS, manzanasEn, sitiosEn } from './zoom-dibujo.js';
import { alcance, distritoDe, distritosDe, enVista, marcoDe, ubica, valorDe } from './zoom-niveles.js';

const n = (k, uno, varios) => `${fmtNumber(k)} ${k === 1 ? uno : varios}`;
const opcion = (valor, texto, puesto) => html`<option value="${valor}" ${valor === puesto ? html`selected` : ''}>${texto}</option>`;
const DEPTOS = Object.entries(DEP_NAMES).sort((a, b) => a[1].localeCompare(b[1], 'es'));
const eligeDepto = (e) => html`<label><span class="visually-hidden">Acercar el mapa a un departamento</span><select name="zoom-depto">${opcion('pais', e.depto ? 'Todo el Perú' : 'Acercar a…', e.depto || 'pais')}${DEPTOS.map(([c, nombre]) => opcion(c, nombre, e.depto))}</select></label>`;
function eligeDistrito(e, capitales) {
  const suyos = distritosDe(capitales, e.depto), provincias = [...new Set(suyos.map((d) => d.provincia))];
  return html`<label><span class="visually-hidden">Acercar el mapa a un distrito</span><select name="zoom-distrito" ${suyos.length ? '' : html`disabled`}>${opcion(e.depto, 'Distrito…', e.distrito || e.depto)}${provincias.map((p) => html`<optgroup label="${p}">${suyos.filter((d) => d.provincia === p).map((d) => opcion(d.codigo, d.nombre, e.distrito))}</optgroup>`)}</select></label>`;
}
const boton = (ir, texto, mas = '') => html`<button type="button" class="tb-btn" data-zoom-ir="${ir}" ${mas}>${texto}</button>`;
function botonCiudad(e, capitales) {
  const d = distritoDe(capitales, e.distrito);
  return d ? boton(`${e.distrito}${e.ciudad ? '' : '+'}`, d.capital && d.capital !== d.nombre ? `Ciudad: ${d.capital}` : 'Ver la ciudad', html`aria-pressed="${String(e.ciudad)}"`) : '';
}
/** Perú › departamento › distrito › ciudad. Con el país entero es una sola lista, sobre el mar: no le quita alto al mapa. */
export function mandos(e, capitales) {
  if (!e.depto) return html`<div class="tb-zoom-mandos tb-zoom-pais">${eligeDepto(e)}</div>`;
  return html`<div class="tb-zoom-mandos" role="group" aria-label="Acercar y alejar el mapa">${boton('atras', '← Alejar')}${eligeDepto(e)}${eligeDistrito(e, capitales)}${botonCiudad(e, capitales)}</div>`;
}

/** Los del mapa de «Cómo amaneció», que ya tiene su botón para volver al país y su lista de departamentos. */
export const mandosDeDistrito = (e, capitales) => html`<span class="tb-zoom-mandos" data-zoom-mapa="principal">${e.distrito ? boton('atras', `← ${e.ciudad ? distritoDe(capitales, e.distrito)?.nombre || 'El distrito' : DEP_NAMES[e.depto]}`) : ''}${eligeDistrito(e, capitales)}${botonCiudad(e, capitales)}</span>`;

// --- El dibujo --------------------------------------------------------------------------------------------------------------

const espera = (texto) => html`<p class="tb-vacio" role="status">${texto}</p>`;
/** Lo que falta para dibujar lo que se pidió; vacío si está todo. */
function faltaDibujo(e, { pais, distritos, capitales }, falla) {
  const hay = pais && (!e.depto || distritos[e.depto]) && (!e.distrito || capitales);
  return hay ? '' : falla ? 'El mapa no llegó. Se vuelve a pedir en un minuto; lo escrito no depende de él.' : 'Cargando el mapa…';
}
export const ubicados = (lugares, geo, estaciones) => (geo.pais ? lugares.map((x) => ubica(x, geo, estaciones)).filter(Boolean) : []);
/** El país con un pin por lugar o, si no caben, por departamento: los mismos que el mapa de «Cómo amaneció». */
function delPais({ capa, lugares = [], porValor = false }, pais, estaciones) {
  const pines = lugares.length ? pinesDe({ lugares: lugares.map((x) => ({ ...x, valor: x.valor ?? 1 })), porValor }, pais, estaciones) : [];
  return mapaPais(capa, pais, pines.length ? dibujaPines(pines, 'zoom', pais.width, porValor) : '');
}
/** ``pais``: el dibujo del país de quien lo pide, con lo suyo encima; si no da uno, va el de siempre con los lugares de la lista. */
export function dibujo(e, suya, geo, lugares, { falla = false, estaciones = null } = {}) {
  const { capa, pais } = suya, falta = faltaDibujo(e, geo, falla);
  if (!e.depto && pais) return pais;
  if (falta) return espera(falta);
  if (!e.depto) return delPais(suya, geo.pais, estaciones);
  return (e.distrito ? dibujaCerca : dibujaDepto)(e, capa, geo, enVista(lugares, e));
}

// --- Lo que se sabe ahí -----------------------------------------------------------------------------------------------------

const LLEGA = { departamento: ' Este dato llega hasta el departamento: sus distritos llevan el mismo color.', provincia: ' Este dato llega hasta la provincia.' };
const DE = { provincia: 'Es el dato de toda la provincia.', departamento: 'Es el dato de todo el departamento: su fuente no lo da por distrito.' };
/** De dónde sale el dato de un distrito y, si no es de todo el departamento, cuál es el del departamento. */
function delDistrito(e, capa, de) {
  const todo = de !== 'departamento' && capa.deptos.get(e.depto);
  return ` ${DE[de] || ''}${todo ? ` Todo ${DEP_NAMES[e.depto]}: ${dicho('', todo).slice(2)}.` : ''}`;
}
/** El valor del lugar, y el del departamento si no es el mismo. */
function valores(e, capa) {
  if (capa.sinColor) return '';
  const x = valorDe(capa, e), suyo = (x ? dicho('', x.v).slice(2) : 'sin dato') || 'sin aviso';
  return html`<p><b>${capa.titulo}:</b> ${suyo}.${e.distrito ? delDistrito(e, capa, x?.de) : LLEGA[alcance(capa)] || ''}</p>`;
}
const LISTADOS = 8;
/** Hasta dónde se sabe el lugar de un renglón; vacío si su punto es exacto. */
const sabido = (x) => (x.amplio ? 'no dice el distrito' : x.exacto ? '' : x.codigo.length === 2 ? 'dato del departamento' : 'lugar aproximado');
const uno = (x) => html`<li>${x.nombre ? html`<b>${x.nombre}</b>${x.que ? ': ' : ''}` : ''}${x.que}${sabido(x) ? html` <small>(${sabido(x)})</small>` : ''}${x.enlace ? html` ${enlace(x.enlace, x.quien)}` : ''}</li>`;
function lista(e, lugares) {
  const van = enVista(lugares, e), mas = van.length - LISTADOS;
  if (!lugares.length) return '';
  if (!van.length) return html`<p>De la lista, nada en este lugar.</p>`;
  return html`<ul class="tb-zoom-lista">${van.slice(0, LISTADOS).map(uno)}</ul>${mas > 0 ? html`<p class="tb-nota">Y ${fmtNumber(mas)} más${e.distrito ? '' : ': acérquese a un distrito para verlos'}.</p>` : ''}`;
}
const LEYENDA_LETRAS = LETRAS.map(([l, que]) => `${l} ${que}`).join(', ');
/** Qué hay en la ciudad. Sin sitios no quiere decir que no haya hospitales: OpenStreetMap puede no tenerlos. */
export function deLaCiudad(e, geo) {
  const m = marcoDe(e, geo), sitios = geo.sitios?.[e.depto];
  if (!sitios) return html`<p class="tb-nota">${geo.faltan?.has(`sitios-${e.depto}`) ? 'No llegaron los hospitales y otros sitios.' : 'Cargando hospitales y otros sitios…'}</p>`;
  const { van, callan } = sitiosEn(sitios, m, geo.pais);
  return html`<p class="tb-nota">${van.length ? `Con letra, ${n(van.length, 'sitio', 'sitios')}: ${LEYENDA_LETRAS}.${callan ? ` ${n(callan, 'más no cabe', 'más no caben')}.` : ''}` : 'OpenStreetMap no tiene aquí hospitales, comisarías ni mercados: puede haber y no estar anotados.'} Sin calles: el Tablero solo tiene las de cada desvío. ${enlace('https://www.openstreetmap.org/copyright', '© colaboradores de OpenStreetMap')} (ODbL), ${geo.fechaSitios || ''}.</p>`;
}
function deCerca(e, geo) {
  const d = distritoDe(geo.capitales, e.distrito), manzanas = manzanasEn(geo.manzanas, marcoDe(e, geo), geo.pais).length;
  return html`${manzanas ? html`<p class="tb-nota"><i class="tb-m-manzana"></i> ${n(manzanas, 'manzana', 'manzanas')} en riesgo alto o muy alto ante El Niño, según el CENEPRED. Solo evaluó partes de Piura, Tumbes y Lambayeque.</p>` : ''}${e.ciudad ? deLaCiudad(e, geo) : ''}
    ${d.aprox ? html`<p class="tb-nota">El punto de ${d.capital ? 'la capital' : 'este distrito'} es aproximado.</p>` : ''}`;
}
const HASTA = { distrito: 'el distrito', provincia: 'la provincia', departamento: 'el departamento' };
const titulo = (e, capitales) => {
  const d = distritoDe(capitales, e.distrito);
  if (!d) return DEP_NAMES[e.depto];
  return `${e.ciudad ? `Ciudad de ${d.capital || d.nombre}` : d.nombre}, ${[...new Set([d.provincia, DEP_NAMES[e.depto]])].filter(Boolean).join(', ')}`;
};
const aclara = (capa) => (capa.aclara ? html`<p class="tb-nota">${capa.aclara}</p>` : '');
const delPaisEntero = (capa) => html`${aclara(capa)}<p class="tb-nota" data-desde="1">Toque un departamento, o elíjalo en la lista, para acercarse a sus distritos y sus ciudades.${capa.sinColor ? '' : ` Este dato llega hasta ${HASTA[alcance(capa)]}.`}</p>`;
/** El texto de debajo del mapa. ``invita``: con el país entero, cómo acercarse. ``abre``: el botón de quien tiene más que decir de ese departamento. */
export function ficha(e, { capa, abre }, geo, lugares, invita = false) {
  if (!e.depto) return invita ? delPaisEntero(capa) : '';
  const cerca = e.distrito && geo.capitales && geo.pais && geo.distritos[e.depto];
  return html`<h4>${titulo(e, geo.capitales)}</h4>${aclara(capa)}${valores(e, capa)}${lista(e, lugares)}${cerca ? deCerca(e, geo) : ''}${abre ? html`<p>${abre(e.depto)}</p>` : ''}`;
}
/** Qué capa se ve, si hay más de una. */
export const eligeCapa = (capas, puesta) => (capas.length > 1 ? html`<div class="tb-capas tb-zoom-capas" role="group" aria-label="Qué muestra el mapa">${capas.map(({ capa }, k) => html`<button type="button" class="tb-capa" data-zoom-capa="${k}" aria-pressed="${String(k === puesta)}">${capa.titulo}</button>`)}</div>` : '');
