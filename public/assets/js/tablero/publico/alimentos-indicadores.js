// Los indicadores de «Alimentos» que cada persona elige o arma: los generales (generales.json), los que salen de los cuadros de la página y las
// fórmulas. Funciones puras, sin HTML. Cómo se eligen y se guardan: ../mandos-suyos.js. Fuentes: docs/tablero/alimentos-periodos.md.
import { DEP_NAMES } from '../../lib/departamentos.js';
import { fmtNumber } from '../../lib/format.js';
import { DIA, fechaConAno, fechaCorta, finDelDia } from '../tiempo.js';
import { ENVASE } from './alimentos-costo.js';
import { clave, CRITICO, diaDe, enConjunto, lista, nivelConjunto, pct, porUnidad, soles } from './alimentos-modelo.js';
import { dice, esDelMes } from './alimentos-periodos.js';

export const ESQUEMA_G = 'tablero-alimentos-generales/1';
const NBSP = '\u00a0';
const exige = (bien, que) => { if (!bien) throw new Error(`generales.json no se puede usar: ${que}`); };
const COMPLETO = ({ id, que, valor, unidad, hasta, maxDias, fuente, url, nota }) => /^[a-z][a-z0-9-]*$/.test(id) && [que, fuente, nota].every((x) => typeof x === 'string' && x) && Number.isFinite(valor) && Object.hasOwn(ESCRIBE, unidad) && !Number.isNaN(Date.parse(hasta)) && maxDias > 0 && /^https:\/\//.test(url);
export function revisaGenerales(x) {
  exige(x?.schema === ESQUEMA_G, `vino con otro formato (${x?.schema})`);
  exige(Array.isArray(x.indicadores) && x.indicadores.length, 'no trae ningún indicador');
  const malo = x.indicadores.find((i) => !COMPLETO(i));
  exige(!malo, `«${malo?.id}» vino incompleto`);
  exige(new Set(x.indicadores.map((i) => i.id)).size === x.indicadores.length, 'repite un indicador');
  exige(Object.values(x.riesgo ?? {}).every((d) => Object.keys(d).every((c) => Object.hasOwn(DEP_NAMES, c))), 'nombra un departamento que no existe');
  return x;
}

const conDecimal = (v) => fmtNumber(Math.abs(v), Math.abs(v) < 100 ? 1 : 0);
const signo = (v) => (v > 0 ? '+' : v < 0 ? '−' : '');
const ESCRIBE = {
  '%': (v, si) => `${si ? signo(v) : ''}${conDecimal(v)}${NBSP}%`,
  'S/': (v) => `S/${NBSP}${fmtNumber(Math.round(v))}`,
  ha: (v) => `${fmtNumber(v)}${NBSP}ha`,
};

// --- Los que ya están hechos --------------------------------------------------------------------------------------------------------

/** De generales.json. No cambian con el periodo: cada uno lleva su fecha y, pasado su plazo, dice que está atrasado. */
const general = (ahora) => (x) => ({
  id: `g-${x.id}`, que: x.que, grande: ESCRIBE[x.unidad](x.valor, x.signo), hay: true, fijo: true, hasta: x.hasta, viejo: ahora > finDelDia(x.hasta) + x.maxDias * DIA, estimado: Boolean(x.estimado),
  lineas: [['Qué es', x.nota], ...(x.antes ? [['Antes', `${ESCRIBE[x.unidad](x.antes[1], x.signo)} al ${fechaConAno(x.antes[0], ahora)}`]] : []), ['Periodo', `Al ${fechaConAno(x.hasta, ahora)}. No cambia con el periodo que elija.`], ['Fuente', x.fuente]],
  url: x.url, fuente: x.fuente,
});
const SIN_DATO = (id, que, motivo) => ({ id, que, grande: 's/d', hay: false, lineas: [['Sin dato', motivo]] });
const mitad = (l) => { const s = [...l].sort((a, b) => a - b), k = Math.floor(s.length / 2); return s.length % 2 ? s[k] : (s[k - 1] + s[k]) / 2; };
const deMidagri = (doc, id) => `SIEA, MIDAGRI, al ${diaDe(doc, id)}`;
const SUBE = 10;
/** Lo que llegaba en el otro tramo. El cuadro del último mes solo trae el cambio, y de ahí se despeja; con −100 % no se puede. */
const veniaALima = (l) => l.antes ?? (l.mes > -100 ? l.toneladas / (1 + l.mes / 100) : 0);

const DE_LA_PAGINA = {
  'n-criticos': (doc) => {
    const l = enConjunto(doc), van = l.filter(([, x]) => nivelConjunto(x) === 2);
    if (!l.length) return ['departamentos en nivel crítico', null, 'Ningún departamento tiene precio suficiente en este periodo'];
    return [`${van.length === 1 ? 'departamento' : 'departamentos'} en nivel crítico, de ${l.length} con dato`, fmtNumber(van.length), [['Qué es', `Donde comprar los mismos alimentos básicos cuesta ${CRITICO} % más o peor ${dice(doc).enEl}.`], ['Cuáles', van.length ? `${lista(van.map(([c]) => DEP_NAMES[c]))}.` : 'Ninguno.'], ['Fuente', `${deMidagri(doc, 'precio')}; consumo, INEI`]]];
  },
  'n-costo': (doc) => {
    const l = enConjunto(doc).map(([, x]) => x);
    if (!l.length) return ['por persona cuesta comer lo básico un mes', null, 'Ningún departamento tiene precio suficiente en este periodo'];
    return ['por persona cuesta comer lo básico un mes, en el departamento del medio', `S/${NBSP}${fmtNumber(Math.round(mitad(l.map((x) => x.costo))))}`, [['Cambio', `${pct(mitad(l.map((x) => x.cambio)), 1)} ${dice(doc).enEl}, en el departamento que queda en la mitad de ${l.length}.`], ['Qué es', 'Los mismos kilos de alimentos básicos, sin pan ni comidas fuera del hogar.'], ['Fuente', `${deMidagri(doc, 'precio')}; consumo, INEI`]]];
  },
  'n-suben': (doc) => {
    const con = doc.alimentos.filter((x) => x.mes !== null), van = con.filter((x) => x.mes >= SUBE);
    if (!con.length) return ['alimentos suben 10 % o más', null, 'Ningún alimento tiene precio en este periodo'];
    return [`${van.length === 1 ? 'alimento sube' : 'alimentos suben'} ${SUBE} % o más ${dice(doc).enEl}, de ${con.length}`, fmtNumber(van.length), [['Cuáles', van.length ? `${lista(van.map((x) => `${x.n.toLowerCase()} (${pct(x.mes)})`))}.` : 'Ninguno.'], ['Qué es', 'Precio al consumidor.'], ['Fuente', deMidagri(doc, 'precio')]]];
  },
  'n-llegan-menos': (doc) => {
    const con = doc.alimentos.filter((x) => x.lima), van = con.filter((x) => x.lima.mes <= -SUBE);
    if (!con.length) return ['alimentos llegan menos a Lima', null, 'No llegó el ingreso a Lima'];
    return [`alimentos llegan a Lima ${SUBE} % menos o peor, de ${con.length}`, fmtNumber(van.length), [['Cuáles', van.length ? `${lista(van.map((x) => `${x.n.toLowerCase()} (${pct(x.lima.mes)})`))}.` : 'Ninguno.'], ['Con qué cuidado usarlo', 'Llegar menos a Lima no prueba que falte: puede venderse en otro lugar.'], ['Fuente', deMidagri(doc, 'lima')]]];
  },
  'n-ingreso': (doc) => {
    const con = doc.alimentos.filter((x) => x.lima), hoy = con.reduce((a, x) => a + x.lima.toneladas, 0), antes = con.reduce((a, x) => a + veniaALima(x.lima), 0), tarde = con.filter((x) => x.lima.hasta);
    if (!antes) return ['de cambio en lo que llega a Lima', null, 'No llegó el ingreso a Lima'];
    return ['de cambio en lo que llega a Lima, de los alimentos de esta página', pct(100 * (hoy / antes - 1), 1), [['Qué es', `${fmtNumber(Math.round(hoy))} t de ${con.length} alimentos, ${dice(doc).id === 'hoy' ? 'frente al mismo día de la semana anterior' : esDelMes(doc) ? `frente a los mismos días de ${dice(doc).antes}` : dice(doc).frente}.`], ...(tarde.length ? [['Con otro día', `Su mercado reportó por última vez antes: ${lista(tarde.map((x) => `${x.n.toLowerCase()} (${fechaCorta(x.lima.hasta)})`))}.`]] : []), ['Fuente', deMidagri(doc, 'lima')]]];
  },
  'n-mayor': (doc) => {
    const [x] = doc.alimentos.filter((y) => y.mayor).sort((a, b) => b.mayor.cambio - a.mayor.cambio);
    if (!x) return ['mayor alza al por mayor en Lima', null, 'No llegaron los precios al por mayor'];
    return [`${x.n.toLowerCase()} al por mayor en Lima: la mayor alza ${esDelMes(doc) ? 'en cuatro semanas' : dice(doc).enEl}`, pct(x.mayor.cambio), [['Precio', `${soles(x.mayor.precio)} ${porUnidad(x.n)}.`], ['Qué es', 'Lima al por mayor se informa casi a diario: un salto aparece aquí antes que en las otras ciudades.'], ['Fuente', `SIEA, MIDAGRI, al ${fechaConAno(doc.mayorHasta, Date.parse(doc.extraido))}`]]];
  },
};
const dePagina = (doc, id) => { const [que, grande, lineas] = DE_LA_PAGINA[id](doc); return grande === null ? SIN_DATO(id, que, lineas) : { id, que, grande, hay: true, lineas }; };

/** Todos los que se pueden elegir sin armar nada. ``extra``: generales.json, o null si no llegó. */
export const listos = (doc, extra, ahora) => [...Object.keys(DE_LA_PAGINA).map((id) => dePagina(doc, id)), ...(extra?.indicadores ?? []).map(general(ahora))];
/** Los de la franja si nadie eligió otros. */
export const DE_SIEMPRE_G = ['n-criticos', 'n-suben', 'n-mayor', 'g-inflacion', 'g-canasta-minimo', 'g-siembras'];

// --- Las fórmulas --------------------------------------------------------------------------------------------------------------------

/** Qué se mide. ``de``: lo lee de un alimento en un lugar. ``alza``: es un cambio, y su condición es en %. */
export const DATOS = {
  cambio: { nombre: 'Cuánto cambió el precio en el periodo', de: (x) => x.mes, dice: (v) => pct(v, 1), que: (doc) => `cambio de precio ${dice(doc).enEl}`, signo: true, unidad: '%' },
  anual: { nombre: 'Cuánto cambió el precio en un año', de: (x) => x.anual, dice: (v) => pct(v, 1), que: () => 'cambio de precio en un año', signo: true, unidad: '%' },
  precio: { nombre: 'Precio al consumidor', de: (x) => x.precio, dice: soles, que: () => 'precio al consumidor', unidad: 'S/' },
  canasta: { nombre: 'Lo que cuesta la canasta que usted arme', que: () => 'su canasta', unidad: 'S/' },
};
export const CUENTAS = {
  mediana: { nombre: 'El del medio', excel: 'MEDIANA', con: ['cambio', 'anual', 'precio'] },
  maximo: { nombre: 'El más alto, y cuál es', excel: 'MAX', con: ['cambio', 'anual', 'precio'] },
  minimo: { nombre: 'El más bajo, y cuál es', excel: 'MIN', con: ['cambio', 'anual', 'precio'] },
  promedio: { nombre: 'Promedio', excel: 'PROMEDIO', con: ['cambio', 'anual', 'precio'] },
  contar: { nombre: 'Cuántos llegan a un valor', excel: 'CONTAR.SI', con: ['cambio', 'anual', 'precio'], condicion: true },
  parte: { nombre: 'Qué porcentaje llega a un valor', excel: 'CONTAR.SI ÷ CONTAR', con: ['cambio', 'anual', 'precio'], condicion: true },
  costo: { nombre: 'Cuánto cuesta en soles', excel: 'SUMAPRODUCTO', con: ['canasta'] },
  sube: { nombre: 'Cuánto cambió en el periodo', excel: 'SUMAPRODUCTO ÷ SUMAPRODUCTO', con: ['canasta'] },
};
/** «Todos»: se comparan los alimentos entre sí. Con uno, se comparan los departamentos. */
export const TODOS = 'todos';
const KILOS_MAX = 100, LIMITE_MAX = 10_000;
const nombreDe = (doc, id) => doc.alimentos.find((x) => clave(x.n) === id)?.n;
const deptosDe = (doc, donde) => doc.departamentos.filter((d) => d.alimentos.length && (!donde.length || donde.includes(d.codigo)));

const buenaCanasta = (f, doc) => Array.isArray(f.alimentos) && f.alimentos.length > 0 && Array.isArray(f.kilos) && f.kilos.length === f.alimentos.length && f.alimentos.every((id) => nombreDe(doc, id)) && f.kilos.every((k) => k > 0 && k <= KILOS_MAX);
const buenLimite = (f) => ['min', 'max'].includes(f.op) && Number.isFinite(f.limite) && Math.abs(f.limite) <= LIMITE_MAX;
const buenDonde = (l) => Array.isArray(l) && l.every((c) => Object.hasOwn(DEP_NAMES, c));
const buenAlimento = (f, doc) => f.alimento === TODOS || Boolean(nombreDe(doc, f.alimento));
/** Lo que cambia según el dato; null si está mal. */
function loSuyo(f, c, doc) {
  if (f.dato === 'canasta') return buenaCanasta(f, doc) ? { alimentos: f.alimentos, kilos: f.kilos } : null;
  if (!buenAlimento(f, doc)) return null;
  if (!c.condicion) return { alimento: f.alimento };
  return buenLimite(f) ? { alimento: f.alimento, op: f.op, limite: f.limite } : null;
}
const cuentaDe = ({ cuenta, dato }) => (Object.hasOwn(CUENTAS, cuenta) && CUENTAS[cuenta].con.includes(dato) ? CUENTAS[cuenta] : null);
/** La fórmula limpia, o null si no se entiende o ya no tiene sentido. */
export function revisaFormulaDe(f, doc) {
  const c = cuentaDe(f), suyo = c && buenDonde(f.donde) ? loSuyo(f, c, doc) : null;
  return suyo && { id: f.id, dato: f.dato, cuenta: f.cuenta, donde: [...f.donde].sort(), ...suyo };
}

const OP = { min: 'o más', max: 'o menos' };
const enDonde = ({ donde }) => (donde.length ? `, en ${donde.length > 3 ? `${donde.length} departamentos` : lista(donde.map((c) => DEP_NAMES[c]))}` : '');
const quienes = (doc, f) => (f.alimento === TODOS ? 'alimentos' : 'departamentos');
const elAlimento = (doc, f) => (f.alimento === TODOS ? 'los alimentos' : nombreDe(doc, f.alimento).toLowerCase());
const TITULO = {
  costo: () => 'Mi canasta, en soles', sube: (doc) => `Mi canasta: cambio ${dice(doc).enEl}`,
  contar: (doc, f, d) => `${quienes(doc, f)} con ${d.que(doc)}${f.alimento === TODOS ? '' : ` de ${elAlimento(doc, f)}`} de ${d.dice(f.limite)} ${OP[f.op]}`,
  parte: (doc, f, d) => `% de ${quienes(doc, f)} con ${d.que(doc)}${f.alimento === TODOS ? '' : ` de ${elAlimento(doc, f)}`} de ${d.dice(f.limite)} ${OP[f.op]}`,
};
/** El nombre de una fórmula. Se arma solo: uno escrito a mano podría decir otra cosa que la cuenta. */
export const tituloDeFormula = (doc, f) => `${(TITULO[f.cuenta] ?? ((_, g, d) => `${d.que(doc)} de ${elAlimento(doc, g)}, ${CUENTAS[g.cuenta].nombre.toLowerCase()}`))(doc, f, DATOS[f.dato])}${enDonde(f)}`;

/** De dónde sale: un alimento en cada departamento, o cada alimento. Con departamentos elegidos, cada alimento vale la mediana de ellos. */
function valores(doc, f) {
  const { de } = DATOS[f.dato], bueno = ([, v]) => Number.isFinite(v), deptos = deptosDe(doc, f.donde);
  if (f.alimento !== TODOS) { const n = nombreDe(doc, f.alimento); return deptos.map((d) => { const x = d.alimentos.find((y) => y.n === n); return [DEP_NAMES[d.codigo], x ? de(x) : null]; }).filter(bueno); }
  if (!f.donde.length) return doc.alimentos.map((x) => [x.n, de(x)]).filter(bueno);
  return doc.alimentos.map(({ n }) => [n, deptos.map((d) => d.alimentos.find((x) => x.n === n)).filter(Boolean).map(de).filter(Number.isFinite)]).filter(([, l]) => l.length).map(([n, l]) => [n, mitad(l)]);
}
const extremo = (l, mejor) => { const v = mejor(...l.map(([, x]) => x)); return [v, l.filter(([, x]) => x === v).map(([n]) => n)]; };
const nombra = (l) => (l.length > 3 ? `empatan ${l.length}` : lista(l));
const llega = (f, v) => (f.op === 'min' ? v >= f.limite - 1e-9 : v <= f.limite + 1e-9);
const RESUELVE = {
  mediana: (l, f, d) => [d.dice(mitad(l.map(([, v]) => v))), `la mitad de ${l.length} está en esto o menos`],
  promedio: (l, f, d) => [d.dice(l.reduce((a, [, v]) => a + v, 0) / l.length), 'cada uno pesa igual'],
  maximo: (l, f, d) => { const [v, son] = extremo(l, Math.max); return [d.dice(v), nombra(son)]; },
  minimo: (l, f, d) => { const [v, son] = extremo(l, Math.min); return [d.dice(v), nombra(son)]; },
  contar: (l, f) => { const van = l.filter(([, v]) => llega(f, v)); return [fmtNumber(van.length), van.length ? nombra(van.map(([n]) => n)) : 'ninguno']; },
  parte: (l, f) => { const van = l.filter(([, v]) => llega(f, v)); return [`${fmtNumber(100 * van.length / l.length, 1)}${NBSP}%`, `${van.length} de ${l.length}`]; },
};

/** Lo que cuesta la canasta en cada departamento con precio de todo lo que lleva. Si falta uno no se da: sin él saldría más barata. */
function canastas(doc, f) {
  const lleva = f.alimentos.map((id, k) => [nombreDe(doc, id), f.kilos[k]]);
  return deptosDe(doc, f.donde).map((d) => {
    const l = lleva.map(([n, kg]) => { const x = d.alimentos.find((y) => y.n === n); return Number.isFinite(x?.mes) && x.precio > 0 ? { hoy: kg * x.precio / (ENVASE[n]?.kilos ?? 1), mes: x.mes } : null; });
    if (l.includes(null)) return null;
    const hoy = l.reduce((a, x) => a + x.hoy, 0), antes = l.reduce((a, x) => a + x.hoy / (1 + x.mes / 100), 0);
    return [DEP_NAMES[d.codigo], { hoy, cambio: 100 * (hoy / antes - 1) }];
  }).filter(Boolean);
}
function deCanasta(doc, f) {
  const l = canastas(doc, f), que = f.cuenta === 'costo' ? 'hoy' : 'cambio', escribe = f.cuenta === 'costo' ? soles : (v) => pct(v, 1);
  if (!l.length) return null;
  const [caro, donde] = extremo(l.map(([n, x]) => [n, x[que]]), Math.max);
  return { grande: escribe(mitad(l.map(([, x]) => x[que]))), detalle: l.length === 1 ? l[0][0] : `en el departamento del medio; lo más alto, ${nombra(donde)} (${escribe(caro)})`, cuantos: l.length };
}
const deLugares = (doc, f) => { const l = valores(doc, f); if (!l.length) return null; const [grande, detalle] = RESUELVE[f.cuenta](l, f, DATOS[f.dato]); return { grande, detalle, cuantos: l.length }; };
/** El resultado con la forma de los que ya están hechos. */
export function calculaDe(doc, f) {
  const que = tituloDeFormula(doc, f), r = f.dato === 'canasta' ? deCanasta(doc, f) : deLugares(doc, f);
  if (!r) return SIN_DATO(f.id, que, 'Ningún lugar tiene precio de todo lo que pide en este periodo.');
  const lleva = f.dato === 'canasta' ? [['Qué lleva', `${lista(f.alimentos.map((id, k) => `${fmtNumber(f.kilos[k], 1)} kg de ${nombreDe(doc, id).toLowerCase()}`))}.`]] : [];
  return { id: f.id, que, grande: r.grande, hay: true, extra: r.detalle, lineas: [['Resultado', `${r.detalle}.`], ...lleva, ['Fórmula', `${CUENTAS[f.cuenta].excel} de ${r.cuantos} ${f.alimento === TODOS ? 'alimentos' : 'departamentos'} con dato`], ['Ojo', 'Lo armó usted. No es un aviso oficial.'], ['Fuente', deMidagri(doc, 'precio')]] };
}
