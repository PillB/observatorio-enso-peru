// Combustibles (#/publico/combustibles): cuánto cambió cada precio, dónde y con qué tono. Funciones puras, sin HTML.
// Los cortes son criterio del equipo, no avisos de una institución. Reglas y fuentes: docs/tablero/combustibles-visor.md.
import { DEP_NAMES } from '../../lib/departamentos.js';
import { fechaCorta, sumaDias } from '../tiempo.js';
import { pct, soles } from './alimentos-modelo.js';
import { PRODUCTOS } from './combustibles-documento.js';

export const NOMBRE = { regular: 'Gasolina regular', premium: 'Gasolina premium', diesel: 'Diésel', glp: 'GLP vehicular', gnv: 'Gas natural (GNV)', balon: 'Balón de gas de 10\u00a0kg' };
export const UNIDAD = { regular: 'galón', premium: 'galón', diesel: 'galón', glp: 'galón', gnv: 'metro cúbico', balon: 'balón de 10\u00a0kg' };
export const TODOS = 'todos';
/** Con menos establecimientos en una de las dos fechas, el departamento no encabeza una tarjeta: el cambio puede ser de unos pocos. */
export const MIN_TITULAR = 11;
export const DEPTOS = Object.keys(DEP_NAMES).sort((a, b) => DEP_NAMES[a].localeCompare(DEP_NAMES[b], 'es'));

// --- Fechas ---------------------------------------------------------------------------------------------------------------------

const TEMPORADA = '2026-11-01', ATRAS = { hoy: 1, semana: 7, mes: 28 };
export const corteDe = (doc) => doc.fechas.at(-1);
/** Contra qué día se compara. Desde noviembre, la primera fecha de la serie que ya es de noviembre. */
export const baseDe = (doc, periodo) => (periodo === 'temporada' ? doc.fechas.find((f) => f >= TEMPORADA) : sumaDias(corteDe(doc), -ATRAS[periodo]));
export const lapso = (doc, periodo) => `del ${fechaCorta(baseDe(doc, periodo))} al ${fechaCorta(corteDe(doc))}`;
export const DICE = { temporada: 'desde noviembre', mes: 'en cuatro semanas', semana: 'en una semana', hoy: 'en un día' };

// --- El cambio ------------------------------------------------------------------------------------------------------------------

/** La mediana de un lugar en una fecha y de cuántos establecimientos sale. La serie no dice cuántos, solo que son ``minimo`` o más. */
function precioEn(doc, q, c, dia) {
  const x = doc.fotos[dia]?.[c]?.[q];
  if (x) return { v: x[0], n: x[1] };
  const v = doc.serie[q][c]?.[doc.fechas.indexOf(dia)] ?? null;
  return v === null ? null : { v, n: null };
}
export const precioDe = (doc, q, c) => precioEn(doc, q, c, corteDe(doc));
/** {v, de, a, n}: con un decimal, para que el tono, la cuenta y la cifra escrita digan lo mismo. null si falta una de las dos fechas. */
export function cambioDe(doc, q, c, periodo) {
  const antes = precioEn(doc, q, c, baseDe(doc, periodo)), ahora = precioDe(doc, q, c);
  if (!antes || !ahora) return null;
  return { v: Math.round(1000 * (ahora.v / antes.v - 1)) / 10, de: antes.v, a: ahora.v, n: Math.min(antes.n ?? ahora.n, ahora.n) };
}
/** Vacío si las dos fechas traen el conteo. La serie de noviembre no lo trae: se dice, porque la regla de la tarjeta mira ahí solo el de hoy. */
export const conteoQueFalta = (doc, periodo) => (doc.fotos[baseDe(doc, periodo)] ? '' : `Conteo de establecimientos: solo del ${fechaCorta(corteDe(doc))}; del ${fechaCorta(baseDe(doc, periodo))} no hay.`);
export const contraElPais = (doc, q, c) => { const x = precioDe(doc, q, c); return x && Math.round(1000 * (x.v / precioDe(doc, q, 'PE').v - 1)) / 10; };

const deMayor = (a, b) => b.v - a.v;
/** Los departamentos de un combustible, del que más subió al que más bajó. */
export const cambios = (doc, q, periodo) => DEPTOS.map((c) => ({ q, c, ...cambioDe(doc, q, c, periodo) })).filter((x) => x.v !== undefined).sort(deMayor);
/** Los combustibles de un lugar, del que más subió al que más bajó. */
export const enLugar = (doc, c, periodo) => PRODUCTOS.map((q) => ({ q, c, ...cambioDe(doc, q, c, periodo) })).filter((x) => x.v !== undefined).sort(deMayor);
/** Quién encabeza la tarjeta: la mayor alza entre los que tienen establecimientos suficientes. */
export const primero = (doc, q, periodo) => cambios(doc, q, periodo).find((x) => x.n >= MIN_TITULAR) ?? null;
/** Las tarjetas, de la mayor alza a la menor. */
export const tarjetas = (doc, periodo) => PRODUCTOS.map((q) => ({ id: q, q, alto: primero(doc, q, periodo) })).sort((a, b) => (b.alto?.v ?? -Infinity) - (a.alto?.v ?? -Infinity));
export const sinDato = (doc, q) => DEPTOS.filter((c) => !precioDe(doc, q, c));

// --- El tono --------------------------------------------------------------------------------------------------------------------

/** Desde cuánto es un alza leve, moderada y severa. En un mes caben cambios mayores que en una semana. */
const CORTO = [0.5, 2, 5], LARGO = [0.5, 5, 10];
export const CORTES = { hoy: CORTO, semana: CORTO, mes: LARGO, temporada: LARGO };
export const NIVELES = ['Sin alza', 'Leve', 'Moderada', 'Severa'];
/** Cuánto más caro que el país. */
export const CORTES_PRECIO = [0.5, 5, 15];
/** Los cuatro tonos salen de los seis del tablero: así se distinguen, y el más oscuro es siempre el peor. */
export const TONO = [0, 1, 3, 5];
export const nivel = (v, cortes) => cortes.filter((x) => v >= x).length;

/** Qué va en un lugar del mapa: {valor, dice, v, nivel}, o null sin dato. */
const PINTA = {
  cambio(doc, q, c, periodo) {
    const x = cambioDe(doc, q, c, periodo);
    return x && { v: x.v, valor: pct(x.v, 1).replace('\u00a0%', ''), dice: `${pct(x.v, 1)}, de ${soles(x.de)} a ${soles(x.a)}, ${x.n} establecimientos`, cortes: CORTES[periodo] };
  },
  precio(doc, q, c) {
    const x = precioDe(doc, q, c), v = contraElPais(doc, q, c);
    return x && { v, valor: soles(x.v).replace(/^S\/\s/, ''), dice: `${soles(x.v)}, ${pct(v, 1)} frente al país, ${x.n} establecimientos`, cortes: CORTES_PRECIO };
  },
  todos(doc, q, c, periodo) {
    const l = enLugar(doc, c, periodo);
    return l.length ? { v: l[0].v, valor: pct(l[0].v, 1).replace('\u00a0%', ''), dice: l.map((x) => `${NOMBRE[x.q]} ${pct(x.v, 1)}`).join('; '), cortes: CORTES[periodo] } : null;
  },
};
const pinta = (doc, { q, medida, periodo }, c) => PINTA[q === TODOS ? 'todos' : medida](doc, q, c, periodo);
const enCapa = (x, lider) => ({ valor: x.valor, dice: x.dice, tramo: TONO[nivel(x.v, x.cortes)], temas: [1], lider });
const capa = (titulo, corte, deptos, finos) => ({ id: 'combustibles', titulo, corte, niveles: 'temas', maximo: 100, deptos: new Map(deptos), finos: new Map(finos) });
/** El país, con la forma que dibuja ../mapa.js. ``pide``: {q, medida, periodo}; ``marcado``: el departamento con borde grueso. */
export function capaPais(doc, pide, marcado) {
  const son = DEPTOS.map((c) => [c, pinta(doc, pide, c)]).filter(([, x]) => x);
  return capa('Precio de los combustibles', 'departamento', son.map(([c, x]) => [c, enCapa(x, c === marcado)]), []);
}
/** Las provincias de un departamento con dato en las dos fechas. Aquí va el cambio y no el precio, que ya está en #/publico/combustible. */
export function provincias(doc, q, depto, periodo) {
  return Object.keys(doc.fotos[corteDe(doc)]).filter((c) => c.length === 4 && c.startsWith(depto)).map((c) => ({ c, ...cambioDe(doc, q, c, periodo) })).filter((x) => x.v !== undefined).sort(deMayor);
}

/** La capa del país con el cambio de cada provincia, para el mapa que se acerca. El precio y «la mayor alza» solo van por departamento. */
export const conProvincias = (doc, c, { q, medida, periodo }) => (medida !== 'cambio' || q === TODOS || periodo === 'temporada' ? c : { ...c, corte: 'provincia', finos: new Map(DEPTOS.flatMap((d) => provincias(doc, q, d, periodo)).map((x) => [x.c, enCapa({ ...x, valor: '', dice: pct(x.v, 1), cortes: CORTES[periodo] }, false)])) });

// --- La serie -------------------------------------------------------------------------------------------------------------------

export const TRAMOS = { mes: 'Diciembre, día por día', anio: '2026, por semana' };
/** [[día, precio]…] de un lugar; un hueco es null. */
export function serieDe(doc, q, c, tramo) {
  const desde = tramo === 'mes' ? `${corteDe(doc).slice(0, 7)}-01` : '';
  return doc.fechas.map((f, k) => [f, doc.serie[q][c]?.[k] ?? null]).filter(([f]) => f >= desde);
}

// --- La dirección ---------------------------------------------------------------------------------------------------------------

/** «04/glp/precio» → {depto, q, medida}. Lo que no existe se ignora. */
export function pedido(resto) {
  const [depto, q, medida] = resto.split('/');
  return { depto: Object.hasOwn(DEP_NAMES, depto) ? depto : '', q: PRODUCTOS.includes(q) ? q : TODOS, medida: medida === 'precio' ? 'precio' : 'cambio' };
}
export const direccion = ({ depto, q, medida }) => [depto, q, medida === 'precio' && q !== TODOS ? medida : ''].filter(Boolean).join('/');
