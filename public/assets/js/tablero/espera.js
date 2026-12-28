// Un servidor que se cuelga no da error: deja el pedido abierto para siempre. Aquí se le pone plazo.

/** Lo que se espera una respuesta entera. Los tres documentos llegan en 1 a 3 s; un teléfono con mala señal necesita más. */
export const ESPERA = 20e3;

/** El servidor aceptó el pedido y no terminó de contestar a tiempo. No es lo mismo que no tener red. */
export class Tarda extends Error {}

/** Corre ``hace(signal)`` y, si no termina en ``espera``, corta el pedido y falla con ``Tarda``. Se incluye leer el cuerpo. */
export async function conPlazo(hace, { espera = ESPERA, reloj = globalThis, control = new AbortController() } = {}) {
  let turno;
  const plazo = new Promise((_, no) => { turno = reloj.setTimeout(() => { no(new Tarda('El servidor no responde')); control.abort(); }, espera); });
  try {
    return await Promise.race([hace(control.signal), plazo]);
  } finally {
    reloj.clearTimeout(turno);
  }
}
