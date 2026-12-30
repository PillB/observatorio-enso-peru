// Un reporte abierto en la consola: lo que dice, dónde pasó, qué se hizo y, para quien clasifica, qué sigue.
import { ARREGLOS, ESTADOS, MOTIVOS, pasosDesde } from './reportes-estados.js';
import { ahoraZ, aLima, api, aUtc, cuando, h, pon, urlDe } from './tablero-piezas.js';
import { CATEGORIAS, GRAVEDADES, NOMBRE_VISTA } from '../assets/js/reportar/reporte.js';

export const qa = (ruta, body) => api(`../qa/${ruta}`, body);
const nombre = (lista, id) => lista.find(([x]) => x === id)?.[1] ?? String(id ?? '');
export const nombreEstado = (id) => nombre(ESTADOS, id);

const deQuien = (r) => (r.mio ? 'Lo envió usted' : r.publico ? 'Del público' : r.cuenta ? `De ${r.cuenta}` : 'De otra persona que prueba');
export const resumen = (r) => [`N.º ${r.n}`, nombre(CATEGORIAS, r.categoria), nombre(GRAVEDADES, r.gravedad), deQuien(r), cuando(r.recibido)].join(' · ');
export const marcas = (r) => [
  r.gravedad === 'dano' && r.estado !== 'cerrado' && h('span', { class: 'tc-chip r-dano' }, 'Puede hacer daño'),
  h('span', { class: 'tc-chip' }, nombreEstado(r.estado)),
  r.dudoso && h('span', { class: 'tc-chip tc-chip-falta' }, 'Repetido o con enlaces'),
];

// --- Lo que dice ----------------------------------------------------------------------------------------------------------

const parrafo = (titulo, t) => t && [h('h3', {}, titulo), h('p', { class: 'r-texto' }, t)];

function contexto({ contexto: c }) {
  const v = c.ventana || {}, filtros = Object.entries(c.filtros || {}).map(([k, x]) => `${k}: ${x}`).join(', ');
  const filas = [['Pestaña', NOMBRE_VISTA[c.vista]], ['Filtros', filtros], ['Lugar', c.lugar], ['Elemento', c.elemento], ['Versión del sitio', c.sitio], ['Datos publicados', c.publicada && cuando(c.publicada)],
    ['Versión del código', c.codigo], ['Navegador', c.equipo], ['Ventana', v.ancho && `${v.ancho} × ${v.alto}`]].filter(([, x]) => x);
  return h('dl', { class: 'tu-datos' }, filas.map(([k, x]) => [h('dt', {}, k), h('dd', {}, x)]));
}

const capturas = (r) => r.imagenes.length > 0 && [h('h3', {}, 'Capturas'),
  h('ul', { class: 'r-caps' }, r.imagenes.map((i) => h('li', {}, h('img', { src: urlDe(`../qa/reportes/${r.n}/imagenes/${i}`), alt: `Captura ${i + 1} del reporte ${r.n}` }))))];

const DUPLICADO = (d) => (d.oculto ? 'Duplicado de un reporte que su cuenta no puede ver.' : `Duplicado del N.º ${d.n}: ${d.titulo}`);
const arregloDe = ({ tipo, hora, que }) => `Arreglo ${tipo === 'dato' ? `del dato (${que})` : 'del sitio'}: se ve desde ${cuando(hora)}.`;

const HECHO = {
  estado: (d) => [`Pasó a ${nombreEstado(d.a)}`, d.motivo && nombre(MOTIVOS, d.motivo), d.duplicadoDe && `N.º ${d.duplicadoDe}`, d.porque].filter(Boolean).join(': '),
  nota: (d) => `Nota: ${d.nota}`,
  captura: () => 'Agregó una captura',
  'borra-texto': () => 'Borró el texto y las capturas',
};
const hechos = (r) => r.hechos.length > 0 && [h('h3', {}, 'Qué se hizo'), h('ol', { class: 'r-hechos' }, r.hechos.map((x) => h('li', {}, `${cuando(x.en)}${x.quien ? `, ${x.quien}` : ''}. ${HECHO[x.que]?.(x.detalle || {}) ?? x.que}`)))];

// --- Qué sigue ------------------------------------------------------------------------------------------------------------

const campo = (rotulo, control) => h('label', {}, rotulo, control);
const elige = (name, opciones, vacio) => h('select', { name }, h('option', { value: '' }, vacio), opciones.map(([v, t]) => h('option', { value: v }, t)));
const porque = (rotulo) => campo(rotulo, h('textarea', { name: 'porque', rows: 2, maxlength: 1000 }));

/** Los campos de cada paso, y cómo se vuelven lo que espera el servidor. */
const PASOS = {
  aceptado: { boton: (de) => (de === 'cerrado' ? 'Reabrir' : 'Aceptar'), campos: (de) => (de === 'cerrado' ? [porque('Por qué se reabre')] : []), datos: (f) => ({ porque: f.porque?.value }) },
  en_curso: { boton: (de) => (de === 'por_probar' ? 'Todavía pasa: volver a «En curso»' : 'Poner en curso'), campos: () => [], datos: () => ({}) },
  por_probar: {
    boton: () => 'Pasar a «Por probar»',
    campos: () => [campo('De qué es el arreglo', elige('tipo', ARREGLOS, 'Elija…')), campo('Qué fuente o indicador se corrigió (si es del dato)', h('input', { name: 'que', maxlength: 200 })),
      campo('Desde qué hora se ve ya bien (hora de Lima)', h('input', { name: 'hora', type: 'datetime-local', value: aLima(ahoraZ()) }))],
    datos: (f) => ({ arreglo: { tipo: f.tipo.value, que: f.que.value, hora: f.hora.value ? aUtc(f.hora.value) : '' } }),
  },
  cerrado: {
    boton: () => 'Cerrar',
    campos: () => [campo('Motivo', elige('motivo', MOTIVOS, 'Elija…')), campo('Número del otro reporte (si es duplicado)', h('input', { name: 'duplicadoDe', inputmode: 'numeric', maxlength: 9 })), porque('Por qué se cierra')],
    datos: (f) => ({ motivo: f.motivo.value, porque: f.porque.value, duplicadoDe: Number(f.duplicadoDe.value) || null }),
  },
};

/** Un paso es un formulario plegado; el que no pide nada es un botón. `envia(ruta, datos)` guarda y vuelve a pintar. */
function paso(r, a, envia) {
  const p = PASOS[a], campos = p.campos(r.estado), boton = p.boton(r.estado);
  const f = h('form', { onsubmit: (ev) => { ev.preventDefault(); envia('estado', { a, ...p.datos(f.elements) }, f); } }, campos, h('div', { class: 'gc-actions' }, h('button', { type: 'submit', class: 'btn btn-primary' }, boton)));
  if (!campos.length) return f;
  f.className = 'r-paso';
  return h('details', { class: 'tc-aviso' }, h('summary', {}, boton), f);
}

function nota(envia) {
  const t = h('textarea', { name: 'nota', rows: 2, maxlength: 2000 });
  const f = h('form', { class: 'r-paso', onsubmit: (ev) => { ev.preventDefault(); envia('nota', { nota: t.value }, f); } }, campo('Nota interna. Solo la leen quienes supervisan', t), h('div', { class: 'gc-actions' }, h('button', { type: 'submit', class: 'btn' }, 'Guardar la nota')));
  return f;
}

/** Dos toques: el primero avisa. El texto no vuelve. */
function borra(envia) {
  let seguro = false;
  const b = h('button', { type: 'button', class: 'btn', onclick: () => { if (seguro) { envia('borra', {}, b); return; } seguro = true; b.textContent = 'Toque otra vez para borrar el texto y las capturas'; } }, 'Borrar lo que escribió');
  return h('div', { class: 'gc-actions' }, b);
}

const acciones = (r, envia) => [h('h3', {}, 'Qué sigue'), pasosDesde(r.estado).map((a) => paso(r, a, envia)), nota(envia), !r.borrado && borra(envia)];

/** El reporte entero. `clasifica`: si la cuenta puede cambiarlo. */
export function ficha(r, { clasifica, envia, vuelve }) {
  return pon(h('article', { class: 'gc-card r-ficha' }),
    h('button', { type: 'button', class: 'btn', onclick: vuelve }, 'Volver a la lista'),
    h('h2', { tabindex: '-1' }, r.titulo), h('p', { class: 'gc-meta' }, resumen(r)), h('p', {}, marcas(r).filter(Boolean).flatMap((x) => [x, ' '])),
    r.duplicadoDe && h('p', {}, DUPLICADO(r.duplicadoDe)), r.arreglo && h('p', {}, arregloDe(r.arreglo)),
    parrafo('Qué pasó', r.paso), parrafo('Qué esperaba ver', r.esperado), parrafo('Cómo repetirlo', r.pasos),
    capturas(r), h('h3', {}, 'Dónde pasó'), contexto(r), hechos(r), clasifica && acciones(r, envia), h('p', { class: 'gc-error', role: 'alert' }));
}
