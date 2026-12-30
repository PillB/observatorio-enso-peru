// Un navegador de mentira, con lo justo para recorrer las consolas (/admin/) sin Chromium: elementos, eventos que suben,
// formularios, <dialog>, historial, almacén y cookies. No dibuja nada: el ancho, el foco visible y el lector de pantalla
// se prueban con Playwright. Lo que aquí no existe falla con un error, no en silencio.
import { readFileSync } from 'node:fs';

const VACIOS = new Set(['meta', 'link', 'input', 'img', 'br']);
const ENVIAN = new Set(['submit', undefined]);

class Evento {
  constructor(type, datos = {}) { Object.assign(this, { type, bubbles: true, defaultPrevented: false, parado: false }, datos); }
  preventDefault() { this.defaultPrevented = true; }
  stopPropagation() { this.parado = true; }
}

/** El que crea la página: como en un navegador, no sube a los de afuera si no se pide. */
class EventoDePagina extends Evento {
  constructor(type, datos) { super(type, { bubbles: false, ...datos }); }
}

class Receptor {
  #oyentes = new Map();
  addEventListener(tipo, f) { this.#oyentes.set(tipo, new Set([...(this.#oyentes.get(tipo) || []), f])); }
  removeEventListener(tipo, f) { this.#oyentes.get(tipo)?.delete(f); }
  oye(ev) { for (const f of this.#oyentes.get(ev.type) || []) f.call(this, ev); }
  escucha(tipo) { return (this.#oyentes.get(tipo)?.size || 0) > 0; }
}

class Nodo extends Receptor {
  parentNode = null;
  get isConnected() { let n = this; while (n.parentNode) n = n.parentNode; return n === globalThis.document?.raiz; }
  remove() { if (this.parentNode) { const l = this.parentNode.childNodes; l.splice(l.indexOf(this), 1); this.parentNode = null; } }
}

class Texto extends Nodo {
  constructor(s) { super(); this.data = String(s); }
  get textContent() { return this.data; }
}

// --- Selectores: los que usan las consolas --------------------------------------------------------------------------

const PIEZA = /^(?:([a-z][a-z0-9]*|\*)|#([\w-]+)|\.([\w-]+)|\[([\w-]+)(?:(\^?=)(?:"((?:[^"\\]|\\.)*)"|'([^']*)'|([^\]]*)))?\]|:(checked|scope))/i;

const PSEUDO = { scope: (el, raiz) => el === raiz, checked: (el) => el.checked === true };

function pruebaAtributo(el, attr, op, quiere) {
  const v = el.getAttribute(attr);
  if (v === null || !op) return v !== null;
  return op === '=' ? v === quiere : v.startsWith(quiere);
}

function prueba([, tag, id, clase, attr, op, d, s, suelto, seudo], el, raiz) {
  if (tag) return tag === '*' || el.localName === tag.toLowerCase();
  if (id) return el.id === id;
  if (clase) return el.className.split(/\s+/).includes(clase);
  if (seudo) return PSEUDO[seudo](el, raiz);
  return pruebaAtributo(el, attr, op, [d, s, suelto, ''].find((x) => x !== undefined).replace(/\\(.)/g, '$1'));
}

function compuesto(texto) {
  const piezas = [];
  for (let s = texto; s;) {
    const m = PIEZA.exec(s);
    if (!m) throw new Error(`dom-falso no entiende el selector «${texto}»`);
    piezas.push(m);
    s = s.slice(m[0].length);
  }
  return piezas;
}

const partes = (sel) => sel.match(/(?:\[[^\]]*\]|[^\s>])+|>/g);

function cumple(el, pasos, raiz) {
  const [ultimo, ...antes] = pasos;
  if (!compuesto(ultimo).every((p) => prueba(p, el, raiz))) return false;
  if (!antes.length) return true;
  if (antes[0] === '>') return el.parentNode instanceof Elemento && cumple(el.parentNode, antes.slice(1), raiz);
  for (let p = el.parentNode; p instanceof Elemento; p = p.parentNode) if (cumple(p, antes, raiz)) return true;
  return false;
}

const casa = (el, sel, raiz) => sel.split(',').some((s) => cumple(el, partes(s.trim()).reverse(), raiz));

// --- Elementos ---------------------------------------------------------------------------------------------------------

class Elemento extends Nodo {
  childNodes = [];
  atributos = new Map();
  constructor(tag) { super(); this.localName = tag.toLowerCase(); this.valor = undefined; this.marcado = undefined; }

  getAttribute(k) { return this.atributos.get(k) ?? null; }
  setAttribute(k, v) { this.atributos.set(k, String(v)); }
  removeAttribute(k) { this.atributos.delete(k); }
  hasAttribute(k) { return this.atributos.has(k); }
  toggleAttribute(k, si = !this.hasAttribute(k)) { if (si) this.setAttribute(k, ''); else this.removeAttribute(k); }

  get id() { return this.getAttribute('id') ?? ''; }
  set id(v) { this.setAttribute('id', v); }
  get name() { return this.getAttribute('name') ?? ''; }
  get className() { return this.getAttribute('class') ?? ''; }
  set className(v) { this.setAttribute('class', v); }
  get dataset() {
    const clave = (k) => `data-${String(k).replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`)}`;
    return new Proxy(this, { get: (el, k) => el.getAttribute(clave(k)) ?? undefined, set: (el, k, v) => { el.setAttribute(clave(k), v); return true; } });
  }

  get children() { return this.childNodes.filter((n) => n instanceof Elemento); }
  get firstElementChild() { return this.children[0] ?? null; }
  get textContent() { return this.childNodes.map((n) => n.textContent).join(''); }
  set textContent(s) { this.replaceChildren(...(String(s) ? [s] : [])); }
  append(...hijos) {
    for (const x of hijos) { const n = x instanceof Nodo ? x : new Texto(x); n.remove(); n.parentNode = this; this.childNodes.push(n); }
  }
  set innerHTML(s) { this.replaceChildren(...lee(s).childNodes.slice()); }
  replaceChildren(...hijos) { for (const n of [...this.childNodes]) n.remove(); this.append(...hijos); }
  replaceWith(otro) {
    if (!this.parentNode) return;
    otro.remove();
    const l = this.parentNode.childNodes;
    l[l.indexOf(this)] = otro;
    otro.parentNode = this.parentNode;
    this.parentNode = null;
  }
  before(otro) { otro.remove(); const l = this.parentNode.childNodes; l.splice(l.indexOf(this), 0, otro); otro.parentNode = this.parentNode; }
  cloneNode() {
    const c = new this.constructor(this.localName);
    for (const [k, v] of this.atributos) c.setAttribute(k, v);
    c.append(...this.childNodes.map((n) => (n instanceof Texto ? new Texto(n.data) : n.cloneNode())));
    return c;
  }
  get content() { return this; } // <template>
  contains(n) { for (let p = n; p; p = p.parentNode) if (p === this) return true; return false; }

  * dentro() { for (const c of this.children) { yield c; if (c.localName !== 'template') yield* c.dentro(); } }
  matches(sel) { return casa(this, sel, this); }
  closest(sel) { for (let p = this; p instanceof Elemento; p = p.parentNode) if (p.matches(sel)) return p; return null; }
  querySelectorAll(sel) { return [...this.dentro()].filter((el) => casa(el, sel, this)); }
  querySelector(sel) { for (const el of this.dentro()) if (casa(el, sel, this)) return el; return null; }

  focus() { if (this.isConnected) globalThis.document.activeElement = this; }
  scrollIntoView() {}

  // --- Formularios
  get type() { return this.getAttribute('type') ?? undefined; }
  set type(v) { this.setAttribute('type', v); }
  get options() { return this.querySelectorAll('option'); }
  get value() {
    if (this.localName === 'select') { const o = this.options; return (o.find((x) => x.value === this.valor) ?? o[0])?.value ?? ''; }
    if (this.localName === 'option') return this.getAttribute('value') ?? this.textContent;
    return this.valor ?? this.getAttribute('value') ?? (this.localName === 'textarea' ? this.textContent : '');
  }
  set value(v) { this.valor = String(v); }
  get checked() { return this.marcado ?? this.hasAttribute('checked'); }
  set checked(v) {
    if (v && this.type === 'radio') for (const r of globalThis.document.raiz.querySelectorAll('input')) if (r.name === this.name) r.marcado = false;
    this.marcado = Boolean(v);
  }

  dispatchEvent(ev) {
    ev.target ??= this;
    for (let p = this; p && !ev.parado; p = ev.bubbles ? p.parentNode : null) { ev.currentTarget = p; p.oye(ev); }
    return !ev.defaultPrevented;
  }
  requestSubmit(submitter = null) { this.dispatchEvent(new Evento('submit', { submitter })); }
  click() {
    if (this.disabled) return;
    if (!this.dispatchEvent(new Evento('click'))) return;
    if (this.localName === 'button' && ENVIAN.has(this.type)) this.closest('form')?.requestSubmit(this);
    if (this.localName === 'input') cambia(this, this.type === 'radio' ? true : !this.checked);
  }

  // --- <dialog>
  showModal() { this.open = true; }
  // Como en un navegador, `close` llega en otro turno: para entonces el cuadro puede estar abierto otra vez.
  close() { if (this.open) { this.open = false; setTimeout(() => this.dispatchEvent(new Evento('close', { bubbles: false }))); } }
}
for (const k of ['hidden', 'disabled', 'open']) {
  Object.defineProperty(Elemento.prototype, k, { get() { return this.hasAttribute(k); }, set(v) { this.toggleAttribute(k, Boolean(v)); } });
}

function cambia(el, marcado) {
  el.checked = marcado;
  el.dispatchEvent(new Evento('input'));
  el.dispatchEvent(new Evento('change'));
}

// --- Leer el HTML de la página ------------------------------------------------------------------------------------------

const ENTIDAD = { '&amp;': '&', '&lt;': '<', '&gt;': '>', '&nbsp;': '\u00a0', '&quot;': '"', '&#39;': "'" };
const suelta = (s) => s.replace(/&(amp|lt|gt|nbsp|quot|#39);/g, (x) => ENTIDAD[x]);

function lee(html) {
  const raiz = new Elemento('html');
  let en = raiz;
  for (const [, cierre, tag, attrs, texto] of html.replace(/<!--[\s\S]*?-->|<!doctype[^>]*>/gi, '').matchAll(/<(?:\/([a-z0-9]+)|([a-z0-9]+)((?:\s+[\w-]+(?:="[^"]*")?)*)\s*\/?)>|([^<]+)/gi)) {
    if (texto) { if (texto.trim()) en.append(suelta(texto)); continue; }
    if (cierre) { if (cierre !== 'html') en = en.parentNode; continue; }
    if (tag === 'html') continue;
    const el = new Elemento(tag);
    for (const [, k, v] of attrs.matchAll(/([\w-]+)(?:="([^"]*)")?/g)) el.setAttribute(k, suelta(v ?? ''));
    en.append(el);
    if (!VACIOS.has(tag)) en = el;
  }
  return raiz;
}

// --- La ventana -----------------------------------------------------------------------------------------------------------

/** Entradas con su estado y su dirección. `back` avisa después, como en un navegador. */
class Historial {
  constructor(ventana) { this.ventana = ventana; this.entradas = [{ state: null, hash: '' }]; this.i = 0; }
  get state() { return this.entradas[this.i].state; }
  get length() { return this.entradas.length; }
  #hash(url) { return url ? new URL(url, this.ventana.location.href).hash : this.entradas[this.i].hash; }
  pushState(state, _t, url) { this.entradas = [...this.entradas.slice(0, this.i + 1), { state, hash: this.#hash(url) }]; this.i += 1; }
  replaceState(state, _t, url) { this.entradas[this.i] = { state, hash: this.#hash(url) }; }
  go(n) {
    setTimeout(() => {
      if (this.i + n < 0) { this.salio = true; return; }
      if (!this.entradas[this.i + n]) return;
      this.i += n;
      this.ventana.oye(new Evento('popstate', { state: this.state }));
    }, 0);
  }
  back() { this.go(-1); }
  forward() { this.go(1); }
}

function almacen() {
  const m = new Map();
  return { getItem: (k) => m.get(k) ?? null, setItem: (k, v) => m.set(k, String(v)), removeItem: (k) => m.delete(k), get length() { return m.size; } };
}

/**
 * Pone la página `archivo` como el documento global. `atiende(ruta, init)` responde los pedidos;
 * `modo` es como empieza la red.
 * → {doc, ventana, red}: `red.modo` puede ser «bien», «sin» (nada llega) o «pierde» (llega y la respuesta no vuelve).
 */
export function pagina(archivo, { direccion, atiende, guardado = almacen(), modo = 'bien' }) {
  globalThis.document?.ventana?.apaga();
  const raiz = lee(readFileSync(archivo, 'utf8'));
  const ventana = new Receptor();
  const red = { modo, pedidos: [] };
  const url = new URL(direccion);
  const historial = new Historial(ventana);
  ventana.location = { get href() { return url.origin + url.pathname + historial.entradas[historial.i].hash; }, get hash() { return historial.entradas[historial.i].hash; } };
  ventana.history = historial;
  const doc = Object.assign(new Receptor(), {
    raiz, ventana, activeElement: null, documentElement: raiz, createElement: (t) => new Elemento(t),
    get body() { return raiz.querySelector('body'); },
    getElementById: (id) => [...raiz.dentro()].find((el) => el.id === id) ?? null,
    querySelector: (s) => raiz.querySelector(s), querySelectorAll: (s) => raiz.querySelectorAll(s),
  });
  async function fetch(destino, init = {}) {
    const ruta = new URL(destino);
    red.pedidos.push({ ruta: ruta.pathname, method: init.method ?? 'GET', body: init.body });
    if (red.modo === 'sin') throw new TypeError('Failed to fetch');
    const r = await atiende(ruta, init);
    if (red.modo === 'pierde' && init.method === 'POST') throw new TypeError('Failed to fetch');
    return r;
  }
  ventana.apaga = () => { red.modo = 'sin'; };
  Object.assign(globalThis, { document: doc, window: ventana, location: ventana.location, history: historial, localStorage: guardado, fetch, Node: Nodo, Event: EventoDePagina, CSS: { escape: (s) => s.replace(/[^\w-]/g, '\\$&') } });
  globalThis.addEventListener = ventana.addEventListener.bind(ventana);
  globalThis.removeEventListener = ventana.removeEventListener.bind(ventana);
  return { doc, ventana, red, historial, guardado };
}

// --- Lo que hace la persona -----------------------------------------------------------------------------------------------

const oculto = (el) => Boolean(el.closest('[hidden]'));
/** El texto que se ve: sin lo oculto. */
export function seVe(nodo) {
  if (nodo instanceof Texto) return nodo.data;
  if (nodo.hidden || nodo.localName === 'template' || (nodo.localName === 'dialog' && !nodo.open)) return '';
  if (nodo.localName === 'details' && !nodo.open) return seVe(nodo.querySelector('summary'));
  return nodo.childNodes.map(seVe).join(' ').replace(/\s+/g, ' ').trim();
}
export const enPagina = () => seVe(document.raiz);

function uno(lista, que) {
  if (lista.length !== 1) throw new Error(`${lista.length} coincidencias para ${que}. Se ve: ${enPagina().slice(0, 1500)}`);
  return lista[0];
}

export const boton = (texto, en = document.raiz) => uno(en.querySelectorAll('button').filter((b) => !oculto(b) && b.textContent.trim() === texto), `el botón «${texto}»`);
export const hayBoton = (texto, en = document.raiz) => en.querySelectorAll('button').some((b) => !oculto(b) && b.textContent.trim() === texto);

export function campo(etiqueta, en = document.raiz) {
  const l = uno(en.querySelectorAll('label').filter((x) => !oculto(x) && x.textContent.trim() === etiqueta), `la etiqueta «${etiqueta}»`);
  return l.getAttribute('for') ? document.getElementById(l.getAttribute('for')) : l.querySelector('input, select, textarea');
}

export function escribe(el, texto) {
  el.value = texto;
  el.dispatchEvent(new Evento('input'));
  el.dispatchEvent(new Evento('change'));
}

export function tecla(el, key) {
  const sigue = el.dispatchEvent(new Evento('keydown', { key }));
  if (sigue && key === 'Enter' && el.localName === 'input') el.closest('form')?.requestSubmit();
}

/** Espera a que `f` dé algo verdadero; si no, dice qué se veía. */
export async function hasta(f, que = String(f)) {
  for (let i = 0; i < 400; i += 1) {
    const v = f();
    if (v) return v;
    await new Promise((r) => { setTimeout(r, 5); });
  }
  throw new Error(`No pasó: ${que}. Se ve: ${enPagina().slice(0, 1500)}`);
}
export const hastaVer = (texto) => hasta(() => enPagina().includes(texto), `ver «${texto}»`);
