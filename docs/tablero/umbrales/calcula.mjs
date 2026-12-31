// Las cuentas de los umbrales propuestos: percentiles de la historia de cada indicador, para su nivel y para su cambio en un día, una semana, un mes y un año.
// Funciones puras. Qué se propone para cada uno está en propuestas.mjs; el texto, en sustento.mjs.

export const PLAZOS = ['dia', 'semana', 'mes', 'ano'];
/** Percentiles de la propuesta: el medio se pasa 1 de cada 4 veces y el alto, 1 de cada 20. */
export const MEDIO = 0.75, ALTO = 0.95;
/** Con menos cambios que estos, un percentil 95 lo decide un solo dato. */
export const BASTAN = 20;
/** En ningún plazo hace falta más que esto para que un alza sea media o alta: un número que se duplica siempre es alto. */
export const TOPE = [50, 100];
/** Menos que esto no se marca, aunque sea raro: no cambia una decisión. */
export const PISO = [5, 10];
const PASOS_PCT = [1, 1.5, 2, 3, 4, 5, 7, 10, 15, 20, 25, 30, 40, 50, 60, 75, 100];
const PASOS_PUNTOS = [0.02, 0.05, 0.1, 0.2, 0.3, 0.5, 0.75, 1, 1.5, 2, 3, 4, 5, 7, 10, 15, 20, 25, 30, 40, 50];

export function percentil(valores, p) {
  const v = [...valores].sort((a, b) => a - b), k = (v.length - 1) * p, i = Math.floor(k);
  return v[i] + ((v[i + 1] ?? v[i]) - v[i]) * (k - i);
}
/** Dos cifras: 27 954 → 28 000. Más precisión fingiría que el corte es una medida. */
export const redondo = (x, cifras = 2) => Number(x.toPrecision(cifras));
/** El paso más cercano, en proporción: 12,8 → 15 y no 10. */
export const alPaso = (x, puntos) => (puntos ? PASOS_PUNTOS : PASOS_PCT).reduce((a, b) => (Math.abs(Math.log(b / Math.max(x, 1e-9))) < Math.abs(Math.log(a / Math.max(x, 1e-9))) ? b : a));

/** Lo de un tramo: su suma, su promedio, su máximo o lo último. Un promedio perdona 3 de cada 10 días sin dato; una suma, ninguno. */
export function resume(tramo, modo) {
  const con = tramo.filter((v) => v !== null), suma = con.reduce((a, b) => a + b, 0);
  if (con.length < tramo.length * (modo === 'suma' ? 1 : 0.7)) return null;
  return { suma, max: Math.max(...con), ultimo: con.at(-1) }[modo] ?? suma / con.length;
}
/** {largo, atras}: cuántos períodos junta cada plazo y contra cuáles se comparan. Un año atrás son 52 semanas, para caer en el mismo día. */
const VENTANAS = {
  dia: { dia: [1, 1], semana: [7, 7], mes: [28, 28], ano: [7, 364] },
  semana: { semana: [1, 1], mes: [4, 4], ano: [4, 52] },
  mes: { mes: [1, 1], ano: [1, 12] },
};
function unCambio(ahora, antes, { sube, puntos, minimo }) {
  if (!puntos && (antes <= 0 || antes < minimo)) return null;
  return (sube ? 1 : -1) * (puntos ? ahora - antes : (ahora / antes - 1) * 100);
}
/** Todos los cambios que hubo en un plazo, en % o en puntos, con lo que empeora en positivo. ``minimo``: con menos que eso antes, un porcentaje engaña. */
export function cambios(serie, plazo) {
  const { valores, cada, modo } = serie, [largo, atras] = VENTANAS[cada][plazo] || [Infinity, 0], son = [];
  for (let fin = valores.length; fin - atras - largo >= 0; fin -= 1) {
    const ahora = resume(valores.slice(fin - largo, fin), modo), antes = resume(valores.slice(fin - atras - largo, fin - atras), modo);
    const cambio = ahora === null || antes === null ? null : unCambio(ahora, antes, serie);
    if (cambio !== null) son.push(cambio);
  }
  return son;
}
const entre = (x, a, b) => Math.min(Math.max(x, a), b);
const siguiente = (x, puntos) => (puntos ? PASOS_PUNTOS : PASOS_PCT).find((p) => p > x) ?? x * 2;
/** De dos percentiles, el par que se propone: [medio, alto], con pasos fáciles de leer. */
export function par(p75, p95, { puntos = false, piso = puntos ? [0, 0] : PISO } = {}) {
  const [medio, alto] = [p75, p95].map((x, k) => (puntos ? alPaso(Math.max(x, piso[k]), true) : alPaso(entre(x, piso[k], TOPE[k]), false)));
  return [medio, alto > medio ? alto : siguiente(medio, puntos)];
}
/** El cambio de un plazo con su cuenta, o null si no hay historia que alcance. */
export function deHistoria(serie, plazo) {
  const son = cambios(serie, plazo);
  if (son.length < BASTAN) return null;
  const p75 = percentil(son, MEDIO), p95 = percentil(son, ALTO);
  return { corte: par(p75, p95, serie), n: son.length, p75, p95 };
}
/** Sin historia: cuánto cambia por azar una cuenta de ``x`` entre dos lecturas (Poisson: la diferencia de dos cuentas tiene una desviación de √(2x)). Un alza así de
 * grande sale por casualidad 1 de cada 10 veces, el medio, o 1 de cada 40, el alto. */
export const Z = [1.28, 1.96];
export function porAzar(x) {
  const [p75, p95] = Z.map((z) => z * Math.sqrt(2 / x) * 100);
  return { corte: par(p75, p95), x, p75, p95 };
}
/** Cuántas veces de cada 100 la historia llegó a un corte. */
export const alcanzan = (valores, corte, sube) => (100 * valores.filter((v) => (sube ? v >= corte : v <= corte)).length) / valores.length;
