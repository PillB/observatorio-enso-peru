// Los caminos de hoy: qué parte de lo que suele llegar de un alimento tiene una vía cortada entre su origen y Lima. Es una cuenta de dos listas que
// coinciden, la de los orígenes y la de los cortes: no dice que la carga dejó de llegar, y ninguna frase de aquí lo sugiere.
import { PROVINCIA } from '../lugares-peru.js';
import { lista } from '../publico/alimentos-modelo.js';
import { fechaCorta } from '../tiempo.js';
import { conArticulo } from './origen-nombres.js';

/** Desde qué parte, en %, el aviso va arriba de todo y en el botón del alimento. Con menos sale en su tubo y en la leyenda: 4 % no es la noticia del día. */
export const GRAVE = 10;
const OTROS = 'otros';
const cortado = (o) => o.cortes.length > 0;
const suma = (l) => l.reduce((s, o) => s + o.parte, 0);
/** El reporte anota cada daño, y varios caen en el mismo kilómetro: se cuentan los puntos, no los renglones. */
const puntos = (cortes) => [...new Map(cortes.map((c) => [`${c.via} ${c.lugar} ${c.km ?? ''}`, c])).values()];

/** Un reporte de vías vale los días que dice su fuente: pasado eso, avisar «vía cortada» es mandar a mirar donde ya no es. */
const DIAS = 2;
export const vencido = (camino, maxDias, ahora) => Boolean(camino) && (ahora - Date.parse(`${camino.fecha}T05:00:00Z`)) / 864e5 > (maxDias ?? DIAS) + 1;

/** Lo que tiene una vía cortada, o null si nada. ``sinOtra``: la parte que tampoco tiene otra ruta abierta. */
export function cortadas(camino) {
  const origenes = (camino?.origenes ?? []).filter(cortado), cortes = [...new Map(origenes.flatMap((o) => o.cortes).map((c) => [JSON.stringify(c), c])).values()];
  return origenes.length ? { fecha: camino.fecha, origenes, anotados: cortes.length, parte: suma(origenes), mayor: origenes.reduce((a, b) => (b.parte > a.parte ? b : a)).lugar, sinOtra: suma(origenes.filter((o) => o.desvio !== 'abierto')), puntos: puntos(cortes), desde: cortes.map((c) => c.desde).sort()[0] } : null;
}

/** El tubo de un origen: el de su provincia si está abierta, el de su departamento o, si no tiene, «Otros». */
function suToma(tomas, lugar) {
  const exacta = tomas.findIndex((x) => x.lugar === lugar), deptos = tomas.findIndex((x) => x.depto === lugar.slice(0, 2) && (x.resto || x.lugar === x.depto));
  return [exacta, deptos, tomas.findIndex((x) => x.lugar === OTROS)].find((k) => k >= 0);
}
/** Qué parte de cada toma, de 0 a 1, tiene hoy su vía cortada: eso es lo que cierra la compuerta. */
export function cierres(camino, tomas) {
  const van = tomas.map(() => ({ todo: 0, cerrado: 0 }));
  for (const o of (camino?.origenes ?? []).filter((x) => x.lugar !== OTROS)) {
    const x = van[suToma(tomas, o.lugar)];
    if (x) Object.assign(x, { todo: x.todo + o.parte, cerrado: x.cerrado + (cortado(o) ? o.parte : 0) });
  }
  return van.map(({ todo, cerrado }) => (todo ? cerrado / todo : 0));
}

// --- En palabras ----------------------------------------------------------------------------------------------------------

const CONOCIDA = { 'PE-1S': 'la Panamericana Sur', 'PE-1N': 'la Panamericana Norte', 'PE-22': 'la Carretera Central' };
const laVia = (via) => CONOCIDA[via] ?? `la ${via}`;
const provincia = (codigo) => PROVINCIA[codigo] ?? codigo;
const enPuntos = (l) => `en ${l.length} ${l.length === 1 ? 'punto' : 'puntos'} de ${lista([...new Set(l.map((c) => provincia(c.lugar)))])}`;
const porVia = (l) => lista([...new Set(l.map((c) => c.via))].map((via) => `${laVia(via)}, ${enPuntos(l.filter((c) => c.via === via))}`));
export const enPorciento = (v) => (v < 1 ? 'menos de 1' : Math.round(v));
/** El reporte anota cortes, no rutas abiertas: de una ruta sin cortes se dice eso y no que está abierta. Y sin otra en el mapa, «conocida»: puede haberla. */
function otraRuta({ origenes, parte, sinOtra }) {
  if (!sinOtra) return 'Hay otra ruta, sin cortes en ese reporte.';
  if (sinOtra < parte) return `El ${enPorciento(sinOtra)}\u00a0% no tiene otra ruta conocida sin cortes; el resto, sí.`;
  return origenes.every((o) => o.desvio === 'no-hay') ? 'Sin otra ruta conocida.' : 'Sin otra ruta conocida que no tenga cortes.';
}
const del = (alimento) => `de ${conArticulo(alimento)}`.replace(/^de el /, 'del ');
/** El aviso en sus tres partes: cuánto, dónde y si queda otra ruta. */
export const aviso = (x, alimento) => [`Al ${fechaCorta(x.fecha)}, el ${enPorciento(x.parte)}\u00a0% ${del(alimento)} que suele llegar a Lima tiene una vía cortada en su camino:`, `${porVia(x.puntos)}, desde el ${fechaCorta(x.desde)}.`, otraRuta(x)];
const DESVIO = { abierto: 'hay otra ruta, sin cortes en ese reporte', cortado: 'la otra ruta también tiene un corte', 'no-hay': 'sin otra ruta conocida' };
/** Cada origen con todos sus cortes, como los anota el reporte. */
export const porOrigen = (x) => x.origenes.map((o) => `${o.nombre} (${enPorciento(o.parte)}\u00a0% de lo usual; ${DESVIO[o.desvio]}): ${o.cortes.map((c) => `${c.via}${c.km ? ` km ${c.km}` : ''}, ${provincia(c.lugar)}, ${c.que}, desde el ${fechaCorta(c.desde)}`).join('; ')}.`);
