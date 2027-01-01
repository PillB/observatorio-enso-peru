// «En la chacra», la lluvia: los años en que llovió fuerte en un lugar y la cosecha que vino meses después, uno debajo del otro. Van juntos y no se sabe si uno trae al
// otro: por eso la lluvia va aparte del tubo y nada pasa de ella a él.

/** Las series empiezan en noviembre del año anterior: enero es el tercero de los catorce meses. */
export const MESES = 14, ENERO = 2;
/** Los dos meses de los que habla la frase firmada, contados desde enero en 0. */
export const MENOS = [7, 8];
/** Por debajo de esta parte de lo usual en todos los meses de antes, la cosecha ya venía baja: lo que hubo de menos no empezó con la lluvia. */
const BAJO = 0.85;
const num = Number.isFinite;
const juntos = (l) => (MENOS.every((m) => num(l[m])) ? MENOS.reduce((s, m) => s + l[m], 0) : null);
/** Lo que va sumando desde enero. Sin ninguna semana todavía no hay suma, y no es un cero. */
const sumado = ({ semanas }) => (semanas.some(num) ? Math.max(...semanas.filter(num)) : null);

function anio(a, [de, hasta]) {
  const cuenta = (i) => i >= ENERO + de - 1 && i <= ENERO + hasta - 1, hay = juntos(a.cosecha), usual = juntos(a.usual);
  return { ano: a.ano, suma: sumado(a), lluvia: a.lluvia.map((mm, i) => ({ mm, cuenta: cuenta(i) })), antes: a.lluvia.slice(0, ENERO).every(num) ? a.lluvia[0] + a.lluvia[1] : null,
    llena: a.cosecha.map((v, m) => (num(v) && a.usual[m] > 0 ? v / a.usual[m] : null)), cosecha: hay !== null && usual !== null ? { hay, usual } : null };
}
const mayor = (l, minimo = 0) => Math.max(minimo, ...l.filter(num));
function una(r, nombre) {
  const anos = r.anos.map((a) => anio(a, r.mesesDeLluvia)), ahora = { ...anio(r.ahora, r.mesesDeLluvia), corre: true }, filas = [...anos, ahora];
  return { id: r.alimento, nombre, r, anos, ahora, filas, mm: mayor(filas.flatMap((f) => f.lluvia.map((x) => x.mm)), 1), lleno: mayor(filas.flatMap((f) => f.llena), 1) };
}
/** ``son``: los alimentos de la pantalla. Sin nada que se haya repetido da null, y la vista no se ofrece. */
export function prepara({ repeticiones = [] }, son) {
  const l = repeticiones.flatMap((r) => { const a = son.find((x) => x.id === r.alimento); return a ? [una(r, a.nombre)] : []; });
  return l.length ? { l } : null;
}
/** Enero todavía no tiene lluvia que le llegue a la cosecha: si ya había poco, y siguió así hasta agosto, se dice al lado de lo que hubo de menos.
 *  De este año no: también puede haber llovido fuerte antes de enero. */
export const veniaBajo = ({ corre, cosecha, llena }) => !corre && cosecha !== null && llena.slice(0, MENOS[0]).every((v) => v !== null && v < BAJO);
/** Este año ya pasó la raya. */
export const pasoLaRaya = ({ ahora, r }) => ahora.suma !== null && ahora.suma >= r.umbral;

/** Cómo van los otros a la misma altura del año: los que pasaron la raya, del que menos llevaba al que más, y lo más que llevaba uno de los demás. */
export function aEstaAltura({ r }) {
  const k = r.ahora.semanas.findLastIndex(num), en = (l) => l[Math.min(k, l.length - 1)], suyos = r.anos.map((a) => en(a.semanas)).filter(num);
  return k < 0 || !suyos.length ? null : { de: Math.min(...suyos), a: Math.max(...suyos), otros: en(r.secos.semanas) };
}
