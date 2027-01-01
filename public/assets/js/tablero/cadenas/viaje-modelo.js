// «En el camino»: lo que gasta un camión en diésel cuando su vía está cortada y el diésel subió. Es una cuenta exacta y no un efecto medido: kilómetros por precio.
// Como se multiplican, los dos juntos suman más que cada uno por su lado, y esa parte existe solo cuando pasan las dos cosas.

const DIA = 864e5, dias = (a, b) => (Date.parse(b) - Date.parse(a)) / DIA;
const pesa = (o) => Math.max(o.parte ?? 0, o.ahora ?? 0);
/** Un diésel que subió menos que esto, en %, o que bajó, no es una segunda causa: entonces se mira el camino largo solo, al precio de hoy. */
const CUENTA = 5;
/** El viaje con una sola causa: se compara con el camino de siempre al precio de hoy. Los kilómetros de más son los mismos, y sus céntimos van al precio de hoy. */
function sola(v) {
  const agrega = alReabrir(v);
  return { ...v, sola: true, todo: v, pct: { via: v.pct.via, diesel: 0, extra: 0, juntos: v.pct.via }, centimos: { via: agrega, diesel: [0, 0], juntos: agrega } };
}
const suViaje = (v) => (v.pct.diesel < CUENTA ? sola(v) : { ...v, sola: false, todo: v });
/** Cuánto manda, en %, lo que no tiene ninguna vía cortada, contado igual que lo cortado. «Otros» no entra: de ellos no se sabe el camino. */
const loLibre = ({ origenes }, cortes) => origenes.filter((o) => o.lugar !== 'otros' && !o.cortes?.length).reduce((s, o) => s + (o[cortes?.deAhora ? 'ahora' : 'parte'] ?? 0), 0);
/** Los orígenes de un alimento con la vía cortada en el reporte de hoy y otra por donde dar la vuelta. Uno con su vía cortada y sin otra, o sin ninguna cortada, también va, con
 *  ``origenes`` vacío: si su botón faltara, se leería que no le pasa nada, y quien viene mirándolo caería en otro alimento. */
function suyos({ id, nombre, camino, cortes, vencidos, precio }) {
  if (!camino || vencidos) return null;
  const l = camino.origenes.filter((o) => o.viaje && o.cortes?.length).sort((a, b) => pesa(b) - pesa(a)).map((o) => ({ ...o, viaje: suViaje(o.viaje) }));
  return { id, nombre, fecha: camino.fecha, origenes: l, cortes, libre: loLibre(camino, cortes), kilo: precio?.reciente ?? null };
}
/** El galón ya no es el más caro de estos meses y cuesta menos que hace cuatro semanas: entonces se dice hasta dónde llegó, porque «diésel caro» se lee como que sube. */
const CUATRO = 28, BAJO = 0.95;
function cima(serie = [], desde, { fecha, valor }) {
  const suyos_ = serie.filter(([f, v]) => f >= desde && f <= fecha && Number.isFinite(v)), alto = suyos_.reduce((m, x) => (x[1] > (m?.[1] ?? 0) ? x : m), null);
  const hace = suyos_.findLast(([f]) => dias(f, fecha) >= CUATRO);
  return alto && hace && valor < alto[1] * BAJO && valor < hace[1] ? { fecha: alto[0], valor: alto[1] } : null;
}
/** ``son``: los alimentos como los deja pantalla.js, y ``diesel``, el nodo de su precio. Sin ningún origen que dé la vuelta da null, y la vista no se ofrece. Con el reporte vencido no
 *  hay «hoy», y tampoco. */
export function prepara(son, diesel) {
  const l = son.map(suyos).filter(Boolean), con = l.flatMap((f) => f.origenes)[0]?.viaje;
  return con ? { l, cima: cima(diesel?.serie, con.antes.fecha, con.hoy) } : null;
}
/** El alimento del que más llega por una vía cortada con vuelta: con él se abre si nadie escogió otro. */
export const elQueMas = ({ l }) => l.filter((f) => f.origenes.length).reduce((a, b) => (pesa(b.origenes[0]) > pesa(a.origenes[0]) ? b : a)).id;
/** Lo que costaría menos un kilo, en céntimos, si hoy volviera al camino de siempre: los kilómetros de más al precio de hoy. */
export const alReabrir = ({ centimos: c, antes, hoy }) => c.via.map((v) => (v * hoy.valor) / antes.valor);

/** Cuánto suma cada parte, en % del viaje con que se compara. ``via`` y ``diesel`` van de 0, cerrada, a 1, abierta: lo de ir juntos crece con las dos. */
export const suma = ({ pct }, { via, diesel }) => ({ via: pct.via * via, extra: pct.extra * via * diesel, diesel: pct.diesel * diesel });
export const total = (v, x) => { const s = suma(v, x); return s.via + s.extra + s.diesel; };
/** En cuál de las cuatro situaciones está: 'juntos', 'via', 'diesel' o '' si es el viaje con que se compara. */
export const cualEs = ({ via, diesel }) => (via && diesel ? 'juntos' : via ? 'via' : diesel ? 'diesel' : '');
/** Los céntimos por kilo que agrega esa situación: del camión que menos gasta al que más. */
export const centimos = (v, x) => v.centimos[cualEs(x)] ?? [0, 0];
