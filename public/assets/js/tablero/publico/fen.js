// Subpestaña pública «Foto del 24 de diciembre»: los datos externos sobre El Niño, por tema, con el detalle de cada uno.
//
// La aloja ../publico.js, que la pide al abrirla y dice si falla (docs/tablero/subpestanas.md). Lee copias fijas
// (assets/tablero/, que escribe python -m tools.tablero_fen), no la publicación diaria. Por eso el estado de cada dato se
// calcula con la fecha de hoy y no con la de la foto: un dato que era vigente el 24 de diciembre no lo es semanas después.

import { html, raw, safeUrl, $ } from '../../lib/dom.js';
import * as F from '../../lib/format.js';
import { ICON } from '../../icons.js';

const DATOS = new URL('../../../tablero/fen-2026-12-24/', import.meta.url);
const MAPA = new URL('../../../peru-map.json', import.meta.url);
const RUTA = '#/publico/fen';
const PAGE = 15;

/** Subpestañas: qué dimensiones del tablero junta cada una (las diez, sin repetir ninguna). */
export const TEMAS = [
  { id: 'agua', nombre: 'Agua', dims: ['agua'] },
  { id: 'lluvias', nombre: 'Lluvias y ríos', dims: ['lluvia', 'rios', 'quebradas', 'enfen'] },
  { id: 'vias', nombre: 'Vías', dims: ['transporte'] },
  { id: 'salud', nombre: 'Salud e impacto', dims: ['salud', 'impacto'] },
  { id: 'social', nombre: 'Conflictos', dims: ['social'] },
  { id: 'alimentos', nombre: 'Alimentos y precios', dims: ['alimentos'] },
];

const NIVEL_RIO = { 2: 'Naranja', 3: 'Rojo' };
const plain = (s) => String(s ?? '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();

/** El día de hoy en Lima (UTC−5 todo el año), como AAAA-MM-DD. */
export const hoyLima = (now = Date.now()) => new Date(now - 5 * 36e5).toISOString().slice(0, 10);

/** Días enteros entre dos fechas AAAA-MM-DD. */
export const dias = (desde, hasta) => Math.round((Date.parse(hasta) - Date.parse(desde)) / 864e5);

/** Estado de un indicador en la fecha en que se mira: [color de la etiqueta, texto]. */
export function estadoHoy(i, hoy) {
  if (i.estado === 'sin_dato') return ['na', 'Sin dato'];
  const n = dias(i.corte.slice(0, 10), hoy);
  if (n <= i.maxDias) return ['ok', 'Vigente'];
  return ['watch', `Atrasado: dato de hace ${n} ${n === 1 ? 'día' : 'días'}`];
}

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

const valoresDe = (i) => i.porDepartamento || i.rangoPorDepartamento || null;

/** El valor de un departamento, en palabras. Lo que falta no es cero: se dice por qué. */
export function textoValor(i, v) {
  if (v === null) return 'sin dato';
  return i.rangoPorDepartamento ? NIVEL_RIO[v] : F.fmtNumber(v);
}

/** El tema que pide la dirección (#/publico/fen/agua llega como «agua») o null: el panorama. */
export const temaDe = (resto) => TEMAS.find((t) => t.id === resto) || null;

const ext = (url, text) => (/^https?:/.test(url || '') ? html`<a href="${safeUrl(url)}" rel="noopener" target="_blank">${text}</a>` : text);
const numero = (v) => F.fmtNumber(v, Number.isInteger(v) ? 0 : String(v).split('.')[1].length);

// ---------------------------------------------------------------------------
// Partes de la vista
// ---------------------------------------------------------------------------
function subnav(actual) {
  const link = (id, nombre) => {
    const abierto = (actual?.id || '') === id;
    return html`<a class="btn${abierto ? '' : ' ghost'}" href="${RUTA}${id && `/${id}`}" ${abierto ? raw('aria-current="page"') : ''}>${nombre}</a>`;
  };
  return html`<nav class="fen-nav" aria-label="Temas">${link('', 'Panorama')}${TEMAS.map((t) => link(t.id, t.nombre))}</nav>`;
}

function aviso(doc, hoy) {
  const n = dias(doc.corte.slice(0, 10), hoy);
  const hace = n < 1 ? 'de hoy' : n === 1 ? 'de ayer' : `de hace ${n} días`;
  return html`<div class="notice notice-warn">${raw(ICON.clock)}<p><strong>Es una foto del ${F.fmtDate(doc.corte.slice(0, 10))} (${hace}) y no se actualiza sola.</strong> No es un aviso oficial. Para los avisos de hoy, vea <a href="../#/noticias">Noticias</a>.</p></div>`;
}

function valorGrande(i) {
  if (i.valor === null) return '';
  return html`<div class="metric-value">${numero(i.valor)}</div><div class="metric-desc">${i.unidad}${i.total ? ` (de ${F.fmtNumber(i.total)})` : ''}</div>`;
}

function tarjeta(i, hoy) {
  const [cls, txt] = estadoHoy(i, hoy);
  const fecha = i.corte ? html`Dato al ${F.fmtDate(i.corte.slice(0, 10))}. ` : '';
  return html`<article class="card" data-ind="${i.id}"><div class="metric-top"><h3>${i.titulo}</h3><span class="chip chip-${cls}">${txt}</span></div>
    ${valorGrande(i)}
    ${i.valor === null ? html`<p class="small">${i.motivo}</p>` : ''}
    <p class="muted small">${fecha}Fuente: ${ext(i.url, i.fuente || 'ver enlace')}.</p>
    ${i.nota ? html`<details class="more"><summary>Cautelas</summary><p class="small">${i.nota}</p></details>` : ''}</article>`;
}

/** Panorama: todos los indicadores en una tabla compacta. Cada fila lleva a su tema. */
function resumen(inds, hoy) {
  const fila = (i) => {
    const [cls, txt] = estadoHoy(i, hoy);
    return html`<tr data-ind="${i.id}"><th scope="row"><a href="${RUTA}/${temaDeIndicador(i).id}">${i.titulo}</a></th>
      <td>${i.valor === null ? html`<span class="small">${i.motivo}</span>` : html`<strong class="fen-num">${numero(i.valor)}</strong> <span class="small">${i.unidad}</span>`}</td>
      <td class="small">${i.corte ? F.fmtDateShort(i.corte.slice(0, 10)) : '—'}</td><td><span class="chip chip-${cls}">${txt}</span></td>
      <td class="small">${ext(i.url, i.fuente || 'ver enlace')}</td></tr>`;
  };
  return html`<div class="table-wrap"><table class="fen-res"><caption class="visually-hidden">Todos los indicadores del tablero</caption><thead><tr><th scope="col">Indicador</th><th scope="col">Valor</th><th scope="col">Dato al</th><th scope="col">Estado</th><th scope="col">Fuente</th></tr></thead><tbody>${inds.map(fila)}</tbody></table></div>`;
}

let DIM_OF = {};
const temaDeIndicador = (i) => TEMAS.find((t) => t.dims.includes(DIM_OF[i.id]));

/** El color de un departamento, como atributos de SVG: la política de la página bloquea style="…" y lo dejaría negro. */
function relleno(v, max) {
  if (v === undefined) return raw('fill="var(--bg-sunk)"');
  if (v === null) return raw('fill="url(#fen-rayas)"');
  return raw(`fill="var(--brand)" fill-opacity="${v ? (0.2 + (0.8 * v) / max).toFixed(2) : 0}"`);
}

/** Mapa y lista por departamento de un indicador. La lista dice en palabras lo mismo que el mapa. */
function porDepartamento(i, geo) {
  const v = valoresDe(i);
  const max = Math.max(1, ...Object.values(v).map(Number));
  const nombre = Object.fromEntries(geo.departments.map((d) => [d.code, d.name]));
  const filas = Object.entries(v).sort(([, a], [, b]) => (b ?? -1) - (a ?? -1));
  const nulos = filas.some(([, x]) => x === null);
  const grises = geo.departments.some((d) => v[d.code] === undefined);
  return html`<div class="fen-map">
    <svg viewBox="0 0 ${geo.width} ${geo.height}" aria-hidden="true" focusable="false"><defs><pattern id="fen-rayas" width="9" height="9" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="9" height="9" fill="var(--bg-elev)"/><rect width="3" height="9" fill="var(--fg-3)"/></pattern></defs>
      ${geo.departments.map((d) => html`<path d="${d.d}" ${relleno(v[d.code], max)}><title>${d.name}: ${v[d.code] === undefined ? 'sin registros que entren en este conteo' : textoValor(i, v[d.code])}</title></path>`)}</svg>
    <div><p class="small">El mapa muestra ${i.cuenta}. Cuanto más intenso el color, más alta la cifra o el nivel. ${nulos ? html`Rayado, «sin dato»: ${i.motivoSinDato} ` : ''}${grises ? 'En gris, los departamentos sin registros que entren en este conteo: pueden tener otros en la tabla, y eso no prueba que no haya casos.' : ''}</p>
      <div class="table-wrap"><table class="data"><caption class="visually-hidden">${i.titulo}, por departamento</caption><thead><tr><th scope="col">Departamento</th><th scope="col">${i.rangoPorDepartamento ? 'Nivel más alto' : 'Cantidad'}</th></tr></thead>
      <tbody>${filas.map(([c, x]) => html`<tr><th scope="row">${nombre[c]}</th><td>${textoValor(i, x)}</td></tr>`)}</tbody></table></div></div></div>`;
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
    $('#fen-n', root).textContent = f.length ? `Página ${st.pag + 1} de ${n}, ${F.fmtNumber(f.length)} filas` : 'Ninguna fila coincide con la búsqueda.';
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
  if (!root.isConnected) return;
  const tema = temaDe(resto);
  DIM_OF = Object.fromEntries(doc.dimensiones.flatMap((d) => d.indicadores.map((i) => [i.id, d.id])));
  const inds = doc.dimensiones.filter((d) => !tema || tema.dims.includes(d.id)).flatMap((d) => d.indicadores);
  const tablas = manifiesto.tablas.filter((t) => !tema || tema.dims.includes(t.dimension));
  root.innerHTML = String(html`${aviso(doc, hoy)}${subnav(tema)}
    <section${tema ? '' : raw(' class="card"')} aria-labelledby="fen-ind-h"><div class="section-head"><h2 id="fen-ind-h">${tema ? tema.nombre : 'Panorama'}</h2></div>
      ${tema ? html`<div class="fen-grid">${inds.map((i) => tarjeta(i, hoy))}</div>` : resumen(inds, hoy)}</section>
    ${seccionMapa(inds)}${seccionTablas(tablas)}`);
  conectarMapa(root, inds, geo);
  await conectarTablas(root, tablas);
}
