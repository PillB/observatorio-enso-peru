// El semáforo de un indicador, con los cortes que acordó el equipo (cortes-gravedad.js). Funciones puras. No es un nivel oficial: no cambia el
// de su tema, no entra en la franja de avisos y siempre dice de quién es el corte.
import { fmtNumber } from '../lib/format.js';
import { sonPocos } from './cifras.js';
import { CORTES } from './cortes-gravedad.js';
import { cifraDe, comoSeVe, gente, indicadorDe, porcientoConSigno, puedeSubir, serieEn, valorDe } from './formulas.js';
import { medidaDe } from './medidas.js';
import { tramoEn } from './periodo.js';
import { cerrada, conCuantos, contraElAno, crecimiento, desdeInicio, hastaDe, reciente } from './serie.js';
import { fechaCorta } from './tiempo.js';

// Dicho entero: «en 4 semanas» también se lee como «frente a hace 4 semanas», que es lo que compara la lista de precios.
const PERIODO = { 1: 'en la última semana contra la anterior', 2: 'en las últimas 2 semanas contra las 2 anteriores', 4: 'en las últimas 4 semanas contra las 4 anteriores' };
const DOS_SEMANAS = 'en 2 semanas';
const CIEN_MIL = 1e5, SIN = { v: null };

/** Con pocos casos antes, un porcentaje exagera: de 2 a 8 es +300 %. Si ahora también son pocos, no se dice que creció (``pocos``: la condición no se cumple).
 * Si ahora pasan del mínimo, se compara contra el mínimo, que es lo menos que pudo crecer (``seguro``), y se dicen las dos cifras (``salto``). Sin esto, pasar
 * de 90 a 1800 quedaba en verde. */
function conPiso(t, minimo, anual) {
  if (t.antes === undefined || t.antes >= minimo) return { v: t.valor ?? null, pocos: false };
  if (t.ahora <= minimo) return { v: t.valor ?? null, pocos: true };
  if (anual && t.antes === 0) return SIN; // muchos hoy y ninguno hace un año: lo más probable es que falte la historia
  return { v: t.valor ?? null, seguro: 100 * (t.ahora - minimo) / minimo, salto: `pasó de ${fmtNumber(t.antes, 0)} a ${fmtNumber(t.ahora, 0)}` };
}
const deCambio = (mide, n, dice, sirve) => ({
  completas: true, cambio: true, periodo: dice,
  lee: ({ serie, minimo }) => { const t = mide(serie, n); return { ...conPiso(t, minimo, mide === contraElAno), nota: conCuantos(t) }; },
  dice: (v) => `${v < 0 ? 'bajó' : 'subió'} ${fmtNumber(Math.abs(v), 1)} % ${dice}`, corte: (v) => `${porcientoConSigno(v)} ${dice}`, sirve,
});
/** Lo mismo, con el tramo del periodo que se mira (periodo.js): contra el de antes o contra las mismas semanas del año pasado. */
const deTramo = (cual, dice) => ({
  ve: entero, cambio: true, periodo: dice,
  lee: ({ tramo, minimo }) => ({ ...conPiso(tramo[cual], minimo, cual === 'fechas'), nota: conCuantos(tramo[cual]) }),
  dice: (v) => `${v < 0 ? 'bajó' : 'subió'} ${fmtNumber(Math.abs(v), 1)} % ${dice}`, corte: (v) => `${porcientoConSigno(v)} ${dice}`, sirve: () => true,
});
/** Los cortes por periodo se comparan sin redondear: 0,0986 muertes no llegan a 0,1. Bajo uno se escriben cuatro decimales, para que se vea. */
const entero = (v) => v;
const porSemana = (v) => `${fmtNumber(v, v < 1 ? 4 : 1)} por 100 000 hab. por semana`;
const deCrece = (n) => deCambio(crecimiento, n, PERIODO[n], (m) => Boolean(m.serie));
/** « frente a las cuatro semanas anteriores», si la medida ya es un cambio: «+38 %» solo no dice contra qué. */
const contraQue = (m) => / frente a .+$/.exec(m.que)?.[0] || '';
const enSuUnidad = (v, m) => `${cifraDe(m, v)}${m.unidad ? ` ${m.unidad}` : ''}${contraQue(m)}`;
/** Qué puede mirar una condición. ``lee``: {v, pocos, piso}, con ``v`` nulo si no se sabe, y ``piso`` si es un mínimo que todavía puede subir;
 * ``sirve``: con qué medidas tiene sentido; ``completas``: si solo cuenta semanas completas. */
const MIRA = {
  valor: { lee: ({ i, m }) => ({ v: valorDe(m, i), piso: Boolean(m.alMenos) || puedeSubir(i) }), dice: enSuUnidad, corte: enSuUnidad, sirve: (m) => m.tipo !== 'nivel' },
  tasa: {
    completas: true,
    lee({ i, m, serie, filas }) { const t = reciente(serie, 2), g = gente(m, i, filas); return t.falta || !g ? SIN : { v: CIEN_MIL * t.valor / g }; },
    dice: (v) => `${fmtNumber(v, 1)} por 100 000 hab. ${DOS_SEMANAS}`, corte: (v) => `${fmtNumber(v, 1)} por 100 000 hab. ${DOS_SEMANAS}`, sirve: (m) => m.serie === true && Boolean(m.habitantes),
  },
  'crece-1': deCrece(1), 'crece-2': deCrece(2), 'crece-4': deCrece(4),
  anual: deCambio(contraElAno, 2, 'contra las mismas 2 semanas del año pasado', (m) => Boolean(m.anual)),
  ritmo: { ve: entero, lee({ i, m, tramo, filas }) { const g = gente(m, i, filas); return g ? { v: CIEN_MIL * tramo.completas / tramo.semanas / g } : SIN; }, dice: porSemana, corte: porSemana, sirve: (m) => Boolean(m.habitantes) },
  promedio: { ve: entero, lee: ({ tramo }) => ({ v: tramo.completas }), dice: (v, m) => `${cifraDe(m, v)} en promedio${contraQue(m)}`, corte: (v, m) => `${cifraDe(m, v)} en promedio${contraQue(m)}`, sirve: () => true },
  previo: deTramo('previo', 'contra el periodo anterior'), fechas: deTramo('fechas', 'contra las mismas semanas del año pasado'),
  acumulado: { lee: ({ i, serie }) => ({ v: desdeInicio(serie).valor ?? null, piso: puedeSubir(i) }), dice: (v) => `${fmtNumber(v)} desde el 1 de noviembre`, corte: (v) => `${fmtNumber(v)} desde el 1 de noviembre`, sirve: (m) => m.serie === true },
};

// Que un corte falte por acordar va en docs/tablero/umbrales/semaforo.md y no en la pantalla: a quien lee le basta con que no es oficial.
const DE_QUIEN = { propuesta: 'un criterio del equipo', provisional: 'un corte provisional del equipo', acordado: 'un criterio del equipo' };

/** Un corte en casos o en camas es del país: 1000 camas libres son pocas para el Perú y muchas para Tacna. En un departamento solo vale lo que no
 * depende de su tamaño: un porcentaje, una tasa o un cambio. */
const sinTamano = (corte, m) => ['porcentaje', 'tasa', 'nivel'].includes(m.tipo) || [...corte.rojo, ...corte.ambar].flat().every((c) => !['valor', 'acumulado', 'promedio'].includes(c.mira));
const esCondicion = (m) => (c) => Object.hasOwn(MIRA, c.mira) && MIRA[c.mira].sirve(m) && ['desde', 'hasta'].filter((k) => c[k] !== undefined).map((k) => Number.isFinite(c[k])).join() === 'true';
const esRegla = (m) => (r) => Array.isArray(r) && r.length > 0 && r.every((c) => c !== null && typeof c === 'object' && esCondicion(m)(c));
const sonReglas = (m) => (l) => Array.isArray(l) && l.every(esRegla(m));
/** Un corte que mira cuánto creció tiene que decir desde cuántos casos: sin eso, pasar de 2 a 6 sería un rojo. */
const conMinimo = ({ minimo, rojo, ambar }) => (Number.isFinite(minimo) ? minimo >= 0 : minimo === undefined && ![...rojo, ...ambar].flat().some((c) => MIRA[c.mira].cambio));
/** ¿Se entiende este corte? Uno mal escrito no pinta nada, y una prueba lo reclama antes de publicar. */
export function esCorte(c) {
  const m = medidaDe(c.medida);
  return Boolean(m && Object.hasOwn(DE_QUIEN, c.estado) && c.porque) && [c.rojo, c.ambar, c.mejora || []].every(sonReglas(m)) && c.rojo.length + c.ambar.length > 0 && conMinimo(c);
}

/** true, false o null si no se sabe. De un mínimo se sabe que ya pasó un corte, y nunca que no llegará. */
function seCumple(c, de) {
  const { v: suyo, seguro, pocos, piso } = MIRA[c.mira].lee(de), v = seguro ?? suyo, alza = c.hasta === undefined;
  if (pocos) return false;
  if (v === null) return null;
  const { ve = comoSeVe } = MIRA[c.mira], si = alza ? ve(v) >= c.desde : ve(v) <= c.hasta;
  return piso && si !== alza ? null : si;
}
/** Todas las condiciones: con una que no se cumple basta para saber que no; con una sin dato, y las demás cumplidas, no se sabe. */
function reglaCumple(regla, de) {
  const son = regla.map((c) => seCumple(c, de));
  return son.includes(false) ? false : son.includes(null) ? null : true;
}
/** La primera regla que se cumple; ``false`` si ninguna, o ``null`` si alguna no se sabe. */
function cualSeCumple(reglas, de) {
  const son = reglas.map((r) => reglaCumple(r, de)), k = son.indexOf(true);
  return k >= 0 ? reglas[k] : son.includes(null) ? null : false;
}

const lado = (c) => (c.hasta === undefined ? 'desde' : 'hasta');
export const cortesDe = (regla, m) => regla.map((c) => `${lado(c)} ${MIRA[c.mira].corte(c[lado(c)], m)}`).join(' y ');
/** Todo lo que miran sus cortes y se sabe, cumpla o no: el color solo no dice si crece o si ya es mucho. */
function loQueSeVe(corte, de) {
  const miras = [...new Set([...corte.rojo, ...corte.ambar, ...(corte.mejora || [])].flat().map((c) => c.mira))].map((id) => [MIRA[id], MIRA[id].lee(de)]);
  const ve = miras.filter(([, { v, salto, pocos }]) => (v !== null || salto) && !pocos), hasta = de.tramo ? `; del ${fechaCorta(de.tramo.desde)} al ${fechaCorta(de.tramo.completo)}${de.tramo.nota ? `, ${de.tramo.nota}` : ''}` : ve.some(([mira]) => mira.completas) ? `; semanas completas, hasta el ${fechaCorta(hastaDe(cerrada(de.serie)))}` : '';
  return ve.map(([mira, { v, piso, salto, nota = '' }]) => `${piso ? 'al menos ' : ''}${salto ? `${salto} ${mira.periodo}` : mira.dice(v, de.m)}${nota}`).join('; ') + hasta;
}
/** [color, la regla que se cumplió, ¿podría ser rojo?], o ``null`` si falta algo y no se sabe ni que sea ámbar. Un ámbar que ya se cumple se dice aunque no se
 * sepa si llega a rojo: callarlo escondería una alerta segura. */
function colorDe(corte, de) {
  const [rojo, ambar] = [corte.rojo, corte.ambar].map((reglas) => cualSeCumple(reglas, de));
  if (rojo) return ['rojo', rojo, false];
  if (ambar) return ['ambar', ambar, rojo === null];
  return rojo === null || ambar === null ? null : ['verde', null, false];
}

/** La regla de «ya es buena noticia» que se cumple, o ``null``. */
/** Con rojo se calla, y también si el ámbar salió de un alza: «sube» y «mejora» juntos no dicen nada. */
function mejoraDe(color, porque, corte, de) {
  if (color === 'rojo' || porque?.some((c) => MIRA[c.mira].cambio)) return null;
  const regla = cualSeCumple(corte.mejora || [], de);
  return regla ? cortesDe(regla, de.m) : null;
}
const QUIETO = 5; // en %: menos que eso, en dos semanas, es lo mismo
/** Hacia dónde va, si sus cortes miran cuánto crece: «peor», «mejor», «igual» o ``null``. Contra el año pasado no sirve: no dice si hoy sube. */
function rumboDe(corte, de) {
  const c = [...corte.rojo, ...corte.ambar].flat().find((x) => x.mira.startsWith('crece-') || x.mira === 'previo');
  const { v: suyo, seguro, pocos } = c ? MIRA[c.mira].lee(de) : SIN, v = seguro ?? suyo;
  if (v === null || pocos) return null;
  return Math.abs(v) < QUIETO ? 'igual' : v > 0 === (c.hasta === undefined) ? 'peor' : 'mejor';
}
/** El color y con qué se explica. ``mejora`` y ``rumbo`` no lo cambian. */
function explica([color, regla, parcial], corte, de) {
  return { color, parcial, dice: loQueSeVe(corte, de), corte: regla ? cortesDe(regla, de.m) : 'no llega a ninguno de alerta', mejora: mejoraDe(color, regla, corte, de), rumbo: rumboDe(corte, de), quien: DE_QUIEN[corte.estado], ...(corte.estado === 'provisional' && { provisional: true }), porque: corte.porque, ojo: corte.ojo || null };
}

function conCorte(corte, de) {
  const es = colorDe(corte, de);
  return es && explica(es, corte, de);
}

const corteDe = (id, cortes) => cortes.find((c) => c.medida === id && esCorte(c));
export const hayCorte = (id, cortes) => Boolean(corteDe(id, cortes));
/** Con menos casos antes que estos no se dice que creció. */
export const minimoDe = (id, cortes) => corteDe(id, cortes)?.minimo || 0;
const conNumero = (i) => Boolean(i) && (i.estado === 'vigente' || sonPocos(i));
/** ¿Los cortes de esta medida sirven para un departamento? */
export function esPorDepartamento(id, cortes = CORTES) {
  const corte = corteDe(id, cortes), m = medidaDe(id);
  return Boolean(corte && m.lugar?.id === 'departamento' && sinTamano(corte, m));
}

/** {color, dice, corte, mejora, quien} de un indicador en un departamento, o en el país si ``codigo`` es nulo; o ``null`` si no hay corte, el dato no es de hoy o falta algo que podría
 * cambiarle el color; tampoco en un departamento si sus cortes dependen del tamaño. Verde es «no llega a ningún corte», y no «sin peligro». Con menos de 5 personas
 * esta semana todavía cuentan las semanas completas. */
export function gravedadDe(id, codigo, filas, cortes = CORTES) {
  const corte = corteDe(id, cortes), m = medidaDe(id);
  if (!corte || (codigo && !sinTamano(corte, m))) return null;
  const i = indicadorDe(m, codigo || m.sitio || 'PE', filas);
  return corte.periodo ? enUnPeriodo(corte, { i, m, filas, minimo: corte.minimo }, codigo) : soloDeHoy(corte, { i, m, filas });
}
const enUnPeriodo = (corte, de, codigo) => delPeriodo(corte, de) || (corte.hoy && deHoy(gravedadDe(corte.medida, codigo, de.filas, [corte.hoy])));
function soloDeHoy(corte, de) {
  const es = conNumero(de.i) ? conCorte(corte, { ...de, serie: serieEn(de.m, de.i, de.filas), minimo: corte.minimo || 0 }) : null;
  return corte.deHoy ? deHoy(es) : es;
}
/** En un periodo, la medida que no tiene corte o historia conserva el color de hoy, y lo dice. */
const deHoy = (es) => es && { ...es, dice: `hoy, ${es.dice}`, deHoy: true };
function delPeriodo(corte, de) {
  const tramo = conNumero(de.i) ? tramoEn(de.m, de.i, de.filas, corte.periodo) : { falta: true };
  return tramo.falta ? null : conCorte(corte, { ...de, tramo });
}
