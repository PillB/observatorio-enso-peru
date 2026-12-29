// Consola de lugares: revisar y corregir dónde ocurre cada noticia o aviso.
// Lee las notas publicadas (../data/geo/items.json) y el nomenclátor (../data/geo/ubigeo.json); guarda las
// correcciones en la API (../api/geo/), que solo existe en el sitio de Cloudflare.
// Todo el texto se inserta con textContent: los títulos vienen de medios externos.

import { fecha as fmt, noAbrio, otraVez, pide } from './comun.js';
import { alGuardar, busca, conLugar, nombreDe, porNombre, rotulos } from './lugares.js';
import { salida } from './salida.js';

const API = new URL('../api/geo/', location.href);
const DATA = new URL('../data/geo/', location.href);
const PAGE = 50;
const REVIEW_BELOW = 0.8;
const METHOD = { texto: 'texto', campo: 'dato de la fuente', coordenadas: 'coordenadas', medio: 'medio regional', correccion: 'corrección', anterior: 'versión anterior' };
const LEVEL = { departamento: 'departamento', provincia: 'provincia', distrito: 'distrito' };
const ACTION = { set: 'corregida', confirm: 'confirmada', none: 'sin lugar / nacional', foreign: 'no es del Perú', clear: 'corrección deshecha' };

const $ = (id) => document.getElementById(id);
// `editores`: las correcciones abiertas, por nota. Se guarda el formulario mismo: sigue escrito aunque la nota no se vea.
const state = { me: null, antes: null, items: [], gaz: null, latest: new Map(), editores: new Map(), tab: 'review', q: '', dep: '' };

function h(tag, attrs = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === null || v === undefined || v === false) continue;
    if (k === 'class') el.className = v;
    else if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v === true ? '' : v);
  }
  for (const kid of kids.flat()) if (kid !== null && kid !== undefined && kid !== false) el.append(kid instanceof Node ? kid : String(kid));
  return el;
}

function say(msg) {
  $('status').textContent = msg || '';
}

const api = (path, { method = 'GET', body, signal } = {}) => pide(new URL(path, API), {
  method, signal, headers: body === undefined ? {} : { 'Content-Type': 'application/json' }, body: body === undefined ? undefined : JSON.stringify(body),
});

/** Un archivo publicado con el sitio. */
const publicado = (nombre) => pide(new URL(nombre, DATA), { cache: 'no-cache' });

/** Un POST que se puede repetir sin efectos dobles (la API reconoce el mismo cambio: idempotente). Si la red falla
 * antes de la respuesta (fetch rechaza, sin estado HTTP), no se sabe si llegó: se repite una vez tras una pausa
 * corta con algo de azar, para que dos pestañas no reintenten a la vez. */
async function postOnceMore(send, wait = (ms) => new Promise((r) => { setTimeout(r, ms); })) {
  try {
    return await send();
  } catch (e) {
    if (e.status !== undefined) throw e;
    await wait(800 + Math.random() * 700);
    return send();
  }
}

// --- Nomenclátor ---------------------------------------------------------------------

const placeName = (code) => (state.gaz ? nombreDe(state.gaz, code) : code);

function fillNames() {
  const opts = rotulos(state.gaz);
  state.byLabel = new Map(opts);
  $('gc-names').replaceChildren(...opts.map(([label]) => h('option', { value: label })));
  // Se rehace (no se agrega): start() corre en cada ingreso, y salir y volver a entrar duplicaba los departamentos.
  const sel = $('dep-filter');
  sel.replaceChildren(...[...sel.options].filter((o) => o.value === '' || o.value === 'none'),
    ...porNombre(state.gaz.departments).map(([c, n]) => h('option', { value: c }, n)));
  sel.value = state.dep;
}

// --- Estado de cada nota -------------------------------------------------------------

const latestFix = (it) => state.latest.get(it.id);
const revDe = (it) => latestFix(it)?.rev ?? 0;
const hasFix = (it) => {
  const c = latestFix(it);
  return Boolean(c && c.action !== 'clear');
};

/** Una corrección de una cuenta revisora sobre un aviso oficial: está guardada, pero el sitio no la aplica. La lista
 * dice de quién es cada una (``admin``); la que se acaba de guardar en esta página no, y sobre un aviso solo pudo ser de quien administra. */
const heldFix = (it) => Boolean(it.official) && hasFix(it) && latestFix(it).admin === false;

/** Nada que revisar para esta cuenta: ya está corregida o es un aviso oficial que no puede cambiar. */
const settled = (it) => hasFix(it) || locked(it);

function needsReview(it) {
  if (settled(it)) return false;
  const g = it.geo;
  if (!g) return it.region === 'peru';
  if (g.review) return false;
  if (g.country !== 'PE' && !(g.places || []).length) return false;
  if ((g.suggested || []).length) return true;
  // Sin lugar: solo importa en noticias de impactos (una nota general sobre El Niño no ocurre en un sitio).
  if (!(g.places || []).length) return g.scope !== 'nacional' && it.relevance === 'impacto';
  return (g.confidence ?? 1) < REVIEW_BELOW || (g.places || []).some((p) => p.method === 'medio');
}

/** Lo pendiente de esta cuenta. Una corrección retenida solo la resuelve quien administra. */
const toReview = (it) => (heldFix(it) && !locked(it)) || needsReview(it);

function matches(it) {
  const g = it.geo || {};
  if (state.dep === 'none' && (g.places || []).length) return false;
  if (state.dep && state.dep !== 'none' && !(g.departments || []).includes(state.dep)) return false;
  if (!state.q) return true;
  const hay = `${it.title} ${it.outlet} ${(g.places || []).map((p) => p.name).join(' ')}`.toLowerCase()
    .normalize('NFD').replace(/[̀-ͯ]/g, '');
  return hay.includes(state.q);
}

function visible() {
  const base = state.tab === 'review' ? state.items.filter(toReview) : state.tab === 'done' ? state.items.filter(hasFix) : state.items;
  return base.filter(matches);
}

// --- Dibujo --------------------------------------------------------------------------

function placeChip(p, cls = '') {
  const low = p.confidence !== undefined && p.confidence < REVIEW_BELOW;
  return h('span', { class: `gc-place ${low ? 'low' : ''} ${cls}`.trim() },
    h('b', {}, placeName(p.code)),
    h('small', {}, `${LEVEL[p.level] || p.level} · ${METHOD[p.method] || p.method}${p.confidence !== undefined ? ` · ${Math.round(p.confidence * 100)} %` : ''}`),
    p.evidence ? h('small', {}, `«${p.evidence}»${p.rule ? ` (${p.rule})` : ''}`) : null);
}

/** Qué pasa en el sitio con la corrección vigente de una nota. */
function fixState(it, c) {
  if (heldFix(it)) return { text: 'No se aplica: en un aviso oficial solo vale lo que corrige la cuenta que administra.' };
  const review = it.geo && it.geo.review;
  const applied = c.action === 'clear' ? !review : Boolean(review && review.rev === c.rev);
  return { applied, text: applied ? 'Ya aplicada en el sitio.' : 'Se aplicará en la próxima actualización del sitio.' };
}

function fixBanner(it) {
  const c = latestFix(it);
  if (!c) return null;
  const { applied, text } = fixState(it, c);
  const what = c.action === 'set' ? `: ${c.places.map(placeName).join('; ')}` : '';
  return h('p', { class: `gc-fix ${applied ? '' : 'pending'}` },
    `${c.action === 'clear' ? 'Corrección deshecha' : `Marcada como ${ACTION[c.action]}`}${what} por ${c.username}, ${fmt(c.at)}. `,
    text,
    c.note ? h('span', { class: 'muted' }, ` Nota: ${c.note}`) : null);
}

/** Un aviso oficial solo lo corrige la cuenta que administra (la API también lo rechaza). */
const locked = (it) => Boolean(it.official) && state.me.role !== 'admin';

function actions(it, li) {
  const btn = (label, onclick) => h('button', { type: 'button', class: 'btn btn-small', onclick }, label);
  const past = btn('Historial', () => history(it, li));
  if (locked(it)) {
    return h('div', { class: 'gc-actions' },
      h('p', { class: 'muted' }, 'Aviso o boletín oficial: solo la cuenta que administra puede cambiar su lugar. Si está mal, avísele.'), past);
  }
  const seen = ((it.geo || {}).places || []).map((p) => p.code);
  return h('div', { class: 'gc-actions' },
    seen.length ? btn('Confirmar', () => save(it, { action: 'confirm', places: seen }, li)) : null,
    btn('Corregir…', () => openEditor(it, li)),
    btn('Nacional / sin lugar', () => save(it, { action: 'none' }, li)),
    btn('No es del Perú', () => save(it, { action: 'foreign' }, li)),
    hasFix(it) ? btn('Deshacer corrección', () => save(it, { action: 'clear' }, li)) : null,
    past);
}

function itemCard(it) {
  const g = it.geo || {};
  const li = h('li', { class: 'gc-item', 'data-id': it.id });
  const places = (g.places || []).map((p) => placeChip(p));
  const sugg = (g.suggested || []).map((p) => placeChip(p, 'sugg'));
  const scope = !places.length ? (g.country === 'PE' ? (g.scope === 'nacional' ? 'Alcance nacional (sin lugar específico)' : 'Sin lugar identificado') : g.scope === 'internacional' ? 'Fuera del Perú' : 'Sin lugar identificado') : null;
  li.append(...[
    h('div', { class: 'gc-meta' }, [it.outlet, fmt(it.published), it.kind].filter(Boolean).join(' · ')),
    h('h2', {}, it.link ? h('a', { href: it.link, target: '_blank', rel: 'noopener noreferrer' }, it.title) : it.title),
    it.summary ? h('p', { class: 'gc-summary' }, it.summary) : null,
    h('div', { class: 'gc-places' }, h('span', { class: 'gc-label' }, 'Ubicación'), places.length ? places : h('span', { class: 'muted' }, scope)),
    sugg.length ? h('div', { class: 'gc-places' }, h('span', { class: 'gc-label' }, 'Sugerido'), sugg) : null,
    fixBanner(it),
    actions(it, li),
  ].filter(Boolean));
  return li;
}

/** La tarjeta de una nota, con su corrección abierta si la tenía. */
function tarjeta(it) {
  const li = itemCard(it), editor = state.editores.get(it.id);
  if (editor) li.append(editor);
  return li;
}

/** «Corregidas» no cuenta las que se deshicieron: ahí manda otra vez la ubicación automática. */
function cuentas() {
  for (const [id, n] of [['review', state.items.filter(toReview).length], ['all', state.items.length], ['done', state.items.filter(hasFix).length]]) $(`count-${id}`).textContent = `(${n})`;
}

/** Las correcciones abiertas de notas que no tienen tarjeta en esta vista. */
function fueraDeVista(displayed) {
  const n = [...state.editores.keys()].filter((id) => !displayed.has(id)).length;
  return n ? ` ${n === 1 ? 'Hay una corrección sin guardar en otra vista.' : `Hay ${n} correcciones sin guardar en otra vista.`}` : '';
}

/** Al corregir, la tarjeta sigue en pantalla para poder deshacer, aunque ya no esté pendiente.
 * Para paginar cuentan solo las notas de esta vista que todavía no tienen tarjeta. */
function updatePage(limit) {
  const all = visible();
  const list = $('list');
  const displayed = new Set(Array.from(list.children, (li) => li.dataset.id));
  const missing = all.filter((it) => !displayed.has(it.id));
  const next = missing.slice(0, limit);
  if (next.length) list.append(...next.map(tarjeta));
  next.forEach((it) => displayed.add(it.id));
  const shown = all.length - missing.length + next.length;
  $('list-info').textContent = (all.length ? `${shown} de ${all.length} notas.` : 'No hay notas en esta vista.') + fueraDeVista(displayed);
  $('more').hidden = shown === all.length;
}

function render() {
  cuentas();
  say('');
  const audit = state.tab === 'audit';
  $('list').hidden = audit;
  $('filters').hidden = audit;
  $('audit').hidden = !audit;
  if (audit) {
    $('more').hidden = true;
    $('list-info').textContent = '';
    loadAudit();
    return;
  }
  $('list').replaceChildren();
  updatePage(PAGE);
}

// --- Acciones ------------------------------------------------------------------------

function snapshot(it) {
  const g = it.geo || {};
  return { places: (g.places || []).map((p) => ({ code: p.code, method: p.method, confidence: p.confidence })), scope: g.scope || null, country: g.country || null };
}

/** La tarjeta de la nota que está ahora en la página: mientras se guardaba pudo cambiar la vista. */
const viva = (it, li) => (li.isConnected ? li : [...$('list').children].find((x) => x.dataset.id === it.id) ?? li);

/** Lo que falló se dice en la nota, junto a los botones: arriba de la página no se ve desde la tarjeta cuarenta. */
function avisa(li, texto) {
  const editor = li.querySelector('.gc-editor');
  if (editor) { editor.querySelector('.gc-error').textContent = texto; return; }
  li.querySelector('.gc-aviso')?.remove();
  li.append(h('p', { class: 'gc-error gc-aviso', role: 'alert' }, texto));
}

/** Rehace la tarjeta con lo último que se sabe de la nota. */
function rehace(it, li) {
  const nueva = tarjeta(it);
  viva(it, li).replaceWith(nueva);
  cuentas();
  if (state.tab !== 'audit') updatePage(0);
  return nueva;
}

/** Otra persona la corrigió: se trae su cambio (y su revisión). Lo que se estaba escribiendo sigue en la tarjeta. */
async function trasChoque(it, li, e) {
  // La respuesta trae la revisión vigente; sin ella (una API anterior) se vuelve a pedir la lista.
  const cur = e.data.current;
  if (cur) state.latest.set(it.id, cur);
  else if ('current' in e.data) state.latest.delete(it.id);
  else await loadLatest();
  const form = state.editores.get(it.id);
  if (form) form.rev = revDe(it); // el cambio queda a la vista: guardar otra vez ya es a sabiendas
  avisa(rehace(it, li), e.message);
}

async function alFallar(it, li, e) {
  if (e.status === 401) return vencio();
  if (e.status === 409) {
    try {
      return await trasChoque(it, li, e);
    } catch { /* se deja la tarjeta como estaba y se dice abajo */ }
  }
  li.querySelectorAll('button').forEach((b) => { b.disabled = false; });
  return avisa(viva(it, li), e.message);
}

/** ``rev``: la revisión que la persona tenía a la vista. La de un formulario es la de cuando se abrió, aunque la lista se haya
 * vuelto a pedir al ingresar otra vez: si no, pisaría sin aviso lo que otra persona guardó en el medio. */
async function save(it, change, li, rev = revDe(it)) {
  li.querySelectorAll('button').forEach((b) => { b.disabled = true; });
  const body = { item: it.id, expectedRev: rev, before: snapshot(it), ...change };
  try {
    const res = await postOnceMore(() => api('corrections', { method: 'POST', body }));
    state.latest.set(it.id, { ...res, item: it.id });
    state.editores.delete(it.id);
    rehace(it, li);
    say(`Guardado: «${it.title.slice(0, 60)}» ${ACTION[res.action]}.`);
  } catch (e) {
    // Los botones de un formulario que pasó a otra tarjeta también se vuelven a encender.
    state.editores.get(it.id)?.querySelectorAll('button').forEach((b) => { b.disabled = false; });
    await alFallar(it, li, e);
  }
}

// --- El editor -------------------------------------------------------------------------------------------------------

/** Las tres listas, una dentro de otra. → code(): lo más preciso que se eligió, o ''; suelto(): lo mismo si no se agregó
 * todavía; agregado(): ya está en la lista de lugares. Las listas siguen como estaban: sin eso, lo que se quita con ×
 * volvería al guardar. */
function listasDe(form) {
  const g = state.gaz;
  const [dep, prov, dist] = ['dep', 'prov', 'dist'].map((c) => form.querySelector(`.${c}`));
  const options = (sel, src, prefix, first) => {
    sel.replaceChildren(h('option', { value: '' }, first), ...(prefix ? porNombre(src, prefix) : []).map(([c, n]) => h('option', { value: c }, n)));
    sel.disabled = !prefix;
  };
  dep.append(...porNombre(g.departments).map(([c, n]) => h('option', { value: c }, n)));
  dep.addEventListener('change', () => { options(prov, g.provinces, dep.value, '(toda la región)'); options(dist, g.districts, '', '(toda la provincia)'); });
  prov.addEventListener('change', () => options(dist, g.districts, prov.value, '(toda la provincia)'));
  let usado = false;
  for (const sel of [dep, prov, dist]) sel.addEventListener('change', () => { usado = false; });
  const code = () => dist.value || prov.value || dep.value;
  return { code, suelto: () => (usado ? '' : code()), agregado: () => { usado = true; } };
}

/** El aviso de una búsqueda sin un solo resultado. Con pocos, cada uno es un botón que lo agrega. */
function dudas(err, texto, codigos, agrega) {
  if (!codigos.length) { err.textContent = `No hay ningún lugar que se llame «${texto}». Elija una sugerencia o use Departamento, Provincia y Distrito.`; return; }
  err.replaceChildren(`«${texto}» son ${codigos.length} lugares. ¿Cuál? `,
    ...codigos.map((c) => h('button', { type: 'button', class: 'btn btn-small', onclick: () => agrega(c) }, c.length === 2 ? `${placeName(c)} (departamento)` : placeName(c))));
}

function openEditor(it, li) {
  if (li.querySelector('.gc-editor')) return;
  const form = $('editor-tpl').content.firstElementChild.cloneNode(true);
  const fix = latestFix(it);
  let elegidos = [...new Set(fix && fix.action === 'set' ? fix.places : (it.geo?.places || []).map((p) => p.code))];
  let revisados = false;
  const enListas = listasDe(form), find = form.querySelector('.find'), err = form.querySelector('.gc-error');
  const toca = () => { form.tocado = true; };

  function pon(codigos, vistos = true) {
    elegidos = codigos;
    revisados = vistos;
    toca();
    err.textContent = '';
    dibuja();
  }
  const dibuja = () => form.querySelector('.gc-chosen').replaceChildren(...elegidos.map((c) => h('li', {}, placeName(c),
    h('button', { type: 'button', 'aria-label': `Quitar ${placeName(c)}`, onclick: () => pon(elegidos.filter((x) => x !== c)) }, '×'))));
  const agrega = (code) => { find.value = ''; pon(conLugar(elegidos, code)); };

  /** Lo escrito en la búsqueda: su código, '' si no hay nada, o null si no se sabe cuál es (y queda dicho). */
  function escrito() {
    const texto = find.value.trim(), codigos = busca(state.gaz, texto);
    if (!texto) return '';
    if (codigos.length === 1) return codigos[0];
    dudas(err, texto, codigos, agrega);
    find.focus();
    return null;
  }

  form.querySelector('.add').addEventListener('click', () => {
    const code = enListas.code();
    enListas.agregado();
    if (code) agrega(code);
    else err.textContent = 'Elija primero un departamento.';
  });
  find.addEventListener('change', () => { if (state.byLabel.has(find.value)) agrega(state.byLabel.get(find.value)); });
  // Enter agrega lo escrito: antes enviaba el formulario con los lugares de antes.
  find.addEventListener('keydown', (ev) => {
    if (ev.key !== 'Enter') return;
    ev.preventDefault();
    const code = escrito();
    if (code) agrega(code);
  });
  form.querySelector('.cancel').addEventListener('click', () => { state.editores.delete(it.id); form.remove(); });
  form.addEventListener('input', toca);
  form.addEventListener('submit', async (ev) => {
    ev.preventDefault();
    err.textContent = '';
    const buscado = escrito();
    if (buscado === null) return;
    const r = alGuardar({ elegidos, revisados, sueltos: [enListas.suelto(), buscado] });
    enListas.agregado();
    if (!r.elegidos.length) { err.textContent = 'Agregue al menos un lugar, o use «Nacional / sin lugar».'; return; }
    if (r.elegidos.join() !== elegidos.join()) { find.value = ''; pon(r.elegidos); }
    if (r.quedan.length) { err.textContent = `Se agregó lo que eligió, y la lista todavía tiene ${r.quedan.map(placeName).join('; ')}. Quítelo con × si está mal, y guarde otra vez.`; return; }
    await save(it, { action: 'set', places: elegidos, note: form.querySelector('.note').value }, form.closest('.gc-item'), form.rev);
  });
  form.rev = revDe(it);
  state.editores.set(it.id, form);
  dibuja();
  li.append(form);
  form.querySelector('.dep').focus();
}

async function history(it, li) {
  const old = li.querySelector('.gc-history');
  if (old) return old.remove();
  try {
    const { corrections } = await api(`corrections?item=${encodeURIComponent(it.id)}`);
    li.append(h('div', { class: 'gc-history' }, h('b', {}, 'Historial de correcciones'),
      corrections.length ? h('ol', {}, corrections.map((c) => h('li', {},
        `v${c.rev} · ${fmt(c.at)} · ${c.username}: ${ACTION[c.action]}${c.places.length ? ` (${c.places.map(placeName).join('; ')})` : ''}${c.note ? ` · «${c.note}»` : ''}`)))
        : h('p', { class: 'muted' }, 'Sin correcciones: la ubicación es la automática.')));
  } catch (e) {
    if (e.status === 401) return vencio();
    avisa(li, e.message);
  }
  return null;
}

async function loadAudit() {
  try {
    const { events } = await api('audit?limit=300');
    const label = { login: 'ingresó', logout: 'salió', 'login-fallido': 'intento de ingreso fallido', 'login-bloqueado': 'ingreso bloqueado por intentos', correccion: 'corrigió' };
    $('audit').replaceChildren(...events.map((e) => h('li', { class: 'gc-audit-row' },
      `${fmt(e.at)} · ${e.username || '¿?'} ${label[e.event] || e.event}`,
      e.item_id ? ` «${(state.items.find((i) => i.id === e.item_id) || {}).title || e.item_id}»` : '',
      e.detail && e.detail.action ? ` → ${ACTION[e.detail.action]}${(e.detail.places || []).length ? ` (${e.detail.places.map(placeName).join('; ')})` : ''}` : '')));
  } catch (e) {
    if (e.status === 401) vencio();
    else otraVez($('status'), e.message, render);
  }
}

async function loadLatest() {
  const { corrections } = await api('corrections');
  state.latest = new Map(corrections.map((c) => [c.item, c]));
}

// --- Sesión --------------------------------------------------------------------------

/** Lo que veía la persona anterior no pasa a la siguiente que ingrese en esta pestaña (pestaña, filtros, registro). */
function resetView() {
  Object.assign(state, { antes: null, tab: 'review', q: '', dep: '', latest: new Map(), editores: new Map() });
  $('q').value = '';
  $('dep-filter').value = '';
  $('list').replaceChildren();
  $('audit').replaceChildren();
  document.querySelectorAll('.gc-tabs [role=tab]').forEach((x) => x.setAttribute('aria-selected', String(x.dataset.tab === 'review')));
}

function showLogin(msg = '') {
  state.me = null;
  say('');
  $('session').hidden = true;
  $('app-view').hidden = true;
  $('login-view').hidden = false;
  $('login-error').textContent = msg;
  $('username').focus();
}

/** La sesión terminó sola: las correcciones abiertas esperan a la misma cuenta; con otra, se borran (ver el ingreso). */
function vencio() {
  const { username } = state.me ?? { username: state.antes };
  state.antes = username;
  showLogin(`Su sesión venció. Entre otra vez como ${username}${sinGuardar() ? ': lo que escribió sigue ahí. Con otra cuenta se borra' : ''}.`);
}

const sinGuardar = () => [...state.editores.values()].some((f) => f.tocado);
addEventListener('beforeunload', (ev) => { if (sinGuardar()) { ev.preventDefault(); ev.returnValue = true; } });

async function start() {
  const { me } = state; // si sale, o entra otra cuenta, mientras carga, esta respuesta ya no es de nadie
  $('login-view').hidden = true;
  $('session').hidden = false;
  $('who').textContent = `${state.me.username}${state.me.role === 'admin' ? ' (administración)' : ''}`;
  say('Cargando…');
  try {
    const [items, gaz] = await Promise.all([publicado('items.json'), publicado('ubigeo.json')]);
    state.items = items.items || [];
    state.gaz = gaz;
    fillNames();
    await loadLatest();
  } catch (e) {
    if (state.me !== me) return null;
    if (e.status === 401) return vencio();
    $('app-view').hidden = true;
    otraVez($('status'), `No se pudieron cargar los datos. ${e.message}`, start);
    return null;
  }
  if (state.me !== me) return null;
  $('app-view').hidden = false;
  render();
  return null;
}

const salir = salida({ sesion: 'lugares', pide: (signal) => api('logout', { method: 'POST', body: {}, signal }), tapa: (m) => { resetView(); showLogin(m); return $('login-error'); } });

async function boot() {
  if (salir.pendiente()) return salir.sale();
  try {
    state.me = await api('me');
  } catch (e) {
    return e.status === 401 ? showLogin() : noAbrio($('status'), e, boot);
  }
  return start();
}

$('login-form').addEventListener('submit', async (ev) => {
  ev.preventDefault();
  const btn = ev.submitter || $('login-form').querySelector('button');
  btn.disabled = true;
  $('login-error').textContent = '';
  try {
    state.me = await api('login', { method: 'POST', body: { username: $('username').value, password: $('password').value } });
    salir.entro();
    if (state.me.username !== state.antes) resetView();
    $('password').value = '';
    await start();
  } catch (e) {
    $('login-error').textContent = e.message;
  } finally {
    btn.disabled = false;
  }
});

$('logout').addEventListener('click', () => { if (!sinGuardar() || confirm('Tiene correcciones sin guardar. ¿Salir igual?')) salir.sale(); });

document.querySelectorAll('.gc-tabs [role=tab]').forEach((b) => b.addEventListener('click', () => {
  state.tab = b.dataset.tab;
  document.querySelectorAll('.gc-tabs [role=tab]').forEach((x) => x.setAttribute('aria-selected', String(x === b)));
  render();
}));

let timer;
$('q').addEventListener('input', () => {
  clearTimeout(timer);
  timer = setTimeout(() => {
    state.q = $('q').value.trim().toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '');
    render();
  }, 150);
});
$('dep-filter').addEventListener('change', () => {
  state.dep = $('dep-filter').value;
  render();
});
$('more').addEventListener('click', () => updatePage(PAGE));

boot();
