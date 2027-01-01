// «En la chacra»: cuánto calor le conviene a cada cultivo y cuánto hace donde se siembra. El límite viene de un estudio y la temperatura es de las últimas cuatro semanas.
// La papa de la costa se mira por el mes en que se cosecha: el calor que cuenta es el de las noches en que formó sus tubérculos, meses antes.
// Solo prepara: no dice que por el calor llegue menos a Lima. Eso no se sabe.
import { loQueManda } from './origen-modelo.js';

/** La temperatura estimada de una semana yerra 0,9 °C: más cerca que eso del límite, no se dice que lo pasa. Es el mismo margen de ``estado`` en el documento. */
export const MARGEN = 0.9;
/** En décimas: las cifras vienen con una, y 25,9 − 25 en el programa da un pelo menos de 0,9. */
export const sePasa = (valor, limite) => Math.round(10 * (valor - limite)) >= 10 * MARGEN;
/** Un lugar cuenta si en esa etapa tiene al menos esta parte de su siembra del año, en %. */
const PARTE = 2;

// --- De qué regla se habla --------------------------------------------------------------------------------------------------

const cuentan = (r) => r.lugares.some((x) => x.cuenta), enEtapa = (r) => r.lugares.some((x) => x.enEtapa > 0);
/** La que se ve en una cosecha; si no, una que se esté pasando; si no, la de la etapa en que está el cultivo. */
const elige = (l) => l.find((r) => r.cosechas.length) ?? l.find(cuentan) ?? l.find(enEtapa) ?? l[0];

/** Un lugar en un momento. ``vivo``: hay cultivo en la etapa que el calor daña. */
const deAhora = (x) => ({ ...x, vivo: x.enEtapa >= PARTE, pasa: x.estado === 'pasa' });
const deCosecha = (c) => ({ ...c, vivo: c.parte >= PARTE, pasa: c.sobre >= MARGEN });
function porCosecha({ cosechas }) {
  const meses = [...new Set(cosechas.map((c) => c.cosecha))].sort();
  return meses.map((mes) => { const sitios = cosechas.filter((c) => c.cosecha === mes).map(deCosecha); return { mes, siembra: sitios[0].siembra, completa: sitios.every((c) => c.completa), sitios }; });
}

// --- El orden y la escala, que no cambian al pasar los meses ----------------------------------------------------------------

const mayor = (momentos, lugar) => Math.max(...momentos.flatMap((m) => m.sitios.filter((x) => x.lugar === lugar).map((x) => (x.vivo ? x.sobre : x.sobre - 1000)))); // sin cultivo en ningún mes, al final
function enOrden(momentos) {
  const lugares = [...new Set(momentos.flatMap((m) => m.sitios.map((x) => x.lugar)))], de = new Map(lugares.map((l) => [l, mayor(momentos, l)]));
  return lugares.sort((a, b) => de.get(b) - de.get(a));
}
/** De dónde a dónde va el termómetro: caben lo de ahora, lo usual y el límite de todos los lugares y todos los meses, con aire a los lados. */
function termometro(momentos, limite) {
  const v = [limite, ...momentos.flatMap((m) => m.sitios.flatMap((x) => [x.valor, x.usual]))];
  return [Math.floor(Math.min(...v)) - 1, Math.ceil(Math.max(...v)) + 1];
}

/** Lo que llega se cuenta de a cuatro semanas, como en «De dónde llega». */
const CUATRO = 4;
/** La temperatura de estas provincias junta el valle con las chacras altas: más fría que la del valle solo. */
export const AMBAS = 'costa y sierra';
/** Una cosecha sin las fechas de sus noches no se muestra: 0 de 12 lectores supieron de cuándo eran, y la mayoría creyó que eran las de ahora. */
const conFecha = (r) => r.cosechas.every((c) => c.desde && c.hasta);
function suyo(limites, zonas, { id, nombre }, manda) {
  const reglas = limites.filter((r) => r.alimento === id), con = reglas.filter((r) => r.lugares.length && conFecha(r));
  if (!con.length) return null;
  const regla = elige(con), momentos = regla.cosechas.length ? porCosecha(regla) : [{ mes: null, completa: true, sitios: regla.lugares.map(deAhora) }], orden = enOrden(momentos);
  const juntas = new Set(regla.lugares.filter((x) => x.altura === AMBAS).map((x) => x.lugar));
  const ordena = (sitios) => orden.map((l) => sitios.find((x) => x.lugar === l)).filter(Boolean).map((x) => ({ ...x, zona: zonas.get(x.lugar.slice(0, 2)) ?? '', sierra: juntas.has(x.lugar), manda: manda(x.lugar) }));
  return { id, nombre, regla, otras: reglas.filter((r) => r !== regla), termometro: termometro(momentos, regla.limite), momentos: momentos.map((m) => ({ ...m, sitios: ordena(m.sitios) })) };
}
/** El nombre de la región de cada lugar, por sus dos primeros números. */
export const zonasDe = (doc) => new Map(doc.origenes.flatMap((o) => o.departamentos.map((d) => [d.lugar, d.nombre])));
/** Los alimentos de la ruta con un límite que se pueda mirar cada semana. Sin ninguno da null, y la pantalla no ofrece esta vista. */
export function prepara(doc, alimentos) {
  const zonas = zonasDe(doc), l = alimentos.map((a) => suyo(doc.limites ?? [], zonas, a, loQueManda(doc, a.id, CUATRO))).filter(Boolean);
  return l.length ? { l } : null;
}

// --- Un momento --------------------------------------------------------------------------------------------------------------

/** El mes que se abre: el de hoy; si no hay cosecha, la que sigue; si no, la última. */
export function deHoy({ momentos }, hoy) {
  const k = momentos.findIndex((m) => m.mes === null || m.mes >= hoy.slice(0, 7));
  return k < 0 ? momentos.length - 1 : k;
}
/** Los que pasan lo que le conviene a su cultivo. ``noticia``: los que en un año normal no; si en todos pasa cada año, todos. Primero va el que más manda a Lima: el más caliente era Chiclayo, que
 *  manda 1 de cada 200 tomates, y 4 de 4 lectores preguntaron por qué ese. El que junta valle y sierra va
 *  al final. De una cosecha de otro mes no se sabe cuánto manda cada uno, y va primero el que más lo pasa. */
const pesa = (x) => (x.sierra ? -1 : x.manda ?? 0);
export function pasados({ mes, sitios }) {
  const l = sitios.filter((x) => x.vivo && x.pasa), nuevos = l.filter((x) => !x.usualPasa);
  return { l, noticia: (nuevos.length ? nuevos : l).toSorted((a, b) => (mes ? 0 : pesa(b) - pesa(a)) || b.sobre - a.sobre) };
}
/** El que se mira al abrir: el primero de la noticia o, si ninguno, el que está más cerca. */
export function primero(m) {
  const { noticia } = pasados(m), vivos = m.sitios.filter((x) => x.vivo);
  return noticia[0] ?? (vivos.length ? vivos : m.sitios).toSorted((a, b) => b.sobre - a.sobre)[0];
}
const mezcla = (x, y, t) => (x === undefined || y === undefined ? x : x + (y - x) * t);
/** El dibujo entre un mes y el que sigue. Las cifras, en cambio, son siempre las de uno. */
export function entre({ momentos }, k) {
  const i = Math.floor(k), a = momentos[i], b = momentos[i + 1];
  if (k === i || !b) return a.sitios;
  return a.sitios.map((x) => { const y = b.sitios.find((z) => z.lugar === x.lugar) ?? x; return { ...x, ...Object.fromEntries(['valor', 'usual', 'sobre', 'menos', 'mas'].map((c) => [c, mezcla(x[c], y[c], k - i)])) }; });
}
