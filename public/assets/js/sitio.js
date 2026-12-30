// Versión del sitio, selector de versiones y medición anónima del uso.
//
// Dos versiones de todo el sitio (experimento «sitio» de ab.js), con el mismo contenido:
//   A  Clásica: las trece pestañas en una fila (en la computadora, las que no caben van en «Más») y cada sección
//      desplegada.
//   B  Agrupada: cinco secciones con submenús, una barra con las pestañas de la sección actual, las secciones largas
//      de consulta plegadas (con una vista previa y «Mostrar toda la sección») y las listas largas cortadas en 12
//      entradas con «Ver N más». Nada se quita: todo sigue a un clic, y el tutorial abre lo que necesita mostrar.
//
// El botón «Versión» de la cabecera dice qué versión se ve y deja cambiarla, junto con las versiones de la pestaña
// actual (los mapas de Noticias, de la memoria y del boletín), y no participar en la medición.
//
// Medición (functions/_lib/uso.js): al ocultarse o cerrarse la página se manda un resumen de esta visita: la
// versión del sitio, si es una sesión nueva, cuántas veces volvió (en tramos: 1, 2, 3-5, 6-10, 11+) y hace cuánto
// (hoy, 1-7, 8-30, 31+ días), cuántas veces se abrió cada pestaña, los segundos con la página visible y en uso en cada
// una (sin contar una pestaña olvidada: sin tocar nada en 60 s el reloj se detiene), qué secciones plegadas se
// abrieron y qué versiones se cambiaron. No hay identificador, cookie, IP ni huella: el contador de visitas vive solo
// en este navegador y el servidor suma números por día. Con «No rastrear», Global Privacy Control o la casilla del
// selector no se manda nada.

import { html, raw, esc, $, $$, routeOf, storage } from './lib/dom.js';
import { ICON } from './icons.js';
import { ab, EXPERIMENTS, VIEW_EXPS, canSend, choseOut, remembers, setOptOut, whyNotMeasured } from './ab.js';
import { applyGuides } from './leer.js';
import { tomaLugar, sostiene } from './lib/lugar.js';

// Pestañas (ruta, nombre, icono). La versión A las muestra todas en este orden.
export const NAV = [['', 'Resumen', 'home'], ['boletin', 'Boletín', 'bell'], ['costero', 'El Niño Costero', 'wave'], ['pacifico', 'Pacífico', 'globe'], ['oceano', 'Océano y atmósfera', 'layers'], ['mapa', 'Mapa', 'map'], ['historia', 'Historia', 'clock'], ['memoria', 'Memoria de desastres', 'pin'], ['zona', 'Mi zona', 'pin'], ['noticias', 'Noticias', 'news'], ['datos', 'Datos', 'table'], ['metodologia', 'Metodología', 'book'], ['asistente', 'Asistente', 'chat']];
const NAME = Object.fromEntries(NAV.map(([r, l]) => [r, l]));
const ICONS = Object.fromEntries(NAV.map(([r, , i]) => [r, i]));

// Versión B: las mismas trece pestañas en cinco secciones, con una línea de qué hay en cada una.
export const GROUPS = [
  { id: 'inicio', label: 'Inicio', icon: 'home', tabs: [['', 'El estado de hoy, de un vistazo'], ['boletin', 'Los cambios del día, en una hoja']] },
  { id: 'nino', label: 'El Niño', icon: 'wave', tabs: [['costero', 'ICEN y comunicados del ENFEN'], ['pacifico', 'RONI, ONI y las regiones Niño'], ['oceano', 'Mar, vientos, termoclina y SOI'], ['historia', 'Eventos pasados, comparados']] },
  { id: 'lugares', label: 'Lugares', icon: 'pin', tabs: [['zona', 'Historia y avisos de un lugar'], ['noticias', 'Avisos oficiales y noticias'], ['memoria', 'Desastres desde 1970, en el mapa'], ['mapa', 'Temperatura del mar en el mapa']] },
  { id: 'datos', label: 'Datos', icon: 'table', tabs: [['datos', 'Series, gráficos y descargas'], ['metodologia', 'Fuentes, vigencia y método']] },
  { id: 'asistente', label: 'Asistente', icon: 'chat', tabs: [['asistente', 'Preguntas sobre los datos']] },
];
const groupOf = (route) => GROUPS.find((g) => g.tabs.some(([r]) => r === route)) || GROUPS[0];

// Versión B: secciones de consulta que empiezan plegadas (por el id de su título) y tamaño de las listas cortadas.
export const FOLD = {
  '': ['peru-h', 'links-h'],
  historia: ['imp-h'],
  memoria: ['hz-val-h', 'hz-prev-h', 'hz-past-h', 'hz-ev-h', 'hz-m-h'],
  noticias: ['nd-h'],
  metodologia: ['arch-h', 'met-h', 'gl-h'],
};
export const LIST_MAX = 12;

// Versiones de cada pestaña que el selector deja cambiar (los experimentos de ab.js).
const TAB_EXPS = { noticias: ['mapa', 'noticias'], memoria: ['memoria'], boletin: ['boletin'] };
const EXP_LABEL = { mapa: 'Mapa de alertas', noticias: 'Vista con que abre el mapa', memoria: 'Vista con que abre el mapa', boletin: 'Forma del boletín' };

// ---------------------------------------------------------------------------
// Versión del sitio
// ---------------------------------------------------------------------------
let SITE = null;
const site = () => (SITE ||= ab('sitio'));
export const version = () => site().variant;
const vName = (v) => (v === 'B' ? 'Agrupada' : 'Clásica');

function applyVersion() {
  document.documentElement.dataset.sitio = version();
}

// ---------------------------------------------------------------------------
// Navegación
// ---------------------------------------------------------------------------
const chevron = '<svg class="chev" viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M6 9l6 6 6-6"/></svg>';

/** La pestaña del tablero estratégico: otra página, con su propio ingreso. Como la consola de revisores, solo existe donde
 * corren las Functions; en una copia del sitio sin ellas, prepare_site quita #admin-link y esta pestaña tampoco sale.
 * Va junto al Boletín; en la versión B, junto a Inicio y con botón propio: dentro de su lista costaría dos clics. */
const tabTablero = (clase) => ($('#admin-link') ? `<a class="${clase}" id="tablero-link" href="tablero/" title="Tablero estratégico El Niño">${ICON.shield || ICON.table}<span>Tablero</span></a>` : '');

function navA() {
  const mas = `<div class="nav-group nav-more" hidden><button type="button" class="nav-gbtn" aria-expanded="false" aria-controls="ng-mas"><span>Más</span>${chevron}</button><div class="nav-menu" id="ng-mas" hidden></div></div>`;
  return NAV.map(([r, l, i]) => `<a href="#/${r}" data-route="${r}">${ICON[i] || ''}<span>${esc(l)}</span></a>${r === 'boletin' ? tabTablero('') : ''}`).join('') + mas;
}

/** El botón «Más» dice qué pestaña está abierta cuando es una de las suyas. */
function nameMore(mas) {
  const cur = $('a[aria-current="page"]', mas);
  $('.nav-gbtn > span', mas).textContent = cur ? `Más: ${cur.textContent.trim()}` : 'Más';
  mas.classList.toggle('active', Boolean(cur));
}

const PC = '(min-width: 561px)';
/**
 * La fila de la versión A en una pantalla de más de 560 px: todas las pestañas se ven o se sabe que existen. Si no
 * caben, primero se quitan los íconos; si aún no caben, las últimas pasan a «Más». Hasta diciembre de 2026 la fila se
 * deslizaba también aquí, sin flecha: Datos, Metodología y Asistente no se veían en ninguna computadora, ni en una de
 * 1920 px. En el teléfono se sigue deslizando con el dedo.
 */
function fitNav(nav = $('#nav')) {
  const mas = $('.nav-more', nav);
  if (!mas) return; // versión B: ya va por secciones
  const menu = $('.nav-menu', mas), foco = nav.contains(document.activeElement) ? document.activeElement : null;
  closeMenus();
  nav.classList.remove('nav-tight');
  mas.before(...menu.childNodes);
  mas.hidden = true;
  const pc = matchMedia(PC).matches;
  nav.classList.toggle('nav-whole', pc);
  const over = () => pc && nav.scrollWidth > nav.clientWidth + 1;
  if (over()) nav.classList.add('nav-tight');
  while (over() && mas.previousElementSibling) {
    mas.hidden = false;
    menu.prepend(mas.previousElementSibling);
    nameMore(mas);
  }
  if (foco) (mas.contains(foco) ? $('.nav-gbtn', mas) : foco).focus({ preventScroll: true });
}

/** Al cambiar el ancho (no el alto: la barra del teléfono aparece y se va al desplazar), la fila se vuelve a repartir. */
function refit() {
  // El ancho, y el tamaño de la letra: con la letra agrandada con la página abierta, la fila se salía de la pantalla.
  const nav = $('#nav'), w = `${document.documentElement.clientWidth}/${getComputedStyle(document.documentElement).fontSize}`;
  const seSale = nav.classList.contains('nav-whole') && nav.scrollWidth > nav.clientWidth + 1; // más espacio entre letras
  if (nav.dataset.w === w && !seSale) return;
  nav.dataset.w = w;
  fitNav(nav);
}

function navB() {
  return GROUPS.map((g) => {
    if (g.tabs.length === 1) {
      const [r] = g.tabs[0];
      return `<a class="nav-solo" href="#/${r}" data-route="${r}" data-group="${g.id}">${ICON[g.icon] || ''}<span>${esc(g.label)}</span></a>`;
    }
    const items = g.tabs.map(([r, d]) => `<a href="#/${r}" data-route="${r}">${ICON[ICONS[r]] || ''}<span><span class="nm-name">${esc(NAME[r])}</span><span class="nm-desc">${esc(d)}</span></span></a>`).join('');
    return `<div class="nav-group" data-group="${g.id}"><button type="button" class="nav-gbtn" aria-expanded="false" aria-controls="ng-${g.id}">${ICON[g.icon] || ''}<span>${esc(g.label)}</span>${chevron}</button><div class="nav-menu" id="ng-${g.id}" hidden>${items}</div></div>${g.id === 'inicio' ? tabTablero('nav-solo') : ''}`;
  }).join('');
}

function closeMenus(except = null) {
  $$('.nav-group').forEach((g) => {
    if (g === except) return;
    const b = $('.nav-gbtn', g);
    if (b.getAttribute('aria-expanded') === 'true') { b.setAttribute('aria-expanded', 'false'); $('.nav-menu', g).hidden = true; }
  });
}

/**
 * Que el menú abierto quepa en la pantalla: al abrirlo, al cambiar el tamaño de la ventana y al desplazar la página (en
 * el teléfono la cabecera fija sube y el menú con ella). Lo que no cabe de alto se desplaza dentro del menú: la
 * cabecera es fija, así que desplazar la página no traía las últimas pestañas en un teléfono acostado.
 */
function placeMenu(m = $('.nav-menu:not([hidden])')) {
  if (!m) return;
  const { clientWidth: w, clientHeight: h } = document.documentElement; // sin las barras (innerWidth las cuenta)
  m.style.left = '';
  const r = m.getBoundingClientRect();
  if (r.right > w - 8) m.style.left = `${w - 8 - r.right}px`;
  m.style.maxHeight = `${Math.max(96, h - 8 - r.top)}px`; // sin quitarlo antes: el menú volvería a su principio
}

function openMenu(g, focusFirst = false) {
  closeMenus(g);
  const b = $('.nav-gbtn', g), m = $('.nav-menu', g);
  b.setAttribute('aria-expanded', 'true');
  m.hidden = false;
  placeMenu(m);
  if (focusFirst) $('a', m)?.focus();
}

/** Escape cierra la lista abierta (también desde el botón de otra sección, adonde llega Tab). Sin ninguna abierta no se
 * toma: es del tutorial, que se pausa. */
function escapeMenu(e, g) {
  if (!$('.nav-menu:not([hidden])')) return;
  closeMenus();
  $('.nav-gbtn', g).focus();
  e.preventDefault();
}

/** Los botones con lista: las secciones de la B y «Más» de la A. */
function wireMenus(nav) {
  nav.addEventListener('click', (e) => {
    const b = e.target.closest('.nav-gbtn');
    if (b) {
      const g = b.closest('.nav-group');
      if (b.getAttribute('aria-expanded') === 'true') closeMenus(); else openMenu(g);
      return;
    }
    if (e.target.closest('.nav-menu a')) closeMenus();
  });
  nav.addEventListener('keydown', (e) => {
    const g = e.target.closest('.nav-group');
    if (!g) return;
    const links = $$('.nav-menu a', g);
    const i = links.indexOf(e.target);
    if (e.key === 'Escape') escapeMenu(e, g);
    else if (e.key === 'ArrowDown') { e.preventDefault(); if (i < 0) openMenu(g, true); else links[(i + 1) % links.length].focus(); }
    else if (e.key === 'ArrowUp' && i >= 0) { e.preventDefault(); links[(i - 1 + links.length) % links.length].focus(); }
    else if (e.key === 'Home' && i >= 0) { e.preventDefault(); links[0].focus(); }
    else if (e.key === 'End' && i >= 0) { e.preventDefault(); links[links.length - 1].focus(); }
  });
  // Al salir con el teclado. (No con «focusout»: Safari no enfoca lo que se pulsa y cerraría el menú antes del clic.)
  document.addEventListener('focusin', (e) => { if (!e.target.closest?.('.nav-group')) closeMenus(); });
  document.addEventListener('click', (e) => { if (!e.target.closest?.('.nav-group')) closeMenus(); });
}

function drawNav() {
  const nav = $('#nav');
  const b = version() === 'B';
  nav.innerHTML = b ? navB() : navA();
  nav.classList.toggle('nav-grouped', b);
  nav.classList.remove('nav-whole', 'nav-tight');
  edgeHint(nav); // la fila es la misma en las dos versiones: sin esto, la B heredaba el desvanecido de la A
  let sub = $('#subnav');
  if (!sub) {
    sub = document.createElement('nav');
    sub.id = 'subnav';
    sub.className = 'subnav';
    sub.setAttribute('aria-label', 'Pestañas de esta sección');
    $('.site-header').after(sub); // fuera de la cabecera fija: en el teléfono no le quita alto a la página
  }
  sub.hidden = !b;
  if (!nav.dataset.wired) { wireMenus(nav); nav.dataset.wired = '1'; }
}

/**
 * En una fila de pestañas que se desliza (la A en el teléfono, la barra de la B), que la pestaña actual quede a la
 * vista: sin esto, en un teléfono de 390 px «Asistente» quedaba a 1 300 px a la derecha y nada decía dónde se estaba.
 * Mueve solo la fila, nunca la página (scrollIntoView también desplazaría la página en vertical).
 */
export function keepInView(row, el, pad = 48) {
  if (!row || !el || row.scrollWidth <= row.clientWidth + 1) return;
  const r = row.getBoundingClientRect(), e = el.getBoundingClientRect();
  if (e.left < r.left + pad) row.scrollLeft -= r.left + pad - e.left;
  else if (e.right > r.right - pad) row.scrollLeft += e.right - (r.right - pad);
}

/**
 * Marca el borde por el que la fila tiene pestañas ocultas: ese borde se desvanece («hay más a la derecha»).
 * La fila agrupada de la B y la entera de la A en la computadora no se deslizan y nunca se marcan: el desvanecido es una
 * máscara, que no pinta nada fuera de la caja de la fila, y sus menús cuelgan fuera. Con la marca, el menú se abría (y se
 * podía pulsar) sin verse.
 */
export function edgeHint(row) {
  if (!row) return;
  const fija = row.classList.contains('nav-grouped') || row.classList.contains('nav-whole');
  const more = !fija && row.scrollWidth > row.clientWidth + 1;
  row.classList.toggle('more-left', more && row.scrollLeft > 1);
  row.classList.toggle('more-right', more && row.scrollLeft + row.clientWidth < row.scrollWidth - 1);
}

function watchRow(row) {
  if (!row || row.dataset.edge) return;
  row.dataset.edge = '1';
  if (window.ResizeObserver) new ResizeObserver(() => refit()).observe(row);
  row.addEventListener('scroll', () => edgeHint(row), { passive: true });
  // Con el teclado, la pestaña enfocada sale del borde desvanecido (WCAG 2.2, 2.4.11: el foco no queda tapado).
  // Solo con el teclado (:focus-visible): un toque también enfoca, y mover la fila entre el «bajar» y el «subir» del dedo
  // deja el «subir» sobre la pestaña de al lado, y el toque no abre ninguna.
  row.addEventListener('focusin', (e) => { if (e.target.matches(':focus-visible')) keepInView(row, e.target.closest('a')); });
}

/** La dirección no dice nada que tocar la pestaña ``route`` en el menú pueda quitarle a la persona. */
function bare(route) {
  const q = new URLSearchParams(location.hash.split('?')[1] || '');
  if (VIEW_EXPS.includes(route) && q.get('vista') === ab(route).own) q.delete('vista');
  return !String(q);
}

/**
 * Tocar en el menú la pestaña en la que ya se está. La dirección dice la vista («#/memoria?vista=resumen») y la del menú no:
 * sin esto, cada toque sumaba un paso a «Atrás». Con filtros, o con una vista que no es la de la persona, es un enlace más:
 * «Atrás» los devuelve.
 */
function sameTab(e) {
  const a = e.target.closest?.('#nav a[data-route], #subnav a[data-route]');
  if (a?.dataset.route !== routeOf(location.hash) || e.ctrlKey || e.metaKey || e.shiftKey || !bare(a.dataset.route)) return;
  if (a.getAttribute('href') === location.hash) return; // la misma dirección: app.js lleva al principio de la pestaña
  e.preventDefault();
  location.replace(a.getAttribute('href'));
}

/** Marca la pestaña actual (las dos versiones) y, en la B, su sección y la barra de sus pestañas. */
export function syncNav(route) {
  $$('#nav a[data-route]').forEach((a) => a.setAttribute('aria-current', a.dataset.route === route ? 'page' : 'false'));
  const nav = $('#nav');
  if (version() !== 'B') {
    fitNav(nav);
    keepInView(nav, $('a[aria-current="page"]', nav));
    edgeHint(nav);
    return;
  }
  const g = groupOf(route);
  $$('#nav [data-group]').forEach((el) => el.classList.toggle('active', el.dataset.group === g.id));
  const sub = $('#subnav');
  sub.hidden = g.tabs.length < 2;
  sub.innerHTML = g.tabs.length < 2 ? '' : `<div class="subnav-inner"><span class="subnav-h">${esc(g.label)}</span>${g.tabs.map(([r]) => `<a href="#/${r}" data-route="${r}" aria-current="${r === route ? 'page' : 'false'}">${esc(NAME[r])}</a>`).join('')}</div>`;
  const row = $('.subnav-inner', sub);
  if (!row) return; // sección de una sola pestaña (Asistente): no hay barra
  watchRow(row);
  keepInView(row, $('a[aria-current="page"]', row));
  edgeHint(row);
}

// ---------------------------------------------------------------------------
// Secciones plegadas y listas cortadas (versión B)
// ---------------------------------------------------------------------------
let currentRoute = '';
// Las secciones que la persona abrió (no las que abre el tutorial): un redibujo de la vista las vuelve a crear, y siguen abiertas.
const OPENED = new Set();
const personFold = (sec, folded) => { OPENED[folded ? 'delete' : 'add'](sec.dataset.fold); setFold(sec, folded); };

function setFold(sec, folded) {
  sec.classList.toggle('folded', folded);
  const b = $(':scope > .fold-btn', sec);
  if (b) {
    b.setAttribute('aria-expanded', String(!folded));
    b.lastChild.textContent = folded ? 'Mostrar toda la sección' : 'Plegar la sección';
  }
}

function foldSections(main) {
  for (const id of FOLD[currentRoute] || []) {
    const h = document.getElementById(id);
    const sec = h?.closest('section');
    if (!sec || !main.contains(sec) || $(':scope > .fold-btn', sec)) continue;
    // Una sección que se llena después («¿Se sabía antes?») borraba el botón y quedaba plegada, sin forma de abrirla.
    const folded = sec.dataset.fold ? sec.classList.contains('folded') : !OPENED.has(id);
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'fold-btn';
    b.innerHTML = `${chevron}<span></span>`;
    b.addEventListener('click', () => {
      const opening = sec.classList.contains('folded');
      personFold(sec, !opening);
      if (opening) usage.unfold(); else sec.scrollIntoView({ block: 'nearest' });
    });
    sec.append(b);
    // Quien llega con el teclado o el lector a algo que está en la parte plegada la ve completa.
    if (!sec.dataset.fold) sec.addEventListener('focusin', (e) => { if (sec.classList.contains('folded') && !e.target.closest('.fold-btn')) personFold(sec, false); });
    sec.dataset.fold = id;
    sec.classList.add('foldable');
    setFold(sec, folded);
  }
}

/** Al pasar a la versión A: todo desplegado y sin los botones de la B. */
function unfoldAll(main) {
  $$('.foldable', main).forEach((sec) => {
    sec.classList.remove('foldable', 'folded');
    delete sec.dataset.fold;
    $(':scope > .fold-btn', sec)?.remove();
  });
  // «b» es la marca de lo cortado aquí; «1» la usan las listas que se cortan solas y no quieren que se toquen.
  $$('ul.feed[data-clip="b"]', main).forEach((ul) => { reveal(ul); delete ul.dataset.clip; });
}

function clipLists(main) {
  for (const ul of $$('ul.feed', main)) {
    const n = ul.children.length;
    if (ul.dataset.clip || n <= LIST_MAX + 3) continue;
    ul.dataset.clip = 'b';
    ul.classList.add('clipped');
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'btn ghost clip-btn';
    b.setAttribute('aria-expanded', 'false');
    b.textContent = `Ver ${n - LIST_MAX} más`;
    b.addEventListener('click', () => {
      ul.classList.remove('clipped');
      b.remove();
      usage.unfold();
      ul.children[LIST_MAX]?.querySelector('a')?.focus();
    });
    ul.after(b);
    ul.addEventListener('focusin', (e) => {
      if (ul.classList.contains('clipped') && [...ul.children].indexOf(e.target.closest('li')) >= LIST_MAX) { ul.classList.remove('clipped'); b.remove(); }
    });
  }
}

/**
 * Una tabla más ancha que la pantalla se desplaza a los lados: sin foco, quien usa solo el teclado no puede verla
 * entera (WCAG 2.1.1; axe «scrollable-region-focusable»). Solo la que de verdad se desplaza entra en el orden de
 * tabulación, con un nombre (su leyenda); si deja de desplazarse (pantalla más ancha), sale.
 */
/** El nombre de una tabla que se desplaza: su leyenda o, si no tiene, el último título que se lee antes de ella (o el del
 * detalle que la guarda). Todas las que no tenían leyenda se llamaban «Tabla», y un lector de pantalla las lee en una lista. */
function scrollName(w) {
  const own = w.querySelector('caption')?.textContent.trim();
  if (own) return own;
  const antes = (t) => t.compareDocumentPosition(w) & Node.DOCUMENT_POSITION_FOLLOWING;
  const titulo = $$('h1, h2, h3, h4, summary', $('#main') || document)
    .filter((t) => antes(t) && (t.localName !== 'summary' || t.parentElement.contains(w))).pop();
  return titulo ? `Tabla: ${titulo.textContent.trim().replace(/^Tabla (de |por )/, '$1')}` : 'Tabla';
}
const SCROLL_ATTRS = ['tabindex', 'role', 'aria-label', 'data-scroll-focus'];
function markScroll(w) {
  const scrolls = w.scrollWidth > w.clientWidth + 1;
  if (scrolls && !w.hasAttribute('tabindex')) {
    w.tabIndex = 0;
    w.dataset.scrollFocus = '1';
    w.setAttribute('role', 'region');
    w.setAttribute('aria-label', `${scrollName(w)} (se desplaza a los lados)`);
  } else if (!scrolls && w.dataset.scrollFocus) {
    SCROLL_ATTRS.forEach((a) => w.toggleAttribute(a, false));
  }
}
// Una tabla puede volverse más ancha sin que cambie el DOM (llegan las letras, se abre un detalle, cambia el
// ancho): se vigila el tamaño de la caja y de su tabla, no solo las mutaciones.
const scrollWatch = typeof ResizeObserver === 'function'
  ? new ResizeObserver((es) => es.forEach((e) => { const w = e.target.closest('.table-wrap'); if (w) markScroll(w); }))
  : null;
function scrollables(root) {
  $$('.table-wrap', root).forEach((w) => {
    if (scrollWatch && !w.dataset.scrollWatch) {
      w.dataset.scrollWatch = '1';
      scrollWatch.observe(w);
      if (w.firstElementChild) scrollWatch.observe(w.firstElementChild);
    }
    markScroll(w);
  });
}

function compactNow() {
  const main = $('#main');
  if (!main) return;
  applyGuides(main); // «Cómo leer esto», en las dos versiones
  scrollables(main);
  if (version() !== 'B') return;
  foldSections(main);
  clipLists(main);
}

// Lo que la vista pinta después (una lista que se filtra, un gráfico que llega): con una pausa corta, para que el
// globo de un gráfico que sigue al puntero no dispare el repaso en cada movimiento.
// Con un tope: una vista que cambia sin parar (el mapa de la memoria pinta por partes) posponía el repaso para
// siempre, y sus tablas anchas quedaban sin foco de teclado. A los 250 ms del primer cambio pendiente, corre igual.
let pending = 0;
let pendingSince = 0;
function compact() {
  const now = performance.now();
  if (pending && now - pendingSince >= 250) return;
  if (!pending) pendingSince = now;
  clearTimeout(pending);
  pending = setTimeout(() => { pending = 0; compactNow(); }, 80);
}

/** Muestra un elemento que quedó en una sección plegada o en una lista cortada (el tutorial lo usa). */
export function reveal(el) {
  if (!el || !el.closest) return;
  const sec = el.closest('.folded');
  if (sec) setFold(sec, false);
  const ul = el.closest('ul.clipped');
  if (ul) { ul.classList.remove('clipped'); ul.nextElementSibling?.classList.contains('clip-btn') && ul.nextElementSibling.remove(); }
}

// ---------------------------------------------------------------------------
// Selector de versiones
// ---------------------------------------------------------------------------
let rerender = () => {};

function verLabel() {
  const b = $('#ver-btn');
  if (!b) return;
  const v = version();
  b.innerHTML = `<span class="ver-badge" data-v="${v}" aria-hidden="true"></span><span class="hide-xs">Versión ${v} · ${vName(v)}</span>${chevron}`;
  b.setAttribute('aria-label', `Versión ${v} · ${vName(v)}: cambiar la versión del sitio`);
  b.title = site().preview ? 'Vista de un enlace: su versión elegida no cambia' : 'Cambiar la versión del sitio o de esta pestaña';
}

const cap = (t) => (t ? t[0].toUpperCase() + t.slice(1) : '');

function radios(name, label, list, cur, describe = (x) => x[1]) {
  return html`<div class="ver-opts" role="radiogroup" aria-label="${label}">${list.map((x) => html`<label class="ver-opt"><input type="radio" name="${name}" value="${x[0]}" ${x[0] === cur ? 'checked' : ''}><span class="ver-opt-l"><strong>${x[0].length <= 2 ? `Versión ${x[0]}` : x[1].split(':')[0]}</strong><span class="muted small">${cap(describe(x))}</span></span></label>`)}</div>`;
}

/**
 * Lo que se ve viene de un enlace (?sitio=, ?version=, ?vista=) o lo dejó el tutorial: la opción marcada es esa, así
 * que marcarla no cambia nada. Este botón la adopta como propia (ab.js choose).
 */
const adopt = (exp, v, what) => html`<button type="button" class="linkish ver-adopt" data-adopt="${exp}" data-v="${v}">Quedarme con ${what}</button>`;

const variantLabel = (x, v) => (EXPERIMENTS[x].variants.find(([k]) => k === v) || [v, v])[1].split(': ').pop();

function panelHtml() {
  const v = version();
  const exps = (TAB_EXPS[currentRoute] || []).filter((x) => EXPERIMENTS[x]);
  const prev = site().preview;
  return html`<div class="ver-head"><h2 id="ver-h">Versiones del sitio</h2><button type="button" class="icon-btn ver-close" aria-label="Cerrar">${raw(ICON.close)}</button></div>
    <p class="small muted">Estamos probando dos formas de ordenar el mismo contenido. Elija la que le resulte más cómoda: ${remembers() ? 'queda guardada en este navegador' : 'este navegador no deja guardarla, así que vale hasta que cierre o recargue la página'}. Nada se quita al cambiar.</p>
    ${prev ? html`<p class="notice notice-info small">${raw(ICON.info)}<span>Está viendo la versión ${prev} desde un enlace. Su versión elegida es la ${site().own}. ${adopt('sitio', prev, `la versión ${prev}`)}</span></p>` : ''}
    <fieldset class="ver-set"><legend>Todo el sitio</legend>
      ${radios('sitio', 'Todo el sitio', EXPERIMENTS.sitio.variants, v, (x) => x[1].split(': ')[1] || x[1])}</fieldset>
    ${exps.length ? html`<fieldset class="ver-set"><legend>Esta pestaña: ${NAME[currentRoute]}</legend>
      ${exps.map((x) => html`<p class="ver-sub">${EXP_LABEL[x]}</p>${radios(x, EXP_LABEL[x], EXPERIMENTS[x].variants, ab(x).variant, (o) => (o[0].length <= 2 ? o[1] : o[1].split(': ')[1] || ''))}${ab(x).preview ? html`<p class="small muted ver-preview">Esta vista ${VIEW_EXPS.includes(x) ? 'es la que dice la dirección de la página' : 'viene de un enlace o del tutorial'}; la suya es «${variantLabel(x, ab(x).own)}». ${adopt(x, ab(x).preview, 'esta')}</p>` : ''}`)}</fieldset>` : ''}
    <label class="ver-opt ver-optout"><input type="checkbox" id="ver-optout" ${choseOut() ? 'checked' : ''}><span class="ver-opt-l"><strong>No participar en la medición</strong><span class="muted small">La medición es anónima: cuenta, por día, cuánto se usa cada pestaña en cada versión y, en tramos, cuántas veces vino este navegador y hace cuánto. No usa cookies ni guarda quién es.</span></span></label>
    <p class="muted small" id="ver-optout-st" role="status">${optOutState()}</p>`;
}

/** Lo que la casilla no dice sola: que no se manda nada por otra causa, y hasta cuándo. */
const optOutState = () => ({
  navegador: 'Su navegador ya pide no rastrear: no se manda nada.',
  'sin-memoria': `Este navegador no deja guardar su elección. Mientras siga así, no se manda nada.${choseOut() ? ' Si en otra visita ve la casilla vacía, márquela otra vez.' : ''}`,
  pruebas: 'Este navegador está en modo de pruebas: su visita no se cuenta. Se quita desde «Reportar un problema».',
  recargar: 'Se vuelve a medir la próxima vez que abra o recargue el sitio. Lo que hizo mientras la casilla estaba marcada no se manda.',
})[whyNotMeasured()] || '';

function toggleOptOut(box) {
  setOptOut(box.checked);
  box.checked = choseOut(); // un «no» que no se pudo borrar sigue valiendo, y se ve
  $('#ver-optout-st').textContent = optOutState();
}

function openPanel() {
  const pop = $('#ver-pop'), b = $('#ver-btn');
  pop.innerHTML = String(panelHtml());
  pop.hidden = false;
  b.setAttribute('aria-expanded', 'true');
  ($('input:checked', pop) || $('input', pop))?.focus();
}

function closePanel(focus = true) {
  const pop = $('#ver-pop'), b = $('#ver-btn');
  if (!pop || pop.hidden) return;
  pop.hidden = true;
  b.setAttribute('aria-expanded', 'false');
  if (focus) b.focus();
}

/** El panel se vuelve a armar sin cerrarse ni perder el foco (quien compara versiones sigue ahí): el aviso «desde un
 * enlace» y el botón para adoptarla ya no aplican tras elegir. */
function redrawPanel(name) {
  const pop = $('#ver-pop');
  if (pop && !pop.hidden) pop.innerHTML = String(panelHtml());
  $(`#ver-pop input[name="${name}"]:checked`)?.focus({ preventScroll: true });
}

/**
 * Pasa la página a la versión elegida sin pintarla de nuevo: las dos tienen el mismo contenido y solo cambian el menú,
 * lo plegado y las listas cortadas. Hasta diciembre de 2026 la vista se rehacía, y con ella se iban el lugar de la
 * página, la fecha y el encuadre del mapa, lo escrito y la conversación del Asistente, mientras el panel decía «Nada se
 * quita al cambiar». El título que la persona tiene a la vista queda donde estaba, y su sección, abierta.
 */
function switchVersion() {
  const main = $('#main');
  const place = tomaLugar(main);
  applyVersion();
  drawNav();
  verLabel();
  syncNav(currentRoute);
  if (version() === 'B') compactNow(); else unfoldAll(main);
  sostiene(main, { ...place, alto: 0 }).termina(); // sin el alto de la otra versión: la B es mucho más corta
}

/** Quita del enlace los parámetros de vista previa: tras elegir, recargar muestra la elegida y no la del enlace. */
export function dropPreviewParams(names) {
  const [path, q] = location.hash.split('?');
  const p = new URLSearchParams(q || '');
  const s = new URLSearchParams(location.search);
  let changed = false;
  for (const n of names) {
    if (p.has(n)) { p.delete(n); changed = true; }
    if (s.has(n)) { s.delete(n); changed = true; }
  }
  if (!changed) return;
  const search = s.toString() ? `?${s}` : '';
  history.replaceState(history.state, '', `${location.pathname}${search}${path}${p.toString() ? `?${p}` : ''}`);
}

/**
 * Tras elegir la vista de un mapa (memoria, noticias), el enlace dice la elegida en vez de perderla: un enlace con
 * filtros y sin ?vista= abre el resumen en la memoria (los enlaces de antes de las vistas), así que quitarla mostraba
 * otra vista que la recién elegida. La versión del mapa de alertas (?version=) sí se quita: sin ella se ve la propia.
 */
function keepChoiceInLink(exp, v) {
  if (exp === 'mapa') { dropPreviewParams(['version']); return; }
  const [path, q] = location.hash.split('?');
  const p = new URLSearchParams(q || '');
  if (![...p.keys()].length) return;
  p.set('vista', v);
  history.replaceState(history.state, '', `${location.pathname}${location.search}${path}?${p}`);
}

function chooseSite(v) {
  // Se compara con la versión elegida, no con la que se ve: elegir la de un enlace (?sitio=B) la adopta.
  if (v === site().own && !site().preview) return;
  usage.flush(); // el tiempo hasta aquí es de la versión anterior
  site().choose(v);
  dropPreviewParams(['sitio']);
  switchVersion();
  redrawPanel('sitio');
}

function wirePanel() {
  const b = $('#ver-btn'), pop = $('#ver-pop');
  b.addEventListener('click', () => (pop.hidden ? openPanel() : closePanel()));
  pop.addEventListener('change', (e) => {
    const t = e.target;
    if (t.id === 'ver-optout') {
      toggleOptOut(t);
      return;
    }
    if (t.name === 'sitio') { chooseSite(t.value); return; }
    if (EXPERIMENTS[t.name]) {
      ab(t.name).choose(t.value);
      // La vista del enlace (?vista=, ?version=) ya no manda: se ve la elegida.
      keepChoiceInLink(t.name, t.value);
      rerender();
      redrawPanel(t.name);
    }
  });
  pop.addEventListener('click', (e) => {
    if (e.target.closest('.ver-close')) { closePanel(); return; }
    const a = e.target.closest('[data-adopt]');
    if (!a) return;
    const { adopt: x, v } = a.dataset;
    if (x === 'sitio') { chooseSite(v); return; }
    if (!EXPERIMENTS[x]) return;
    ab(x).choose(v);
    keepChoiceInLink(x, v);
    rerender();
    redrawPanel(x);
  });
  pop.addEventListener('keydown', (e) => { if (e.key === 'Escape') { e.preventDefault(); closePanel(); } });
  // Un clic fuera cierra el panel. En la fase de captura: antes de que el propio clic reemplace el botón pulsado (adoptar
  // una versión rehace el panel; «Siguiente» rehace la ventana del tutorial) y ya no se sepa dónde estaba.
  document.addEventListener('click', (e) => { if (!pop.hidden && !e.target.closest?.('#ver-pop, #ver-btn')) closePanel(false); }, true);
}

function mountSwitcher() {
  const actions = $('.header-actions');
  if (!actions || $('#ver-btn')) return;
  const wrap = document.createElement('div');
  wrap.className = 'ver-wrap';
  wrap.innerHTML = '<button type="button" class="icon-btn ver-btn" id="ver-btn" aria-haspopup="dialog" aria-expanded="false" aria-controls="ver-pop" data-tour-id="version-switch"></button><div class="ver-pop" id="ver-pop" role="dialog" aria-labelledby="ver-h" hidden></div>';
  actions.prepend(wrap);
  verLabel();
  wirePanel();
}

// ---------------------------------------------------------------------------
// Medición anónima del uso
// ---------------------------------------------------------------------------
const VISITS_KEY = 'enso-uso-visitas';
const SESSION_KEY = 'enso-uso-sesion';
const IDLE_MS = 60e3;
const SESSION_GAP_MS = 30 * 60e3;
const TICK_MS = 5e3;
const ROUTE_KEY = (r) => r || 'resumen';

export function visitBucket(n) {
  return n <= 1 ? '1' : n === 2 ? '2' : n <= 5 ? '3-5' : n <= 10 ? '6-10' : '11+';
}
export function gapBucket(days) {
  return days === null ? '' : days < 1 ? 'hoy' : days <= 7 ? '1-7' : days <= 30 ? '8-30' : '31+';
}

const ss = (k, v) => { try { if (v === undefined) return sessionStorage.getItem(k); sessionStorage.setItem(k, v); } catch { /* bloqueado */ } return null; };

const usage = {
  t: {}, v: {}, u: {}, c: [], fresh: false, vb: '', rb: '', last: Date.now(), tick: Date.now(), route: null, tabs: new Set(),

  /** Suma una visita en este navegador y guarda en qué tramo cae, para mandarlo una vez. */
  visit(now) {
    let st = null;
    try { st = JSON.parse(storage(VISITS_KEY) || 'null'); } catch { /* nada */ }
    const n = (st?.n || 0) + 1;
    const gap = st?.at ? (now - st.at) / 864e5 : null;
    storage(VISITS_KEY, JSON.stringify({ n, at: now }));
    this.fresh = true;
    this.vb = visitBucket(n);
    this.rb = n > 1 ? gapBucket(gap) : '';
  },

  start() {
    const now = Date.now();
    let ses = null;
    try { ses = JSON.parse(ss(SESSION_KEY) || 'null'); } catch { /* nada */ }
    addEventListener('storage', choseOut); // un «no» marcado en otra pestaña vale aquí desde ya
    if (!choseOut() && (!ses || now - ses.at > SESSION_GAP_MS)) this.visit(now); // con un «no», tampoco se cuenta para después
    ss(SESSION_KEY, JSON.stringify({ at: now }));
    const act = () => { this.last = Date.now(); };
    for (const ev of ['pointerdown', 'keydown', 'wheel', 'touchstart', 'scroll']) addEventListener(ev, act, { passive: true, capture: true });
    let mv = 0;
    addEventListener('pointermove', () => { const t = Date.now(); if (t - mv > 2000) { mv = t; act(); } }, { passive: true });
    setInterval(() => this.count(), TICK_MS);
    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'hidden') { this.count(); this.flush(); } else { this.tick = Date.now(); this.last = Date.now(); }
    });
    addEventListener('pagehide', () => { this.count(); this.flush(); });
    document.addEventListener('ab:choose', (e) => {
      const { exp, from, to } = e.detail || {};
      if (exp && from && to && from !== to && this.c.length < 8) this.c.push([exp, from, to]);
    });
  },

  /** Suma el tiempo en uso desde el último conteo a la pestaña actual. */
  count() {
    const now = Date.now();
    const dt = Math.min(now - this.tick, TICK_MS + 1000);
    this.tick = now;
    if (this.route === null || document.visibilityState !== 'visible' || now - this.last > IDLE_MS) return;
    const k = ROUTE_KEY(this.route);
    this.t[k] = (this.t[k] || 0) + dt / 1000;
    ss(SESSION_KEY, JSON.stringify({ at: now }));
  },

  view(route) {
    this.count();
    this.route = route;
    this.last = Date.now();
    const k = ROUTE_KEY(route);
    this.v[k] = (this.v[k] || 0) + 1;
    this.tabs.add(k);
    // Para la decisión del experimento «sitio»: usar el sitio es ir más allá de la primera pestaña.
    if (this.tabs.size === 2) site().mark('use');
  },

  unfold() {
    const k = ROUTE_KEY(this.route);
    this.u[k] = (this.u[k] || 0) + 1;
  },

  drop() {
    this.t = {}; this.v = {}; this.u = {}; this.c = []; this.fresh = false;
  },

  payload() {
    const t = Object.fromEntries(Object.entries(this.t).map(([k, s]) => [k, Math.round(s)]).filter(([, s]) => s > 0));
    const body = { s: site().own, t, v: this.v };
    if (this.fresh) Object.assign(body, { n: 1, vb: this.vb, rb: this.rb || undefined });
    if (Object.keys(this.u).length) body.u = this.u;
    if (this.c.length) body.c = this.c;
    return body;
  },

  flush() {
    const body = this.payload();
    const empty = !body.n && !Object.keys(body.t).length && !Object.keys(body.v).length && !body.u && !body.c;
    // Lo que se vio desde un enlace de vista previa (?sitio=B) no se cuenta como uso de la versión.
    if (empty || site().preview) { this.drop(); return; }
    if (canSend()) {
      const text = JSON.stringify(body);
      try {
        if (!navigator.sendBeacon?.('api/uso/e', new Blob([text], { type: 'text/plain' }))) {
          fetch('api/uso/e', { method: 'POST', body: text, keepalive: true, headers: { 'Content-Type': 'text/plain' } }).catch(() => {});
        }
      } catch { /* la medición nunca rompe la página */ }
    }
    this.drop();
  },
};
export { usage as _usage };

// ---------------------------------------------------------------------------
// Arranque y cada vista
// ---------------------------------------------------------------------------
/** Prepara la versión, la navegación y el selector. ``opts.rerender`` vuelve a pintar la vista actual. */
export function initSite(opts = {}) {
  rerender = opts.rerender || rerender;
  applyVersion();
  drawNav();
  watchRow($('#nav'));
  addEventListener('resize', () => {
    refit();
    placeMenu();
    edgeHint($('#nav'));
    edgeHint($('#subnav .subnav-inner'));
  }, { passive: true });
  addEventListener('scroll', () => placeMenu(), { passive: true });
  // Las letras llegan después del primer dibujo y cambian el ancho de cada pestaña.
  document.fonts?.ready.then(() => syncNav(currentRoute));
  mountSwitcher();
  site().mark('view');
  usage.start();
  document.addEventListener('fold:reveal', (e) => reveal(e.detail));
  document.addEventListener('click', sameTab);
  new MutationObserver(compact).observe($('#main'), { childList: true, subtree: true });
  addEventListener('resize', compact);
}

/** Marca la pestaña de la dirección cuando todavía no hay nada que pintar: no cuenta como vista. */
export function markTab(route) {
  currentRoute = route;
  syncNav(route);
}

/** Llamada antes de pintar una vista. ``misma``: es la pestaña que ya se veía (otro lugar, otra forma del mapa): no
 * cuenta como otra visita a la pestaña ni cierra el selector. */
export function enterView(route, { misma = false } = {}) {
  markTab(route);
  closeMenus();
  if (!misma) { closePanel(false); usage.view(route); }
}

/** Llamada cuando la vista terminó de pintarse. */
export function viewReady() {
  compactNow();
}
