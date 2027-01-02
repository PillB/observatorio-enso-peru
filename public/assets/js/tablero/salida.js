// «Salir» de las pantallas. Lo interno se oculta al instante, pero la sesión es una cookie que la página no puede borrar:
// si el servidor no confirma, sigue abierta para quien use el equipo después. Mientras no confirme queda una marca en el
// navegador, la misma de la consola de carga (public/admin/salida.js), sin cuenta ni datos. Con ella, al recargar se cierra
// la sesión antes de preguntar por ella. En un televisor nadie aprieta «otra vez»: se insiste solo, cada minuto.
import { conPlazo } from './espera.js';

export const MARCA = 'salida-pendiente-tablero';
export const CADA_INTENTO = 60e3;

/** Cómo quedó: «cerrada» (un 401 también lo es: ya no había sesión), «otra» si en este navegador ya entró otra cuenta, que sigue abierta, o «pendiente». */
async function comoQuedo(r) {
  if (r.ok || r.status === 401) return 'cerrada';
  return r.status === 409 && (await r.json().catch(() => ({}))).otraCuenta ? 'otra' : 'pendiente';
}

/**
 *   pide(signal) → Response del cierre
 *   dice(como): «cerrando», «cerrada», «otra» o «pendiente»; se llama en cada paso
 *   ocupado(): si alguien está ingresando ahora; un cierre en ese momento podría llevarse su sesión nueva
 */
export function salida({ pide, dice, ocupado = () => false, almacen = () => localStorage, reloj = globalThis }) {
  let control = null, turno = null, guardada = false;
  const usa = (f) => { try { return f(almacen()); } catch { return null; } }; // almacenamiento bloqueado: funciona sin recuerdo
  const marcada = () => usa((a) => a.getItem(MARCA)) === '1';

  function suelta() {
    control?.abort();
    control = null;
  }

  function termina() {
    suelta();
    reloj.clearInterval(turno);
    turno = null;
    usa((a) => a.removeItem(MARCA));
  }

  async function intenta() {
    if (control || ocupado()) return;
    // Otra pestaña quitó la marca: cerró esa sesión o entró alguien. Insistir cerraría la sesión de esa persona.
    if (guardada && !marcada()) { termina(); dice('cerrada'); return; }
    const mio = control = new AbortController();
    const como = await conPlazo((signal) => pide(signal).then(comoQuedo), { reloj, control: mio }).catch(() => 'pendiente');
    if (control !== mio) return;
    control = null;
    if (como !== 'pendiente') termina();
    dice(como);
  }

  return {
    pendiente: marcada,
    /** Anota la salida y no la suelta hasta que el servidor confirme. */
    sale() {
      suelta();
      usa((a) => a.setItem(MARCA, '1'));
      guardada = marcada();
      turno ??= reloj.setInterval(intenta, CADA_INTENTO);
      dice('cerrando');
      return intenta();
    },
    suelta,
    /** Alguien ingresó: su sesión reemplaza a la que faltaba cerrar. */
    entro: termina,
  };
}
