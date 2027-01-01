// «Pedir datos»: pide una lectura de las fuentes de afuera ahora, sin esperar la de cada hora. Quién puede y cada cuánto lo decide el
// servidor (functions/_lib/tablero-actualizacion.js); aquí se dice qué contestó y cuándo llegan los datos.
import { html } from '../lib/dom.js';
import { conPlazo } from './espera.js';
import { fuentesAlDia } from './modelo1.js';
import { DIA, diaLima, esDe, ms, reloj } from './tiempo.js';

const MIN = 60e3;
/** Cuánto se espera de más antes de decir que no llegó, y cuánto queda a la vista cómo terminó. */
const TARDE = 10 * MIN;
const QUEDA = 5 * MIN;
/** Otra persona acaba de pedir y GitHub no contestó todavía: cada cuánto se vuelve a mirar. El servidor lo resuelve en un minuto a lo más. */
export const REVISA = 3e3;

/** «las 14:50», «mañana a las 02:10». */
export function aLas(iso, ahora) {
  return diaLima(ms(iso)) === diaLima(ahora + DIA) ? `mañana a las ${reloj(iso)}` : `las ${reloj(iso)}`;
}

const NO_RESPONDE = 'El servidor no responde. Cierre esta ventana y vuelva a intentar en un minuto.';
const NO_GASTA = 'Su pedido de las 12 horas sigue disponible.';
const llegan = (r, t) => (ms(r.hacia) > t ? `Los datos nuevos deberían llegar hacia ${aLas(r.hacia, t)}.` : 'Los datos nuevos deberían llegar en unos minutos.');
const ESPERA = {
  persona: (desde) => `Ya pidió datos nuevos en las últimas 12 horas. Puede volver a pedir desde ${desde}.`,
  todos: (desde) => `Hace menos de media hora se pidió otra actualización. Se puede volver a pedir desde ${desde}.`,
  fallo: (desde) => `El último pedido no salió. Se puede volver a pedir desde ${desde}.`,
};

/** Lo que contestó el servidor, en frases. `lista` es la única que lleva el botón. */
const DICE = {
  lista: (r, t) => [...(r.tarde ? [`La actualización que se esperaba hacia ${aLas(r.tarde, t)} todavía no llegó.`] : []),
    'Se vuelven a leer las fuentes de afuera, sin esperar la próxima actualización. Tarda unos 5 minutos. Si una institución no publicó nada nuevo, su dato queda igual.',
    'Puede pedirlo una vez cada 12 horas.'],
  pedida: (r, t) => [`Pedido hecho. ${llegan(r, t)}`, 'Esta página los muestra sola: puede cerrar esta ventana.'],
  reservada: () => ['Se acaba de pedir otra actualización. Comprobando si salió…'],
  'en-curso': (r, t) => [`Ya hay una actualización en curso. ${llegan(r, t)}`, 'No hace falta pedir otra.'],
  programada: (r, t) => [`Su pedido está en cola: la próxima actualización empieza en unos minutos. ${llegan(r, t)}`],
  espera: (r, t) => [ESPERA[r.motivo](aLas(r.desde, t)), 'La actualización de siempre sigue su curso.'],
  fallo: () => ['No se pudo pedir la actualización. Vuelva a intentar en dos minutos.', NO_GASTA],
  incierta: () => ['No llegó la confirmación, y no se sabe si el pedido salió. Si salió, los datos llegan en unos minutos y esta página los muestra sola.',
    'Cuenta como su pedido de las 12 horas.'],
  apagado: () => ['Los pedidos de datos están apagados por ahora. La actualización de siempre sigue su curso.', NO_GASTA],
};
const conoce = (r) => Object.hasOwn(DICE, r?.estado) && (r.estado !== 'espera' || Object.hasOwn(ESPERA, r.motivo));

export function frases(r, t) {
  const dice = DICE[r.estado](r, t);
  // Quien acaba de pedir y tiene que esperar la de otro quiere saber si perdió su turno.
  return r.pidio && ['en-curso', 'programada'].includes(r.estado) ? [...dice, NO_GASTA] : dice;
}

/** Que llegó un documento no quiere decir que las fuentes respondieran: se dice con la misma cuenta de «Fuentes al día». */
function llego(externo, t) {
  const { bien, total } = fuentesAlDia(externo, t), de = esDe(externo.generadoEn, t);
  if (!bien && total) return `Llegó la lectura ${de}, pero ninguna de las ${total} fuentes está al día.`;
  return bien < total ? `Llegó la lectura ${de}, con ${bien} de ${total} fuentes al día.` : `Llegaron los datos nuevos: la lectura es ${de}.`;
}

/** El aviso de arriba mientras se espera, y cómo terminó. '' cuando ya no hay nada que decir. */
export function avisoDe(espera, externo, t) {
  const generado = ms(externo?.generadoEn) || 0;
  if (generado > (ms(espera.datosDe) || 0)) return t - generado < QUEDA ? llego(externo, t) : '';
  const tope = ms(espera.hacia) + TARDE;
  if (t < tope) return `Actualización en camino. ${llegan(espera, t)}`;
  return t < tope + QUEDA ? `La actualización que se esperaba hacia ${aLas(espera.hacia, t)} todavía no llegó. Si no llega, la próxima sigue su curso.` : '';
}

/**
 *   pide(method, signal) → Response      abre(titulo, cuerpo): la ventana      dialogo: su elemento
 *   hora(): la del servidor              avisa(): volver a dibujar la cabecera
 *   enPantalla(): la hora del documento que se está mostrando, que puede ser anterior al último del servidor
 */
export function pedido({ pide, abre, dialogo, hora, avisa, enPantalla, temporizador = globalThis }) {
  let espera = null, turno = null, ocupado = false, vez = 0; // `vez`: una respuesta que llega con la ventana ya cerrada, o de otra cuenta, no se dibuja

  const caja = () => dialogo.querySelector('[data-pedido-caja]');
  function pinta(cuerpo, conFoco) {
    const en = caja(), texto = html`${cuerpo}`.toString();
    if (!en) return;
    if (en.dicho !== texto) Object.assign(en, { innerHTML: texto, dicho: texto }); // lo mismo no se escribe otra vez: un lector de pantalla lo repetiría
    if (conFoco) en.focus();
  }

  function lectura({ datosDe }) {
    const visto = enPantalla(), t = hora();
    return html`${visto ? html`<p>La lectura que se ve es <b>${esDe(visto, t)}</b>.</p>` : ''}
      ${datosDe && ms(datosDe) > (ms(visto) || 0) ? html`<p data-desde="1">Ya llegó una más nueva, ${esDe(datosDe, t)}: esta página la muestra en un minuto.</p>` : ''}`;
  }
  const cuerpoDe = (r) => html`${lectura(r)}
    ${frases(r, hora()).map((x) => html`<p>${x}</p>`)}
    ${r.estado === 'lista' ? html`<button type="button" class="tb-btn tb-btn-1" data-pide>Pedir datos nuevos</button>` : ''}`;

  const pideYa = (method) => conPlazo(async (signal) => {
    const x = await pide(method, signal);
    return { ok: x.ok, cuerpo: await x.json().catch(() => ({})) };
  });

  /** Otra persona tiene la reserva: se vuelve a mirar hasta saber si su pedido salió. */
  function revisa(pidio) {
    temporizador.clearTimeout(turno);
    turno = temporizador.setTimeout(() => va('GET', NO_RESPONDE, pidio), REVISA);
  }

  /** El servidor dejó de esperar la lectura que la cabecera todavía anuncia: se quita ese aviso, y la ventana dice cuál no llegó. */
  function suelta({ datosDe }) {
    if (!espera || (ms(datosDe) || 0) > (ms(espera.datosDe) || 0)) return null;
    const { hacia } = espera;
    espera = null;
    avisa();
    return hacia;
  }

  function contesta({ ok, cuerpo }, pidio, sinRespuesta, conFoco) {
    if (!ok || !conoce(cuerpo)) { pinta(html`<p>${cuerpo.error || sinRespuesta}</p>`, conFoco); return; }
    const r = { ...cuerpo, pidio };
    if (r.estado === 'en-curso' && !r.hacia) { r.estado = 'reservada'; revisa(pidio); }
    if (r.estado === 'lista') r.tarde = suelta(r);
    pinta(cuerpoDe(r), conFoco);
    if (!r.hacia) return;
    espera = r;
    avisa();
  }

  /** Pregunta o pide, y dice el resultado. `pidio`: la persona apretó el botón, aunque esta vez solo se pregunte. */
  async function va(method, sinRespuesta, pidio = method === 'POST') {
    if (ocupado) return;
    ocupado = true;
    const mia = vez;
    try {
      const r = await pideYa(method);
      if (mia === vez) contesta(r, pidio, sinRespuesta, method === 'POST');
    } catch {
      if (mia === vez) pinta(html`<p>${sinRespuesta}</p>`, method === 'POST');
    } finally {
      if (mia === vez) ocupado = false;
    }
  }

  return {
    boton: (e) => (e.sesion && e.acceso.pideDatos ? html`<button type="button" class="tb-btn" data-datos>Pedir datos</button>` : ''),
    avisos(e) {
      const dice = espera && e.sesion ? avisoDe(espera, e.docs.externo, hora()) : '';
      if (!dice) espera = null;
      return dice ? [dice] : [];
    },
    acciones: {
      datos() {
        temporizador.clearTimeout(turno); // esta pregunta vale por la programada: si corriera después, taparía el botón
        abre('Pedir datos nuevos', html`<div data-pedido-caja tabindex="-1" role="status"><p>Consultando…</p></div>`);
        return va('GET', NO_RESPONDE);
      },
      pide() {
        if (ocupado) return null; // ya hay una pregunta en camino: el botón queda como está, para apretarlo otra vez
        temporizador.clearTimeout(turno);
        const en = caja(), boton = en?.querySelector('[data-pide]');
        if (en) en.dicho = null; // el botón cambia aquí abajo: aunque la respuesta traiga el mismo texto, hay que escribirla
        if (boton) { boton.setAttribute('aria-disabled', 'true'); boton.textContent = 'Pidiendo…'; }
        return va('POST', 'No llegó la respuesta, y no se sabe si el pedido salió. Abra esta ventana otra vez en un minuto: ahí se ve.');
      },
    },
    olvida() { temporizador.clearTimeout(turno); vez += 1; ocupado = false; espera = null; },
  };
}
