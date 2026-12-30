// Mapa de alertas sobre las noticias: qué departamentos tienen avisos oficiales ahora, cuáles se esperan y
// dónde hubo daños, con el nivel que asignó cada institución.
//
// Todo sale de feed.json (grupo «alertas»), que arma el pipeline: el nivel (severity) es el de la fuente
// (SENAMHI, IGP, USGS, DHN…) y nunca se calcula aquí; un aviso sin nivel en su fuente se pinta «sin nivel».
// Lo único que se calcula en el navegador es si un aviso ya empezó o ya venció, comparando su vigencia
// (valid) con la hora actual. Los lugares son los publicados (confianza ≥ 0,5); los aproximados (< 0,8) se
// marcan con «≈». Las sugerencias de la consola de lugares no llegan a feed.json.
//
// Hay cuatro versiones del mapa (ab.js); comparten los datos, el resumen, los filtros y la lista accesible. Además
// del resumen, dos vistas de detalle (botones en la cabecera del mapa) cruzan los avisos con la memoria de desastres:
// los avisos por cuenca de la ANA y los distritos en aviso con su historia (assets/historico/historia.json).

import { html, raw, esc, safeUrl, $, $$, noteInRoute } from './lib/dom.js';
import { ICON } from './icons.js';
import { ab, abReady, EXPERIMENTS, VARIANTS } from './ab.js';
import { fmtDate, fmtNumber } from './lib/format.js';
import { zoneLevels, zoneSplit, sinMapaHoy, byUnit, rankAt, breakdown } from './lib/zones.js';
import { mergeCopies } from './lib/avisos.js';
import { DEP_NAMES } from './lib/departamentos.js';
import { opcional, callado } from './lib/archivo.js';
import { enlaces, nombra, tituloYDatos } from './lib/enlaces.js';
import { montarCuadro } from './lib/cuadro.js';
import { redibuja } from './lib/foco.js';
import { notas } from './lib/copias.js';
import { applyGuides } from './leer.js';
import { corta, joinEs } from './lib/lista.js';
import { pedidos } from './lib/reintento.js';
import { holdBelow, keepingPlace } from './lib/redibujo.js';

export { DEP_NAMES };

const H = 36e5;
// Fases (calculadas con la vigencia de cada aviso) y su agrupación en los filtros.
const PHASE = {
  vigente: ['Vigente', 0], 'en-curso': ['En curso', 0], proxima: ['Próximo', 1],
  reciente: ['Reciente', 2], ocurrido: ['Reporte de daños', 2], vencida: ['Vencido', 3],
  terminado: ['Terminado', 3], // lo reemplazó otro o su institución lo sacó de la lista antes de su plazo
};
export const FASES = [['', 'Todas'], ['ahora', 'Vigentes ahora'], ['proxima', 'Próximas'], ['pasado', 'Reportes y pasadas']];
const FASE_OF = { vigente: 'ahora', 'en-curso': 'ahora', proxima: 'proxima', reciente: 'pasado', ocurrido: 'pasado', vencida: 'pasado', terminado: 'pasado' };
export const NIVELES = [['', 'Todos'], ['3', 'Rojo'], ['2', 'Naranja'], ['1', 'Amarillo'], ['0', 'Verde'], ['sin', 'Sin nivel']];
export const EDADES = [['', '7 días'], ['72', '72 h'], ['24', '24 h'], ['6', '6 h']];
const RANK_NAME = { 1: 'amarillo', 2: 'naranja', 3: 'rojo' };
const ACTIVE = new Set(['vigente', 'en-curso', 'proxima']);
const PASADAS = Object.keys(PHASE).filter((k) => !ACTIVE.has(k));

// ---------------------------------------------------------------------------
// Modelo
// ---------------------------------------------------------------------------
/** El SENAMHI canceló el aviso o lo reemplazó por otro: ya no rige, aunque no haya llegado su fin. */
const isClosed = ({ aviso }) => Boolean(aviso && (aviso.cancelled || aviso.replaced));

function phaseOfForecast(it, now) {
  if (isClosed(it)) return 'vencida';
  if (it.valid?.from && it.valid?.until) {
    const a = Date.parse(it.valid.from), b = Date.parse(it.valid.until);
    return now < a ? 'proxima' : now <= b ? 'vigente' : 'vencida';
  }
  return now - Date.parse(it.date) <= (it.currentHours || 24) * H ? 'vigente' : 'vencida';
}

export function phaseOf(it, now = Date.now()) {
  if (it.ended) return 'terminado';
  if (it.kind === 'pronostico') return phaseOfForecast(it, now);
  const t = Date.parse(it.date);
  if (it.kind === 'en-curso' || it.kind === 'deteccion') return now - t <= (it.currentHours || 24) * H ? 'en-curso' : 'reciente';
  if (it.kind === 'reporte') return 'ocurrido';
  return now - t <= 24 * H ? 'en-curso' : 'reciente'; // publicación anterior al mapa: sin vigencia conocida
}

/** Lugar aproximado (confianza < 0,8 y sin revisar): la misma regla que las etiquetas «≈» de las noticias. */
const isApprox = (p) => p.confidence !== undefined && p.confidence !== null && p.confidence < 0.8 && p.method !== 'correccion';
const rankOf = (a) => (a.sev && a.sev.rank > 0 ? a.sev.rank : 0);
const zoneTop = (a) => Math.max(0, ...(a.zones?.values() || []));
/** El nivel de las zonas en un lugar: el código de un departamento, una provincia o un distrito, o la lista de
 * distritos de una cuenca. */
const zoneAt = (levels, code) => (Array.isArray(code) ? Math.max(0, ...code.map((c) => levels.get(c) || 0)) : rankAt(levels, code));
/** El nivel de un aviso en un lugar (``code``, como en ``zoneAt``): si es por zonas, el más alto de sus distritos allí
 * (un aviso rojo en Satipo y amarillo en Huanta pinta Junín de rojo y Ayacucho de amarillo); si no, el del aviso. */
export const rankIn = (a, code) => (code && a.zones?.size ? zoneAt(a.zones, code) : rankOf(a));
/** El nivel de hoy en un lugar: el de las zonas de los días ya empezados, o el del aviso si ya está vigente. */
export const rankNow = (a, code) => (a.zones?.size ? zoneAt(a.zonesNow, code) : a.phase === 'proxima' ? 0 : rankOf(a));
/** El nivel más alto que viene en un lugar: el de las zonas de los días que aún no empiezan, o el de un aviso próximo. */
export const rankLater = (a, code) => (a.zones?.size ? zoneAt(a.zonesLater, code) : a.phase === 'proxima' ? rankOf(a) : 0);
/** Un aviso sin nivel ni zonas (verde, sin escala, pendiente): pinta «sin nivel». */
const unrated = (a) => !rankOf(a) && !a.zones?.size;
/** El nivel para filtrar: «0» es verde (la fuente dice que no hay peligro), «sin» es que no tiene nivel. Hasta
 * noviembre de 2026 los dos contaban como «sin nivel». Un boletín de varios niveles con zonas filtra por la más alta. */
export const nivelKey = (a) => (a.sev ? String(Math.max(0, a.sev.rank || 0)) : zoneTop(a) ? String(zoneTop(a)) : 'sin');

/** ¿Tiene el aviso ese nivel (``nivel``, una clave de NIVELES) en ese departamento, hoy o en los próximos días? Uno por
 * zonas es rojo en Piura y amarillo en Lima: «Rojo» lo muestra en Piura y no en Lima. Sin departamento, en alguno. Nunca
 * es «Verde»: donde su nivel aún no empieza hoy no tiene ninguno, y «Verde» listaba avisos rojos de mañana. */
export function hasNivel(a, nivel, dep = '', fase = '') {
  if (!a.zones?.size) return nivelKey(a) === nivel;
  const n = Number(nivel);
  if (!(n > 0)) return false;
  // Con el momento elegido: «Vigentes ahora» mira el nivel de hoy, y «Próximas», el que viene.
  return (dep ? [dep] : a.deps).some((d) => (fase !== 'proxima' && rankNow(a, d) === n) || (fase !== 'ahora' && rankLater(a, d) === n && n > rankNow(a, d)));
}

/** El nivel de un aviso, por qué no lo tiene (``levelStatus``) y si otra fuente da otro (``levelConflict``). */
const levelOf = (it) => ({ sev: it.severity || null, status: it.levelStatus || null, conflict: it.levelConflict || null });

const alertDeps = (places, zones) => (zones.size ? [...byUnit(zones, 2).keys()].filter((d) => DEP_NAMES[d]).sort()
  : [...new Set(places.map((p) => p.code.slice(0, 2)))]);

/** Las zonas de un aviso vigente o próximo: todas sus días (``zones``) y partidas en hoy y lo que viene (``split``). */
function zoneParts(it, phase, now) {
  if (!ACTIVE.has(phase)) return { zones: new Map(), split: { now: new Map(), later: new Map() } };
  return { zones: zoneLevels(it, now), split: zoneSplit(it, now) };
}

function toAlert(item, now) {
  const it = sinMapaHoy(item, now);
  const places = (it.geo?.places || []).filter((p) => p.code && DEP_NAMES[p.code.slice(0, 2)]);
  const phase = phaseOf(it, now);
  // Las zonas por nivel de un aviso vigente o próximo (lib/zones.js): mandan sobre los lugares del texto.
  const { zones, split } = zoneParts(it, phase, now);
  const deps = alertDeps(places, zones);
  return {
    // url: el informe (PDF) que ofrece la página de la publicación o, sin él, la página para personas (lib/enlaces.js).
    id: it.id, it, title: it.title, inst: it.institution, url: it.document || enlaces(it).pagina, date: it.date, ...levelOf(it),
    kind: it.kind || null, valid: it.valid || null, occurred: it.occurred || null, phase, places, deps, zones,
    zonesNow: split.now, zonesLater: split.later,
    hazards: it.hazards || [], detail: it.detail || null,
  };
}

/** Prioridad para ordenar: primero lo vigente, luego lo próximo; dentro, el nivel más alto y lo más nuevo. */
const prio = (a) => PHASE[a.phase][1] * 10 - rankOf(a) * 2 - (Date.parse(a.date) / 1e13);
const byPrio = (x, y) => prio(x) - prio(y);

export function prepare(feed, now = Date.now()) {
  const g = (feed?.groups || []).find((x) => x.id === 'alertas');
  // Un aviso del SENAMHI y la copia que difunde el INDECI son uno: se cuentan una vez (lib/avisos.js).
  const alerts = mergeCopies(g?.items || []).map((it) => toAlert(it, now)).sort(byPrio);
  const src = g?.sources || [];
  return { alerts, now, generatedAt: feed?.generatedAt, sources: { ok: src.filter((s) => s.ok).length, total: src.length, filas: src },
    hasLevels: alerts.some((a) => a.kind), levels: g?.levelsFrom || null };
}

export function readFilter(p) {
  return {
    dep: DEP_NAMES[p.dep] ? p.dep : '',
    fase: FASES.some(([k]) => k === p.fase) ? p.fase : '',
    nivel: NIVELES.some(([k]) => k === p.nivel) ? p.nivel : '',
    edad: EDADES.some(([k]) => k === p.edad) ? p.edad : '',
  };
}

/** Un aviso vigente es también «Próximo» en el nivel que alcanza en los próximos días: amarillo hoy y rojo mañana contaba en
 * «Rojo · Vigentes ahora» y faltaba en «Rojo · Próximas». */
const sube = (a, f, dep) => f.fase === 'proxima' && Boolean(f.nivel) && ACTIVE.has(a.phase) && a.zones.size > 0 && hasNivel(a, f.nivel, dep, f.fase);
const depDe = (f, ignore) => (ignore.includes('dep') ? '' : f.dep);
/** Lo que pide cada campo del filtro. */
const PIDE = {
  dep: (a, f) => a.deps.includes(f.dep),
  fase: (a, f, ignore) => FASE_OF[a.phase] === f.fase || (!ignore.includes('nivel') && sube(a, f, depDe(f, ignore))),
  nivel: (a, f, ignore) => hasNivel(a, f.nivel, depDe(f, ignore), ignore.includes('fase') ? '' : f.fase),
  edad: (a, f) => !(Date.now() - Date.parse(a.date) > Number(f.edad) * H),
};
export function matches(a, f, { ignore = [] } = {}) {
  return Object.keys(PIDE).every((k) => !f[k] || ignore.includes(k) || PIDE[k](a, f, ignore));
}

export const isFiltered = (f) => Boolean(f.dep || f.fase || f.nivel || f.edad);

/** Las alertas de feed.json que pasan el filtro del mapa (para la lista de abajo). */
export function filterItems(items, f, now = Date.now()) {
  if (!isFiltered(f)) return items;
  return items.filter((it) => matches(toAlert(it, now), f));
}

/** El nivel más alto de un aviso hoy (o, con ``fn`` = ``rankLater``, el que viene) en el departamento elegido o, sin
 * uno, en cualquiera de los suyos. */
const topRank = (a, dep, fn = rankNow) => (dep || !a.deps.length ? fn(a, dep) : Math.max(...a.deps.map((d) => fn(a, d))));

/** El orden en que se leen los avisos: los vigentes y próximos primero, del nivel más alto al más bajo (en el
 * departamento elegido, el de allí; el de hoy antes que el que viene), y luego los pasados; dentro, lo más nuevo. */
const orden = (a, dep) => [ACTIVE.has(a.phase) ? 0 : 1, -Math.max(topRank(a, dep), topRank(a, dep, rankLater)), -topRank(a, dep), -Date.parse(a.date) || 0];
function porNivel(alerts, dep) {
  const con = alerts.map((a) => [orden(a, dep), a]);
  con.sort(([x], [y]) => { const i = x.findIndex((v, k) => v !== y[k]); return i < 0 ? 0 : x[i] - y[i]; });
  return con.map(([, a]) => a);
}

/** Los avisos de la lista en ese orden: con la lista por partes (lib/lista.js), uno rojo nunca queda en lo que falta
 * mientras se ve uno amarillo. */
export function orderItems(items, f = {}, now = Date.now()) {
  const de = new Map(items.map((it) => [toAlert(it, now), it]));
  return porNivel([...de.keys()], f.dep).map((a) => de.get(a));
}

/** Lo que falta mostrar de una lista de avisos, por nivel: «Quedan 40: 3 en rojo, 12 en naranja, 5 sin nivel y 20
 * pasados». Se cuenta el nivel de hoy o, si es más alto, el que viene. */
function faltan(alerts, dep) {
  const act = alerts.filter((a) => ACTIVE.has(a.phase));
  const en = (r) => act.filter((a) => Math.max(topRank(a, dep), topRank(a, dep, rankLater)) === r).length;
  const pasados = alerts.length - act.length;
  const partes = [[en(3), 'en rojo'], [en(2), 'en naranja'], [en(1), 'en amarillo'], [en(0), 'sin nivel de aviso'], [pasados, pasados === 1 ? 'reporte o aviso pasado' : 'reportes o avisos pasados']]
    .filter(([n]) => n).map(([n, t]) => `${n} ${t}`);
  const ultimo = partes.pop(), queda = alerts.length === 1 ? 'Queda' : 'Quedan';
  return partes.length ? `${queda} ${alerts.length}: ${partes.join(', ')} y ${ultimo}.` : `${queda} ${ultimo}.`;
}
export const itemsLeft = (items, f = {}, now = Date.now()) => faltan(items.map((it) => toAlert(it, now)), f.dep);

/** Los avisos de cada departamento; con un filtro de nivel, solo donde el aviso tiene ese nivel. */
export function aggregate(alerts, nivel = '', fase = '') {
  const by = {};
  for (const a of alerts) for (const d of a.deps) if (!nivel || hasNivel(a, nivel, d, fase)) (by[d] ||= []).push(a);
  return by;
}

/** Cómo se pinta un departamento (o una provincia, un distrito, los distritos de una cuenca: ``code``): el color es el nivel de hoy; si viene uno
 * más alto (otro día del aviso, o un aviso próximo), ``later`` y el mapa lo raya encima. Solo lo próximo: rayado sobre
 * el fondo (``soon``). ``rank`` es el nivel de hoy, o el próximo si hoy no hay. */
export function depState(list = [], code = '') {
  const act = list.filter((a) => ACTIVE.has(a.phase));
  const top = (fn) => Math.max(0, ...act.map((a) => fn(a, code)));
  const now = top(rankNow), later = top(rankLater);
  const up = later > now ? later : 0;
  if (now) return { cls: `r${now}`, rank: now, soon: false, later: up };
  const unNow = act.some((a) => a.phase !== 'proxima' && unrated(a));
  if (up && !unNow) return { cls: `r${up}`, rank: up, soon: true, later: 0 };
  if (act.length) return { cls: 'un', rank: 0, soon: !unNow, later: up };
  if (list.length) return { cls: 'rep', rank: -1, soon: false, later: 0 };
  return { cls: 'base', rank: -2, soon: false, later: 0 };
}

/** El relleno de un estado: rayas del nivel que viene sobre el color de hoy, o rayas sobre el fondo si solo es próximo. */
export function fillOf(st) {
  if (st.later) return `url(#amap-up-${st.cls}-r${st.later})`;
  if (st.soon && st.rank >= 0) return `url(#amap-soon-${st.rank > 0 ? `r${st.rank}` : 'un'})`;
  return '';
}

// ---------------------------------------------------------------------------
// Textos
// ---------------------------------------------------------------------------
const fmtWhen = new Intl.DateTimeFormat('es-PE', { timeZone: 'America/Lima', weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', hour12: false });
const fmtDay = new Intl.DateTimeFormat('es-PE', { timeZone: 'America/Lima', weekday: 'short', day: 'numeric' });
const when = (iso) => (iso ? fmtWhen.format(new Date(iso)).replace(/\.,? /g, ' ').replace(',', '') : '');

export function ago(iso, now = Date.now()) {
  const h = (now - Date.parse(iso)) / H;
  if (!Number.isFinite(h)) return '';
  if (h < 1) return 'hace menos de 1 h';
  if (h < 36) return `hace ${Math.round(h)} h`;
  return `hace ${Math.round(h / 24)} días`;
}

/** Bajo el resumen: cuándo se revisaron las fuentes (lo que el mapa sabe es de esa hora, no de ahora) y qué peligros
 * cuenta. El Boletín cuenta solo lluvias, huaicos, inundaciones y oleaje (``boletin.FEN_HAZARDS``); el mapa, todos,
 * así que con un aviso de calor rojo el mapa tiene más departamentos en rojo que el Boletín del mismo día. */
export function scopeNote(generatedAt, now = Date.now()) {
  const age = generatedAt ? (now - Date.parse(generatedAt)) / H : NaN;
  const checked = Number.isFinite(age) ? html`<strong${age > 12 ? html` class="amap-old"` : ''}>Fuentes revisadas ${ago(generatedAt, now)}</strong> (${when(generatedAt)}, hora de Lima): lo emitido después aún no está aquí. ` : '';
  return html`${checked}Cuenta todos los peligros que avisan las instituciones, también calor, frío, viento, incendios y sismos; el <a href="#/boletin">Boletín</a> cuenta solo lluvias, huaicos, inundaciones y oleaje, por eso puede tener menos departamentos en rojo.`;
}

/** Un aviso que el SENAMHI canceló o reemplazó no «venció»: la etiqueta y el texto lo dicen, y no se inventa la hora. Uno
 * reemplazado no está cancelado: el peligro sigue, en otro aviso. */
const closed = (a) => (a.it?.aviso?.replaced ? ['Reemplazado', 'reemplazado por otro aviso del SENAMHI']
  : a.it?.aviso?.cancelled ? ['Cancelado', 'cancelado por el SENAMHI'] : null);
const phaseTag = (a) => html`<span class="tag tag-phase ph-${closed(a) ? 'cancelado' : a.phase}">${(closed(a) || PHASE[a.phase])[0]}</span>`;
const happened = (a) => (a.occurred ? `ocurrió ${when(a.occurred)}` : `reportado ${ago(a.date)}`);

/** Desde cuándo o hasta cuándo rige una alerta con su ``phase``, en palabras. */
export const phaseText = (a) => closed(a)?.[1] || phaseWhen(a);

function phaseWhen(a) {
  if (a.phase === 'proxima') return `desde ${when(a.valid.from)}`;
  if (a.phase === 'vigente' && a.valid?.until) return `vigente hasta ${when(a.valid.until)}`;
  if (a.phase === 'vencida' && a.valid?.until) return `venció ${when(a.valid.until)}`;
  if (a.phase === 'terminado') return `terminado · aviso del ${when(a.date)}`;
  if (a.phase === 'ocurrido') return happened(a);
  return `${PHASE[a.phase][0].toLowerCase()} · ${ago(a.date)}`;
}

/** Etiqueta del nivel de la institución o, sin nivel, por qué (nunca uno inventado): «Reporte, sin nivel», «Varios
 * niveles», «En evaluación», «Nivel no leído» (un problema del observatorio, con borde de aviso)… */
function reasonChip(st, s) {
  if (!st) return html`<span class="lvl lvl-un${s}" title="La fuente no asigna nivel a este aviso">Sin nivel</span>`;
  return html`<span class="lvl ${st.loud ? 'lvl-err' : 'lvl-un'}${s}" title="${st.why}">${st.label}</span>`;
}

/** El título del nivel: la escala, otra fuente que da otro nivel («≠») y una errata leída por aproximación («≈»). */
function levelNotes(a) {
  const differs = a.conflict ? ` · otra fuente: ${a.conflict.label} (${a.conflict.basis})` : '';
  const approx = a.sev.approx ? ` · lectura aproximada: la fuente escribió «${a.sev.approx}»` : '';
  return { title: `${a.sev.scaleLabel}${differs}${approx}`, marks: `${a.conflict ? ' ≠' : ''}${a.sev.approx ? ' ≈' : ''}` };
}

function levelChip(a, { small = false } = {}) {
  const r = rankOf(a);
  const s = small ? ' lvl-s' : '';
  if (!a.sev) return reasonChip(a.status, s);
  const { title, marks } = levelNotes(a);
  return html`<span class="lvl lvl-r${r}${s}${a.conflict ? ' lvl-conflict' : ''}" title="${title}">${r === 3 ? raw(ICON.octagon) : r ? raw(ICON.triangle) : ''}${a.sev.label}${marks}</span>`;
}

// La copia de la tabla de avisos del SENAMHI que publica el sitio (data/archive/…): esa página solo
// responde desde el Perú, así que es la que casi todos pueden abrir.
const ARCHIVE_RE = /^archive\/[\w.\/-]+$/;
const archiveHref = (p) => (p && ARCHIVE_RE.test(p) ? `data/${p}` : '');

/** De dónde sale el nivel de un aviso del SENAMHI: el aviso en su sitio y la copia de su tabla de avisos. */
function levelSource(sev) {
  const live = sev?.basisUrl ? html`<a href="${safeUrl(sev.basisUrl)}" rel="noopener" target="_blank" title="El sitio del SENAMHI puede no abrir fuera del Perú">aviso en el SENAMHI</a>` : '';
  const copy = archiveHref(sev?.basisArchive) ? html`<a href="${archiveHref(sev.basisArchive)}" rel="noopener" target="_blank" title="La tabla de avisos del SENAMHI tal como la bajó el observatorio desde el Perú">${nombra(sev.basisArchive, 'copia de la tabla')}</a>` : '';
  return live || copy ? html` <span class="muted small">nivel: ${live}${live && copy ? ' · ' : ''}${copy}</span>` : '';
}

/** Etiquetas de nivel y vigencia para cada aviso de la lista de noticias; con un departamento elegido (``dep``), el
 * nivel del aviso allí cuando es otro. */
export function itemBadges(it, now = Date.now(), dep = '') {
  if (!it.kind) return '';
  const a = toAlert(it, now);
  const here = dep && a.zones.size && a.deps.includes(dep) ? html` <span class="muted small">en ${DEP_NAMES[dep]}: ${hereText(a, dep)}</span>` : '';
  return html`${levelChip(a, { small: true })}${here} ${phaseTag(a)} <span class="muted small">${phaseText(a)}</span>${levelSource(a.sev)}${placeSource(it)}`;
}

/** Quién repitió un aviso del SENAMHI (``copies`` de feed.json) y dónde leerlo: el aviso sale una vez, con los datos de la
 * lista del SENAMHI. */
export function copiesNote({ copies }) {
  if (!copies?.length) return '';
  return html`<p class="feed-text muted small">También lo ${copies.length === 1 ? 'difundió' : 'difundieron'} ${copies.map((c, i) => html`${i ? '; ' : ''}${tituloYDatos(c, c.name)}`)}.</p>`;
}

/** Las primeras ``tope`` etiquetas y, detrás de «y 21 más», las otras: un aviso de 24 departamentos no puede parecer de tres. */
export function tagList(tags, tope = 3) {
  const { van, faltan } = corta(tags, tope), con = (list) => list.map((t) => html`${t} `);
  return html`${con(van)}${faltan ? html`<details class="tag-more"><summary class="tag">y ${faltan} más</summary>${con(tags.slice(van.length))}</details> ` : ''}`;
}

/** Lo que ubica un aviso más fino que su distrito, como etiquetas de la lista: el centro poblado, el río o la
 * quebrada que nombra (dentro de su distrito) y las cuencas de la ANA de sus puntos. */
export function fineTags(it) {
  const pts = it.detail?.points || [];
  const names = [...new Set(pts.filter((p) => p.kind === 'centro-poblado' || p.kind === 'cuerpo-de-agua').map((p) => p.name).filter(Boolean))];
  const basins = [...new Set(pts.map((p) => p.basin?.name).filter(Boolean))];
  return html`${tagList(names.map((n) => html`<span class="tag tag-place tag-fine" title="Lugar que nombra el aviso, dentro de su distrito">${raw(ICON.pin)}${n}</span>`))}${tagList(basins.map((b) => html`<span class="tag tag-basin" title="Unidad hidrográfica de la ANA">${b}</span>`), 2)}`;
}

/** El informe completo (el PDF que la página de la publicación ofrece para descargar) y de dónde salen los
 * lugares cuando no los trae el aviso mismo (el boletín del COEN del mismo aviso, o las regiones que nombra). */
function placeSource(it) {
  const doc = it.document ? html` <a class="small" href="${safeUrl(it.document)}" rel="noopener" target="_blank">informe completo (PDF)</a>` : '';
  const via = it.geo?.via;
  const viaDoc = via?.document ? html` (<a href="${safeUrl(via.document)}" rel="noopener" target="_blank">PDF</a>)` : '';
  return html`${doc}${via?.basis ? html` <span class="muted small">lugares: ${via.basis}${viaDoc}</span>` : ''}`;
}

/** Para el pie del mapa: de qué copia de la tabla del SENAMHI salen los niveles, y si es vieja (más de 36 h,
 * el mismo plazo con que el pipeline avisa «senamhi-avisos-stale»). */
export function levelsNote(levels, now = Date.now()) {
  if (!levels?.copyAt) return '';
  const h = (now - Date.parse(levels.copyAt)) / H;
  const copy = archiveHref(levels.archive);
  return html`Los niveles de los avisos del SENAMHI salen de su <a href="${safeUrl(levels.url)}" rel="noopener" target="_blank">tabla de avisos</a>, copiada desde el Perú el ${when(levels.copyAt)}${copy ? html` (<a href="${copy}" rel="noopener" target="_blank">${nombra(copy, 'copia')}</a>)` : ''}.${h > 36 ? html` <strong>Esa copia tiene ${ago(levels.copyAt, now).replace('hace ', '')}: los avisos emitidos después pueden faltar o figurar sin nivel.</strong>` : ''} `;
}

/** Los avisos con el nivel más alto que se da en un lugar (``code``; '' es todo el país) según ``at`` (``rankNow`` o
 * ``rankLater``), y ese nivel; null si ninguno tiene. Todos: con solo el más nuevo, un umbral rojo en Piura callaba los otros
 * cuatro departamentos en rojo por otro aviso. Un aviso rojo solo mañana no es el más alto de hoy. */
function highest(alerts, at, code) {
  const activos = alerts.filter((a) => ACTIVE.has(a.phase)).sort(byPrio);
  const rank = Math.max(0, ...activos.map((a) => at(a, code)));
  return rank ? { rank, avisos: activos.filter((a) => at(a, code) === rank) } : null;
}

function summary(alerts, dep = '') {
  const now = alerts.filter((a) => a.phase === 'vigente' || a.phase === 'en-curso');
  const soon = alerts.filter((a) => a.phase === 'proxima');
  const rep = alerts.filter((a) => a.phase === 'ocurrido');
  const parts = [];
  if (!alerts.length) return 'No hay avisos ni reportes con este filtro.';
  parts.push(html`<strong>${now.length}</strong> ${now.length === 1 ? 'aviso vigente o situación en curso' : 'avisos vigentes o situaciones en curso'}`);
  parts.push(html`<strong>${soon.length}</strong> ${soon.length === 1 ? 'próximo' : 'próximos'}`);
  parts.push(html`<strong>${rep.length}</strong> ${rep.length === 1 ? 'reporte de daños' : 'reportes de daños'}`);
  return html`${parts[0]}, ${parts[1]} y ${parts[2]}.${highestText(alerts, dep)}`;
}

/** Los departamentos donde un aviso llega a su nivel más alto, hoy (``rankNow``) o en los próximos días (``rankLater``). Un
 * aviso por zonas que es rojo en Piura y amarillo en Amazonas no se anuncia como rojo en Amazonas. */
export function peakDeps(a, at = a.phase === 'proxima' ? rankLater : rankNow) {
  const ranks = a.deps.map((d) => [d, at(a, d)]);
  const peak = Math.max(0, ...ranks.map(([, n]) => n));
  return ranks.filter(([, n]) => n === peak).map(([d]) => d);
}

const namedDeps = (deps) => (deps.length ? ` en ${joinEs(deps.map((d) => DEP_NAMES[d]), 3)}` : '');

/** El nivel ``rank`` de un aviso: con las palabras de la institución si es el del aviso; si no, el color que tiene allí. */
const chipAt = (a, rank) => (rank === rankOf(a) ? levelChip(a, { small: true }) : zoneChip(rank));

/** Los avisos del nivel más alto, por etiqueta e institución, cada uno con sus departamentos. Juntarlos en una sola frase le
 * ponía a una alarma de tsunami para todo el litoral el departamento del aviso de otra institución. */
function quienYDonde({ avisos, rank }, at, dep) {
  const porInst = new Map(), porLugar = new Map();
  for (const a of avisos) {
    const chip = chipAt(a, rank), deps = dep ? [dep] : peakDeps(a, at), k = `${chip}|${a.inst}|${deps.length > 0}`;
    if (!porInst.has(k)) porInst.set(k, { chip, inst: a.inst, deps: new Set() });
    deps.forEach((d) => porInst.get(k).deps.add(d));
  }
  for (const { chip, inst, deps } of porInst.values()) {
    const donde = [...deps].sort(), k = `${chip}|${donde}`;
    if (!porLugar.has(k)) porLugar.set(k, { chip, insts: [], deps: donde });
    porLugar.get(k).insts.push(inst);
  }
  const alcance = ({ deps }) => deps.length || Infinity; // sin departamento puede ser para todo el país: va primero
  return [...porLugar.values()].sort((x, y) => (alcance(x) === alcance(y) ? 0 : alcance(y) - alcance(x)));
}

/** «El nivel más alto ahora: Naranja de SENAMHI en Piura, Tumbes… En los próximos días: Nivel 4 de SENAMHI en…»: cada
 * nivel solo donde y cuando el aviso lo tiene. Con un departamento elegido (``dep``), los de ese departamento. */
export function highestText(alerts, dep = '') {
  const now = highest(alerts, rankNow, dep), later = highest(alerts, rankLater, dep);
  const where = (alto, at) => {
    const partes = quienYDonde(alto, at, dep);
    return partes.map(({ chip, insts, deps }, i) => html`${i ? '; ' : ''}${chip} de ${joinEs(insts)}${deps.length || partes.length === 1 ? namedDeps(deps) : ' (sin departamento en su fuente)'}`);
  };
  const up = later && later.rank > (now?.rank || 0);
  return html`${now ? html` El nivel más alto ahora: ${where(now, rankNow)}.` : ''}${up ? html` ${now ? 'Más alto en' : 'El nivel más alto en'} los próximos días: ${where(later, rankLater)}.` : ''}`;
}

function stateText(list, code = '') {
  const st = depState(list, code);
  const n = (ph) => list.filter((a) => ph.includes(a.phase)).length;
  const lvl = st.rank > 0 ? `nivel ${RANK_NAME[st.rank]}${st.soon ? ' próximo' : ' hoy'}` : st.rank === 0 ? 'avisos sin nivel' : list.length ? 'solo reportes' : 'sin avisos';
  const up = st.later ? `, ${RANK_NAME[st.later]} en los próximos días` : '';
  const con = (k, uno, varios) => `${k} ${k === 1 ? uno : varios}`;
  return `${lvl}${up}. ${con(n(['vigente', 'en-curso']), 'vigente', 'vigentes')}, ${con(n(['proxima']), 'próximo', 'próximos')}, ${con(n(PASADAS), 'reporte o pasado', 'reportes o pasados')}.`;
}
/** Con un filtro puesto, un departamento sin nada que lo cumpla no está «sin avisos»: puede estar en naranja. */
const depLabel = (code, list, f = {}) => `${DEP_NAMES[code]}: ${!list.length && isFiltered(f) ? 'sin avisos con este filtro' : stateText(list, code)}`;

// ---------------------------------------------------------------------------
// Desglose de los avisos por zonas: provincias y distritos de un departamento
// ---------------------------------------------------------------------------
let NAMES = null;  // {provincias, distritos} de assets/historico/historia.json, cuando llegan
const unitName = (code) => (code.length === 4 ? NAMES?.provincias?.get(code)?.nombre : NAMES?.distritos?.get(code)?.nombre) || `ubigeo ${code}`;
const RANK_LABEL = { 1: 'Amarillo', 2: 'Naranja', 3: 'Rojo' };
const zoneChip = (r) => html`<span class="lvl lvl-r${r} lvl-s">${RANK_LABEL[r]}</span>`;

/** Las zonas de los avisos vigentes o próximos de una lista, juntas: el nivel más alto de cada distrito. ``part``:
 * ``zones`` (todos los días), ``zonesNow`` (hoy) o ``zonesLater`` (los días que aún no empiezan). */
export function mergedZones(list, part = 'zones') {
  const out = new Map();
  for (const a of list) {
    if (!ACTIVE.has(a.phase)) continue;
    for (const [c, r] of a[part] || []) if ((out.get(c) || 0) < r) out.set(c, r);
  }
  return out;
}

/** El nivel de una provincia o un distrito en el desglose: el de hoy y, si viene uno más alto, «luego …» rayado. */
function unitChip(code, now, later) {
  const n = rankAt(now, code), l = rankAt(later, code);
  if (!n) return html`<span class="lvl lvl-r${l} lvl-s lvl-up" title="Aún no empieza: nivel de los próximos días">${RANK_LABEL[l]} próximo</span>`;
  return html`${zoneChip(n)}${l > n ? html` <span class="lvl lvl-r${l} lvl-s lvl-up" title="Nivel más alto en los próximos días">luego ${RANK_LABEL[l]}</span>` : ''}`;
}

/** Cuántos distritos de una provincia hay de cada color hoy («3 naranja, 1 próximo»): lo mismo que su chip. */
const zoneCount = (p, now) => {
  const today = p.districts.map((d) => rankAt(now, d.code));
  const parts = [3, 2, 1].map((r) => [r, today.filter((x) => x === r).length]).filter(([, n]) => n).map(([r, n]) => `${n} ${RANK_NAME[r]}`);
  const soon = today.filter((x) => !x).length;
  return [...parts, ...(soon ? [`${soon} ${soon === 1 ? 'próximo' : 'próximos'}`] : [])].join(', ');
};
const ZONE_NOTE = 'Un distrito toma el nivel más alto que cubre al menos el 5 % de su superficie en el mapa del SENAMHI de hoy; la provincia y el departamento, el más alto de sus distritos. «Luego» es el nivel más alto de los días siguientes del aviso.';

/** Las provincias de un departamento juntas por nivel, una fila por nivel: así el cuadro cabe en la pantalla (con una
 * fila por provincia, el de Cajamarca medía 878 px). */
function zoneLines(rows, now, later) {
  const by = new Map();  // «hoy, luego» del más alto al más bajo → sus provincias
  for (const p of rows) {
    const k = `${9 - rankAt(now, p.code)}${9 - Math.max(rankAt(now, p.code), rankAt(later, p.code))}`;
    by.set(k, [...(by.get(k) || []), p]);
  }
  const names = (ps) => joinEs(ps.map((p) => unitName(p.code)), 6);
  return [...by].sort(([x], [y]) => x - y).map(([, ps]) => html`<li>${unitChip(ps[0].code, now, later)} ${names(ps)}</li>`);
}

/** El desglose de un departamento: al pasar, sus provincias por nivel; elegido (``open``), cada provincia se abre en sus
 * distritos. Vacío si ningún aviso de la lista es por zonas allí. */
export function zoneBreakdown(list, dep, { open = false } = {}) {
  const rows = breakdown(mergedZones(list), dep);
  if (!rows.length) return '';
  const now = mergedZones(list, 'zonesNow'), later = mergedZones(list, 'zonesLater');
  if (!open) return html`<div class="amap-zones"><p class="muted">Por provincia, el nivel más alto de sus distritos:</p><ul>${zoneLines(rows, now, later)}</ul></div>`;
  const chip = (code) => unitChip(code, now, later);
  const head = (p) => html`${chip(p.code)} ${unitName(p.code)} <span class="muted small">${p.districts.length} ${p.districts.length === 1 ? 'distrito' : 'distritos'}: ${zoneCount(p, now)}</span>`;
  return html`<div class="amap-zones"><h4 class="amap-h4">Por provincia y distrito</h4>${rows.map((p) => html`<details data-abre="${p.code}"><summary data-key="zona-${p.code}">${head(p)}</summary><ul class="amap-zone-d">${p.districts.map((d) => html`<li>${chip(d.code)} ${unitName(d.code)}</li>`)}</ul></details>`)}
    <p class="muted small">${ZONE_NOTE}</p></div>`;
}

/** El nivel de un aviso por zonas en un lugar, hoy y en sus próximos días. */
function hereText(a, code) {
  const n = rankNow(a, code), l = rankLater(a, code);
  if (!n && !l) return 'fuera de sus zonas';
  if (!n) return `${RANK_NAME[l]} en los próximos días`;
  return `${RANK_NAME[n]} hoy${l > n ? `, ${RANK_NAME[l]} en los próximos días` : ''}`;
}

const cuantos = (list, ph) => list.filter((a) => ph.includes(a.phase)).length;
const cifra = (k, uno, varios) => html`<span><b>${k}</b> ${k === 1 ? uno : varios}</span>`;
const counts = (list) => html`<div class="amap-tip-n">${cifra(cuantos(list, ['vigente', 'en-curso']), 'vigente', 'vigentes')}${cifra(cuantos(list, ['proxima']), 'próximo', 'próximos')}${cifra(cuantos(list, PASADAS), 'reporte o pasado', 'reportes y pasados')}</div>`;
const NINGUNO = html`<p class="muted">Sin avisos ni reportes con este filtro.</p>`;

/** El detalle de un lugar elegido, en el panel: cuántos avisos tiene, el desglose por provincia y distrito (``code`` de
 * un departamento) y los tres primeros avisos por el nivel que tienen aquí: uno rojo en otra parte no tapa al que es rojo
 * en este lugar. */
function selHtml(list, { foot, code }) {
  const items = porNivel(list, code);
  const approx = (a) => !a.it.geo?.reviewed && a.places.some(isApprox);
  const lugar = (a) => (approx(a) ? ' · ≈ lugar aproximado' : a.it.geo?.reviewed ? ' · lugar revisado' : '');
  return html`${counts(items)}${Array.isArray(code) ? '' : zoneBreakdown(items, code, { open: true })}
    ${items.length ? html`<ul>${items.slice(0, 3).map((a) => html`<li>${levelChip(a, { small: true })}${a.zones?.size ? html` <span class="muted small">aquí: ${hereText(a, code)}</span>` : ''} <span class="amap-tip-t">${shortTitle(a.title, 110)}</span>
      <span class="muted">${a.inst} · ${phaseText(a)}${lugar(a)}</span></li>`)}</ul>${items.length > 3 ? html`<p class="muted">y ${items.length - 3} más</p>` : ''}` : NINGUNO}
    <p class="amap-tip-f">${foot}</p>`;
}

/** «Rojo hoy», «Naranja hoy, rojo en los próximos días»: el nivel de un lugar, con su color. */
function nivelLinea(list, code) {
  if (!list.length) return NINGUNO;
  const st = depState(list, code);
  if (st.rank <= 0) return html`<p class="amap-tip-l">${st.rank === 0 ? 'Avisos sin nivel de aviso' : 'Solo reportes o avisos pasados'}${st.later ? html` ${upChip(st.later)}` : ''}</p>`;
  return html`<p class="amap-tip-l">${st.soon ? upChip(st.rank, `${RANK_LABEL[st.rank]} en los próximos días`) : html`<span class="lvl lvl-r${st.rank} lvl-s">${RANK_LABEL[st.rank]} hoy</span>`}${st.later ? html` ${upChip(st.later)}` : ''}</p>`;
}
const upChip = (r, txt = `luego ${RANK_LABEL[r]}`) => html`<span class="lvl lvl-r${r} lvl-s lvl-up">${txt}</span>`;

/** El cuadro de un departamento o de un lugar de la versión B. ``corto``: con el teclado, o si el completo no cabe en
 * la ventana: el nivel, cuántos avisos hay y qué hace Enter. */
export function tipHtml(title, list, { code = '', corto = false } = {}) {
  const items = porNivel(list, code);
  const detalle = !items.length || corto ? '' : html`${zoneBreakdown(items, code)}<ul>${items.slice(0, 2).map((a) => html`<li><span class="amap-tip-t">${shortTitle(a.title, 90)}</span>
      <span class="muted">${a.inst} · ${phaseText(a)}</span></li>`)}</ul>${items.length > 2 ? html`<p class="muted">y ${items.length - 2} más</p>` : ''}`;
  return html`<div class="amap-tip-h"><strong>${title}</strong></div>${items.length ? html`${nivelLinea(items, code)}${counts(items)}` : NINGUNO}${detalle}
    <p class="amap-tip-f">${corto ? 'Enter: ver sus avisos en la lista. Escape: quitar este cuadro.' : 'Clic: ver sus avisos y noticias abajo'}</p>`;
}

/** El departamento que hay en un punto de la pantalla, debajo de las formas y los puntos de los avisos. */
const depEn = (x, y) => document.elementsFromPoint(x, y).find((e) => e.matches('.amap-svg .dep'))?.dataset.dep || '';

/** El cuadro de una forma, un distrito, un punto o una cuenca: su texto viene en ``data-tip``. Si está dentro de un
 * departamento del mapa, también el nivel de ese departamento: el punto que se señala no lo tapa. */
function tipForma(t, by) {
  const [head, ...rest] = t.dataset.tip.split('\n');
  const r = t.getBoundingClientRect(), dep = t.dataset.dep ?? '';
  const en = dep || (t.closest('.amap-detail') ? depEn(r.left + r.width / 2, r.top + r.height / 2) : '');
  return html`<div class="amap-tip-h"><strong>${head}</strong></div>${rest.slice(0, 4).map((x) => html`<p class="muted">${x}</p>`)}${rest.length > 4 ? html`<p class="muted">y ${rest.length - 4} avisos más</p>` : ''}
    ${en ? html`<div class="amap-tip-d"><strong>${DEP_NAMES[en]}</strong>${nivelLinea(by[en] || [], en)}${t.matches('.amap-area') ? zoneBreakdown(by[en] || [], en) : ''}</div>` : ''}`;
}

/** El cuadro de lo que hay bajo el puntero o el foco. */
function tipDe(t, corto, alerts, f) {
  const vis = alerts.filter((a) => matches(a, f, { ignore: ['dep'] }));
  const by = aggregate(vis, f.nivel, f.fase);
  if (t.dataset.tip !== undefined) return tipForma(t, by);
  const { dep, spot } = t.dataset;
  if (!spot) return tipHtml(DEP_NAMES[dep], by[dep] || [], { code: dep, corto });
  const list = vis.filter((a) => spotsOf(a, f).some((p) => p.code === spot));
  return tipHtml(t.dataset.name, list, { code: spot, corto });
}

// ---------------------------------------------------------------------------
// Geometría
// ---------------------------------------------------------------------------
/** Sin la forma de los departamentos no hay mapa: un archivo que llega sin ella cuenta como que no llegó. */
const conForma = (...campos) => (x) => { if (campos.some((c) => !x?.[c])) throw new Error('el archivo llegó con otra forma'); return x; };
const geoForma = conForma('departments', 'lonLat');
const geometry = () => opcional('assets/peru-map.json', geoForma);

const stripes = (id, bg, fg) => html`<pattern id="${id}" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="7" height="7" class="pt-${bg}"/><rect width="3.2" height="7" class="pt-${fg}"/></pattern>`;
// Rayas del nivel que viene sobre el color de hoy: sobre «sin nivel», amarillo o naranja, de un nivel más alto.
const UP = [['un', 0], ['r1', 1], ['r2', 2]].flatMap(([bg, n]) => [1, 2, 3].filter((r) => r > n).map((r) => stripes(`amap-up-${bg}-r${r}`, bg, `r${r}`)));
export const DEFS = html`<defs>${[1, 2, 3].map((r) => stripes(`amap-soon-r${r}`, 'bg', `r${r}`))}${stripes('amap-soon-un', 'bg', 'un')}${UP}<pattern id="amap-queb" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><circle cx="2.5" cy="2.5" r="0.85" class="pt-queb"/></pattern></defs>`;

// Anillo del departamento elegido. Va después de todas las formas para que
// ningún borde vecino lo tape; en el Callao rodea también su círculo.
function selRing(geo, code) {
  const d = code && geo.departments.find((x) => x.code === code);
  if (!d) return '';
  const dot = (k) => (code === '07' ? html`<circle class="${k}" cx="${d.label[0] - 4}" cy="${d.label[1]}" r="6"></circle>` : '');
  return html`<g class="sel-ring" aria-hidden="true">${['sel-glow', 'sel-case', 'sel-line'].map((k) => html`<path class="${k}" d="${d.d}"></path>${dot(k)}`)}</g>`;
}

/** Los departamentos del mapa. ``paint`` false (versión B): solo el contorno; el nombre y el estado de cada uno se
 * siguen leyendo con el lector de pantalla. */
export function depShapes(geo, by, f, { badges = false, overlay = '', paint = true } = {}) {
  const state = (code) => (paint ? depState(by[code] || [], code) : depState());
  const shapes = geo.departments.map((d) => {
    const list = by[d.code] || [];
    const st = state(d.code);
    const fill = fillOf(st);
    const cls = `dep d-${st.cls}${f.dep === d.code ? ' sel' : ''}${f.dep && f.dep !== d.code ? ' dim' : ''}`;
    return html`<path class="${cls}" d="${d.d}" data-dep="${d.code}" ${raw(fill ? `style="fill:${fill}"` : '')} tabindex="0" role="button" aria-pressed="${String(f.dep === d.code)}" aria-label="${depLabel(d.code, list, f)}"></path>`;
  });
  // El Callao es diminuto a esta escala: un círculo encima lo hace visible y fácil de tocar.
  const cal = geo.departments.find((d) => d.code === '07');
  const calSt = state('07');
  const callao = cal ? html`<circle class="dep dep-dot d-${calSt.cls}${f.dep === '07' ? ' sel' : ''}${f.dep && f.dep !== '07' ? ' dim' : ''}" cx="${cal.label[0] - 4}" cy="${cal.label[1]}" r="6" data-dep="07" aria-hidden="true"></circle>` : '';
  const counts = badges ? geo.departments.map((d) => {
    const n = (by[d.code] || []).filter((a) => ACTIVE.has(a.phase)).length;
    if (!n) return '';
    const [x, y] = d.code === '07' ? [d.label[0] - 16, d.label[1] - 10] : d.label;
    return html`<g class="badge${f.dep && f.dep !== d.code ? ' dim' : ''}" transform="translate(${x} ${y})" aria-hidden="true"><circle r="${n > 9 ? 10 : 8.5}"></circle><text dy="3.6">${n}</text></g>`;
  }) : '';
  return html`${shapes}${callao}${overlay}${selRing(geo, f.dep)}${counts}`;
}

// ---------------------------------------------------------------------------
// Detalle más fino que el departamento: formas, distritos y puntos de cada aviso
// ---------------------------------------------------------------------------
/** Grados → coordenadas del SVG (la proyección de peru-map.json, tools.build_peru_map). */
export function project(geo, lon, lat) {
  const p = geo.lonLat;
  return [(lon - p.lon0) * p.cos * p.k, (p.lat1 - lat) * p.k];
}

const ringPath = (geo, ring) => `M${ring.map(([lon, lat]) => project(geo, lon, lat).map((v) => v.toFixed(1)).join(' ')).join('L')}Z`;
const levelCls = (a) => (rankOf(a) ? `r${rankOf(a)}` : 'un');
const POINT_KIND = { estacion: 'Estación hidrológica', epicentro: 'Epicentro', volcan: 'Volcán', focos: 'Focos de calor', 'centro-poblado': 'Centro poblado', 'cuerpo-de-agua': 'Río, quebrada o laguna' };

/** Texto del cuadro de un punto: qué es, el aviso y, si se sabe, el río, la cuenca y la incertidumbre. */
function pointTip(p, a) {
  const what = p.kind === 'focos' ? `${p.n} foco${p.n > 1 ? 's' : ''} de calor en esta celda de unos 11 km`
    : p.kind === 'epicentro' ? `Epicentro${p.mag !== undefined ? ` · magnitud ${p.mag}` : ''}${p.depthKm !== undefined ? ` · ${p.depthKm} km de profundidad` : ''}`
      : p.name || POINT_KIND[p.kind] || 'Lugar';
  return [what, shortTitle(a.title, 140), [p.river, p.basin?.name, p.radiusKm ? `±${p.radiusKm} km` : ''].filter(Boolean).join(' · ')].filter(Boolean).join('\n');
}

/** El departamento de un punto: el de su distrito o, si el aviso nombra uno solo, ese. Vacío si no se sabe: antes era el
 * primero del aviso, y tocar un punto de Tumbes podía elegir Áncash. */
const pointDep = (p, a) => esc(p.district?.slice(0, 2) || (a.deps.length === 1 ? a.deps[0] : ''));

/** Formas de los avisos vigentes o próximos (polígonos del SENAMHI), los distritos con quebradas (de
 * ``districts``: el trazo de cada distrito, assets/historico/mapa.json) y los puntos de todos los avisos visibles.
 * Las formas van del nivel más bajo al más alto, así el rojo queda arriba; un distrito con quebradas en avisos de
 * varios niveles se dibuja una sola vez, con el más alto (y su cuadro dice cuántas trae cada uno). */
export function detailMarkup(geo, alerts, f, { districts = null, unit = 1 } = {}) {
  const dim = (a) => (f.dep && !a.deps.includes(f.dep) ? ' dim' : '');
  const shapes = [], area = {}, points = [];
  for (const a of [...alerts].sort((x, y) => rankOf(x) - rankOf(y))) {
    const d = a.detail;
    if (!d) continue;
    const act = ACTIVE.has(a.phase);
    if (act) {
      for (const sh of d.shapes || []) {
        const dd = (sh.rings || []).filter((r) => r.length >= 4).map((r) => ringPath(geo, r)).join('');
        if (dd) shapes.push(`<path class="amap-shape s-${levelCls(a)}${a.phase === 'proxima' ? ' soon' : ''}${dim(a)}" d="${dd}" ></path>`);
      }
      if (districts) namedAreas(area, a, dim(a), districts);
      zoneAreas(area, a, f.dep, districts);
    }
    for (const p of d.points || []) {
      if (typeof p.lat !== 'number' || typeof p.lon !== 'number') continue;
      const [x, y] = project(geo, p.lon, p.lat);
      const cls = `amap-pt k-${esc(p.kind || 'lugar')} s-${act ? levelCls(a) : 'rep'}${dim(a)}`;
      const tip = esc(pointTip(p, a));
      const dep = pointDep(p, a);
      const r = (p.kind === 'focos' ? 1.3 + Math.min(3, Math.sqrt(p.n || 1) * 0.6) : 3.4) * unit;
      if (p.kind === 'volcan') {
        points.push(`<path class="${cls}" d="M${x.toFixed(1)} ${(y - r * 1.3).toFixed(1)}l${(r * 1.2).toFixed(1)} ${(r * 2.1).toFixed(1)}h${(-r * 2.4).toFixed(1)}z" data-dep="${dep}" data-tip="${tip}"></path>`);
      } else if (p.kind === 'cuerpo-de-agua') {
        // Un tramo de río o quebrada: el círculo de su radio, sin relleno, y el punto del cauce.
        const rr = Math.max(r, ((p.radiusKm || 0) / 111) * geo.lonLat.k);
        points.push(`<g class="${cls}" data-dep="${dep}" data-tip="${tip}"><circle class="amap-reach" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${rr.toFixed(1)}"></circle><circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${(r * 0.7).toFixed(1)}"></circle></g>`);
      } else if (p.kind === 'estacion') {
        points.push(`<rect class="${cls}" x="${(x - r).toFixed(1)}" y="${(y - r).toFixed(1)}" width="${(2 * r).toFixed(1)}" height="${(2 * r).toFixed(1)}" transform="rotate(45 ${x.toFixed(1)} ${y.toFixed(1)})" data-dep="${dep}" data-tip="${tip}"></rect>`);
      } else {
        points.push(`<circle class="${cls}" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${r.toFixed(1)}" data-dep="${dep}" data-tip="${tip}"></circle>`);
      }
    }
  }
  // Las provincias (más grandes) primero, para que los distritos con quebradas queden encima.
  const areas = Object.values(area).sort((x, y) => (x.code.length - y.code.length) || (x.rank - y.rank))
    .map((at) => areaMarkup(at, districts[at.code].d, f.dep));
  if (!shapes.length && !areas.length && !points.length) return '';
  return `<g class="amap-detail" aria-hidden="true">${shapes.join('')}${areas.join('')}${points.join('')}</g>`;
}

/** Los puntitos de un distrito con quebradas en aviso: dejan ver el color de abajo. */
const PUNTITOS = ' style="fill:url(#amap-queb)"';

/** Un distrito o una provincia sobre el mapa. El color del mapa dice siempre lo mismo: el nivel del departamento o, en
 * el elegido, el de cada distrito, con los colores de la leyenda. Lo demás va sin color, para no cambiar el de abajo:
 * puntitos sobre los distritos con quebradas y solo el borde de una provincia. Antes iban mezclados con el color del
 * texto: el naranja se veía marrón y el rojo, granate, que no están en la leyenda. */
function areaMarkup(at, d, dep) {
  const head = AREA_HEAD[at.kind] ? AREA_HEAD[at.kind](at) : `${at.name ? `${at.name}: ` : ''}quebradas con probable activación`;
  const nivel = `s-${at.rank ? `r${at.rank}` : 'un'}${at.dim}`;
  const datos = `d="${d}" data-dep="${esc(at.code.slice(0, 2))}" data-tip="${esc([head, ...at.lines.reverse()].join('\n'))}"`;
  if (at.kind === 'provincia') return `<path class="amap-area amap-prov ${nivel}" ${datos}></path>`;
  if (!dep || !at.code.startsWith(dep)) return `<path class="amap-area ${nivel}" ${datos}${PUNTITOS}></path>`;
  const color = `<path class="amap-area ${nivel} amap-zone" ${datos}${areaFill(at)}></path>`;
  return at.queb ? `${color}<path d="${d}"${PUNTITOS}></path>` : color;
}

/** Las provincias que nombra un boletín del COEN no traen nivel: si el aviso tiene zonas, el color ya sale de ellas, y un
 * trazo encima lo tapaba y contestaba al cursor «expuesta», sin decir el nivel. */
const ownStroke = (ar, a) => ar.kind !== 'provincia' || !a.zones.size;

/** Los lugares que el aviso nombra con su trazo: distritos con quebradas y provincias. */
function namedAreas(area, a, dim, districts) {
  for (const ar of a.detail?.areas || []) if (districts[ar.code] && ownStroke(ar, a)) namedArea(area, a, ar, dim);
}

function namedArea(area, a, ar, dim) {
  const at = (area[ar.code] ||= { code: ar.code, name: ar.name, kind: ar.kind || 'quebradas', a, rank: 0, dim, lines: [] });
  if (rankOf(a) >= at.rank) Object.assign(at, { a, rank: rankOf(a), dim: at.dim && dim });
  if (ar.kind !== 'provincia') at.queb = true;
  const count = ar.kind === 'provincia' ? '' : `${ar.n} quebrada${ar.n > 1 ? 's' : ''} · `;
  at.lines.push(`${count}${shortTitle(a.title, 140)}`);
}

const AREA_HEAD = {
  provincia: (at) => `Provincia de ${at.name || at.code}: expuesta según el aviso de corto plazo`,
  zonas: (at) => `${unitName(at.code)} (provincia de ${unitName(at.code.slice(0, 4))}): nivel ${RANK_NAME[at.rank]}`,
};

/** Con un departamento elegido, sus distritos en las zonas de un aviso, cada uno con su nivel (el más alto de los
 * avisos que lo cubren): el desglose sobre el mapa. Sin departamento elegido no se dibujan (el mapa por
 * departamento ya pinta el más alto). */
function zoneAreas(area, a, dep, districts) {
  if (!dep || !districts) return;
  for (const [c, r] of a.zones || []) if (c.startsWith(dep) && districts[c]) zoneArea(area, a, c, r);
}

function zoneArea(area, a, c, r) {
  // Un distrito con quebradas ya tiene su trazo: se reusa y toma el nivel más alto de los dos avisos. El color es
  // el de hoy; si en los próximos días sube, se raya con ese nivel (como el mapa por departamento).
  const at = (area[c] ||= { code: c, kind: 'zonas', a, rank: 0, dim: '', lines: [] });
  const n = rankNow(a, c), l = rankLater(a, c);
  if (n > at.rank) Object.assign(at, { a, rank: n });
  at.later = Math.max(at.later || 0, l);
  at.lines.push(`${RANK_LABEL[r]} · ${shortTitle(a.title, 140)} (${hereText(a, c)})`);
}

/** Rayas sobre el trazo de un distrito cuyo nivel sube en los próximos días. */
const areaFill = (at) => (at.later > at.rank ? ` style="fill:url(#${at.rank ? `amap-up-r${at.rank}-r${at.later}` : `amap-soon-r${at.later}`})"` : '');

/** Las cuencas de la ANA (assets/cuencas-mapa.json), debajo del detalle. */
export function basinsMarkup(B) {
  if (!B?.units) return '';
  return `<g class="amap-basins" aria-hidden="true">${Object.entries(B.units).map(([c, u]) => `<path d="${u.d}" data-tip="${esc(`${u.n}\nUnidad hidrográfica ${c} de la ANA`)}"></path>`).join('')}</g>`;
}

/** Los lugares de un aviso en la versión B: los departamentos de sus zonas, cada uno con su nivel, o los que nombra. */
const spotPlaces = (a) => (a.zones.size ? a.deps.map((code) => ({ code, level: 'departamento', name: DEP_NAMES[code] })) : a.places);

/** Los que pasan el filtro de nivel. */
const spotsOf = (a, f) => spotPlaces(a).filter((p) => !f.nivel || hasNivel(a, f.nivel, p.code.slice(0, 2), f.fase));

/** Dónde va el círculo de un lugar. Un código sin punto propio (un distrito más nuevo que el mapa) va al de su
 * provincia o su departamento: el aviso se dibuja igual, nunca se pierde. */
const spotXY = (geo, code) => (code.length > 2 && (geo.points[code] || geo.points[code.slice(0, 4)])) || geo.departments.find((d) => d.code === code.slice(0, 2))?.label;

/** Suma un aviso al círculo de uno de sus lugares. */
function addSpot(at, geo, a, p) {
  const xy = spotXY(geo, p.code), dep = p.code.slice(0, 2);
  if (!xy) return;
  const spot = (at[p.code] ||= { code: p.code, xy, name: p.level === 'departamento' ? p.name : `${p.name} (${DEP_NAMES[dep]})`, dep, alerts: [], approx: true });
  spot.alerts.push(a);
  if (!isApprox(p) || a.it.geo?.reviewed) spot.approx = false;
}

export function pings(geo, alerts, f) {
  const at = {};
  for (const a of alerts) for (const p of spotsOf(a, f)) addSpot(at, geo, a, p);
  const spots = Object.values(at).sort((x, y) => y.alerts.length - x.alerts.length);
  return html`${spots.map((s) => {
    const act = s.alerts.filter((a) => ACTIVE.has(a.phase));
    const { cls, soon, rank } = depState(s.alerts, s.code);
    const live = rank === 3 && !soon;
    const rad = Math.min(15, 3.5 + 2.6 * Math.sqrt(s.alerts.length));
    const dim = f.dep && f.dep !== s.dep ? ' dim' : '';
    return html`<g class="ping p-${cls}${soon ? ' soon' : ''}${s.approx ? ' approx' : ''}${dim}" transform="translate(${s.xy[0]} ${s.xy[1]})" data-dep="${s.dep}" data-spot="${s.code}" data-name="${s.name}" tabindex="0" role="button" aria-label="${s.approx ? '≈ ' : ''}${s.name}${s.approx ? ' (lugar aproximado)' : ''}: ${stateText(s.alerts, s.code)}">
      ${live ? html`<circle class="pulse" r="${rad}"></circle>` : ''}<circle class="dot" r="${rad}"></circle></g>`;
  })}`;
}

// ---------------------------------------------------------------------------
// Vistas de cada versión
// ---------------------------------------------------------------------------
function svgMap(geo, inner, label) {
  return html`<svg class="amap-svg" viewBox="0 0 ${geo.width} ${geo.height}" role="group" aria-label="${label}" preserveAspectRatio="xMidYMid meet">${DEFS}${inner}</svg>`;
}

const LEGEND_NOTE = {
  A: 'Color: el nivel más alto de hoy en algún lugar del departamento, en la escala de la institución que lo emitió (rojo es el más alto); un aviso por zonas da a cada departamento el nivel más alto de sus distritos en el mapa de hoy. Si en los próximos días sube, lleva rayas de ese nivel; si hoy no tiene nada, rayas sobre gris. Pase el cursor para ver sus provincias y elíjalo para ver sus distritos. El número: cuántos avisos vigentes o próximos tiene.',
  B: 'Cada círculo es un lugar con avisos (distrito, provincia o departamento, según lo que dice la fuente); el tamaño es la cantidad. El anillo que late: un aviso rojo vigente ahora.',
  C: 'Color del mapa: el nivel más alto de hoy en el departamento; rayas: el nivel más alto que viene, si es mayor. Toque una celda de la matriz para filtrar por nivel y momento.',
  D: 'Barra: la vigencia que declara la institución. Barra que se desvanece: un estado actual sin fecha de fin (un río, un volcán). La línea vertical marca este momento.',
};
function legend(kind) {
  const sw = (cls, txt) => html`<li><span class="sw sw-${cls}"></span>${txt}</li>`;
  const extra = kind === 'B' ? html`<li><span class="sw sw-soon"></span>Punteado: próximo</li><li><span class="sw sw-approx"></span>Más claro: ≈ lugar aproximado</li>`
    : kind === 'D' ? html`<li><span class="sw sw-fade"></span>Estado actual</li>`
      : html`<li><span class="sw sw-r2 sw-striped"></span>Rayado sobre gris: solo próximo</li><li><span class="sw sw-up"></span>Rayado sobre el color: el de hoy, con rayas del nivel más alto que viene</li>${kind === 'A' ? html`<li><span class="sw sw-badge">3</span>Avisos activos</li>` : ''}`;
  return html`<div class="amap-legend-box"><ul class="amap-legend">${sw('r3', 'Rojo')}${sw('r2', 'Naranja')}${sw('r1', 'Amarillo')}${sw('un', 'Sin nivel de aviso (verde, reporte, sin escala o varios niveles)')}${sw('rep', 'Solo reportes o pasados')}${extra}</ul>
    <p class="muted small">${LEGEND_NOTE[kind]}</p></div>`;
}

function matrix(alerts, f) {
  const rows = [['3', 'Rojo'], ['2', 'Naranja'], ['1', 'Amarillo'], ['0', 'Verde'], ['sin', 'Sin nivel']];
  const cols = FASES.slice(1);
  const base = alerts.filter((a) => matches(a, f, { ignore: ['fase', 'nivel'] }));
  const cnt = (r, c) => base.filter((a) => matches(a, { dep: f.dep, fase: c, nivel: r })).length;
  return html`<div class="amap-matrix-wrap"><table class="amap-matrix"><caption>Avisos por nivel y momento</caption>
    <thead><tr><th scope="col"><span class="visually-hidden">Nivel</span></th>${cols.map(([, l]) => html`<th scope="col">${l}</th>`)}</tr></thead>
    <tbody>${rows.map(([r, l]) => html`<tr><th scope="row"><span class="sw sw-${r === 'sin' ? 'un' : `r${r}`}"></span>${l}</th>${cols.map(([c, cl]) => {
      const n = cnt(r, c);
      const on = f.fase === c && f.nivel === r;
      return html`<td><button type="button" class="cell c-${r === 'sin' ? 'un' : `r${r}`}${on ? ' on' : ''}" data-fase="${c}" data-nivel="${r}" aria-pressed="${String(on)}" style="--a:${n ? (r === 'sin' || r === '0' ? 0.45 : r === '1' ? 0.75 : 0.9) : 0}" aria-label="${l}, ${cl.toLowerCase()}: ${n}" ${raw(n ? '' : 'disabled')}>${n}</button></td>`;
    })}</tr>`)}</tbody></table></div>`;
}

/** Los departamentos del mapa, del nivel más alto al más bajo; entre iguales, el que tiene más avisos. */
export function depRanking(alerts, f, limit = 10) {
  const by = aggregate(alerts.filter((a) => matches(a, f, { ignore: ['dep'] })), f.nivel, f.fase);
  const rows = Object.entries(by).map(([d, list]) => ({ d, list, st: depState(list, d), act: list.filter((a) => ACTIVE.has(a.phase)) }))
    .sort((x, y) => y.st.rank - x.st.rank || y.act.length - x.act.length || y.list.length - x.list.length);
  if (!rows.length) return html`<p class="muted small">Ningún departamento con este filtro.</p>`;
  const { van, faltan } = corta(rows, limit), max = Math.max(1, ...van.map((r) => r.list.length));
  return html`<h3 class="amap-h3">Departamentos, por su nivel más alto</h3><ol class="amap-rank">${van.map(({ d, list, st }) => {
    const seg = (cls, n) => (n ? html`<span class="seg-${cls}" style="width:${(100 * n) / max}%"></span>` : '');
    const by3 = (r) => list.filter((a) => ACTIVE.has(a.phase) && rankIn(a, d) === r).length;
    return html`<li><button type="button" class="rank-row${f.dep === d ? ' on' : ''}" data-dep="${d}" aria-pressed="${String(f.dep === d)}" aria-label="${DEP_NAMES[d]} ${list.length}: ${stateText(list, d)}">
      <span class="rank-name">${DEP_NAMES[d]}</span> <span class="rank-bar">${seg('r3', by3(3))}${seg('r2', by3(2))}${seg('r1', by3(1))}${seg('un', by3(0))}${seg('rep', list.filter((a) => !ACTIVE.has(a.phase)).length)}</span> <span class="rank-n">${list.length}</span></button></li>`;
  })}</ol>${faltan ? html`<p class="muted small">Son los ${van.length} primeros de ${rows.length}. Todos están en «Ver el mapa como lista».</p>` : ''}`;
}

/** Barras que se ven al abrir la cronología; las demás, con un botón. */
const TL_MAX = 14;
/** El orden de la cronología: primero lo vigente y lo próximo, del nivel más alto al más bajo; dentro, por fecha de
 * inicio. Antes eran las 14 primeras por fecha de inicio, y un aviso rojo que empezaba hoy podía quedar fuera de la
 * vista detrás de los amarillos de ayer. */
const porNivelYFecha = (rows, dep) => {
  const nivel = ({ a }) => Math.max(topRank(a, dep), topRank(a, dep, rankLater));
  return rows.sort((x, y) => ACTIVE.has(y.a.phase) - ACTIVE.has(x.a.phase) || nivel(y) - nivel(x) || x.a0 - y.a0);
};
/** Bajo la cronología: cuántos avisos se ven de cuántos y qué nivel tienen los que faltan. */
function tlMore(rows, shown, dep) {
  if (rows.length <= TL_MAX) return '';
  const resto = rows.slice(shown.length).map((x) => x.a);
  return html`<p class="small tl-more">Se muestran <strong>${shown.length} de ${rows.length}</strong> avisos. ${resto.length ? faltan(resto, dep) : ''} <button type="button" class="linkish" data-tl-todos>${resto.length ? 'Ver todos' : 'Ver menos'}</button></p>`;
}

export function timeline(alerts, f, now, todos = false) {
  const t0 = now - 24 * H, t1 = now + 96 * H;
  const pos = (t) => Math.max(0, Math.min(100, ((t - t0) / (t1 - t0)) * 100));
  // Uno que el SENAMHI cerró no dura hasta el fin que tenía: su barra llegaba a los días que ya no rige.
  const rows = porNivelYFecha(alerts.filter((a) => matches(a, f) && (ACTIVE.has(a.phase) || (a.phase === 'vencida' && !closed(a))))
    .map((a) => {
      const a0 = a.valid?.from ? Date.parse(a.valid.from) : Date.parse(a.date);
      const a1 = a.valid?.until ? Date.parse(a.valid.until) : Date.parse(a.date) + (a.it.currentHours || 24) * H;
      return { a, a0, a1 };
    })
    .filter((r) => r.a1 >= t0 && r.a0 <= t1), f.dep);
  const days = [];
  for (let d = new Date(t0); d.getTime() <= t1; d = new Date(d.getTime() + 24 * H)) {
    const mid = new Date(new Date(d).setUTCHours(5, 0, 0, 0)); // medianoche en Lima (UTC−5)
    if (mid.getTime() >= t0 && mid.getTime() <= t1) days.push(mid.getTime());
  }
  const shown = todos ? rows : rows.slice(0, TL_MAX);
  // El nombre accesible empieza por lo que se ve en la fila (departamentos e institución), WCAG 2.5.3.
  // Nombra primero donde el aviso tiene el nivel de la barra: en orden de código, una barra roja decía «Amazonas, Áncash».
  const tlDeps = (a) => [...a.deps].sort((x, y) => (y === f.dep) - (x === f.dep) || rankIn(a, y) - rankIn(a, x));
  const tlRank = (a) => (f.dep && a.deps.includes(f.dep) ? rankIn(a, f.dep) : rankOf(a) || zoneTop(a));
  const tlWhere = (a) => (a.deps.length ? tlDeps(a).slice(0, 2).map((d) => DEP_NAMES[d]).join(', ') + (a.deps.length > 2 ? ` +${a.deps.length - 2}` : '') : 'Sin departamento');
  return html`<div class="amap-tl" role="group" aria-label="Avisos entre ayer y los próximos cuatro días">
    <div class="tl-axis" aria-hidden="true">${days.map((d) => html`<span style="left:${pos(d)}%">${fmtDay.format(new Date(d + 12 * H))}</span>`)}<span class="tl-now" style="left:${pos(now)}%">ahora</span></div>
    <ol class="tl-rows">${shown.length ? shown.map(({ a, a0, a1 }) => html`<li><button type="button" title="${a.title}" class="tl-row${f.dep && a.deps.includes(f.dep) ? ' on' : ''}" data-dep="${tlDeps(a)[0] || ''}" data-id="${a.id}" aria-label="${tlWhere(a)} ${a.inst}: ${a.title}. ${phaseText(a)}">
      <span class="tl-lbl">${tlWhere(a)} <small>${a.inst}</small></span>
      <span class="tl-track"><span class="tl-bar b-${tlRank(a) ? `r${tlRank(a)}` : 'un'}${a.phase === 'vencida' ? ' past' : ''}${a.kind !== 'pronostico' && !a.valid ? ' state' : ''}" style="left:${pos(a0)}%;width:${Math.max(1.2, pos(a1) - pos(a0))}%"></span><span class="tl-nowline" style="left:${pos(now)}%"></span></span></button></li>`)
      : html`<li class="muted small">Ningún aviso con vigencia entre ayer y los próximos cuatro días con este filtro.</li>`}</ol>
    ${tlMore(rows, shown, f.dep)}</div>`;
}

function filtersHtml(f, alerts) {
  const n = (k, v) => alerts.filter((a) => matches(a, { ...f, [k]: v }, {})).length;
  const group = (k, label, opts) => html`<div class="amap-fg" role="group" aria-label="${label}"><span class="amap-fl">${label}</span>${opts.map(([v, l]) => html`<button type="button" class="kind-chip" data-f="${k}" data-v="${v}" aria-pressed="${String(f[k] === v)}">${l} <span class="muted">${n(k, v)}</span></button>`)}</div>`;
  return html`<div class="amap-filters">
    ${group('fase', 'Momento', FASES)}
    ${group('nivel', 'Nivel', NIVELES)}
    ${group('edad', 'Antigüedad', EDADES)}
    ${f.dep ? html`<button type="button" class="kind-chip dep-on" data-f="dep" data-v="" aria-label="Quitar el filtro de ${DEP_NAMES[f.dep]}">${raw(ICON.pin)}${DEP_NAMES[f.dep]} ${raw(ICON.close)}</button>` : ''}
    ${isFiltered(f) ? html`<button type="button" class="linkish" data-clear>Quitar filtros</button>` : ''}
  </div>`;
}

/** Lo que se abre desde el mapa: el informe (PDF) que ofrece la página de la publicación, si lo hay, o el aviso. */
const abreDe = (a) => (a.it.document ? { url: a.it.document } : a.it);

function national(alerts, f) {
  const list = porNivel(alerts.filter((a) => !a.deps.length && ACTIVE.has(a.phase) && matches(a, f, { ignore: ['dep'] })));
  if (!list.length) return '';
  const inst = [...new Set(list.map((a) => a.inst))].join(', ');
  return html`<details class="amap-nat" data-abre="nacional"><summary><strong>${list.length}</strong> ${list.length === 1 ? 'aviso vigente o próximo' : 'avisos vigentes o próximos'} sin departamento en su fuente <span class="muted">(${inst}): no aparecen en el mapa</span></summary>
    <ul>${list.map((a) => html`<li>${levelChip(a, { small: true })} ${tituloYDatos(abreDe(a), shortTitle(a.title), raw(' data-detail'))} <span class="muted small">${phaseText(a)}</span></li>`)}</ul></details>`;
}

/** Titulares en mayúsculas (boletines del COEN) en tipo oración, y recortados. */
export function shortTitle(t, max = 120) {
  let s = t.replace(/^Aviso del SENAMHI: /, 'SENAMHI: ');
  const letters = s.replace(/[^A-Za-zÁÉÍÓÚÑáéíóúñ]/g, '');
  if (letters && letters.replace(/[^A-ZÁÉÍÓÚÑ]/g, '').length / letters.length > 0.7) {
    s = s.toLowerCase().replace(/^./, (c) => c.toUpperCase()).replace(/\b(indeci|coen|senamhi|igp|dhn)\b/g, (w) => w.toUpperCase()).replace(/n° (\d)/g, 'N° $1');
  }
  return s.length > max ? `${s.slice(0, max - 1)}…` : s;
}

function depList(geo, by) {
  const rows = geo.departments.map((d) => ({ d, list: by[d.code] || [] })).filter((r) => r.list.length);
  return html`<details class="amap-a11y" data-abre="lista"><summary>Ver el mapa como lista</summary><ul>${rows.map(({ d, list }) => html`<li><button type="button" class="linkish" data-dep="${d.code}">${depLabel(d.code, list)}</button></li>`)}</ul></details>`;
}

// ---------------------------------------------------------------------------
// Vistas de detalle: los avisos por cuenca y los distritos en aviso con su historia
// ---------------------------------------------------------------------------
export const VISTAS = EXPERIMENTS.noticias.variants;
const VISTA_LABEL = { resumen: 'Resumen', cuencas: 'Por cuenca', distritos: 'Distritos y su historia' };
const VISTA_HINT = { resumen: 'Avisos por departamento (versión A–D)', cuencas: 'Avisos por cuenca de la ANA, con lo que pasó antes en cada una', distritos: 'Distritos en aviso, coloreados por cuántas veces tuvieron daños antes' };

/** La memoria de cada distrito, provincia y cuenca en una fila (python -m tools.build_historico → history_payload). */
function prepHistory(h) {
  const col = Object.fromEntries(h.cols.map((c, i) => [c, i]));
  const wrap = (rows) => new Map(Object.entries(rows).map(([c, v]) => [c, Object.fromEntries(Object.entries(col).map(([k, i]) => [k, v[i]]))]));
  return { distritos: wrap(h.distritos), provincias: wrap(h.provincias), cuencas: wrap(h.cuencas), peligros: h.peligros };
}
const historyRows = () => callado('assets/historico/historia.json', prepHistory);

/** Punto dentro de un anillo (regla par-impar). */
export function inRing(x, y, ring) {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [xi, yi] = ring[i], [xj, yj] = ring[j];
    if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

/** Los distritos cuyo centro cae dentro de las formas de un aviso (sin zonas por nivel calculadas). */
function centersInShapes(d, geo, codes, put) {
  const rings = (d.shapes || []).flatMap((sh) => (sh.rings || []).filter((r) => r.length >= 4).map((r) => r.map(([lon, lat]) => project(geo, lon, lat))));
  if (!rings.length) return;
  for (const c of codes) {
    const xy = geo.points[c];
    if (xy && rings.some((r) => inRing(xy[0], xy[1], r))) put(c, 'zona');
  }
}

// Por aviso ya leído a su hora (``prepare``): con su id y su fase, la pestaña abierta conservaba los distritos de ayer.
const TOUCH = new WeakMap();
/**
 * Los distritos que toca un aviso, más finos que su departamento: Map(código → cómo). «lugar»: el distrito que nombra;
 * «provincia»: los distritos de una provincia que nombra o que expone un aviso de corto plazo; «quebradas»: los
 * distritos con quebradas en aviso; «punto»: el de un centro poblado o un río que nombra; «zona»: los distritos cuyo
 * centro cae dentro de la zona de un aviso del SENAMHI; «zonas»: los distritos de sus zonas por nivel (``detail.zones``,
 * que el pipeline calcula con la superficie cubierta y reemplazan a «zona»). Un aviso que solo nombra departamentos no
 * toca ninguno.
 */
export function alertDistricts(a, geo, codes) {
  if (TOUCH.has(a)) return TOUCH.get(a);
  const out = new Map();
  const put = (c, how) => { if (!out.has(c)) out.set(c, how); };
  const prov = (p) => codes.filter((c) => c.startsWith(p)).forEach((c) => put(c, 'provincia'));
  for (const p of a.places) {
    if (p.code.length === 6) put(p.code, 'lugar');
    else if (p.code.length === 4) prov(p.code);
  }
  const d = a.detail || {};
  for (const ar of d.areas || []) {
    if (ar.code?.length === 6) put(ar.code, 'quebradas');
    else if (ar.code?.length === 4) prov(ar.code);
  }
  for (const p of d.points || []) if (p.district && (p.kind === 'centro-poblado' || p.kind === 'cuerpo-de-agua')) put(p.district, 'punto');
  if (a.zones?.size) for (const c of a.zones.keys()) put(c, 'zonas');
  else if (ACTIVE.has(a.phase)) centersInShapes(d, geo, codes, put);
  TOUCH.set(a, out);
  return out;
}

/** Avisos por distrito y por cuenca; ``coarse``: los que solo nombran departamentos. */
export function alertUnits(alerts, geo, codes, basinOf) {
  const dist = new Map(), basin = new Map(), coarse = [];
  const push = (m, k, a) => { if (!m.has(k)) m.set(k, []); if (!m.get(k).includes(a)) m.get(k).push(a); };
  for (const a of alerts) {
    const ds = alertDistricts(a, geo, codes);
    if (!ds.size && !(a.detail?.points || []).some((p) => p.basin?.code)) { if (a.deps.length) coarse.push(a); continue; }
    for (const c of ds.keys()) {
      push(dist, c, a);
      const b = basinOf[c];
      if (b) push(basin, b, a);
    }
    for (const p of a.detail?.points || []) if (p.basin?.code && (p.kind === 'centro-poblado' || p.kind === 'cuerpo-de-agua')) push(basin, p.basin.code, a);
  }
  return { dist, basin, coarse };
}

const HOW = { lugar: 'el aviso nombra el distrito', provincia: 'el aviso nombra su provincia', quebradas: 'quebradas con probable activación', punto: 'el aviso nombra un lugar del distrito', zona: 'su centro está en la zona del aviso', zonas: 'en las zonas por nivel del aviso del SENAMHI' };
const YEAR_BREAKS = [0.05, 0.1, 0.2, 0.35];
const freqCls = (h) => (!h || !h.aniosCobertura ? 'na' : !h.aniosConEvento ? 'none' : `q${Math.min(4, YEAR_BREAKS.filter((b) => h.aniosConEvento / h.aniosCobertura >= b).length)}`);
const pct0 = (v) => `${Math.round(v * 100)} %`;
function memoryLine(h, H, { basin = false } = {}) {
  if (!h) return 'Sin registros en la memoria de desastres.';
  const hz = h.peligro >= 0 ? (H.peligros[h.peligro] || '') : '';
  const freq = h.aniosCobertura ? `daños en ${h.aniosConEvento} de ${h.aniosCobertura} años (1970-2015)` : `${h.aniosConEvento} temporadas con registros${h.desde ? ` desde ${h.desde}` : ''}`;
  const great = h.grandesNinos === 1 ? ', 1 gran Niño' : h.grandesNinos ? `, ${h.grandesNinos} grandes Niños` : '';
  const last = h.ultimo ? (h.ultimo.length === 4 ? h.ultimo : fmtDate(h.ultimo)) : '';
  return `Memoria: ${fmtNumber(h.registros)} registros, ${freq}${great}${h.muertos ? `, ${fmtNumber(h.muertos)} fallecidos o desaparecidos` : ''}${hz ? `; lo más frecuente: ${hz.toLowerCase().replace('/', ' o ')}` : ''}${!basin && last ? `; último registro: ${last}` : ''}.`;
}

/** Los distritos de una cuenca, de distrito → cuenca (assets/cuencas-mapa.json). */
function basinDistricts(basinOf) {
  const out = {};
  for (const [c, b] of Object.entries(basinOf || {})) (out[b] ||= []).push(c);
  return (code) => out[code] || [];
}

/** Con un filtro de nivel, los avisos de cada lugar que tienen ese nivel allí, y solo los lugares con alguno. */
function inLevel(map, { nivel, fase }, unitCode) {
  if (!nivel) return map;
  return new Map([...map].map(([c, list]) => [c, list.filter((a) => hasNivel(a, nivel, unitCode(c), fase))]).filter(([, list]) => list.length));
}

/** El estado de una cuenca en su cuadro: «Nivel rojo hoy: 3 avisos vigentes o próximos, 1 reportes o pasados». */
function basinState(list, inside) {
  if (!list.length) return 'Sin avisos con este filtro';
  const act = list.filter((a) => ACTIVE.has(a.phase)).length;
  const state = stateText(list, inside).split('. ')[0];
  return `${state[0].toUpperCase()}${state.slice(1)}: ${act} avisos vigentes o próximos, ${list.length - act} reportes o pasados`;
}

/** Mapa y panel de una vista de detalle. ``sel``: la cuenca o el distrito elegido. */
export function detailView(kind, geo, vis, f, ctx, sel = '') {
  const { districts, B, H } = ctx;
  const codes = Object.keys(districts).filter((c) => c.length === 6);
  const U = alertUnits(vis, geo, codes, B.districts || {});
  const deps = html`<g class="amap-deps" aria-hidden="true">${geo.departments.map((d) => html`<path d="${d.d}"></path>`)}</g>`;
  const label = kind === 'cuencas' ? 'Cuencas de la ANA con avisos' : 'Distritos con avisos y su historia de daños';
  const memo = (code) => (kind === 'cuencas' ? H.cuencas.get(code) : H.distritos.get(code));
  const nameOf = (code) => (kind === 'cuencas' ? B.units[code]?.n || code : `${memo(code)?.nombre || code} (${DEP_NAMES[code.slice(0, 2)]})`);
  const link = (code) => (kind === 'cuencas' ? `#/memoria?vista=cuencas&cuenca=${code}` : `#/memoria?nivel=distrito&area=${code}`);
  // Dónde se mira el nivel de un aviso: el distrito, o los distritos de la cuenca (uno rojo en Piura no la pinta de
  // rojo si en ella es amarillo).
  const [unitCode, all] = kind === 'cuencas' ? [basinDistricts(B.districts), U.basin] : [(code) => code, U.dist];
  const map = inLevel(all, f, unitCode);
  let shapes;
  if (kind === 'cuencas') {
    shapes = Object.entries(B.units).map(([code, u]) => {
      const list = map.get(code) || [];
      const st = depState(list, unitCode(code));
      const fill = fillOf(st);
      const tip = `${u.n}\n${basinState(list, unitCode(code))}\n${memoryLine(memo(code), H, { basin: true })}`;
      return `<path class="bas d-${st.cls}${sel === code ? ' sel' : ''}${f.dep && list.length && !list.some((a) => a.deps.includes(f.dep)) ? ' dim' : ''}" d="${u.d}" data-basin="${code}" data-tip="${esc(tip)}"${fill ? ` style="fill:${fill}"` : ''}></path>`;
    }).join('');
  } else {
    shapes = [...map.entries()].filter(([c]) => districts[c]).map(([code, list]) => {
      const st = depState(list, code);
      const h = memo(code);
      const how = [...new Set(list.map((a) => alertDistricts(a, geo, codes).get(code)))].map((k) => HOW[k]).join('; ');
      const tip = `${nameOf(code)}\n${list.filter((a) => ACTIVE.has(a.phase)).length} avisos vigentes o próximos (${how})\n${memoryLine(h, H)}`;
      return `<path class="dist hz-${freqCls(h)} s-${st.cls}${sel === code ? ' sel' : ''}${f.dep && f.dep !== code.slice(0, 2) ? ' dim' : ''}" d="${districts[code].d}" data-dist="${code}" data-tip="${esc(tip)}"></path>`;
    }).join('');
  }
  const ring = sel && (kind === 'cuencas' ? B.units[sel]?.d : districts[sel]?.d);
  const svg = html`<svg class="amap-svg amap-det amap-det-${kind}" viewBox="0 0 ${geo.width} ${geo.height}" role="group" aria-label="${label}" preserveAspectRatio="xMidYMid meet">${DEFS}${kind === 'distritos' ? deps : ''}${raw(shapes)}${kind === 'cuencas' ? deps : ''}${ring ? html`<g class="sel-ring" aria-hidden="true">${['sel-glow', 'sel-case', 'sel-line'].map((k) => html`<path class="${k}" d="${ring}"></path>`)}</g>` : ''}</svg>`;
  // Panel: lo elegido, o el ranking (primero el nivel más alto vigente; entre iguales, el que más daños tuvo antes).
  const score = (code) => { const h = memo(code); return h ? (h.aniosCobertura ? h.aniosConEvento / h.aniosCobertura : h.aniosConEvento / 60) : 0; };
  const rows = [...map.entries()].map(([code, list]) => ({ code, list, st: depState(list, unitCode(code)), act: list.filter((a) => ACTIVE.has(a.phase)).length }))
    .filter((r) => r.act || f.fase)
    .sort((x, y) => y.st.rank - x.st.rank || score(y.code) - score(x.code) || y.list.length - x.list.length);
  const unit = kind === 'cuencas' ? 'cuencas' : 'distritos';
  let side;
  if (sel) {
    const list = map.get(sel) || [];
    side = html`<div class="amap-sel"><div class="amap-sel-top"><h3 class="amap-h3">${nameOf(sel)}</h3><button type="button" class="icon-btn" data-${kind === 'cuencas' ? 'basin' : 'dist'}="" aria-label="Cerrar">${raw(ICON.close)}</button></div>
      <p class="amap-memo">${raw(ICON.clock)}<span>${memoryLine(memo(sel), H, { basin: kind === 'cuencas' })} <a href="${link(sel)}" data-memoria>Ver su memoria de desastres</a></span></p>
      ${selHtml(list, { foot: 'Los avisos y noticias están en la lista de abajo.', code: unitCode(sel) })}</div>`;
  } else {
    side = html`<div class="amap-sel"><h3 class="amap-h3">${kind === 'cuencas' ? 'Cuencas con avisos' : 'Distritos en aviso que más daños tuvieron antes'}</h3>
      <p class="muted small">${rows.length} ${unit} con avisos ${f.fase ? 'con este filtro' : 'vigentes o próximos'}. ${U.coarse.length ? `${U.coarse.length} avisos solo nombran departamentos y no entran en este detalle (están en el resumen).` : ''}</p>
      ${rows.length ? html`<ol class="amap-rank amap-rank-det">${rows.slice(0, 12).map(({ code, list, st }) => {
        const h = memo(code);
        const freq = h ? (h.aniosCobertura ? `${pct0(h.aniosConEvento / h.aniosCobertura)} de los años con daños` : `${h.aniosConEvento} temporadas con registros`) : 'sin registros';
        return html`<li><button type="button" class="rank-row" data-${kind === 'cuencas' ? 'basin' : 'dist'}="${code}" aria-label="${nameOf(code)} ${freq} ${list.length}: ${stateText(list, unitCode(code))}">
          <span class="rank-name">${nameOf(code)} <small class="muted">${freq}</small></span><span class="lvl-dot d-${st.cls}" aria-hidden="true"></span> <span class="rank-n">${list.length}</span></button></li>`;
      })}</ol>${rows.length > 12 ? html`<p class="muted small">y ${rows.length - 12} ${unit} más.</p>` : ''}` : html`<p class="muted small">Ningún aviso de este filtro nombra un lugar más fino que el departamento.</p>`}
      <p class="muted small">${kind === 'cuencas' ? 'Color: el nivel más alto que tienen hoy los avisos dentro de la cuenca (en sus distritos, los que tienen el 80 % o más de su superficie en ella, o en los lugares que nombran).' : 'Relleno: la parte de los años de DesInventar (1970-2015) con daños en el distrito; borde: el nivel más alto de sus avisos.'} La memoria es lo que pasó antes, no un pronóstico.</p></div>`;
  }
  const legend = kind === 'cuencas'
    ? html`<div class="amap-legend-box"><ul class="amap-legend"><li><span class="sw sw-r3"></span>Rojo</li><li><span class="sw sw-r2"></span>Naranja</li><li><span class="sw sw-r1"></span>Amarillo</li><li><span class="sw sw-un"></span>Sin nivel en la fuente</li><li><span class="sw sw-rep"></span>Solo reportes o pasados</li><li><span class="sw sw-r2 sw-striped"></span>Rayado sobre gris: solo próximo</li><li><span class="sw sw-up"></span>Rayado sobre el color: el de hoy, con rayas del nivel más alto que viene</li></ul></div>`
    : html`<div class="amap-legend-box"><ul class="amap-legend"><li><span class="sw hz-none"></span>Sin daños registrados</li><li><span class="sw hz-q0"></span>Menos del 5 % de los años</li><li><span class="sw hz-q1"></span>5–10 %</li><li><span class="sw hz-q2"></span>10–20 %</li><li><span class="sw hz-q3"></span>20–35 %</li><li><span class="sw hz-q4"></span>35 % o más</li></ul>
      <ul class="amap-legend"><li><span class="sw sw-ring r3"></span>Borde rojo</li><li><span class="sw sw-ring r2"></span>Naranja</li><li><span class="sw sw-ring r1"></span>Amarillo</li><li><span class="sw sw-ring un"></span>Sin nivel</li></ul></div>`;
  return { svg, side, legend };
}

// ---------------------------------------------------------------------------
// Montaje
// ---------------------------------------------------------------------------
/** Trazos de los distritos y las provincias (los del mapa de la memoria), para los avisos de quebradas y las provincias
 * expuestas de un aviso de corto plazo; se piden solo si hacen falta. */
// Lo que falte de estos tres se dice en el lugar del mapa, con su «Reintentar» (``pedidos``), y no también en la franja de arriba.
const juntaFormas = (m) => ({ ...(m.provinces || {}), ...conForma('districts')(m).districts });
const districtShapes = () => callado('assets/historico/mapa.json', juntaFormas);
const cuencasForma = conForma('units', 'districts');
const basinShapes = () => callado('assets/cuencas-mapa.json', cuencasForma);

function layersHtml(layers, alerts) {
  const kinds = new Set(alerts.flatMap((a) => (a.detail?.points || []).map((p) => p.kind)));
  const shapes = alerts.some((a) => ACTIVE.has(a.phase) && a.detail?.shapes?.length);
  const areaKinds = new Set(alerts.filter((a) => ACTIVE.has(a.phase)).flatMap((a) => (a.detail?.areas || []).filter((ar) => ownStroke(ar, a)).map((ar) => ar.kind || 'quebradas')));
  const key = [shapes ? html`<li><span class="sw sw-shape"></span>Zona de un aviso del SENAMHI</li>` : '', areaKinds.has('quebradas') ? html`<li><span class="sw sw-area"></span>Distritos con quebradas en aviso</li>` : '',
    areaKinds.has('provincia') ? html`<li><span class="sw sw-prov"></span>Provincias expuestas (aviso de corto plazo)</li>` : '',
    ...[['estacion', 'sw-k-estacion', 'Estación hidrológica'], ['epicentro', 'sw-k-epicentro', 'Epicentro'], ['volcan', 'sw-k-volcan', 'Volcán'],
      ['focos', 'sw-k-focos', 'Focos de calor (celdas de ~11 km)'], ['centro-poblado', 'sw-k-cp', 'Centro poblado del reporte'],
      ['cuerpo-de-agua', 'sw-k-agua', 'Río, quebrada o laguna del reporte (con su tramo)']]
      .filter(([k]) => kinds.has(k)).map(([, c, t]) => html`<li><span class="sw ${c}"></span>${t}</li>`)].filter(Boolean);
  return html`<div class="amap-layers" role="group" aria-label="Capas del mapa">
    <button type="button" class="kind-chip" data-layer="detalle" aria-pressed="${String(layers.detalle)}">Formas y puntos</button>
    <button type="button" class="kind-chip" data-layer="cuencas" aria-pressed="${String(layers.cuencas)}"><span class="sw sw-basin"></span>Cuencas (ANA)</button>
    ${layers.detalle && key.length ? html`<ul class="amap-legend amap-legend-detail">${key}</ul>` : ''}</div>`;
}

/** Versiones B a D: el desglose del departamento elegido arriba del panel (la A lo trae en su cuadro). */
function selZonesHtml(list, dep) {
  const z = list ? zoneBreakdown(list, dep, { open: true }) : '';
  return z ? html`<div class="amap-sel"><h3 class="amap-h3">${DEP_NAMES[dep]}</h3>${z}</div>` : '';
}

/** Lo que se ve en lugar del mapa si no llegan los contornos de los departamentos o el mapa falla. */
export const NO_MAP = html`<p class="notice notice-warn" role="alert">${raw(ICON.triangle)}<span>No llegó el mapa de alertas. Los avisos están más abajo, en «Fuentes oficiales». Para ver el mapa, revise su conexión y recargue la página.</span></p>`;
/** Lo que dice el mapa cuando no llegó algo suyo: el contorno de los distritos en «Resumen», o los datos de un detalle. */
const FALTA = {
  mapa: 'No llegó el contorno de los distritos: este mapa no muestra cuáles abarca cada aviso, solo su departamento.',
  detalle: 'No llegaron los datos de esta vista; los avisos por departamento siguen en «Resumen».',
};
const SHAPES_COMING = html`<p class="muted small" role="status">Cargando el contorno de los distritos…</p>`;
/** Algún aviso de los que se ven pinta provincias o distritos: los que nombra, y los de sus zonas en el departamento ``dep``. */
const paintsShapes = (alerts, dep) => alerts.some((a) => ACTIVE.has(a.phase)
  && (a.detail?.areas?.some((ar) => ownStroke(ar, a)) || (dep && [...a.zones.keys()].some((c) => c.startsWith(dep)))));

/** El mapa por departamento no espera más que esto lo que solo le agrega detalle; cuando llega, se redibuja. */
const DETAIL_WAIT_MS = 2000;
const soon = (loads) => Promise.race([Promise.all(loads), new Promise((r) => { setTimeout(r, DETAIL_WAIT_MS); })]);

const VIDS = VISTAS.map(([k]) => k);
const vistaInicial = (pedida, propia) => (VIDS.includes(pedida) ? pedida : propia);
const porZonas = (alerts) => alerts.some((a) => a.zones.size);
const conFormas = (alerts) => porZonas(alerts) || alerts.some((a) => a.detail?.areas?.length);

export async function mountAlertMap(el, { feed, getFilter, onFilter, onAviso = () => {}, onHora = () => {} }) {
  if (!el) return null;
  const [geo] = await Promise.all([geometry(), abReady()]);
  const session = ab();
  // La vista (ab.js «noticias»): la del enlace (?vista=, sin contarla si no es la suya) o la de esta persona.
  const vsession = ab('noticias');
  let vista = vistaInicial(getFilter().vista, vsession.own);
  vsession.show(vista);
  let sel = '';
  let det = null;  // {districts, B, H} de las vistas de detalle cuando llegan
  // Cada redibujo mientras llegan (un filtro, el reloj) no encadena otra carga.
  const P = pedidos({
    mapa: () => districtShapes().then((d) => (districts ||= d)),
    detalle: () => Promise.all([districtShapes(), basinShapes(), historyRows()]).then(([d, B, H]) => d && B && H && (det = { districts: d, B, H })),
  }, () => again(true));
  const again = (nuevo) => {
    if (drawn) keepingPlace(el, '[data-vista][aria-pressed="true"]', holdBelow(el), () => draw(nuevo));
  };
  let drawn = false, need = ''; // lo que le falta a lo que se ve: «mapa», «detalle» o nada
  const lack = (vis, dep) => {
    if (vista !== 'resumen') return det ? '' : 'detalle';
    return !districts && layers.detalle && paintsShapes(vis, dep) ? 'mapa' : '';
  };
  const missing = (vis, dep, nuevo) => {
    need = lack(vis, dep);
    if (!need) return '';
    P.falta(need);
    return P.aviso(need, FALTA[need], nuevo) || (need === 'mapa' ? SHAPES_COMING : '');
  };
  let model = prepare(feed);
  if (!model.alerts.length && !model.sources.total) return null;
  if (!geo) throw new Error('peru-map.json: no llegó, o llegó con otra forma');
  // Capas: el detalle de cada aviso (formas, distritos con quebradas, puntos) y las cuencas de la ANA.
  const layers = { detalle: true, cuencas: false };
  let districts = null;
  await soon([
    conFormas(model.alerts) && P.trae('mapa'),
    // Los nombres de las provincias y los distritos del desglose por zonas (sin ellos, el código de ubigeo).
    porZonas(model.alerts) && !NAMES && historyRows().then((rows) => (NAMES = rows) && again()),
  ]);
  let basinsGeo = null;
  let tlTodos = false;  // la cronología, entera
  // Adónde va el foco si el control que se pulsó ya no existe tras redibujar (lib/foco.js); el título, al final.
  let caidas = [];
  // El cuadro del puntero y del foco se monta una vez: sobrevive a los redibujos (lib/cuadro.js).
  const cuadro = montarCuadro(el, {
    caja: () => $('.amap-tip', el),
    forma: (t) => (t.closest?.('.amap-svg') ? t.closest('[data-tip], [data-spot], [data-dep]') : null),
    texto: (t, corto) => tipDe(t, corto, model.alerts, readFilter(getFilter())),
    alAbrir: (t) => { if (t.dataset.tip === undefined || t.closest('.amap-det')) mark('hover'); },
  });
  // Las fases avanzan con el reloj, y la lista de abajo con el mapa (``onHora``). También al volver a la pestaña: una
  // página que quedó abierta de noche no espera cinco minutos más para decir qué aviso empezó.
  const alHora = () => { model = prepare(feed); draw(); if (el.isConnected) onHora(); };
  const tick = setInterval(alHora, 5 * 60 * 1000);
  const alVolver = () => { if (!el.isConnected) document.removeEventListener('visibilitychange', alVolver); else if (!document.hidden) alHora(); };
  document.addEventListener('visibilitychange', alVolver);
  const draw = (nuevo) => {
    if (!el.isConnected) { clearInterval(tick); return; }
    const f = readFilter(getFilter());
    const v = session.variant;
    const vis = model.alerts.filter((a) => matches(a, f, { ignore: ['dep'] }));
    const by = aggregate(vis, f.nivel, f.fase);
    const depSel = f.dep ? (by[f.dep] || []) : null;
    const selZones = selZonesHtml(depSel, f.dep);
    const label = 'Mapa del Perú por departamento con los avisos oficiales';
    // El detalle va debajo del anillo del departamento elegido (depShapes lo pone al final).
    const overlay = raw((layers.cuencas ? basinsMarkup(basinsGeo) : '') + (layers.detalle ? detailMarkup(geo, vis, f, { districts }) : ''));
    const tipBox = html`<div class="amap-tip" role="tooltip" hidden></div>${layersHtml(layers, vis)}`;
    let body;
    if (v === 'B') {
      body = html`<div class="amap-grid"><div class="amap-mapbox">${svgMap(geo, html`<g class="outline">${depShapes(geo, by, f, { overlay, paint: false })}</g>${pings(geo, vis, f)}`, label)}${tipBox}</div>
        <div class="amap-side">${legend('B')}${selZones}${depRanking(model.alerts, f, 6)}</div></div>`;
    } else if (v === 'C') {
      body = html`<div class="amap-grid amap-grid-c"><div class="amap-mapbox">${svgMap(geo, depShapes(geo, by, f, { overlay }), label)}${tipBox}</div>
        <div class="amap-side">${selZones}${matrix(model.alerts, f)}${depRanking(model.alerts, f)}${legend('C')}</div></div>`;
    } else if (v === 'D') {
      body = html`<div class="amap-grid amap-grid-d"><div class="amap-mapbox">${svgMap(geo, depShapes(geo, by, f, { overlay }), label)}${tipBox}</div>
        <div class="amap-side">${selZones}<h3 class="amap-h3">Vigencia de los avisos: ayer, hoy y los próximos días</h3>${timeline(model.alerts, f, Date.now(), tlTodos)}${legend('D')}</div></div>`;
    } else {
      body = html`<div class="amap-grid amap-grid-a"><div class="amap-mapbox">${svgMap(geo, depShapes(geo, by, f, { badges: true, overlay }), label)}${tipBox}</div>
        <div class="amap-side">${legend('A')}${depSel ? html`<div class="amap-sel"><h3 class="amap-h3">${DEP_NAMES[f.dep]}</h3>${selHtml(depSel, { foot: 'Sus avisos y noticias están en la lista de abajo.', code: f.dep })}</div>` : html`<p class="muted small">Pase el cursor o toque un departamento para ver sus avisos; haga clic para filtrar las noticias.</p>`}</div></div>`;
    }
    const aviso = missing(vis, f.dep, nuevo);
    if (vista !== 'resumen') {
      const D = det ? detailView(vista, geo, vis, f, det, sel) : null;
      body = html`<div class="amap-grid amap-grid-det"><div class="amap-mapbox">${D ? D.svg : aviso || html`<div class="skeleton" aria-hidden="true"></div><p class="muted">Cargando las cuencas, los distritos y la memoria de desastres…</p>`}<div class="amap-tip" role="tooltip" hidden></div>${D ? D.legend : ''}</div>
        <div class="amap-side">${D ? D.side : ''}</div></div>`;
    }
    const pubAge = model.generatedAt ? (Date.now() - Date.parse(model.generatedAt)) / H : 0;
    const todo = html`<section class="card amap amap-v${vista === 'resumen' ? v : vista}" aria-labelledby="amap-h" data-tour-id="alert-map">
      <div class="amap-head"><div><h2 id="amap-h">Mapa de alertas y avisos oficiales</h2>
        <p class="amap-sum" aria-live="polite">${summary(vis.filter((a) => matches(a, f)), f.dep)}</p>
        <p class="amap-scope small">${scopeNote(model.generatedAt)}</p></div>
        <div class="amap-tools"><div class="hz-views amap-views" role="group" aria-label="Vista del mapa"><div class="seg">${viewBtn('resumen')}</div><span class="hz-views-l" aria-hidden="true">Detalle</span><div class="seg">${VIDS.slice(1).map(viewBtn)}</div></div>
        ${vista === 'resumen' ? html`<label class="amap-ver"><span>Versión del mapa</span><select id="amap-ver">${VARIANTS.map(([k, l]) => html`<option value="${k}" ${k === v ? 'selected' : ''}>Versión ${k}: ${l}</option>`)}</select></label>` : ''}</div></div>
      ${model.sources.total && !model.sources.ok ? html`<p class="notice notice-alert">${raw(ICON.octagon)}<span>Ninguna fuente de alertas respondió en la última actualización: el mapa muestra los últimos avisos conocidos y puede faltar lo más reciente. Consulte directamente al SENAMHI y al INDECI.</span></p>` : ''}
      ${notas(model.sources.filas, [raw(ICON.octagon), raw(ICON.info)])}
      ${!model.hasLevels && model.alerts.length ? html`<p class="notice notice-info">${raw(ICON.info)}<span>Esta publicación es anterior al mapa: los niveles y la vigencia de cada aviso aparecerán con la próxima actualización diaria.</span></p>` : ''}
      ${vista === 'resumen' ? aviso : ''}${body}
      ${filtersHtml(f, model.alerts)}
      ${national(model.alerts, f)}
      ${depList(geo, by)}
      <p class="amap-foot muted small">El nivel y la vigencia de cada aviso son los que publica su institución (SENAMHI, INDECI, IGP, DHN, USGS). El observatorio decide qué lugares se pintan y el color común cuando la institución no usa colores: con los mapas del SENAMHI, un distrito se pinta si el aviso cubre al menos el 5 % de su superficie, y una provincia o un departamento toma el nivel más alto de sus distritos; un aviso sin mapa pinta todo el lugar que nombra. ${levelsNote(model.levels)}${model.sources.total ? `${model.sources.ok} de ${model.sources.total} fuentes de alertas respondieron en la actualización ${model.generatedAt ? `del ${when(model.generatedAt)}` : ''}.` : ''} ${pubAge > 30 ? html`<strong>Esa actualización tiene ${Math.round(pubAge / 24)} días: pueden faltar avisos recientes.</strong>` : 'Los avisos emitidos después llegan con la siguiente actualización.'} Sin avisos no quiere decir sin peligro: ante una emergencia, siga a INDECI, al SENAMHI y a su gobierno local. Límites: INDECI (GEOSINPAD).</p>
    </section>`;
    cuadro.quita();
    // Con su «Cómo leer esto» puesto: llegaba 80 ms después de cada redibujo y bajaba los botones 58 px bajo el dedo.
    redibuja(el, () => { el.innerHTML = String(todo); applyGuides(el); wire(el, f); }, { caidas: [...caidas, '.amap-filters .kind-chip', '#amap-h'], alEnfocar: cuadro.callado });
    caidas = [];
    if (vista === 'resumen') session.mark('view');
    vsession.mark('view');
  };
  const viewBtn = (k) => html`<button type="button" data-vista="${k}" aria-pressed="${String(k === vista)}" title="${VISTA_HINT[k]}">${VISTA_LABEL[k]}</button>`;
  // Las marcas de uso van a la versión A–D en el resumen y siempre a la vista.
  const mark = (e) => { if (vista === 'resumen') session.mark(e); vsession.mark(e); };

  const setF = (partial) => { mark('select'); onFilter(partial); };

  /** Elige una cuenca o un distrito de las vistas de detalle (o lo cierra) y lleva el foco a su ficha, o a la fila que
   * la abrió. */
  const elige = (code) => {
    const antes = sel;
    sel = code;
    caidas = code ? ['.amap-side .amap-h3'] : [`.rank-row[data-basin="${antes}"]`, `.rank-row[data-dist="${antes}"]`, '.amap-side .amap-h3'];
    draw();
  };
  const alternaDep = (f, dep) => setF({ dep: f.dep === dep ? '' : dep });

  /** Los toques y las teclas sobre las formas del mapa. */
  function wireSvg(svg, f) {
    svg.addEventListener('click', (e) => {
      const u = e.target.closest('[data-basin], [data-dist]');
      if (u) {
        const code = u.dataset.basin ?? u.dataset.dist;
        mark('select');
        elige(sel === code ? '' : code);
        return;
      }
      // Un punto de un aviso de varios departamentos no dice de cuál es: vale el que está bajo el puntero.
      const dep = e.target.closest('[data-dep]')?.dataset.dep || depEn(e.clientX, e.clientY);
      if (dep) alternaDep(f, dep);
    });
    svg.addEventListener('keydown', (e) => {
      const t = e.target.closest('[data-dep]');
      if (!t || (e.key !== 'Enter' && e.key !== ' ')) return;
      e.preventDefault();
      alternaDep(f, t.dataset.dep);
    });
  }

  function wire(root, f) {
    const svg = $('.amap-svg', root);
    if (svg) wireSvg(svg, f);
    $$('[data-f]', root).forEach((b) => b.addEventListener('click', () => setF({ [b.dataset.f]: f[b.dataset.f] === b.dataset.v ? '' : b.dataset.v })));
    $('[data-clear]', root)?.addEventListener('click', () => setF({ dep: '', fase: '', nivel: '', edad: '' }));
    $$('.cell', root).forEach((b) => b.addEventListener('click', () => {
      const on = f.fase === b.dataset.fase && f.nivel === b.dataset.nivel;
      setF({ fase: on ? '' : b.dataset.fase, nivel: on ? '' : b.dataset.nivel });
    }));
    $$('.rank-row[data-dep], .amap-a11y [data-dep]', root).forEach((b) => b.addEventListener('click', () => alternaDep(f, b.dataset.dep)));
    // Una barra es un aviso: tocarla lleva a ese aviso en la lista, no a su primer departamento.
    $$('.tl-row', root).forEach((b) => b.addEventListener('click', () => { mark('detail'); onAviso(b.dataset.id); }));
    $('[data-tl-todos]', root)?.addEventListener('click', () => { tlTodos = !tlTodos; draw(); });
    $$('[data-detail]', root).forEach((a) => a.addEventListener('click', () => mark('detail')));
    $$('[data-memoria]', root).forEach((a) => a.addEventListener('click', () => mark('detail')));
    $$('[data-vista]', root).forEach((b) => b.addEventListener('click', () => {
      const k = b.dataset.vista;
      if (k === vista) { $('#reintentar', el)?.click(); return; } // sus datos no llegaron: elegirla otra vez los pide
      vsession.choose(k);
      vista = k;
      sel = '';
      P.elegida(k === 'resumen' ? 'mapa' : 'detalle');
      onFilter({ vista: k });
    }));
    $$('.amap-side [data-basin], .amap-side [data-dist]', root).forEach((b) => b.addEventListener('click', () => {
      const code = b.dataset.basin ?? b.dataset.dist;
      if (code) mark('detail');
      elige(code);
    }));
    $$('[data-layer]', root).forEach((b) => b.addEventListener('click', async () => {
      const k = b.dataset.layer;
      layers[k] = !layers[k];
      if (k === 'cuencas' && layers.cuencas && !basinsGeo) basinsGeo = await basinShapes();
      draw();
    }));
    $('#reintentar', root)?.addEventListener('click', (e) => P.reintenta(need, e.currentTarget));
    $('#amap-ver', root)?.addEventListener('change', (e) => {
      session.choose(e.target.value);
      draw();
    });
  }

  drawn = true;
  again();
  // El enlace dice la vista que se ve, también «Resumen»: sin ella, quien lo recibe ve la suya.
  noteInRoute(el, 'vista', vista);
  return { update: draw, markDetail: () => mark('detail') };
}

// ---------------------------------------------------------------------------
// Resultados de las versiones (#/variantes)
// ---------------------------------------------------------------------------
const EXP_TITLE = {
  mapa: ['Versión del mapa de alertas', 'Noticias, vista Resumen: las cuatro formas de dibujar los avisos por departamento.'],
  memoria: ['Vista con que abre el mapa de la memoria', 'Memoria de desastres: el resumen por área o uno de sus tres detalles.'],
  boletin: ['Forma del Boletín', 'Boletín: la hoja con el mapa del Perú, la hoja con el mosaico de cuadros que lleva el correo o la ficha de impacto.'],
  noticias: ['Vista con que abre el mapa de Noticias', 'Noticias: el resumen (con su versión A–D) o uno de sus dos detalles.'],
  sitio: ['Versión de todo el sitio', 'A, clásica: las trece pestañas en una fila. B, agrupada: cinco secciones con submenús y lo largo plegado. Aquí «usaron» quiere decir que abrieron una segunda pestaña; el tiempo en cada pestaña está en la analítica de la consola.'],
};

/** El veredicto de un experimento en #/variantes: ganadora, desajuste de proporciones (SRM), faltan visitas o empate. */
function verdictText(dec) {
  if (!dec) return '';
  if (dec.winner) return `Gana «${dec.winner}»: el límite inferior de su tasa de uso supera el límite superior de todas las demás. Se muestra a 4 de cada 5 personas que llegan por primera vez; el resto recibe una al azar entre todas.`;
  if (dec.srm?.mismatch) return `Sin ganadora: las primeras visitas sorteadas no se reparten como el sorteo parejo (χ² = ${dec.srm.chi2.toFixed(1)}, p = ${dec.srm.p.toExponential(1)}). Algo pierde visitas de una versión (avisos que no llegan, una versión que falla, robots); hasta corregirlo ninguna tasa es de fiar.`;
  const need = dec.rows.filter((r) => r.view < dec.minViews);
  if (need.length) return `Aún sin ganadora: cada versión necesita al menos ${dec.minViews} primeras visitas sorteadas (faltan en ${need.map((r) => `«${r.v}», ${r.view}`).join('; ')}). Mientras tanto, cada versión sale con la misma probabilidad.`;
  return 'Aún sin ganadora: los intervalos de las versiones se cruzan. Cada versión sigue saliendo con la misma probabilidad.';
}

export function statsHtml(s) {
  if (!s) return html`<p>No se pudo leer la analítica. Solo funciona en el sitio publicado en Cloudflare Pages.</p>`;
  if (!s.available) return html`<p>La base de datos no está vinculada en este despliegue (GEO_DB): no hay datos.</p>`;
  const pct = (a, b) => (b ? `${Math.round((100 * a) / b)} %` : '—');
  const exps = s.experiments || { mapa: { totals: s.totals } };
  const block = (x) => {
    const e = exps[x];
    if (!e) return '';
    const dec = e.decision;
    const byV = Object.fromEntries((dec?.rows || []).map((r) => [r.v, r]));
    const rows = EXPERIMENTS[x].variants.map(([v, name]) => {
      const t = e.totals?.[v] || {};
      const d = byV[v];
      const use = d && d.view ? html`${pct(d.use, d.view)}<div class="muted small">${Math.round(d.lo * 100)}–${Math.round(d.hi * 100)} %</div>` : '—';
      return html`<tr><th scope="row">${x === 'mapa' || x === 'sitio' ? `Versión ${v}` : name}${dec?.winner === v ? html` <span class="chip chip-ok">Ganadora</span>` : ''}<div class="muted small">${x === 'mapa' || x === 'sitio' ? name : v}</div></th>
        <td class="num">${t.view || 0}</td><td class="num">${use}</td><td class="num">${pct(t.hover || 0, t.view)}</td><td class="num">${pct(t.select || 0, t.view)}</td><td class="num">${pct(t.detail || 0, t.view)}</td>
        <td class="num">${t.choose || 0}</td><td class="num">${t.leave || 0}</td><td class="num">${t.keep || 0}</td><td class="num">${pct(t.chosen || 0, t.view)}</td></tr>`;
    });
    const verdict = verdictText(dec);
    const [title, sub] = EXP_TITLE[x];
    return html`<h3 class="amap-h3">${title}</h3><p class="muted small">${sub}</p>
      <div class="table-wrap"><table class="grd"><thead><tr><th scope="col">${x === 'mapa' || x === 'sitio' ? 'Versión' : 'Vista'}</th><th scope="col">Visitas</th><th scope="col">${x === 'sitio' ? 'Abrieron otra pestaña' : 'Usaron el mapa'}</th><th scope="col">Pasaron el cursor</th><th scope="col">Filtraron o eligieron</th><th scope="col">Abrieron algo</th><th scope="col">La eligieron</th><th scope="col">La dejaron</th><th scope="col">Volvieron con ella elegida</th><th scope="col">Visitas con ella elegida</th></tr></thead><tbody>${rows}</tbody></table></div>
      ${verdict ? html`<p class="small"><strong>${verdict}</strong></p>` : ''}`;
  };
  return html`${Object.keys(EXPERIMENTS).map(block)}
    <p class="muted small">Últimos ${s.days} días (desde el ${s.since}). Cada visita cuenta una vez por evento. «Usaron el mapa»: la tasa que decide, con su intervalo de Wilson al 95 % y los últimos ${s.decideDays || 60} días${s.decideDays && s.decideDays !== s.days ? ' (no con el periodo elegido)' : ''}: de las primeras visitas de cada navegador con la versión que salió del sorteo parejo, cuántas filtraron, eligieron un área o abrieron algo desde el mapa (cuenta para la versión sorteada aunque en esa visita se cambie de versión). Las visitas de quien ya eligió, las que llegan con un enlace y las de quien vuelve están en las otras columnas, pero no deciden. «Volvieron con ella elegida»: visitas de otro día de personas que eligieron esa versión y la mantienen. Las versiones se asignan al azar en la primera visita (o la ganadora, si la hay); elegir otra la deja como predeterminada en ese navegador. No se guarda ningún dato personal: solo contadores por día.</p>`;
}
