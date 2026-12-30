// «Pedir datos»: pide una lectura de las fuentes de afuera ahora, sin esperar la de cada hora. Quién puede y cada cuánto lo decide el
// servidor (functions/_lib/tablero-actualizacion.js); aquí se dice qué contestó y cuándo llegan los datos.
import { html } from '../lib/dom.js';
import { conPlazo } from './espera.js';
import { DIA, diaLima, esDe, ms, reloj } from './tiempo.js';

const MIN = 60e3;
/** Cuánto se espera de más antes de decir que no llegó, y cuánto queda a la vista cómo terminó. */
const TARDE = 10 * MIN;
const QUEDA = 5 * MIN;

/** «las 14:50», «mañana a las 02:10». */
export function aLas(iso, ahora) {
  return diaLima(ms(iso)) === diaLima(ahora + DIA) ? `mañana a las ${reloj(iso)}` : `las ${reloj(iso)}`;
}

const NO_GASTA = 'Su pedido de las 12 horas sigue disponible.';
const llegan = (r, t) => (ms(r.hacia) > t ? `Los datos nuevos deberían llegar hacia ${aLas(r.hacia, t)}.` : 'Los datos nuevos deberían llegar en unos minutos.');
const ESPERA = {
  persona: (desde) => `Ya pidió datos nuevos en las últimas 12 horas. Puede volver a pedir desde ${desde}.`,
  todos: (desde) => `Hace menos de media hora se pidió otra actualización. Se puede volver a pedir desde ${desde}.`,
  fallo: (desde) => `El último pedido no salió. Se puede volver a pedir desde ${desde}.`,
};

/** Lo que contestó el servidor, en frases. `lista` es la única que lleva el botón. */
const DICE = {
  lista: () => ['Se vuelven a leer las fuentes de afuera, sin esperar la próxima actualización. Tarda unos 5 minutos. Si una institución no publicó nada nuevo, su dato queda igual.',
    'Puede pedirlo una vez cada 12 horas.'],
  pedida: (r, t) => [`Pedido hecho. ${llegan(r, t)}`, 'Esta página los muestra sola: puede cerrar esta ventana.'],
  'en-curso': (r, t) => [`Ya hay una actualización en curso. ${llegan(r, t)}`, 'No hace falta pedir otra.'],
  programada: (r, t) => [`Su pedido está en cola: la próxima actualización empieza en unos minutos. ${llegan(r, t)}`],
  espera: (r, t) => [ESPERA[r.motivo](aLas(r.desde, t)), 'La actualización de siempre sigue su curso.'],
  fallo: () => ['No se pudo pedir la actualización. Vuelva a intentar en dos minutos.', NO_GASTA],
  apagado: () => ['Los pedidos de datos están apagados por ahora. La actualización de siempre sigue su curso.', NO_GASTA],
};
const conoce = (r) => Object.hasOwn(DICE, r?.estado) && (r.estado !== 'espera' || Object.hasOwn(ESPERA, r.motivo));

export function frases(r, t) {
  const dice = DICE[r.estado](r, t);
  // Quien acaba de pedir y tiene que esperar la de otro quiere saber si perdió su turno.
  return r.pidio && ['en-curso', 'programada'].includes(r.estado) ? [...dice, NO_GASTA] : dice;
}

/** El aviso de arriba mientras se espera, y cómo terminó. '' cuando ya no hay nada que decir. */
export function avisoDe(espera, generadoEn, t) {
  if (generadoEn && ms(generadoEn) > (ms(espera.datosDe) || 0)) {
    return t - ms(generadoEn) < QUEDA ? `Llegaron los datos nuevos: la lectura es ${esDe(generadoEn, t)}.` : '';
  }
  const tope = ms(espera.hacia) + TARDE;
  if (t < tope) return `Actualización en camino. ${llegan(espera, t)}`;
  return t < tope + QUEDA ? `La actualización que se esperaba hacia ${aLas(espera.hacia, t)} no llegó. La próxima sigue su curso.` : '';
}

/**
 *   pide(method, signal) → Response      abre(titulo, cuerpo): la ventana      dialogo: su elemento
 *   hora(): la del servidor              avisa(): volver a dibujar la cabecera
 */
export function pedido({ pide, abre, dialogo, hora, avisa }) {
  let espera = null, ocupado = false, vez = 0; // `vez`: una respuesta que llega con la ventana ya cerrada, o de otra cuenta, no se dibuja

  const caja = () => dialogo.querySelector('[data-pedido-caja]');
  function pinta(cuerpo, conFoco) {
    if (!caja()) return;
    caja().innerHTML = html`${cuerpo}`.toString();
    if (conFoco) caja().focus();
  }

  const cuerpoDe = (r) => html`${r.datosDe ? html`<p>La lectura que se ve es <b>${esDe(r.datosDe, hora())}</b>.</p>` : ''}
    ${frases(r, hora()).map((x) => html`<p>${x}</p>`)}
    ${r.estado === 'lista' ? html`<button type="button" class="tb-btn tb-btn-1" data-pide>Pedir datos nuevos</button>` : ''}`;

  const pideYa = (method) => conPlazo(async (signal) => {
    const x = await pide(method, signal);
    return { ok: x.ok, cuerpo: await x.json().catch(() => ({})) };
  });

  function contesta({ ok, cuerpo }, pidio, sinRespuesta) {
    if (!ok || !conoce(cuerpo)) { pinta(html`<p>${cuerpo.error || sinRespuesta}</p>`, pidio); return; }
    const r = { ...cuerpo, pidio };
    pinta(cuerpoDe(r), pidio);
    if (!r.hacia) return;
    espera = r;
    avisa();
  }

  /** Pregunta o pide, y dice el resultado. */
  async function va(method, sinRespuesta) {
    if (ocupado) return;
    ocupado = true;
    const mia = vez;
    try {
      const r = await pideYa(method);
      if (mia === vez) contesta(r, method === 'POST', sinRespuesta);
    } catch {
      if (mia === vez) pinta(html`<p>${sinRespuesta}</p>`, method === 'POST');
    } finally {
      if (mia === vez) ocupado = false;
    }
  }

  return {
    boton: (e) => (e.sesion && e.acceso.pideDatos ? html`<button type="button" class="tb-btn" data-datos>Pedir datos</button>` : ''),
    avisos(e) {
      const dice = espera && e.sesion ? avisoDe(espera, e.docs.externo?.generadoEn, hora()) : '';
      if (!dice) espera = null;
      return dice ? [dice] : [];
    },
    acciones: {
      datos() {
        abre('Pedir datos nuevos', html`<div data-pedido-caja tabindex="-1" role="status"><p>Consultando…</p></div>`);
        return va('GET', 'El servidor no responde. Cierre esta ventana y vuelva a intentar en un minuto.');
      },
      pide() {
        const boton = caja()?.querySelector('[data-pide]');
        if (boton) { boton.setAttribute('aria-disabled', 'true'); boton.textContent = 'Pidiendo…'; }
        return va('POST', 'No llegó la respuesta, y no se sabe si el pedido salió. Abra esta ventana otra vez en un minuto: ahí se ve.');
      },
    },
    olvida() { vez += 1; ocupado = false; espera = null; },
  };
}
