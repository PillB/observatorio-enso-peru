// La dirección de la página: qué pide y dónde estaba la persona en cada paso del historial.
//
// Una dirección puede pedir tres cosas. Confundirlas causaba casi todos los saltos del sitio (diciembre de 2026):
//   otra pestaña              #/noticias        se pinta, empieza arriba y el foco pasa a su contenido
//   otro estado de la misma   #/zona?area=20    la página se queda como está: lugar, foco, listas abiertas, texto
//   una parte de la página    #bol-privacy      se muestra esa parte; la pestaña no cambia
// Y volver (Atrás, Adelante, recargar) devuelve al lugar donde la persona estaba (lib/lugar.js).
//
// ``history.state`` lleva dos señas propias: ``lugar``, una por paso del historial, y ``pagina``, la misma para los
// pasos que comparten lo pintado (saltar a una parte de la página agrega un paso, para que Atrás vuelva de ella).

import { $, routeOf } from './dom.js';

/** En qué pestaña vive cada parte con nombre: para un enlace «#bol-sub» abierto en otra ventana. */
const PESTANA_DE = [['bol-', 'boletin'], ['zn-', 'zona'], ['hz-', 'memoria'], ['src-', 'metodologia'], ['qa-', 'asistente']];
export const pestanaDe = (id) => (PESTANA_DE.find(([p]) => id.startsWith(p)) || ['', ''])[1];

const descifra = (t) => { try { return decodeURIComponent(t); } catch { return t; } };

/** Qué pide una dirección: ``{ vista }``, ``{ parte }`` (un id de la página) o ``{ vista: '', falta }`` si no existe. */
export function leeDireccion(hash, esVista) {
  const nombre = routeOf(hash);
  if (esVista(nombre)) return { vista: nombre };
  return String(hash).startsWith('#/') ? { vista: '', falta: descifra(nombre) } : { parte: descifra(String(hash).slice(1)) };
}

// ---------------------------------------------------------------------------
// El historial
// ---------------------------------------------------------------------------
const CLAVE = 'enso-lugares';
const MAX = 40;
const lugares = new Map();
let ahora = '';   // la seña ``lugar`` del paso que se ve
let pagina = '';  // la seña ``pagina`` de lo pintado
let n = 0;

const nueva = () => `${Date.now().toString(36)}-${(n += 1)}`;

/** Pone las señas en el paso actual sin tocar la dirección. */
function marca(que) {
  ahora = nueva();
  try { history[que]({ lugar: ahora, pagina }, ''); } catch { /* sin historial (un marco de pruebas) */ }
}

/** Lo que sobrevive a recargar o a salir del sitio y volver: solo la altura de la página, nunca lo escrito. */
const ligero = ({ y, alto, ancla }) => ({ y, alto, ancla });

function anota(lugar) {
  if (!ahora || !lugar) return;
  lugares.delete(ahora);
  lugares.set(ahora, lugar);
  if (lugares.size > MAX) lugares.delete(lugares.keys().next().value);
}

function recuerda() {
  try {
    for (const [k, v] of JSON.parse(sessionStorage.getItem(CLAVE) || '[]')) lugares.set(k, v);
  } catch { /* almacenamiento bloqueado o de otra versión: se empieza sin lugares */ }
}

/** Al abrir la página. Devuelve el lugar donde estaba la persona si recargó o volvió de otro sitio; si no, null. */
export function empieza(toma) {
  try { history.scrollRestoration = 'manual'; } catch { /* navegador antiguo */ }
  recuerda();
  addEventListener('pagehide', () => {
    anota(toma());
    try { sessionStorage.setItem(CLAVE, JSON.stringify([...lugares].map(([k, v]) => [k, ligero(v)]))); } catch { /* lleno o bloqueado */ }
  });
  const s = history.state;
  pagina = s?.pagina || nueva();
  if (!s?.lugar) { marca('replaceState'); return null; }
  ahora = s.lugar;
  return lugares.get(ahora) || null;
}

/**
 * La dirección cambió: guarda dónde estaba la persona en el paso que deja y devuelve su lugar en el que llega, si ya
 * había estado en él (Atrás, Adelante). Un paso nuevo recibe sus señas. Se puede llamar dos veces por el mismo cambio
 * («popstate» y «hashchange»): la segunda no vuelve a guardar.
 */
export function llega(toma) {
  const s = history.state;
  if (s?.lugar === ahora) return lugares.get(ahora) || null;
  anota(toma());
  pagina = s?.pagina || nueva();
  if (!s?.lugar) { marca('replaceState'); return null; }
  ahora = s.lugar;
  return lugares.get(ahora) || null;
}

/** Atrás o Adelante entre dos pasos que comparten lo pintado: no hay que pintar nada, solo volver al lugar. */
export const mismaPagina = () => Boolean(history.state?.lugar) && history.state.pagina === pagina && history.state.lugar !== ahora;

/** Un paso más en el historial con la misma dirección: Atrás vuelve al lugar donde se tocó el enlace. */
export function paso(toma) {
  anota(toma());
  marca('pushState');
}

/** Deja en la barra la dirección ``hash`` en el paso actual. */
export function corrige(hash) {
  try { history.replaceState(history.state, '', hash || '#/'); } catch { /* sin historial */ }
}

/** Alguien escribió «#una-parte» en la barra: ese paso ya existe; vuelve a decir la dirección de la vista, ``antes``. */
export function parte(toma, antes) {
  corrige(antes);
  anota(toma());
  marca('replaceState');
}

// ---------------------------------------------------------------------------
// Una parte de la página
// ---------------------------------------------------------------------------
/** Muestra ``el`` entero a la persona: abre lo que lo pliega, lo lleva bajo la cabecera fija y le pasa el foco. */
export function muestra(el, { suave = false } = {}) {
  document.dispatchEvent(new CustomEvent('fold:reveal', { detail: el }));
  for (let d = el.closest('details'); d; d = d.parentElement?.closest('details')) if (d !== el) d.open = true;
  if (el.localName === 'details') el.open = true;
  el.scrollIntoView({ block: 'start', behavior: suave ? 'smooth' : 'instant' });
  const foco = el.localName === 'details' ? $('summary', el) : el;
  if (foco.tabIndex < 0 && !foco.hasAttribute('tabindex')) foco.tabIndex = -1;
  foco.focus({ preventScroll: true });
}

/** El enlace de esta página que se tocó, o null si es de otro tipo o el navegador debe abrirlo a su manera. */
export function enlaceInterno(e) {
  if (e.defaultPrevented || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return null;
  const a = e.target.closest?.('a[href^="#"]');
  return a && a.target !== '_blank' && !a.hasAttribute('download') ? a : null;
}
