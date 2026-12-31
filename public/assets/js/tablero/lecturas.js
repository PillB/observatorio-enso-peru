// Los documentos públicos del sitio que resume la pestaña «Indicadores»: avisos, boletín, radar, series del océano, memoria de
// desastres y la revisión de estaciones. Se piden con la sesión abierta, cada uno a su ritmo; si uno falla, queda el
// anterior y su edad se juzga al leerlo.
import { conPlazo, ESPERA } from './espera.js';

const REINTENTO = 5 * 60e3;
/** La señal de GLP vehicular (senal-glp.js): la piden las pantallas y la página pública de combustible. */
export const LECTURA_GLP = { id: 'glp', documento: 'glp/senal.json', minutos: 60 };

export const LECTURAS = [
  { id: 'avisos', documento: '../data/feed.json', minutos: 10 },
  { id: 'boletin', documento: '../data/boletin.json', minutos: 30 },
  { id: 'radar', documento: '/api/tablero/radar', minutos: 5 },
  { id: 'series', documento: '../data/dashboard.json', minutos: 60 },
  { id: 'pluviometros', documento: 'estaciones/pluviometros.json', minutos: 720 },
  { id: 'desbordes', documento: 'estaciones/desbordes.json', minutos: 720 },
  { id: 'memoria', documento: '../assets/historico/resumen.json', minutos: 720 },
  LECTURA_GLP,
];

/** ``pide(documento, signal)`` → Response; ``avisa()`` corre cuando algo llega o falla. ``doc(id)``: undefined mientras se lee
 * por primera vez, null si nunca llegó. ``fallo(id)``: si es null porque no se pudo leer, y no porque el servidor contestó que no hay. */
export function lecturas({ lista = LECTURAS, pide, avisa, ahora = Date.now, registra = console.error, espera = ESPERA }) {
  const estado = new Map(lista.map((l) => [l.id, { doc: undefined, fallo: false, proxima: -Infinity }]));

  async function trae(l) {
    const e = estado.get(l.id);
    e.proxima = ahora() + REINTENTO;
    try {
      e.doc = await conPlazo(async (signal) => {
        const r = await pide(l.documento, signal);
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json();
      }, { espera });
      e.fallo = false;
      e.proxima = ahora() + l.minutos * 60e3;
    } catch (x) {
      e.fallo ||= e.doc === undefined;
      e.doc ??= null;
      registra(`Tablero, ${l.documento}:`, x);
    }
    avisa();
  }

  return {
    sigue: (sesion) => (sesion ? Promise.all(lista.filter((l) => ahora() >= estado.get(l.id).proxima).map(trae)) : undefined),
    doc: (id) => estado.get(id).doc,
    fallo: (id) => estado.get(id).fallo,
  };
}
