// Cómo estaba lo propio hace 24 horas, para decir «ayer: 93 de 100». Es interno: vive en la memoria de la página y se
// borra con la sesión. Se pide aparte y cada media hora, porque cambia despacio y pesa tanto como el de hoy.
import { conPlazo, ESPERA } from './espera.js';

export const CADA_AYER = 30 * 60e3;
const REINTENTO = 5 * 60e3;
const ESQUEMA = 'tablero-interno/1';

/** ``pide(signal)`` → Response; ``avisa()`` corre cuando llega un documento. ``sigue(sesion)`` se llama en cada dibujo. */
export function deAyer({ pide, avisa, ahora = Date.now, espera = ESPERA }) {
  let doc = null, proxima = -Infinity, sesionDe = 0;

  function borra() {
    doc = null;
    proxima = -Infinity;
    sesionDe += 1; // una respuesta que venga en camino ya no es de esta sesión
  }

  async function trae() {
    const mia = sesionDe;
    proxima = ahora() + REINTENTO;
    const nuevo = await conPlazo(async (signal) => { const r = await pide(signal); return r.ok ? r.json() : null; }, { espera }).catch(() => null);
    if (mia !== sesionDe || nuevo?.schema !== ESQUEMA) return;
    doc = nuevo;
    proxima = ahora() + CADA_AYER;
    avisa();
  }

  return {
    doc: () => doc,
    sigue(sesion) {
      if (!sesion) borra();
      else if (ahora() >= proxima) return trae();
      return undefined;
    },
  };
}
