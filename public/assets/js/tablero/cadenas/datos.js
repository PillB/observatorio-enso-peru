// De dónde sale el documento de «Ruta de los alimentos» y cómo se renueva con la página abierta. Qué dice el documento lo revisa documento.js.
import { pide } from '../publico/dengue-geo.js';
import { revisa } from './documento.js';

/** Primero, lo último que armó el robot; si no llega o no pasa la revisión, la copia que se publicó con el sitio. */
export const ROBOT = 'data/cadenas/cadenas.json', COPIA = 'assets/tablero/cadenas/cadenas.json';
/** El robot corre cada tres horas: con media se ve lo nuevo el mismo rato. */
export const CADA = 30 * 60e3;

/** El primer documento que llega y pasa la revisión. Por qué no sirvió el anterior queda en la consola: la página se ve igual, con datos de antes. */
export async function trae(pideUno = pide, registra = console.warn) {
  const fallas = [];
  for (const ruta of [ROBOT, COPIA]) {
    try {
      const doc = revisa(await pideUno(ruta));
      if (fallas.length) registra(`Ruta de los alimentos: se usa ${ruta}. ${fallas.join('. ')}`);
      return doc;
    } catch (e) { fallas.push(`${ruta} no sirvió: ${e.message}`); }
  }
  throw new Error(fallas.join('. '));
}

/** Con la página abierta, el más nuevo de los dos: si un día el robot no responde, la copia del sitio es más vieja que lo que ya se ve. */
export const elMasNuevo = (antes, llega) => (llega && Date.parse(llega.generado) > Date.parse(antes.generado) ? llega : antes);

/** Una pantalla puede quedar abierta semanas. ``mira(doc)`` vuelve a escribirla, haya llegado algo o no: un dato también vence solo. ``libre()``: nadie está
 *  mirando la historia ni otra semana a medio camino; si no, se deja para la próxima. */
export function vigila({ caja, doc, mira, libre, traeOtra = trae }) {
  let va = doc, ultima = Date.now();
  const renueva = async () => {
    ultima = Date.now();
    va = elMasNuevo(va, await traeOtra().catch(() => null)); // no falla: sigue lo que se veía
    if (caja.isConnected && libre()) mira(va);
  };
  const toca = () => {
    if (!caja.isConnected) { clearInterval(cada); document.removeEventListener('visibilitychange', toca); return undefined; }
    return !document.hidden && Date.now() - ultima >= CADA ? renueva() : undefined;
  };
  const cada = setInterval(toca, CADA);
  document.addEventListener('visibilitychange', toca);
}
