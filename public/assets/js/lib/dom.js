// Utilidades DOM mínimas y seguras. Todo texto que proviene de datos
// externos pasa por esc() antes de llegar a innerHTML.

const ESC = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };

export function esc(value) {
  if (value === null || value === undefined) return '';
  return String(value).replace(/[&<>"']/g, (c) => ESC[c]);
}

/** Plantilla etiquetada: escapa todas las interpolaciones salvo las marcadas con raw(). */
export function html(strings, ...values) {
  let out = '';
  strings.forEach((s, i) => {
    out += s;
    if (i < values.length) out += toHtml(values[i]);
  });
  return new Raw(out);
}

class Raw {
  constructor(s) { this.s = s; }
  toString() { return this.s; }
}

export function raw(s) { return new Raw(s); }

function toHtml(v) {
  if (v instanceof Raw) return v.s;
  if (Array.isArray(v)) return v.map(toHtml).join('');
  if (v === false || v === null || v === undefined) return '';
  return esc(v);
}

/** Solo permite URLs http(s) o relativas; cualquier otra cosa se neutraliza. */
export function safeUrl(u) {
  if (!u) return '#';
  try {
    const url = new URL(u, document.baseURI);
    return url.protocol === 'https:' || url.protocol === 'http:' ? url.href : '#';
  } catch {
    return '#';
  }
}

export const $ = (sel, root = document) => root.querySelector(sel);
export const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

/** La pestaña de una dirección: «#/memoria?area=20» → «memoria», «#/» y «» → «». */
export const routeOf = (hash) => String(hash || '').replace(/^#\/?/, '').split('?')[0];

let CURRENT = null; // el último que creó routeOwner
/**
 * El dueño de la dirección de una vista pintada (E26). Se crea cuando la vista se pinta y recuerda la dirección que
 * vio; la vista solo la reescribe (sus filtros) mientras la dirección siga siendo esa, o la que ella misma escribió.
 *
 * Por qué no basta con mirar la pestaña: el navegador cambia la dirección en el acto y encola el «hashchange» como una
 * tarea aparte (HTML, «update document for history step application»), y ``replaceState`` no dispara ninguno. En ese
 * hueco la vista vieja sigue en el documento; si escribe, el enrutador lee lo escrito y la vuelve a pintar. Pasó con
 * otra pestaña (Memoria sobre Mi zona: las publicaciones del 11 y 14 dic 2026) y pasa con la misma (un enlace a otra
 * Memoria mientras la anterior espera el reparto A/B). Cualquier cambio que no hizo la vista la deja sin dueño.
 * Se conserva ``history.state``: ahí está la seña del lugar de la persona en este paso (lib/ruta.js).
 */
export function routeOwner(route, loc = location, hist = history) {
  let seen = loc.hash;
  const owns = () => routeOf(loc.hash) === route && loc.hash === seen;
  return (CURRENT = {
    owns,
    /** Escribe «#/route?query» si la vista sigue siendo dueña. Devuelve si la dirección quedó así. */
    replace(query = '') {
      if (!owns()) return false;
      const q = String(query);
      const h = `#/${route}${q ? `?${q}` : ''}`;
      if (loc.hash !== h) {
        try { hist.replaceState(hist.state, '', h); } catch { return false; } // sin historial (un marco de pruebas)
      }
      seen = loc.hash;
      return true;
    },
    /** Escribe un solo filtro y deja los demás como están en la dirección. */
    set(key, value) {
      const q = new URLSearchParams(loc.hash.split('?')[1] || '');
      q.set(key, value);
      return this.replace(q);
    },
  });
}

let senas = () => null;
/** ``fn`` da las señas (``history.state``) del paso que se agrega: con ellas, Atrás devuelve a la persona a donde estaba (lib/ruta.js). */
export const conSenas = (fn) => { senas = fn; };

/** Un paso más en el historial dentro de la misma pestaña, para que Atrás vuelva a lo anterior. No escribe si la dirección ya es
 * de otra pestaña: es el mismo hueco de E26, y aquí lo abría una lista que abre su lugar un momento después de tocarla. Devuelve
 * si la dirección quedó así. */
export function pushRoute(route, query = '', loc = location, hist = history) {
  if (routeOf(loc.hash) !== route) return false;
  const h = `#/${route}${query ? `?${query}` : ''}`;
  if (loc.hash === h) return true;
  try { hist.pushState(senas(), '', h); } catch { loc.hash = h; } // sin historial (un marco): la dirección de siempre
  return true;
}

/**
 * Anota en la dirección un filtro de una parte de la vista pintada (el mapa de Noticias: qué vista muestra). Lo escribe el
 * dueño de esa vista: con uno propio, la página vería una dirección que no escribió y dejaría de anotar los demás filtros.
 * ``el``: la parte; si ya no está en la página, la dirección es de otra (E25). Devuelve si quedó anotado.
 */
export const noteInRoute = (el, key, value) => Boolean(el.isConnected && CURRENT?.set(key, value));

// Dónde estaba el puntero en el evento anterior y en el último (ver ``pointerMoved``). Lo anota un oyente en captura
// sobre el documento, que corre antes que el de cualquier mapa.
const PTR = { px: NaN, py: NaN, x: NaN, y: NaN };
/** Anota cada evento de puntero en ``ptr``. Exportada para probarla sin navegador. */
export function trackPointer(ptr, e) {
  ptr.px = ptr.x; ptr.py = ptr.y; ptr.x = e.clientX; ptr.y = e.clientY;
}
if (typeof document !== 'undefined') {
  for (const t of ['pointermove', 'pointerdown', 'pointerup']) document.addEventListener(t, (e) => trackPointer(PTR, e), { capture: true, passive: true });
}

/**
 * Si un ``pointermove``/``mouseover`` viene de que la persona movió el puntero, y no de que la página se movió debajo
 * de un puntero quieto. WebKit (y Chromium al desplazar) mandan un ``pointermove`` cuando el contenido cambia bajo el
 * puntero: tras tocar «Siguiente» en el tutorial de un iPhone, el mapa que se redibujó debajo abría su tooltip donde
 * estaba el botón, encima de la ventana del tutorial (CI de PR #183, 14 dic 2026). Mismo lugar que el evento anterior
 * = no se movió. Un evento que arma la página (la demostración del tutorial, ``isTrusted`` falso) siempre cuenta: si
 * no, repetir la demostración en el mismo punto no volvería a abrir el tooltip. ``ptr`` es para las pruebas.
 */
export function pointerMoved(e, ptr = PTR) {
  return !e.isTrusted || !(e.clientX === ptr.px && e.clientY === ptr.py);
}

/**
 * Lee (`storage(k)` → texto o null), guarda (`storage(k, v)`) o borra (`storage(k, null)`) en este navegador. Al guardar o
 * borrar devuelve si quedó hecho: con los datos de sitios bloqueados o sin espacio no queda, y quien muestra una elección
 * como guardada tiene que decirlo.
 */
export function storage(key, value) {
  try {
    if (value === undefined) return localStorage.getItem(key);
    if (value === null) localStorage.removeItem(key);
    else localStorage.setItem(key, value);
    return localStorage.getItem(key) === (value === null ? null : String(value));
  } catch { /* modo privado o almacenamiento bloqueado */ }
  return value === undefined ? null : false;
}

/**
 * Un tooltip de mapa que cae encima de la ventana del tutorial (tour.js) se muda al otro lado del punto (debajo,
 * encima o a un costado), dentro de la pantalla. La ventana del tutorial no se mueve por él: el tutorial la puso
 * junto a lo que explica.
 */
export function clearOfTour(tip, x, y) {
  const pop = document.querySelector('.tour-pop:not(.tour-moving)');
  if (!pop || tip.hidden) return;
  const P = pop.getBoundingClientRect();
  const hit = (l, t, w, h) => l < P.right && P.left < l + w && t < P.bottom && P.top < t + h;
  const tw = tip.offsetWidth, th = tip.offsetHeight, vw = document.documentElement.clientWidth, vh = document.documentElement.clientHeight;
  const cur = [parseFloat(tip.style.left) || 0, parseFloat(tip.style.top) || 0];
  if (!hit(cur[0], cur[1], tw, th)) return;
  const cx = Math.max(8, Math.min(vw - tw - 8, x - tw / 2)), cy = Math.max(8, Math.min(vh - th - 8, y - th / 2));
  const spots = [[cx, y + 24], [cx, y - th - 24], [x + 18, cy], [x - tw - 18, cy]];
  const ok = spots.find(([l, t]) => l >= 8 && t >= 8 && l + tw <= vw - 8 && t + th <= vh - 8 && !hit(l, t, tw, th));
  if (ok) { tip.style.left = `${ok[0]}px`; tip.style.top = `${ok[1]}px`; }
}
