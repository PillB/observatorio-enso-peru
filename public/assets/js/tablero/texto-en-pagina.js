// «Cuánto texto» en todo el Tablero: páginas, mapas, gráficos y ventanas. Cada texto que explica dice desde qué nivel se ve, con ``data-desde``; aquí se pone
// en <html> el nivel elegido y tablero-lectura.css esconde lo demás. Las tarjetas de «Cómo amaneció» arman su texto aparte (texto-nivel.js).
//   1: siempre. Fecha, fuente, unidad y qué falta.   2: desde «Breve». Un renglón para leer una cifra o un mapa.
//   3: desde «Completo», el de siempre. Definiciones y cómo se calcula.   4: solo en «Con detalle».
import { html } from '../lib/dom.js';
import { DE_BASE_TEXTO, DETALLE, ESENCIAL, textoDe } from './texto-nivel.js';

/** Lo que ya explica cómo se calcula va plegado; en «Con detalle» sale abierto. */
const METODOS = 'details[data-metodo]';

/** El control, para las páginas que no tienen «Personalizar». */
export const miniTexto = (nivel) => html`<label class="tb-mini-texto"><span>Cuánto texto</span><input type="range" min="${ESENCIAL}" max="${DETALLE}" step="1" value="${nivel}" data-mini-texto aria-label="Cuánto texto" title="Cuánto texto: ${textoDe(nivel).nombre}" aria-valuetext="${textoDe(nivel).nombre}"><b aria-hidden="true">${textoDe(nivel).nombre}</b></label>`;

function ponMini(x, nivel) {
  const { nombre } = textoDe(nivel);
  x.value = nivel;
  if (x.getAttribute('aria-valuetext') === nombre) return;
  x.setAttribute('aria-valuetext', nombre);
  x.title = `Cuánto texto: ${nombre}`;
  x.nextElementSibling.textContent = nombre;
}

/** ``cambia(nivel)``: lo eligió la persona en el control de una página. */
export function textoEnPagina({ doc = document, cambia = () => {}, Observa = globalThis.MutationObserver } = {}) {
  const raiz = doc.documentElement, abiertos = new WeakSet();
  let va = DE_BASE_TEXTO;

  /** Abre una sola vez cada uno: si la persona lo cierra, queda cerrado. */
  function abre() {
    for (const d of doc.querySelectorAll(METODOS)) if (!abiertos.has(d)) { abiertos.add(d); d.open = true; }
  }
  function cierra() {
    for (const d of doc.querySelectorAll(METODOS)) if (abiertos.delete(d)) d.open = false;
  }
  new Observa(() => { if (va === DETALLE) abre(); }).observe(doc.body, { childList: true, subtree: true }); // lo que llega después
  doc.addEventListener('input', (ev) => { if ('miniTexto' in ev.target.dataset) cambia(Number(ev.target.value)); });

  return {
    /** El nivel que vale ahora. En papel y en la sala, el de siempre. */
    pone(nivel) {
      if (nivel === DE_BASE_TEXTO) delete raiz.dataset.texto;
      else raiz.dataset.texto = nivel;
      for (const x of doc.querySelectorAll('[data-mini-texto]')) ponMini(x, nivel);
      if (nivel === va) return;
      va = nivel;
      if (va === DETALLE) abre(); else cierra();
    },
  };
}
