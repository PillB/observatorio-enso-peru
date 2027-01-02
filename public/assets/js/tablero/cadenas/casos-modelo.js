// «En la chacra», los próximos meses: lo que puede cambiar todavía, con tres calores que ya se vieron, el usual y los de dos años después de un verano extraordinario.
// Son calores que pasaron, no un pronóstico: aquí nada dice cuál de los tres es más probable.
import { AMBAS, zonasDe } from './chacra-modelo.js';
import { loQueManda } from './origen-modelo.js';

/** El primero de los tres es siempre el usual; los otros son años. */
export const esUsual = (nombre) => nombre === 'usual';

// --- Un lugar ---------------------------------------------------------------------------------------------------------------

const suma = (l, de) => l.reduce((s, x) => s + de(x), 0);
/** ``pasa``: en cuáles de sus meses lo pasa, caso por caso. Un lugar que ese mes no tiene el cultivo en esa etapa no trae ese mes. */
const porMes = ({ meses }) => meses.map(({ lugar, nombre, valores, pasa }) => ({ lugar, nombre, valores: new Map(valores.map((v) => [v.mes, v.da])), pasa }));

// --- El alimento ------------------------------------------------------------------------------------------------------------

/** El orden no cambia al pasar de un caso a otro. Primero, donde más cambia: los meses que se suman a los de siempre, por lo que manda a Lima. Con Chiclayo arriba, que manda 1
 *  de cada 100 kg de cebolla, 4 de 4 lectores preguntaron por qué. Al final, las que mezclan valle y sierra: de su valle no se sabe. */
const masQueSiempre = ({ pasa }) => Math.max(...pasa.map((l) => l.length)) - pasa[0].length;
const pesa = (x) => [x.sierra ? 0 : 1, masQueSiempre(x) * (x.manda ?? 1), x.manda ?? 1];
const enOrden = (a, b) => { const [x, y] = [pesa(a), pesa(b)], k = x.findIndex((v, i) => v !== y[i]); return k < 0 ? 0 : y[k] - x[k]; };
const conCasos = (l, id) => l.find((r) => r.alimento === id && r.casos?.meses?.length);
function una(regla, { id, nombre }, doc, zonas) {
  const { casos } = regla, manda = loQueManda(doc, id), altura = new Map(regla.lugares.map((x) => [x.lugar, x.altura]));
  const lugares = porMes(casos).map((x) => ({ ...x, zona: zonas.get(x.lugar.slice(0, 2)) ?? '', manda: manda(x.lugar), sierra: altura.get(x.lugar) === AMBAS, valle: altura.get(x.lugar) === 'valle' }));
  return { id, nombre, regla, semanas: doc.origenes.find((x) => x.nodo === `abasto-${id}`)?.semanas ?? [], nombres: casos.nombres, lugares: lugares.toSorted(enOrden), meses: [...new Set(casos.meses.flatMap((m) => m.valores.map((v) => v.mes)))].sort() };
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
/** Cuánto calor fue ese, en ese lugar, sobre el de siempre: el promedio de los primeros cuatro meses que vienen. */
const PRIMEROS = 4;
export const sobreLoUsual = (x, i) => {
  const l = [...x.valores].slice(0, PRIMEROS), v = suma(l, ([, da]) => da[i] - da[0]) / l.length;
  return { v, meses: l.map(([m]) => m) };
};

// --- De un caso a otro --------------------------------------------------------------------------------------------------------

const mezcla = (a, b, t) => a + (b - a) * t;
/** Cómo va el dibujo: ``de`` un caso a ``k``, a ``t`` del camino. Las cifras son siempre las de ``k``. */
export const enCamino = (da, { de, k, t }) => (t >= 1 ? da[k] : mezcla(da[de], da[k], t));
