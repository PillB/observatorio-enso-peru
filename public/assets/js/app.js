// Observatorio ENSO Perú — aplicación estática.
//
// Toda la información proviene de la publicación de datos en data/ que
// genera el pipeline diario (python -m enso.observatory). El navegador no
// calcula señales ni clasifica valores: solo los presenta. Si los archivos
// de una publicación no coinciden entre sí (publicationId distinto), se
// muestra un aviso y no se mezclan.

import { html, raw, esc, safeUrl, $, $$, storage, routeOwner, conSenas } from './lib/dom.js';
import * as RUTA from './lib/ruta.js';
import * as LUGAR from './lib/lugar.js';
import * as F from './lib/format.js';
import { pide, insiste, alFaltar, espera } from './lib/archivo.js';
import { DEP_NAMES } from './lib/departamentos.js';
import { timeChart, toXY, sparkline, dataTable } from './lib/charts.js';
import { SITE, DISCLAIMER, OFFICIAL_LINKS, PERU_IMPACTS, PAST_IMPACTS, GLOSSARY } from './content.js';
import { mapView } from './map.js';
import { Tour } from './tour.js';
import { assistantView } from './assistant.js';
import { ICON } from './icons.js';
import * as AM from './alertmap.js';
import { hasBackend, stats as abStats } from './ab.js';
import { memoriaView } from './historico.js';
import { zonaView, placeCard } from './zona.js';
import { franjaHoy, faltaPorLectura } from './avisos-hoy.js';
import { deQuien } from './lib/copias.js';
import { boletinView } from './boletin.js';
import { catalogueSection, paintCatalogue, fold } from './fuentes.js';
import { enlaces, esDato, nombra, nombrePagina, titulo, tituloYDatos } from './lib/enlaces.js';
import { ponerLista, enfoca } from './lib/lista-larga.js';
import { redibuja } from './lib/foco.js';
import { initSite, enterView, viewReady, markTab, version as siteVersion } from './sitio.js';
import { enPruebas } from './lib/pruebas.js';
import { holdBelow } from './lib/redibujo.js';

const DATA = 'data/';
// files: lo ya leído de cada archivo (null si no es de esta publicación); pending: lo que se está pidiendo, para que
// dos vistas que piden lo mismo a la vez compartan una sola descarga; failed: lo que se pidió y no llegó;
// wanted: qué pintado de la página pidió cada archivo por última vez.
export const S = { dash: null, files: {}, pending: {}, failed: new Set(), wanted: {}, pub: null, mismatch: [], unknown: '', newer: null, checkedAt: 0 };

// ---------------------------------------------------------------------------
// Datos
// ---------------------------------------------------------------------------
async function fetchJSON(name, bust) {
  const obj = await pide(`${DATA}${name}?v=${encodeURIComponent(bust)}`, name);
  if (!obj?.publicationId) throw new Error(`${name}: llegó sin su publicación`);
  return obj;
}

/** Un archivo de la publicación. */
async function fetchPub(name) {
  const obj = await insiste(() => fetchJSON(name, S.pub));
  return obj.publicationId === S.pub ? obj : fetchJSON(name, `${S.pub}-${Date.now()}`);
}

/**
 * Archivo de la misma publicación que dashboard.json, o null si no coincide o no se pudo leer.
 *
 * Tres resultados: el archivo (se guarda), otra publicación (se guarda null y se avisa una vez en la franja) o un
 * fallo de red (no se guarda: la próxima vista que lo pida lo intenta de nuevo, en vez de mostrar «no disponible»
 * hasta recargar la página por un corte de un segundo). El fallo se dice en la franja con un botón para reintentar:
 * cada vista escribe algo distinto cuando le falta un archivo («Sin datos observados», «no está en esta publicación»,
 * o nada), y eso se leía como que no había datos. La franja queda hasta que la vista se pinta de nuevo (``render`` la
 * borra), aunque otra lectura del archivo sí llegue: el gráfico que se quedó sin él no se vuelve a dibujar solo.
 */
export function load(name) {
  S.wanted[name] = rendering;
  if (S.files[name] !== undefined) return Promise.resolve(S.files[name]);
  if (S.pending[name]) return S.pending[name];
  const p = (async () => {
    let obj;
    try {
      obj = await fetchPub(name);
    } catch (e) {
      console.warn(e);
      // Si la persona ya pasó a una vista que no lo pide, no se le dice que a esa le falta.
      if (S.wanted[name] === rendering) { S.failed.add(name); renderBanner(); }
      return null;
    }
    if (obj.publicationId !== S.pub) {
      if (!S.mismatch.includes(name)) S.mismatch.push(name);
      renderBanner();
      obj = null;
    }
    S.files[name] = obj;
    return obj;
  })().finally(() => { delete S.pending[name]; });
  S.pending[name] = p;
  return p;
}

const series = (k) => S.dash?.series?.[k] || null;
const latest = (k) => series(k)?.latest || null;

async function fullSeries(k) {
  const all = await load('series.json');
  return all?.series?.[k] || null;
}

// ---------------------------------------------------------------------------
// Componentes
// ---------------------------------------------------------------------------
const LEVEL_TXT = { ok: 'Normal', watch: 'Amarilla', alert: 'Roja', unclassified: 'Sin clasificación', na: 'No disponible' };
const LEVEL_ICON = { ok: 'check', watch: 'triangle', alert: 'octagon', unclassified: 'dash', na: 'clock' };

// Qué quiere decir cada color de etiqueta, para quien pasa el puntero (la clave completa está en «Cómo leer esto»).
const LEVEL_TIP = { ok: 'Verde: normal, al día o sin evento', watch: 'Ámbar: atención, primer umbral o dato atrasado', alert: 'Rojo: umbral de activación, alerta o dato vencido', unclassified: 'Gris: la tabla no define este intervalo o la regla está por confirmar (la fila dice cuál); no es verde', na: 'Gris: no disponible o no aplica' };

function chip(level, text) {
  const lv = ['ok', 'watch', 'alert'].includes(level) ? level : 'na';
  return html`<span class="chip chip-${lv}" title="${LEVEL_TIP[level] || LEVEL_TIP[lv]}">${raw(ICON[LEVEL_ICON[level] || 'dash'])}<span>${text || LEVEL_TXT[level] || level}</span></span>`;
}

function toneChip(tone, text) {
  if (!text) return '';
  const t = tone === 'warm' ? 'warm' : tone === 'cool' ? 'cool' : 'na';
  const tip = t === 'warm' ? 'Rojo: condición cálida (anomalía positiva)' : t === 'cool' ? 'Azul: condición fría (anomalía negativa)' : 'Gris: neutro';
  return html`<span class="chip chip-${t}" title="${tip}">${text}</span>`;
}

function periodText(s, period) {
  if (!period) return '—';
  return s?.periodKind === 'season' ? F.fmtSeason(period) : F.fmtMonth(period);
}

/** Tarjeta de indicador. Un dato vencido no se muestra como actual. */
function metricCard(k, { title, scope, note, href, extra } = {}) {
  const s = series(k);
  if (!s) return html`<div class="card metric"><div class="metric-name">${title || k}</div><p class="metric-value na">Dato actual no disponible</p><p class="metric-desc">La fuente no está disponible en esta publicación.</p></div>`;
  const l = s.latest;
  const spark = S.dash.spark?.[k] || [];
  const cat = l.category;
  const tone = cat?.tone || (l.value > 0 ? 'warm' : l.value < 0 ? 'cool' : 'neutral');
  const value = l.stale
    ? html`<p class="metric-value na">Dato actual no disponible</p><p class="metric-desc">El último dato válido corresponde a ${periodText(s, l.period)} (${F.fmtValue(l.value, s.units)}). No se utiliza para representar la condición actual.</p>`
    : html`<div class="metric-row"><p class="metric-value ${tone}">${F.fmtValue(l.value, s.units)}</p>${raw(sparkline(spark, { tone: 'auto' }))}</div>`;
  const delta = !l.stale && l.previous ? html`<span class="delta">${l.previous.change > 0 ? '▲' : l.previous.change < 0 ? '▼' : '='} ${F.fmtValue(l.previous.change, s.units)} frente a ${periodText(s, l.previous.period)}</span>` : '';
  const tag = href ? 'a' : 'div';
  return html`<${raw(tag)} class="card metric" ${raw(href ? `href="${esc(href)}"` : '')}>
    <div class="metric-top"><div><div class="metric-name">${title || s.label}</div><div class="metric-scope">${scope || ''}</div></div>${cat?.label && !l.stale ? toneChip(cat.tone, cat.short || cat.label) : ''}</div>
    ${value}
    <div class="metric-period">${l.stale ? '' : html`Periodo: <strong>${periodText(s, l.period)}</strong> · `}${s.frequency}${l.carried ? ' · último dato válido conservado' : ''}</div>
    ${delta}
    ${note ? html`<p class="metric-desc">${note}</p>` : ''}
    ${extra || ''}
  </${raw(tag)}>`;
}

function statusCard(kind) {
  const o = S.dash.official?.[kind];
  const who = kind === 'enfen' ? 'ENFEN · El Niño Costero (Perú)' : 'NOAA · ENSO de escala cuenca';
  if (!o || !o.status) {
    return html`<article class="status-card" aria-labelledby="st-${kind}"><div class="who">${who}</div>
      <p class="status" id="st-${kind}">Dato actual no disponible</p>
      <p class="status-sub">No se pudo leer el último comunicado en esta publicación. Consulte la fuente oficial.</p>
      <div class="meta"><a href="${safeUrl(o?.url || (kind === 'enfen' ? 'https://enfen.imarpe.gob.pe/comunicados/' : 'https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso_advisory/ensodisc.shtml'))}" rel="noopener" target="_blank">Ir a la fuente oficial</a></div></article>`;
  }
  const status = kind === 'enfen' ? o.status : o.statusEs;
  const stale = o.stale;
  const lvl = stale ? 'na' : o.level;
  const sub = kind === 'enfen'
    ? html`Comunicado oficial N° ${o.number}${o.issued ? html` · ${F.fmtDate(o.issued)}` : ''}`
    : html`${o.status}${o.issued ? html` · ${F.fmtDate(o.issued)}` : ''}`;
  return html`<article class="status-card lvl-${lvl}" aria-labelledby="st-${kind}">
    <div class="who">${who}</div>
    ${stale
      ? html`<p class="status" id="st-${kind}">Dato actual no disponible</p><p class="status-sub">El último estado leído fue «${status}» (${sub}). ${o.newerListed ? `Existe un comunicado más reciente (N° ${o.newerListed}) que aún no se pudo leer.` : 'Ya debió publicarse un comunicado más reciente.'}</p>`
      : html`<p class="status" id="st-${kind}">${raw(ICON[LEVEL_ICON[lvl]] || '')} ${status}</p><p class="status-sub">${sub}</p>`}
    <div class="meta">
      ${o.nextIssue ? html`<span>Próximo: <strong>${F.fmtDate(o.nextIssue)}</strong>${o.nextIssueEstimated ? ' (estimado)' : ''}</span>` : ''}
      ${channelTag(o.channel)}
      ${o.carried ? html`<span class="tag">último dato válido</span>` : ''}
      <a href="${safeUrl(o.documentUrl || o.url)}" rel="noopener" target="_blank">Documento oficial</a>
      ${o.repositoryUrl ? html`<a href="${safeUrl(o.repositoryUrl)}" rel="noopener" target="_blank" title="El portal del ENFEN no responde fuera del Perú; el IMARPE deposita el mismo documento en su repositorio">Repositorio del IMARPE</a>` : ''}
      ${archiveHref(o.archive) ? html`<a href="${archiveHref(o.archive)}" rel="noopener" target="_blank" title="Copia que bajó el observatorio${o.retrievedAt ? ` el ${F.fmtDateTime(o.retrievedAt)}` : ''}">Copia archivada</a>` : ''}
    </div>
  </article>`;
}

function phaseNow() {
  const e = S.dash.official?.enfen;
  if (e && !e.stale) {
    if (/nino/.test(e.statusCode || '')) return 'warm';
    if (/nina/.test(e.statusCode || '')) return 'cool';
  }
  const ic = latest('icen');
  if (ic && !ic.stale && ic.category) return ic.category.tone === 'warm' ? 'warm' : ic.category.tone === 'cool' ? 'cool' : 'neutral';
  return null;
}

// Filas GRD cuyo dato se calcula con más de una fuente (la serie publica solo la primera).
const GRD_INPUTS = { soi_troup: ['cpc-tahiti', 'cpc-darwin'] };

function grdPanel() {
  const g = S.dash.grd;
  if (!g) return '';
  // Como en las demás tarjetas: cada fila enlaza a su fuente en vivo y a la copia que bajó el observatorio; una fila
  // calculada con varios archivos (GRD_INPUTS), a cada uno.
  const rows = g.signals.map((x) => {
    const ids = GRD_INPUTS[x.id] || [x.source];
    const links = ids.map((id) => [id, S.dash.sources?.[id]]).filter(([, m]) => m)
      .map(([, m]) => sourceLinks(m.live, m.archive, { when: m.retrievedAt, prefix: ids.length > 1 ? m.product : undefined }));
    return html`<tr>
      <th scope="row"><div>${x.name}</div><div class="muted small">${x.region}</div></th>
      <td>${chip(x.level, x.label)}</td>
      <td class="num" data-label="Valor">${x.value === null || x.value === undefined || x.stale ? 'N/D' : x.direction ? html`${x.direction}<div class="muted small">${F.fmtValue(x.value, x.units)}</div>` : F.fmtValue(x.value, x.units)}</td>
      <td data-label="Periodo">${x.period ? F.fmtMonth(x.period) : '—'}<div class="muted small">${sourceName(x.source)}</div>${links}</td>
      <td class="small">${x.basis}${x.reason ? html`<div class="muted">${x.reason}</div>` : ''}</td>
    </tr>`;
  });
  return html`<section class="card" data-tour-id="grd" aria-labelledby="grd-h">
    <div class="section-head"><h2 id="grd-h">Señal operativa del equipo GRD</h2><span class="tag" title="Política ${g.policy_id}">${g.approval_status === 'DRAFT' ? 'Tabla del equipo GRD, aún en borrador' : 'Tabla del equipo GRD'}</span></div>
    <p class="notice notice-info">${raw(ICON.info)}<span>${g.disclaimer}</span></p>
    <div class="table-wrap"><table class="grd"><thead><tr><th scope="col">Indicador</th><th scope="col">Señal</th><th scope="col">Valor</th><th scope="col">Periodo y fuente</th><th scope="col">Umbrales de la tabla GRD</th></tr></thead><tbody>${rows}</tbody></table></div>
  </section>`;
}

// ---------------------------------------------------------------------------
// Vigencia de los datos de cada vista (dashboard.freshness, calculada por el pipeline)
// ---------------------------------------------------------------------------
const FRESH = {
  'al-dia': ['ok', 'Al día'], atrasado: ['watch', 'Atrasado'], vencido: ['alert', 'Vencido'], 'sin-dato': ['na', 'Sin dato'],
};

function freshObserved(it) {
  if (!it.observed) return '—';
  if (it.observedKind === 'season') return F.fmtSeason(it.observed);
  if (it.observedKind === 'month') return F.fmtMonth(it.observed);
  if (it.observedKind === 'week') return `semana del ${F.fmtDate(it.observed)}`;
  if (it.observedKind === 'datetime') return F.fmtDateTime(it.observed).replace(' (hora de Lima)', '');
  return F.fmtDate(it.observed.slice(0, 10));
}

function freshWhy(it) {
  if (it.state === 'sin-dato') return it.note || 'La fuente no dio este dato en esta publicación.';
  if (it.kind === 'alertas' || it.kind === 'noticias') return `${it.sourcesOk} de ${it.sourcesTotal} fuentes respondieron en esta actualización.`;
  const parts = [];
  if (it.state === 'vencido') parts.push('Supera la antigüedad máxima de su fuente: no se usa como dato actual.');
  else if (it.state === 'atrasado') parts.push(it.carried ? 'Se conserva el último dato válido: la fuente no respondió.' : it.channel && it.channel.startsWith('archive') ? 'Se leyó de una copia del Internet Archive.' : 'La institución ya debió publicar uno más reciente.');
  if (it.expectedNext) parts.push(`Siguiente esperado: ${F.fmtDate(it.expectedNext)}${it.expectedNextEstimated ? ' (estimado)' : ''}.`);
  if (it.note) parts.push(it.note); // p. ej. una tabla del informe que no pasó la validación
  return parts.join(' ');
}

/** Qué tan recientes son los datos de esta vista: un resumen y, al abrirlo, cada dato con su fecha y estado. */
/** La línea del panel de vigencia: cuántos datos no están al día o faltan, y desde cuándo vale lo que dice. */
function freshSummary(counted, asOf) {
  const late = counted.filter((r) => r.state === 'atrasado' || r.state === 'vencido');
  const missing = counted.filter((r) => r.state === 'sin-dato');
  const parts = [];
  const one = counted.length === 1;
  if (late.length) parts.push(one ? `El dato de esta vista no está al día: ${late[0].label}.` : `${late.length} de ${counted.length} datos de esta vista no están al día: ${late.map((r) => r.label).join(', ')}.`);
  if (missing.length) parts.push(`Sin dato en esta publicación: ${missing.map((r) => r.label).join(', ')}.`);
  if (!parts.length) parts.push(one ? 'El dato de esta vista es el más reciente que publicó su fuente.' : `Los ${counted.length} datos de esta vista son los más recientes que publicaron sus fuentes.`);
  else if (!late.length) parts.unshift(`${counted.length - missing.length} de ${counted.length} datos están al día.`);
  if (asOf) parts.unshift(`Según la publicación del ${F.fmtDateTime(S.dash.generatedAt)}, que no se actualizó desde entonces:`);
  return parts.join(' ');
}

function freshnessPanel(view) {
  const f = S.dash.freshness;
  const v = f?.views?.[view];
  if (!v || !v.items.length) return '';
  const rows = v.items.map((id) => f.items[id]).filter(Boolean);
  const counted = rows.filter((r) => !r.optional);
  // Sin datos que cuenten (todos «no aplica») el panel diría «Al día» de «los 0 datos»: no se muestra.
  if (!counted.length) return '';
  // El estado se calculó al publicar. Si la publicación ya tiene más de 36 horas (la franja de arriba lo dice), «Al
  // día» ya no se puede afirmar: las fuentes pudieron publicar algo nuevo desde entonces. Antes, la franja decía
  // «8 días sin actualizarse» y este panel, «Al día».
  const asOf = pubAgeHours() > 36;
  const [lv, txt] = asOf && v.worst === 'al-dia' ? ['watch', 'Sin revisar'] : FRESH[v.worst] || FRESH['sin-dato'];
  const head = freshSummary(counted, asOf);
  return html`<details class="card fresh-panel" data-tour-id="freshness" data-state="${v.worst}" data-as-of="${asOf ? 'publicacion' : 'actual'}">
    <summary><span class="fresh-sum">${chip(lv, txt)} <span>¿Qué tan recientes son estos datos?</span></span><span class="muted small">${head}</span></summary>
    <div class="table-wrap"><table class="grd fresh-table"><thead><tr><th scope="col">Dato</th><th scope="col">Estado</th><th scope="col">Fecha del dato</th><th scope="col">Bajado por el observatorio</th><th scope="col">Detalle</th></tr></thead><tbody>
    ${rows.map((r) => html`<tr data-fresh="${r.id}"><th scope="row">${r.label}${r.document ? html`<div class="muted small">${r.document}</div>` : ''}</th>
      <td data-label="Estado">${r.optional ? chip('na', 'No aplica') : chip(FRESH[r.state]?.[0] || 'na', FRESH[r.state]?.[1] || r.state)}</td>
      <td data-label="Fecha del dato">${freshObserved(r)}</td>
      <td data-label="Bajado">${r.retrievedAt ? F.fmtDateTime(r.retrievedAt).replace(' (hora de Lima)', '') : '—'}${CHANNEL_SHORT[r.channel] ? html`<div class="muted small">vía ${CHANNEL_SHORT[r.channel]}</div>` : ''}</td>
      <td class="small">${freshWhy(r)}</td></tr>`)}</tbody></table></div>
    <p class="muted small">«Fecha del dato» es el periodo que mide o el día en que la institución lo emitió. El estado compara esa fecha con el calendario de publicación de cada institución. <a href="#/metodologia">Cómo se calcula</a></p>
  </details>`;
}

// ---------------------------------------------------------------------------
// Informe técnico y perspectiva del ENFEN (leídos del PDF, con su procedencia)
// ---------------------------------------------------------------------------
const MAG_ES = { debil: 'débil', moderada: 'moderada', fuerte: 'fuerte', muy_fuerte: 'muy fuerte', extraordinaria: 'extraordinaria' };
const REGION_ES = { nino12: 'Niño 1+2 (costa del Perú)', nino34: 'Niño 3.4 (Pacífico central)' };
const CAT_ES = { fria_fuerte: 'Fría fuerte', fria_moderada: 'Fría moderada', fria_debil: 'Fría débil', neutro: 'Neutro', calida_debil: 'Cálida débil', calida_moderada: 'Cálida moderada', calida_fuerte: 'Cálida fuerte', calida_muy_fuerte: 'Cálida muy fuerte', calida_extraordinaria: 'Cálida extraordinaria' };

function provenance(url, page, quote, when, arch, repo, channel) {
  const at = page ? `#page=${page}` : '';
  const a = archiveHref(arch);
  return html`<p class="src-links small">${url ? html`<a href="${safeUrl(url) + at}" rel="noopener" target="_blank">Documento oficial${page ? `, página ${page}` : ''}</a>` : ''}${repo ? html` · <a href="${safeUrl(repo)}" rel="noopener" target="_blank">Repositorio del IMARPE</a>` : ''}${a ? html` · <a href="${a + at}" rel="noopener" target="_blank" title="Copia del PDF que bajó el observatorio">Copia archivada</a>` : ''}${CHANNEL_SHORT[channel] ? html` · vía ${CHANNEL_SHORT[channel]}` : ''}${when ? html` · ${when}` : ''}${quote ? html`<span class="quote"> · Texto: «${quote}»</span>` : ''}</p>`;
}

/** Un dato del informe que el panel de vigencia da por vencido no se muestra como actual. */
function informeExpired(id) {
  const e = S.dash.official?.enfen;
  return Boolean(e?.stale) || S.dash.freshness?.items?.[id]?.state === 'vencido';
}

function outlookCard() {
  const e = S.dash.official?.enfen;
  if (!e?.outlook?.length || e.stale) return '';
  return html`<section class="card" aria-labelledby="ol-h" data-tour-id="enfen-outlook"><h2 id="ol-h">Perspectiva del ENFEN</h2>
    <ul class="outlook">${e.outlook.map((o) => html`<li><strong>${REGION_ES[o.region] || o.region}:</strong> ${o.phase === 'fria' ? 'La Niña' : 'El Niño'} de magnitud <strong>${MAG_ES[o.magnitude] || o.magnitude}</strong>${o.until ? html` hasta ${F.fmtMonth(o.until)}` : ''}${o.then ? html`, luego ${MAG_ES[o.then] || o.then}` : ''}.
      <blockquote class="small">${o.quote}</blockquote></li>`)}</ul>
    <p class="muted small">Leído del comunicado oficial N° ${e.number} (${F.fmtDate(e.issued)}). La cita es el texto exacto del documento.</p></section>`;
}

function probabilityCard() {
  const inf = S.dash.official?.enfen?.informe;
  const tables = inf?.probabilities || [];
  if (!tables.length) return '';
  const withheld = ['nino12', 'nino34'].filter((r) => !tables.some((t) => t.region === r));
  if (informeExpired('enfen-probabilities')) {
    return html`<section class="card" aria-labelledby="pr-h" data-tour-id="enfen-probabilities"><h2 id="pr-h">Probabilidades del ENFEN por mes (%)</h2>
      <p>Dato actual no disponible: el último informe leído (N° ${inf.number}${inf.dataTo ? `, datos al ${F.fmtDate(inf.dataTo)}` : ''}) corresponde a un comunicado que ya venció.</p></section>`;
  }
  const card = (t) => {
    const cats = Object.keys(CAT_ES).filter((c) => t.categories[c]);
    return html`<div class="prob"><h3>${REGION_ES[t.region] || t.region}</h3><div class="table-wrap"><table class="data prob-table"><caption class="visually-hidden">Probabilidad (%) de cada categoría por mes, ${REGION_ES[t.region]}</caption>
      <thead><tr><th scope="col">Categoría</th>${t.months.map((m) => html`<th scope="col">${F.fmtMonth(m, { short: true })}</th>`)}${t.summer ? html`<th scope="col">Verano</th>` : ''}</tr></thead>
      <tbody>${cats.map((c) => html`<tr><th scope="row">${CAT_ES[c]}</th>${t.categories[c].map((v) => html`<td class="${v >= 50 ? 'hi' : v >= 20 ? 'mid' : ''}">${v}</td>`)}${t.summer ? html`<td>${t.summer[c] ?? '—'}</td>` : ''}</tr>`)}</tbody></table></div>
      ${provenance(inf.url, t.evidence?.page, t.evidence?.quote, '', inf.archive, inf.repositoryUrl, inf.channel)}${t.review ? html`<p class="muted small">El ENFEN marcó esta tabla con «revisar los valores».</p>` : ''}</div>`;
  };
  return html`<section class="card" aria-labelledby="pr-h" data-tour-id="enfen-probabilities"><div class="section-head"><h2 id="pr-h">Probabilidades del ENFEN por mes (%)</h2>${inf.carried ? html`<span class="tag tag-prelim">último informe leído</span>` : ''}</div>
    <p class="muted">Probabilidad que el ENFEN estima para cada categoría del ICEN (costa) y del RONI (Pacífico central). Informe técnico N° ${inf.number}${inf.dataTo ? `, con datos al ${F.fmtDate(inf.dataTo)}` : ''}.</p>
    ${tables.map(card)}${withheld.length ? html`<p class="muted small">No se muestra la tabla de ${withheld.map((r) => REGION_ES[r] || r).join(' ni la de ')}: no pasó la validación de esta publicación.</p>` : ''}</section>`;
}

// ICEN oficial de un mes que el informe técnico ya publicó y el archivo del IGP todavía no (Builder._icen_from_informe).
function icenFromInforme() {
  const o = latest('icen')?.informeOfficial;
  if (!o) return '';
  return html`<p class="metric-desc">ICEN oficial de ${F.fmtMonth(o.period)}: <strong>${F.fmtValue(o.value, 'degC')}</strong>${o.category?.short ? ` (${o.category.short})` : ''}, según el informe técnico N° ${o.informe} del ENFEN; el archivo del IGP todavía no lo trae.</p>`;
}

function icenInformeRow(ic) {
  const o = ic?.informeOfficial;
  if (!o) return '';
  const cat = o.category?.short ? ` (${o.category.short.toLowerCase()})` : '';
  return html`<dt>ICEN oficial de ${F.fmtMonth(o.period)}</dt><dd>${F.fmtValue(o.value, 'degC')}${cat}, del informe técnico N° ${o.informe}; el archivo del IGP aún no lo trae</dd>`;
}

function icenInformeProvenance(ic) {
  const o = ic?.informeOfficial;
  return o ? provenance(o.url, o.page, o.quote, `Informe técnico N° ${o.informe}`, S.dash.official?.enfen?.informe?.archive) : '';
}

function icenProvisional() {
  const p = latest('icen')?.provisional;
  if (!p || informeExpired('icen-provisional')) return icenFromInforme();
  return html`${icenFromInforme()}<p class="metric-desc">ICEN temporal de ${F.fmtMonth(p.period)}: <strong>${F.fmtValue(p.value, 'degC')}</strong>${p.category?.short ? ` (${p.category.short})` : ''}, estimado por el ENFEN en su informe técnico N° ${p.informe}. El valor oficial llega el mes siguiente.</p>`;
}

function sourceName(id) {
  const m = { 'cpc-sstoi': 'NOAA OISST mensual', 'psl-ersst6-nino12': 'NOAA ERSSTv6', 'psl-ersst6-nino34': 'NOAA ERSSTv6', 'cpc-epac850': 'NOAA/CPC 850 hPa', 'cpc-cpac850': 'NOAA/CPC 850 hPa', 'cpc-tahiti': 'Calculado con NOAA/CPC', 'igp-icen': 'ENFEN / IGP', 'cpc-roni': 'NOAA/CPC', 'cpc-wksst': 'NOAA OISST semanal', 'cpc-godas-d20': 'NOAA GODAS (D20 calculado)' };
  return m[id] || id || '';
}

function freshestStrip() {
  const w = S.dash.weekly;
  if (!w) return '';
  const names = { nino12: 'Niño 1+2 (costa)', nino3: 'Niño 3', nino34: 'Niño 3.4 (centro)', nino4: 'Niño 4' };
  const items = Object.entries(names).filter(([k]) => w[k]).map(([k, n]) => {
    const l = w[k].latest;
    const stale = l.ageDays > 16;
    // El tono lo calcula el pipeline (Builder.weekly): Niño 1+2 con el rango neutro del ENFEN, la cuenca con ±0,5.
    const tone = ['warm', 'cool', 'neutral'].includes(l.tone) ? l.tone : 'neutral';
    return html`<div class="fresh-item"><div class="fresh-name">${n}</div>
      ${stale ? html`<div class="metric-value na">N/D</div>` : html`<div class="fresh-val ${tone}">${F.fmtValue(l.anom, 'degC')}</div>`}
      ${raw(sparkline(w[k].recent, { width: 96, height: 26 }))}</div>`;
  });
  const d = w.nino12?.latest?.date;
  return html`<section class="card fresh" data-tour-id="freshest" aria-labelledby="fresh-h">
    <div class="section-head"><h2 id="fresh-h">Lo más reciente: temperatura del mar semanal</h2>
    <span class="muted small">Semana centrada en el ${F.fmtDate(d)} · NOAA OISST v2.1 · ${F.weekAge(F.daysBetween(d))}</span></div>
    <div class="fresh-grid">${items}</div>
    <p class="muted small">Anomalía frente a 1991–2020. Es una observación semanal: no equivale al ICEN ni a una declaración oficial.</p>
  </section>`;
}

function rangeSeg(id, ranges, current) {
  return html`<div class="seg" role="group" aria-label="Periodo del gráfico">${ranges.map(([k, l]) => html`<button type="button" data-range="${k}" data-for="${id}" aria-pressed="${String(k === current)}">${l}</button>`)}</div>`;
}

const RANGES = [['2', '2 años'], ['5', '5 años'], ['15', '15 años'], ['all', 'Todo']];

/** Gráfico de una o varias series con selector de periodo. */
async function chartPoints(s) {
  if (!s.weekly) return (await fullSeries(s.key))?.points || [];
  const wk = await load('weekly.json');
  return wk?.regions?.[s.weekly]?.points?.map((p) => ({ period: p.date, value: p.value })) || [];
}

async function mountChart(el, spec, { range = '5', weeklyKeys } = {}) {
  if (!el) return;
  const loaded = [];
  for (const s of spec.series) {
    // La persona pasó a otra pestaña mientras llegaba la serie anterior: no se piden más datos para un gráfico que ya
    // no está, ni se le dice a la vista nueva que le faltan.
    if (!el.isConnected) return;
    loaded.push({ ...s, all: toXY(await chartPoints(s), 'period') });
  }
  const box = el.querySelector('.chart-box') || el;
  chartSources(el, spec.series);
  const draw = (r) => {
    const cut = r === 'all' ? -Infinity : Date.now() - Number(r) * 365.25 * 864e5;
    timeChart(box, { ...spec, series: loaded.map((s) => ({ ...s, points: s.all.filter((p) => p.t >= cut) })) });
  };
  draw(range);
  el.querySelectorAll('[data-range]').forEach((b) => b.addEventListener('click', () => {
    el.querySelectorAll('[data-range]').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
    draw(b.dataset.range);
  }));
  const tbl = el.querySelector('.chart-table');
  if (tbl) {
    const det = tbl.closest('details');
    det?.addEventListener('toggle', () => {
      if (det.open && !tbl.dataset.done) {
        tbl.innerHTML = dataTable(loaded.map((s) => ({ label: s.label, points: s.all })), spec.units, { n: 36, periodLabel: spec.periodLabel });
        tbl.dataset.done = '1';
      }
    });
  }
}

function chartCard(id, { title, desc, foot, tour, range = '5' }) {
  return html`<section class="card" id="${id}" ${raw(tour ? `data-tour-id="${esc(tour)}"` : '')} aria-labelledby="${id}-h">
    <div class="section-head"><h2 id="${id}-h">${title}</h2>${rangeSeg(id, RANGES, range)}</div>
    ${desc ? html`<p class="muted">${desc}</p>` : ''}
    <div class="chart-box"><div class="skeleton"></div></div>
    <details class="more"><summary>Ver los valores en una tabla</summary><div class="chart-table"></div></details>
    ${foot ? html`<div class="card-foot">${foot}</div>` : ''}
  </section>`;
}

const seasonLabel = (s) => F.fmtSeason(s);
const monthLabel = (s) => (/^\d{4}-\d{2}-\d{2}/.test(s) ? F.fmtDateShort(s) : F.fmtMonth(s));

function sourceFoot(keys) {
  const out = keys.map((k) => series(k)).filter(Boolean).map((s) => `${s.label}: ${s.description.split('.')[0]}. Base ${s.climatology || '—'}.`);
  return out.join(' ');
}

// Cada dato y cada noticia enlaza a su origen en vivo y a la copia que bajó
// el observatorio, servida por este mismo sitio (data/archive/…).
const ARCHIVE_RE = /^archive\/[\w.\/-]+(?:#[\w-]+)?$/;
const archiveHref = (p) => (p && ARCHIVE_RE.test(p) ? DATA + p : '');

// ``datos``: lo que se leyó, si es un archivo de datos y no una página (lib/enlaces.js); se nombra como tal.
function sourceLinks(live, arch, { liveLabel = 'Fuente en vivo', archLabel = 'Copia archivada', when, prefix, snapshot, datos } = {}) {
  const parts = [
    [live && safeUrl(live), liveLabel],
    [archiveHref(arch), archLabel, when ? `Copia bajada el ${F.fmtDateTime(when)}` : 'Copia que bajó el observatorio'],
    [archiveHref(snapshot), 'Respuesta original bajada', 'La respuesta de la fuente tal como la bajó el observatorio hoy'],
    [datos && safeUrl(datos), 'Lo que leyó el observatorio (archivo de datos)', 'Un archivo de datos, no una página'],
  ].filter(([href]) => href).map(([href, texto, nota]) => html`<a href="${href}" rel="noopener" target="_blank"${nota ? html` title="${nota}"` : ''}>${nombra(href, texto)}</a>`);
  if (!parts.length) return '';
  return html`<p class="src-links">${prefix ? html`<span>${prefix}:</span> ` : ''}${parts.map((x, i) => html`${i ? ' · ' : ''}${x}`)}</p>`;
}

function chartSources(el, specSeries) {
  const ids = [...new Set(specSeries.map((s) => (s.weekly ? 'cpc-wksst' : series(s.key)?.source)).filter(Boolean))];
  const rows = ids.map((id) => [id, S.dash.sources?.[id]]).filter(([, m]) => m && (m.live || m.archive));
  if (!rows.length || el.querySelector('.src-links')) return;
  el.insertAdjacentHTML('beforeend', String(html`<div class="card-foot card-src">${rows.map(([, m]) => sourceLinks(m.live, m.archive, { when: m.retrievedAt, prefix: `${m.institution} · ${m.product}` }))}</div>`));
}

// ---------------------------------------------------------------------------
// Vistas
// ---------------------------------------------------------------------------
// Diagramas de arquitectura (python -m tools.architecture los dibuja desde docs/arquitectura.json).
const ARCH = [['simple', 'Simplificado'], ['full', 'Completo']];
const ARCH_FILE = { simple: 'arquitectura-simple.svg', full: 'arquitectura.svg' };

const VIEWS = {};

VIEWS[''] = {
  title: 'Resumen',
  render() {
    const ph = phaseNow();
    const impacts = PERU_IMPACTS[ph || 'neutral'];
    return html`
      <!-- Primero la respuesta (los estados oficiales, cada uno con su fecha y «Dato actual no disponible» si venció);
           después el panel de vigencia: en un teléfono de 390 px, con el panel antes, el estado empezaba a 570 px. -->
      <div class="page-head"><div class="eyebrow">Resumen</div><h1>¿Cómo está El Niño hoy?</h1>
        <p>Estados oficiales y mediciones recientes.</p></div>
      <div id="hoy-slot">${franjaHoy(undefined)}</div>
      <div class="hero" data-tour-id="official-status">${statusCard('enfen')}${statusCard('noaa')}</div>
      <div id="mine-slot">${placeCard(undefined)}</div>
      ${freshnessPanel('')}
      ${freshestStrip()}
      <section aria-labelledby="ind-h" data-tour-id="indicators">
        <div class="section-head"><h2 id="ind-h">Indicadores clave</h2><a href="#/oceano">Ver todos</a></div>
        <div class="grid g4">
          ${metricCard('icen', { title: 'ICEN oficial', scope: 'Costa norte del Perú · ENFEN', href: '#/costero', extra: icenProvisional() })}
          ${metricCard('nino12_oisst', { title: 'Niño 1+2 mensual', scope: 'Costa de Ecuador y Perú · NOAA OISST', href: '#/costero' })}
          ${metricCard('roni', { title: 'RONI', scope: 'Pacífico central · índice oficial de NOAA', href: '#/pacifico', note: 'NOAA puede revisar los dos últimos trimestres.' })}
          ${metricCard('nino34_oisst', { title: 'Niño 3.4 mensual', scope: 'Pacífico central · NOAA OISST', href: '#/pacifico' })}
          ${metricCard('cpac850_anom', { title: 'Vientos alisios', scope: 'Pacífico central, 850 hPa · anomalía', href: '#/oceano', note: 'Negativo: alisios debilitados o viento del oeste.' })}
          ${metricCard('heat_180w100w', { title: 'Calor bajo la superficie', scope: '0–300 m, 180°–100°O · NOAA GODAS', href: '#/oceano' })}
          ${metricCard('soi_troup', { title: 'SOI', scope: 'Tahití − Darwin · escala Troup', href: '#/oceano', note: 'Negativo sostenido: favorece El Niño.' })}
          ${metricCard('epac850_anom', { title: 'Alisios del Pacífico oriental', scope: '135°O–120°O, lejos de la costa, 850 hPa · anomalía', href: '#/oceano', note: 'Negativo: alisios debilitados o viento del oeste.' })}
        </div>
      </section>
      <section class="card explainer" aria-labelledby="peru-h">
        <h2 id="peru-h">¿Qué significa para el Perú?</h2>
        ${ph ? '' : html`<p class="muted">No hay un estado actual verificado; se muestran efectos generales.</p>`}
        <ul>${impacts.map((t) => html`<li>${t}</li>`)}</ul>
        <p class="muted small">${PERU_IMPACTS.source} Los efectos varían en cada evento; no son un pronóstico.</p>
      </section>
      ${grdPanel()}
      <section class="card" aria-labelledby="links-h"><h2 id="links-h">Fuentes oficiales para tomar decisiones</h2>
        <ul class="link-list">${OFFICIAL_LINKS.map((l) => html`<li><a href="${safeUrl(l.url)}" rel="noopener" target="_blank">${l.name}</a><span class="muted"> — ${l.note}</span></li>`)}</ul>
      </section>`;
  },
  after() {
    // Los avisos de hoy: la franja de rojos y, si hay un lugar guardado, su tarjeta. No se espera: la vista queda
    // lista (y el tutorial sigue) aunque el feed tarde; las dos dicen «Leyendo…» hasta entonces.
    load('feed.json').then(pintaHoy);
  },
};

/** Cambia un hueco solo si dice otra cosa (un lector de pantalla vuelve a leer lo que se reemplaza; abrir el detalle no
 * es otra cosa) y, si el foco estaba dentro, lo devuelve al mismo enlace o, si ya no está, al título del detalle. */
const pintado = new WeakMap();
function repinta(slot, texto) {
  const dice = texto.replace('<details class="more" open>', '<details class="more">');
  if (pintado.get(slot) === dice) return;
  const foco = slot.contains(document.activeElement) ? document.activeElement : null;
  const href = foco?.getAttribute('href');
  slot.innerHTML = texto;
  pintado.set(slot, dice);
  if (foco) ([...slot.querySelectorAll('a[href]')].find((a) => a.getAttribute('href') === href) || $('summary', slot) || $('a', slot))?.focus({ preventScroll: true });
}

/** La franja de rojos y la tarjeta «Su lugar», con la hora de ahora. Se llama al llegar el feed y cada minuto que la
 * página está a la vista: un aviso empieza a medianoche y la portada abierta desde las 22:34 seguía diciendo a las 6:34
 * que no había ninguno. */
function pintaHoy(feed) {
  const hoy = $('#hoy-slot');
  if (!hoy) return;
  const abierta = $('details', hoy)?.open ?? matchMedia('(min-width: 641px)').matches;
  repinta(hoy, String(franjaHoy(feed, Date.now(), abierta)));
  const slot = $('#mine-slot');
  if ($('[data-place]', slot)) repinta(slot, String(placeCard(feed)));
}

const REPINTA_MS = 60 * 1000;
function repasaHoy() {
  const feed = S.files['feed.json'];
  if (!document.hidden && feed) pintaHoy(feed);
}

VIEWS.costero = {
  title: 'El Niño Costero',
  render() {
    const e = S.dash.official?.enfen;
    const ev = (S.dash.events || []).filter((x) => x.ongoing)[0];
    const ic = latest('icen');
    const scale = [
      ['Fría fuerte', '< −1,3', 'cool'], ['Fría moderada', '−1,3 a < −1,1', 'cool'], ['Fría débil', '−1,1 a < −0,7', 'cool'],
      ['Neutra', '−0,7 a +0,5', 'neutral'], ['Cálida débil', '> +0,5 a +1,3', 'warm'], ['Cálida moderada', '> +1,3 a +2,1', 'warm'],
      ['Cálida fuerte', '> +2,1 a +3,5', 'warm'], ['Cálida extraordinaria', '> +3,5', 'warm'],
    ];
    const cur = ic && !ic.stale ? ic.category?.short : null;
    return html`
      <div class="page-head"><div class="eyebrow">Perú y Ecuador</div><h1>El Niño Costero</h1>
        <p>Calentamiento del mar frente a la costa norte del Perú (región Niño 1+2). Es el fenómeno que más afecta directamente al país, y puede ocurrir aunque el Pacífico central esté neutral.</p></div>
      ${freshnessPanel('costero')}
      <div class="grid g2">
        <div data-tour-id="coastal-status">${statusCard('enfen')}
          ${e?.summary ? html`<div class="card"><h2 class="h3">Resumen del comunicado</h2><p>${e.summary}</p><p class="muted small">Texto del comunicado oficial N° ${e.number} de ENFEN.</p></div>` : ''}
        </div>
        <div class="card">
          <h3>Evento en curso</h3>
          ${ev ? html`<p><strong>${ev.name}</strong> desde ${F.fmtMonth(ev.start)} (${ev.months} meses según el ICEN oficial). Máximo hasta ahora: ${F.fmtValue(ev.peak, 'degC')} en ${F.fmtMonth(ev.peakPeriod)}, magnitud <strong>${ev.magnitude}</strong>.</p>
              <p class="muted small">Identificado por el observatorio aplicando la definición operacional de ENFEN (Nota Técnica 01-2024) al ICEN oficial. La declaración oficial corresponde a ENFEN.</p>`
            : html`<p>El ICEN oficial no muestra un evento en curso (tres meses consecutivos en condición cálida o fría).</p>`}
          <dl class="kv">
            <dt>ICEN oficial</dt><dd>${ic ? (ic.stale ? 'Dato actual no disponible' : html`${F.fmtValue(ic.value, 'degC')} (${F.fmtMonth(ic.period)})`) : 'N/D'}</dd>
            <dt>Clasificación</dt><dd>${cur || '—'}</dd>
            ${icenInformeRow(ic)}
            ${ic?.provisional && !informeExpired('icen-provisional') ? html`<dt>ICEN temporal</dt><dd>${F.fmtValue(ic.provisional.value, 'degC')} (${F.fmtMonth(ic.provisional.period)}${ic.provisional.category?.short ? `, ${ic.provisional.category.short.toLowerCase()}` : ''})</dd>` : ''}
          </dl>
          ${icenInformeProvenance(ic)}
          ${ic?.provisional && !informeExpired('icen-provisional') ? html`<p class="muted small">El ICEN temporal lo estima el ENFEN antes de que exista el oficial; el oficial lo reemplaza el mes siguiente.</p>${provenance(ic.provisional.url, ic.provisional.page, ic.provisional.quote, ic.provisional.informe ? `Informe técnico N° ${ic.provisional.informe}` : '', S.dash.official?.enfen?.informe?.archive)}` : ''}
        </div>
      </div>
      ${outlookCard()}
      ${probabilityCard()}
      ${chartCard('ch-icen', { title: 'ICEN oficial', tour: 'coastal-icen', range: '15', desc: 'Media móvil de tres meses centrada de la anomalía de Niño 1+2. Las bandas marcan las categorías de ENFEN.', foot: 'Fuente: ENFEN (archivo del IGP). Base móvil de 30 años centrados, renovada cada 5 años (la vigente, 1991–2020). El valor de un mes necesita el mes siguiente, por eso el ICEN va unos dos meses detrás.' })}
      <div class="grid g2">
        <section class="card" data-tour-id="coastal-scale" aria-labelledby="scale-h"><h2 id="scale-h">Categorías del ICEN</h2>
          <div class="scale" role="list">${scale.map(([n, r, t]) => html`<div role="listitem" class="scale-row ${n === cur ? 'current' : ''}"><span class="scale-dot dot-${t}"></span><span>${n}${n === cur ? html` <strong>· actual</strong>` : ''}</span><span class="mono">${r} °C</span></div>`)}</div>
          <p class="muted small">Nota Técnica ENFEN 01-2024 (vigente desde diciembre de 2024). Un evento requiere al menos tres meses consecutivos en condición cálida o fría; su magnitud es la máxima alcanzada.</p>
        </section>
        ${chartCard('ch-n12w', { title: 'Niño 1+2 semanal', tour: 'coastal-recent', range: '2', desc: 'Anomalía semanal (OISST v2.1). Llega cada lunes y anticipa la tendencia del ICEN, sin reemplazarlo.' })}
      </div>`;
  },
  async after() {
    const refs = [{ v: 0.5, label: '+0,5', tone: 'warm' }, { v: 1.3, label: '+1,3', tone: 'warm' }, { v: 2.1, label: '+2,1', tone: 'warm' }, { v: 3.5, label: '+3,5', tone: 'warm' }, { v: -0.7, label: '−0,7', tone: 'cool' }];
    await mountChart($('#ch-icen'), { title: 'ICEN', units: 'degC', refLines: refs, series: [{ key: 'icen', label: 'ICEN oficial' }], fill: true }, { range: '15' });
    // El rango neutro costero que colorea la tarjeta semanal (``signals.coastal_tone``): sin él, el área azul de una
    // semana a −0,6 °C contradecía el valor gris de la tarjeta.
    const band = [{ v: 0.5, label: '+0,5', tone: 'warm' }, { v: -0.7, label: '−0,7', tone: 'cool' }];
    await mountChart($('#ch-n12w'), { title: 'Niño 1+2 semanal', units: 'degC', refLines: band, series: [{ weekly: 'nino12', label: 'Niño 1+2 semanal' }], fill: true, periodLabel: monthLabel }, { range: '2' });
  },
};

VIEWS.pacifico = {
  title: 'Pacífico',
  render() {
    const n = S.dash.official?.noaa;
    return html`
      <div class="page-head"><div class="eyebrow">Escala cuenca</div><h1>ENSO en el Pacífico ecuatorial</h1>
        <p>El Niño y La Niña de escala cuenca se miden en el Pacífico central (región Niño 3.4). Influyen en el clima de todo el planeta y en las lluvias de los Andes.</p></div>
      ${freshnessPanel('pacifico')}
      <div class="grid g2">
        <div data-tour-id="basin-status">${statusCard('noaa')}</div>
        ${n?.synopsis ? html`<div class="card"><h2 class="h3">Síntesis de NOAA</h2><blockquote lang="en">${n.synopsis}</blockquote><p class="muted small">Texto original de la discusión diagnóstica de NOAA/CPC del ${F.fmtDate(n.issued)} (en inglés).</p></div>` : ''}
      </div>
      ${chartCard('ch-roni', { title: 'RONI y ONI', tour: 'basin-roni', range: '15', desc: 'Trimestres móviles. Umbral de El Niño: +0,5 °C; de La Niña: −0,5 °C. Desde febrero de 2026 el RONI es el índice oficial de NOAA.', foot: 'Fuente: NOAA/CPC. RONI: Niño 3.4 menos el promedio tropical (20°N–20°S), reescalado; base 1991–2020. ONI: bases de 30 años actualizadas cada 5 años.' })}
      ${chartCard('ch-regions', { title: 'Regiones Niño (mensual)', tour: 'basin-regions', range: '5', desc: 'Anomalía mensual de TSM por región (NOAA OISST v2.1, base 1991–2020).' })}
      ${chartCard('ch-cvb', { title: 'Costa frente a cuenca', range: '5', desc: 'Niño 1+2 (costa) y Niño 3.4 (centro) con OISST mensual. Que la costa se caliente más que el centro es típico de El Niño Costero.' })}`;
  },
  async after() {
    await mountChart($('#ch-roni'), { title: 'RONI y ONI', units: 'degC', periodLabel: seasonLabel, refLines: [{ v: 0.5, label: '+0,5', tone: 'warm' }, { v: -0.5, label: '−0,5', tone: 'cool' }], series: [{ key: 'roni', label: 'RONI' }, { key: 'oni', label: 'ONI', dashed: true }], fill: true }, { range: '15' });
    await mountChart($('#ch-regions'), { title: 'Regiones Niño', units: 'degC', series: [{ key: 'nino3_oisst', label: 'Niño 3' }, { key: 'nino34_oisst', label: 'Niño 3.4' }, { key: 'nino4_oisst', label: 'Niño 4' }] });
    await mountChart($('#ch-cvb'), { title: 'Costa frente a cuenca', units: 'degC', series: [{ key: 'nino12_oisst', label: 'Niño 1+2' }, { key: 'nino34_oisst', label: 'Niño 3.4' }] });
  },
};

const THERMO_STATE = { somera: 'más somera que lo normal', somera_normal: 'entre somera y normal', normal: 'en su posición normal', normal_profunda: 'entre normal y más profunda', profunda: 'más profunda que lo normal' };
/** Anomalía como la escribe el documento («+8 °C», «-2,5 °C»), sin inventar decimales. */
const asWritten = (v) => `${v > 0 ? '+' : v < 0 ? '−' : ''}${String(Math.abs(v)).replace('.', ',')} °C`;
const PLATFORM = { estacion_fija: 'puntos fijos del IMARPE', seccion: 'secciones o crucero del IMARPE', argo: 'perfiladores Argo', glider: 'planeador', boya: 'boya' };

/** Termoclina costera en texto: el informe técnico del ENFEN y el boletín semanal del IMARPE (BS-OBP). */
async function mountCoastThermocline() {
  const box = $('#coast-thermo-body');
  if (!box) return;
  const parts = [];
  const inf = S.dash.official?.enfen?.informe;
  const th = inf?.thermocline;
  if (th && !informeExpired('enfen-probabilities')) {
    const sub = th.subsurface;
    parts.push(html`<h3>ENFEN, informe técnico N° ${inf.number}${inf.dataTo ? html` (datos al ${F.fmtDate(inf.dataTo)})` : ''}</h3>
      ${th.state ? html`<p>Termoclina costera (isoterma de 15 °C): <strong>${THERMO_STATE[th.state] || th.state}</strong>.</p>${provenance(inf.url, th.evidence?.page, th.evidence?.quote, '', inf.archive)}` : ''}
      ${sub ? html`<p>Anomalía subsuperficial más intensa frente a la costa: <strong>${asWritten(sub.anomaly)}</strong>${sub.layer ? ` ${sub.layer}` : ''}.</p>${provenance(inf.url, sub.page, sub.quote, '', inf.archive)}` : ''}`);
  }
  const bs = await load('imarpe-bsobp.json');
  const list = bs?.bulletins || [];
  if (list.length) {
    const last = list[0];
    const withData = list.find((b) => b.sites && Object.keys(b.sites).length);
    const b = withData || last;
    const rows = ['Paita', 'Chicama'].filter((k) => b.sites?.[k]).map((k) => {
      const v = b.sites[k];
      return html`<tr><th scope="row">${k}</th><td>${asWritten(v.anomaly)}</td><td>${v.layer || '—'}</td><td>${PLATFORM[v.platform] || 'no indicada'}</td></tr>`;
    });
    const quotes = [...new Set(['Paita', 'Chicama'].map((k) => b.sites?.[k]?.quote).filter(Boolean))];
    parts.push(html`<h3>IMARPE, boletín semanal N° ${b.number}-${b.year} (semana al ${F.fmtDate(b.period)})</h3>
      ${b !== last ? html`<p class="muted small">El boletín más reciente (N° ${last.number}-${last.year}, semana al ${F.fmtDate(last.period)}) no informa la columna de agua frente a Paita ni Chicama: no se muestrea allí todas las semanas.</p>` : ''}
      ${rows.length ? html`<div class="table-wrap"><table><thead><tr><th scope="col">Lugar</th><th scope="col">Anomalía</th><th scope="col">Capa</th><th scope="col">Medido con</th></tr></thead><tbody>${rows}</tbody></table></div>` : html`<p class="muted">Sin dato subsuperficial frente a Paita o Chicama en el último año de boletines leídos.</p>`}
      ${b.isotherm15 ? html`<p>Isoterma de 15 °C frente a ${b.isotherm15.site}: ${b.isotherm15.from ? `de ${b.isotherm15.from} a ` : ''}${b.isotherm15.depth} m.</p>` : ''}
      ${quotes.map((q) => provenance(b.url || b.page, b.url ? 1 : null, q, '', null))}
      <p class="src-links small"><a href="${safeUrl(b.page)}" rel="noopener" target="_blank">Ficha del boletín en el repositorio del IMARPE</a></p>
      ${bs.pending?.length ? html`<p class="muted small">Boletín${bs.pending.length > 1 ? 'es' : ''} listado${bs.pending.length > 1 ? 's' : ''} pero aún no leído${bs.pending.length > 1 ? 's' : ''}: ${bs.pending.map((p) => `N° ${p.number}-${p.year}`).join(', ')}.</p>` : ''}`);
  }
  box.innerHTML = parts.length ? String(html`${parts}`) : '<p class="muted">Dato actual no disponible: ni el informe técnico del ENFEN ni el boletín del IMARPE se pudieron leer en esta publicación.</p>';
}

VIEWS.oceano = {
  title: 'Océano y atmósfera',
  render() {
    const winds = ['wpac850', 'cpac850', 'epac850'].map((k) => {
      const s = series(k);
      if (!s) return '';
      const l = s.latest;
      const dir = l.stale ? 'Dato actual no disponible' : l.value >= 0 ? 'Del este (alisios)' : 'Del oeste';
      return html`<div class="card metric"><div class="metric-name">${s.label}</div><p class="metric-value ${l.value < 0 ? 'warm' : ''}">${l.stale ? '' : F.fmtValue(l.value, 'm_per_s')}</p><p>${raw(ICON[l.value >= 0 ? 'arrowLeft' : 'arrowRight'])} ${dir}</p><div class="metric-period">${F.fmtMonth(l.period)}</div></div>`;
    });
    return html`
      <div class="page-head"><div class="eyebrow">Indicadores</div><h1>Océano y atmósfera</h1>
        <p>Las cuatro familias de indicadores que se vigilan para El Niño: temperatura del mar, vientos, termoclina y presión atmosférica.</p></div>
      ${freshnessPanel('oceano')}
      ${chartCard('ch-weekly', { title: 'Temperatura del mar semanal', tour: 'ocean-weekly', range: '2', desc: 'Anomalía semanal por región Niño (NOAA OISST v2.1, base 1991–2020). Semanas centradas en el miércoles.' })}
      ${chartCard('ch-monthly', { title: 'Temperatura del mar mensual', tour: 'ocean-monthly', range: '15', desc: 'NOAA ERSSTv6 (la reconstrucción que NOAA usa para el RONI) y OISST (llega unas semanas antes), ambas con base 1991–2020.' })}
      <section data-tour-id="ocean-winds" aria-labelledby="wind-h">
        <div class="section-head"><h2 id="wind-h">Vientos alisios a 850 hPa</h2></div>
        <div class="grid g3">${winds}</div>
      </section>
      ${chartCard('ch-wind', { title: 'Anomalía de los vientos alisios', range: '5', desc: 'Negativo: alisios más débiles o viento del oeste (favorece El Niño). Positivo: alisios más fuertes. Fuente: NOAA/CPC, 5°N–5°S.' })}
      ${chartCard('ch-heat', { title: 'Calor bajo la superficie (0–300 m)', tour: 'ocean-heat', range: '5', desc: 'Anomalía de la temperatura media de los 300 m superiores del Pacífico ecuatorial (NOAA GODAS, base 1981–2010). Su aumento suele anticipar el calentamiento en superficie.', foot: 'La profundidad de la termoclina (isoterma de 20 °C) se muestra en el gráfico siguiente.' })}
      ${chartCard('ch-d20', { title: 'Profundidad de la termoclina (isoterma de 20 °C)', tour: 'ocean-d20', range: '5', desc: 'Anomalía mensual de la profundidad de la isoterma de 20 °C (D20), en metros, frente a su media 1991–2020. Positiva: termoclina más profunda y capa cálida más gruesa, lo que frente al Perú reduce el afloramiento de agua fría.', foot: 'Calculado por el observatorio con la temperatura del modelo de asimilación GODAS de NOAA/CPC (promedio de cada región). Se comparó una sola vez, en setiembre de 2026, con 6 boyas TAO del ecuador: 0 a 10 m de diferencia. Ninguna boya mide Niño 1+2, así que frente al Perú el valor no está comprobado. Ver Metodología.' })}
      <section class="card" id="coast-thermo" data-tour-id="ocean-coast-thermo" aria-labelledby="coast-thermo-h">
        <h2 id="coast-thermo-h">Termoclina frente a Paita y Chicama (textos del ENFEN y el IMARPE)</h2>
        <p class="muted">Lo que el informe técnico del ENFEN y el boletín semanal del IMARPE escriben sobre la columna de agua frente a la costa norte, tal cual y con su cita. No es el D20 del gráfico anterior y no se le aplican sus umbrales.</p>
        <div id="coast-thermo-body"><p class="muted small">Cargando…</p></div>
      </section>
      ${chartCard('ch-soi', { title: 'Índice de Oscilación del Sur (SOI)', tour: 'ocean-soi', range: '5', desc: 'Diferencia de presión Tahití − Darwin. Negativo sostenido: favorece El Niño. Se muestra en escala Troup (×10, umbrales ±7).', foot: 'SOI en escala Troup calculado por el observatorio con las presiones de NOAA/CPC (climatología 1951–1992). En 64 meses comparados con el SOI de la Oficina de Meteorología de Australia, la diferencia media fue de 0,7 puntos. NOAA publica además un SOI estandarizado (±3).' })}`;
  },
  async after() {
    await mountChart($('#ch-weekly'), { title: 'TSM semanal', units: 'degC', periodLabel: monthLabel, series: [{ weekly: 'nino12', label: 'Niño 1+2' }, { weekly: 'nino3', label: 'Niño 3' }, { weekly: 'nino34', label: 'Niño 3.4' }, { weekly: 'nino4', label: 'Niño 4' }] }, { range: '2' });
    await mountChart($('#ch-monthly'), { title: 'TSM mensual', units: 'degC', series: [{ key: 'nino12', label: 'Niño 1+2 ERSSTv6' }, { key: 'nino12_oisst', label: 'Niño 1+2 OISST', dashed: true }, { key: 'nino34', label: 'Niño 3.4 ERSSTv6' }, { key: 'nino34_oisst', label: 'Niño 3.4 OISST', dashed: true }] }, { range: '15' });
    await mountChart($('#ch-wind'), { title: 'Anomalía de vientos', units: 'm_per_s', series: [{ key: 'wpac850_anom', label: 'Occidental' }, { key: 'cpac850_anom', label: 'Central' }, { key: 'epac850_anom', label: 'Oriental' }] });
    await mountChart($('#ch-heat'), { title: 'Contenido de calor', units: 'degC', fill: true, series: [{ key: 'heat_180w100w', label: '180°–100°O' }, { key: 'heat_160e80w', label: '160°E–80°O', dashed: true }] });
    await mountChart($('#ch-d20'), { title: 'Anomalía de D20', units: 'm', fill: true, refLines: [{ v: 20, label: '+20 m' }, { v: 50, label: '+50 m', tone: 'warm' }], series: [{ key: 'd20_coastal', label: 'Niño 1+2' }, { key: 'd20_global', label: 'Niño 3.4' }, { key: 'd20_180w100w', label: '180°–100°O', dashed: true }] });
    await mountCoastThermocline();
    await mountChart($('#ch-soi'), { title: 'SOI', units: 'dimensionless', refLines: [{ v: 7, label: '+7', tone: 'cool' }, { v: -7, label: '−7', tone: 'warm' }], series: [{ key: 'soi_troup', label: 'SOI (Troup)' }], fill: true, invertFill: true });
  },
};

VIEWS.mapa = { title: 'Mapa', render: () => html`${raw(String(mapView.render()))}${freshnessPanel('mapa')}`, after: () => mapView.after(load) };

VIEWS.historia = {
  title: 'Historia',
  render() {
    const evs = [...(S.dash.events || [])].reverse();
    const rows = evs.map((e) => html`<tr data-phase="${e.phase}">
      <th scope="row">${e.name}${e.ongoing ? html` <span class="tag tag-prelim">en curso</span>` : ''}</th>
      <td>${F.fmtMonth(e.start, { short: true })} – ${e.ongoing ? 'hoy' : F.fmtMonth(e.end, { short: true })}</td>
      <td class="num">${e.months}</td><td class="num">${F.fmtValue(e.peak, 'degC')}</td><td>${toneChip(e.phase, e.magnitude)}</td></tr>`);
    return html`
      <div class="page-head"><div class="eyebrow">Desde 1950</div><h1>Historia de El Niño y La Niña costeros</h1>
        <p>Eventos identificados con la definición operacional de ENFEN (Nota Técnica 01-2024) aplicada al ICEN oficial: al menos tres meses consecutivos en condición cálida (> +0,5 °C) o fría (< −0,7 °C).</p></div>
      ${freshnessPanel('historia')}
      ${chartCard('ch-compare', { title: 'El evento actual frente a los grandes eventos', range: 'all', desc: 'ICEN oficial alineado por el mes de inicio de cada evento.' })}
      <section class="card" data-tour-id="events" aria-labelledby="ev-h">
        <div class="section-head"><h2 id="ev-h">Eventos (${evs.length})</h2>
          <div class="seg" role="group" aria-label="Filtrar eventos"><button type="button" data-ph="all" aria-pressed="true">Todos</button><button type="button" data-ph="warm" aria-pressed="false">El Niño</button><button type="button" data-ph="cool" aria-pressed="false">La Niña</button></div></div>
        <div class="table-wrap"><table id="ev-table"><thead><tr><th scope="col">Evento</th><th scope="col">Periodo</th><th scope="col">Meses</th><th scope="col">ICEN máximo</th><th scope="col">Magnitud</th></tr></thead><tbody>${rows}</tbody></table></div>
        <p class="muted small">Elaboración del observatorio. La lista oficial de eventos la mantiene ENFEN.</p>
      </section>
      <section class="card" aria-labelledby="imp-h"><h2 id="imp-h">Impactos documentados en el Perú</h2>
        <ul class="impacts">${PAST_IMPACTS.map((i) => html`<li><p>${i.text}</p><p class="muted small">Fuente: ${i.source}</p></li>`)}</ul></section>`;
  },
  async after() {
    $$('[data-ph]').forEach((b) => b.addEventListener('click', () => {
      $$('[data-ph]').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
      $$('#ev-table tbody tr').forEach((tr) => { tr.hidden = b.dataset.ph !== 'all' && tr.dataset.phase !== b.dataset.ph; });
    }));
    const icen = await fullSeries('icen');
    const evs = (S.dash.events || []).filter((e) => e.phase === 'warm');
    const big = evs.filter((e) => e.ongoing || ['1982', '1997', '2015', '2023', '1972'].includes(e.start.slice(0, 4)));
    if (!icen || !big.length) return;
    const idx = new Map(icen.points.map((p) => [p.period, p.value]));
    const series = big.map((e) => {
      const pts = [];
      const [y, m] = e.start.split('-').map(Number);
      for (let i = -2; i < 24; i++) {
        const t = new Date(Date.UTC(y, m - 1 + i, 15));
        const per = `${t.getUTCFullYear()}-${String(t.getUTCMonth() + 1).padStart(2, '0')}`;
        if (!idx.has(per)) continue;
        pts.push({ t: Date.UTC(2000, i, 15), v: idx.get(per), label: `Mes ${i + 1} (${F.fmtMonth(per)})` });
      }
      return { label: `${e.start.slice(0, 4)}${e.ongoing ? ' (actual)' : `–${e.end.slice(2, 4)}`}`, points: pts, dashed: !e.ongoing };
    });
    const box = $('#ch-compare .chart-box');
    timeChart(box, { title: 'Eventos comparados', units: 'degC', series, xLabel: (t) => `Mes ${Math.round((t - Date.UTC(2000, 0, 15)) / (30.44 * 864e5)) + 1}`, periodLabel: (l) => l });
    $('#ch-compare .seg')?.remove();
    const tbl = $('#ch-compare .chart-table');
    $('#ch-compare details')?.addEventListener('toggle', () => { tbl.innerHTML = dataTable(series, 'degC', { n: 30, periodLabel: (l) => l }); });
  },
};

VIEWS.memoria = memoriaView;
VIEWS.boletin = { title: boletinView.title, render: () => boletinView.render(), after: () => boletinView.after(load) };
VIEWS.zona = { title: zonaView.title, render: () => html`${raw(String(zonaView.render()))}${freshnessPanel('zona')}`, after: () => zonaView.after(load, latest('icen'), faltaPorLectura), cambia: () => zonaView.cambia?.() };

VIEWS.datos = {
  title: 'Datos',
  render() {
    const opts = Object.values(S.dash.series).map((s) => html`<option value="${s.id}">${s.label}</option>`);
    const csvs = Object.values(S.dash.series).map((s) => html`<li><a href="${DATA}csv/${s.id}.csv" download>${s.label}</a> <span class="muted small">${s.frequency} · ${s.source}</span></li>`);
    return html`
      <div class="page-head"><div class="eyebrow">Datos abiertos</div><h1>Datos y descargas</h1>
        <p>Todas las series publicadas, con su periodo, unidad y fuente. Los archivos CSV llevan el identificador de la publicación (${S.pub}). <a href="#/metodologia?fuentes=todas">Ver todas las fuentes que usa el sitio</a>.</p></div>
      ${freshnessPanel('datos')}
      <section class="card" data-tour-id="explorer" aria-labelledby="ex-h">
        <h2 id="ex-h">Explorador de series</h2>
        <div class="row"><label for="ex-sel">Serie</label><select id="ex-sel" class="input">${opts}</select>
          <label for="ex-from">Desde</label><input id="ex-from" class="input input-s" type="number" min="1950" max="2100" step="1" inputmode="numeric">
          <label for="ex-to">Hasta</label><input id="ex-to" class="input input-s" type="number" min="1950" max="2100" step="1" inputmode="numeric">
          <a id="ex-dl" class="btn ghost" download>Descargar CSV</a></div>
        <p id="ex-desc" class="muted"></p>
        <div class="chart-box" id="ex-chart"></div>
        <div id="ex-table"></div>
      </section>
      <section class="card" data-tour-id="downloads" aria-labelledby="dl-h"><h2 id="dl-h">Descargas</h2>
        <ul class="link-list cols">
          <li><a href="${DATA}csv/todas-las-series.csv" download>Todas las series mensuales (CSV)</a></li>
          <li><a href="${DATA}csv/semanal-regiones-nino.csv" download>TSM semanal por región Niño (CSV)</a></li>
          <li><a href="${DATA}series.json">Series completas (JSON)</a></li>
          <li><a href="${DATA}dashboard.json">Resumen de la publicación (JSON)</a></li>
          <li><a href="${DATA}csv/catalogo-fuentes.csv" download>Todas las fuentes del sitio, con su uso y sus condiciones (CSV)</a></li>
          <li><a href="${DATA}sources.json">Estado de las fuentes de los índices (JSON)</a></li>
          <li><a href="${DATA}run-report.json">Informe de la última corrida (JSON)</a></li>
          <li><a href="${DATA}csv/escenario-distritos.csv" download>Riesgo esperado por lluvias por distrito, escenario vigente del CENEPRED (CSV)</a></li>
        </ul>
        <h3>Por serie</h3><ul class="link-list cols">${csvs}</ul>
        <p class="muted small">Los valores de texto que empiezan con =, +, − o @ se protegen para evitar fórmulas en hojas de cálculo.</p>
      </section>`;
  },
  async after() {
    const sel = $('#ex-sel'), from = $('#ex-from'), to = $('#ex-to');
    const pre = new URLSearchParams(location.hash.split('?')[1] || '').get('serie');
    if (pre && S.dash.series[pre]) sel.value = pre;
    const draw = async () => {
      const s = await fullSeries(sel.value);
      const meta = S.dash.series[sel.value];
      $('#ex-desc').textContent = `${meta.description} Unidad: ${F.unitLabel(meta.units) || 'adimensional'}. Base: ${meta.climatology || '—'}.`;
      $('#ex-dl').href = `${DATA}csv/${sel.value}.csv`;
      if (!s) { $('#ex-chart').textContent = 'Serie no disponible.'; return; }
      const y0 = Number(from.value) || 0, y1 = Number(to.value) || 9999;
      const pts = s.points.filter((p) => +p.period.slice(0, 4) >= y0 && +p.period.slice(0, 4) <= y1);
      const xy = toXY(pts, 'period');
      const pl = meta.periodKind === 'season' ? seasonLabel : undefined;
      timeChart($('#ex-chart'), { title: meta.label, units: meta.units, series: [{ label: meta.label, points: xy }], fill: meta.units === 'degC', periodLabel: pl });
      // Las series largas (más de 900 meses) se muestran en 60 filas: todas, a un clic y en el CSV.
      const total = xy.filter((p) => p.v !== null).length;
      const table = (n) => {
        $('#ex-table').innerHTML = dataTable([{ label: meta.label, points: xy }], meta.units, { n, periodLabel: pl })
          + (total > n ? `<button type="button" class="btn ghost" id="ex-all">Ver las ${total} filas</button>` : '');
        $('#ex-all')?.addEventListener('click', () => {
          table(Infinity);
          const th = $('#ex-table tbody tr:nth-child(61) th');
          th?.setAttribute('tabindex', '-1');
          th?.focus();
        });
      };
      table(60);
    };
    [sel, from, to].forEach((x) => x.addEventListener('change', draw));
    await draw();
  },
};

VIEWS.metodologia = {
  title: 'Metodología',
  render() {
    return html`
      <div class="page-head"><div class="eyebrow">Transparencia</div><h1>Fuentes, vigencia y metodología</h1>
        <p>Cómo se obtienen, validan y publican los datos, y qué tan recientes son en esta publicación.</p></div>
      ${catalogueSection(DATA)}
      <section class="card" data-tour-id="sources-health" aria-labelledby="sh-h"><div class="section-head"><h2 id="sh-h">Índices y estado oficial: cómo llegaron</h2><span class="muted small">Publicación ${S.pub} · ${F.fmtDateTime(S.dash.generatedAt)}</span></div><div id="sources-table"><div class="skeleton"></div></div></section>
      <section class="card" data-tour-id="incidents" aria-labelledby="inc-h"><h2 id="inc-h">Incidencias de la última corrida</h2><div id="incidents"><div class="skeleton"></div></div>
        <p class="muted small">${SITE.issues ? html`Cada incidencia se registra también como issue en <a href="${SITE.issues}" rel="noopener" target="_blank">GitHub</a> para su seguimiento y se cierra sola cuando deja de ocurrir.` : 'Cada incidencia se registra también para su seguimiento y se cierra sola cuando deja de ocurrir.'}</p></section>
      <section class="card prose" data-tour-id="thresholds" aria-labelledby="th-h">
        <h2 id="th-h">Umbrales y clasificaciones</h2>
        <h3>ICEN (ENFEN)</h3><p>Nota Técnica ENFEN 01-2024: fría fuerte &lt; −1,3; fría moderada −1,3 a &lt; −1,1; fría débil −1,1 a &lt; −0,7; neutra −0,7 a +0,5; cálida débil &gt; +0,5 a +1,3; moderada &gt; +1,3 a +2,1; fuerte &gt; +2,1 a +3,5; extraordinaria &gt; +3,5 °C. Un evento requiere al menos tres meses consecutivos.</p>
        <h3>RONI y ONI (NOAA)</h3><p>±0,5 °C. Para episodios históricos NOAA exige cinco trimestres móviles consecutivos. Las intensidades (débil, moderado, fuerte y muy fuerte, cada 0,5 °C desde 0,5) son las que usa NOAA en sus <a href="https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/enso/roni/strengths/index.php" rel="noopener" target="_blank">probabilidades oficiales de intensidad</a>, medidas con el RONI. Miden el Pacífico central, no el efecto en el Perú.</p>
        <h3>Señal operativa del equipo GRD</h3><p>Transcripción de la tabla del equipo GRD (política expert-grd-image-v1, en borrador). TSM costera: normal −0,7 a +0,5; amarillo +1,3 a +2,0; rojo &gt; +2,1 °C. TSM de cuenca: normal −0,5 a +0,5; amarillo &gt; +1,0 a +1,5; rojo &gt; +1,5 °C. Vientos: la tabla marca rojo si el flujo es de oeste a este, pero la política pide no aplicar esa regla de forma automática hasta confirmar región, nivel de presión, duración y magnitud; por eso se muestra el dato sin color. Termoclina (anomalía mensual de D20 de GODAS en Niño 1+2 y Niño 3.4): normal ±20 m; amarillo 30 a 50 m; rojo &gt; 50 m. SOI: normal −7 a +7; rojo &lt; −7. Los intervalos no definidos quedan «Sin clasificación».</p>
      </section>
      <section class="card" aria-labelledby="arch-h" data-tour-id="architecture">
        <div class="section-head"><h2 id="arch-h">Arquitectura</h2>
          <div class="seg" role="group" aria-label="Versión del diagrama">${ARCH.map(([k, l]) => html`<button type="button" data-arch="${k}" aria-pressed="${String(k === 'simple')}">${l}</button>`)}</div></div>
        <p class="muted">De las fuentes al sitio: quién baja cada dato, qué respaldo se usa si una fuente no responde, cómo se publica y quién vigila. Toca una caja o una conexión (letra o número) para leer qué es.</p>
        <figure class="arch-figure" id="arch-fig"><a href="assets/arquitectura-simple.svg" rel="noopener" target="_blank">Ver el diagrama de arquitectura</a></figure>
        <p class="arch-note" id="arch-note" aria-live="polite" hidden></p>
        <p class="small"><a href="arquitectura.html">Explorar los diagramas y sus anexos</a> (cómo funciona cada parte, con su tecnología y sus respaldos) · <a id="arch-open" href="assets/arquitectura-simple.svg" rel="noopener" target="_blank">Abrir el diagrama en otra pestaña</a></p>
      </section>
      <section class="card prose" aria-labelledby="met-h">
        <h2 id="met-h">Cómo funciona</h2>
        <ol>
          <li><strong>Varias veces al día</strong> el pipeline descarga cada fuente directamente de la institución: poco después de las 21:00, hora de Lima, cuando termina el recolector que corre en el Perú, y en dos corridas programadas (23:37 y 12:17) que GitHub suele empezar horas después. Si la institución no responde, usa la copia más reciente que bajaron el recolector en el Perú (21:00) o el recolector n8n en la nube (22:50) y, si no hay, la del Internet Archive, y lo indica; si tampoco existe, conserva el último dato válido con su fecha real.</li>
          <li><strong>Noticias.</strong> Se leen los canales RSS de medios y de entidades del Estado, y búsquedas de Google Noticias por tema y departamento; se conservan las notas sobre El Niño o sus impactos, se agrupan las que cuentan lo mismo y se agregan a un histórico, del que una nota solo sale si lo pide la persona que nombra. Solo se guarda lo que cada medio publica en su feed.</li>
          <li><strong>Avisos oficiales y mapa de alertas.</strong> Se reúnen los avisos del SENAMHI, el INDECI (COEN), la DHN, el IGP, el USGS, el PTWC y la NASA. El nivel y la vigencia de cada aviso son los que dio su institución; el observatorio decide qué lugares se pintan y el color común cuando la institución no usa colores. Los avisos meteorológicos salen de la lista del propio SENAMHI, con su título, sus fechas y su nivel. Esa lista solo responde desde el Perú y se copia una vez cada noche; un aviso más nuevo se toma de los mapas del SENAMHI o de los mensajes que lo difunden. Las zonas de cada día salen de esos mapas: un distrito se pinta si el mapa cubre al menos el 5 % de su superficie, y una provincia o un departamento toma el nivel más alto de sus distritos. Un aviso sin mapa pinta todo el lugar que nombra, y un aviso sin nivel dice por qué no lo tiene.</li>
          <li><strong>Boletín.</strong> Se arma en cada actualización con lo que ya publica el sitio: los avisos por peligros de El Niño (lluvias, huaicos, inundaciones, oleaje y caudal de ríos), el estado y las probabilidades del ENFEN, el estado de la NOAA, el escenario de riesgo del CENEPRED y las emergencias que reportó el INDECI y ocurrieron en las 72 horas anteriores (los reportes de hechos más antiguos, de peligro inminente o sin fecha legible van aparte). Cada departamento lleva el color de su aviso más alto de hoy. No calcula probabilidades ni emite alertas propias, y sale una edición nueva solo cuando algo cambió. <a href="#/metodologia?fuentes=boletin">Ver las fuentes del Boletín</a>.</li>
          <li><strong>Mi zona.</strong> Junta, para un lugar, los avisos vigentes, los registros de la Memoria de desastres y el nivel de riesgo por lluvias que el CENEPRED da a cada distrito para el trimestre. Si el CENEPRED no responde, se conserva el último escenario leído, con su periodo. <a href="#/metodologia?fuentes=zona">Ver las fuentes de Mi zona</a>.</li>
          <li><strong>Memoria de desastres.</strong> Es un catálogo aparte, que no se rehace cada noche: une registros del INDECI, DesInventar, el IDMC, la NASA, inventarios del INGEMMET, la ANA y el IGP, decretos de El Peruano y notas de prensa. Cuando varias fuentes cuentan el mismo evento, queda un solo registro y las demás lo corroboran. La frecuencia de daños usa solo DesInventar (1970-71 a 2014-15). <a href="#/metodologia?fuentes=memoria">Ver las fuentes de la Memoria</a>.</li>
          <li><strong>Tablero estratégico.</strong> Es una página aparte, con sus propias fuentes: avisos, lluvia medida y ríos del SENAMHI, vías del MTC, cortes de agua de la SUNASS, salud del CDC Perú, alimentos del MIDAGRI y conflictos de la Defensoría. Los pronósticos de lluvia, crecidas y deslizamientos que muestra son del ECMWF y del SENAMHI. ${$('#admin-link') ? html`Pide una cuenta, salvo dos páginas: <a href="tablero/#/publico/dengue">Dengue por distrito</a> y <a href="tablero/#/publico/tormentas">Tormentas</a>. ` : ''}<a href="#/metodologia?fuentes=tablero">Ver las fuentes del Tablero</a>.</li>
          <li><strong>Dos pronósticos propios, que no son avisos oficiales.</strong> <em>Dengue por distrito</em> estima los casos de las cuatro semanas siguientes con los casos recientes del lugar y de sus vecinos, la época del año y la población: sirve para decidir dónde mirar primero, y un distrito fuera de sus listas no está libre de dengue. <em>Tormentas</em> es experimental: estima la probabilidad de lluvia fuerte (5 mm por hora o más, según el satélite) en las próximas 6 horas con las imágenes del GOES-19 y dos modelos del tiempo, el GFS y el IFS. No pronostica huaicos ni inundaciones, y la mayoría de sus marcas con 3 horas de anticipación no ven lluvia fuerte en ese punto. Cada página muestra cuánto acertó en las pruebas; si falta el cálculo o es viejo, lo dice.</li>
          <li><strong>Lectura tolerante a cambios de formato.</strong> Los archivos se leen por sus encabezados y etiquetas, no por posiciones fijas, y se comprueban rangos plausibles, duplicados y orden. Si el formato cambia, se registra una incidencia y el dato queda en validación. Los lectores de las series principales (CPC e IGP) y de los comunicados del ENFEN se prueban contra copias históricas (2004–2026); los demás, contra copias recientes.</li>
          <li><strong>Vigencia por fuente.</strong> Cada serie tiene su propia antigüedad máxima según la frecuencia con que publica la institución. Un dato vencido nunca se presenta como actual: se muestra «Dato actual no disponible».</li>
          <li><strong>¿Qué tan reciente es cada dato?</strong> Cada vista tiene un recuadro que dice, para cada dato, de qué fecha es, cuándo lo bajó el observatorio y si está <em>al día</em>, <em>atrasado</em> (ya debió llegar uno más reciente según el calendario de la institución, o se usó una copia o el último dato conservado) o <em>vencido</em> (supera la antigüedad máxima y no se usa como actual). NOAA publica los índices mensuales hacia el día 10 del mes siguiente; el ICEN del IGP va unos dos meses detrás; el ENFEN y NOAA anuncian la fecha de su próximo comunicado.</li>
          <li><strong>Informes en texto.</strong> Del comunicado del ENFEN se lee el estado y la perspectiva (magnitud esperada por región), y de su informe técnico el ICEN temporal y las probabilidades por mes, que no se publican en ningún archivo de datos. Cada valor se muestra con el enlace al PDF, la página y el texto exacto de donde se leyó. Antes de publicarse se comprueban los rangos, los meses y que cada mes de probabilidades sume 100 % (con 2 puntos de margen por el redondeo); lo que no cuadra no se publica y queda una incidencia. Si el ICEN del informe difiere del que publica el IGP para el mismo mes, vale el del IGP.</li>
          <li><strong>Publicación atómica.</strong> Todos los archivos de una corrida comparten un identificador de publicación. El sitio verifica que coincidan antes de mostrarlos.</li>
          <li><strong>Vigilancia.</strong> Un vigilante revisa cada 6 horas que el sitio publicado esté al día y relanza la actualización si hace falta. También avisa si un recolector, el Tablero u otro proceso programado dejó de funcionar.</li>
        </ol>
        <h3>Decisiones y limitaciones</h3>
        <ul>
          <li>El ICEN oficial se toma del archivo que publica el IGP para ENFEN. Si el informe técnico del ENFEN ya trae el valor oficial de un mes que ese archivo aún no tiene, se muestra aparte, con su cita, y no entra a la serie. El observatorio no publica un ICEN propio: con ERSSTv6 el cálculo difiere del oficial hasta 0,7 °C.</li>
          <li>El RONI se usa tal como lo publica NOAA (ahora con ERSSTv6); no se recalcula. NOAA advierte que sus valores pueden cambiar hasta dos meses después de publicados.</li>
          <li>La serie larga de Niño 3.4 viene de NOAA/PSL. Si un mes reciente no cuadra con el archivo de NOAA/CPC, se publica el de CPC, porque con él se calculan el ONI y el RONI.</li>
          <li>La señal GRD de TSM usa las anomalías mensuales OISST de Niño 1+2 y Niño 3.4, que llegan antes que ERSST. No se aplica al ICEN ni al RONI.</li>
          <li>D20 (profundidad de la isoterma de 20 °C): ninguna institución publica una serie de D20 por región. El observatorio la calcula con los archivos mensuales de GODAS de NOAA/CPC: en cada punto de la región busca la profundidad donde el agua cruza 20 °C (0 m si el agua de superficie ya está más fría), promedia la región y resta la media 1991–2020 del mismo mes. La tabla GRD no dice qué producto usar; Niño 1+2 y Niño 3.4 son una elección del observatorio pendiente de confirmación. GODAS tarda unas dos semanas en publicar cada mes.</li>
          <li>El SOI de la tabla GRD (±7) corresponde a la escala Troup (×10) de la Oficina de Meteorología de Australia. El observatorio la calcula con las presiones de Tahití y Darwin de NOAA porque el servidor australiano no permite descargas automáticas.</li>
          <li>Los comunicados del ENFEN se leen del PDF oficial, del portal del ENFEN cuando responde: ha pasado semanas sin responder fuera del Perú. Si no responde, el PDF se toma de la copia más reciente del recolector en el Perú, de n8n o de la consola de documentos (donde una persona sube el PDF que bajó en su navegador) y, si no hay, de gob.pe, del repositorio del IMARPE, que recibe cada comunicado unos días después, o del Internet Archive. La réplica de la DHN pide una verificación humana, que el observatorio no intenta pasar. La tarjeta del estado enlaza la copia archivada del PDF que se leyó.</li>
        </ul>
        ${SITE.repo ? html`<p>Código, datos y registro de cambios: <a href="${SITE.repo}" rel="noopener" target="_blank">${SITE.repo.replace(/^https:\/\//, '')}</a>.</p>` : ''}
      </section>
      <section class="card prose" aria-labelledby="gl-h"><h2 id="gl-h">Glosario</h2><dl class="glossary">${GLOSSARY.map(([t, d]) => html`<dt>${t}</dt><dd>${d}</dd>`)}</dl></section>`;
  },
  async after() {
    const showArch = (k) => {
      const file = `assets/${ARCH_FILE[k]}`;
      $$('[data-arch]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.arch === k)));
      $('#arch-open').href = file;
      $('#arch-note').hidden = true;
      fetch(file).then((r) => (r.ok ? r.text() : null)).then((svg) => {
        if (svg && svg.trimStart().startsWith('<svg') && $(`[data-arch="${k}"]`)?.getAttribute('aria-pressed') === 'true') $('#arch-fig').innerHTML = svg;
      }).catch(() => {});
    };
    $$('[data-arch]').forEach((b) => b.addEventListener('click', () => showArch(b.dataset.arch)));
    // En el teléfono no hay «hover»: al tocar una caja o una conexión, su explicación (el <title> del SVG) aparece debajo.
    // Las etiquetas de anexo (A1, A2…) de las cajas abren su anexo en el explorador de la arquitectura.
    $('#arch-fig').addEventListener('click', (ev) => {
      const link = ev.target.closest?.('a[data-annex]');
      if (link) {
        ev.preventDefault();
        location.href = `arquitectura.html#${link.dataset.annex}`;
        return;
      }
      const el = ev.target.closest?.('[data-node], [data-edge]');
      const tip = el?.querySelector(':scope > title')?.textContent;
      if (!tip) return;
      const note = $('#arch-note');
      note.textContent = tip;
      for (const a of el.querySelectorAll('a[data-annex]')) {
        const go = document.createElement('a');
        go.href = `arquitectura.html#${a.dataset.annex}`;
        go.textContent = `Ver el anexo ${a.dataset.annex.toUpperCase()}`;
        note.append(' ', go);
      }
      note.hidden = false;
    });
    showArch('simple');
    const fig = $('#arch-fig');
    // Los dos a la vez, y el catálogo solo si la vista sigue: lo que se pide después de una espera, con la persona ya en
    // otra pestaña, se contaría como un archivo que le falta a esa.
    const [src, rep] = await Promise.all([load('sources.json'), load('run-report.json')]);
    if (!fig.isConnected) return;
    const ST = { ok: ['ok', 'Directa'], archive: ['watch', 'Copia de archivo'], carried: ['watch', 'Último dato válido'], failed: ['alert', 'Falló'] };
    // «ok» incluye la copia de otro recolector (de hasta 7 días), otra dirección oficial y, en el ENFEN, el listado de
    // la publicación anterior con su comunicado ya leído (enfen_latest): nada de eso es «Directa».
    const stChip = (s) => {
      if (s.status === 'ok' && s.channel === 'previous-publication') return chip(...ST.carried);
      // Copia que n8n o el recolector del Perú conservan de una corrida anterior (relay-carried-copy): no es la
      // fuente respondiendo, aunque llegue «vía n8n».
      if (s.status === 'ok' && s.relayCarried) return chip('watch', s.upstreamDown ? 'Copia conservada (servidor sin respuesta)' : 'Copia conservada');
      if (s.status === 'ok' && CHANNEL_TAG[s.channel]) return chip('ok', CHANNEL_TAG[s.channel].replace(/^v/, 'V'));
      return chip(ST[s.status]?.[0] || 'na', ST[s.status]?.[1] || s.status);
    };
    if (src) {
      $('#sources-table').innerHTML = String(html`<div class="table-wrap"><table><thead><tr><th scope="col">Fuente</th><th scope="col">Estado</th><th scope="col">Obtenido</th><th scope="col">Frecuencia</th></tr></thead><tbody>
        ${src.sources.map((s) => html`<tr data-source="${s.id}"><th scope="row"><a href="${safeUrl(s.docs)}" rel="noopener" target="_blank">${s.product}</a><div class="muted small">${s.institution}</div></th>
        <td>${stChip(s)}${s.formatDrift ? html` <span class="tag tag-prelim">formato cambió</span>` : ''}${s.archivedAt ? html`<div class="muted small">copia del ${F.fmtDate(s.archivedAt.slice(0, 10))}</div>` : ''}</td>
        <td>${s.retrievedAt ? F.fmtDateTime(s.retrievedAt) : '—'}${archiveHref(s.archive) ? html`<div class="small"><a href="${archiveHref(s.archive)}" rel="noopener" target="_blank">${nombra(s.archive, 'copia archivada')}</a></div>` : ''}</td><td>cada ~${s.cadenceDays} días</td></tr>`)}</tbody></table></div>`);
    } else $('#sources-table').textContent = 'No disponible.';
    await paintCatalogue(load);
    if (rep) {
      const ev = rep.events.filter((e) => e.severity !== 'info');
      const SV = { warning: ['watch', 'Aviso'], error: ['alert', 'Error'], critical: ['alert', 'Crítico'] };
      $('#incidents').innerHTML = ev.length
        ? String(html`<ul class="incidents">${ev.map((e) => html`<li>${chip(SV[e.severity]?.[0] || 'na', SV[e.severity]?.[1] || e.severity)} <strong>${e.source}</strong> <span class="mono small">${e.code}</span><p>${e.message}</p></li>`)}</ul>`)
        : 'Sin avisos ni errores en esta corrida. Si una fuente no respondió y se usó una copia, lo dice su fila en la tabla de fuentes.';
    } else $('#incidents').textContent = 'No disponible.';
  },
};

// ---------------------------------------------------------------------------
// Noticias: novedades de cada fuente oficial y noticias de medios agrupadas
// ---------------------------------------------------------------------------
const NEWS_TABS = [['oficial', 'Fuentes oficiales'], ['peru', 'Perú'], ['mundo', 'Mundo']];
// Tipos de fuente: el filtro agrupa los tipos del catálogo de feeds.
const NEWS_KINDS = [['', 'Todas'], ['estado', 'Autoridades y Estado'], ['diario', 'Diarios'], ['radiotv', 'Radio y TV'], ['digital', 'Medios digitales'], ['agregador', 'Agregadores']];
const KIND_GROUP = { gobierno: 'estado', organismo: 'estado', diario: 'diario', radio: 'radiotv', tv: 'radiotv', digital: 'digital', agregador: 'agregador' };
const KIND_LABEL = { gobierno: 'Estado', organismo: 'Organismo', diario: 'Diario', radio: 'Radio', tv: 'TV', digital: 'Digital', agregador: 'Agregador' };
// Tipos de peligro (enso/news.py HAZARDS).
const HAZARD_LABEL = { lluvias: 'Lluvias', inundacion: 'Inundaciones', huaico: 'Huaicos y deslizamientos', sequia: 'Sequía', calor: 'Calor', frio: 'Frío, friaje y heladas', viento: 'Vientos', oleaje: 'Oleaje', sismo: 'Sismos y tsunamis', volcan: 'Volcanes', incendio: 'Incendios', emergencia: 'Emergencias', salud: 'Salud' };

const NEWS_KEYS = ['tab', 'tipo', 'dep', 'peligro', 'fase', 'nivel', 'edad', 'vista', 'q', 'ver'];
function newsParams() {
  const q = new URLSearchParams(location.hash.split('?')[1] || '');
  return Object.fromEntries(NEWS_KEYS.map((k) => [k, q.get(k) || '']));
}

function placeLabel(p, deps) {
  const dep = deps[p.code.slice(0, 2)] || p.department;
  return p.level === 'departamento' ? p.name : `${p.name}${dep ? ` (${dep})` : ''}`;
}

// Cómo se ubicó la nota, para el título de la etiqueta de lugar.
const PLACE_METHOD = { texto: 'según el texto', campo: 'según la fuente', coordenadas: 'por coordenadas', medio: 'por el medio regional que la publicó', correccion: 'revisada a mano', anterior: 'ubicación anterior', region: 'por las regiones que nombra el aviso (aproximada)', zonas: 'por las zonas del aviso en los mapas del SENAMHI' };
function placeTitle(p) {
  if (!p || p.confidence === undefined) return '';
  return `Ubicación ${PLACE_METHOD[p.method] || ''}${p.method === 'correccion' ? '' : ` · puntaje de la regla: ${F.fmtNumber(p.confidence, 2)} de 1`}`.replace('  ', ' ');
}
function placeTag(p, deps) {
  const approx = p.confidence !== undefined && p.confidence < 0.8 && p.method !== 'correccion';
  return html`<span class="tag tag-place${approx ? ' tag-approx' : ''}" title="${placeTitle(p)}">${raw(ICON.pin)}${approx ? '≈ ' : ''}${placeLabel(p, deps)}</span>`;
}

/** Los lugares de un aviso o de una noticia. Con un departamento elegido, los suyos van primero: así se ve por qué está en la lista. */
function placeTags(places, deps, dep) {
  const suyos = (p) => Boolean(dep) && p.code.startsWith(dep);
  return AM.tagList([...places.filter(suyos), ...places.filter((p) => !suyos(p))].map((p) => placeTag(p, deps)));
}

const hazardTags = (hazards) => AM.tagList((hazards || []).filter((h) => HAZARD_LABEL[h]).map((h) => html`<span class="tag tag-hazard">${HAZARD_LABEL[h]}</span>`));

function feedValue(it) {
  if (it.value === undefined || it.value === null) return '';
  const per = it.periodKind === 'season' ? seasonLabel(it.period) : it.periodKind === 'date' ? `semana del ${F.fmtDate(it.period)}` : F.fmtMonth(it.period);
  const ch = F.isNum(it.change) ? ` · ${F.fmtValue(it.change, it.units)} respecto del periodo anterior` : '';
  return html`<p class="feed-value"><strong>${F.fmtValue(it.value, it.units)}</strong> <span class="muted">${per}${ch}</span> ${toneChip(it.tone, it.category)}</p>`;
}

/** El texto de la fuente; antes, por qué el aviso sigue en curso o terminó (``note``, que escribe el observatorio). */
const feedText = (it) => html`${it.note ? html`<p class="feed-text">${it.note}</p>` : ''}${it.text ? html`<p class="feed-text">${it.text}</p>` : ''}`;
/** «· situación en curso»: el tipo de aviso. De uno que ya terminó no se dice: su etiqueta dice «Terminado». */
const kindText = (it) => (it.kind && !it.ended ? html` · <span class="muted">${CLASE[it.kind] || it.kind}</span>` : '');
/** Cómo se escribe la clase de un aviso; las de los demás grupos ya vienen escritas. */
const CLASE = { pronostico: 'pronóstico', 'en-curso': 'situación en curso', reporte: 'reporte' };

function officialItem(it, dep) {
  const when = it.date ? html`<time datetime="${it.date}">${F.fmtIssued(it.date, it.source)}</time>` : '';
  return html`<li class="feed-item">
    <div class="feed-meta"><span class="feed-inst">${it.institution}</span>${when ? html` · ${when}` : ''}${kindText(it)}</div>
    <h3 class="feed-title">${titulo(it, it.title)}</h3>
    ${it.group === 'alertas' ? html`<p class="feed-level">${AM.itemBadges(it, Date.now(), dep)}</p>` : ''}
    ${feedValue(it)}
    ${feedText(it)}${AM.copiesNote(it)}
    <div class="feed-tags">
      ${hazardTags(it.hazards)} ${it.geo && (it.geo.places || []).length ? placeTags(it.geo.places, {}, dep) : AM.tagList((it.where || []).map((w) => html`<span class="tag tag-place">${raw(ICON.pin)}${w}</span>`))}${it.group === 'alertas' ? AM.fineTags(it) : ''}
      ${it.level ? chip(it.level, LEVEL_TXT[it.level] && it.level !== 'ok' ? `Alerta ${LEVEL_TXT[it.level].toLowerCase()}` : undefined) : ''}
      ${it.stale ? html`<span class="tag tag-prelim">vencido</span>` : ''}
      ${it.newerListed ? html`<span class="tag tag-prelim">hay un comunicado más reciente (${it.newerListed}) sin leer</span>` : ''}
      ${it.next ? html`<span class="tag">próximo: ${F.fmtDate(it.next)}</span>` : ''}
      ${channelTag(it.channel)}
    </div>
    ${sourceLinks(enlaces(it).pagina, it.archive, { liveLabel: nombrePagina(it, 'Fuente en vivo'), when: it.retrievedAt, snapshot: it.snapshot, datos: enlaces(it).datos })}</li>`;
}

// Por dónde llegó un dato que no vino directo de la fuente.
// «mirror» es cualquier otra URL de la misma fuente (el mismo archivo por https, la página de la propia
// institución o la réplica de la DHN), no una copia: no entra en «Leídas de una copia».
const CHANNEL_TAG = { 'relay-peru': 'vía recolector en el Perú', 'relay-n8n': 'vía n8n', 'relay-manual': 'subido a mano (consola de documentos)', archive: 'vía Internet Archive', 'archive-fresh': 'vía Internet Archive', mirror: 'vía otra dirección oficial' };
const CHANNEL_SHORT = { seed: 'copia incluida en el sitio', 'relay-peru': 'recolector en el Perú', 'relay-n8n': 'n8n', 'relay-manual': 'subido a mano', mirror: 'otra dirección oficial', archive: 'Internet Archive', 'archive-fresh': 'Internet Archive' };
function channelTag(ch) {
  return CHANNEL_TAG[ch] ? html`<span class="tag">${CHANNEL_TAG[ch]}</span>` : '';
}

// Sin avisos no quiere decir sin peligro: se dice qué fuentes de alertas no respondieron y cuáles se
// leyeron de una copia de otro recolector (con su fecha: una copia de ayer no trae los avisos de hoy).
function alertSources(g) {
  const src = g.sources || [];
  if (!src.length) return '';
  const down = src.filter((s) => !s.ok);
  const copies = src.filter((s) => s.ok && (CHANNEL_SHORT[s.channel] || s.copyFrom));
  const link = (s) => (enlaces(s).pagina ? html`<a href="${safeUrl(enlaces(s).pagina)}" rel="noopener" target="_blank">${s.name}</a>` : s.name);
  const links = (list) => list.map((s, i) => html`${i ? ', ' : ''}${link(s)}`);
  const como = (s) => [deQuien(s), CHANNEL_SHORT[s.channel], s.channel && s.copyAt ? `copia del ${F.fmtDateTime(s.copyAt).replace(' (hora de Lima)', '')}` : ''].filter(Boolean).join(', ');
  const via = (list) => list.map((s, i) => html`${i ? ', ' : ''}${link(s)} (${como(s)})`);
  // Ninguna leída: los avisos que haya son los últimos conocidos, no los de hoy.
  const empty = down.length === src.length
    ? html`<p class="notice notice-alert">${g.items.length ? 'Ninguna fuente de alertas se leyó en esta actualización: los avisos de abajo son los últimos conocidos y pueden faltar los más recientes. Consulte directamente a las instituciones.' : 'Ninguna fuente de alertas respondió en esta actualización: consulte directamente a las instituciones.'}</p>`
    : g.items.length ? '' : html`<p>Las fuentes consultadas no publicaron avisos en los últimos 7 días.</p>`;
  return html`${empty}<p class="alert-sources muted small">${src.length - down.length} de ${src.length} fuentes de alertas respondieron en esta actualización.${down.length && down.length < src.length ? html` <strong>Sin respuesta:</strong> ${links(down)}. Sus avisos pueden faltar aquí; consulte la fuente.` : ''}${copies.length ? html` <strong>Leídas de una copia:</strong> ${via(copies)}; los avisos posteriores a la copia pueden faltar.` : ''}</p>`;
}

/** Cuándo salió una noticia: la fecha de su nota más reciente, que es la que ordena la lista; si empezó otro día, también
 * desde cuándo. Antes decía solo la primera, y la lista parecía desordenada (27, 14, 13 y 14 de diciembre). */
function clusterWhen(c) {
  const ultima = c.last || c.first;
  const dias = [c.first, ultima].map((t) => F.fmtDateTime(t).replace(/(,| a las)? \d{1,2}:\d{2}.*$/, ''));
  return html`<time datetime="${ultima}">${F.fmtDateTime(ultima).replace(' (hora de Lima)', '')}</time>${!c.first || dias[0] === dias[1] ? '' : html` <span class="muted">(desde el ${dias[0]})</span>`}`;
}

/** Si un feed contestó y si trae algo nuevo. */
function feedChip(f) {
  if (f.skipped) return chip('na', f.skipped === 'robots' ? 'Omitido (robots.txt)' : 'Omitido');
  if (!f.ok) return chip('alert', 'No responde');
  return f.active ? chip('ok', 'Activo') : chip('watch', 'Sin novedades');
}
const feedDonde = (f, deps) => (f.region !== 'peru' ? 'Mundo' : deps[f.department] || 'Perú');
const feedDia = (t) => (t ? F.fmtDate(t.slice(0, 10)) : '—');

/** El estado de cada feed en esta publicación. */
const feedsTable = (feeds, deps) => String(html`<div class="table-wrap"><table><thead><tr><th scope="col">Feed</th><th scope="col">Estado</th><th scope="col">Entradas</th><th scope="col">Más reciente</th></tr></thead><tbody>
      ${feeds.feeds.map((f) => html`<tr><th scope="row">${tituloYDatos(feedPage(f), f.name)}<div class="muted small">${feedDonde(f, deps)} · ${KIND_LABEL[f.kind] || 'Diario'}${f.repairs?.length ? ` · reparado: ${f.repairs.join(', ')}` : ''}</div></th>
      <td>${feedChip(f)}${f.error ? html`<div class="muted small">${f.error}</div>` : ''}${f.carried ? html`<div class="muted small">${f.skipped ? 'Corrida' : 'Lectura'} del ${F.fmtDateTime(f.checkedAt)}: este feed se lee una vez al día.</div>` : ''}</td>
      <td>${f.items} (${f.relevant} sobre El Niño)</td><td>${feedDia(f.latest)}</td></tr>`)}</tbody></table></div>
      <p class="muted small">${feeds.history.items} notas guardadas desde ${feedDia(feeds.history.since)}; ${feeds.history.added} nuevas en esta corrida.</p>
      ${feeds.carriedFrom ? html`<p class="muted small">Esta corrida no pudo leer los feeds: el estado y las noticias son los de la publicación del ${F.fmtDateTime(feeds.carriedFrom)}.</p>` : ''}`);

/** Un feed de la tabla de estado: su página (``page``) y, si lo que se lee son datos, el archivo. */
const feedPage = (f) => (esDato(f.url) ? { url: f.page || f.url, dataUrl: f.url, name: f.name } : f);

// Las notas agrupadas: las que trae el archivo, y dónde están las demás.
function clusterLinks(c) {
  const faltan = c.count - c.links.length;
  if (c.links.length < 2) return '';
  return html`<details class="feed-more"><summary>${faltan > 0 ? `Ver ${c.links.length} de las ${c.count} notas` : `Ver las ${c.links.length} notas`}</summary><ul>${c.links.map((l) => html`<li>${tituloYDatos(l, l.title)} <span class="muted small">${l.outlet}${l.kind ? ` (${(KIND_LABEL[l.kind] || l.kind).toLowerCase()})` : ''}${l.published ? ` · ${F.fmtDate(l.published.slice(0, 10))}` : ''}</span>${archiveHref(l.archive) ? html` <a class="small" href="${archiveHref(l.archive)}" rel="noopener" target="_blank">copia</a>` : ''}</li>`)}</ul>${faltan > 0 ? html`<p class="small muted">Las otras ${faltan} están en el <a href="${DATA}news/items.csv" download>histórico de noticias (CSV)</a>.</p>` : ''}</details>`;
}

function clusterItem(c, deps = {}, dep = '') {
  const nota = c.links[0];
  return html`<li class="feed-item">
    <div class="feed-meta">${clusterWhen(c)} · <span class="feed-inst">${c.outlets.slice(0, 3).join(', ')}${c.outlets.length > 3 ? ` y ${c.outlets.length - 3} más` : ''}</span></div>
    <h3 class="feed-title">${titulo(nota, c.title)}</h3>
    ${c.summary ? html`<p class="feed-text">${c.summary}</p>` : ''}
    <div class="feed-tags"><span class="tag">${c.relevance === 'enso' ? 'El Niño / La Niña' : 'Impactos y peligros'}</span> ${hazardTags((c.hazards || []).filter((h) => h !== 'enso'))}${c.count > 1 ? html` <span class="tag">${c.count} notas similares</span>` : ''}${(c.kinds || []).map((k) => html` <span class="tag tag-kind tag-${KIND_GROUP[k] || 'diario'}">${KIND_LABEL[k] || k}</span>`)} ${placeTags(c.places || [], deps, dep)}</div>
    ${sourceLinks(enlaces(nota).pagina, nota.archive, { liveLabel: nombrePagina(nota, 'Nota original'), snapshot: nota.snapshot, datos: enlaces(nota).datos })}
    ${clusterLinks(c)}
  </li>`;
}

/** Los parámetros de la dirección, validados: un valor desconocido no deja la lista vacía sin explicación. ``ver`` (de
 * dónde se llegó) no se guarda: al cambiar un filtro, la dirección ya no lleva de vuelta al mapa. */
function valida({ ver, ...p }) {
  const de = (v, ok) => (ok ? v : '');
  const tab = NEWS_TABS.some(([k]) => k === p.tab) ? p.tab : 'oficial';
  return { ...p, tab, tipo: de(p.tipo, NEWS_KINDS.some(([k]) => k === p.tipo)), peligro: de(p.peligro, p.peligro === 'enso' || Object.hasOwn(HAZARD_LABEL, p.peligro)),
    ...AM.readFilter({ ...p, dep: de(p.dep, tab !== 'mundo') }) };
}

/** Los avisos que pide el filtro del mapa, en el orden en que se leen: primero los vigentes de nivel más alto. */
const avisosDe = (g, f) => AM.orderItems(AM.filterItems(g.items, f), f);
const textoAvisos = (feed, f) => String(html`${avisosDe(feed.groups.find((g) => g.id === 'alertas'), f).map((it) => officialItem(it, f.dep))}`);

/** Un grupo de fuentes oficiales: su título, qué fuentes contestaron y el sitio de su lista. */
function grupoHtml(g, items, f) {
  const cortada = g.id === 'alertas' && AM.isFiltered(f);
  return html`<section class="card" id="fg-${g.id}-list" aria-labelledby="fg-${g.id}"><h2 id="fg-${g.id}">${g.label}</h2>${alertSources(g)}
    ${cortada ? html`<p class="notice notice-info amap-filtered">${raw(ICON.pin)}<span><strong>${items.length}</strong> de ${g.items.length} avisos según el filtro del mapa. <button type="button" class="linkish" data-clear-map>Quitar filtros</button></span></p>` : ''}
    ${cortada && !items.length ? html`<p class="muted">Ningún aviso con este filtro.</p>` : ''}<div data-lista="${g.id}"></div></section>`;
}

/** Pinta las novedades oficiales en ``body`` y devuelve la lista de avisos: sus ``items``, la ``lista`` (lib/lista-larga.js) y
 * su ``texto``, para saber después si algo cambió con la hora. ``primeras``: cuántos avisos mostrar. */
function ponOficiales(body, feed, f, primeras) {
  if (!feed) { body.innerHTML = '<p class="card">No disponible en esta publicación.</p>'; return null; }
  const grupos = feed.groups.map((g) => ({ g, items: g.id === 'alertas' ? avisosDe(g, f) : g.items }));
  body.innerHTML = String(html`${grupos.map(({ g, items }) => grupoHtml(g, items, f))}`);
  // También la lista vacía se compara: un aviso que empieza a medianoche la llena sin que nadie toque nada.
  let avisos = { items: [], lista: null, texto: textoAvisos(feed, f) };
  for (const { g, items } of grupos.filter((x) => x.items.length)) {
    const el = $(`[data-lista="${g.id}"]`, body);
    if (g.id !== 'alertas') { ponerLista(el, { items, fila: (it) => officialItem(it), nombre: ['novedad', 'novedades'] }); continue; }
    const lista = ponerLista(el, { items, primeras, fila: (it) => officialItem(it, f.dep), nombre: ['aviso', 'avisos'], cola: AM.isFiltered(f) ? ' con este filtro' : '',
      quedan: (resto) => AM.itemsLeft(resto, f) });
    avisos = { ...avisos, items, lista };
  }
  return avisos;
}

/** Los filtros de las noticias. Cada uno mira la lista completa, no solo lo que se ve. */
const NEWS_FILTERS = {
  tipo: (c, v) => (c.kinds || ['diario']).some((k) => KIND_GROUP[k] === v),
  dep: (c, v) => (c.departments || []).includes(v),
  edad: (c, v) => Date.now() - Date.parse(c.last || c.first) <= Number(v) * 36e5,
  peligro: (c, v) => (v === 'enso' && c.relevance === 'enso') || (c.hazards || []).includes(v),
  q: (c, v) => fold([c.title, c.summary, ...c.outlets, ...c.links.map((l) => l.title), ...(c.places || []).map((p) => p.name)].join(' ')).includes(fold(v)),
};
/** Las noticias que pasan los filtros de ``p``; ``menos``: el que no se aplica (para contar sus opciones). */
const pasan = (lista, p, menos) => lista.filter((c) => Object.keys(NEWS_FILTERS).every((k) => k === menos || !p[k] || NEWS_FILTERS[k](c, p[k])));

function newsFilters(region, p, deps) {
  const de = { tipo: pasan(region, p, 'tipo'), dep: pasan(region, p, 'dep'), peligro: pasan(region, p, 'peligro') };
  const n = (k, v) => (v ? de[k].filter((c) => NEWS_FILTERS[k](c, v)) : de[k]).length;
  const hazOpts = [['enso', 'El Niño / La Niña'], ...Object.entries(HAZARD_LABEL)].map(([h, l]) => [h, l, n('peligro', h)]).filter(([h, , c]) => c || h === p.peligro);
  const depOpts = Object.keys(deps).sort((a, b) => deps[a].localeCompare(deps[b], 'es'));
  return html`<div class="news-filters">
    <div class="kind-chips" role="group" aria-label="Tipo de fuente">${NEWS_KINDS.map(([k, l]) => html`<button type="button" class="kind-chip" data-kind="${k}" aria-pressed="${String(k === p.tipo)}">${l} <span class="muted">${n('tipo', k)}</span></button>`)}</div>
    ${p.tab === 'peru' ? html`<label class="dep-select"><span>Departamento</span><select id="news-dep" data-filtro="dep"><option value="">Todo el Perú (${n('dep', '')})</option>${depOpts.map((d) => html`<option value="${d}" ${d === p.dep ? 'selected' : ''}>${deps[d]} (${n('dep', d)})</option>`)}</select></label>` : ''}
    <label class="dep-select"><span>Peligro</span><select id="news-haz" data-filtro="peligro"><option value="">Todos (${n('peligro', '')})</option>${hazOpts.map(([h, l, c]) => html`<option value="${h}" ${h === p.peligro ? 'selected' : ''}>${l} (${c})</option>`)}</select></label>
    <label class="dep-select"><span>Buscar</span><input id="news-q" class="input" type="search" data-filtro="q" autocomplete="off" enterkeyhint="search" placeholder="Una palabra o un lugar" value="${p.q}"></label>
  </div>`;
}

/** De qué son las noticias que se ven: «del Perú en Piura sobre lluvias con «puente»». */
function newsWhat(p, deps) {
  const haz = p.peligro === 'enso' ? 'El Niño / La Niña' : HAZARD_LABEL[p.peligro];
  return [p.tab === 'peru' ? 'del Perú' : 'del mundo', p.dep ? `en ${deps[p.dep]}` : '', haz ? `sobre ${p.peligro === 'enso' ? haz : haz.toLowerCase()}` : '', p.q ? `con «${p.q}»` : ''].filter(Boolean).join(' ');
}

/** Pinta los filtros y la lista. Mientras se escribe en el buscador, su campo no se toca: el teclado del teléfono perdería
 * la palabra a medias. */
function ponPartes(body, partes) {
  const q = $('#news-q', body);
  if (!q || q !== document.activeElement) { body.innerHTML = String(partes); return; }
  const nuevo = document.createElement('div');
  nuevo.innerHTML = String(partes);
  for (const s of ['.kind-chips', '#news-dep', '#news-haz']) if ($(s, nuevo)) $(s, body).replaceChildren(...$(s, nuevo).childNodes);
  $('section', body).replaceWith($('section', nuevo));
}

function ponNoticias(body, clusters, p, deps) {
  const region = (clusters.clusters || []).filter((c) => c.region === p.tab);
  const items = pasan(region, p).sort((a, b) => Date.parse(b.last || b.first) - Date.parse(a.last || a.first));
  const what = newsWhat(p, deps);
  ponPartes(body, html`${newsFilters(region, p, deps)}<section class="card" aria-label="Noticias ${what}">${items.length ? html`<div data-lista="noticias"></div>` : html`<p class="muted">No hay noticias ${what} con este filtro en los últimos ${clusters.days} días.</p>`}</section>`);
  if (items.length) ponerLista($('[data-lista]', body), { items, fila: (c) => clusterItem(c, deps, p.dep), nombre: ['noticia', 'noticias'], cola: ` ${what} en los últimos ${clusters.days} días` });
  $('#news-live').textContent = `${items.length} ${items.length === 1 ? 'noticia' : 'noticias'} ${what}`;
}

/** Los controles de la lista. Un solo oyente por gesto: la lista se redibuja con cada filtro y con cada tanda. */
function wireNews(body, cur, cambia, alDetalle) {
  body.addEventListener('click', (e) => {
    const kind = e.target.closest('[data-kind]');
    if (kind) cambia({ tipo: kind.dataset.kind });
    else if (e.target.closest('[data-clear-map]')) cambia({ dep: '', fase: '', nivel: '', edad: '' });
    else if (cur().tab === 'oficial' && e.target.closest('.feed a')) alDetalle();
  });
  const lee = (campo) => { const k = campo.dataset.filtro, v = campo.value.trim(); if (campo.isConnected && k && v !== cur()[k]) cambia({ [k]: v }); };
  body.addEventListener('change', (e) => lee(e.target));
  let reloj = 0;
  body.addEventListener('input', (e) => { if (e.target.id === 'news-q') { clearTimeout(reloj); reloj = setTimeout(lee, 300, e.target); } });
}

/** Lo que tapa la cabecera que queda fija al bajar: en un teléfono, solo la fila del menú (``top`` negativo). */
function cabeceraFija() {
  const h = $('.site-header');
  return h ? h.offsetHeight + (Number.parseFloat(getComputedStyle(h).top) || 0) : 0;
}
/** Lleva ``el`` a lo alto de la ventana, debajo de esa cabecera. */
const alTope = (el) => window.scrollBy({ top: el.getBoundingClientRect().top - cabeceraFija() - 10, behavior: 'instant' });

/** «#/noticias?ver=mapa», el enlace «Ver el mapa de alertas» de las demás vistas: lleva la página al mapa. Antes abría
 * la vista por el comienzo, y en un teléfono el mapa quedaba a más de una pantalla (1414 px). Lo mantiene a la vista
 * mientras la página termina de armarse; si la persona ya se movió, no la mueve. */
function llevaAlMapa() {
  const ctl = new AbortController();
  let vez = 0;
  const alinea = () => {
    const h = $('#amap-h');
    if (!h) return;
    if (!vez) { h.tabIndex = -1; h.focus({ preventScroll: true }); setTimeout(() => ctl.abort(), 3000); }
    vez += 1;
    alTope(desdeDonde(h, $('#alert-map .amap-svg')));
  };
  const ojo = new ResizeObserver(alinea);
  ojo.observe($('#main'));
  ctl.signal.addEventListener('abort', () => ojo.disconnect());
  for (const [obj, t] of [[document, 'wheel'], [document, 'touchstart'], [document, 'keydown'], [document, 'pointerdown'], [window, 'hashchange']]) obj.addEventListener(t, () => ctl.abort(), { signal: ctl.signal, passive: true });
}

/** Desde el título, si así se ve la mayor parte del mapa; en un teléfono la cabecera es larga y se va al dibujo. */
function desdeDonde(h, svg) {
  if (!svg) return h;
  const libre = innerHeight - cabeceraFija();
  const r = svg.getBoundingClientRect();
  return r.top - h.getBoundingClientRect().top + 0.6 * r.height <= libre ? h : svg;
}
const noPress = (clusters) => (clusters === undefined ? '<p class="card" role="status">Cargando las noticias de los medios…</p>'
  : '<p class="card">Las noticias no están disponibles en esta publicación.</p>');

VIEWS.noticias = {
  title: 'Noticias',
  render() {
    const { tab } = newsParams();
    const cur = NEWS_TABS.some(([k]) => k === tab) ? tab : 'oficial';
    return html`
      <div class="page-head"><div class="eyebrow">Novedades</div><h1>Noticias y novedades</h1>
        <p>Lo último que publicó cada fuente oficial y las noticias sobre El Niño y sus impactos en el Perú y el mundo: autoridades, diarios, radios y medios regionales. Cuando varios medios cuentan lo mismo se agrupan en una sola entrada con el enlace a cada uno, y cada noticia se ubica en su departamento, provincia o distrito.</p>
        <p class="small" data-tour-id="news-team-csv">${raw(ICON.download)} <a href="${DATA}news/eventos-noticias.csv" download>Descargar las noticias en el esquema del equipo de prevención (CSV)</a></p></div>
      ${freshnessPanel('noticias')}
      <div id="alert-map" class="amap-slot"></div>
      <div class="seg" role="tablist" aria-label="Tipo de novedades" data-tour-id="news-tabs">${NEWS_TABS.map(([k, l]) => html`<button type="button" role="tab" data-tab="${k}" aria-selected="${String(k === cur)}">${l}</button>`)}</div>
      <p id="news-live" class="visually-hidden" aria-live="polite"></p>
      <div id="news-body" class="news-body"><div class="skeleton"></div></div>
      <section class="card" aria-labelledby="nd-h" data-tour-id="news-downloads"><h2 id="nd-h">Descargas y estado de los feeds</h2>
        <p class="muted small">Cada corrida agrega las notas nuevas al histórico y no reescribe las anteriores. Una nota sale de ahí solo si se retira a pedido de la persona que nombra. Solo se guarda lo que cada medio publica en su feed (titular, resumen, fecha y enlace).</p>
        <ul class="link-list cols">
          <li><a href="${DATA}news/items.csv" download>Histórico de noticias (CSV)</a></li>
          <li><a href="${DATA}news/eventos-noticias.csv" download>Noticias en el esquema del equipo de prevención (CSV)</a> <span class="muted small">Una fila por nota y UBIGEO, con las columnas del tablero: Date, DangerType, Ubicacion, Distrito, Provincia, Departamento, Descripción, DuraciónEvento, Ubigeo, TipoEvento, Fuente, Latitud, Longitud, y los metadatos de la nota. Lea Ubigeo como texto.</span></li>
          <li><a href="${DATA}news/items.jsonl" download>Histórico de noticias (JSON Lines)</a></li>
          <li><a href="${DATA}news/clusters.json">Noticias agrupadas de los últimos 14 días (JSON)</a></li>
          <li><a href="${DATA}feed.json">Novedades de las fuentes oficiales (JSON)</a></li>
          <li><a href="${DATA}news/feeds.json">Estado de cada feed (JSON)</a></li>
        </ul>
        <details id="feeds-status"><summary>Estado de los feeds en esta publicación</summary><div class="feeds-table"></div></details>
      </section>`;
  },
  async after() {
    const body = $('#news-body');
    const owner = routeOwner('noticias'); // E26: la dirección que vio esta vista al pintarse
    const hasNews = Boolean(S.dash.news);
    // Los avisos oficiales no esperan a las noticias de los medios (``clusters`` sin definir: están en camino).
    let clusters, shown = false, deps = AM.DEP_NAMES;
    const press = Promise.resolve(hasNews ? load('news/clusters.json') : null).then((got) => {
      clusters = got;
      deps = clusters?.departmentNames || deps;
      // Quien ya mira «Perú» o «Mundo» las ve al llegar. Solo la lista: redibujar el mapa cerraba lo abierto y quitaba el foco.
      if (!shown || !body.isConnected || cur.tab === 'oficial') return;
      const hold = holdBelow(body);
      redibuja(body, () => pinta());
      viewReady(); // la versión B recorta la lista: después de medir, lo que se lee se movía media pantalla
      hold();
    });
    const status = hasNews ? load('news/feeds.json') : null; // solo para la tabla del final: la lista no lo espera
    const feed = await load('feed.json');
    if (!body.isConnected) return; // la persona ya se fue: sus pestañas son las de la vista nueva, que tiene su propia dirección
    let cur = newsParams();
    let map = null;
    let avisos = null;  // la lista de avisos oficiales que se ve (ponOficiales)
    // Llega tras cargar el feed: si la persona ya se fue o siguió otro enlace, no se escribe sobre él (E26).
    // La pestaña por defecto no se anota: no es un filtro.
    // La vista es la que se acaba de elegir o la que anotó el mapa, que pudo llegar después de pintar la lista: con la de ``p``,
    // un filtro la quitaba.
    const setUrl = (p, vista = newsParams().vista) => owner.replace(new URLSearchParams(Object.entries({ ...p, vista }).filter(([k, v]) => v && !(k === 'tab' && v === 'oficial'))));
    const cambia = (partial) => { const n = valida({ ...cur, ...partial }); setUrl(n, partial.vista); show(n); };
    const pinta = (primeras) => {
      avisos = null;
      if (cur.tab === 'oficial') avisos = ponOficiales(body, feed, AM.readFilter(cur), primeras);
      else if (clusters) ponNoticias(body, clusters, cur, deps);
      else body.innerHTML = noPress(clusters);
    };
    const show = (p) => {
      cur = valida(p);
      shown = true;
      map?.update();
      $$('[data-tab]').forEach((b) => b.setAttribute('aria-selected', String(b.dataset.tab === cur.tab)));
      // La lista se redibuja: el foco queda en el mismo filtro o, si ya no está («Quitar filtros»), en el título.
      redibuja(body, () => pinta(), { caidas: ['#fg-alertas'] });
    };
    // El mapa se repasa solo cada 5 minutos, y la lista con él: un aviso «Próximo» al abrir ya está vigente a
    // medianoche. Si nada cambió, no se toca.
    const repasa = () => {
      if (cur.tab === 'oficial' && avisos && avisos.texto !== textoAvisos(feed, AM.readFilter(cur))) redibuja(body, () => pinta(avisos.lista?.vistas()));
    };
    // Una barra de la cronología es un aviso: se va a ese aviso en la lista, aunque todavía no esté entre los que se ven.
    const verAviso = (id) => {
      if (cur.tab !== 'oficial') cambia({ tab: 'oficial' });
      const i = avisos ? avisos.items.findIndex((it) => it.id === id) : -1;
      if (i < 0) return;
      const li = avisos.lista.verHasta(i);
      $$('.feed-item.senalado', body).forEach((x) => x.classList.remove('senalado'));
      li.classList.add('senalado');
      enfoca(li, { preventScroll: true });
      alTope(li);
    };
    wireNews(body, () => cur, cambia, () => map?.markDetail());
    $$('[data-tab]').forEach((b) => b.addEventListener('click', () => cambia({ tab: b.dataset.tab })));
    if (cur.ver === 'mapa') llevaAlMapa();
    if (feed) {
      const slot = $('#alert-map');
      const mounted = AM.mountAlertMap(slot, {
        feed,
        getFilter: () => cur,
        onFilter: (partial) => cambia({ ...partial, tab: cur.tab === 'mundo' ? 'oficial' : cur.tab }),
        onAviso: verAviso,
        onHora: repasa,
      }).then((m) => {
        map = m;
        if (!m) slot.innerHTML = '';
      }, (e) => {
        console.error(e);
        const hold = holdBelow(slot);
        slot.innerHTML = String(AM.NO_MAP);
        hold();
      });
      // La lista de avisos oficiales no depende de los archivos del mapa: si alguno se queda colgado, sale igual.
      if (!await espera(mounted)) slot.innerHTML = '<p class="muted" role="status">Cargando el mapa de alertas…</p>';
    }
    if (!shown) show(newsParams()); // si ya eligió una pestaña mientras tanto, la lista está pintada
    const [feeds] = await Promise.all([status, press]);
    if (!body.isConnected) return; // la persona ya se fue
    $('#feeds-status .feeds-table').innerHTML = feeds ? feedsTable(feeds, deps) : 'No disponible.';
  },
};

// Resultados de las versiones y las vistas de los mapas (no está en el menú: es para el equipo).
VIEWS.variantes = {
  title: 'Versiones de los mapas',
  render: () => html`<div class="page-head"><div class="eyebrow">Analítica anónima</div><h1>Versiones de los mapas</h1>
    <p>Qué versión del mapa de alertas y qué vista de los mapas de Noticias y de la memoria ve la gente, cuál usa y cuál deja como predeterminada.</p></div>
    <section class="card" aria-labelledby="ab-h"><div class="section-head"><h2 id="ab-h">Resultados</h2>
      <div class="seg" role="group" aria-label="Periodo">${[['7', '7 días'], ['30', '30 días'], ['90', '90 días']].map(([k, l]) => html`<button type="button" data-days="${k}" aria-pressed="${String(k === '30')}">${l}</button>`)}</div></div>
      <div id="ab-stats"><div class="skeleton"></div></div></section>`,
  async after() {
    const load = async (d) => {
      $$('[data-days]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.days === d)));
      $('#ab-stats').innerHTML = String(AM.statsHtml(await abStats(Number(d))));
    };
    $$('[data-days]').forEach((b) => b.addEventListener('click', () => load(b.dataset.days)));
    await load('30');
  },
};

VIEWS.asistente = { title: 'Asistente', render: () => assistantView.render(), after: () => assistantView.after(S, load) };

// ---------------------------------------------------------------------------
// Estructura, navegación y arranque
// ---------------------------------------------------------------------------
// Las pestañas y su agrupación en la versión B están en sitio.js (NAV, GROUPS).

const esVista = (n) => Object.prototype.hasOwnProperty.call(VIEWS, n);

let rendering = 0;
let shown = null; // el nombre de la vista pintada (null antes de la primera)
// Los archivos que no son de la publicación (lib/archivo.js) avisan igual que ``load``: solo a la vista que los pidió.
alFaltar((path) => {
  const my = rendering;
  return () => { if (my === rendering) { S.failed.add(path); renderBanner(); } };
});

const tomar = () => (shown === null ? null : LUGAR.tomaLugar($('#main')));

/** Pinta ``name`` en la página. Lo de siempre al cambiar de vista, menos adónde mirar: eso lo decide ``render``. */
function paint(name, view, main) {
  if (S.failed.size) { S.failed.clear(); renderBanner(); }
  if (shown !== null) LUGAR.conserva(main, shown);
  main.innerHTML = String(view.render());
  LUGAR.reponeVisita(main, name);
  shown = name;
  viewReady(); // la versión B pliega antes de que lleguen los gráficos: sin salto de la página
  // La cabecera ya está: lo que se le agrega (el botón del recorrido) entra ahora y no cuando llegan los datos de la
  // vista, segundos después, empujando todo hacia abajo (CLS 0,14 en Mapa y 0,24 en Noticias en un celular lento).
  document.dispatchEvent(new CustomEvent('view:painted', { detail: name }));
  document.title = `${view.title} · ${SITE.name}`;
}

/** Adónde mira la persona tras pintar. Una pestaña nueva: arriba y con el foco en su contenido. Las demás veces, el
 * lugar donde estaba, que se sostiene mientras llegan los datos. La primera vista de la visita no mueve el foco. */
function land(how, place, main) {
  const top = how === 'nueva' || !place;
  if (how !== 'abre' && (top || document.activeElement === document.body)) main.focus({ preventScroll: true });
  if (!top) return LUGAR.sostiene(main, place, { firme: how !== 'estado' });
  LUGAR.sueltaTodo();
  if (how !== 'abre') window.scrollTo(0, 0);
  return null;
}

/**
 * Pinta la vista de la dirección. ``how`` dice por qué:
 *   abre     la primera vista de la visita (con ``place`` si recargó o volvió de otro sitio)
 *   nueva    otra pestaña
 *   vuelve   Atrás o Adelante: ``place`` es donde estaba
 *   estado   otro estado de la misma pestaña (otro lugar en Mi zona): se queda donde está
 *   repinta  la misma dirección otra vez (Reintentar, otra forma del mapa): vuelve todo, también lo escrito
 */
async function render(how = 'repinta', place = tomar()) {
  const { vista: name = shown || '' } = RUTA.leeDireccion(location.hash, esVista);
  const view = VIEWS[name];
  const main = $('#main');
  const my = ++rendering;
  // Sin la publicación todavía no hay vista que pintar, pero la pestaña que se pidió ya se marca: con mala red el menú
  // decía «Resumen» varios segundos en la dirección de otra.
  if (!S.dash) { markTab(name); return; }
  enterView(name, { misma: name === shown });
  paint(name, view, main);
  const hold = land(how, place, main);
  // Si la persona ya se fue a otra sección, lo que falle al terminar esta (un gráfico que ya no está) no es un error.
  try { if (view.after) await view.after(); } catch (e) { if (my === rendering) console.error(e); }
  // Una vista que la persona ya dejó no anuncia que está lista: el tutorial, que espera «view:ready» para seguir,
  // creería que ya llegó la pestaña nueva y buscaría su contenido en la anterior.
  finish(name, hold, how, my !== rendering);
}

/** La vista terminó de pintarse: se anuncia y se deja de sostener el lugar de la persona. */
function finish(name, hold, how, dejada) {
  if (dejada) { hold?.descarta(); return; }
  viewReady();
  hold?.termina({ misma: how !== 'estado' });
  document.dispatchEvent(new CustomEvent('view:ready', { detail: name }));
}

/** Otro estado de la pestaña que ya se ve. Si la vista sabe cambiar sin pintarse de nuevo (``cambia``), solo cambia
 * eso; si no, se pinta otra vez y la persona sigue donde estaba. */
function changeState(place, how) {
  if (!VIEWS[shown]?.cambia?.()) return render(how, place); // sin la publicación todavía no hay vista pintada
  LUGAR.sostiene($('#main'), place, { firme: how === 'vuelve' }).termina({ misma: false });
  document.dispatchEvent(new CustomEvent('view:ready', { detail: shown }));
  return null;
}

/** La misma pestaña desde el menú: su principio, sin perder lo que la persona escribió. */
function toTop() {
  $('#main').focus({ preventScroll: true });
  return { ...tomar(), y: 0, ancla: null, foco: null };
}

let byMenu = false; // el último enlace tocado está en el menú o en el pie, no en la vista

/** «#una-parte» escrita en la dirección: se muestra esa parte y la barra vuelve a decir la pestaña. */
function onAnchor(id, before) {
  RUTA.parte(tomar, before);
  const el = document.getElementById(id);
  if (el) RUTA.muestra(el);
}

/** Cambió la dirección. Ver lib/ruta.js: otra pestaña, otro estado de esta o una parte de la página. */
function onAddress(e) {
  const fromMenu = byMenu;
  byMenu = false;
  const to = RUTA.leeDireccion(location.hash, esVista);
  if (S.dash && to.parte) { onAnchor(to.parte, new URL(e.oldURL).hash); return; }
  const here = tomar();
  const back = RUTA.llega(() => here);
  if (!S.dash) { render('abre', null); return; }
  sayUnknown(to.falta);
  if (to.vista !== shown) render(back ? 'vuelve' : 'nueva', back);
  else if (back) changeState(back, 'vuelve');
  else changeState(fromMenu ? toTop() : here, 'estado');
}

/** Un enlace viejo o mal copiado abría el Resumen sin decir nada, como si fuera lo pedido. */
function sayUnknown(name = '') {
  if (S.unknown === name) return;
  S.unknown = name;
  renderBanner();
}

/** Un toque en un enlace de la propia página. Los de una parte («#bol-privacy») no cambian la dirección. */
function onLink(e) {
  const a = RUTA.enlaceInterno(e);
  if (!a) return;
  const href = a.getAttribute('href');
  const to = RUTA.leeDireccion(href, esVista);
  if (to.parte) { e.preventDefault(); goTo(to.parte); return; }
  byMenu = !a.closest('#main');
  if (href !== location.hash) return;
  // La misma dirección no dispara nada: el menú lleva al principio de la pestaña; un enlace de la vista la rehace.
  e.preventDefault();
  changeState(byMenu ? toTop() : tomar(), 'estado');
  byMenu = false;
}

/** Va a una parte de la página. Saltar al contenido no deja un paso en el historial; lo demás sí: Atrás vuelve. */
function goTo(id) {
  const el = document.getElementById(id);
  if (!el) { waitFor(id); return; }
  if (id !== 'main') RUTA.paso(tomar);
  LUGAR.sueltaTodo();
  RUTA.muestra(el);
}

/** La parte todavía no se dibuja (la vista espera sus datos): se va a ella cuando la vista está lista. */
function waitFor(id) {
  document.addEventListener('view:ready', () => {
    const el = document.getElementById(id);
    if (el) { LUGAR.sueltaTodo(); RUTA.muestra(el); }
  }, { once: true });
}

/** Atrás desde una parte de la página: lo pintado es lo mismo, solo se vuelve al lugar. */
function onPop() {
  if (!S.dash || !RUTA.mismaPagina()) return;
  const place = RUTA.llega(tomar);
  if (place) LUGAR.sostiene($('#main'), place).termina();
}

/** Al abrir con «#bol-sub» (un enlace copiado o abierto en otra ventana): la pestaña de esa parte, y después la parte. */
function openAnchor() {
  const { parte } = RUTA.leeDireccion(location.hash, esVista);
  if (!parte) return;
  RUTA.corrige(`#/${RUTA.pestanaDe(parte)}`);
  waitFor(parte);
}

/** Horas desde que se generó la publicación que muestra la página. */
const pubAgeHours = () => (S.dash ? (Date.now() - new Date(S.dash.generatedAt).getTime()) / 36e5 : 0);

/** Horas sin actualizarse en palabras: «40 horas», «3 días» (antes, 37 horas eran «2 días»). */
function ageText(hours) {
  return hours < 72 ? `${Math.floor(hours)} horas` : `${Math.floor(hours / 24)} días`;
}

/** Cómo se llama para una persona cada archivo que puede no llegar. */
const FILE_ES = {
  'feed.json': 'avisos oficiales y noticias', 'boletin.json': 'boletín', 'weekly.json': 'temperaturas semanales del mar', 'series.json': 'series de los gráficos',
  'news/clusters.json': 'noticias de los medios', 'news/feeds.json': 'estado de los medios', 'escenario-distritos.json': 'riesgo por distrito de la última actualización',
  'catalogo-fuentes.json': 'catálogo de fuentes', 'sources.json': 'lista de fuentes', 'run-report.json': 'informe de la última actualización', 'imarpe-bsobp.json': 'capturas de anchoveta (IMARPE)',
  'assets/peru-map.json': 'mapa del Perú', 'assets/cuencas-mapa.json': 'cuencas de la ANA',
  'assets/historico/eventos.json': 'catálogo de desastres', 'assets/historico/resumen.json': 'resumen del catálogo de desastres',
  'assets/historico/mapa.json': 'límites de provincias y distritos', 'assets/historico/historia.json': 'historia de cada distrito',
  'assets/historico/contexto.json': 'peligro identificado hoy por el INGEMMET y la ANA', 'assets/historico/prevencion.json': 'peligros documentados antes de cada emergencia',
  'assets/historico/coordenadas.json': 'coordenadas de los registros', 'assets/historico/finos.json': 'cuenca y punto de cada registro',
  'assets/capas/rios-mapa.json': 'trazo de los ríos', 'assets/capas/manzanas-riesgo.json': 'riesgo por manzana del CENEPRED',
  'assets/capas/escenario-distritos.json': 'riesgo por distrito del CENEPRED',
};
/** Los registros de cada departamento van en su propio archivo (assets/historico/detalle/20.json). */
const fileName = (f) => {
  const dep = DEP_NAMES[f.match(/detalle\/(\d\d)\.json$/)?.[1]];
  return dep ? `descripción y fuente de los registros de ${dep}` : FILE_ES[f] || f;
};

/** Lo que se pidió y no llegó, con el botón para volver a pedirlo. */
const failedNote = () => html`<div class="notice notice-warn" role="status">${raw(ICON.triangle)}<p>No llegó una parte de los datos (${[...S.failed].map(fileName).join(', ')}). Lo que falte en esta página es por eso, no porque no haya datos. <button type="button" class="linkish" id="data-retry">Reintentar</button></p></div>`;

function wireBanner(b) {
  $('#pub-reload', b)?.addEventListener('click', () => location.reload());
  $('#data-retry', b)?.addEventListener('click', () => render());
}

/** El estado de las fuentes, si en la última actualización alguna no respondió con normalidad. */
const unhealthy = () => (['error', 'critical'].includes(S.dash?.health?.worst) ? S.dash.health : null);

function renderBanner() {
  const b = $('#banner');
  const parts = [];
  // Una publicación nueva salió mientras la página estaba abierta: un botón la trae (antes, la página seguía con la
  // vieja para siempre, y la primera pestaña que pedía un archivo nuevo mostraba «pertenecen a otra publicación»).
  if (S.newer) parts.push(html`<div class="notice notice-info" role="status">${raw(ICON.info)}<p>Hay una actualización más reciente (${F.fmtDateTime(S.newer.generatedAt)}). <button type="button" class="linkish" id="pub-reload">Ver los datos nuevos</button></p></div>`);
  if (S.mismatch.length && !S.newer) parts.push(html`<div class="notice notice-alert" role="alert">${raw(ICON.octagon)}<p>Algunos archivos (${S.mismatch.join(', ')}) pertenecen a otra publicación y no se muestran. <button type="button" class="linkish" id="pub-reload">Recargar la página</button></p></div>`);
  if (S.failed.size) parts.push(failedNote());
  if (S.unknown) parts.push(html`<div class="notice notice-warn" role="status">${raw(ICON.triangle)}<p>Este sitio no tiene la página que pide ese enlace. El enlace puede ser antiguo o estar mal copiado. Esto es el Resumen; el resto está en el menú.</p></div>`);
  const h = unhealthy();
  if (h) parts.push(html`<div class="notice notice-warn">${raw(ICON.triangle)}<p>En la última actualización ${h.sourcesTotal - h.sourcesOk} de ${h.sourcesTotal} fuentes no respondieron con normalidad. Los datos afectados muestran su fecha real. <a href="#/metodologia">Ver detalle</a></p></div>`);
  const age = pubAgeHours();
  if (age > 36 && !S.newer) parts.push(html`<div class="notice notice-warn">${raw(ICON.clock)}<p>La publicación tiene ${ageText(age)} sin actualizarse. Las fechas de cada dato siguen siendo correctas.</p></div>`);
  b.innerHTML = parts.map(String).join('');
  wireBanner(b);
}

/** Cada cuánto, con la página a la vista, se mira si salió otra publicación. */
const CHECK_MS = 15 * 60 * 1000;
/**
 * La página abierta de un día para otro (la pantalla de un equipo de turno): al volver a la pestaña y cada 15
 * minutos mientras se ve, pregunta por dashboard.json. Si es otra publicación, lo avisa con un botón; si no, al
 * menos rehace la franja, que dice cuántas horas lleva sin actualizarse (antes solo se calculaba al abrir).
 */
async function checkPublication() {
  if (document.hidden || Date.now() - S.checkedAt < CHECK_MS - 1000) return;
  S.checkedAt = Date.now();
  try {
    // Siempre la misma dirección, con «no-cache»: el navegador pregunta con If-None-Match y, sin publicación nueva,
    // el servidor contesta 304 sin cuerpo (una pantalla abierta todo el día no baja 66 KB cada 15 minutos).
    const r = await fetch(`${DATA}dashboard.json`, { cache: 'no-cache' });
    const d = r.ok ? await r.json() : null;
    if (d && d.publicationId && d.publicationId !== S.pub) S.newer = { id: d.publicationId, generatedAt: d.generatedAt };
  } catch { /* sin red: se reintenta en la próxima */ }
  renderBanner();
}

/** El alto de la cabecera, medido: ``--hdr-h`` entera y ``--hdr-row`` la fila de la marca. Con ellos app.css deja sitio
 * bajo la cabecera a todo lo que se enfoca o se trae a la vista (scroll-padding-top; antes era una constante de 76 px y
 * la cabecera mide de 50 a 164) y, en el teléfono o en una pantalla baja, deja fijo solo el menú: la cabecera se pega
 * con un ``top`` negativo. Durante el tutorial (``html.tour-on``) la cabecera entera vuelve a quedar fija. */
export function trackHeader(doc = document) {
  const head = doc.querySelector('.site-header'), row = doc.querySelector('.header-inner');
  if (!head || !row || typeof ResizeObserver === 'undefined') return null;
  const { style } = doc.documentElement;
  const set = () => { style.setProperty('--hdr-h', `${head.offsetHeight}px`); style.setProperty('--hdr-row', `${row.offsetHeight}px`); };
  const ro = new ResizeObserver(set);
  ro.observe(head);
  ro.observe(row);
  set();
  return ro;
}

function shell() {
  initSite({ rerender: () => render('estado') }); // otra versión de la vista: no se vuelven a pulsar los botones de la anterior
  trackHeader();
  $('#disclaimer').textContent = DISCLAIMER;
  const theme = storage('enso-theme');
  if (theme) document.documentElement.dataset.theme = theme;
  syncThemeBtn();
  $('#theme-btn').addEventListener('click', () => {
    const cur = document.documentElement.dataset.theme || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
    const next = cur === 'dark' ? 'light' : 'dark';
    document.documentElement.dataset.theme = next;
    if (!storage('enso-theme', next)) sayThemeNotKept();
    syncThemeBtn();
    document.dispatchEvent(new Event('theme:change'));
  });
}

/** El tema cambia, pero no quedará para otra visita: se dice junto al botón, una vez por visita, hasta el toque o la tecla siguiente. */
let themeNote = null;
function sayThemeNotKept() {
  if (themeNote) return;
  themeNote = document.createElement('p');
  themeNote.className = 'ver-pop small';
  themeNote.setAttribute('role', 'status');
  themeNote.textContent = 'Este navegador no deja guardar el tema: vale hasta que cierre o recargue la página.';
  $('.header-actions').append(themeNote);
  for (const e of ['click', 'keydown']) document.addEventListener(e, () => themeNote.remove(), { capture: true, once: true });
}

function syncThemeBtn() {
  const dark = (document.documentElement.dataset.theme || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light')) === 'dark';
  const b = $('#theme-btn');
  b.setAttribute('aria-pressed', String(dark)); // el nombre («Tema oscuro») no cambia: lo que cambia es si está puesto
  b.innerHTML = dark ? ICON.sun : ICON.moon;
}

/** Espera para volver a pedir la publicación: el botón, que vuelva la conexión, otra pestaña, o un plazo que se
 * alarga (5, 10, 20… hasta 60 s). La primera vez escribe por qué no hay nada en la página. */
function retrySignal(n) {
  if (!n) {
    $('#main').innerHTML = String(html`<div class="card"><h1>Datos actuales en proceso de validación</h1><p>No se pudo cargar la publicación de datos. Esta página vuelve a intentarlo sola; mientras tanto, consulte directamente las <a href="https://enfen.imarpe.gob.pe/comunicados/" rel="noopener" target="_blank">fuentes oficiales de ENFEN</a>.</p>
      <p><button type="button" class="btn" id="boot-retry">Reintentar ahora</button> <span class="muted small" id="boot-note" role="status"></span></p></div>`);
  } else $('#boot-note').textContent = `Último intento: ${new Date().toLocaleTimeString('es-PE', { hour: '2-digit', minute: '2-digit', second: '2-digit' })}. Todavía no responde.`;
  return new Promise((ok) => {
    const ctl = new AbortController();
    const go = () => { ctl.abort(); clearTimeout(t); $('#boot-note').textContent = 'Intentando de nuevo…'; ok(); };
    const t = setTimeout(go, Math.min(60, 5 * 2 ** n) * 1000);
    $('#boot-retry').addEventListener('click', go, { signal: ctl.signal });
    for (const ev of ['online', 'hashchange']) window.addEventListener(ev, go, { signal: ctl.signal });
  });
}

/** La primera lectura. Un corte de un segundo al abrir dejaba el sitio muerto: las pestañas cambiaban la dirección y no
 * la página, hasta que alguien recargara a mano. */
async function firstRead() {
  for (let n = 0; !S.dash; n += 1) {
    try {
      S.dash = await fetchJSON('dashboard.json', Date.now());
    } catch (e) {
      console.warn(e);
      await retrySignal(n);
    }
  }
  S.pub = S.dash.publicationId;
}

async function boot() {
  shell();
  const place = RUTA.empieza(tomar);
  conSenas(() => RUTA.siguiente(tomar));
  openAnchor();
  const asked = location.hash;
  window.addEventListener('popstate', onPop);
  window.addEventListener('hashchange', onAddress);
  document.addEventListener('click', onLink);
  render('abre', null); // sin la publicación solo marca la pestaña
  await firstRead();
  S.unknown = RUTA.leeDireccion(location.hash, esVista).falta || '';
  $('#pub-info').textContent = `Actualizado: ${F.fmtDateTime(S.dash.generatedAt)} · Publicación ${S.pub}`;
  renderBanner();
  S.checkedAt = Date.now();
  document.addEventListener('visibilitychange', repasaHoy);
  setInterval(repasaHoy, REPINTA_MS);
  document.addEventListener('visibilitychange', checkPublication);
  setInterval(checkPublication, CHECK_MS);
  // Antes de la primera vista, para que su botón entre con la cabecera (view:painted).
  const tour = new Tour({ getData: () => S.dash, navigate: (r) => { if (location.hash !== r) location.hash = r; } });
  await render('abre', location.hash === asked ? place : null);
  $('#help-btn').addEventListener('click', () => tour.openMenu());
  tour.maybeResume();
  tour.decorate();
  if (enPruebas) reportar();
  enlaceDelPie();
}

const paraReportar = () => ({ sitio: siteVersion(), publicada: S.dash.generatedAt, codigo: S.dash.pipeline?.gitSha?.slice(0, 8) });
const conReportar = (haz) => import('./reportar/boton.js').then(haz).catch((e) => console.warn('Reportar un problema: no cargó', e));

/** «Reportar un problema» (docs/qa-reportes.md): solo en el navegador que abrió el enlace de pruebas. Los demás no bajan nada. */
const reportar = () => conReportar((m) => m.ponBoton(paraReportar));

/** El enlace del pie, para el público. Se pregunta al servidor recién cuando la persona llega al pie: casi ninguna visita llega. */
function enlaceDelPie() {
  if (!hasBackend() || !window.IntersectionObserver) return;
  const ojo = new IntersectionObserver((l) => {
    if (!l.some((x) => x.isIntersecting)) return;
    ojo.disconnect();
    conReportar((m) => m.ponEnlace(paraReportar, $('#rep-pie')));
  }, { rootMargin: '200px' });
  ojo.observe($('.site-footer'));
}

boot();
