// «En el camino»: lo que gasta un camión en diésel cuando su vía está cortada y el diésel subió. Es una cuenta exacta y no un efecto medido: kilómetros por precio.
// Como se multiplican, los dos juntos suman más que cada uno por su lado, y esa parte existe solo cuando pasan las dos cosas.

const pesa = (o) => Math.max(o.parte ?? 0, o.ahora ?? 0);
/** Un diésel que subió menos que esto, en %, o que bajó, no es una segunda causa: entonces se mira el camino largo solo, al precio de hoy. */
const CUENTA = 5;
/** El viaje con una sola causa: se compara con el camino de siempre al precio de hoy. Lo que agrega la vuelta sale del mismo camión en cada punta: con los dos, menos
 *  con el diésel solo. */
function sola(v) {
  const agrega = v.centimos.juntos.map((c, k) => c - v.centimos.diesel[k]);
  return { ...v, sola: true, todo: v, pct: { via: v.pct.via, diesel: 0, extra: 0, juntos: v.pct.via }, centimos: { via: agrega, diesel: [0, 0], juntos: agrega } };
}
const suViaje = (v) => (v.pct.diesel < CUENTA ? sola(v) : { ...v, sola: false, todo: v });
/** Los orígenes de un alimento con la vía cortada en el reporte de hoy y otra por donde dar la vuelta. Con el reporte vencido no hay «hoy». */
function suyos({ id, nombre, camino, cortes, precio }) {
  if (!cortes) return null;
  const l = camino.origenes.filter((o) => o.viaje && o.cortes?.length).sort((a, b) => pesa(b) - pesa(a)).map((o) => ({ ...o, viaje: suViaje(o.viaje) }));
  return l.length ? { id, nombre, fecha: camino.fecha, origenes: l, kilo: precio.reciente ?? null } : null;
}
/** ``son``: los alimentos como los deja pantalla.js. Sin ningún origen que dé la vuelta da null, y la vista no se ofrece. */
export function prepara(son) {
  const l = son.map(suyos).filter(Boolean);
  return l.length ? { l } : null;
}

/** Cuánto suma cada parte, en % del viaje con que se compara. ``via`` y ``diesel`` van de 0, cerrada, a 1, abierta: lo de ir juntos crece con las dos. */
export const suma = ({ pct }, { via, diesel }) => ({ via: pct.via * via, extra: pct.extra * via * diesel, diesel: pct.diesel * diesel });
export const total = (v, x) => { const s = suma(v, x); return s.via + s.extra + s.diesel; };
/** En cuál de las cuatro situaciones está: 'juntos', 'via', 'diesel' o '' si es el viaje con que se compara. */
export const cualEs = ({ via, diesel }) => (via && diesel ? 'juntos' : via ? 'via' : diesel ? 'diesel' : '');
/** Los céntimos por kilo que agrega esa situación: del camión que menos gasta al que más. */
export const centimos = (v, x) => v.centimos[cualEs(x)] ?? [0, 0];
