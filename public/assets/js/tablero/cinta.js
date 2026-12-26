// La cinta de alertas rojas: una línea que corre arriba de las pantallas, como la de una bolsa. Va fuera de #pantallas,
// que se redibuja cada minuto: así no vuelve a empezar mientras las alertas sean las mismas. Se detiene con su botón, al
// pasar el puntero o al enfocarla (WCAG 2.2.2); con «reducir movimiento» no corre y se desplaza a mano.
import { html } from '../lib/dom.js';
import { hora } from './piezas.js';

const PX_POR_SEGUNDO = 60;

const item = (copia, ahora) => (a) => html`<li><button type="button" data-alerta="${a.tema}" ${copia ? html`tabindex="-1"` : ''}><b>${a.titulo}</b> <span>${a.texto}</span> ${hora(a.hora, ahora)}</button></li>`;
const lista = (alertas, copia, ahora) => html`<ul ${copia ? html`aria-hidden="true"` : ''}>${alertas.map(item(copia, ahora))}</ul>`;

const cuerpo = (alertas, corre, ahora) => html`<strong class="tb-cinta-rotulo">Alertas rojas</strong>
  <div class="tb-cinta-via" ${corre ? '' : html`tabindex="0" role="region" aria-label="Lista de alertas rojas"`}><div class="tb-cinta-tren">${lista(alertas, false, ahora)}${corre ? lista(alertas, true, ahora) : ''}</div></div>
  ${corre ? html`<button type="button" class="tb-btn" data-detiene aria-pressed="false">Detener</button>` : ''}`;

const VACIA = html`<strong class="tb-cinta-rotulo tb-cinta-nada">Sin alertas rojas</strong><span>Ninguna en lo que se pudo leer. Lo que falta se dice en cada fila.</span>`;

export function cinta({ raiz, quieto = matchMedia('(prefers-reduced-motion: reduce)') }) {
  let clave = null, marcha = null, detenida = false;

  function arranca() {
    const tren = raiz.querySelector('.tb-cinta-tren'), largo = tren.firstElementChild.getBoundingClientRect().width;
    marcha = tren.animate([{ transform: 'translateX(0)' }, { transform: `translateX(-${largo}px)` }], { duration: largo / PX_POR_SEGUNDO * 1000, iterations: Infinity });
    ajusta();
  }

  function ajusta() {
    const encima = raiz.querySelector('.tb-cinta-via')?.matches(':hover, :focus-within');
    if (marcha) marcha[detenida || encima ? 'pause' : 'play']();
  }

  function dibuja(alertas, ahora) {
    marcha?.cancel();
    marcha = null;
    raiz.innerHTML = (alertas.length ? cuerpo(alertas, !quieto.matches, ahora) : VACIA).toString();
    if (alertas.length && !quieto.matches) arranca();
    rotula();
  }

  function rotula() {
    const b = raiz.querySelector('[data-detiene]');
    if (!b) return;
    b.setAttribute('aria-pressed', String(detenida));
  }

  for (const suceso of ['mouseover', 'mouseout', 'focusin', 'focusout']) raiz.addEventListener(suceso, () => queueMicrotask(ajusta));

  return {
    /** ``null`` la esconde y la vacía: sin sesión no queda nada de lo que mostró. */
    pone(alertas, ahora) {
      const nueva = alertas && JSON.stringify(alertas);
      raiz.hidden = !alertas;
      if (nueva === clave) return;
      clave = nueva;
      if (alertas) dibuja(alertas, ahora);
      else raiz.replaceChildren();
    },
    pausa() { detenida = !detenida; rotula(); ajusta(); },
  };
}
