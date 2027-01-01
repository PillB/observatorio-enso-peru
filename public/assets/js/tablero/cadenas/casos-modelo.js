// «En la chacra», los próximos meses: lo que puede cambiar todavía, con tres calores que ya se vieron, el usual y los de dos años después de un verano extraordinario.
// Son calores que pasaron, no un pronóstico: aquí nada dice cuál de los tres es más probable.
import { zonasDe } from './chacra-modelo.js';

/** El primero de los tres es siempre el usual; los otros son años. */
export const esUsual = (nombre) => nombre === 'usual';
/** Cuánto se pierde, en enteros, que es como se escribe. */
export const pierdeAlgo = (c) => Math.round(Math.abs(c.mas)) > 0;

// --- Un lugar ---------------------------------------------------------------------------------------------------------------

const suma = (l, de) => l.reduce((s, x) => s + de(x), 0);
/** Lo de un lugar en un caso: lo de todas sus siembras juntas si viene firmado, y si no, lo de la que más pierde. */
export const suyo = (x, i) => x.juntas?.[i] ?? x.siembras.map((s) => s.da[i]).reduce((a, b) => (b.pct < a.pct ? b : a));
function porSiembra({ cosechas, juntas = [] }) {
  const lugares = [...new Set(cosechas.map((c) => c.lugar))];
  return lugares.map((lugar) => {
    const siembras = cosechas.filter((c) => c.lugar === lugar).toSorted((a, b) => (a.siembra < b.siembra ? -1 : 1));
    return { lugar, nombre: siembras[0].nombre, siembras, parte: suma(siembras, (s) => s.parte), juntas: juntas.find((j) => j.lugar === lugar)?.da };
  });
}
/** ``pasa``: en cuáles de sus meses lo pasa, caso por caso. Un lugar que ese mes no tiene el cultivo en esa etapa no trae ese mes. */
const porMes = ({ meses }) => meses.map(({ lugar, nombre, valores, pasa }) => ({ lugar, nombre, valores: new Map(valores.map((v) => [v.mes, v.da])), pasa }));

// --- El alimento ------------------------------------------------------------------------------------------------------------

/** El orden no cambia al pasar de un caso a otro: primero, donde más se pierde en el peor de los tres, o donde más meses se suman a los de siempre. */
const masQueSiempre = ({ pasa }) => Math.max(...pasa.map((l) => l.length)) - pasa[0].length, TOTAL = 100;
const peor = (x) => (x.siembras ? Math.min(...[0, 1, 2].map((i) => suyo(x, i).pct)) : -masQueSiempre(x) - suma(x.pasa, (l) => l.length) / TOTAL);
const conCasos = (l, id) => l.find((r) => r.alimento === id && (r.casos?.cosechas?.length || r.casos?.meses?.length));
function una(regla, { id, nombre }, zonas) {
  const { casos } = regla, enSiembras = Boolean(casos.cosechas), lugares = (enSiembras ? porSiembra : porMes)(casos).map((x) => ({ ...x, zona: zonas.get(x.lugar.slice(0, 2)) ?? '' }));
  return { id, nombre, regla, enSiembras, nombres: casos.nombres, lugares: lugares.toSorted((a, b) => peor(a) - peor(b)), meses: enSiembras ? [] : [...new Set(casos.meses.flatMap((m) => m.valores.map((v) => v.mes)))].sort() };
}
/** Los alimentos que traen los tres. Sin ninguno da null, y la vista no se ofrece. */
export function prepara(doc, alimentos) {
  const l = alimentos.flatMap((a) => { const r = conCasos(doc.limites ?? [], a.id); return r ? [una(r, a, zonasDe(doc))] : []; });
  return l.length ? { l } : null;
}

// --- Lo que se dice de todos ------------------------------------------------------------------------------------------------

/** En cuántos lugares se pasa al menos un mes. */
export const cuantosPasan = ({ lugares }, i) => lugares.filter((x) => x.pasa[i].length > 0).length;
/** La siembra que más pierde en ese caso, y la más grande. */
export const laPeor = ({ siembras }, i) => siembras.reduce((a, b) => (b.da[i].pct < a.da[i].pct ? b : a));
export const laMayor = ({ siembras }) => siembras.reduce((a, b) => (b.parte > a.parte ? b : a));

/** Cuánto calor fue ese, en ese lugar, sobre el de siempre. De las siembras, en las noches de cada una; de lo que va por mes, el promedio de los primeros cuatro que vienen. */
const PRIMEROS = 4;
export const sobreLoUsual = (x, i) => {
  if (x.siembras) { const l = x.siembras.map((s) => s.da[i].valor - s.usual); return { de: Math.min(...l), a: Math.max(...l) }; }
  const l = [...x.valores].slice(0, PRIMEROS), v = suma(l, ([, da]) => da[i] - da[0]) / l.length;
  return { de: v, a: v, meses: l.map(([m]) => m) };
};

// --- De un caso a otro --------------------------------------------------------------------------------------------------------

const mezcla = (a, b, t) => a + (b - a) * t;
const entreDos = (a, b, t) => ({ ...b, ...Object.fromEntries(['valor', 'sobre', 'menos', 'mas'].filter((c) => c in b).map((c) => [c, mezcla(a[c], b[c], t)])) });
/** Cómo va el dibujo: ``de`` un caso a ``k``, a ``t`` del camino. Las cifras son siempre las de ``k``. */
export const enCamino = (da, { de, k, t }) => (t >= 1 ? da[k] : typeof da[k] === 'number' ? mezcla(da[de], da[k], t) : entreDos(da[de], da[k], t));
