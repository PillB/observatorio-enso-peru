// Las dos listas de la página de dengue: qué dice cada una, sus columnas, su orden y sus tablas. Solo cálculo y texto HTML.
import { html } from '../../lib/dom.js';
import { cien, conteo, entre, junto, miles, tasa, tramo, ventana } from './dengue-textos.js';

export const PRIMERAS = 15;
const agua = ['Viviendas que guardan agua', (f) => f.contexto.guarda];
const extremos = (filas) => [...new Set(filas.map((f) => f.de100))].sort((a, b) => a - b).filter((_, i, x) => !i || i === x.length - 1);
const mayor = (filas) => Math.max(1000, ...filas.map((f) => f.esperado));

/** El mayor número redondo que no pasa de ``x``: 1, 2 o 5 con sus ceros. */
export function redonda(x) {
  const ceros = 10 ** Math.floor(Math.log10(x));
  return ceros * [5, 2, 1].find((k) => k * ceros <= x);
}

/** Lo notificado en el país. Si a la fuente le falta una semana no hay total, y se da solo lo estimado: nunca un cero. */
function notificados({ pais: p, semana }) {
  const cuando = tramo(ventana(semana)), antes = p.anteriores4 === null ? `se estiman unos ${miles(p.estimadoAnteriores4)}, porque a la fuente le falta alguna semana` : `fueron ${miles(p.anteriores4)}`;
  if (p.ultimas4 === null) return `No hay un total de casos notificados ${cuando}: a la fuente le falta alguna de esas semanas. Se estiman unos ${miles(p.estimado4)} en todo el país, contra unos ${miles(p.estimadoAnteriores4)} en las cuatro semanas anteriores.`;
  return `En todo el país se notificaron ${miles(p.ultimas4)} casos ${cuando}; con los que faltan por llegar serían unos ${miles(p.estimado4)}. En las cuatro semanas anteriores ${antes}.`;
}

export const VISTAS = {
  '': {
    nombre: 'Más casos esperados', filas: 'alto', grises: ['otros'], valor: (f) => f.esperado, max: mayor,
    titulo: (doc) => `Dónde se esperan más casos de dengue, ${tramo(doc.periodo)}`,
    nota: (doc) => `Aquí ya hay transmisión: sirve para decidir dónde reforzar la atención y el control del zancudo. ${notificados(doc)}`,
    orden: { casos: ['Casos esperados', (f) => f.esperado], tasa: ['Casos esperados por habitante', tasa, ' Este orden no se probó aparte: lo probado son los casos esperados.'], agua },
    columnas: ['Distrito', 'Casos esperados', 'Notificados en 4 semanas; siguen llegando', 'El agua en las viviendas'],
    celdas: (f, orden) => [html`<b>${miles(f.esperado)}</b> <span class="den-nota">${entre(f.rango)}${orden === 'tasa' ? `; ${miles(tasa(f))} por cada 100\u00a0000 habitantes` : ''}</span>`,
      html`${conteo(f.ultimas4)} <span class="den-nota">en las 4 anteriores, ${conteo(f.anteriores4)}</span>`, junto(f.contexto.agua)],
    globo: (f) => `${miles(f.esperado)} casos esperados, ${entre(f.rango)}`,
    tamanos: (doc) => [mayor(doc.alto) / 5, mayor(doc.alto)].map((x) => [redonda(x), 'casos esperados']),
  },
  'puede-empezar': {
    nombre: 'Puede empezar un brote', filas: 'entra', grises: ['alto', 'otros'], valor: (f) => f.de100, max: () => 100,
    titulo: (doc) => `Dónde puede empezar un brote de dengue, ${tramo(doc.periodo)}`,
    nota: ({ semana, periodo, acierto: { pasado: { publicada: p } } }) => `Distritos con menos de 10 casos ${tramo(ventana(semana))} a los que el modelo da ${cien(p.desdeP)}\u00a0% o más de llegar a 30 ${tramo(periodo)}, lo que aquí se llama brote. Todavía se puede llegar antes. Son avisos tempranos, no certezas: en las pruebas, un brote empezó en ${cien(p.empezaron[0])} de cada 100 marcados.`,
    orden: { casos: ['Probabilidad de brote', (f) => f.de100], agua },
    columnas: ['Distrito', 'En cuántos como este empezó', 'Por qué está en la lista', 'El agua en las viviendas'],
    celdas: (f) => [html`<b>${f.de100}</b> de cada 100`, f.razones.map((r) => html`<span class="den-razon">${junto(r)}</span> `), junto(f.contexto.agua)],
    globo: (f) => `Empezó un brote en ${f.de100} de cada 100 marcados como este`,
    tamanos: (doc) => extremos(doc.entra).map((n) => [n, 'de cada 100']),
  },
};

/** Los distritos con 10 casos o más que no están en la lista que se ve, el de más casos primero: ningún «otro» espera más que uno
 *  de «alto». Van en gris en el mapa y en su propia tabla. */
export const grises = (doc, vista) => VISTAS[vista].grises.flatMap((k) => doc[k]);

// --- La dirección: #/publico/dengue[/<vista>][/<departamento>] ------------------------------------------------------------

const DEPTO = /^(0[1-9]|1\d|2[0-5])$/;

/** Lo que pide la dirección. Lo que no existe abre la primera lista, con todo el país. */
export function pedido(resto) {
  const [a, b = a] = resto.split('/');
  return { vista: a === 'aciertos' || Object.hasOwn(VISTAS, a) ? a : '', depto: DEPTO.test(b) ? b : '' };
}

export const direccion = (vista, depto = '') => [vista, depto].filter(Boolean).join('/');

const ruta = (vista, depto) => ['#/publico/dengue', direccion(vista, depto)].filter(Boolean).join('/');

export const menu = (vista, depto) => html`<nav class="tb-nav den-menu" aria-label="Dengue">${[...Object.entries(VISTAS).map(([k, v]) => [k, v.nombre]), ['aciertos', '¿Cuánto acierta?']]
  .map(([k, n]) => html`<a href="${ruta(k, depto)}" ${k === vista ? html`aria-current="page"` : ''}>${n}</a>`)}</nav>`;

// --- Las tablas -------------------------------------------------------------------------------------------------------------

const lugar = (f) => html`<th scope="row"><button type="button" class="den-nombre" aria-pressed="false">${f.nombre}</button>
  <span class="den-nota">${f.provincia}, ${f.departamento}.${f.contexto ? ` ${miles(f.contexto.poblacion)} habitantes` : ''}</span></th>`;

/** ``data-que`` es el título de la columna: en el teléfono la tabla se apila y cada dato lleva el suyo. */
const fila = (columnas, f, celdas) => html`<tr data-cod="${f.codigo}">${lugar(f)}${celdas.map((c, i) => html`<td data-que="${columnas[i + 1]}">${c}</td>`)}</tr>`;

const tabla = (nombre, clase, columnas, filas) => html`<div class="den-marco" role="region" tabindex="0" aria-label="${nombre}">
  <table class="tb-tabla den-tabla ${clase}"><thead><tr>${columnas.map((c) => html`<th scope="col">${c}</th>`)}</tr></thead><tbody>${filas}</tbody></table></div>`;

/** Las filas que tocan, en el orden pedido. Dos iguales quedan como vienen en el documento, que ya está ordenado. */
export function filas(doc, vista, { depto = '', orden = 'casos' } = {}) {
  const v = VISTAS[vista], de = v.orden[orden][1];
  return doc[v.filas].filter((f) => f.codigo.startsWith(depto)).map((f, i) => [f, i]).sort(([a, i], [b, j]) => de(b) - de(a) || i - j).map(([f]) => f);
}

const vacia = (nombre) => html`<p class="den-falta">Ningún distrito ${nombre ? `de ${nombre} ` : ''}está en esta lista. Eso no quiere decir que no haya dengue ahí.</p>`;

/** La tabla de la vista. ``nombre``: el del departamento elegido, para decirlo si no tiene ninguno. */
export function lista(vista, todas, { completa, nombre, orden = 'casos' }) {
  if (!todas.length) return vacia(nombre);
  const v = VISTAS[vista], [, , reparo = ''] = v.orden[orden], salen = completa ? todas : todas.slice(0, PRIMERAS), quedan = todas.length - salen.length;
  return html`${orden === 'casos' ? '' : html`<p class="den-nota">Se ordenan solo los distritos de esta lista. Fuera de ella puede haber otros con un número mayor.${reparo}</p>`}
    ${tabla(`${v.nombre}: tabla por distrito`, `den-tabla-${v.filas}`, v.columnas, salen.map((f) => fila(v.columnas, f, v.celdas(f, orden))))}
    ${quedan ? html`<button type="button" class="tb-btn" data-mas>Ver ${quedan === 1 ? 'el que falta' : `los otros ${quedan}`}</button>` : ''}`;
}

const OTROS = ['Distrito', 'Casos esperados'];
const cuantos = (n) => (n === 1 ? '1 distrito' : `${n} distritos`);

/** «¿Y el mío?»: los que tienen 10 casos o más y no están en la lista que se ve, y qué quiere decir no salir en ninguna parte. */
export function otros(doc, vista, depto, nombre) {
  const de = grises(doc, vista).filter((f) => f.codigo.startsWith(depto));
  if (!depto) return html`<p class="den-nota">Hay ${cuantos(de.length)} más con 10 casos o más, en gris en el mapa. Elija un departamento, o tóquelo en el mapa, para verlos.</p>`;
  const otra = vista ? '' : 'puede-empezar', n = filas(doc, otra, { depto }).length;
  return html`${de.length ? html`<h3>Otros distritos de ${nombre} con casos</h3>
    ${tabla(`Otros distritos de ${nombre} con casos`, 'den-tabla-otros', OTROS, de.map((f) => fila(OTROS, f, [html`<b>${miles(f.esperado)}</b> <span class="den-nota">${entre(f.rango)}</span>`])))}` : ''}
    <p class="den-nota">En ${nombre}, <a href="${ruta(otra, depto)}">«${VISTAS[otra].nombre}»</a> tiene ${cuantos(n)}. El que no sale en ninguna lista tuvo menos de 10 casos en cuatro semanas y poca probabilidad de un brote.</p>`;
}

/** Lo que cambió al elegir un departamento o un orden, en una frase para quien no ve la pantalla. */
export function dicho(doc, vista, { depto, orden, nombre, sinLimites = false }) {
  const n = filas(doc, vista, { depto }).length, mas = grises(doc, vista).filter((f) => f.codigo.startsWith(depto)).length;
  return `${nombre || 'Todo el país'}: ${cuantos(n)} en esta lista y ${mas} más con casos. Orden: ${VISTAS[vista].orden[orden][0].toLowerCase()}.${sinLimites ? ' No llegaron los límites de sus distritos.' : ''}`;
}
