// Dónde está la persona en la página, para devolverla ahí cuando la vista se pinta de nuevo o cuando vuelve con Atrás.
//
// Un lugar es: el título que tiene a la vista y a qué altura (sirve aunque lo de arriba cambie de alto), el control con
// el foco, lo que abrió (detalles, secciones y listas de la versión B), lo que escribió y lo que eligió. Todo vive en la
// memoria de esta página; al recargar solo queda la altura (lib/ruta.js).

import { $, $$ } from './dom.js';

const corto = (t) => (t || '').replace(/\s+/g, ' ').trim().slice(0, 90);
const textoDe = (el) => corto((el.localName === 'details' ? $(':scope > summary', el) : el)?.textContent);

/** Su lugar entre los hermanos de la misma etiqueta: no cambia si entre medio se agrega un botón o una nota. */
function numero(el) {
  let n = 1;
  for (let e = el.previousElementSibling; e; e = e.previousElementSibling) if (e.localName === el.localName) n += 1;
  return n;
}

/** Cómo volver a encontrar ``el`` en la misma vista pintada otra vez: el camino desde el id más cercano, y su texto. */
export function sena(el, raiz) {
  const pasos = [];
  let e = el;
  for (; e && e !== raiz && !e.id; e = e.parentElement) pasos.unshift(`${e.localName}:nth-of-type(${numero(e)})`);
  pasos.unshift(e?.id ? `#${CSS.escape(e.id)}` : 'main');
  return { camino: pasos.join(' > '), etiqueta: el.localName, texto: textoDe(el) };
}

/** El elemento de una seña. ``exacto``: tiene que decir lo mismo (una lista filtrada pone otra noticia en su sitio), salvo
 * que tenga su propio id: «Avisos en Piura» y «Avisos en Lima» son la misma parte de la página. */
export function busca(s, raiz, exacto = true) {
  const el = $(s.camino);
  if (el && raiz.contains(el) && (!exacto || s.camino === `#${CSS.escape(el.id)}` || textoDe(el) === s.texto)) return el;
  if (!s.texto) return null;
  return $$(s.etiqueta, raiz).find((x) => textoDe(x) === s.texto) || null;
}

// ---------------------------------------------------------------------------
// Tomar el lugar
// ---------------------------------------------------------------------------
const TITULOS = 'h1, h2, h3, h4, summary, legend';

/** Cuánto le falta a un título para estar justo bajo la cabecera. Uno que ya quedó arriba cuenta cuatro veces más. */
function lejania(dy, borde) {
  if (dy < borde - 4) return (borde - dy) * 4;
  return dy < innerHeight ? dy - borde : Infinity;
}

/** El control que la persona está usando, si lo tiene a la vista. */
function enUso(raiz, borde) {
  const el = document.activeElement;
  if (!el || el === raiz || !raiz.contains(el)) return null;
  const { top, bottom } = el.getBoundingClientRect();
  return bottom > borde && top < innerHeight ? el : null;
}

/** Lo que no debe moverse: el control en uso o el título más cercano al borde de la cabecera (primero uno que se vea; si
 * no hay, el último que quedó arriba). */
function ancla(raiz) {
  const borde = $('.site-header')?.getBoundingClientRect().bottom || 0;
  const uso = enUso(raiz, borde);
  if (uso) return { ...sena(uso, raiz), dy: uso.getBoundingClientRect().top };
  const [mejor] = $$(TITULOS, raiz).filter((el) => el.getClientRects().length)
    .map((el) => { const dy = el.getBoundingClientRect().top; return { el, dy, lejos: lejania(dy, borde) }; })
    .filter((x) => x.lejos < Infinity).sort((a, b) => a.lejos - b.lejos);
  return mejor ? { ...sena(mejor.el, raiz), dy: mejor.dy } : null;
}

const ESCRIBE = ['text', 'search', 'email', 'tel', 'url', 'textarea'];
const SIN_GUARDAR = ['hidden', 'password', 'file', 'submit', 'button', 'reset'];
const deMarcar = (el) => el.type === 'checkbox' || el.type === 'radio';
const valor = (el) => (deMarcar(el) ? el.checked : el.value);
/** Un formulario que se envía (la suscripción, la pregunta): lo suyo lo escribió la persona, no sale de la dirección. */
const deFormulario = (el) => Boolean(el.form && $('[type="submit"]', el.form));

// La casilla de aceptación no se repone: aceptar es cosa de cada persona, cada vez.
const campos = (raiz) => $$('input, select, textarea', raiz).filter((el) => !SIN_GUARDAR.includes(el.type) && el.name !== 'acepto')
  .map((el) => ({ sena: sena(el, raiz), v: valor(el), propio: deFormulario(el) }));

const PULSADOS = 'button[aria-pressed="true"], button[aria-expanded="true"]:not(.fold-btn, .clip-btn)';
const ABIERTOS = 'details[open]';
const DESPLEGADOS = '.foldable:not(.folded), ul[data-clip]:not(.clipped)';

/** El lugar de la persona en ``raiz`` (la vista pintada). */
export function tomaLugar(raiz) {
  const foco = document.activeElement;
  const senas = (sel) => $$(sel, raiz).map((el) => sena(el, raiz));
  return {
    y: Math.round(scrollY), alto: raiz.offsetHeight, ancla: scrollY > 0 ? ancla(raiz) : null,
    foco: foco && foco !== raiz && raiz.contains(foco) ? sena(foco, raiz) : null,
    campos: campos(raiz), pulsados: senas(PULSADOS), abiertos: senas(ABIERTOS), desplegados: senas(DESPLEGADOS),
  };
}

// ---------------------------------------------------------------------------
// Volver al lugar
// ---------------------------------------------------------------------------
const avisa = (el, ...tipos) => tipos.forEach((t) => el.dispatchEvent(new Event(t, { bubbles: true })));

/** El valor con que la vista dibujó el campo, antes de que nadie lo toque. */
function deFabrica(el) {
  if (deMarcar(el)) return el.defaultChecked;
  if (el.localName !== 'select') return el.defaultValue;
  return ([...el.options].find((o) => o.defaultSelected) || el.options[0])?.value;
}

function pon(el, v, avisar) {
  if (deMarcar(el)) el.checked = v; else el.value = v;
  if (avisar) avisa(el, 'input', 'change');
}

/** ``misma``: es la misma dirección, así que vuelve todo. Si es otra, lo que sale de ella manda (el lugar elegido, los
 * filtros) y solo vuelve lo que la persona escribió en un formulario y sigue sin tocar. */
function vuelveCampo({ sena: s, v, propio }, raiz, misma, tocados) {
  const el = busca(s, raiz, false);
  if (!el || el === document.activeElement || valor(el) === v || tocados.has(sena(el, raiz).camino) || tocados.has(`grupo:${el.name}`)) return;
  if (misma || (propio && valor(el) === deFabrica(el))) pon(el, v, propio || !ESCRIBE.includes(el.type)); // un buscador no vuelve a buscar solo
}

const apagado = (b) => b.getAttribute('aria-pressed') === 'false' || b.getAttribute('aria-expanded') === 'false';

/** Abre un detalle que estaba abierto, salvo que la persona ya haya tocado su título. */
function reabre(d, raiz, tocados) {
  const titulo = d && $(':scope > summary', d);
  if (d && !(titulo && tocados.has(sena(titulo, raiz).camino))) d.open = true;
}

function vuelveLoAbierto(lugar, raiz, tocados) {
  for (const s of lugar.abiertos || []) reabre(busca(s, raiz), raiz, tocados);
  for (const s of tocados.has('plegado') ? [] : lugar.desplegados || []) {
    const el = busca(s, raiz, false);
    if (el) document.dispatchEvent(new CustomEvent('fold:reveal', { detail: el }));
  }
}

/** Vuelve a pulsar los filtros y pestañas, salvo que la persona ya haya pulsado un botón mientras cargaba. */
function vuelvePulsados(lugar, raiz, tocados) {
  if (tocados.has('boton')) return;
  for (const s of lugar.pulsados || []) { const b = busca(s, raiz); if (b && apagado(b)) b.click(); }
}

/** Con el dedo no se enfoca una casilla de texto: abriría el teclado del teléfono sin que nadie lo pida. */
const abreTeclado = (el) => ESCRIBE.includes(el.type) && matchMedia('(pointer: coarse)').matches;

function vuelveFoco(s, raiz) {
  if (![document.body, raiz, null].includes(document.activeElement)) return; // la persona ya está en otra cosa
  if (!s) return; // no había foco que devolver (al recargar): el primer Tab sigue llevando a «Saltar al contenido»
  const el = busca(s, raiz, false);
  if (el && !abreTeclado(el)) el.focus({ preventScroll: true });
  if (document.activeElement === document.body) raiz.focus({ preventScroll: true });
}

/** Repone en la vista ya lista lo que la persona había abierto, escrito y elegido, y su foco. */
export function repone(lugar, raiz, { misma = true, tocados = new Set() } = {}) {
  for (const c of lugar.campos || []) vuelveCampo(c, raiz, misma, tocados);
  if (misma) vuelvePulsados(lugar, raiz, tocados);
  vuelveLoAbierto(lugar, raiz, tocados);
  vuelveFoco(lugar.foco, raiz);
}

/** Qué cambió la persona con un toque: el control, y si fue un botón, uno de plegar o una opción de un grupo. */
function marcas(el, tipo, raiz) {
  const control = el.closest('input, select, textarea, button, summary');
  if (!control) return [];
  const otras = [];
  if (tipo === 'click' && control.localName === 'button') otras.push(control.matches('.fold-btn, .clip-btn') ? 'plegado' : 'boton');
  if (control.type === 'radio') otras.push(`grupo:${control.name}`);
  return [sena(control, raiz).camino, ...otras];
}

/** Lo que la persona cambia mientras la vista se termina de cargar: eso ya no se repone, manda lo último que hizo. */
function anotaToques(raiz) {
  const tocados = new Set(), fin = new AbortController();
  const anota = (e) => { if (e.isTrusted) marcas(e.target, e.type, raiz).forEach((m) => tocados.add(m)); };
  for (const t of ['input', 'change', 'click']) raiz.addEventListener(t, anota, { capture: true, signal: fin.signal });
  return { tocados, fin: () => fin.abort() };
}

const GESTOS = ['wheel', 'touchstart', 'pointerdown', 'keydown'];
let actual = null;

/**
 * Lleva la página a ``lugar`` y la sostiene mientras llega el resto de la vista, hasta que la persona haga algo.
 * Mientras tanto la vista conserva el alto que tenía: así la altura existe desde el primer momento y el pie no salta.
 * ``firme`` (Atrás, recargar): su lugar manda sobre el desplazamiento que la vista haga al abrirse. Si no es firme, una
 * vista que va a su propia meta («?suscribir», «?fuentes=todas») se queda en ella.
 */
export function sostiene(raiz, lugar, { firme = true } = {}) {
  actual?.suelta();
  const oyentes = new AbortController(), toques = anotaToques(raiz), direccion = location.hash;
  let el = null, y = null, libre = false, lista = false, cuadro = 0;
  // Solo quita lo suyo: el reloj de una vista anterior no puede soltar el alto de la que se está sosteniendo ahora.
  const quita = () => { if (actual !== h) return; raiz.style.minHeight = ''; document.body.style.overflowAnchor = ''; actual = null; };
  // Con el ratón o el dedo, el alto se quita después del clic: quitarlo al apoyar movía el botón bajo el puntero y el
  // clic caía al lado.
  const trasElClic = () => ['pointerup', 'pointercancel'].forEach((t) => addEventListener(t, () => setTimeout(quita), { capture: true, once: true }));
  const suelta = (e) => { libre = true; cancelAnimationFrame(cuadro); oyentes.abort(); if (lista) (e?.type === 'pointerdown' ? trasElClic : quita)(); };
  /** Alguien más movió la página: la vista, que va a su propia meta, o la barra de desplazamiento. */
  const movida = () => (!firme || lista) && y !== null && Math.abs(scrollY - y) > 2;
  /** La altura que deja el título donde estaba o, si ya no está, la que tenía la página. */
  const altura = () => {
    if (!el?.isConnected) el = lugar.ancla && busca(lugar.ancla, raiz);
    return el?.getClientRects().length ? scrollY + el.getBoundingClientRect().top - lugar.ancla.dy : lugar.y;
  };
  /** Un cuadro: si alguien más movió la página, se la deja; si no, a su lugar. */
  const lleva = () => {
    if (libre) return;
    if (movida()) { suelta(); return; }
    scrollTo({ top: altura(), behavior: 'instant' });
    y = scrollY;
  };
  const sigue = () => { lleva(); if (!libre) cuadro = requestAnimationFrame(sigue); };
  const h = {
    /** La vista terminó: vuelve lo abierto, lo escrito y el foco. Lo que eso mueva también se acomoda. */
    termina({ misma = true } = {}) {
      if (!libre && lugar.ancla) { const a = busca(lugar.ancla, raiz); if (a) document.dispatchEvent(new CustomEvent('fold:reveal', { detail: a })); }
      toques.fin();
      // Si la persona ya abrió otra cosa mientras cargaba, es otra dirección: reponer las listas de antes la devolvía al lugar anterior.
      const seFue = toques.tocados.size > 0 && location.hash !== direccion;
      repone(lugar, raiz, { misma: misma && !seFue, tocados: toques.tocados });
      lleva();
      lista = true;
      if (libre) quita(); else setTimeout(suelta, 1200);
    },
    /** Otra vista ocupa su lugar: no queda nada de esta. */
    suelta() { lista = true; suelta(); },
    /** La vista se dejó antes de terminar: su ``termina`` no llegará, así que deja de anotar toques. */
    descarta() { toques.fin(); h.suelta(); },
  };
  actual = h;
  raiz.style.minHeight = `${lugar.alto || 0}px`;
  document.body.style.overflowAnchor = 'none'; // el navegador también acomoda por su cuenta: dos a la vez se pasan
  for (const g of GESTOS) addEventListener(g, suelta, { capture: true, passive: true, signal: oyentes.signal });
  sigue();
  return h;
}

/** Si ahora se está llevando la página al lugar de la persona. */
export const sostenido = () => actual !== null;

/** Deja de sostener lo que hubiera (una pestaña nueva empieza arriba). */
export const sueltaTodo = () => actual?.suelta();

// ---------------------------------------------------------------------------
// Lo que dura toda la visita
// ---------------------------------------------------------------------------
const VISITA = new Map();

/** Guarda y repone lo que una vista marca con ``data-conserva`` (la conversación del Asistente) mientras dure la visita,
 * también si la persona vuelve por el menú y no con Atrás. Es HTML que la propia vista ya escribió con sus escapes. */
export function conserva(raiz, vista) {
  $$('[data-conserva][id]', raiz).forEach((el) => {
    // Una respuesta que aún se buscaba no llegará nunca a la copia: se quita la pregunta, no queda «Buscando…».
    const copia = el.cloneNode(true);
    $$('.qa-wait, [data-pendiente]', copia).forEach((w) => w.closest('.qa-turn')?.remove());
    VISITA.set(`${vista}#${el.id}`, copia.innerHTML);
  });
}
export function reponeVisita(raiz, vista) {
  $$('[data-conserva][id]', raiz).forEach((el) => { const v = VISITA.get(`${vista}#${el.id}`); if (v) el.innerHTML = v; });
}
