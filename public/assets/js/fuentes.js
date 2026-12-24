// «Todas las fuentes que usa el sitio» (Metodología): el catálogo que publica el pipeline (data/catalogo-fuentes.json,
// python/enso/catalogo.py), por grupo, con un buscador y un filtro por pestaña. Aquí no se escribe ninguna fuente:
// si falta una, se agrega en el código que la pide y aparece sola.

import { html, safeUrl, $, $$ } from './lib/dom.js';
import * as F from './lib/format.js';

/** Estado de una fuente: color y texto. Las que no se miden una por una no llevan estado. */
const STATE = {
  ok: ['ok', 'Respondió'], copy: ['watch', 'Copia de respaldo'], kept: ['watch', 'Último dato válido'],
  earlier: ['na', 'Lectura anterior'], unasked: ['na', 'No se pidió en esta corrida'],
  quiet: ['na', 'Responde, sin publicaciones recientes'], down: ['alert', 'No respondió'], skip: ['na', 'No se pide: su robots.txt no lo permite'],
};

export const fold = (s) => String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();

/** Si la fuente pasa el filtro: todas las palabras buscadas y, si se eligió una, la pestaña («*»: cualquiera). */
export function matches(s, words, view) {
  if (view !== '*' && !s.views.includes(view)) return false;
  const text = fold([s.name, s.institution, s.use, s.coverage, s.license, s.url].join(' '));
  return words.every((w) => text.includes(w));
}

export function catalogueSection(data) {
  return html`<section class="card" data-tour-id="sources-all" aria-labelledby="src-h">
    <div class="section-head"><h2 id="src-h">Todas las fuentes que usa el sitio</h2><a class="btn ghost" href="${data}csv/catalogo-fuentes.csv" download>Descargar la lista (CSV)</a></div>
    <div id="src-all"><div class="skeleton"></div></div></section>`;
}

/** La fecha que explica el estado: del pedido fallido, de la lectura anterior, de lo más reciente o de la obtención. */
function dateNote(s) {
  const day = (t) => F.fmtDate(t.slice(0, 10));
  if (s.askedAt) return `pedido: ${day(s.askedAt)}`;
  if (s.state === 'earlier' && s.retrievedAt) return `leído: ${day(s.retrievedAt)}`;
  if (s.latest) return `lo más reciente: ${day(s.latest)}`;
  return s.retrievedAt ? `obtenido: ${day(s.retrievedAt)}` : '';
}

function stateCell(s) {
  const st = STATE[s.state];
  const when = dateNote(s);
  if (!st && !s.read && !when) return html`<span class="muted small">No se mide por separado</span>`;
  return html`${st ? html`<span class="chip chip-${st[0]}">${st[1]}</span>` : ''}${s.read ? html`<div class="small">Leído: ${s.read}</div>` : ''}${when ? html`<div class="muted small">${when}</div>` : ''}`;
}

function row(s, views) {
  const own = fold(s.name).startsWith(fold(s.institution));
  const seen = s.views.map((v) => views[v]).join(', ');
  return html`<tr data-fuente="${s.id}"><th scope="row">${s.url ? html`<a href="${safeUrl(s.url)}" rel="noopener" target="_blank">${s.name}</a>` : s.name}${own ? '' : html`<div class="muted small">${s.institution}</div>`}${s.coverage ? html`<div class="muted small">${s.coverage}</div>` : ''}${s.mirrors ? html`<div class="muted small">También en ${s.mirrors.join(', ')}</div>` : ''}</th>
    <td data-label="Para qué">${s.use}${seen ? html`<div class="muted small">Se ve en: ${seen}</div>` : ''}</td>
    <td data-label="Estado">${stateCell(s)}</td><td class="small" data-label="Condiciones">${s.license}</td></tr>`;
}

function group(g, rows, views) {
  return html`<details class="more src-g" data-group="${g.id}"><summary><span>${g.title} <span class="muted" data-n>(${F.fmtNumber(rows.length)})</span></span></summary>
    <p class="muted small">${g.note}</p>
    <div class="table-wrap" tabindex="0" role="region" aria-label="${g.title}"><table class="src-t"><thead><tr><th scope="col">Fuente</th><th scope="col">Para qué se usa</th><th scope="col">Estado</th><th scope="col">Condiciones de uso</th></tr></thead><tbody>${rows.map((s) => row(s, views))}</tbody></table></div></details>`;
}

/** Aplica el buscador y la pestaña: oculta filas y grupos vacíos, y abre los grupos con resultados. */
function applyFilter(root, byId, total) {
  const words = fold($('#src-q', root).value).split(/\s+/).filter(Boolean);
  const view = $('#src-v', root).value;
  const active = words.length > 0 || view !== '*';
  let shown = 0;
  for (const g of $$('.src-g', root)) {
    let n = 0;
    for (const tr of $$('tr[data-fuente]', g)) {
      tr.hidden = !matches(byId.get(tr.dataset.fuente), words, view);
      n += tr.hidden ? 0 : 1;
    }
    g.hidden = !n;
    g.open = active && n > 0;
    $('[data-n]', g).textContent = `(${F.fmtNumber(n)})`;
    shown += n;
  }
  $('#src-n', root).textContent = !shown ? 'Ninguna fuente coincide. Pruebe con otra palabra o con «Todas» las pestañas.'
    : active ? `${F.fmtNumber(shown)} de ${F.fmtNumber(total)} fuentes.` : `${F.fmtNumber(total)} fuentes en ${$$('.src-g', root).length} grupos. Cada canal, sección o búsqueda se cuenta por separado.`;
}

/** «#/metodologia?fuentes=boletin» abre el catálogo filtrado por esa pestaña; con «todas», sin filtro. */
function openFrom(root) {
  const want = new URLSearchParams(location.hash.split('?')[1] || '').get('fuentes');
  if (!want) return;
  const sel = $('#src-v', root);
  if ([...sel.options].some((o) => o.value === want)) sel.value = want;
  const head = $('#src-h');
  head.setAttribute('tabindex', '-1');
  head.focus({ preventScroll: true });
  head.scrollIntoView({ block: 'start' });
}

export async function paintCatalogue(load) {
  const doc = await load('catalogo-fuentes.json');
  const root = $('#src-all');
  if (!root) return; // la persona ya cambió de pestaña
  if (!doc) { root.textContent = 'No disponible en esta publicación.'; return; }
  const of = (id) => doc.sources.filter((s) => s.group === id);
  root.innerHTML = String(html`<p class="muted">De dónde sale cada dato, aviso, noticia, registro y mapa del sitio, para qué se usa y en qué condiciones se puede reutilizar.</p>
    <div class="row src-f"><label for="src-q">Buscar</label><input id="src-q" class="input" type="search" autocomplete="off" placeholder="SENAMHI, sismos, Piura…">
      <label for="src-v">Pestaña</label><select id="src-v" class="input"><option value="*">Todas</option>${Object.entries(doc.views).map(([k, l]) => html`<option value="${k}">${l}</option>`)}</select></div>
    <p id="src-n" class="small" role="status"></p>
    ${doc.groups.map((g) => group(g, of(g.id), doc.views))}`);
  const byId = new Map(doc.sources.map((s) => [s.id, s]));
  const apply = () => applyFilter(root, byId, doc.total);
  $('#src-q', root).addEventListener('input', apply);
  $('#src-v', root).addEventListener('change', apply);
  openFrom(root);
  apply();
}
