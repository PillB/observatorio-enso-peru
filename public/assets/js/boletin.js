// Boletín de eventos El Niño: una hoja con lo que viene, dónde y cuándo.
//
// Todo sale de data/boletin.json, que arma la actualización diaria (python/enso/boletin.py) con los avisos oficiales,
// el estado del ENFEN y el escenario del CENEPRED. El mismo archivo alimenta el correo que manda n8n
// (n8n/nodes/boletin.js), así que la pestaña y el correo nunca dicen cosas distintas. Aquí no se calcula ningún
// nivel ni ningún orden: solo se dibuja. La hora se mira para tres cosas: elegir el momento que ya dejó hecho la
// actualización (``alMomento``: los niveles del SENAMHI cambian a medianoche y la edición de la noche es de las 23:37),
// saber si la edición es vieja y qué avisos ya vencieron desde el corte.
//
// Tres versiones (experimento «boletin» de ab.js; docs/boletin.md):
//   mapa     A · la hoja con el mapa del Perú;
//   mosaico  B · la misma hoja con un mosaico de cuadros (el que lleva el correo);
//   ficha    C · una ficha de impacto: estado del ENFEN en su escala, el boletín en 30 segundos, cuándo, qué hacer según
//            el color y tarjetas por departamento (el formato de los boletines de la NOAA, la Met Office y la OMM).
// En papel (Imprimir o Guardar como PDF) cada una cabe en una hoja A4.
//
// La suscripción por correo (doble confirmación, baja en un clic) habla con /api/boletin/ (functions/_lib/boletin-subs.js).

import { html, raw, safeUrl, $, $$, routeOwner, pointerMoved } from './lib/dom.js';
import * as F from './lib/format.js';
import { corta, joinEs } from './lib/lista.js';
import { DEP_NAMES } from './lib/departamentos.js';
import { ICON } from './icons.js';
import { ab, abReady, hasBackend } from './ab.js';
import { opcional, espera } from './lib/archivo.js';
import { tituloYDatos } from './lib/enlaces.js';

const LV = { 3: 'r3', 2: 'r2', 1: 'r1', 0: 'un', '-1': 'ok' };
const LEVEL_WORD = { 3: 'en rojo', 2: 'en naranja', 1: 'en amarillo', 0: 'con avisos sin nivel', '-1': 'sin avisos de El Niño' };
const TOP = 10;
/** Mosaico: fila y columna de cada departamento (igual que TILES en python/enso/boletin.py). */
export const TILES = {
  24: [0, 0], '01': [0, 2], 16: [0, 3], 20: [1, 0], '06': [1, 1], 22: [1, 2], 14: [2, 0], 13: [2, 1], 10: [2, 2], 25: [2, 3],
  '02': [3, 1], 19: [3, 2], 12: [3, 3], '07': [4, 0], 15: [4, 1], '09': [4, 2], '05': [4, 3], '08': [4, 4], 17: [4, 5],
  11: [5, 1], '03': [5, 3], 21: [5, 4], '04': [6, 2], 18: [6, 3], 23: [7, 3],
};
export const ABBR = { '01': 'AMA', '02': 'ANC', '03': 'APU', '04': 'ARE', '05': 'AYA', '06': 'CAJ', '07': 'CAL', '08': 'CUS', '09': 'HVC', 10: 'HUC', 11: 'ICA', 12: 'JUN', 13: 'LAL', 14: 'LAM', 15: 'LIM', 16: 'LOR', 17: 'MDD', 18: 'MOQ', 19: 'PAS', 20: 'PIU', 21: 'PUN', 22: 'SAM', 23: 'TAC', 24: 'TUM', 25: 'UCA' };
const TIER = { inmediata: ['Importante', 'r3'], resumen: ['Menor', 'r1'], ninguna: ['No se envía', 'un'], inicial: ['Primer boletín', 'un'], correccion: ['Corrección', 'r2'] };
const TIER_MAIL = { inmediata: ['Correo tras la actualización', 'r3'], resumen: ['En el resumen diario', 'r1'], ninguna: ['No se envía', 'un'], correccion: ['Correo a quien lo recibió', 'r2'] };
export const VARIANTS = [['mapa', 'Mapa'], ['mosaico', 'Mosaico'], ['ficha', 'Ficha']];
const FREQ = [
  ['todo', 'Avisos importantes tras cada actualización del sitio (normalmente dos o más al día) y un resumen diario', 'Recomendado para equipos de gestión del riesgo.'],
  ['importantes', 'Solo avisos importantes', 'Rojo o naranja nuevo, un departamento que sube, otro estado del ENFEN.'],
  ['diario', 'Un solo correo al día', 'El resumen de las 7:00 (hora de Lima), con todo lo que cambió.'],
  ['semanal', 'Un solo correo a la semana', 'El resumen de los lunes a las 7:00 (hora de Lima), con todo lo que cambió.'],
];

const fmtWhen = new Intl.DateTimeFormat('es-PE', { timeZone: 'America/Lima', weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', hour12: false });
/** La celda «Daños 72 h». Un reporte sin fecha legible puede ser de hoy: un 0 solo se leería como calma. Igual que ``damage_count``. */
export const damageCount = (s) => `${s.reports}${s.reportsUndated ? ` + ${s.reportsUndated} sin fecha` : ''}`;
/** «mié 11 nov 23:59» en hora de Lima; vacío si la fecha no se entiende (una fecha rota no tumba la pestaña). */
export const when = (iso) => {
  const t = iso ? Date.parse(iso) : NaN;
  return Number.isFinite(t) ? fmtWhen.format(new Date(t)).replace(/\.,? /g, ' ').replace(',', '') : '';
};
/** Los tres primeros peligros; si hay más, cuántos: «lluvias · huaicos · oleaje · y 3 más». */
const peligros = (s) => {
  const { van, faltan } = corta(s.hazards, 3);
  return [...van, ...(faltan ? [`y ${faltan} más`] : [])].join(' · ');
};

/**
 * El boletín a la hora ``now``: el del corte con el último de sus momentos (``moments``, boletin.py) que ya pasó. Trae
 * los departamentos que cambian de nivel, los contadores, los plazos, la frase, «qué se viene» y el resumen para
 * compartir, ya calculados por la actualización con los mismos avisos. Sin momentos (una edición de antes), tal cual.
 */
export function alMomento(doc, now = Date.now()) {
  const m = (doc.moments || []).filter((x) => Date.parse(x.at) <= now).at(-1);
  if (!m) return doc;
  const by = Object.fromEntries((m.segments || []).map((s) => [s.code, s]));
  const segments = doc.segments.map((s) => ({ ...s, ...by[s.code] })).sort((a, b) => a.position - b.position);
  return { ...doc, momentAt: m.at, segments, counts: m.counts, timeline: m.timeline, summary: m.summary, headline: m.headline, whatsapp: m.whatsapp, unplaced: m.unplaced };
}

/** Milisegundos hasta el próximo momento en que cambia algo, o null si no queda ninguno. */
export function faltaParaCambio(doc, now = Date.now()) {
  const next = (doc.moments || []).map((x) => Date.parse(x.at)).filter((t) => t > now);
  return next.length ? Math.min(...next) - now : null;
}

/** Cuándo, para un departamento: «Ahora, hasta mié 11 nov 23:59», «Desde jue 12 nov 00:00» o «Venció mié 11 nov…». */
export function segWhen(s, now = null) {
  if (s.rank < 0) return '—';
  if (!s.now && s.since) return `Desde ${when(s.since)}`;
  return (now !== null && past(s, now) && overText(s)) || `Ahora${s.until ? `, hasta ${when(s.until)}${thenText(s)}` : ''}`;
}
/** Cuándo, si ya pasó la hora en que terminaba el nivel: lo que venía después o, si no venía nada más alto, que venció. */
function overText(s) {
  if (s.coming) return s.coming[0].toUpperCase() + s.coming.slice(1);
  if (s.rankLater) return '';
  return s.until ? `Venció ${when(s.until)}` : 'Sin dato nuevo de la fuente';
}
/** «; después, naranja» o «; después, otra vez rojo»: el nivel que queda cuando termina el de hoy. */
const thenText = (s) => (s.rankThen ? `; después, ${s.rankThen === s.rank ? 'otra vez ' : ''}${s.labelThen.toLowerCase()}` : '');

/** Ya pasó la hora en que terminaba el nivel de un departamento. */
const past = (s, now) => s.rank >= 0 && s.now && Date.parse(s.ended || s.until || '') < now;

/** Los avisos del nivel más alto de un departamento ya vencieron a la hora ``now``. Si después venía uno más alto, no se da por vencido:
 * en una edición más vieja que sus momentos, el amarillo termina justo donde empieza el rojo. */
export const segExpired = (s, now = Date.now()) => past(s, now) && !s.rankLater;

/** Avisos de la edición que ya vencieron a la hora ``now`` (la edición es una foto del corte). */
export function expiredSince(doc, now = Date.now()) {
  return (doc.events || []).filter((e) => !['cancelado', 'reemplazado'].includes(e.phase) && e.until && Date.parse(e.until) < now);
}

/** La edición se ve vieja: más de 36 h desde el corte (la actualización es diaria), o un corte que no se entiende. */
export const isOld = (doc, now = Date.now()) => {
  const t = Date.parse(doc.cutoff);
  return !Number.isFinite(t) || now - t > 36 * 36e5;
};

/** Parámetros del enlace (#/boletin?dep=20&confirmar=…). */
const params = () => new URLSearchParams(location.hash.split('?')[1] || '');

const chip = (s, small = false) => html`<span class="lvl lvl-${LV[s.rank]}${small ? ' lvl-s' : ''}">${s.rank === 3 ? raw(ICON.octagon) : s.rank > 0 ? raw(ICON.triangle) : ''}${s.label}</span>${s.rankLater ? html` <span class="lvl lvl-${LV[s.rankLater]} lvl-s lvl-up" title="Nivel más alto en los próximos días">luego ${s.labelLater}</span>` : ''}`;
/** «, luego Rojo» si en los próximos días sube (el mapa lo raya encima del color de hoy). */
const laterText = (s) => (s.rankLater ? `, luego ${s.labelLater}` : '');
const tileText = (s, now) => `${s.name}: ${s.rank < 0 ? 'sin avisos' : `${s.label}${laterText(s)}, ${segWhen(s, now)}`}`;
const upMark = (s) => (s.rankLater ? html` <i class="bol-up bol-up-${LV[s.rankLater]}" title="Luego ${s.labelLater}">↑</i>` : '');
/** Rayas del nivel que viene sobre el color de hoy. */
const upFill = (s) => (s.rankLater ? raw(` style="fill:url(#bol-up-${LV[s.rank]}-${LV[s.rankLater]})"`) : '');
const lowerFirst = (t) => t.slice(0, 1).toLowerCase() + t.slice(1);
const lvChip = (rank, label) => html`<span class="lvl lvl-s lvl-${LV[rank]}">${label}</span>`;

function counters(c, level) {
  const box = (r, n, t) => html`<button type="button" class="bol-count bc-${LV[r]}" data-level="${r}" aria-pressed="${String(level === r)}" ${n ? '' : 'disabled'}
    aria-label="${n} ${t}: ${n === 1 ? 'departamento' : 'departamentos'}${r === -1 ? ' sin avisos de El Niño' : ''}${n ? ', mostrar solo esos' : ''}"><strong>${n}</strong> <span>${t}</span></button>`;
  return html`<div class="bol-counts" role="group" aria-label="Departamentos por nivel (de 25). Toque uno para ver solo esos">
    ${box(3, c.rojo, 'en rojo')}${box(2, c.naranja, 'en naranja')}${box(1, c.amarillo, 'en amarillo')}${box(0, c.sinNivel, 'sin nivel')}${box(-1, c.verde, 'sin avisos')}
    ${c.vencidos ? html`<p class="bol-venc small muted">En ${c.vencidos} ${c.vencidos === 1 ? 'departamento' : 'departamentos'}${c.rojo + c.naranja + c.amarillo + c.sinNivel ? ' más' : ''} los avisos ya vencieron: falta la próxima actualización.</p>` : ''}</div>`;
}

function svgMap(geo, segs, sel, now) {
  const by = Object.fromEntries(segs.map((s) => [s.code, s]));
  const label = (s) => `${s.name}: ${s.rank < 0 ? 'sin avisos' : `${s.label}${laterText(s)}, ${segWhen(s, now)}`}`;
  const paths = geo.departments.map((d) => {
    const s = by[d.code];
    if (!s) return '';
    const soon = s.rank >= 0 && !s.now;
    return html`<path class="bol-dep d-${LV[s.rank]}${soon ? ' soon' : ''}${segExpired(s, now) ? ' gone' : ''}${sel === d.code ? ' sel' : ''}" d="${d.d}"${upFill(s)} data-dep="${d.code}" tabindex="0" role="button" aria-pressed="${String(sel === d.code)}" aria-label="${label(s)}"><title>${label(s)}</title></path>`;
  });
  // Callao es muy chico para tocarlo en el mapa: un punto con su propio nombre y foco de teclado.
  const cal = geo.departments.find((d) => d.code === '07');
  const dot = cal && by['07'] ? html`<circle class="bol-dep bol-dot d-${LV[by['07'].rank]}${sel === '07' ? ' sel' : ''}" cx="${cal.label[0] - 4}" cy="${cal.label[1]}" r="7" data-dep="07" tabindex="0" role="button" aria-pressed="${String(sel === '07')}" aria-label="${label(by['07'])}"><title>${label(by['07'])}</title></circle>` : '';
  const labels = geo.departments.filter((d) => by[d.code]?.rank >= 2 && d.code !== '07').map((d) => html`<text class="bol-lbl" x="${d.label[0]}" y="${d.label[1]}" aria-hidden="true">${ABBR[d.code]}</text>`);
  const stripe = (id, bg, fg) => html`<pattern id="${id}" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="7" height="7" class="pt-${bg}"/><rect width="3.2" height="7" class="pt-${fg}"/></pattern>`;
  const up = [['un', 0], ['r1', 1], ['r2', 2]].flatMap(([bg, n]) => [1, 2, 3].filter((r) => r > n).map((r) => stripe(`bol-up-${bg}-r${r}`, bg, `r${r}`)));
  const defs = html`<defs>${['r3', 'r2', 'r1', 'un'].map((k) => stripe(`bol-soon-${k}`, 'bg', k))}${up}</defs>`;
  return html`<svg class="bol-svg" viewBox="0 0 ${geo.width} ${geo.height}" role="group" aria-label="Mapa del Perú: cada departamento con el nivel más alto de sus avisos oficiales. Tóquelo para ver sus avisos" preserveAspectRatio="xMidYMid meet">${defs}${paths}${dot}${labels}</svg>`;
}

function tileMap(segs, sel, now, small = false) {
  const by = Object.fromEntries(segs.map((s) => [s.code, s]));
  const focus = sel && by[sel] ? sel : '24';
  const cells = Object.entries(TILES).map(([code, [r, c]]) => {
    const s = by[code];
    if (!s) return '';
    const soon = s.rank >= 0 && !s.now;
    return html`<button type="button" class="bol-tile d-${LV[s.rank]}${soon ? ' soon' : ''}${segExpired(s, now) ? ' gone' : ''}${sel === code ? ' sel' : ''}" style="grid-row:${r + 1};grid-column:${c + 1}" data-dep="${code}" data-r="${r}" data-c="${c}" tabindex="${code === focus ? '0' : '-1'}" aria-pressed="${String(sel === code)}" aria-label="${ABBR[code]}${soon ? ' próx.' : ''}, ${tileText(s, now)}"><span>${ABBR[code]}</span>${soon ? html` <i>próx.</i>` : ''}${upMark(s)}</button>`;
  });
  return html`<div class="bol-tiles${small ? ' bol-tiles-s' : ''}" role="group" aria-label="Mosaico de departamentos del Perú, norte arriba y la costa a la izquierda. Use las flechas para moverse">${cells}</div>
    <p class="bol-compass small muted" aria-hidden="true">↑ norte · ← costa</p>`;
}

function abbrList(segs) {
  return html`<details class="bol-abbr small"><summary>Qué departamento es cada sigla</summary><ul>${segs.slice().sort((a, b) => a.name.localeCompare(b.name, 'es')).map((s) => html`<li><strong>${ABBR[s.code]}</strong> ${s.name}</li>`)}</ul></details>`;
}

function legend(doc, now) {
  const gone = doc.segments.some((s) => segExpired(s, now));
  return html`<ul class="bol-legend">${(doc.legend || []).map((l) => html`<li><span class="sw sw-${LV[l.rank]}"></span><span>${l.text}</span></li>`)}
    <li><span class="sw sw-r2 sw-striped"></span><span>Rayado o «próx.»: ese nivel solo se espera (aviso próximo).</span></li>
    ${doc.segments.some((s) => s.rankLater) ? html`<li><span class="sw sw-up"></span><span>Rayas sobre el color, «↑» o «luego …»: el color es el de hoy y en los próximos días sube a ese nivel.</span></li>` : ''}
    ${gone ? html`<li><span class="sw sw-r3 sw-gone"></span><span>Más claro: los avisos de ese nivel vencieron después del corte.</span></li>` : ''}</ul>`;
}

function headline(doc) {
  // «brief»: sin lo que ya dicen la línea del ENFEN, sus barras y los contadores de arriba.
  const lines = (doc.headline || []).map((h) => [h, h.brief ?? h.text]).filter(([, t]) => t);
  return html`<div class="bol-head">${lines.map(([h, t]) => html`<p data-line="${h.id}"><strong>${h.title}.</strong> ${t}</p>`)}</div>`;
}

function probBars(doc) {
  const p = (doc.enso?.probabilities || []).find((x) => x.region === 'nino12');
  if (!p) return '';
  return html`<div class="bol-prob"><div class="small"><strong>Probabilidad para el verano según el ENFEN</strong> (costa del Perú, ${p.url ? html`<a href="${safeUrl(p.url)}" rel="noopener" target="_blank">informe técnico N° ${p.informe}</a>` : `informe técnico N° ${p.informe}`}${p.page ? `, pág. ${p.page}` : ''})</div>
    ${p.summer.map((x) => html`<div class="bol-pbar"><span class="bol-plab">${x.label}</span><span class="bol-ptrack" role="img" aria-label="${x.pct} %"><span style="width:${Math.max(0, Math.min(100, x.pct))}%"></span></span><strong>${x.pct} %</strong></div>`)}
    ${p.other ? html`<div class="small muted">Otras categorías: ${p.other} %.</div>` : ''}</div>`;
}

function guidance(doc, compact = false) {
  const present = new Set(doc.segments.map((s) => s.rank));
  const rows = (doc.guidance || []).filter((g) => present.has(g.rank) && (g.rank >= 1 || !compact));
  if (!rows.length) return '';
  const count = (r) => doc.segments.filter((s) => s.rank === r && !s.ended).length;
  if (compact) {
    return html`<details class="bol-do no-print"><summary><strong>Qué hacer según el color</strong></summary><dl>${rows.map((g) => html`<dt>${lvChip(g.rank, g.label)}</dt><dd><strong>${g.do}</strong> ${g.expect}</dd>`)}</dl><p class="small muted">${doc.guidanceSource || ''}</p></details>`;
  }
  return html`<section class="fc-do" aria-labelledby="fc-do-h"><h3 id="fc-do-h">Qué hacer según el color</h3>
    <div class="table-wrap"><table class="data"><thead><tr><th scope="col">Color</th><th scope="col">Departamentos</th><th scope="col">Qué esperar</th><th scope="col">Qué hacer</th></tr></thead>
    <tbody>${rows.map((g) => html`<tr><th scope="row">${lvChip(g.rank, g.label)}</th><td class="num">${count(g.rank)}</td><td>${g.expect}</td><td><strong>${g.do}</strong></td></tr>`)}</tbody></table></div>
    <p class="small muted">${doc.guidanceSource || ''}</p></section>`;
}

const NIVEL = { 3: 'Rojo', 2: 'Naranja', 1: 'Amarillo' };
/** El nivel de un aviso en un departamento: un aviso rojo en Piura puede ser amarillo en Lima. Con el nivel del aviso
 * entero, la fila de un departamento amarillo decía «Nivel 4». */
export function evLevel(s, e) {
  const rank = s.eventRanks?.[s.events.indexOf(e.key)] ?? e.rank;
  return { rank, label: rank === e.rank ? e.level || 'Sin nivel' : NIVEL[rank] || 'Sin nivel' };
}
const evChip = (s, e) => {
  const l = evLevel(s, e);
  return html`<span class="lvl lvl-s lvl-${l.rank ? `r${l.rank}` : 'un'}">${l.label}</span>`;
};

export function segRow(s, events, now) {
  const evs = s.events.map((k) => events[k]).filter(Boolean);
  const sc = s.scenario;
  const pct = sc.districts ? Math.round((100 * sc.muyAlto) / sc.districts) : 0;
  const inst = s.institutionsAll || [...new Set(evs.map((e) => e.institution))];
  return html`<tr data-dep="${s.code}" class="bol-row${segExpired(s, now) ? ' gone' : ''}">
    <td class="num">${s.position}</td>
    <th scope="row"><button type="button" class="linkish bol-name" data-pick="${s.code}">${s.name}</button><div>${chip(s, true)}</div></th>
    <td data-label="Qué podría pasar">${peligros(s) || '—'}${s.places.length ? html`<div class="muted small">${joinEs(s.places, 4)}</div>` : ''}</td>
    <td data-label="Cuándo">${segWhen(s, now)}</td>
    <td data-label="Fuente">${evs.length ? html`<details class="bol-evs"><summary>${joinEs(inst) || '—'} <span class="muted small">(${evs.length} ${evs.length === 1 ? 'aviso' : 'avisos'})</span></summary>
      <ul>${evs.map((e) => html`<li>${evChip(s, e)} ${tituloYDatos(e, e.title)}
        <span class="muted small">${e.institution}${e.alsoBy?.length ? ` (también ${e.alsoBy.join(', ')})` : ''} · ${e.phase === 'proxima' && Date.parse(e.from) > now ? `desde ${when(e.from)}` : e.until ? `${Date.parse(e.until) < now ? 'venció' : 'el aviso termina'} ${when(e.until)}` : 'en curso'}${e.approx ? ' · ≈ lugar aproximado' : ''}</span></li>`)}</ul></details>` : '—'}</td>
    <td data-label="Riesgo CENEPRED" class="small">${sc.districts ? html`<span class="bol-risk" role="img" aria-label="${pct} % de sus distritos en riesgo muy alto"><span style="width:${pct}%"></span></span>${F.fmtNumber(sc.muyAlto)} muy alto · ${F.fmtNumber(sc.alto)} alto <span class="muted">de ${F.fmtNumber(sc.districts)}</span>` : html`<span class="muted">sin escenario</span>`}</td>
    <td data-label="Daños 72 h" class="num">${damageCount(s)}</td></tr>`;
}

/** Qué filas se muestran: las diez primeras con aviso, las 25, o las de un nivel (contadores). */
function visibleRows(doc, st) {
  if (st.level !== null) return doc.segments.filter((s) => s.rank === st.level && !s.ended);
  return st.all ? doc.segments : doc.segments.filter((s) => s.rank >= 0).slice(0, TOP);
}

/** Sin filas. Un aviso sin un departamento legible no está en ninguna: lo dice la nota (``unplaced_text``, boletin.py). Con «en rojo» elegido y la pestaña abierta, al terminar el último rojo la tabla decía que ningún
 * departamento tiene avisos, con otros en naranja o a la espera de la próxima actualización. */
export const emptyText = (st, doc) => (st.level === null ? doc?.unplaced || 'Ningún departamento tiene avisos oficiales vigentes o próximos relacionados con El Niño.'
  : 'Ningún departamento tiene ahora el nivel elegido. Toque «Quitar el filtro» para ver los demás.');

function tableHead(doc, st) {
  const rated = doc.segments.filter((s) => s.rank >= 0);
  if (st.level !== null) return `Departamentos ${LEVEL_WORD[st.level]} (${visibleRows(doc, st).length})`;
  if (st.all) return 'Los 25 departamentos, por criticidad';
  return `Los ${Math.min(TOP, rated.length) || ''} departamentos más críticos`;
}

/** Aviso de empate: con 19 en rojo, los diez primeros no son «los diez en rojo»; se dice cuántos quedan fuera.
 * Los que ya vencieron no cuentan: su nota va arriba y el filtro de un nivel no los muestra. En papel no hay botón que los
 * muestre, así que se nombran. */
export function tieNote(doc, st) {
  if (st.all || st.level !== null) return '';
  const rated = doc.segments.filter((s) => s.rank >= 0 && !s.ended);
  if (rated.length <= TOP) return '';
  const cut = rated[TOP - 1].rank;
  const same = rated.filter((s) => s.rank === cut).length;
  const shown = rated.slice(0, TOP).filter((s) => s.rank === cut).length;
  const fuera = (list) => html`<span class="solo-papel">${joinEs(list.map((s) => s.name))}.</span>`;
  if (same <= shown) return html`<p class="small muted">Y ${rated.length - TOP} departamentos más con avisos<span class="no-print">.</span><span class="solo-papel">: </span>${fuera(rated.slice(TOP))}</p>`;
  const otros = rated.slice(TOP).filter((s) => s.rank === cut);
  return html`<p class="small bol-tie">${raw(ICON.info)} <span>Hay ${same} departamentos ${LEVEL_WORD[cut]}: aquí van ${shown}<span class="no-print">, por el orden de abajo</span>.<span class="solo-papel"> ${otros.length === 1 ? 'Falta' : 'Faltan'} </span>${fuera(otros)}</span> <button type="button" class="linkish" data-level-go="${cut}">Ver los ${same}</button></p>`;
}

function table(doc, st, now) {
  const events = Object.fromEntries((doc.events || []).map((e) => [e.key, e]));
  const rows = visibleRows(doc, st);
  const green = doc.segments.filter((s) => s.rank < 0);
  return html`<div class="table-wrap"><table class="data bol-table"><caption class="visually-hidden">${tableHead(doc, st)}. Orden: ${(doc.order || []).join('; ')}</caption>
    <thead><tr><th scope="col">#</th><th scope="col">Departamento</th><th scope="col">Qué podría pasar · dónde</th><th scope="col">Cuándo</th><th scope="col">Fuente oficial</th><th scope="col">Distritos en riesgo (CENEPRED)</th><th scope="col">Daños 72 h</th></tr></thead>
    <tbody>${rows.length ? rows.map((s) => segRow(s, events, now)) : html`<tr><td colspan="7">${emptyText(st, doc)}</td></tr>`}</tbody></table></div>
    ${tieNote(doc, st)}
    ${!st.all && st.level === null && !doc.unplaced && green.length ? html`<p class="muted small bol-green">Sin avisos relacionados con El Niño: ${joinEs(green.map((s) => s.name))}.</p>` : ''}`;
}

/** Las correcciones que valen hoy (python/enso/correcciones.py): quien vio el error en el sitio también se entera. En papel, solo
 * el título, para que la hoja siga siendo una. */
function correctionsBlock(doc) {
  return (doc.corrections || []).map((x) => html`<div class="bol-changes bol-fix" role="note"><h3>${x.subject}</h3>
    <div class="no-print">${x.inForce?.length ? html`<p>Avisos oficiales que rigen o se esperan ahí:</p><ul>${x.inForce.map((f) => html`<li>${f.text}</li>`)}</ul>` : ''}
      <p>Qué dijimos y qué decía el aviso:</p><ul>${(x.rows || []).map((r) => html`<li>${r.text}</li>`)}</ul>
      ${(x.paragraphs || []).map((t) => html`<p>${t}</p>`)}<p><a href="${safeUrl(x.url)}" rel="noopener" target="_blank">${x.linkText}</a></p></div>
    <p class="print-only">Detalle en la pestaña Boletín del sitio.</p></div>`);
}

/** El enlace de un cambio a lo que publicó la institución (``_official_link``, boletin.py). */
const officialLink = (c) => (c.url ? html` <a href="${safeUrl(c.url)}" target="_blank" rel="noopener">Fuente oficial</a>` : '');

function changesBlock(doc) {
  const ch = (doc.changes || []).filter((c) => c.rule !== 'inicial');
  if (!ch.length) return '';
  const same = doc.editionAt && doc.editionAt !== doc.cutoff, { van, faltan } = corta(ch, 6);
  return html`<div class="bol-changes" role="note"><strong>Qué cambió en la edición N° ${doc.edition}${same ? ` (${when(doc.editionAt)})` : ''}:</strong><ul>${van.map((c) => html`<li><span class="lvl lvl-s lvl-${TIER[c.tier]?.[1] || 'un'}">${TIER[c.tier]?.[0] || c.tier}</span> ${c.text}${officialLink(c)}</li>`)}</ul>${ch.length > 3 ? html`<p class="print-only">Y ${ch.length - 3} más, en la pestaña Boletín del sitio.</p>` : ''}${faltan ? html`<p class="small no-print">Y ${faltan} cambios más. <button type="button" class="linkish" data-open="bol-recent">Ver todos los cambios</button></p>` : ''}</div>`;
}

function enfenLine(doc, now) {
  const e = doc.enso?.enfen;
  const n = doc.enso?.noaa;
  if (!e && !n) return '';
  const late = e && !e.stale && e.next && Date.parse(e.next) + 864e5 < now;
  return html`<div class="bol-enfen">${e ? html`<span class="tag">ENFEN</span> <strong>${e.status}</strong> <span class="muted small">${e.url ? html`<a href="${safeUrl(e.url)}" rel="noopener" target="_blank">Comunicado oficial${e.number ? ` N° ${e.number}` : ''}</a>` : `Comunicado oficial${e.number ? ` N° ${e.number}` : ''}`}${e.issued ? `, ${F.fmtDate(e.issued)}` : ''}${e.next ? ` · próximo: ${F.fmtDate(e.next)}` : ''}</span>${e.stale || late ? html` <span class="tag tag-prelim">ya debió salir uno nuevo</span>` : ''}` : ''}
    ${n ? html`<span class="bol-noaa small muted">· NOAA: ${n.url ? html`<a href="${safeUrl(n.url)}" rel="noopener" target="_blank">${n.status}</a>` : n.status}</span>` : ''}</div>`;
}

function sourcesLine(doc) {
  const s = doc.sources || {};
  if (!s.total) return html`<span class="tag tag-stale">no se leyó ninguna fuente de avisos</span>`;
  if (s.ok < s.total) return html`<span class="tag tag-prelim" title="${(s.failed || []).join(', ')}">${s.ok} de ${s.total} fuentes de avisos respondieron</span>`;
  return `${s.ok} de ${s.total} fuentes de avisos respondieron`;
}

function variantSwitch(variant) {
  return html`<div class="seg bol-variant no-print" role="group" aria-label="Forma del boletín">${VARIANTS.map(([v, l]) => html`<button type="button" data-variant="${v}" aria-pressed="${String(v === variant)}">${l}</button>`)}</div>`;
}

function topHeader(doc, st, lead = true) {
  const same = doc.editionAt && doc.editionAt !== doc.cutoff;
  return html`<header class="bol-top"><div><div class="eyebrow">Boletín de eventos El Niño · Perú</div><h2 id="bol-h">Edición N° ${doc.edition}${same ? html` <span class="bol-ed-date">del ${when(doc.editionAt)}</span>` : ''}</h2>
      <p class="muted small">${same ? 'Sin cambios desde entonces · revisado' : 'Corte:'} ${when(doc.cutoff)} (hora de Lima)${doc.momentAt ? html` · <span class="bol-moment">niveles de cada departamento según esos avisos desde el ${when(doc.momentAt)}</span>` : ''} · ${sourcesLine(doc)}</p></div>
      ${counters(doc.counts, st.level)}</header>
    <p class="bol-scope small muted no-print">Cuenta solo los avisos de lluvias, huaicos, inundaciones y oleaje. El <a href="#/noticias?ver=mapa">mapa de alertas</a> suma calor, viento, incendios y sismos, por eso puede tener más departamentos en rojo.</p>
    ${lead && doc.summary ? html`<p class="bol-summary"><strong>En una frase:</strong> ${doc.summary}</p>` : ''}`;
}

function bottom(doc, st, now) {
  return html`<section class="bol-bottom" data-tour-id="boletin-top" aria-labelledby="bol-top-h">
      <div class="section-head"><h3 id="bol-top-h">${tableHead(doc, st)}</h3>
        <div class="bol-tbl-ctl no-print">${st.level !== null ? html`<button type="button" class="linkish" data-level="${st.level}">Quitar el filtro</button>` : ''}
        <button type="button" class="linkish" id="bol-all" aria-pressed="${String(st.all)}">${st.all ? 'Ver solo los diez primeros' : 'Ver los 25 departamentos'}</button></div></div>
      ${table(doc, st, now)}
      <p class="muted small bol-order"><strong>Orden:</strong> ${(doc.order || []).join('; ')}. Los niveles son los de cada institución (SENAMHI, INDECI, DHN, IGP, ANA); el boletín no emite alertas propias ni calcula probabilidades: las de arriba son del ENFEN. Ante una emergencia, siga al INDECI, al SENAMHI y a su municipalidad.</p>
    </section>`;
}

const footer = html`<footer class="bol-foot small muted">Observatorio ENSO Perú · datos abiertos: <a href="data/boletin.json">boletín (archivo de datos JSON)</a> · <a href="data/boletin.xml">canal Atom</a> · <a href="#/noticias?ver=mapa">mapa de alertas de la última actualización</a></footer>`;

/** A y B: la hoja clásica, con el mapa del Perú o el mosaico. */
function sheet(doc, geo, st, now) {
  const useTiles = st.variant === 'mosaico' || !geo;
  const map = useTiles ? tileMap(doc.segments, st.sel, now) : svgMap(geo, doc.segments, st.sel, now);
  return html`<article class="bol-sheet card" id="bol-sheet" data-form="${st.variant}" aria-labelledby="bol-h">
    ${topHeader(doc, st)}
    ${enfenLine(doc, now)}
    ${correctionsBlock(doc)}
    ${changesBlock(doc)}
    <div class="bol-half" data-tour-id="boletin-map">
      <div class="bol-map"><div class="bol-map-head"><strong>Nivel más alto de los avisos oficiales</strong>${variantSwitch(st.variant)}</div>
        ${st.variant === 'mapa' && !geo ? html`<p class="small muted">${geo === null ? 'No se pudo cargar el mapa del Perú' : 'El mapa del Perú está tardando'}: se muestra el mosaico.</p>` : ''}
        ${map}<div id="bol-dep" aria-live="polite"></div>${legend(doc, now)}${useTiles ? abbrList(doc.segments) : ''}</div>
      <div class="bol-what"><h3>Qué se viene</h3>${headline(doc)}${probBars(doc)}${guidance(doc, true)}</div>
    </div>
    ${bottom(doc, st, now)}
    ${footer}
  </article>`;
}

// ---------------------------------------------------------------------------------------------------- versión C
const LADDER = [['No activo', 'Condiciones normales'], ['Vigilancia', 'Es probable que se desarrolle'], ['Alerta', 'Está en curso o es inminente']];

function ladder(doc) {
  const e = doc.enso?.enfen;
  if (!e) return '';
  const step = Number.isInteger(e.step) ? e.step : null;
  const what = e.phase === 'nina' ? 'La Niña Costera' : 'El Niño Costero';
  return html`<section class="fc-status" aria-labelledby="fc-st-h"><div class="fc-st-txt"><div class="eyebrow" id="fc-st-h">Estado oficial del ENFEN · ${what}</div>
      <strong class="fc-st-now">${e.status}</strong>
      <div class="small muted">${e.url ? html`<a href="${safeUrl(e.url)}" rel="noopener" target="_blank">Comunicado oficial${e.number ? ` N° ${e.number}` : ''}</a>` : 'Comunicado oficial'}${e.issued ? `, ${F.fmtDate(e.issued)}` : ''}${e.next ? ` · próximo: ${F.fmtDate(e.next)}` : ''}${doc.enso?.noaa ? ` · NOAA: ${doc.enso.noaa.status}` : ''}</div>${e.stale ? html`<span class="tag tag-prelim">ya debió salir uno nuevo</span>` : ''}</div>
    <ol class="fc-ladder" aria-label="Escala del sistema de alerta del ENFEN">${LADDER.map(([l, t], i) => html`<li class="${i === step ? 'on' : ''}${step !== null && i < step ? ' past' : ''}" ${i === step ? 'aria-current="step"' : ''}><strong>${l}</strong><span>${t}</span></li>`)}</ol></section>`;
}

function keyMessages(doc) {
  const first = (t) => (t.match(/^.*?[.!?](\s|$)/) || [t])[0].trim();
  const lines = (doc.headline || []).map((h) => html`<li><strong>${h.title}:</strong> ${first(h.text)}</li>`);
  return html`<section class="fc-key" aria-labelledby="fc-key-h"><h3 id="fc-key-h">El boletín en 30 segundos</h3>${doc.summary ? html`<p class="fc-lead">${doc.summary}</p>` : ''}<ul>${lines}</ul></section>`;
}

function timelineBlock(doc, sel) {
  const tl = doc.timeline || [];
  if (!tl.length) return '';
  return html`<section class="fc-when" aria-labelledby="fc-when-h"><h3 id="fc-when-h">Cuándo</h3><ol class="fc-tl">${tl.map((w) => html`<li><div class="fc-tl-h"><strong>${w.label}</strong><span class="small ${w.deps.length ? 'muted' : 'fc-nada'}">${w.deps.length || 'ninguno'}</span></div>
      <div class="fc-chips">${w.deps.length ? w.deps.map((d) => html`<button type="button" class="fc-chip d-${LV[d.rank]}${sel === d.code ? ' sel' : ''}" data-pick="${d.code}" aria-pressed="${String(sel === d.code)}">${d.name}</button>`) : html`<span class="small muted">Todavía no hay avisos para este plazo.</span>`}</div></li>`)}</ol>
    <p class="small muted">El nivel más alto de cada departamento en cada plazo, según el inicio y el fin de los avisos oficiales allí. No es un pronóstico propio: los avisos salen con pocos días de anticipación, y un plazo sin avisos puede tenerlos mañana.</p></section>`;
}

function probStack(doc) {
  const p = (doc.enso?.probabilities || []).find((x) => x.region === 'nino12');
  if (!p || !(p.all || []).length) return probBars(doc);
  return html`<section class="fc-prob" aria-labelledby="fc-prob-h"><h3 id="fc-prob-h">Probabilidad para el verano (ENFEN)</h3>
    <div class="fc-stack" role="img" aria-label="${p.all.map((x) => `${x.label} ${x.pct} %`).join(', ')}">${p.all.map((x, i) => html`<span class="fc-s${Math.min(i, 7)} cat-${x.category}" style="flex:${x.pct}" title="${x.label}: ${x.pct} %">${x.pct >= 12 ? `${x.pct} %` : ''}</span>`)}</div>
    <ul class="fc-stack-key small">${p.all.map((x) => html`<li><span class="sw cat-${x.category}"></span>${x.label}: <strong>${x.pct} %</strong></li>`)}</ul>
    <p class="small muted">Costa del Perú (Niño 1+2), ${p.url ? html`<a href="${safeUrl(p.url)}" rel="noopener" target="_blank">informe técnico N° ${p.informe}</a>` : `informe técnico N° ${p.informe}`}${p.page ? `, pág. ${p.page}` : ''}.</p></section>`;
}

function depCards(doc, st, now) {
  const events = Object.fromEntries((doc.events || []).map((e) => [e.key, e]));
  const rows = visibleRows(doc, st);
  if (!rows.length) return html`<p>${emptyText(st, doc)}</p>`;
  return html`<ol class="fc-cards">${rows.map((s) => {
    const sc = s.scenario;
    const pct = sc.districts ? Math.round((100 * sc.muyAlto) / sc.districts) : 0;
    const n = s.events.filter((k) => events[k]).length;
    return html`<li class="fc-card bc-${LV[s.rank]}-edge${segExpired(s, now) ? ' gone' : ''}${st.sel === s.code ? ' sel' : ''}" data-dep="${s.code}">
      <div class="fc-card-h"><span class="fc-pos">${s.position}</span><button type="button" class="linkish bol-name" data-pick="${s.code}" aria-pressed="${String(st.sel === s.code)}">${s.name}</button>${chip(s, true)}</div>
      <p class="fc-what">${peligros(s) || 'Sin avisos de El Niño'}</p>
      <dl class="fc-facts small"><div><dt>Cuándo</dt><dd>${segWhen(s, now)}</dd></div>
        <div><dt>Fuente</dt><dd>${joinEs(s.institutionsAll || s.institutions) || '—'}${n ? ` (${n})` : ''}</dd></div>
        <div><dt>Riesgo CENEPRED</dt><dd>${sc.districts ? html`<span class="bol-risk" role="img" aria-label="${pct} % muy alto"><span style="width:${pct}%"></span></span>${pct} % muy alto` : 'sin escenario'}</dd></div>
        <div><dt>Daños 72 h</dt><dd>${damageCount(s)}</dd></div></dl></li>`;
  })}</ol>`;
}

function ficha(doc, st, now) {
  return html`<article class="bol-sheet bol-ficha card" id="bol-sheet" data-form="ficha" aria-labelledby="bol-h">
    ${topHeader(doc, st, false)}
    <div class="fc-switch">${variantSwitch(st.variant)}</div>
    ${ladder(doc)}
    ${correctionsBlock(doc)}
    ${changesBlock(doc)}
    <div class="fc-grid" data-tour-id="boletin-map">
      ${keyMessages(doc)}
      <section class="fc-map" aria-labelledby="fc-map-h"><h3 id="fc-map-h">Dónde</h3>${tileMap(doc.segments, st.sel, now, true)}<div id="bol-dep" aria-live="polite"></div></section>
    </div>
    <div class="fc-grid2">${timelineBlock(doc, st.sel)}${probStack(doc)}</div>
    ${guidance(doc)}
    <section class="bol-bottom" data-tour-id="boletin-top" aria-labelledby="bol-top-h">
      <div class="section-head"><h3 id="bol-top-h">${tableHead(doc, st)}</h3>
        <div class="bol-tbl-ctl no-print">${st.level !== null ? html`<button type="button" class="linkish" data-level="${st.level}">Quitar el filtro</button>` : ''}
        <button type="button" class="linkish" id="bol-all" aria-pressed="${String(st.all)}">${st.all ? 'Ver solo los diez primeros' : 'Ver los 25 departamentos'}</button></div></div>
      ${depCards(doc, st, now)}${tieNote(doc, st)}
      <p class="muted small bol-order"><strong>Orden:</strong> ${(doc.order || []).join('; ')}. Los niveles son los de cada institución; el boletín no emite alertas propias. Ante una emergencia, siga al INDECI, al SENAMHI y a su municipalidad.</p>
    </section>
    ${footer}
  </article>`;
}

// ---------------------------------------------------------------------------------------------- tarjeta y correo
const fmtDay = new Intl.DateTimeFormat('es-PE', { timeZone: 'America/Lima', day: 'numeric', month: 'long', year: 'numeric' });
/** De qué es un reporte que no es de una emergencia de estas horas. Solo el día, con su año: la hora puede no venir en el reporte. */
const factText = (r) => (r.fact === 'inminente' ? 'peligro inminente: todavía no ocurre' : r.occurred ? `ocurrió el ${fmtDay.format(new Date(r.occurred))}` : 'no se leyó cuándo ocurrió; puede ser reciente');

const OTHER_FACTS = new Set(['anterior', 'inminente', 'sin-fecha']);

/** Los reportes que publicó el INDECI en estas horas y no son de una emergencia ocurrida en ellas: primero lo que viene o puede ser de hoy. */
function otherReports(all) {
  if (!all.length) return '';
  const viejo = (r) => r.fact === 'anterior', reps = [...all.filter((r) => !viejo(r)), ...all.filter(viejo)], { van, faltan } = corta(reps, 4);
  const lista = (rs) => html`<ul class="small">${rs.map((r) => html`<li>${tituloYDatos(r, r.title)} <span class="muted">(${factText(r)})</span></li>`)}</ul>`;
  return html`<p class="small"><strong>${reps.length === 1 ? 'Otro reporte publicado' : 'Otros reportes publicados'} en esas horas: ${reps.length}</strong></p>${lista(van)}
    ${faltan ? html`<details class="small"><summary>Ver ${faltan} reportes más</summary>${lista(reps.slice(van.length))}</details>` : ''}`;
}

/** Dos huaicos del mismo distrito salen del COEN con el mismo título, y en la tarjeta parecían uno repetido. */
function dayIfRepeated(r, reps) {
  return r.occurred && reps.some((x) => x !== r && x.title === r.title) ? html` <span class="muted">(${fmtDay.format(new Date(r.occurred))})</span>` : '';
}

/** Los reportes de daños de un departamento. ``s.reports`` cuenta los de hechos ocurridos en 72 h que hay en feed.json; la lista de una
 * edición de antes traía solo los 30 más nuevos del país, y un departamento con reportes podía decir que no tenía. */
function damageReports(s, all) {
  const reps = all.filter((r) => !OTHER_FACTS.has(r.fact)), resto = all.filter((r) => OTHER_FACTS.has(r.fact)), otros = otherReports(resto);
  const ninguna = resto.some((r) => r.fact === 'sin-fecha') ? 'Ninguna emergencia con fecha' : 'Sin emergencias ocurridas';
  if (!s.reports) return html`<p class="small muted">${ninguna} en las 72 h anteriores al corte, según los reportes del INDECI.</p>${otros}`;
  const { van, faltan } = corta(reps, 4), fuera = s.reports - reps.length;
  const lista = (rs) => html`<ul class="small">${rs.map((r) => html`<li>${tituloYDatos(r, r.title)}${dayIfRepeated(r, reps)}</li>`)}</ul>`;
  return html`<p class="small"><strong>Emergencias ocurridas en las 72 h anteriores al corte (INDECI): ${s.reports}</strong></p>${lista(van)}
    ${faltan ? html`<details class="small"><summary>Ver ${faltan} reportes más</summary>${lista(reps.slice(van.length))}</details>` : ''}
    ${fuera > 0 ? html`<p class="small muted">Y ${fuera} más en <a href="#/noticias">Noticias</a>.</p>` : ''}${otros}`;
}

export function depDetail(doc, code, now) {
  const s = doc.segments.find((x) => x.code === code);
  if (!s) return '';
  const events = Object.fromEntries((doc.events || []).map((e) => [e.key, e]));
  const evs = s.events.map((k) => events[k]).filter(Boolean), { van, faltan } = corta(evs, 5);
  const avisos = (list) => html`<ul class="small">${list.map((e) => html`<li>${tituloYDatos(e, e.title)} <span class="muted">(${e.institution}, ${lowerFirst(evLevel(s, e).label)})</span></li>`)}</ul>`;
  const reps = (doc.reports || []).filter((r) => (r.deps || []).includes(code));
  const sc = s.scenario;
  return html`<div class="bol-depcard" role="region" aria-label="${s.name}"><div class="section-head"><strong>${s.position}. ${s.name}</strong> ${chip(s, true)}<button type="button" class="linkish" data-close>Cerrar</button></div>
    ${s.rank < 0 ? html`<p class="small">${doc.unplaced || 'Ninguna institución tiene un aviso vigente o próximo relacionado con El Niño aquí. No quiere decir que no haya peligro.'}</p>`
      : html`<p class="small">${s.hazards.join(' · ')} · ${segWhen(s, now)}${s.places.length ? ` · ${joinEs(s.places)}` : ''}</p>
        ${avisos(van)}${faltan ? html`<details class="small"><summary>Ver ${faltan} avisos más</summary>${avisos(evs.slice(van.length))}</details>` : ''}`}
    ${damageReports(s, reps)}
    <p class="small muted">${sc.districts ? `CENEPRED: ${F.fmtNumber(sc.muyAlto)} de ${F.fmtNumber(sc.districts)} distritos en riesgo muy alto y ${F.fmtNumber(sc.alto)} en alto.` : 'Sin escenario del CENEPRED para este departamento.'} <a href="#/zona?area=${s.code}">Ver ${s.name} en Mi zona</a></p></div>`;
}

function subForm(doc) {
  const deps = doc.segments.slice().sort((a, b) => a.name.localeCompare(b.name, 'es'));
  return html`<form id="bol-sub" class="bol-sub" novalidate data-t0="${Date.now()}">
    <h3 id="bol-sub-h">Recibir el boletín por correo</h3>
    <p class="small">Gratis. Le mandamos un correo para confirmar (doble confirmación): sin ese clic no recibe nada. Cada correo trae un enlace para darse de baja con un clic.</p>
    <div id="bol-sub-note" role="status" tabindex="-1"></div>
    <label class="bol-field"><span>Correo electrónico</span><input type="email" name="email" autocomplete="email" inputmode="email" required maxlength="254" placeholder="nombre@ejemplo.pe"></label>
    <fieldset class="bol-freq"><legend>¿Cuándo quiere recibirlo?</legend>${FREQ.map(([v, l, t], i) => html`<label><input type="radio" name="frecuencia" value="${v}" ${i === 0 ? 'checked' : ''}><span><strong>${l}</strong><br><span class="small muted">${t}</span></span></label>`)}</fieldset>
    <details class="bol-deps"><summary>Solo me interesan algunos departamentos (opcional)</summary><p class="small muted">Sin marcar ninguno, recibe los cambios de todo el país. Los cambios del ENFEN llegan siempre.</p>
      <div class="bol-deps-grid">${deps.map((s) => html`<label><input type="checkbox" name="deps" value="${s.code}"> ${s.name}</label>`)}</div></details>
    <label class="bol-hp" aria-hidden="true">Sitio web<input type="text" name="sitio_web" tabindex="-1" autocomplete="off"></label>
    <label class="bol-consent"><input type="checkbox" name="acepto" required><span>Acepto que el Observatorio guarde mi correo y mis preferencias solo para mandarme este boletín (Ley 29733).</span></label>
    <p class="small"><button type="button" class="linkish" data-open="bol-privacy">Cómo se usan mis datos y por dónde pasan</button></p>
    <div class="bol-sub-row"><button type="submit" class="btn">${raw(ICON.bell)} Suscribirme</button><span class="small" id="bol-sub-st" role="status" aria-live="polite"></span></div>
  </form>`;
}

function deliveryCard(doc) {
  const recent = doc.recent || [];
  return html`<section class="card no-print bol-deliver" aria-labelledby="bol-rules-h" data-tour-id="boletin-rules"><h2 id="bol-rules-h">Recibir el boletín</h2>
    <div class="bol-deliver-grid">${subForm(doc)}
      <div class="bol-other"><h3>Otras formas</h3><ul>
        <li><a href="data/boletin.xml">Canal Atom</a> para lectores de noticias, Slack, Teams o IFTTT: no pide ningún dato.</li>
        <li>«Compartir por WhatsApp» (arriba) manda el resumen al chat o grupo que elija. El envío automático por WhatsApp necesita la API de pago de Meta y queda para una segunda fase.</li>
        <li><a href="data/boletin-correo.html" target="_blank" rel="noopener">Así se ve el correo</a>, con un mapa de cuadros que se lee en cualquier programa de correo.</li></ul>
        <h3 id="bol-privacy" tabindex="-1">Sus datos</h3><p class="small">Se guardan su correo, la frecuencia y los departamentos que elija, su aceptación, las fechas (cuándo se anotó, confirmó o cambió algo) y cuántos correos de confirmación se le mandaron. Para frenar abusos se guarda también, hasta el día siguiente, un código que sale de su conexión y no muestra su dirección IP. No se usan para otra cosa.</p>
        <p class="small">La lista está en Cloudflare, que aloja este sitio. Para mandarle el boletín, su correo y lo que eligió pasan por un servidor de envíos (n8n, en Amazon Web Services) en Estados Unidos, que administra un colaborador del Observatorio, y por Gmail, de Google.<span id="bol-via"> El correo para confirmar puede salir por Resend, otra empresa de Estados Unidos.</span> Cloudflare y Google son empresas de Estados Unidos: sus datos salen del Perú.</p>
        <p class="small">Una suscripción sin confirmar se borra a los 7 días y darse de baja borra la suya de la lista. Los correos ya enviados no se borran con la baja: quedan en la cuenta de Gmail que los mandó hasta que alguien los borre a mano, y en el registro del servidor de envíos, que también guarda copias de la lista, hasta que se limpia solo (lo habitual son dos semanas). Cada correo trae un enlace para ver y cambiar sus preferencias y otro para darse de baja (Ley 29733 de Protección de Datos Personales).</p></div></div>
    <details class="more"><summary>Cuándo llega un correo</summary><p>Cada actualización arma una edición nueva solo si algo cambió.</p>
      <div class="table-wrap"><table class="data bol-rules"><thead><tr><th scope="col">Situación</th><th scope="col">Qué se hace</th></tr></thead>
      <tbody>${(doc.rules || []).map((r) => html`<tr><td>${r.when}</td><td><span class="lvl lvl-s lvl-${TIER_MAIL[r.tier]?.[1] || 'un'}">${TIER_MAIL[r.tier]?.[0] || r.tier}</span></td></tr>`)}</tbody></table></div></details>
    ${recent.length > 1 ? html`<details class="more" id="bol-recent"><summary>Ediciones anteriores y sus cambios (${recent.length})</summary><ol class="bol-recent">${recent.map((r) => html`<li><details><summary><strong>N° ${r.edition}</strong> · ${when(r.at)} · ${(r.changes || []).length} ${(r.changes || []).length === 1 ? 'cambio' : 'cambios'}</summary><ul>${(r.changes || []).map((c) => html`<li>${c.text}${officialLink(c)}</li>`)}</ul></details></li>`)}</ol></details>` : ''}
  </section>`;
}

// ------------------------------------------------------------------------------------- confirmación, baja, prefs
const API = 'api/boletin/';
/** Sin respuesta no se sabe si un pedido (``body``) se hizo: decir «no se pudo» era falso cuando solo se perdió la respuesta. */
const noAnswer = (body) => `El servicio de suscripción no contestó${body ? ' y no se sabe si el pedido se hizo' : ''}. Inténtelo de nuevo en un momento.`;
/** Un pedido al servicio de suscripción. Lo que contesta otro (una página de aviso, un proxy, el 404 del sitio) no dice
 * nada de la suscripción: ni un 200 ajeno es «hecho», ni un 404 ajeno es «no existe» (``absent``: ahora no hay servicio en
 * esta dirección). Sin respuesta en ``ms``, se deja de esperar (un teléfono de antes de 2022 espera lo que tarde). */
async function api(path, body, ms = 20000) {
  let r, j;
  try {
    r = await fetch(API + path, { signal: AbortSignal.timeout?.(ms), ...(body ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : { cache: 'no-store' }) });
    j = await r.json().catch(() => null);
  } catch (e) {
    return { ok: false, status: 0, error: e.name === 'TimeoutError' ? noAnswer(body) : 'No hay conexión con el servidor. Inténtelo de nuevo en un momento.' };
  }
  if (typeof j?.ok === 'boolean') return { error: noAnswer(body), ...j, status: r.status, ok: r.ok && j.ok };
  const absent = [404, 405].includes(r.status);
  return { ok: false, status: r.status, absent, error: absent ? 'Ahora no hay servicio de suscripción en esta dirección. Inténtelo más tarde.' : noAnswer(body) };
}

/** Por qué no sirvió el enlace de un correo. Apagado, el servicio contesta a quien quiere suscribirse («todavía no está
 * habilitada»); a quien ya recibe el boletín y quiere darse de baja, eso le diría que no se puede. */
const whyNot = (r) => (r.status === 503 ? 'El servicio de suscripción no funciona en este momento. Inténtelo de nuevo más tarde.' : r.error);

/** Apagar un botón mientras se pide le quita el foco, y el teclado quedaba en ninguna parte: si nadie lo movió, vuelve a ``el``
 * (el botón o, si ya no se usa, el mensaje de lo que pasó). */
const giveBack = (had, el) => { if (had && document.activeElement === document.body) el?.focus({ preventScroll: true }); };

/** El panel de un enlace del correo: confirmar, darse de baja o cambiar preferencias. Siempre con un botón: los
 * filtros de correo abren los enlaces solos y un GET no puede confirmar ni dar de baja a nadie. */
function tokenPanel(kind) {
  const T = {
    confirmar: ['Confirmar la suscripción', 'Falta un paso: confirme que quiere recibir el boletín de eventos El Niño en este correo.', 'Confirmar'],
    baja: ['Darse de baja', '¿Dejar de recibir el boletín? Se borra su correo de la lista.', 'Darme de baja'],
    preferencias: ['Sus preferencias', 'Cambie cuándo recibe el boletín y de qué departamentos.', 'Guardar'],
  }[kind];
  return html`<section class="card bol-token" id="bol-token" aria-labelledby="bol-token-h"><h2 id="bol-token-h">${T[0]}</h2><p>${T[1]}</p>
    <div id="bol-token-body"></div>
    <div class="bol-sub-row"><button type="button" class="btn" id="bol-token-go">${T[2]}</button><span class="small" id="bol-token-st" role="status" aria-live="polite" tabindex="-1"></span></div></section>`;
}

/** Quita el enlace del correo de la dirección cuando ya se usó (confirmar, dar de baja). Sin esto, al recargar volvía
 * a pedir «Falta un paso: confirme…» a quien ya confirmó, o «¿Dejar de recibir?» a quien ya se dio de baja, y la
 * clave de su suscripción quedaba en el historial y en lo que se copia de la barra (con la de baja, cualquiera que
 * la reciba da de baja a esa persona). Las preferencias se quedan, porque se pueden volver a cambiar, aunque con esa
 * clave también se puede borrar la suscripción (T100 en docs/TRADEOFFS.md). */
/** Dueño de la dirección del Boletín pintado (se renueva en cada pintado, ``after``). */
let OWNER = null;

function dropToken(kind) {
  const p = params();
  p.delete(kind);
  OWNER?.replace(p); // tras la respuesta del servidor, la persona puede estar ya en otra pestaña (E26)
}

/** «Borrar mis datos y darme de baja». Mientras se pide, los dos botones esperan: con dos toques seguidos, el segundo
 * pedido ya no encontraba la fila y su respuesta tapaba el «se borró» del primero. */
function wireErase({ token, go, st, body }) {
  const del = $('#bol-token-del', body);
  del.addEventListener('click', async () => {
    const had = document.activeElement === del;
    del.disabled = go.disabled = true;
    st.textContent = 'Un momento…';
    const r = await api('baja', { t: token });
    if (r.ok) {
      dropToken('preferencias');
      body.innerHTML = '';
    } else del.disabled = go.disabled = false;
    st.textContent = r.ok ? 'Listo: se borró su correo de la lista. No recibirá más boletines.' : whyNot(r);
    giveBack(had, r.ok ? st : del);
  });
}

/** Las preferencias marcadas, como se mandan. */
const chosenPrefs = (body) => ({
  frecuencia: $('input[name="frecuencia"]:checked', body)?.value || 'todo',
  deps: $$('input[name="deps"]:checked', body).map((i) => i.value),
});

/** Qué falta guardar. «Preferencias guardadas.» seguía a la vista después de marcar otro departamento: quien lo leía cerraba
 * la página creyendo que ya estaba. Devuelve qué decir cuando el servidor aceptó lo que se mandó. */
function watchPrefs({ st, body }) {
  let kept = JSON.stringify(chosenPrefs(body));
  const same = () => JSON.stringify(chosenPrefs(body)) === kept;
  body.addEventListener('change', () => { st.textContent = same() ? '' : 'Hay cambios sin guardar.'; });
  return (sent) => { kept = JSON.stringify(sent); return same() ? 'Preferencias guardadas.' : 'Se guardó lo anterior. Hay cambios sin guardar.'; };
}

/** Las preferencias de este enlace, o null si el servicio dice que no hay una suscripción activa. Cualquier otra falla se
 * puede reintentar con el mismo botón: un corte de un momento decía «No se encontró la suscripción» y dejaba a la persona
 * sin forma de cambiar nada ni de darse de baja. ``had``: la persona estaba en «Reintentar». */
async function askPrefs({ token, go, st }) {
  const label = go.textContent;
  for (let had = false; ;) {
    go.disabled = true;
    st.textContent = 'Un momento…';
    const r = await api(`preferencias?t=${encodeURIComponent(token)}`);
    const again = !r.ok && (r.status !== 404 || r.absent);
    st.textContent = r.ok ? '' : whyNot(r);
    go.textContent = again ? 'Reintentar' : label;
    go.disabled = !r.ok && !again;
    if (!again) {
      if (!r.ok) giveBack(had, st);
      return r.ok ? { ...r, had } : null;
    }
    giveBack(had, go);
    await new Promise((res) => { go.addEventListener('click', res, { once: true }); });
    had = document.activeElement === go;
  }
}

async function wireToken(kind, token) {
  const go = $('#bol-token-go');
  const st = $('#bol-token-st');
  const body = $('#bol-token-body');
  if (!go) return;
  if (!/^[A-Za-z0-9_-]{20,200}$/.test(token)) { st.textContent = 'El enlace está incompleto. Cópielo entero desde el correo.'; go.disabled = true; return; }
  let saved = null;
  if (kind === 'preferencias') {
    const prefs = await askPrefs({ token, go, st });
    if (!prefs) return;
    const deps = Object.entries(DEP_NAMES).sort(([, a], [, b]) => a.localeCompare(b, 'es'));
    body.innerHTML = String(html`<p class="small">Correo: <strong>${prefs.email}</strong> · suscrito desde ${F.fmtDate(prefs.since)}</p>
      <fieldset class="bol-freq"><legend>¿Cuándo?</legend>${FREQ.map(([v, l]) => html`<label><input type="radio" name="frecuencia" value="${v}" ${prefs.frecuencia === v ? 'checked' : ''}> ${l}</label>`)}</fieldset>
      <fieldset class="bol-deps-grid"><legend>Departamentos (ninguno = todo el país)</legend>${deps.map(([code, name]) => html`<label><input type="checkbox" name="deps" value="${code}" ${(prefs.deps || []).includes(code) ? 'checked' : ''}> ${name}</label>`)}</fieldset>
      <p class="small"><button type="button" class="linkish" id="bol-token-del">Borrar mis datos y darme de baja</button></p>`);
    giveBack(prefs.had, $('input:checked', body));
    wireErase({ token, go, st, body });
    saved = watchPrefs({ st, body });
  }
  go.addEventListener('click', async () => {
    const had = document.activeElement === go;
    go.disabled = true;
    st.textContent = 'Un momento…';
    const erase = $$('#bol-token-del', body);
    erase.forEach((b) => { b.disabled = true; });
    const mine = kind === 'preferencias' ? chosenPrefs(body) : {};
    const r = await api(kind, { t: token, ...mine });
    if (r.ok && kind !== 'preferencias') dropToken(kind);
    st.textContent = r.ok ? ({ confirmar: r.ya ? 'Su suscripción ya estaba confirmada.' : 'Suscripción confirmada. El boletín completo le llega más o menos en una hora.', baja: 'Listo: se borró su correo de la lista. No recibirá más boletines.', preferencias: saved?.(mine) })[kind] : whyNot(r);
    go.disabled = r.ok && kind !== 'preferencias';
    giveBack(had, go.disabled ? st : go);
    erase.forEach((b) => { b.disabled = false; });
  });
}

/** El enlace de un correo se atiende antes que la hoja y aparte de ella: si no llegaban los datos del Boletín, quien venía a
 * darse de baja no tenía ni el botón. Devuelve si había un enlace. */
function openLink(q) {
  const kind = ['confirmar', 'baja', 'preferencias'].find((k) => q.get(k));
  if (!kind) return false;
  $('#bol-link').innerHTML = String(tokenPanel(kind));
  wireToken(kind, q.get(kind));
  $('#bol-token').scrollIntoView({ block: 'start' });
  return true;
}

/** Diagnóstico para quien administra (#/boletin?diagnostico): huellas de los secretos y prueba del webhook de n8n. */
function diagPanel() {
  return html`<section class="card bol-token" id="bol-diag" aria-labelledby="bol-diag-h"><h2 id="bol-diag-h">Diagnóstico de la suscripción</h2>
    <p class="small">Para quien administra el sitio. La clave es el valor de <code>BOLETIN_LIST_TOKEN</code> (el de Cloudflare). No se muestra ningún secreto: solo su huella (SHA-256, 12 caracteres) para compararla con la de n8n.</p>
    <form id="bol-diag-f" class="bol-sub-row">
      <label>Clave <input type="password" name="clave" autocomplete="off" required></label>
      <label>Mandar un correo de prueba a (opcional) <input type="email" name="enviar_a" autocomplete="email"></label>
      <button type="submit" class="btn">Probar</button></form>
    <div id="bol-diag-out" role="status" aria-live="polite"></div></section>`;
}

function diagReport(r) {
  if (!r.ok) return html`<p>${r.error || 'No se pudo.'}</p>`;
  const sec = Object.entries(r.secrets).map(([k, v]) => html`<tr><th scope="row"><code>${k}</code></th><td>${v.set ? html`${v.length} caracteres${v.min && v.length < v.min ? html` <strong>(mínimo ${v.min})</strong>` : ''}` : 'no está'}</td><td>${v.set ? html`<code>${v.sha256_12}</code>` : ''}${v.n8n_header_value_sha256_12 ? html`<br><span class="small">En n8n («Bearer …»): <code>${v.n8n_header_value_sha256_12}</code></span>` : ''}</td><td>${(v.issues || []).join('; ') || (v.set ? 'bien' : '')}</td></tr>`);
  const w = r.webhook;
  return html`${r.faltan && r.faltan.length ? html`<p><strong>La suscripción está apagada: falta ${r.faltan.join(', ')}.</strong> Se configura en Cloudflare (Workers y Pages → enso-peru → Configuración → Variables y secretos, entorno «Producción») y vale desde el despliegue siguiente.</p>` : ''}<p>Vía de correo: <strong>${r.mailer}</strong> · base de datos: ${r.base ? 'vinculada' : html`<strong>falta GEO_DB</strong>`}</p>
    <table class="tbl"><thead><tr><th>Secreto</th><th>Largo</th><th>Huella</th><th>Revisión</th></tr></thead><tbody>${sec}</tbody></table>
    ${w ? html`<h3>Webhook de n8n</h3><p class="small"><code>${w.url}</code>${w.issues.length ? html`<br><strong>${w.issues.join('; ')}</strong>` : ''}</p>
      <p><strong>${w.verdict}</strong></p>
      <p class="small">Sin secreto: HTTP ${w.sin_secreto.status} · secreto falso: HTTP ${w.secreto_falso.status} · secreto de Cloudflare: HTTP ${w.con_secreto.status} ${w.con_secreto.body}</p>` : ''}
    ${r.prueba ? html`<p><strong>${r.prueba.sent ? 'Correo de prueba enviado: revise la bandeja (y spam).' : 'El correo de prueba no salió.'}</strong> <span class="small">${r.prueba.detail}</span></p>` : ''}
    <p class="small">Para comparar una huella con un valor de n8n, en una terminal: <code>printf %s 'VALOR' | shasum -a 256 | cut -c1-12</code></p>`;
}

/** «Más» se abre encima de lo que sigue (el botón del tutorial, en un teléfono): se cierra al tocar fuera y con Escape,
 * como los menús de la versión B. Sin eso, quedaba abierto tapando la página hasta volver a tocar «Más». */
function wireMoreMenu(d) {
  if (!d) return;
  const outside = (e) => {
    if (!d.isConnected) document.removeEventListener('click', outside);
    else if (d.open && !d.contains(e.target)) d.open = false;
  };
  document.addEventListener('click', outside);
  d.addEventListener('keydown', (e) => {
    if (e.key !== 'Escape' || !d.open) return;
    d.open = false;
    d.querySelector('summary').focus();
    e.stopPropagation();
  });
}

function wireDiag() {
  const f = $('#bol-diag-f');
  const out = $('#bol-diag-out');
  if (!f) return;
  f.addEventListener('submit', async (e) => {
    e.preventDefault();
    out.textContent = 'Probando (hasta 20 segundos)…';
    const r = await api('diagnostico', { clave: f.clave.value, enviar_a: f.enviar_a.value || undefined }, 60000);
    out.innerHTML = String(diagReport(r));
  });
}

/** Por qué no se puede suscribir nadie desde aquí. */
const SHUT = {
  'sin-servicio': 'La suscripción funciona en el sitio publicado. Aquí',
  apagada: 'La suscripción por correo está apagada por ahora. Mientras tanto,',
};

const NO_STATE = 'El servicio de suscripción no contestó. Llene el formulario y pulse «Suscribirme» para intentar de nuevo: lo que escriba no se borra.';

/** Cierra el formulario solo si se sabe que aquí no hay suscripción. Si el servicio no contestó, se dice y queda abierto:
 * «Suscribirme» es el nuevo intento, y lo escrito no se pierde. Llega tarde, quizá con la persona ya escribiendo: el aviso va
 * arriba del formulario, donde se ve antes de llenarlo, o junto al botón si ya está en él, para no moverle el campo. */
function showSub(f, st, state) {
  const note = $('#bol-sub-note'), here = f.contains(document.activeElement);
  if (state === 'sin-respuesta') {
    if (st.textContent) return; // la respuesta a su pedido vale más que esta
    if (here) st.textContent = NO_STATE;
    else note.innerHTML = String(html`<p class="notice notice-info small">${raw(ICON.info)}<span>${NO_STATE}</span></p>`);
    return;
  }
  $('#bol-via').textContent = MAIL_VIA === 'resend' ? ' El correo para confirmar sale por Resend, otra empresa de Estados Unidos.' : '';
  if (!SHUT[state]) return;
  note.innerHTML = String(html`<p class="notice notice-info small">${raw(ICON.info)}<span>${SHUT[state]} puede usar el <a href="data/boletin.xml">canal Atom</a> o compartir por WhatsApp.</span></p>`);
  f.dataset.shut = '1';
  $$('input, button[type="submit"]', f).forEach((i) => { i.disabled = true; });
  if (here) note.focus();
}

async function wireSub() {
  const f = $('#bol-sub');
  const st = $('#bol-sub-st');
  f.addEventListener('submit', async (ev) => {
    ev.preventDefault();
    const email = f.email.value.trim();
    if (!/^[^@\s<>"]+@[^@\s<>"]+\.[A-Za-z]{2,}$/.test(email) || email.length > 254) { st.textContent = 'Revise el correo: debe tener la forma nombre@dominio.pe.'; f.email.focus(); return; }
    if (!f.acepto.checked) { st.textContent = 'Para suscribirse, marque la casilla de aceptación.'; f.acepto.focus(); return; }
    const btn = $('button[type="submit"]', f), had = document.activeElement === btn;
    btn.disabled = true;
    st.textContent = 'Enviando…';
    const r = await api('suscribir', {
      email, frecuencia: $('input[name="frecuencia"]:checked', f)?.value || 'todo', deps: $$('input[name="deps"]:checked', f).map((i) => i.value),
      acepto: true, aviso: 'v2', sitio_web: f.sitio_web.value, ms: Date.now() - Number(f.dataset.t0 || Date.now()),
    });
    btn.disabled = Boolean(f.dataset.shut);
    giveBack(had, btn);
    st.textContent = r.ok ? `Listo. Revise ${email} en unos minutos (y la carpeta de spam): ahí le llega un correo con el paso que sigue. Si lo pide varias veces, salen como máximo tres al día.` : r.error;
    if (!r.ok) return;
    f.reset();
    if (!f.dataset.shut) $('#bol-sub-note').textContent = ''; // «no contestó» ya no es cierto
  });
  const state = await subState();
  if (f.isConnected) showSub(f, st, state);
}

/** Cuántos avisos de la edición (``n``) vencieron desde el corte, y qué niveles se ven abajo. */
export function expiredNote(n, doc) {
  if (!n) return '';
  const goOn = doc.momentAt && doc.segments.some((s) => s.rank >= 0 && !s.ended);
  return html`<p class="notice notice-info">${raw(ICON.info)}<span>Desde el corte, ${n} ${n === 1 ? 'aviso de esta edición ya venció' : 'avisos de esta edición ya vencieron'}${goOn ? '; los niveles de abajo ya son los de los avisos que siguen' : ' (se ven más claros)'}. La próxima edición sale con la actualización diaria; lo de este momento está en el <a href="#/noticias?ver=mapa">mapa de alertas</a>.</span></p>`;
}

/** El enlace de «Compartir por WhatsApp» con el resumen de este momento. */
function shareLink(doc) {
  const wa = $('#bol-wa');
  if (!wa) return;
  wa.href = `https://wa.me/?text=${encodeURIComponent(doc.whatsapp || '')}`;
  wa.removeAttribute('aria-disabled');
}

let SUB = null;
let MAIL_VIA = '';
/** ¿Se puede suscribir alguien aquí? «abierta»; «apagada», si a este despliegue le falta algo; «sin-servicio», en una copia
 * del sitio que no lo tiene (GitHub Pages, local), o «sin-respuesta», también si contesta otro con un 404: el sitio publicado
 * lo da cuando Cloudflare no atiende la API. Solo esta última se vuelve a preguntar, una vez por entrada al Boletín: un corte
 * de un segundo apagaba el formulario toda la visita y le echaba la culpa a la copia. */
export async function subState() {
  if (SUB) return SUB;
  if (!hasBackend()) return (SUB = 'sin-servicio');
  const r = await api('estado');
  if (!r.ok) return 'sin-respuesta';
  MAIL_VIA = r.via || '';
  return (SUB = r.enabled ? 'abierta' : 'apagada');
}

// --------------------------------------------------------------------------------------------------------- vista
/** Sin boletín en la publicación: se dice, y sus botones de bajar y compartir no quedan a la vista. */
function noBulletin(root) {
  root.innerHTML = String(html`<div class="notice notice-warn">${raw(ICON.triangle)}<p>El boletín no está en esta publicación. Vea los avisos de este momento en el <a href="#/noticias?ver=mapa">mapa de alertas</a>.</p></div>`);
  $$('.bol-actions a, .bol-actions button, .bol-actions details').forEach((b) => { b.hidden = true; });
}

/** Lo que el lector debe saber antes de la hoja: que la edición es vieja o que avisos suyos ya vencieron. */
function editionNotes(doc, now) {
  const old = expiredSince(doc, now);
  return html`${isOld(doc, now) ? html`<div class="notice notice-warn">${raw(ICON.clock)}<p>Esta edición es del ${when(doc.cutoff) || 'corte sin fecha'}: la actualización diaria no corrió después. Lo de este momento está en el <a href="#/noticias?ver=mapa">mapa de alertas</a>.</p></div>` : ''}
        ${expiredNote(old.length, doc)}`;
}

/** El botón de compartir del teléfono, donde el navegador sabe hacerlo. */
function wireShare(current) {
  const share = $('#bol-share');
  if (!share || !navigator.share) return;
  share.hidden = false;
  // En el teléfono se comparte la imagen del mapa con el texto (WhatsApp, Telegram, correo…); si el navegador no
  // comparte archivos, el texto y el enlace (que en WhatsApp muestra la misma imagen como vista previa).
  // La imagen se baja antes: Safari solo deja compartir en el mismo gesto del clic, sin esperas de red de por medio.
  const { edition } = current();
  let file = null;
  if (navigator.canShare) {
    fetch(`data/boletin.png?n=${edition}`).then((r) => (r.ok ? r.blob() : null)).then((b) => {
      const f = b && new File([b], `boletin-el-nino-${edition}.png`, { type: 'image/png' });
      if (f && navigator.canShare({ files: [f] })) file = f;
    }).catch(() => {});
  }
  share.addEventListener('click', () => {
    const doc = current();
    const data = { title: `Boletín El Niño N° ${doc.edition}`, text: doc.whatsapp || '' };
    // La imagen es la del corte: pasada la hora en que cambia un nivel, su mapa ya no es el del texto.
    navigator.share(file && !doc.momentAt ? { ...data, files: [file] } : { ...data, url: `${location.origin}${location.pathname}#/boletin` }).catch(() => {});
  });
}

export const boletinView = {
  title: 'Boletín',
  render() {
    return html`<div class="page-head no-print"><div class="eyebrow">Boletín</div><h1>Boletín de eventos de El Niño</h1>
      <p>Una hoja con lo que viene, dónde y cuándo: arriba el país; abajo los departamentos más críticos. Lo arma cada actualización con los avisos oficiales, el ENFEN y el CENEPRED. No es una alerta oficial.</p>
      <div class="bol-actions" data-tour-id="boletin-actions">
        <a class="btn" href="#bol-sub" id="bol-subscribe">${raw(ICON.bell)} Recibir por correo</a>
        <button type="button" class="btn ghost" id="bol-print">${raw(ICON.download)} Imprimir o PDF</button>
        <button type="button" class="btn ghost" id="bol-share" hidden>Compartir</button>
        <a class="btn ghost" id="bol-wa" href="https://wa.me/" target="_blank" rel="noopener" aria-disabled="true">Compartir por WhatsApp</a>
        <button type="button" class="btn ghost" id="bol-copy">Copiar resumen</button>
        <details class="bol-more-act"><summary class="btn ghost">Más</summary><div>
          <a class="btn ghost" id="bol-mail" href="data/boletin-correo.html" target="_blank" rel="noopener">Ver como correo</a>
          <a class="btn ghost" href="data/csv/boletin-departamentos.csv" download>CSV de departamentos</a>
          <a class="btn ghost" href="data/csv/boletin-avisos.csv" download>CSV de avisos</a>
          <a class="btn ghost" href="data/boletin.png" download="boletin-el-nino.png" id="bol-img">Imagen para compartir (PNG)</a>
          <a class="btn ghost" href="data/boletin.xml">Canal Atom</a></div></details>
        <span class="small muted" id="bol-st" role="status" aria-live="polite"></span>
      </div></div>
      <div id="bol-link" class="no-print"></div><div id="bol-root" data-tour-id="boletin"><div class="skeleton"></div></div>`;
  },
  async after(load) {
    OWNER = routeOwner('boletin');
    const root = $('#bol-root');
    const q = params();
    const linked = openLink(q);
    const edition = await load('boletin.json');
    if (!root.isConnected) return;
    if (!edition || !Array.isArray(edition.segments)) {
      noBulletin(root);
      return;
    }
    // Los avisos no esperan al mapa: si tarda, entra después.
    let geo;
    const geoLate = opcional('assets/peru-map.json').then((g) => { geo = g; });
    const [geoOk] = await Promise.all([espera(geoLate), abReady()]);
    if (!root.isConnected) return;
    const exp = ab('boletin');
    let now = Date.now();
    let doc = alMomento(edition, now);
    const codes = new Set(doc.segments.map((s) => s.code));
    const variant = VARIANTS.some(([v]) => v === exp.variant) ? exp.variant : 'mapa';
    const st = { variant, sel: codes.has(q.get('dep')) ? q.get('dep') : '', all: false, level: null };
    let viewed = false;
    /** Foco antes de redibujar: el mismo control vuelve a tenerlo (el teclado no se pierde al elegir). */
    const focusKey = () => {
      const a = document.activeElement;
      if (!a || !root.contains(a)) return null;
      for (const k of ['data-pick', 'data-dep', 'data-variant', 'data-level', 'data-level-go']) if (a.hasAttribute(k)) return `[${k}="${a.getAttribute(k)}"]`;
      return a.id ? `#${a.id}` : null;
    };
    const draw = () => {
      const fk = focusKey();
      const inMap = document.activeElement?.closest?.('.bol-svg, .bol-tiles') ? (document.activeElement.closest('.bol-svg') ? '.bol-svg ' : '.bol-tiles ') : '';
      main.innerHTML = String(html`${editionNotes(doc, now)}
        ${st.variant === 'ficha' ? ficha(doc, st, now) : sheet(doc, geo, st, now)}`);
      if (st.sel) $('#bol-dep').innerHTML = String(depDetail(doc, st.sel, now));
      $$('.bol-row, .fc-card', root).forEach((r) => r.classList.toggle('on', r.dataset.dep === st.sel));
      if (fk) (root.querySelector(inMap + fk) || root.querySelector(fk))?.focus({ preventScroll: true });
      if (!viewed) { exp.mark('view'); viewed = true; }
    };
    const keepHash = () => {
      const p = params();
      if (st.sel) p.set('dep', st.sel); else p.delete('dep');
      OWNER?.replace(p);
    };
    const pick = (code, scroll = true) => {
      st.sel = st.sel === code ? '' : code;
      exp.mark('select');
      draw();
      keepHash();
      // En el teléfono la tarjeta queda bajo el mapa: se trae a la vista para que no parezca que no pasó nada.
      const card = st.sel && $('#bol-dep .bol-depcard');
      if (card && scroll && card.getBoundingClientRect().bottom > innerHeight) card.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
    };
    root.addEventListener('click', (ev) => {
      const t = ev.target;
      const v = t.closest('[data-variant]');
      if (v) { if (v.dataset.variant !== st.variant) { exp.choose(v.dataset.variant); st.variant = v.dataset.variant; draw(); } return; }
      if (t.closest('[data-close]')) { st.sel = ''; draw(); keepHash(); return; }
      if (t.closest('#bol-all')) { st.all = !st.all; st.level = null; draw(); return; }
      const lv = t.closest('[data-level], [data-level-go]');
      if (lv) {
        const r = Number(lv.dataset.level ?? lv.dataset.levelGo);
        st.level = st.level === r ? null : r;
        draw();
        if (lv.dataset.levelGo !== undefined) $('#bol-top-h')?.scrollIntoView({ block: 'start', behavior: 'smooth' });
        return;
      }
      const op = t.closest('[data-open]');
      if (op) { const d = document.getElementById(op.dataset.open); if (d) { d.open = true; d.focus({ preventScroll: true }); d.scrollIntoView({ block: 'start', behavior: 'smooth' }); } return; }
      const p = t.closest('[data-pick]');
      if (p) { pick(p.dataset.pick); return; }
      const d = t.closest('[data-dep]');
      if (d && (d.closest('.bol-svg') || d.closest('.bol-tiles'))) pick(d.dataset.dep);
      if (t.closest('.bol-evs summary') || t.closest('.bol-evs a')) exp.mark('detail');
    });
    root.addEventListener('keydown', (ev) => {
      const d = ev.target.closest?.('.bol-svg [data-dep]');
      if (d && (ev.key === 'Enter' || ev.key === ' ')) { ev.preventDefault(); pick(d.dataset.dep); return; }
      if (ev.key === 'Escape' && st.sel) { const was = st.sel; st.sel = ''; draw(); keepHash(); root.querySelector(`.bol-tiles [data-dep="${was}"], .bol-svg [data-dep="${was}"]`)?.focus(); return; }
      // Mosaico: flechas para ir al cuadro vecino (un solo cuadro en el orden de tabulación).
      const tile = ev.target.closest?.('.bol-tile');
      const dir = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1] }[ev.key];
      if (tile && dir) {
        ev.preventDefault();
        const [r, c] = [Number(tile.dataset.r), Number(tile.dataset.c)];
        const all = $$('.bol-tile', tile.parentElement);
        const cand = all.filter((x) => (dir[0] ? Math.sign(Number(x.dataset.r) - r) === dir[0] : Math.sign(Number(x.dataset.c) - c) === dir[1]));
        const dist = (x) => Math.abs(Number(x.dataset.r) - r) * (dir[0] ? 1 : 3) + Math.abs(Number(x.dataset.c) - c) * (dir[1] ? 1 : 3);
        const next = cand.sort((a, b) => dist(a) - dist(b))[0];
        if (next) { all.forEach((x) => { x.tabIndex = x === next ? 0 : -1; }); next.focus(); }
      }
    });
    // La analítica de «pasó el cursor» cuenta solo el mapa o el mosaico, no la tabla ni las tarjetas.
    root.addEventListener('mouseover', (ev) => { if (pointerMoved(ev) && ev.target.closest?.('.bol-svg [data-dep], .bol-tiles [data-dep]')) exp.mark('hover'); }, { passive: true });
    // Dos partes: la hoja (se redibuja al elegir) y la suscripción, que no se redibuja para no borrar lo que la persona está
    // escribiendo. El enlace del correo va aparte, en #bol-link.
    root.innerHTML = String(html`${q.has('diagnostico') ? diagPanel() : ''}<div id="bol-main"></div>${deliveryCard(doc)}`);
    const main = $('#bol-main');
    draw();
    if (!geoOk) geoLate.then(() => { if (root.isConnected) draw(); });
    wireSub();
    if (q.has('diagnostico')) { wireDiag(); $('#bol-diag')?.scrollIntoView({ block: 'start' }); }
    if (linked) { if (!$('#bol-link').contains(document.activeElement)) $('#bol-token').scrollIntoView({ block: 'start' }); }
    else if (q.has('suscribir')) $('#bol-sub')?.scrollIntoView({ block: 'start' });
    else if (st.sel) $('#bol-dep')?.scrollIntoView({ block: 'nearest' });
    $('#bol-subscribe')?.addEventListener('click', (ev) => { ev.preventDefault(); const f = $('#bol-sub'); f?.scrollIntoView({ block: 'start', behavior: 'smooth' }); f?.email?.focus({ preventScroll: true }); });
    shareLink(doc);
    // A medianoche cambian los niveles del SENAMHI: con la pestaña abierta, el boletín pasa solo al momento que sigue.
    const alDia = () => {
      if (!root.isConnected) { document.removeEventListener('visibilitychange', alDia); return; }
      const at = doc.momentAt, old = isOld(doc, now);
      now = Date.now();
      doc = alMomento(edition, now);
      if (doc.momentAt !== at || isOld(doc, now) !== old) { draw(); shareLink(doc); }
      clearTimeout(timer);
      timer = setTimeout(alDia, Math.min(faltaParaCambio(edition, now) ?? 36e5, 36e5) + 1000);
    };
    let timer = 0;
    alDia();
    // El teléfono detiene los temporizadores con la pantalla apagada: se mira otra vez al volver.
    document.addEventListener('visibilitychange', alDia);
    wireShare(() => doc);
    $('#bol-print')?.addEventListener('click', () => window.print());
    wireMoreMenu($('.bol-more-act'));
    $('#bol-copy')?.addEventListener('click', async () => {
      const msg = $('#bol-st');
      const text = doc.whatsapp || '';
      try {
        await navigator.clipboard.writeText(text);
        msg.textContent = 'Resumen copiado. Péguelo en WhatsApp o en un correo.';
      } catch {
        // Sin portapapeles (http, permisos): se selecciona el texto en un cuadro para copiarlo a mano.
        const ta = document.createElement('textarea');
        ta.value = text;
        ta.setAttribute('readonly', '');
        ta.className = 'bol-copybox';
        ta.setAttribute('aria-label', 'Resumen para copiar');
        msg.replaceChildren(ta);
        ta.select();
        let ok = false;
        try { ok = document.execCommand('copy'); } catch { /* navegador sin execCommand */ }
        if (ok) msg.textContent = 'Resumen copiado. Péguelo en WhatsApp o en un correo.';
      }
    });
  },
};
