// La cinta de avisos y eventos en rojo: una línea que corre al pie de la pantalla, como la de un noticiero. Va fuera de #pantallas,
// que se redibuja cada minuto: así no vuelve a empezar mientras las alertas sean las mismas. Se detiene con su botón, al
// pasar el puntero o al enfocarla (WCAG 2.2.2); con «reducir movimiento», también si se activa después, no corre y se
// desplaza a mano. Cada rojo dice quién lo puso: una fuente oficial, un modelo, una persona o el criterio del tablero.
import { html } from '../lib/dom.js';
import { hora } from './piezas.js';
import { diaLima } from './tiempo.js';

const PX_POR_SEGUNDO = 60;

const ORIGEN = { oficial: 'Oficial', modelo: 'Modelo', manual: 'Registro manual', propio: 'Criterio operativo del tablero' };
const origen = (a) => html`<small>${[ORIGEN[a.tipoOrigen], a.emisor].filter(Boolean).join(' · ')}</small>`;

const item = (copia, ahora) => (a) => html`<li><button type="button" data-alerta="${a.tema}" ${copia ? html`tabindex="-1"` : ''}><b>${a.titulo}</b> ${origen(a)} <span>${a.texto}</span> ${hora(a.hora, ahora)}</button></li>`;
const lista = (alertas, copia, ahora) => html`<ul ${copia ? html`aria-hidden="true"` : ''}>${alertas.map(item(copia, ahora))}</ul>`;

/** Con más de dos temas se dice cuántos son: la cinta es una sola línea, y cada fila ya dice lo suyo. */
const faltante = (falta) => html`<span class="tb-cinta-falta">Puede faltar algún rojo: ${falta.length > 2 ? `${falta.length} temas sin dato nuevo` : falta.join(' y ')}</span>`;

const cuerpo = (alertas, corre, ahora, falta) => html`<strong class="tb-cinta-rotulo">Avisos y eventos en rojo</strong>
  <div class="tb-cinta-via" ${corre ? '' : html`tabindex="0" role="region" aria-label="Lista de avisos y eventos en rojo"`}><div class="tb-cinta-tren">${lista(alertas, false, ahora)}${corre ? lista(alertas, true, ahora) : ''}</div></div>
  ${falta?.length ? faltante(falta) : ''}${corre ? html`<button type="button" class="tb-btn" data-detiene aria-pressed="false">Detener</button>` : ''}`;

const nada = ({ rotulo, texto }) => html`<strong class="tb-cinta-rotulo tb-cinta-nada">${rotulo}</strong><span>${texto}</span>`;

/** En qué lugar de la lista ``despues`` está la alerta ``a`` de la lista ``antes``, o -1. Si no está idéntica, la de su tema y
 * origen, pero solo cuando es la única en las dos listas: entre varias no se puede saber cuál es. */
export function lugarDe(a, antes, despues) {
  const igual = despues.findIndex((b) => JSON.stringify(b) === JSON.stringify(a));
  const pareja = (b) => ['tema', 'tipoOrigen', 'emisor'].every((c) => b[c] === a[c]);
  const unica = [antes, despues].every((l) => l.filter(pareja).length === 1);
  return igual < 0 && unica ? despues.findIndex(pareja) : igual;
}

export function cinta({ raiz, quieto = matchMedia('(prefers-reduced-motion: reduce)') }) {
  let clave = null, marcha = null, detenida = false, puesto = null;

  function arranca() {
    // Hasta la mitad del tren, que lleva la lista dos veces: así sigue bien si cambia el tamaño de la letra.
    const tren = raiz.querySelector('.tb-cinta-tren'), largo = tren.firstElementChild.getBoundingClientRect().width;
    marcha = tren.animate([{ transform: 'translateX(0)' }, { transform: 'translateX(-50%)' }], { duration: largo / PX_POR_SEGUNDO * 1000, iterations: Infinity });
    ajusta();
  }

  function ajusta() {
    const encima = raiz.querySelector('.tb-cinta-via')?.matches(':hover, :focus-within');
    if (marcha) marcha[detenida || encima ? 'pause' : 'play']();
  }

  /** La alerta enfocada, a la vista: la marcha la lleva al comienzo de la vía si está cortada o fuera. No si se la está pulsando:
   * moverla bajo el puntero perdería el clic. */
  function muestra() {
    const e = document.activeElement, via = raiz.querySelector('.tb-cinta-via');
    if (!marcha || !via.contains(e) || e.matches(':active')) return;
    via.scrollLeft = 0; // lo que el navegador haya desplazado por su cuenta dejaría un hueco al seguir la marcha
    ajusta(); // primero se detiene: si no, avanza unos píxeles más mientras la pausa surte efecto
    const v = via.getBoundingClientRect(), a = e.getBoundingClientRect(), tren = via.firstElementChild;
    if (a.left >= v.left && a.right <= v.right) return;
    const t = tren.getBoundingClientRect();
    marcha.currentTime = (a.left - t.left) / (t.width / 2) * marcha.effect.getTiming().duration;
  }

  function dibuja({ alertas, ahora, vacia }) {
    marcha?.cancel();
    marcha = null;
    raiz.innerHTML = (alertas.length ? cuerpo(alertas, !quieto.matches, ahora, vacia?.falta) : nada(vacia)).toString();
    if (alertas.length && !quieto.matches) arranca();
    rotula();
  }

  function rotula() {
    const b = raiz.querySelector('[data-detiene]');
    if (!b) return;
    b.setAttribute('aria-pressed', String(detenida));
  }

  /** Qué tenía el foco, para devolverlo después de redibujar: la misma alerta en la lista ``siguientes`` o, si solo cambió su
   * texto o su hora, la única de su tema y origen; si ya no está, si hay varias o no era una alerta, el botón o la región de la cinta. */
  function enfocado(siguientes = puesto.alertas) {
    const e = document.activeElement;
    if (!raiz.contains(e)) return () => {};
    const k = [...raiz.querySelectorAll('[data-alerta]')].indexOf(e), n = k < 0 ? -1 : lugarDe(puesto.alertas[k % puesto.alertas.length], puesto.alertas, siguientes);
    return () => (raiz.querySelectorAll('[data-alerta]')[n] || raiz.querySelector('[data-detiene]') || raiz.querySelector('.tb-cinta-via'))?.focus();
  }

  quieto.addEventListener('change', () => {
    if (!puesto) return;
    const devuelve = enfocado();
    dibuja(puesto);
    devuelve();
    ajusta();
  });

  raiz.addEventListener('focusin', () => queueMicrotask(muestra));
  raiz.addEventListener('focusout', () => { const via = raiz.querySelector('.tb-cinta-via'); if (marcha && via) via.scrollLeft = 0; });
  for (const suceso of ['mouseover', 'mouseout', 'focusin', 'focusout']) raiz.addEventListener(suceso, () => queueMicrotask(ajusta));

  return {
    /** ``null`` la esconde y la vacía: sin sesión no queda nada de lo que mostró. ``vacia`` es lo que dice si no hay
     * ningún rojo; de ella, ``falta`` se dice siempre.
     * Se redibuja también al cambiar el día: «20:00» pasa a ser «ayer 20:00». */
    pone(alertas, ahora, vacia) {
      const nueva = alertas && JSON.stringify([alertas, diaLima(ahora), alertas.length ? vacia?.falta : vacia]);
      raiz.hidden = !alertas;
      const devuelve = alertas && puesto && nueva !== clave ? enfocado(alertas) : () => {};
      puesto = alertas && { alertas, ahora, vacia };
      if (nueva === clave) return;
      clave = nueva;
      if (!alertas) { raiz.replaceChildren(); return; }
      dibuja(puesto);
      devuelve();
      ajusta();
    },
    pausa() { detenida = !detenida; rotula(); ajusta(); },
  };
}
