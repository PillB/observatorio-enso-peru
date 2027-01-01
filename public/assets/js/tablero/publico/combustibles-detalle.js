// Debajo de las tres secciones de «Combustibles»: un departamento de cerca y los cuadros de apoyo, cada uno con su fuente y su fecha.
import { DEP_NAMES } from '../../lib/departamentos.js';
import { html } from '../../lib/dom.js';
import { fmtNumber } from '../../lib/format.js';
import { PROVINCIA } from '../lugares-peru.js';
import { mapaDepto } from '../mapa.js';
import { enlace } from '../piezas.js';
import { fechaConAno, fechaCorta } from '../tiempo.js';
import { lista, precio } from './alimentos-modelo.js';
import { PRODUCTOS } from './combustibles-documento.js';
import { linea } from './combustibles-linea.js';
import { baseDe, cambioDe, capaDepto, contraElPais, corteDe, DEPTOS, DICE, lapso, MIN_TITULAR, NOMBRE, precioDe, provincias, sinDato, UNIDAD } from './combustibles-modelo.js';
import { cambio, cuadro, deCuando, deptos, elige, SIN, varia } from './combustibles-piezas.js';
import { productoDe } from './combustibles-vistas.js';

const PLAZOS = [['hoy', 'Un día'], ['semana', 'Una semana'], ['mes', 'Cuatro semanas'], ['temporada', 'Desde noviembre']];
const cabeceras = (doc) => PLAZOS.map(([id, nombre]) => [nombre, `desde el ${fechaCorta(baseDe(doc, id))}`]);
const susCambios = (doc, q, c) => PLAZOS.map(([id]) => cambio(cambioDe(doc, q, c, id)?.v));
const panel = (id, que, pie, dentro) => html`<section class="tb-panel com-ficha" aria-labelledby="com-h-${id}"><h3 id="com-h-${id}">${que}</h3>${dentro}<p class="tb-pie" data-desde="1">${pie}</p></section>`;

// --- Un departamento ---------------------------------------------------------------------------------------------------------------

function susPrecios(doc, c) {
  const filas = PRODUCTOS.map((q) => { const x = precioDe(doc, q, c); return { celdas: x ? [NOMBRE[q], precio(x.v), ...susCambios(doc, q, c), cambio(contraElPais(doc, q, c)), fmtNumber(x.n)] : [NOMBRE[q], SIN, ...PLAZOS.map(() => SIN), SIN, `menos de ${doc.minimo}`] }; });
  return cuadro({ id: 'depto', nombre: `Precios de ${DEP_NAMES[c]}`, cab: [['Combustible'], ['Precio', 'soles'], ...cabeceras(doc), ['Frente al país'], ['Establecimientos', 'con precio']], filas });
}
function susProvincias(e) {
  const { doc, geo, depto, pide } = e, q = productoDe(e), l = provincias(doc, q, depto, pide.periodo), bordes = geo.distritos[depto];
  if (pide.periodo === 'temporada') return html`<p data-desde="1">Por provincia hay dato desde el 2 de diciembre. Elija otro periodo arriba.</p>`;
  if (!l.length) return html`<p data-desde="1">Ninguna provincia con ${doc.minimo} establecimientos o más en las dos fechas.</p>`;
  return html`<div class="com-dos">${bordes ? html`<div class="tb-mapa-caja">${mapaDepto(capaDepto(doc, q, depto, pide.periodo), depto, bordes)}</div>` : html`<p>${geo.faltan.has(depto) ? 'No llegó el mapa de sus provincias. La tabla está completa.' : 'Cargando el mapa…'}</p>`}
    ${cuadro({ id: 'provincias', nombre: `Provincias de ${DEP_NAMES[depto]}`, cab: [['Provincia'], ['Cambio', DICE[pide.periodo]], ['Establecimientos']], filas: l.map((x) => ({ celdas: [PROVINCIA[x.c] ?? x.c, cambio(x.v), fmtNumber(x.n)] })) })}</div>`;
}
export function departamento(e) {
  const { doc, depto, ahora, pide } = e, q = productoDe(e);
  return html`<header class="com-cab"><h2 tabindex="-1">Precios por departamento</h2>${elige('Departamento', 'depto', deptos(), depto)}</header>
    <div class="com-fichas">${panel('precios', 'Todos los combustibles', html`${deCuando(doc, 'precios', ahora)}. Soles por galón; GNV, por metro cúbico; gas, por balón de 10\u00a0kg`, susPrecios(doc, depto))}
    ${panel('provincias', 'Cambio por provincia', html`<b>${NOMBRE[q]}</b>, ${lapso(doc, pide.periodo)}. Con trama: sin dato. <span data-desde="2">El precio de cada provincia está en <a href="#/publico/combustible">Combustible</a></span>`, susProvincias(e))}</div>`;
}

// --- Los cuadros --------------------------------------------------------------------------------------------------------------------

function todosLosCambios({ doc, filtros, ahora }) {
  const filas = DEPTOS.flatMap((c) => PRODUCTOS.filter((q) => precioDe(doc, q, c)).map((q) => ({ producto: q, departamento: c, celdas: [DEP_NAMES[c], NOMBRE[q], precio(precioDe(doc, q, c).v), ...susCambios(doc, q, c), cambio(contraElPais(doc, q, c))] })));
  const falta = PRODUCTOS.map((q) => [q, sinDato(doc, q)]).filter(([, l]) => l.length), dice = ([q, l]) => (l.length > 12 ? `${NOMBRE[q]}: solo hay en ${lista(DEPTOS.filter((c) => !l.includes(c)).map((c) => DEP_NAMES[c]))}` : `${NOMBRE[q]}: ${lista(l.map((c) => DEP_NAMES[c]))}`);
  return panel('cambios', 'Cambio de precio por departamento', html`${deCuando(doc, 'precios', ahora)}. <b>Sin dato</b>, por tener menos de ${doc.minimo} establecimientos: ${falta.map(dice).join('. ')}`,
    cuadro({ id: 'cambios', nombre: 'Cambio de precio por departamento', cab: [['Departamento'], ['Combustible'], ['Precio', 'soles'], ...cabeceras(doc), ['Frente al país']], filas, filtros: ['producto', 'departamento'], puestos: filtros.cambios }));
}
const previos = (x) => ['semana', 'mes', 'anio'].map((k) => cambio(varia(x.precio, x[k])));
function enPlanta({ doc, filtros, ahora }) {
  const { filas: l, desde } = doc.planta, filas = l.map((x) => ({ producto: x.producto, departamento: x.departamento, celdas: [x.planta, NOMBRE[x.producto], precio(x.precio), ...previos(x)] }));
  return panel('planta', 'Precio mayorista en planta', html`${deCuando(doc, 'planta', ahora)}; lista vigente desde el ${fechaCorta(desde)}. Con impuestos, soles por galón; el GLP, por kilo. <span data-desde="2">No es lo que paga el público</span>`,
    cuadro({ id: 'planta', nombre: 'Precio mayorista en planta', cab: [['Planta'], ['Combustible'], ['Precio', 'soles'], ['Semana'], ['Cuatro semanas'], ['Año']], filas, filtros: ['producto', 'departamento'], puestos: filtros.planta }));
}
const cifra = (v, dec, unidad = '') => (v === null ? SIN : `${fmtNumber(v, dec)}${unidad}`);
function abastecimiento({ doc, ahora }) {
  const filas = doc.abastecimiento.filas.map((x) => ({ celdas: [NOMBRE[x.producto], cifra(x.demanda, 0), cambio(varia(x.demanda, x.demandaAntes)), cifra(x.importado, 0, '\u00a0%'), cifra(x.dias, 1), cifra(x.usual, 1)] }));
  return panel('abastecimiento', 'Demanda y existencias en refinerías', html`Demanda: ${deCuando(doc, 'boletin', ahora)}. Días: ${deCuando(doc, 'existencias', ahora)}<span data-desde="2">; cuántos días de venta del país cubre lo terminado en refinerías. No cuenta plantas ni grifos</span>`,
    cuadro({ id: 'abastecimiento', nombre: 'Demanda y existencias en refinerías', cab: [['Combustible'], ['Demanda', 'miles de barriles por día'], ['Cuatro semanas'], ['Importado', 'de la oferta'], ['Días'], ['Usual', 'mediana de dos años']], filas }));
}
function referencia({ doc, filtros, ahora }) {
  const filas = doc.referencia.filas.map((x) => ({ producto: x.producto, departamento: x.departamento, celdas: [DEP_NAMES[x.departamento], NOMBRE[x.producto], precio(x.precio), ...previos(x)] }));
  return panel('referencia', 'Referencia histórica: promedio semanal', html`${deCuando(doc, 'referencia', ahora)}<span data-desde="3">. Es un promedio y arriba va la mediana: no se restan entre sí</span>`,
    cuadro({ id: 'referencia', nombre: 'Referencia histórica: promedio semanal', cab: [['Departamento'], ['Combustible'], ['Precio', 'soles'], ['Semana'], ['Cuatro semanas'], ['Año']], filas, filtros: ['producto', 'departamento'], puestos: filtros.referencia }));
}

// --- La cotización internacional ------------------------------------------------------------------------------------------------------

/** Aporta si acierta el sentido bastante más que la propia inercia del precio y explica una parte útil del cambio. */
export function aporta({ acierta, propio, r2con, r2propio }) {
  if (acierta - propio >= 15 && r2con >= 40) return 'Sí';
  return r2con - r2propio >= 4 && r2con >= 20 ? 'Poco' : 'No';
}
export const internacionales = (doc) => [{ nombre: 'Diésel en grifos', puntos: doc.internacional.diesel.map(([f, v]) => [f, v]) }, { nombre: 'Cotización internacional', puntos: doc.internacional.diesel.map(([f, , v]) => [f, v]) }];
function internacional({ doc, ahora }) {
  const { prueba, petroleo } = doc.internacional, series = internacionales(doc), d = prueba.diesel;
  const filas = Object.entries(prueba).map(([q, x]) => ({ celdas: [NOMBRE[q], aporta(x), x.acierta, x.propio, `${x.r2con}\u00a0%`, `${x.r2propio}\u00a0%`] }));
  return panel('internacional', 'Cotización internacional: ¿sirve para anticipar?', html`Costa del Golfo de EE.\u00a0UU. contra el promedio del MINEM, de agosto de 2024 al ${fechaConAno(doc.internacional.diesel.at(-1)[0], ahora)}. Petróleo WTI: US$\u00a0${fmtNumber(petroleo.precio, 1)} por barril, ${cambio(varia(petroleo.precio, petroleo.antes), 0)} en cuatro semanas (${deCuando(doc, 'petroleo', ahora)})`,
    html`<p data-desde="3">Para el diésel, como apoyo: acierta hacia dónde va el precio ${d.acierta} de cada 100 veces; siguiendo solo su tendencia, ${d.propio}.</p>${linea('internacional', series, 'Diésel: precio en grifos y cotización internacional, en soles por galón')}
    ${cuadro({ id: 'internacional', nombre: 'Prueba de la cotización por combustible', cab: [['Combustible'], ['¿Aporta?'], ['Acierta', 'de 100 veces'], ['Sin ella', 'de 100 veces'], ['Explica', 'del cambio'], ['Sin ella', 'del cambio']], filas })}`);
}

export const cuadros = (e) => html`<h2>Cuadros de apoyo</h2><div class="com-fichas">${[todosLosCambios, enPlanta, abastecimiento, referencia, internacional].map((f) => f(e))}</div>`;

export const metodo = (doc) => html`<details class="com-metodo" data-metodo><summary>Cómo se calcula y de dónde sale</summary><dl>
  <dt>Precio</dt><dd data-desde="1">De cada establecimiento se toma su último precio declarado en los 30 días anteriores. La cifra es la mediana: la mitad cobra eso o menos. Donde hay gasolina y gasohol, cuenta la que declaró después. Se descartan los precios imposibles.</dd>
  <dt>Cambio</dt><dd data-desde="1">La misma cuenta al cierre de dos días: el ${fechaCorta(corteDe(doc))} y el de comparación.</dd>
  <dt>Quién entra</dt><dd data-desde="1">Un lugar tiene dato desde ${doc.minimo} establecimientos, y encabeza una tarjeta desde ${MIN_TITULAR} en las dos fechas. Desde noviembre se mira solo el conteo del ${fechaCorta(corteDe(doc))}: del ${fechaCorta(baseDe(doc, 'temporada'))} no lo hay.</dd>
  <dt>Niveles</dt><dd data-desde="1">Leve, moderada y severa: desde 0,5, 2 y 5\u00a0% en un día o una semana; desde 0,5, 5 y 10\u00a0% en cuatro semanas o desde noviembre. Son cortes propios.</dd>
  <dt>Fuentes</dt><dd>${doc.fuentes.map((f) => html`${enlace(f.url, f.institucion)}: ${f.producto} (al ${fechaConAno(f.datosHasta, Date.now())}). `)}</dd></dl>
  <p>Es una foto extraída el ${fechaConAno(doc.extraido, Date.now())}: no se renueva sola. Unidades: ${lista([...new Set(Object.values(UNIDAD))])}.</p></details>`;
