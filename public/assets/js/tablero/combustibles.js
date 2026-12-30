// Los precios de combustible que declaran los grifos, por provincia, en el detalle de «Combustible»: entre la tabla de emergencias y
// «Para mirar». Son precios y no existencias, y un precio alto no es una alerta: aquí nada lleva color de nivel. El documento lo escribe un
// flujo del equipo y lo copia al sitio observatory.yml (docs/tablero/combustibles.md).
import { DEP_NAMES } from '../lib/departamentos.js';
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { enSoles } from './cifras.js';
import { PROVINCIA } from './lugares-peru.js';
import { chip, enlace } from './piezas.js';
import { diaLima, fechaConAno, hace, horasDesde, ms, reloj } from './tiempo.js';

export const LECTURA_PRECIOS = { id: 'precios', documento: 'combustibles/precios.json', minutos: 60 };
export const FUENTE_PRECIOS = 'https://www.osinergmin.gob.pe/empresas/hidrocarburos/scop/documentos-scop';
/** Se lee dos veces al día y el sitio se publica otras dos: pasados dos días, alguna de las dos se detuvo. */
export const PLAZO = 48;
/** Con menos grifos, una mediana cambia mucho con uno solo: esas provincias van aparte. */
const POCOS = 5;
const PRIMERAS = 8;
export const PRODUCTOS = {
  regular: ['Gasolina regular', 'galón'], premium: ['Gasolina premium', 'galón'], diesel: ['Diésel', 'galón'], glp: ['GLP', 'galón'], gnv: ['Gas natural (GNV)', 'metro cúbico'],
};

/** Lo que eligió la persona. Vale para la ventana, la subpestaña y la página pública, mientras no se recargue. */
const eleccion = { producto: 'diesel', depto: '' };
/** ¿Ya no se puede dar por actual? Cuenta la fecha más vieja: el archivo pudo no leerse, o leerse y no traer nada nuevo. */
export const viejo = (doc, ahora) => !(Math.max(horasDesde(doc.leidoEn, ahora), horasDesde(doc.registrosHasta, ahora)) <= PLAZO);
export const fechaHora = (iso, ahora) => `${fechaConAno(diaLima(ms(iso)), ahora)}, ${reloj(iso)}`;

const nombre = (ubigeo) => PROVINCIA[ubigeo] || ubigeo;
const suDepto = (ubigeo) => DEP_NAMES[ubigeo.slice(0, 2)];
const cuantas = (n) => `${fmtNumber(n)} ${n === 1 ? 'provincia' : 'provincias'}`;
const alfabeto = (a, b) => nombre(a.ubigeo).localeCompare(nombre(b.ubigeo), 'es') || a.ubigeo.localeCompare(b.ubigeo);

/** Las provincias de un combustible, en tres grupos. Los de un solo grifo van por su nombre y sin precio: su lugar en una lista por precio lo diría. */
export function grupos(doc, { producto, depto }) {
  const filas = doc.provincias.filter((p) => p.precios[producto] && p.ubigeo.startsWith(depto)).map((p) => {
    const [mediana, grifos, desde, hasta] = p.precios[producto];
    return { ubigeo: p.ubigeo, mediana, grifos, desde, hasta };
  });
  const porPrecio = (a, b) => b.mediana - a.mediana || alfabeto(a, b);
  return {
    todas: filas.length,
    firmes: filas.filter((f) => f.grifos >= POCOS).sort(porPrecio),
    pocos: filas.filter((f) => f.grifos > 1 && f.grifos < POCOS).sort(porPrecio),
    solos: filas.filter((f) => f.grifos === 1).sort(alfabeto),
  };
}

function contraElPais(mediana, pais) {
  const d = Math.round((mediana - pais) * 100) / 100;
  return d === 0 ? 'Igual' : `${enSoles(Math.abs(d))} ${d > 0 ? 'más' : 'menos'}`;
}

const fila = (pais, rango) => (f) => html`<tr><th scope="row">${nombre(f.ubigeo)}<span class="tb-fuente">, ${suDepto(f.ubigeo)}</span></th><td><b>${enSoles(f.mediana)}</b></td><td>${contraElPais(f.mediana, pais)}<span class="tb-que-el"> que el país</span></td>${rango ? html`<td>${f.desde === undefined ? 'Sin rango' : `${enSoles(f.desde)} a ${enSoles(f.hasta)}`}</td>` : ''}<td>${fmtNumber(f.grifos)}<span class="tb-grifos"> grifos</span></td></tr>`;

const tabla = (filas, pais, unidad, rango = true) => html`<table class="tb-tabla tb-precios-t${rango ? ' tb-con-rango' : ''}"><thead><tr><th scope="col">Provincia</th><th scope="col">Mediana, por ${unidad}</th><th scope="col">Frente al país</th>${rango ? html`<th scope="col">La mayoría cobra</th>` : ''}<th scope="col">Grifos</th></tr></thead><tbody>${filas.map(fila(pais, rango))}</tbody></table>`;

const opcion = (valor, texto, puesto) => (valor === puesto ? html`<option value="${valor}" selected>${texto}</option>` : html`<option value="${valor}">${texto}</option>`);
const POR_NOMBRE = Object.entries(DEP_NAMES).sort((a, b) => a[1].localeCompare(b[1], 'es'));
const mandos = ({ producto, depto }) => html`<div class="tb-precios-e">
  <label>Combustible <select data-precio="producto">${Object.entries(PRODUCTOS).map(([id, [texto]]) => opcion(id, texto, producto))}</select></label>
  <label>Departamento <select data-precio="depto">${opcion('', 'Todo el país', depto)}${POR_NOMBRE.map(([id, texto]) => opcion(id, texto, depto))}</select></label></div>`;

const deCuando = (doc, ahora) => html`<p class="tb-nota">${viejo(doc, ahora) ? html`${chip('atrasado', 'Atrasado')} ` : ''}<strong>Son precios, no dicen si hay combustible.</strong> Registros hasta: ${fechaHora(doc.registrosHasta, ahora)}. Archivo leído: ${fechaHora(doc.leidoEn, ahora)}${viejo(doc, ahora) ? ` (${hace(horasDesde(doc.leidoEn, ahora))}); los precios de hoy pueden ser otros` : ''}. Los declara cada grifo a ${enlace(FUENTE_PRECIOS, 'OSINERGMIN')}.</p>`;

/** Las que tienen suficientes grifos: las más caras a la vista y el resto plegado; de un solo departamento, todas. */
function lasFirmes(filas, pais, unidad, depto) {
  const hasta = depto ? filas.length : PRIMERAS, resto = filas.slice(hasta);
  return html`${filas.length ? tabla(filas.slice(0, hasta), pais, unidad) : html`<p>Ninguna provincia con ${POCOS} grifos o más.</p>`}
    ${resto.length ? html`<details class="tb-resto"><summary>Ver ${resto.length === 1 ? 'la otra provincia' : `las otras ${cuantas(resto.length)}`}, de mayor a menor precio</summary>${tabla(resto, pais, unidad)}</details>` : ''}`;
}

const lasDePocos = (filas, pais, unidad) => (filas.length ? html`<details class="tb-resto"><summary>${cuantas(filas.length)} con 2 a ${POCOS - 1} grifos: el precio puede cambiar mucho con uno solo</summary>${tabla(filas, pais, unidad, false)}</details>` : '');
const lasDeUno = (filas) => (filas.length ? html`<details class="tb-resto"><summary>${cuantas(filas.length)} con un solo grifo: no se muestra su precio</summary><p>${filas.map((f) => `${nombre(f.ubigeo)} (${suDepto(f.ubigeo)})`).join(', ')}.</p></details>` : '');

function cuerpo(doc, elegido) {
  const { producto, depto } = elegido, [texto, unidad] = PRODUCTOS[producto], [pais, grifos] = doc.pais[producto], g = grupos(doc, elegido);
  return html`<p>Mediana del país: <b>${enSoles(pais)}</b> por ${unidad}, en ${fmtNumber(grifos)} grifos. Hay registro de ${cuantas(g.todas)}${depto ? ` de ${DEP_NAMES[depto]}` : ''}.</p>
    ${g.todas ? html`${lasFirmes(g.firmes, pais, unidad, depto)}${lasDePocos(g.pocos, pais, unidad)}${lasDeUno(g.solos)}` : html`<p>Ningún grifo registró un precio de ${texto} que se pueda usar en los últimos ${doc.ventanaDias} días. No quiere decir que no haya.</p>`}
    <p class="tb-nota">Cuenta un precio por grifo, de los registrados en los ${doc.ventanaDias} días anteriores al último. La mediana es el precio del medio. «La mayoría cobra» deja fuera al 10 % más barato y al 10 % más caro. «Sin rango»: hay menos de 11 grifos, y un extremo sería el precio de uno.</p>`;
}

/** ``doc``: undefined mientras se lee por primera vez, null si no llegó. */
export function vistaPrecios(doc, ahora, elegido = eleccion) {
  const sin = doc === undefined ? 'Leyendo los precios…' : 'Sin dato de precios: esta publicación no los trae, o no se pudieron leer.';
  return html`<section class="tb-precios" aria-labelledby="tb-h-precios"><h3 id="tb-h-precios">Precios en los grifos, por provincia</h3>${doc ? html`${deCuando(doc, ahora)}${mandos(elegido)}<div class="tb-precios-c">${cuerpo(doc, elegido)}</div>` : html`<p>${sin}</p>`}</section>`;
}

/** De un ``change`` en la lista de combustibles o de departamentos. Solo se cambia lo de abajo: si se reemplazaran las listas, quien escribe «Tumbes»
 * con el teclado se quedaría en Tacna, porque cada letra empezaría otra búsqueda. */
export function alElegir({ target }, doc) {
  const cual = target.dataset?.precio;
  if (!(cual in eleccion)) return;
  eleccion[cual] = target.value;
  if (doc) target.closest('.tb-precios').querySelector('.tb-precios-c').innerHTML = cuerpo(doc, eleccion).toString();
}

const TITULO = 'Precio de los combustibles en los grifos';
/** Su fila en «Indicadores». */
export function dePrecios(doc, ahora) {
  const base = { id: 'precios-combustible', clase: 'metrica', grupo: 'Energía', titulo: TITULO, ir: { href: '#/publico/combustible', texto: 'Página pública' }, cuerpo: () => vistaPrecios(doc, ahora) };
  if (!doc) return [{ ...base, chip: ['sin_dato', 'Sin dato'], hora: null, texto: doc === undefined ? 'Leyendo…' : 'No llegó el archivo de precios' }];
  const dice = (q) => `${PRODUCTOS[q][0]}, ${enSoles(doc.pais[q][0])} por ${PRODUCTOS[q][1]}`;
  return [{ ...base, chip: viejo(doc, ahora) ? ['atrasado', 'Atrasado'] : ['conteo', 'Precio'], hora: doc.registrosHasta, origen: 'OSINERGMIN', texto: `Mediana del país: ${['diesel', 'regular', 'glp'].map(dice).join('; ')}. No dice si hay combustible` }];
}
