// «Alimentos» en otro periodo: con los mismos cuadros de la página y otras cifras. El último mes es el de precios.json; los demás salen de periodos.json,
// que se arma con los precios diarios del MIDAGRI. Funciones puras. Reglas y alternativas: docs/tablero/alimentos-periodos.md.
import { DEP_NAMES } from '../../lib/departamentos.js';
import { MESES } from '../../lib/format.js';
import { PERIODOS } from '../periodo.js';
import { fechaCorta } from '../tiempo.js';
import { partidas, total, variacion } from './alimentos-costo.js';

export const ESQUEMA_P = 'tablero-alimentos-periodos/1';
const CORTES = ['temporada', 'semanas4', 'semana', 'hoy'];
/** Cómo se puede contar el último mes. La primera es la de siempre. */
export const comparaciones = (doc) => [['calendario', comparaMeses(doc)], ['semanas4', 'Últimos 7 días frente a los mismos 7 de cuatro semanas antes']];

const exige = (bien, que) => { if (!bien) throw new Error(`periodos.json no se puede usar: ${que}`); };
const esFecha = (f) => typeof f === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(f) && !Number.isNaN(Date.parse(f));
const deptos = (p) => Object.keys(p.departamentos).every((c) => Object.hasOwn(DEP_NAMES, c)) && Object.values(p.departamentos).every((d) => Object.values(d).every(([precio, cambio]) => precio > 0 && Number.isFinite(cambio)));

/** Lo leído, o falla diciendo qué le falta: la página sigue con el último mes y lo avisa. */
export function revisaPeriodos(x) {
  exige(x?.schema === ESQUEMA_P, `vino con otro formato (${x?.schema})`);
  exige(['datosHasta', 'mayorHasta', 'limaHasta'].every((k) => esFecha(x[k])), 'no dice hasta qué día llega');
  for (const id of CORTES) {
    const p = x.periodos?.[id];
    exige(p && ['alimentos', 'mayorista', 'ingreso', 'departamentos', 'ciudades'].every((k) => p[k] && typeof p[k] === 'object') && Array.isArray(p.criticas), `falta el periodo «${id}»`);
    exige(Object.keys(p.alimentos).length > 0 && deptos(p), `el periodo «${id}» trae una cifra que no se entiende`);
  }
  return x;
}

// --- Cómo se dice cada periodo --------------------------------------------------------------------------------------------------

/** El mes que se compara lo da el último precio: así la página nunca nombra un mes y muestra las cifras de otro. */
export function delMes(doc) {
  const k = Number(doc.fuentes.find((f) => f.id === 'precio').datosHasta.slice(5, 7)) - 1, mes = MESES[k], antes = MESES[(k + 11) % 12];
  return { id: 'mes', mes, antes, enEl: 'en el mes', ahora: `en ${mes}`, que: `que en ${antes}`, frente: `frente a ${antes}`, variacion: 'variación mensual', columna: 'Mes', contra: `frente a ${antes.slice(0, 3)}`, promedia: false };
}
function comparaMeses(doc) { const { mes, antes } = delMes(doc); return `Promedio de ${mes} frente al de ${antes}`; }
const DICE = {
  temporada: { enEl: 'desde el 1 nov', ahora: 'en la última semana', que: 'que en la primera semana de noviembre', frente: 'frente a la primera semana de noviembre', variacion: 'variación desde el 1 de noviembre', columna: 'Desde nov', contra: 'frente al 1-7 nov' },
  semanas4: { enEl: 'en cuatro semanas', ahora: 'en la última semana', que: 'que cuatro semanas antes', frente: 'frente a los mismos 7 días de cuatro semanas antes', variacion: 'variación en cuatro semanas', columna: '4 semanas', contra: 'frente a 4 sem. antes' },
  semana: { enEl: 'en la semana', ahora: 'en la última semana', que: 'que en la semana anterior', frente: 'frente a los 7 días anteriores', variacion: 'variación semanal', columna: 'Semana', contra: 'frente a la anterior', promedia: true },
  hoy: { enEl: 'desde el reporte anterior', ahora: 'en su último precio', que: 'que en el anterior', frente: 'frente al precio anterior de la misma ciudad', variacion: 'variación desde el reporte anterior', columna: 'Último precio', contra: 'frente al anterior', promedia: true },
};
export const dice = (doc) => doc.dice ?? delMes(doc);
export const esDelMes = (doc) => dice(doc).id === 'mes';
const tramo = ([a, b]) => `${fechaCorta(a)} al ${fechaCorta(b)}`;
/** «Del 22 al 28 dic, frente al 15 al 21 dic»: qué días entran, para la línea debajo del título. */
export function quePeriodo(doc) {
  const { id, tramos } = dice(doc), nombre = PERIODOS.find((p) => p.id === (id === 'semanas4' ? 'mes' : id)).nombre;
  if (id === 'mes') return `${nombre}: p${comparaMeses(doc).slice(1)}.`;
  return tramos ? `${nombre}: del ${tramo(tramos.ahora)}, frente al ${tramo(tramos.antes)}.` : `${nombre}: el último precio de cada ciudad frente al que dio antes. Las ciudades reportan lunes, miércoles y viernes; Lima al por mayor, casi a diario.`;
}

// --- El documento en otro periodo --------------------------------------------------------------------------------------------------

/** Con menos de 4 de cada 5 alimentos básicos con precio en los dos tramos, el costo no se da: es la misma regla del mes. */
const ALCANZA = 0.8;
const EMPUJAN = 3;
function conjunto(base, alimentos) {
  if (!base) return null;
  const todos = Object.entries(base.kilos), con = todos.filter(([n]) => alimentos.some((x) => x.n === n));
  if (con.length < ALCANZA * todos.length) return null;
  const kilos = Object.fromEntries(con), l = partidas({ conjunto: { kilos }, alimentos }), costo = total(l), mas = l.reduce((a, x) => a + x.hoy - x.antes, 0);
  const empuja = l.map((x) => [x.n, alimentos.find((y) => y.n === x.n).mes, x.hoy - x.antes]).filter(([, , s]) => s > 0).sort((a, b) => b[2] - a[2]).slice(0, EMPUJAN);
  return { kilos, costo, mas, cambio: variacion(l), empuja };
}
function departamento(d, p, per) {
  const suyos = p.departamentos[d.codigo] ?? {}, hasta = per.hasta[d.codigo] ?? null, alimentos = Object.entries(suyos).map(([n, [precio, mes, anual]]) => ({ n, precio, mes, anual })).sort((a, b) => b.mes - a.mes);
  const { hasta: _, ...queda } = d, suyo = conjunto(d.conjunto, alimentos);
  return { ...queda, alimentos, conjunto: suyo, falta: suyo ? null : { ultimo: hasta, tramos: true, hay: alimentos.length > 0 }, ...(alimentos.length && hasta && hasta < per.datosHasta && { hasta }) };
}
const ingreso = (base, x) => (x && x.cambio !== null ? { toneladas: x.toneladas, antes: x.antes, hasta: x.hasta, mes: x.cambio, anual: x.anual, origen: base?.origen ?? [] } : null);
function alimento(x, p) {
  const suyo = p.alimentos[x.n], { nota, ...queda } = x;
  return { ...queda, precio: suyo?.precio ?? null, mes: suyo?.cambio ?? null, anual: suyo?.anual ?? null, mueve: suyo ? { cambio: suyo.cambio, suben: suyo.suben, bajan: suyo.bajan, de: suyo.de } : null, lima: ingreso(x.lima, p.ingreso[x.n]), mayor: p.mayorista[x.n] ?? null, ...(nota === 'mercados' && { nota }) };
}

/** Básico en riesgo: lo que come la mayoría en la mitad de los departamentos o más, que sube y llega menos a Lima. Con un solo día de ingreso no se dice. */
const SUBE = 10, CAE = -5;
function riesgo(alimentos, base, id) {
  const con = base.filter((d) => d.conjunto), basico = (n) => con.filter((d) => Object.hasOwn(d.conjunto.kilos, n)).length >= con.length / 2;
  const son = id === 'hoy' ? [] : alimentos.filter((x) => basico(x.n) && x.mes >= SUBE && x.lima?.mes <= CAE);
  return { alimentos: son.map((x) => ({ alimento: x.n, mes: x.mes, ingreso: x.lima.mes })), callan: [] };
}
const DESDE = 10;
const otrosDe = (c, l) => (c.tipo !== 'carne' ? [] : l.filter((d) => d.codigo !== c.departamento).map((d) => ({ departamento: d.codigo, cambio: d.alimentos.find((x) => x.n === c.alimento)?.mes ?? 0 })).filter((x) => x.cambio >= DESDE).sort((a, b) => b.cambio - a.cambio));
const porCambio = (a, b) => (b.mes ?? -Infinity) - (a.mes ?? -Infinity);

/** El corte de periodos.json que toca: el del último mes puede contarse de dos maneras. */
export const corteDe = (periodo, comparacion) => (periodo === 'mes' ? (comparacion === 'semanas4' ? 'semanas4' : 'mes') : periodo);
/** ``doc``: el del último mes. Devuelve otro con la misma forma, y con ``dice``: cómo se nombra. Sin periodos.json, o si no lo pide, el mismo, con el precio al por mayor si llegó. */
export function enPeriodo(deLaFoto, per, corte) {
  const doc = conSemana(deLaFoto, per);
  const conMayor = (d) => (per ? { ...d, mayorHasta: per.mayorHasta, semanas: per.semanas, alimentos: d.alimentos.map((x) => ({ ...x, mayor: per.periodos.semanas4.mayorista[x.n] ?? null })) } : d);
  if (!per || corte === 'mes') return conMayor(doc);
  const p = per.periodos[corte], alimentos = doc.alimentos.map((x) => alimento(x, p)).sort(porCambio), departamentos = doc.departamentos.map((d) => departamento(d, p, per));
  const criticas = p.criticas.map((c) => ({ ...c, envios: [], otros: otrosDe(c, departamentos) }));
  return {
    ...doc, mayorHasta: per.mayorHasta, semanas: per.semanas, alimentos, departamentos, criticas, riesgo: riesgo(alimentos, doc.departamentos, corte), porCiudad: p.ciudades, ejemplo: null, ciudades: Math.max(...Object.values(p.alimentos).map((x) => x.de)),
    fuentes: doc.fuentes.map((f) => (Object.hasOwn(LLEGA, f.id) ? { ...f, datosHasta: per[LLEGA[f.id]] } : f)),
    dice: { promedia: false, ...DICE[corte], id: corte, tramos: p.ahora ? { ahora: p.ahora, antes: p.antes } : null, lima: p.lima },
  };
}
/** La semana sale de los precios diarios en los tres lugares donde se ve: con dos cuentas, el cuadro y la columna darían cifras distintas para los mismos días. */
const conSemana = (doc, per) => (per ? { ...doc, semanaHasta: per.datosHasta, alimentos: doc.alimentos.map((x) => ({ ...x, semana: laSemana(per.periodos.semana.alimentos[x.n]) })) } : doc);
const laSemana = (s) => (s ? { cambio: s.cambio, suben: s.suben, bajan: s.bajan, de: s.de, donde: 'ciudades' } : null);
const LLEGA = { precio: 'datosHasta', carnes: 'datosHasta', pescado: 'datosHasta', lima: 'limaHasta' };
