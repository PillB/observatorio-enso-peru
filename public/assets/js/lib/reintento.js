// Los datos de una vista no llegaron: se dice en el lugar del mapa, con «Reintentar». Lo usan las vistas de detalle de la
// Memoria y de Noticias, que antes pasaban a «Resumen» sin decir nada.

import { html, raw } from './dom.js';
import { ICON } from '../icons.js';

/**
 * ``que``: lo que no llegó, en una oración. ``fallos``: cuántas veces seguidas; desde la segunda el texto cambia, para que
 * quien reintenta sin red vea que sí se intentó. ``nuevo``: acaba de fallar. Solo entonces interrumpe al lector de pantalla
 * (alert): un redibujo por un filtro o por el reloj del mapa no lo repite.
 */
export function noLlego(que, fallos, nuevo = false) {
  const haga = fallos > 1 ? 'El último intento tampoco funcionó: espere un momento y pulse «Reintentar».' : 'Revise su conexión y pulse «Reintentar».';
  return html`<div class="notice notice-warn">${raw(ICON.triangle)}<div><p role="${nuevo ? 'alert' : 'status'}">${que} ${haga}</p>
    <button type="button" class="btn" id="reintentar">Reintentar</button></div></div>`;
}

/** Al pulsar «Reintentar»: lo dice en el mismo aviso, y el botón se queda para no perder el foco del teclado. */
export function reintentando(boton) {
  boton.setAttribute('aria-disabled', 'true');
  boton.previousElementSibling.textContent = 'Intentando de nuevo…';
}
