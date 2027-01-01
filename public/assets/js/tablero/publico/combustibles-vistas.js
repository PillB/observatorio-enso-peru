// Las tres secciones de «Combustibles»: la mayor alza de cada uno, el mapa y su evolución. Solo dibujan: las cuentas están en combustibles-modelo.js.
import { DEP_NAMES } from '../../lib/departamentos.js';
import { html } from '../../lib/dom.js';
import { mapaPais } from '../mapa.js';
import { fechaCorta } from '../tiempo.js';
import { lista, pct, precio, soles } from './alimentos-modelo.js';
import { PRODUCTOS } from './combustibles-documento.js';
import { linea } from './combustibles-linea.js';
import { baseDe, cambios, capaPais, conteoQueFalta, corteDe, CORTES, CORTES_PRECIO, cambioDe, DICE, enLugar, lapso, NIVELES, NOMBRE, precioDe, serieDe, sinDato, tarjetas, TODOS, TONO, TRAMOS, UNIDAD } from './combustibles-modelo.js';
import { cambio, cuadro, deCuando, deptos, elige, varia } from './combustibles-piezas.js';

const minuscula = (q) => (/^G[LN]/.test(NOMBRE[q]) && q !== 'gnv' ? NOMBRE[q] : NOMBRE[q][0].toLowerCase() + NOMBRE[q].slice(1));

// --- La mayor alza de cada combustible -------------------------------------------------------------------------------------------

const sube = (x) => x !== null && x.v > 0;
function elPais(doc, q, periodo) {
  const x = cambioDe(doc, q, 'PE', periodo);
  const pais = precioDe(doc, q, 'PE');
  return !pais ? 'País: sin dato.' : html`País: ${soles(pais.v)}${x ? html`, ${cambio(x.v)}` : ''}.`;
}
/** Cuántos suben entre los que se pueden comparar: un alza de un solo lugar no es la de todo el país. */
function cuantos(doc, q, periodo) {
  const l = cambios(doc, q, periodo), n = l.filter((x) => x.v >= CORTES[periodo][0]).length;
  return `${n === 1 ? 'Sube' : 'Suben'} ${n} de ${l.length} departamentos con dato.`;
}
const donde = (x) => html`<button type="button" class="tb-link" data-producto="${x.q}" data-de="${x.c}" title="Ver en el mapa">${DEP_NAMES[x.c]}</button>: de ${soles(x.de)} a ${soles(x.a)}.`;
function tarjeta({ q, alto }, { doc, periodo, pide }) {
  const hay = sube(alto);
  return html`<li class="tb-tema com-tarjeta${pide.q === q ? ' com-puesta' : ''}"><h3><button type="button" class="tb-link" data-producto="${q}" data-de="${hay ? alto.c : ''}" title="Ver en el mapa">${NOMBRE[q]}</button> <button type="button" class="tb-i" data-explica="combustibles:tipo-${q}" aria-label="Nota: ${NOMBRE[q]}">i</button></h3>
    <b class="com-cifra">${hay ? html`${cambio(alto.v)}<small>vs. ${fechaCorta(baseDe(doc, periodo))}</small>` : 'Sin alza'}</b><p>${hay ? donde(alto) : 'Ningún departamento subió.'} ${elPais(doc, q, periodo)} ${cuantos(doc, q, periodo)}</p></li>`;
}
function alzas(e, visibles) {
  const { doc, periodo, ahora } = e, { son, pie } = visibles('tipos', tarjetas(doc, periodo).map((x) => ({ ...x, titulo: NOMBRE[x.q], gravedad: 1 })));
  return {
    junto: html`<span class="tb-nota" data-desde="1">${lapso(doc, periodo)}<span data-desde="2">; al tocar uno, el mapa lo muestra</span></span>`,
    cuerpo: html`<ul class="tb-temas">${son.map((x) => tarjeta(x, e))}</ul>${pie}<p class="tb-nota" data-desde="1">${deCuando(doc, 'precios', ahora)}. ${conteoQueFalta(doc, periodo)}</p>`,
    resumen: () => son.filter((x) => sube(x.alto)).map((x) => [pct(x.alto.v, 1), `${minuscula(x.q)} en ${DEP_NAMES[x.alto.c]}`, true]),
  };
}

// --- El mapa ---------------------------------------------------------------------------------------------------------------------

const enTexto = (v) => `${String(v).replace('.', ',')}\u00a0%`;
const deCortes = ([a, b, c]) => [`menos de ${enTexto(a)}`, `${enTexto(a)} a ${enTexto(b)}`, `${enTexto(b)} a ${enTexto(c)}`, `${enTexto(c)} o más`];
export const tonosDe = ({ q, medida, periodo }) => (medida === 'precio' && q !== TODOS ? ['Igual o más barato que el país', ...deCortes(CORTES_PRECIO).filter((_, k) => k).map((t) => `${t} más caro`)] : deCortes(CORTES[periodo]).map((t, k) => `${NIVELES[k]}: ${t}`));
const muestra = (clase, texto) => html`<li><span><i class="${clase}"></i>${texto}</span></li>`;
const leyenda = (pide) => html`<ul class="tb-leyenda-m" aria-label="Leyenda del mapa">${tonosDe(pide).map((t, k) => muestra(`tb-m-t${TONO[k]}`, t)).reverse()}${muestra('tb-m-sd', 'Sin dato')}</ul>`;
/** El título de la sección no cambia; lo elegido se dice aquí. */
function queMuestra({ doc, pide }) {
  const { q, medida, periodo } = pide;
  if (q === TODOS) return html`<b>El combustible que más subió en cada departamento.</b> Cambio en %, ${lapso(doc, periodo)}. <span data-desde="2">Los demás salen al pasar el puntero.</span>`;
  if (medida === 'precio') {
    const pais = precioDe(doc, q, 'PE');
    return html`<b>${NOMBRE[q]}.</b> Soles por ${UNIDAD[q]}, al ${fechaCorta(corteDe(doc))}. <span data-desde="2">${pais ? `El color compara con el país: ${soles(pais.v)}.` : 'Sin precio del país no hay color; los precios siguen en el cuadro.'}</span>`;
  }
  return html`<b>${NOMBRE[q]}.</b> Cambio en %, ${lapso(doc, periodo)}.`;
}
const MEDIDAS = [['cambio', 'Cambio'], ['precio', 'Precio']];
const elPorque = (doc) => `Lo registran menos de ${doc.minimo} establecimientos: con tan pocos, la mediana sería casi el precio de uno. OSINERGMIN no dice por qué son tan pocos.`;
/** Quién no tiene color y por qué: un departamento que se calla no es uno tranquilo. */
export function faltan({ doc, pide: { q } }) {
  const l = q === TODOS ? [] : sinDato(doc, q);
  return l.length ? html`<details class="com-porque"><summary>Sin dato en ${l.length} ${l.length === 1 ? 'departamento' : 'departamentos'}. Ver cuáles y por qué</summary><p>${lista(l.map((c) => DEP_NAMES[c]))}. ${elPorque(doc)}</p></details>` : '';
}
function mapa(e) {
  const { doc, geo, pide, depto } = e, c = capaPais(doc, pide, depto), alto = enLugar(doc, depto, pide.periodo)[0];
  const dibujo = geo.pais ? mapaPais(c, geo.pais) : html`<p class="tb-vacio">${geo.falla ? `No llegó el mapa (${geo.falla}). Las tablas están completas.` : 'Cargando el mapa…'}</p>`;
  return {
    junto: html`<span class="com-mandos">${elige('Ver', 'producto', [[TODOS, 'La mayor alza'], ...PRODUCTOS.map((q) => [q, NOMBRE[q]])], pide.q)}${pide.q === TODOS ? '' : elige('Medida', 'medida', MEDIDAS, pide.medida)}</span>`,
    cuerpo: html`<p class="tb-nota com-que" data-desde="1">${queMuestra(e)}</p><div class="tb-mapa-caja">${dibujo}</div>${leyenda(pide)}<p class="tb-nota" data-desde="1">Cortes propios, no un nivel oficial. ${pide.q === TODOS ? html`<span data-desde="3">Sin color: ningún combustible con dato.</span>` : ''}</p>${faltan(e)}`,
    resumen: () => (alto ? [[DEP_NAMES[depto], `${pct(alto.v, 1)}, ${minuscula(alto.q)}`]] : []),
  };
}

// --- La evolución -----------------------------------------------------------------------------------------------------------------

/** El combustible de la línea: el del mapa o, con todos a la vez, el que más subió en ese departamento. */
export const productoDe = ({ doc, depto, pide }) => (pide.q === TODOS ? enLugar(doc, depto, pide.periodo)[0]?.q ?? 'regular' : pide.q);
/** La del departamento, si tiene algún dato, y la del país. */
export function lineasDe(e) {
  const { doc, depto, tramo } = e, q = productoDe(e), suya = serieDe(doc, q, depto, tramo), hay = suya.some(([, v]) => v !== null);
  return [...(hay ? [{ nombre: DEP_NAMES[depto], puntos: suya }] : []), { nombre: 'Perú', puntos: serieDe(doc, q, 'PE', tramo) }];
}
function hueco({ doc, depto }, series) {
  if (series.length < 2) return html`<p class="tb-nota" data-desde="1"><b>Sin dato en ${DEP_NAMES[depto]}.</b> ${elPorque(doc)}</p>`;
  const n = series[0].puntos.filter(([, v]) => v === null).length;
  return n ? html`<p class="tb-nota" data-desde="1"><b>Faltan ${n} de ${series[0].puntos.length} fechas en ${DEP_NAMES[depto]}.</b> ${elPorque(doc)}</p>` : '';
}
const NOTA = { mes: 'Un precio vale hasta que se declara otro, 30 días como máximo.', anio: 'Desde febrero: la cuenta mira 30 días atrás y el registro empieza en enero. Diario desde el 25 de noviembre.' };
function tablaDe(e, series) {
  const [a, pais] = series.length < 2 ? [null, series[0]] : series, propia = a ?? pais;
  const filas = propia.puntos.map(([f, v], k) => ({ celdas: [fechaCorta(f), v === null ? 'sin dato' : precio(v), k ? cambio(varia(v, propia.puntos[k - 1][1])) : '', precio(pais.puntos[k][1])] })).reverse();
  return html`<details class="com-porque"><summary>Ver la tabla, fecha por fecha</summary>${cuadro({ id: 'fechas', nombre: 'Precio por fecha', cab: [['Fecha'], [propia.nombre, `S/ por ${UNIDAD[productoDe(e)]}`], ['Cambio', 'frente a la fecha anterior'], ['Perú']], filas })}</details>`;
}
function evolucion(e) {
  const q = productoDe(e), series = lineasDe(e), fin = precioDe(e.doc, q, e.depto);
  return {
    junto: html`<span class="com-mandos">${elige('Lugar', 'depto', deptos(), e.depto)}${elige('Fechas', 'tramo', Object.entries(TRAMOS), e.tramo)}</span>`,
    cuerpo: html`<p class="tb-nota com-que" data-desde="1"><b>${NOMBRE[q]}.</b> Soles por ${UNIDAD[q]}, mediana de los establecimientos.</p>${linea('precio', series, `Precio de ${minuscula(q)} por fecha`)}${hueco(e, series)}<p class="tb-nota" data-desde="2">${NOTA[e.tramo]}</p>${tablaDe(e, series)}`,
    resumen: () => [[fin ? soles(fin.v) : 'Sin dato', `${minuscula(q)} en ${DEP_NAMES[e.depto]}`]],
  };
}

/** Las tres secciones, como las pide la vista de la persona (docs/tablero/subpestanas.md). */
export const secciones = (e, visibles) => ({ 'com-alzas': alzas(e, visibles), 'com-mapa': mapa(e), 'com-evolucion': evolucion(e) });

/** Lo primero que se lee: de cuándo son los precios. */
export function titular({ doc, pide, ahora }) {
  return html`<p class="tb-nota com-frase" data-desde="1">${deCuando(doc, 'precios', ahora)}. <b>Se muestra el cambio ${DICE[pide.periodo]}, ${lapso(doc, pide.periodo)}.</b> <span data-desde="3">Son precios declarados.</span> Emergencias del MINEM y precio por provincia: <a href="#/publico/combustible">Combustible</a>.</p>`;
}
