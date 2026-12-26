// Subpestaña pública «Foto del 24 de diciembre»: los datos externos sobre El Niño en una sola vista (fen/vista.js) y, a un
// toque, el detalle de cada tema.
//
// La aloja ../publico.js, que la pide al abrirla y dice si falla (docs/tablero/subpestanas.md). Lee copias fijas
// (assets/tablero/, que escribe python -m tools.tablero_fen), no la publicación diaria. Por eso el estado de cada dato se
// calcula con la fecha de hoy y no con la de la foto: un dato que era vigente el 24 de diciembre no lo es semanas después.

import { html, raw, $ } from '../../lib/dom.js';
import * as F from '../../lib/format.js';
import { ICON } from '../../icons.js';
import { dias, estadoHoy, ext, numero, sinDato, textoCifra } from './fen/comun.js';
import { porDepartamento, valoresDe } from './fen/mapa.js';
import { indicadorAlertas, paginaPrioridad } from './fen/prioridad.js';
import { conectarVista, vista } from './fen/vista.js';

const DATOS = new URL('../../../tablero/fen-2026-12-24/', import.meta.url);
const MAPA = new URL('../../../peru-map.json', import.meta.url);
const RUTA = '#/publico/fen';
const PAGE = 15;
const ALERTA = 'https://cdn.www.gob.pe/uploads/document/file/11152937/8748807-alerta-n-05.pdf';

/** Temas: qué dimensiones del tablero junta cada uno (las diez, sin repetir ninguna). «Fuentes» las lista todas. */
export const TEMAS = [
  { id: 'prioridad', nombre: 'Prioridad', dims: [] },
  { id: 'agua', nombre: 'Agua', dims: ['agua'] },
  { id: 'lluvias', nombre: 'Lluvias y ríos', dims: ['lluvia', 'rios', 'quebradas', 'enfen'] },
  { id: 'vias', nombre: 'Vías', dims: ['transporte'] },
  { id: 'salud', nombre: 'Salud e impacto', dims: ['salud', 'impacto'] },
  { id: 'social', nombre: 'Conflictos', dims: ['social'] },
  { id: 'alimentos', nombre: 'Alimentos y precios', dims: ['alimentos'] },
  { id: 'fuentes', nombre: 'Fuentes', dims: [] },
];

const plain = (s) => String(s ?? '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();

/** El día de hoy en Lima (UTC−5 todo el año), como AAAA-MM-DD. */
export const hoyLima = (now = Date.now()) => new Date(now - 5 * 36e5).toISOString().slice(0, 10);

/** Un CSV (RFC 4180) como lista de filas. */
export function leerCsv(text) {
  const rows = [];
  let row = [];
  for (const [, quoted, bare, sep] of text.matchAll(/(?:"((?:[^"]|"")*)"|([^",\r\n]*))(,|\r?\n|$)/g)) {
    if (sep === '' && !row.length && !quoted && !bare) break;
    row.push(quoted === undefined ? bare : quoted.replace(/""/g, '"'));
    if (sep !== ',') { rows.push(row); row = []; }
  }
  return rows;
}

/** Filas que contienen el texto buscado, sin distinguir tildes ni mayúsculas. */
export function buscar(rows, q) {
  const w = plain(q).trim();
  return w ? rows.filter((r) => plain(r.join(' ')).includes(w)) : rows;
}

/** El tema que pide la dirección (#/publico/fen/agua llega como «agua») o null: la vista única. */
export const temaDe = (resto) => TEMAS.find((t) => t.id === resto) || null;

// ---------------------------------------------------------------------------
// Partes de la vista
// ---------------------------------------------------------------------------
function subnav(actual) {
  const link = (id, nombre) => {
    const abierto = (actual?.id || '') === id;
    return html`<a class="btn${abierto ? '' : ' ghost'}" href="${RUTA}${id && `/${id}`}" ${abierto ? raw('aria-current="page"') : ''}>${nombre}</a>`;
  };
  return html`<nav class="fen-nav" aria-label="Temas">${link('', 'Vista única')}${TEMAS.map((t) => link(t.id, t.nombre))}</nav>`;
}

function aviso(doc, hoy) {
  const n = dias(doc.corte.slice(0, 10), hoy);
  const hace = n < 1 ? 'de hoy' : n === 1 ? 'de ayer' : `de hace ${n} días`;
  return html`<div class="notice notice-warn">${raw(ICON.clock)}<p><strong>Es una foto del ${F.fmtDate(doc.corte.slice(0, 10))} (${hace}) y no se actualiza sola.</strong> No es un aviso oficial. Para los avisos de hoy, vea <a href="../#/noticias">Noticias</a>.</p></div>`;
}

function valorGrande(i) {
  if (sinDato(i)) return '';
  return html`<div class="metric-value${i.texto ? ' fen-frase' : ''}">${textoCifra(i)}</div><div class="metric-desc">${i.unidad}${i.total ? ` (de ${F.fmtNumber(i.total)})` : ''}</div>`;
}

function tarjeta(i, hoy) {
  const [cls, txt] = estadoHoy(i, hoy);
  const fecha = i.corte ? html`Dato al ${F.fmtDate(i.corte.slice(0, 10))}. ` : '';
  return html`<article class="card" data-ind="${i.id}"><div class="metric-top"><h3>${i.titulo}</h3><span class="chip chip-${cls}">${txt}</span></div>
    ${valorGrande(i)}
    ${sinDato(i) ? html`<p class="small">${i.motivo}</p>` : ''}
    ${i.decide ? html`<p class="fen-decide"><strong>Sirve para decidir</strong> ${i.decide}</p>` : ''}
    ${i.contraste ? html`<p class="small">${i.contraste} ${ext(i.contrasteUrl, 'Ver la alerta')}</p>` : ''}
    <p class="muted small">${fecha}Fuente: ${ext(i.url, i.fuente || 'ver enlace')}.</p>
    ${i.nota ? html`<details class="more"><summary>Cautelas</summary><p class="small">${i.nota}</p></details>` : ''}</article>`;
}

const pct = (v) => (v === null ? html`<span class="small">sin dato</span>` : html`${numero(v)} %`);

/** Qué dice la alerta de un alimento. Su nivel es el del producto en el país, no el de cada departamento. */
export function expuesto(a) {
  const mas = a.mencion ? `; la alerta ${a.mencion}` : '';
  if (!a.nivel) return html`<span class="small">sin nivel en la alerta${mas}</span>`;
  const alto = a.muyAlto ? `; ${numero(a.muyAlto)} % en departamentos con nivel muy alto` : '';
  return html`<strong>${pct(a.expuesto)}</strong> <span class="small">producto en riesgo ${a.nivel}${alto}${mas}</span>`;
}

/** Un alimento por fila, con lo que hace falta para compararlos: riesgo, precio, mayor productor y su vía. */
export function tablaAlimentos(alimentos) {
  const fila = (a) => html`<tr><th scope="row">${a.alimento}</th>
    <td>${expuesto(a)}</td>
    <td>${a.precio === null ? pct(null) : `S/ ${a.precio.toFixed(2).replace('.', ',')}`}</td><td>${pct(a.semana)}</td>
    <td>${a.veces === null ? pct(null) : `${numero(a.veces)} veces`}</td>
    <td>${a.primero} <span class="small">(${numero(a.peso)} %)</span></td><td>${a.viaCortada ? html`<strong>sí</strong>` : 'no'}</td></tr>`;
  return html`<section class="card" aria-labelledby="fen-ali-h"><h3 id="fen-ali-h">Alimento por alimento</h3>
    <p class="small"><strong>El MIDAGRI descarta escasez</strong>, aunque del norte llega menos arroz, mango y limón (${ext(ALERTA, 'Alerta Agropecuaria N.° 5')}, 16 de diciembre). Primero va el alimento con más producción nacional en los departamentos que nombra esa alerta: es producción expuesta, no perdida. Los precios son del mayorista de Lima; el del arroz, el superior en saco de 49 kg. Que haya una vía cortada en el departamento no prueba que sea la que usa ese alimento.</p>
    <div class="table-wrap" role="region" tabindex="0" aria-labelledby="fen-ali-h"><table class="fen-res"><thead><tr><th scope="col">Alimento</th><th scope="col">Producción en departamentos que nombra la alerta</th><th scope="col">Precio por kg, 17 al 23 dic</th><th scope="col">Cambio en la semana</th><th scope="col">Frente a hace un año</th><th scope="col">Mayor productor</th><th scope="col">Vía nacional cortada ahí</th></tr></thead>
    <tbody>${[...alimentos].sort((a, b) => (b.expuesto ?? -1) - (a.expuesto ?? -1)).map(fila)}</tbody></table></div>
    <p class="small">Falta: las existencias y las importaciones de cada alimento, y los precios fuera de Lima.</p></section>`;
}

/** Las tarjetas de un tema. Si alguna sirve para decidir, esas van primero y el resto queda como detalle. */
function tarjetas(inds, hoy) {
  const rejilla = (lista) => html`<div class="fen-grid">${lista.map((i) => tarjeta(i, hoy))}</div>`;
  const clave = inds.filter((i) => i.decide);
  if (!clave.length) return rejilla(inds);
  return html`${rejilla(clave)}<h3 class="fen-mas">Más datos</h3>${rejilla(inds.filter((i) => !i.decide))}`;
}

/** Fuentes: todos los indicadores en una tabla, con su fecha, su estado y su enlace. Cada fila lleva a su tema. */
function resumen(inds, hoy, rutaDe) {
  const fila = (i) => {
    const [cls, txt] = estadoHoy(i, hoy);
    return html`<tr data-ind="${i.id}"><th scope="row"><a href="${rutaDe(i)}">${i.titulo}</a></th>
      <td>${sinDato(i) ? html`<span class="small">${i.motivo}</span>` : html`<strong class="fen-num">${textoCifra(i)}</strong> <span class="small">${i.unidad}</span>`}</td>
      <td class="small">${i.corte ? F.fmtDateShort(i.corte.slice(0, 10)) : '—'}</td><td><span class="chip chip-${cls}">${txt}</span></td>
      <td class="small">${ext(i.url, i.fuente || 'ver enlace')}</td></tr>`;
  };
  return html`<div class="table-wrap"><table class="fen-res"><caption class="visually-hidden">Todos los indicadores del tablero</caption><thead><tr><th scope="col">Indicador</th><th scope="col">Valor</th><th scope="col">Dato al</th><th scope="col">Estado</th><th scope="col">Fuente</th></tr></thead><tbody>${inds.map(fila)}</tbody></table></div>`;
}

function seccionMapa(inds) {
  const con = inds.filter(valoresDe);
  if (!con.length) return '';
  return html`<section class="card" aria-labelledby="fen-mapa-h"><div class="section-head"><h2 id="fen-mapa-h">Por departamento</h2></div>
    <label class="fen-f"><span>Indicador</span><select class="input" id="fen-ind">${con.map((i) => html`<option value="${i.id}">${i.titulo}</option>`)}</select></label>
    <div id="fen-mapa"></div></section>`;
}

function seccionTablas(tablas) {
  return html`<section class="card" aria-labelledby="fen-tabla-h"><div class="section-head"><h2 id="fen-tabla-h">Tablas</h2><a class="btn ghost" id="fen-csv" download>Descargar (CSV)</a></div>
    <div class="fen-fs"><label class="fen-f"><span>Tabla</span><select class="input" id="fen-tabla">${tablas.map((t) => html`<option value="${t.id}">${t.titulo}</option>`)}</select></label>
    <label class="fen-f"><span>Buscar en la tabla</span><input class="input" id="fen-q" type="search" placeholder="Ej.: Piura"></label></div>
    <p class="muted small" id="fen-nota"></p>
    <div class="table-wrap" id="fen-filas" role="region" tabindex="0" aria-label="Filas de la tabla"></div>
    <div class="row fen-pag"><button type="button" class="btn ghost" id="fen-ant">Anterior</button><button type="button" class="btn ghost" id="fen-sig">Siguiente</button><span id="fen-n" role="status"></span></div></section>`;
}

/** Las direcciones de una celda: algunas traen dos, separadas por « | ». Lista vacía si la celda no es de enlaces. */
export function direcciones(c) {
  const partes = c.split(' | ');
  return partes.every((p) => /^https?:/.test(p)) ? partes : [];
}

function celda(c) {
  const urls = direcciones(c);
  if (urls.length) return urls.map((u, n) => html`${n ? ' ' : ''}${ext(u, urls.length > 1 ? `enlace ${n + 1}` : 'enlace')}`);
  if (/^\d{4}-\d\d-\d\d( |$)/.test(c)) return html`<span class="fen-fecha">${c}</span>`;
  return c;
}

function tablaHtml(cab, filas, titulo) {
  return html`<table><caption class="visually-hidden">${titulo}</caption><thead><tr>${cab.map((c) => html`<th scope="col">${c.replace(/_/g, ' ')}</th>`)}</tr></thead><tbody>${filas.map((r) => html`<tr>${r.map((c) => html`<td>${celda(c)}</td>`)}</tr>`)}</tbody></table>`;
}

function conectarTablas(root, tablas) {
  const st = { meta: null, cab: null, filas: [], pag: 0 };
  const pinta = () => {
    if (!st.cab) return; // todavía carga, o falló
    const f = buscar(st.filas, $('#fen-q', root).value);
    const n = Math.max(1, Math.ceil(f.length / PAGE));
    $('#fen-filas', root).innerHTML = String(tablaHtml(st.cab, f.slice(st.pag * PAGE, (st.pag + 1) * PAGE), st.meta.titulo));
    $('#fen-n', root).textContent = f.length ? `Página ${st.pag + 1} de ${n}, ${F.fmtNumber(f.length)} ${f.length === 1 ? 'fila' : 'filas'}` : 'Ninguna fila coincide con la búsqueda.';
    $('#fen-ant', root).disabled = st.pag === 0;
    $('#fen-sig', root).disabled = st.pag >= n - 1;
  };
  // Mientras una tabla carga no queda nada de la anterior: sus filas saldrían con el título y la fuente de la nueva.
  const vacia = (texto) => {
    Object.assign(st, { cab: null, filas: [], pag: 0 });
    $('#fen-filas', root).innerHTML = String(html`<p class="small">${texto}</p>`);
    $('#fen-n', root).textContent = '';
    $('#fen-ant', root).disabled = true;
    $('#fen-sig', root).disabled = true;
  };
  const abre = async () => {
    const meta = tablas.find((t) => t.id === $('#fen-tabla', root).value);
    const url = new URL(`tablas/${meta.id}.csv`, DATOS).href;
    st.meta = meta;
    vacia('Cargando la tabla…');
    $('#fen-csv', root).href = url;
    $('#fen-nota', root).innerHTML = String(html`Fuente: ${ext(meta.url, meta.fuente)}. Dato al ${F.fmtDate(meta.corte.slice(0, 10))}. ${meta.nota}`);
    try {
      const [cab, ...filas] = leerCsv(await pide(url, 'text'));
      if (st.meta !== meta) return; // ya se eligió otra tabla
      Object.assign(st, { cab, filas, pag: 0 });
      pinta();
    } catch (e) {
      console.warn(e);
      if (st.meta === meta) vacia('No se pudo cargar esta tabla. Elija otra o intente de nuevo.');
    }
  };
  const mueve = (d) => () => { st.pag += d; pinta(); };
  $('#fen-tabla', root).addEventListener('change', () => { $('#fen-q', root).value = ''; abre(); });
  $('#fen-q', root).addEventListener('input', () => { st.pag = 0; pinta(); });
  $('#fen-ant', root).addEventListener('click', mueve(-1));
  $('#fen-sig', root).addEventListener('click', mueve(1));
  return abre();
}

function conectarMapa(root, inds, geo) {
  const sel = $('#fen-ind', root);
  if (!sel) return;
  const pinta = () => { $('#fen-mapa', root).innerHTML = String(porDepartamento(inds.find((i) => i.id === sel.value), geo)); };
  sel.addEventListener('change', pinta);
  pinta();
}

// ---------------------------------------------------------------------------
// Carga
// ---------------------------------------------------------------------------
async function pide(url, tipo = 'json') {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`);
  return r[tipo]();
}

/** Pinta la vista en ``root``. Si la persona ya cambió de pestaña, ``root`` no está en la página y no hace nada. */
export async function montar(root, { resto = '' } = {}) {
  const hoy = hoyLima();
  const [doc, manifiesto, geo] = await Promise.all([pide(new URL('externo-provisional.json', DATOS)), pide(new URL('tablas.json', DATOS)), pide(MAPA)]);
  if (!root.isConnected) return undefined;
  const x = { doc, manifiesto, geo, hoy, ...indices(doc) };
  const tema = temaDe(resto);
  root.classList.toggle('fen-unica', !tema);
  return tema ? montarTema(root, tema, x) : montarVista(root, x);
}

const rutaDim = (dim) => `${RUTA}/${TEMAS.find((t) => t.dims.includes(dim)).id}`;

/** Los indicadores del documento, por dimensión y en una sola lista. */
function indices(doc) {
  const porDim = Object.fromEntries(doc.dimensiones.map((d) => [d.id, d.indicadores]));
  const dimDe = Object.fromEntries(doc.dimensiones.flatMap((d) => d.indicadores.map((i) => [i.id, d.id])));
  return { porDim, dimDe, inds: Object.values(porDim).flat() };
}

function montarVista(root, x) {
  const alertas = indicadorAlertas(x.doc.peligro, x.doc.corte);
  const datos = { ...x, inds: [alertas, ...x.inds], ruta: (dim) => (dim ? rutaDim(dim) : `${RUTA}/prioridad`) };
  root.innerHTML = String(html`${subnav(null)}${aviso(x.doc, x.hoy)}${vista(datos)}`);
  conectarVista(root, datos);
}

/** Qué muestra un tema: sus tarjetas, su mapa y sus tablas. «Fuentes» muestra todo en una tabla, y las tablas sin tema. */
function partes(tema, { doc, inds, dimDe, manifiesto, hoy }) {
  if (tema.id === 'prioridad') return { inds: [indicadorAlertas(doc.peligro, doc.corte)], cuerpo: paginaPrioridad(doc.peligro, (id) => rutaDim(dimDe[id])), tablas: [] };
  if (!tema.dims.length) return { inds: [], cuerpo: resumen(inds, hoy, (i) => rutaDim(dimDe[i.id])), tablas: manifiesto.tablas.filter((t) => !t.dimension).reverse() };
  const suyos = inds.filter((i) => tema.dims.includes(dimDe[i.id]));
  return { inds: suyos, cuerpo: html`${tema.id === 'alimentos' ? tablaAlimentos(doc.alimentos) : ''}${tarjetas(suyos, hoy)}`, tablas: manifiesto.tablas.filter((t) => tema.dims.includes(t.dimension)) };
}

async function montarTema(root, tema, x) {
  const { inds, cuerpo, tablas } = partes(tema, x);
  root.innerHTML = String(html`${aviso(x.doc, x.hoy)}${subnav(tema)}
    <section aria-labelledby="fen-ind-h"><div class="section-head"><h2 id="fen-ind-h">${tema.nombre}</h2></div>${cuerpo}</section>
    ${seccionMapa(inds)}${tablas.length ? seccionTablas(tablas) : ''}`);
  conectarMapa(root, inds, x.geo);
  if (tablas.length) await conectarTablas(root, tablas);
}
