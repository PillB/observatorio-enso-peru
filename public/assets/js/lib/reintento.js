// Los datos de una vista no llegaron: se dice en el lugar del mapa, con «Reintentar». Lo usan las vistas de detalle de la
// Memoria y de Noticias, que antes pasaban a «Resumen» sin decir nada.

import { html, raw } from './dom.js';
import { ICON } from '../icons.js';

/**
 * ``que``: lo que no llegó, en una oración. ``fallos``: cuántas veces seguidas; desde la segunda el texto cambia, para que
 * quien reintenta sin red vea que sí se intentó. ``nuevo``: acaba de fallar. Solo entonces interrumpe al lector de pantalla
 * (alert): un redibujo por un filtro o por el reloj del mapa no lo repite. ``enCamino``: se está pidiendo otra vez.
 */
export function noLlego(que, fallos, nuevo = false, enCamino = false) {
  const haga = fallos > 1 ? 'El último intento tampoco funcionó: espere un momento y pulse «Reintentar».' : 'Revise su conexión y pulse «Reintentar».';
  return html`<div class="notice notice-warn">${raw(ICON.triangle)}<div><p role="${nuevo ? 'alert' : 'status'}">${enCamino ? PIDIENDO : `${que} ${haga}`}</p>
    <button type="button" class="btn" id="reintentar" aria-disabled="${String(enCamino)}">Reintentar</button></div></div>`;
}

const PIDIENDO = 'Intentando de nuevo…';

/**
 * Lo que un mapa pide para cada una de sus vistas: ``cargas`` es {clave: () => promesa de si llegó}. ``listo(clave)``
 * redibuja, haya llegado o no. Cada vista lleva su cuenta: la que se mira no espera los datos de otra ni carga con su falla.
 */
export function pedidos(cargas, listo) {
  const fallos = {}, enCamino = {};
  const pide = (k) => {
    enCamino[k] = true;
    return cargas[k]().catch((e) => { console.error(e); return false; }).then((ok) => {
      enCamino[k] = false;
      fallos[k] = ok ? 0 : (fallos[k] || 0) + 1;
      listo(k);
    });
  };
  return {
    /** Pide ``k`` y espera a saber si llegó. */
    trae: pide,
    /** Se dibuja sin los datos de ``k``: la primera vez los pide; después espera a «Reintentar» o a que se elija la vista. */
    falta(k) { if (!enCamino[k] && !fallos[k]) pide(k); },
    /** La persona eligió la vista ``k``: si no había llegado, se pide otra vez. */
    elegida(k) { fallos[k] = 0; },
    aviso: (k, que, nuevo) => (fallos[k] ? noLlego(que, fallos[k], nuevo, enCamino[k]) : ''),
    /** «Reintentar»: lo dice en el mismo aviso, y el botón se queda para no perder el foco del teclado. */
    reintenta(k, boton) {
      if (enCamino[k]) return;
      boton.setAttribute('aria-disabled', 'true');
      boton.previousElementSibling.textContent = PIDIENDO;
      pide(k);
    },
  };
}
