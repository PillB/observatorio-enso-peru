// Cuánto ancho lleva cada sección de «Cómo amaneció»: partes de 100, y no píxeles, para que la misma vista sirva en otra pantalla. Las cuentas son
// puras; ``bordes`` pone el puntero y el teclado sobre el borde entre dos secciones.
import { html } from '../lib/dom.js';

/** Lo de siempre, y lo menos que cada una necesita para que no se corte ningún texto. */
export const NORMAL = { afuera: 46, mapa: 34, adentro: 20 };
export const MINIMO = { afuera: 34, mapa: 28, adentro: 15 };
const PASO = 2;
const CON_FLECHA = { ArrowLeft: -PASO, ArrowRight: PASO, Home: -100, End: 100 };

/** Vistas ya hechas: sin arrastrar nada. ``plegadas``: las que se cierran. */
export const REPARTOS = [
  { id: 'tres', nombre: 'Las tres', plegadas: [], anchos: {} },
  { id: 'externo-mapa', nombre: 'Frente externo y mapa', plegadas: ['adentro'], anchos: {} },
  { id: 'externo', nombre: 'Solo frente externo', plegadas: ['mapa', 'adentro'], anchos: {} },
  { id: 'mapa', nombre: 'Solo el mapa', plegadas: ['afuera', 'adentro'], anchos: {} },
  { id: 'interno', nombre: 'Solo frente interno', plegadas: ['afuera', 'mapa'], anchos: {} },
];
const mismas = (a, b) => [...a].sort().join() === [...b].sort().join();
export const repartoDe = (plegadas, anchos) => REPARTOS.find((r) => mismas(r.plegadas, plegadas.filter((id) => id in NORMAL)) && !Object.keys(anchos).length)?.id || '';

const suma = (l) => l.reduce((t, x) => t + x, 0);
/** Ninguna queda bajo su mínimo: lo que le falta sale de las que tienen de más. Al abrir una plegada, o con un ancho guardado imposible, se cortaría un texto. */
function conMinimos(son) {
  const falta = suma(son.map(([id, n]) => Math.max(0, MINIMO[id] - n))), sobra = suma(son.map(([id, n]) => Math.max(0, n - MINIMO[id])));
  return falta ? son.map(([id, n]) => [id, n < MINIMO[id] ? MINIMO[id] : n - falta * (n - MINIMO[id]) / sobra]) : son;
}
/** Los anchos de las secciones abiertas de un renglón, en partes de 100. ``normal``: los de su diseño. */
export function partes(abiertas, anchos, normal = NORMAL) {
  const son = abiertas.map((id) => anchos[id] ?? normal[id]), todo = suma(son);
  return Object.fromEntries(conMinimos(abiertas.map((id, k) => [id, son[k] / todo * 100])));
}
const unDecimal = (n) => Math.round(n * 10) / 10;
/** Lo que se guarda al cambiar un renglón: sus ``nuevos`` (partes de 100) y, de las que no están en él, el lugar que ya tenían. ``{}`` si quedan los de siempre. */
export function junta(guardados, nuevos, normal = NORMAL) {
  if (!Object.keys(nuevos).length) return {};
  const todas = partes(Object.keys(NORMAL), guardados, normal), libre = 100 - suma(Object.keys(NORMAL).filter((id) => !(id in nuevos)).map((id) => todas[id]));
  const son = Object.fromEntries(Object.keys(NORMAL).map((id) => [id, unDecimal(id in nuevos ? nuevos[id] * libre / 100 : todas[id])]));
  return Object.keys(NORMAL).every((id) => Math.abs(son[id] - normal[id]) < 0.15) ? {} : son;
}
/** Hasta dónde llega ``id`` si solo le quita o le da a ``vecina``. */
export function limites(anchos, id, vecina) {
  const juntas = anchos[id] + anchos[vecina];
  return { min: Math.min(MINIMO[id], anchos[id]), max: Math.max(juntas - MINIMO[vecina], anchos[id]) };
}
/** Lleva ``id`` a ``ancho``, a costa de ``vecina``. Las demás no se mueven y la suma no cambia. */
export function conAncho(anchos, id, vecina, ancho) {
  const { min, max } = limites(anchos, id, vecina), queda = unDecimal(Math.min(max, Math.max(min, ancho)));
  return { ...anchos, [id]: queda, [vecina]: unDecimal(anchos[id] + anchos[vecina] - queda) };
}
const esAncho = (n) => Number.isFinite(n) && n >= 5 && n <= 100;
/** Lo guardado, o lo de siempre si no se entiende. */
export const revisaAnchos = (x) => (x && typeof x === 'object' && Object.keys(x).length > 0 && Object.entries(x).every(([id, n]) => Object.hasOwn(NORMAL, id) && esAncho(n)) ? { ...x } : {});

/** El borde entre dos secciones abiertas: su valor es el ancho de la de la izquierda. */
export function borde(id, vecina, anchos, nombre) {
  const { min, max } = limites(anchos, id, vecina);
  return html`<div class="tb-borde" role="separator" tabindex="0" data-borde="${id}:${vecina}" aria-orientation="vertical" aria-label="Ancho de ${nombre}" aria-valuemin="${Math.round(min)}" aria-valuemax="${Math.round(max)}" aria-valuenow="${Math.round(anchos[id])}" aria-valuetext="${Math.round(anchos[id])} de 100" title="Arrastre para cambiar el ancho; doble clic, el normal"></div>`;
}
/** Pone los anchos donde el estilo los lee. Va en el contenedor, que no se redibuja, y no en el HTML: la página no admite estilos en línea. */
export function ponAnchos(raiz, anchos) {
  for (const id of Object.keys(NORMAL)) {
    if (id in anchos) raiz.style.setProperty(`--ancho-${id}`, String(anchos[id]));
    else raiz.style.removeProperty(`--ancho-${id}`);
  }
}

/** El puntero y el teclado sobre los bordes. ``lee(ids)``: los anchos elegidos de un renglón, y no los medidos: con esos, cada toque de flecha correría el borde un poco más de lo que dice. ``guarda(anchos)``: los nuevos, con ``{}`` los de siempre;
 * ``pliega(id)``: cierra una sección. Mientras se arrastra solo se mueve el estilo: se guarda al soltar, y Escape lo deja como estaba. */
export function bordes({ raiz, lee, guarda, pliega }) {
  const abiertas = (el) => [...el.parentElement.children].filter((x) => x.matches('.tb-panel:not(.tb-plegada)'));
  function mide(el) {
    const son = abiertas(el);
    return { todo: suma(son.map((x) => x.getBoundingClientRect().width)), anchos: lee(son.map((x) => x.dataset.seccion)) };
  }
  const deBorde = (ev) => ev.target.closest?.('[data-borde]');
  const dibuja = (anchos) => { raiz.classList.add('tb-arrastra'); ponAnchos(raiz, anchos); };
  let va = null;
  const esOtro = (ev) => va && ev.pointerId !== va.puntero; // un segundo dedo no mueve ni suelta lo que tomó el primero
  function suelta(queda) {
    if (!va) return;
    const { antes, nuevos } = va;
    va = null;
    raiz.classList.remove('tb-arrastra');
    if (queda && nuevos) guarda(nuevos);
    else ponAnchos(raiz, antes);
  }
  raiz.addEventListener('pointerdown', (ev) => {
    const el = deBorde(ev);
    if (!el || ev.button || (va && !ev.isPrimary)) return;
    suelta(true); // si el dedo anterior se soltó donde no se oye, lo suyo queda
    const [id, vecina] = el.dataset.borde.split(':'), antes = Object.fromEntries(Object.keys(NORMAL).map((x) => [x, raiz.style.getPropertyValue(`--ancho-${x}`)]).filter(([, n]) => n));
    va = { puntero: ev.pointerId, id, vecina, desde: ev.clientX, antes, nuevos: null, ...mide(el) };
    el.setPointerCapture(ev.pointerId);
  });
  raiz.addEventListener('pointermove', (ev) => {
    if (esOtro(ev)) return;
    if (va && !ev.buttons) suelta(true); // se soltó donde no se oye: la pantalla se redibujó y el borde que se tomó ya no está
    if (!va || (!va.nuevos && Math.abs(ev.clientX - va.desde) < 3)) return; // un toque que tiembla no cambia nada
    va.nuevos = conAncho(va.anchos, va.id, va.vecina, va.anchos[va.id] + (ev.clientX - va.desde) / va.todo * 100);
    dibuja(va.nuevos);
  });
  const doc = raiz.ownerDocument; // un dedo que se suelta fuera de la hoja, o cuando su borde ya no está, solo se oye aquí
  doc.addEventListener('pointerup', (ev) => { if (!esOtro(ev)) suelta(true); });
  doc.addEventListener('pointercancel', (ev) => { if (!esOtro(ev)) suelta(false); });
  /** La pantalla se redibujó y el borde que se tomó ya no está: sigue en el nuevo; si no hay, lo movido queda y termina. */
  doc.addEventListener('lostpointercapture', (ev) => {
    if (!va || esOtro(ev)) return;
    try { raiz.querySelector(`[data-borde="${va.id}:${va.vecina}"]`).setPointerCapture(va.puntero); } catch { suelta(true); }
  });
  raiz.addEventListener('dblclick', (ev) => { if (deBorde(ev)) guarda({}); });
  raiz.addEventListener('keydown', (ev) => {
    if (ev.key === 'Escape') { suelta(false); return; }
    const el = deBorde(ev);
    if (!el || (ev.key !== 'Enter' && !(ev.key in CON_FLECHA))) return;
    ev.preventDefault();
    const [id, vecina] = el.dataset.borde.split(':');
    if (ev.key === 'Enter') { pliega(id); return; }
    const { anchos } = mide(el);
    guarda(conAncho(anchos, id, vecina, anchos[id] + CON_FLECHA[ev.key]));
  });
}
