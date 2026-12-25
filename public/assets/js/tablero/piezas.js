// Piezas de HTML que comparten las dos pantallas. Todo texto que viene de un documento pasa por ``html`` (lib/dom.js).
import { html, safeUrl } from '../lib/dom.js';
import { cuando } from './tiempo.js';

/** La etiqueta de estado: color o trama, y siempre su palabra. ``tipo``: r0 a r3, conteo, atrasado, sin_dato o vencido. */
export const chip = (tipo, palabra) => html`<span class="tb-chip tb-${tipo}">${palabra}</span>`;

/** El color solo dice el nivel de una institución. «No cuadra» no es un nivel: va en tinta, no en naranja. */
export const chipResultado = (r) => (r === 'no_cuadra' ? chip('nocuadra', 'No cuadra') : chip('sin_dato', 'Falta dato'));

/** ``boletin``: el dato es de una edición semanal o mensual, y la fecha dice hasta dónde llega, no cuándo pasó. */
export const hora = (iso, ahora, boletin = false) => (iso ? html`<time class="tb-hora" datetime="${iso}">${boletin ? html`<small>corte</small> ` : ''}${cuando(iso, ahora)}</time>` : html`<span class="tb-hora">—</span>`);

export const enlace = (url, texto) => (url ? html`<a href="${safeUrl(url)}" target="_blank" rel="noopener noreferrer">${texto}<span class="visually-hidden"> (se abre en otra pestaña)</span></a>` : '');

/** Cierra la ventana y la vacía: lo que mostró no queda en la página. */
export function cierraDetalle(dialogo) {
  if (dialogo.open) dialogo.close();
  dialogo.replaceChildren();
}

export const ejemplo = (si) => (si ? html`<span class="tb-ejemplo">Datos de ejemplo</span>` : '');

/** Una ventana de detalle: título, contenido y cerrar. ``demo``: si algo de lo que muestra es inventado. Devuelve el foco a donde estaba (``dialog`` modal del navegador). */
export function abrirDetalle(dialogo, titulo, cuerpo, demo) {
  dialogo.innerHTML = html`
    <header class="tb-dialogo-cab"><h2 id="detalle-titulo" tabindex="-1">${titulo}</h2>${ejemplo(demo)}<button type="button" class="tb-btn" data-cerrar>Cerrar</button></header>
    <div class="tb-dialogo-cuerpo" tabindex="0" role="region" aria-label="Detalle">${cuerpo}</div>`.toString();
  if (!dialogo.open) dialogo.showModal();
  dialogo.querySelector('#detalle-titulo').focus();
}
