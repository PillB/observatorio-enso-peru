// «Comer lo básico»: cuánto cambió en cada departamento lo que cuesta comer lo básico en las cuatro semanas que terminaron, y entre cuánto y cuánto cambiaría en las que siguen. Lo primero pasó y se
// contó; lo segundo es el rango firmado (K17). No se suman ni se dice quién pasará de un corte: eso se probó y no se sabe (docs/tablero/cadenas/pronostico-canasta.md).
import { costaria, exacto, rango } from './reglas-canasta.js';

export const LIMA = '15';
const CALLAO = '07', PASO = 5;
/** El corte de la pantalla Alimentos: crítico desde 10 %. Aquí solo cuenta lo que ya pasó. Se mira la cifra que se lee: 9,8 sale como 10. */
const MUCHO = 10;
/** Contra lo que suelen cambiar cuatro semanas en ese departamento. */
const contra = ({ pct, usual: [de, a] }) => (pct < de ? 'menos' : pct <= a ? 'igual' : Math.round(pct) >= MUCHO ? 'mucho' : 'algo');
export const deMas = ({ va }) => va === 'mucho' || va === 'algo';
/** Donde el precio oficial se repite semanas enteras, lo que ya cambió tampoco dice nada: un «0 %» ahí es que nadie lo volvió a preguntar. */
export const REPITE = /^su precio se repite/;
/** ``motivo`` es de quien hizo la cuenta: a la pantalla pasa solo lo que traduce ``calla``. */
const uno = ({ departamento: id, nombre, desde, hasta, publicable, cambio, motivo = '', yaCambio: ya }) => ({
  id, nombre, desde, hasta, motivo, rango: publicable ? rango(cambio) : null, exacto: publicable ? exacto(cambio) : null, dicho: publicable ? costaria({ nombre, cambio }).replaceAll(' %', '\u00a0%') : '', ya: ya && !REPITE.test(motivo) ? { ...ya, va: contra(ya) } : null,
});
/** Lo que ya pasó se puede ordenar: está contado. De un rango no se saca un puesto, así que sin eso van por su nombre. */
const enOrden = (l) => l.toSorted((a, b) => (b.ya?.pct ?? -Infinity) - (a.ya?.pct ?? -Infinity) || a.nombre.localeCompare(b.nombre, 'es'));
/** De dónde a dónde va cada columna, en %, de cinco en cinco. */
function tramo(valores) {
  const a = (v, redondea) => PASO * redondea(v / PASO);
  return [a(Math.min(0, ...valores), Math.floor), a(Math.max(0, ...valores), Math.ceil)];
}
export function prepara({ basicos = [] }) {
  const l = enOrden(basicos.map(uno)), con = l.filter((x) => x.ya), van = l.filter((x) => x.rango);
  if (!con.length && !van.length) return null;
  return { l, con, van, yaFue: con[0]?.ya ?? null, viene: van[0] ?? null, enYa: tramo(con.flatMap(({ ya }) => [ya.pct, ...ya.usual])), enRango: tramo(van.flatMap((x) => x.rango)), tope: Math.max(...l.map((x) => alturas(x).hasta ?? alturas(x).ahora)) };
}
/** Lo que mide el tubo en cada parte: 100 es lo que costaba antes. Las próximas cuatro semanas se cuentan contra las que terminaron, y sin redondear: con los dos porcentajes ya redondeados, el producto sale distinto en 9 de 15. */
export function alturas({ ya, exacto: r }) {
  const ahora = 100 + (ya?.pct ?? 0), en = (v) => (ahora * (100 + v)) / 100;
  return { ahora, ...(r ? { de: en(r[0]), hasta: en(r[1]) } : {}) };
}
/** El que se mira: el que escogió la persona; si no, Lima. */
export const mirado = (m, id) => m.l.find((x) => x.id === id) ?? m.l.find((x) => x.id === LIMA) ?? m.l[0];
/** «18 departamentos y el Callao». */
export const cuentaDe = (l) => ({ departamentos: l.filter((x) => x.id !== CALLAO).length, callao: l.some((x) => x.id === CALLAO) });
