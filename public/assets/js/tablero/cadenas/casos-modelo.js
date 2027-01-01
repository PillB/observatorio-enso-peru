// «En la chacra», los próximos meses: lo que puede cambiar todavía, con tres calores que ya se vieron, el usual y los de dos años después de un verano extraordinario.
// Son calores que pasaron, no un pronóstico: aquí nada dice cuál de los tres es más probable.
import { AMBAS, zonasDe } from './chacra-modelo.js';
import { loQueManda } from './origen-modelo.js';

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

const promedio = (l) => suma(l, (v) => v) / l.length;
/** De dónde sale la papa de Lima en los meses de esas cosechas, si el documento lo trae: cuánto mandó cada provincia en cada una de las últimas temporadas. Las últimas 26 semanas son de otros
 *  meses. ``sinNombre``: el mercado no la nombra, y su papa entra a nombre de otra. */
function enSusMeses({ abasto }, deLasSemanas) {
  if (!abasto) return ({ lugar }) => ({ manda: deLasSemanas(lugar) });
  const suyas = new Map(abasto.lugares.map((x) => [x.lugar, x.pct]));
  return ({ lugar, nombre }) => { const pct = suyas.get(lugar); return { manda: pct ? promedio(pct) : null, temporadas: pct ?? null, sinNombre: abasto.sinNombrar.includes(nombre) }; };
}
/** El orden no cambia al pasar de un caso a otro. Primero, donde más cambiaría lo que llega a Lima: lo que se pierde en el peor de los tres, o los meses que se suman a los de siempre, por
 *  lo que manda. Con Chiclayo arriba, que manda 1 de cada 100 kg de cebolla, 4 de 4 lectores preguntaron por qué. Al final, las que mezclan valle y sierra: de su valle no se sabe. */
const masQueSiempre = ({ pasa }) => Math.max(...pasa.map((l) => l.length)) - pasa[0].length;
const cambia = (x) => (x.siembras ? -Math.min(...[0, 1, 2].map((i) => suyo(x, i).pct)) : masQueSiempre(x));
const pesa = (x) => [x.sierra ? 0 : 1, cambia(x) * (x.manda ?? 1), x.manda ?? 1];
const enOrden = (a, b) => { const [x, y] = [pesa(a), pesa(b)], k = x.findIndex((v, i) => v !== y[i]); return k < 0 ? 0 : y[k] - x[k]; };
const conCasos = (l, id) => l.find((r) => r.alimento === id && (r.casos?.cosechas?.length || r.casos?.meses?.length));
function una(regla, { id, nombre }, doc, zonas) {
  const { casos } = regla, enSiembras = Boolean(casos.cosechas), manda = enSusMeses(casos, loQueManda(doc, id)), altura = new Map(regla.lugares.map((x) => [x.lugar, x.altura]));
  const lugares = (enSiembras ? porSiembra : porMes)(casos).map((x) => ({ ...x, zona: zonas.get(x.lugar.slice(0, 2)) ?? '', ...manda(x), sierra: altura.get(x.lugar) === AMBAS, valle: altura.get(x.lugar) === 'valle' }));
  return { id, nombre, regla, enSiembras, semanas: doc.origenes.find((x) => x.nodo === `abasto-${id}`)?.semanas ?? [], nombres: casos.nombres, lugares: lugares.toSorted(enOrden), meses: enSiembras ? [] : [...new Set(casos.meses.flatMap((m) => m.valores.map((v) => v.mes)))].sort() };
}
/** Los alimentos que traen los tres. Sin ninguno da null, y la vista no se ofrece. */
export function prepara(doc, alimentos) {
  const l = alimentos.flatMap((a) => { const r = conCasos(doc.limites ?? [], a.id); return r ? [una(r, a, doc, zonasDe(doc))] : []; }).filter((f) => !f.lugares[0].sierra);
  return l.length ? { l } : null;
}

// --- Lo que se dice de todos ------------------------------------------------------------------------------------------------

/** Las provincias de las que se puede decir algo: su temperatura es la del valle. */
export const deValle = ({ lugares }) => lugares.filter((x) => !x.sierra);
/** En cuántas de ellas se pasa al menos un mes. */
export const cuantosPasan = (f, i) => deValle(f).filter((x) => x.pasa[i].length > 0).length;
/** La siembra que más pierde por hectárea en ese caso. */
export const laPeor = ({ siembras }, i) => siembras.reduce((a, b) => (b.da[i].pct < a.da[i].pct ? b : a));
/** La siembra de mayo y la de julio, con las noches del más caliente de los dos años y con las del último que ya se cosechó. Van juntas o no van: con la primera sola se lee «siembre en julio», y en 2026
 *  eso no habría servido. ``null`` si falta una de las cuatro, o si una empieza en 0: «de 2 a 5 % menos contra como cada año» ya es un consejo. */
const PAR = ['05', '07'];
export function mayoYJulio({ regla: { cosechas = [] } }, { lugar, siembras }) {
  const suya = (l, mes) => l.filter((s) => s.lugar === lugar && s.siembra.slice(5) === mes), luego = PAR.map((m) => suya(siembras, m)[0]?.da.at(-1)), ya = PAR.map((m) => suya(cosechas, m).findLast((c) => c.completa));
  const anos = new Set(ya.map((c) => c?.siembra.slice(0, 4)));
  return [...luego, ...ya].every(Boolean) && anos.size === 1 && [...luego, ...ya].every((c) => Math.round(c.menos)) ? { luego, ya, ano: [...anos][0] } : null;
}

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
