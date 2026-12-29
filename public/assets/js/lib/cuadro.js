// El cuadro que acompaña al puntero o al foco en el mapa de alertas (WCAG 1.4.13: se quita con Escape sin mover el foco).
//
// Reglas, con lo que las motivó (25-12-2026):
// - Con el dedo no se abre. Al tocar Puno en un teléfono, el foco que vuelve al departamento abría un cuadro de 902 px
//   en una pantalla de 844, que no se podía recorrer ni cerrar. El dedo elige el departamento y el detalle sale abajo.
// - Con el teclado es corto y va a un lado de la forma, sin taparla: antes tapaba hasta el 42 % de la región elegida.
// - Nunca pasa del alto de la ventana: si el completo no cabe, sale el corto.
// - Escape lo quita, y no vuelve hasta salir de esa forma.

import { clearOfTour, pointerMoved } from './dom.js';

const MARGEN = 8;

/** Cómo llegó la persona: con «key» o con «pointer». Sin nada todavía, teclado: el foco que mueve un lector cuenta. */
const entrada = { por: 'key' };
/** Anota por dónde llegó cada gesto. Exportada para probarla sin navegador. */
export function anota(e, reg = entrada) {
  if (e.type === 'pointerdown') reg.por = 'pointer';
  else if (!['Shift', 'Control', 'Alt', 'Meta'].includes(e.key)) reg.por = 'key';
}
if (typeof document !== 'undefined') for (const t of ['pointerdown', 'keydown']) document.addEventListener(t, anota, { capture: true, passive: true });

/** Si lo último que usó la persona fue el teclado (o nada). */
export const conTeclado = () => entrada.por === 'key';

const entre = (v, min, max) => Math.max(min, Math.min(max, v));

/** El sitio del cuadro (``w``×``h``) junto al cursor: a un lado; en una pantalla angosta, debajo o encima. */
export function junto(x, y, w, h, vw, vh) {
  const top = entre(y - h / 2, MARGEN, Math.max(MARGEN, vh - h - MARGEN));
  if (x + 18 + w <= vw - MARGEN) return { left: x + 18, top };
  if (x - w - 18 >= MARGEN) return { left: x - w - 18, top };
  const left = entre(x - w / 2, MARGEN, Math.max(MARGEN, vw - w - MARGEN));
  return { left, top: y + 24 + h < vh ? y + 24 : Math.max(MARGEN, y - h - 24) };
}

/** Cuánto se cruzan dos cajas, en px². */
const cruce = (a, b) => Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left)) * Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top));

/** El sitio del cuadro alrededor de una forma (su caja ``r``) sin taparla: derecha, izquierda, debajo o encima. Si
 * ninguno cabe entero en la ventana, el que menos la tapa. */
export function alrededor(r, w, h, vw, vh) {
  const maxL = Math.max(MARGEN, vw - w - MARGEN), maxT = Math.max(MARGEN, vh - h - MARGEN);
  const cy = (r.top + r.bottom - h) / 2, cx = (r.left + r.right - w) / 2, g = 12;
  const sitios = [[r.right + g, cy], [r.left - w - g, cy], [cx, r.bottom + g], [cx, r.top - h - g]]
    .map(([l, t]) => ({ left: entre(l, MARGEN, maxL), top: entre(t, MARGEN, maxT) }))
    .map((s) => ({ ...s, tapa: cruce(r, { left: s.left, top: s.top, right: s.left + w, bottom: s.top + h }) }));
  const { left, top } = sitios.reduce((m, s) => (s.tapa < m.tapa ? s : m));
  return { left, top };
}

/**
 * Monta el cuadro de ``el`` (una vez: ``el`` se redibuja por dentro). ``forma(target)``: el elemento con cuadro bajo el
 * puntero o el foco, o null. ``texto(forma, corto)``: su html. ``alAbrir(forma)``: para contar el uso.
 * Devuelve ``quita``, y ``callado(fn)``, que mueve el foco sin abrir el cuadro.
 */
export function montarCuadro(el, { caja, forma, texto, alAbrir = () => {} }) {
  // ``abierto``: la forma del cuadro que se ve; ``cerrado``: la que cerró Escape; ``coloca``: dónde va, si lo abrió el
  // foco (con el puntero, desplazar la página lo quita: el punto ya no está donde estaba).
  let abierto = null, cerrado = null, mudo = false, coloca = null;
  const quita = () => { const t = caja(); if (t) t.hidden = true; abierto = coloca = null; };
  const pinta = (tip, f, corto) => { tip.innerHTML = String(texto(f, corto)); tip.hidden = false; };
  const llena = (tip, f, corto) => {
    pinta(tip, f, corto);
    if (!corto && tip.offsetHeight > innerHeight - 2 * MARGEN) pinta(tip, f, true);
    abierto = f;
    cerrado = null;
    alAbrir(f);
  };
  const pon = (tip, { left, top }, x, y) => {
    tip.style.left = `${left}px`;
    tip.style.top = `${top}px`;
    clearOfTour(tip, x, y);
  };
  const abre = (f, corto) => {
    const tip = caja();
    if (!tip || f === cerrado) return null;
    if (abierto !== f || tip.hidden) llena(tip, f, corto);  // «hidden»: el tutorial también lo cierra
    return tip;
  };
  const alPuntero = (e) => {
    if (e.pointerType === 'touch' || !pointerMoved(e)) return;
    const f = forma(e.target);
    if (f !== cerrado) cerrado = null;
    if (!f) { quita(); return; }
    const tip = abre(f, false);
    if (tip) { coloca = null; pon(tip, junto(e.clientX, e.clientY, tip.offsetWidth, tip.offsetHeight, innerWidth, innerHeight), e.clientX, e.clientY); }
  };
  const alFoco = (e) => {
    const f = !mudo && conTeclado() && forma(e.target);
    const tip = f && abre(f, true);
    if (!tip) return;
    coloca = () => {
      const r = f.getBoundingClientRect();
      pon(tip, alrededor(r, tip.offsetWidth, tip.offsetHeight, innerWidth, innerHeight), r.left + r.width / 2, r.top + r.height / 2);
    };
    coloca();
  };
  const alDesplazar = () => { if (abierto) { if (coloca) coloca(); else quita(); } };
  const alEscape = (e) => { if (e.key === 'Escape' && abierto) { const f = abierto; quita(); cerrado = f; } };
  el.addEventListener('pointermove', alPuntero);
  el.addEventListener('pointerleave', quita);
  el.addEventListener('focusin', alFoco);
  el.addEventListener('focusout', () => { quita(); cerrado = null; });
  // En el documento, porque Escape y el desplazamiento llegan sin pasar por ``el``. Se van con la vista.
  const oye = (tipo, fn, dest) => {
    const una = (e) => (el.isConnected ? fn(e) : dest.removeEventListener(tipo, una, true));
    dest.addEventListener(tipo, una, { capture: true, passive: true });
  };
  oye('keydown', alEscape, document);
  oye('scroll', alDesplazar, document);
  return { quita, callado: (fn) => { mudo = true; try { fn(); } finally { mudo = false; } } };
}
