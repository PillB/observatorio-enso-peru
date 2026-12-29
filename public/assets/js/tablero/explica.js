// La explicación que sale al pasar el puntero, al enfocar o al tocar algo con ``data-explica="capa:nivel"``. Cumple WCAG 1.4.13: se
// cierra con Escape, se puede pasar el puntero por encima y no se va sola. Hay una sola en la página.
import { html } from '../lib/dom.js';
import { explica, explicaCifra } from './niveles.js';

const NIVEL = { sd: null, 0: 0, 1: 1, 2: 2, 3: 3 };
/** «quebradas:3» es el rojo de quebradas; «agua» a secas, qué cuenta esa cifra; «quebradas:sd», que falta. */
export function textoDe(clave) {
  const [capa, nivel] = clave.split(':');
  return nivel === undefined ? explicaCifra(capa) : explica(capa, NIVEL[nivel]);
}

export const cuerpoExplica = ({ titulo, lineas }) => html`<b>${titulo}</b><dl>${lineas.map(([que, dice]) => html`<div><dt>${que}</dt><dd>${dice}</dd></div>`)}</dl>`;

const SEPARA = 6, CIERRA = 180, TOQUE = 12;
/** Dentro de la ventana: debajo de lo que explica, encima o, si es más alta que esos dos sitios, al lado. Encima de lo que explica le quitaría el
 * puntero y el toque; solo pasa en un teléfono, donde no hay otro sitio y se cierra al tocar afuera. */
export function lugar(ancla, caja, ventana) {
  const dentro = (v, mide, cabe) => Math.max(SEPARA, Math.min(v, cabe - mide - SEPARA)), x = dentro(ancla.left, caja.width, ventana.ancho), abajo = ancla.bottom + SEPARA, encima = ancla.top - caja.height - SEPARA;
  if (abajo + caja.height <= ventana.alto) return { x, y: abajo };
  if (encima >= SEPARA) return { x, y: encima };
  const lados = [ancla.right + SEPARA, ancla.left - caja.width - SEPARA], cabe = lados.find((l) => l >= SEPARA && l + caja.width <= ventana.ancho);
  return { x: cabe ?? x, y: dentro(ancla.top, caja.height, ventana.alto) };
}

/** ``propio``: qué dice un número que eligió la persona («mio:…»); null si ya no está. */
export function explicador({ doc = document, reloj = globalThis, propias = {} } = {}) {
  const globo = doc.createElement('div');
  globo.id = 'explica';
  globo.className = 'tb-explica';
  globo.setAttribute('role', 'tooltip');
  globo.hidden = true;
  let de = null, espera = null;

  function cierra() {
    reloj.clearTimeout(espera);
    de?.removeAttribute('aria-describedby');
    de = null;
    globo.hidden = true;
  }
  function abre(el) {
    reloj.clearTimeout(espera);
    if (el === de) return;
    const [capa, id] = el.dataset.explica.split(':'), dice = Object.hasOwn(propias, capa) ? propias[capa](id) : textoDe(el.dataset.explica);
    cierra();
    if (!dice) return;
    de = el;
    globo.innerHTML = cuerpoExplica(dice).toString();
    (el.closest('dialog') || doc.body).append(globo); // con una ventana abierta, lo de afuera queda debajo
    globo.hidden = false;
    const { x, y } = lugar(el.getBoundingClientRect(), globo.getBoundingClientRect(), { ancho: doc.documentElement.clientWidth, alto: doc.documentElement.clientHeight });
    globo.style.left = `${x}px`;
    globo.style.top = `${y}px`;
    el.setAttribute('aria-describedby', 'explica');
  }
  /** La luz del equipo va dentro del botón que lleva al mapa: tocarla la explica y no toca el mapa; con el teclado, la explica el foco del botón. La luz
   * se ve de 12 px y se toca en 24. */
  const LUZ = '[data-explica^="semaforo:"]', luzDe = (el) => el.querySelector?.(LUZ);
  function tocaLuz(ev) {
    const luz = ev.detail && ev.target.closest?.('button') && luzDe(ev.target.closest('button')); // sin ``detail`` es Enter: ese sí elige el número
    if (!luz) return null;
    const { left, width, top, height } = luz.getBoundingClientRect();
    return Math.max(Math.abs(left + width / 2 - ev.clientX), Math.abs(top + height / 2 - ev.clientY)) <= TOQUE ? luz : null;
  }
  const suyo = (ev) => ev.target.closest?.('[data-explica]');
  const sigue = (ev) => { const el = suyo(ev); if (el) abre(el); else if (globo.contains(ev.target)) reloj.clearTimeout(espera); };
  /** Se espera un poco antes de cerrar: así se llega con el puntero a la explicación. */
  const deja = () => { if (!de) return; reloj.clearTimeout(espera); espera = reloj.setTimeout(cierra, CIERRA); };

  doc.addEventListener('pointerover', (ev) => { if (ev.pointerType !== 'touch') { if (suyo(ev) || globo.contains(ev.target)) sigue(ev); else deja(); } });
  doc.addEventListener('focusin', (ev) => { 
    if (suyo(ev)?.matches('button')) return sigue(ev);
    const su = ev.target.matches?.('button:focus-visible') && luzDe(ev.target);
    if (!su) return cierra();
    abre(su);
    ev.target.setAttribute('aria-describedby', 'explica');
  });
  doc.addEventListener('focusout', (ev) => { if (ev.target.getAttribute?.('aria-describedby') === 'explica') ev.target.removeAttribute('aria-describedby'); });
  doc.addEventListener('click', (ev) => { const el = tocaLuz(ev); if (el) { ev.preventDefault(); ev.stopPropagation(); abre(el); } }, true);
  doc.addEventListener('click', (ev) => { const el = suyo(ev); if (el?.matches('button')) abre(el); else if (!globo.contains(ev.target)) cierra(); });
  doc.addEventListener('scroll', cierra, true);
  doc.addEventListener('keydown', (ev) => { if (ev.key === 'Escape' && de) { ev.preventDefault(); ev.stopPropagation(); cierra(); } }, true);
  return { cierra };
}
