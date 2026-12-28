// Los avisos oficiales de todos los peligros que lee el sitio (feed.json), vistos desde el tablero: calor, incendios, oleaje o
// tsunami no tienen tema propio en «Cómo amaneció». Usa las mismas cuentas que la portada y el mapa (avisos-hoy.js y
// alertmap.js), para que no digan dos cosas. No asigna niveles: repite el de cada institución. Se carga aparte
// (lecturas.js): si falla, el resto del tablero sigue.
import { DEP_NAMES } from '../lib/departamentos.js';
import { prepare, rankLater, rankNow } from '../alertmap.js';
import { dudas, HORAS_VIEJA, motivoDe, nivelesHoy, ORDEN, TSUNAMI } from '../avisos-hoy.js';
import { SIN_LEER } from './oficiales.js';
import { horasDesde } from './tiempo.js';

const AHORA = ['vigente', 'en-curso'];

const fila = (a, rango, desde = null) => ({
  id: a.id, motivo: motivoDe(a), rango, etiqueta: a.sev?.label || '', titulo: a.title, institucion: a.inst, url: a.url,
  donde: a.deps.map((d) => DEP_NAMES[d]), desde, hasta: a.valid?.until || null, emitido: a.date,
});

/** Una alerta de la DHN rige aunque su boletín ya no sea «vigente»: la termina otro boletín, no la hora. */
const deLaDhn = (n) => n.dhn.alerta.map(({ a }) => ({ ...fila(a, a.sev.rank), motivo: TSUNAMI }));

/** Los departamentos donde ese peligro tiene hoy su nivel más alto. */
const dondeRige = (alertas, motivo, rango) => Object.keys(DEP_NAMES).sort()
  .filter((d) => alertas.some((a) => motivoDe(a) === motivo && a.deps.includes(d) && rankNow(a, d) === rango)).map((d) => DEP_NAMES[d]);

/** Un peligro por línea, con su nivel más alto de hoy. */
function porMotivo(filas, alertas) {
  return ORDEN.filter((m) => filas.some((f) => f.motivo === m)).map((motivo) => {
    const suyas = filas.filter((f) => f.motivo === motivo), rango = Math.max(...suyas.map((f) => f.rango));
    return { motivo, rango, avisos: suyas.length, donde: rango ? dondeRige(alertas, motivo, rango) : [] };
  });
}

const alto = (a, b) => b.rango - a.rango || ORDEN.indexOf(a.motivo) - ORDEN.indexOf(b.motivo);

/** ``feed``: lo último que se leyó, o null. ``estado``: «viejo» si nadie leyó las fuentes en ``HORAS_VIEJA`` horas o ninguna respondió. */
export function lee(feed, ahora) {
  if (!feed) return SIN_LEER;
  const { alerts, generatedAt } = prepare(feed, ahora), n = nivelesHoy(feed, ahora);
  const dhn = deLaDhn(n), yaDhn = new Set(dhn.map((f) => f.id));
  const rigen = alerts.filter((a) => AHORA.includes(a.phase) && a.kind !== 'deteccion'); // un foco de calor visto por satélite no es un aviso
  const filas = [...dhn, ...rigen.filter((a) => !yaDhn.has(a.id)).map((a) => fila(a, rankNow(a, '')))].sort(alto);
  const proximos = alerts.filter((a) => rankLater(a, '') > rankNow(a, '')).map((a) => fila(a, rankLater(a, ''), a.valid?.from || null)).sort(alto);
  const vieja = !(horasDesde(generatedAt, ahora) <= HORAS_VIEJA) || !n.fuentes.ok;
  return {
    estado: vieja ? 'viejo' : 'ok', filas, proximos, motivos: porMotivo(filas, rigen), dudas: dudas(n, ahora),
    enRojo: n[3].length, evalua: n.dhn.evalua, leido: generatedAt || null,
  };
}
