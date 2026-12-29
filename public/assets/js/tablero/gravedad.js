// El semáforo de un indicador, con los cortes que acordó el equipo (cortes-gravedad.js). Funciones puras. No es un nivel oficial: no cambia el
// de su tema, no entra en la franja de avisos y siempre dice de quién es el corte.
import { fmtNumber } from '../lib/format.js';
import { sonPocos } from './capas.js';
import { CORTES } from './cortes-gravedad.js';
import { cifraDe, gente, indicadorDe, porcientoConSigno, puedeSubir, serieEn, valorDe } from './formulas.js';
import { medidaDe } from './medidas.js';
import { cerrada, conCuantos, contraElAno, crecimiento, desdeInicio, hastaDe, reciente } from './serie.js';
import { fechaCorta } from './tiempo.js';

const PERIODO = { 1: 'en 1 semana', 2: 'en 2 semanas', 4: 'en 4 semanas' };
/** Se compara la cifra que se ve, con un decimal: «85 %» en verde, con el corte en 85, parecería un error. */
const comoSeVe = (v) => Math.sign(v) * Math.round(Math.abs(v) * 10 + 1e-9) / 10;
const CIEN_MIL = 1e5, SIN = { v: null };

/** Con pocos casos antes no se dice que creció: ``pocos`` hace que la condición no se cumpla, sea cual sea su lado. */
const deCambio = (mide, n, dice, sirve) => ({
  completas: true, cambio: true,
  lee: ({ serie, minimo }) => { const t = mide(serie, n); return { v: t.valor ?? null, pocos: t.antes < minimo, nota: conCuantos(t) }; },
  dice: (v) => `${v < 0 ? 'bajó' : 'subió'} ${fmtNumber(Math.abs(v), 1)} % ${dice}`, corte: (v) => `${porcientoConSigno(v)} ${dice}`, sirve,
});
const deCrece = (n) => deCambio(crecimiento, n, PERIODO[n], (m) => Boolean(m.serie));
/** Qué puede mirar una condición. ``lee``: {v, pocos, piso}, con ``v`` nulo si no se sabe, y ``piso`` si es un mínimo que todavía puede subir;
 * ``sirve``: con qué medidas tiene sentido; ``completas``: si solo cuenta semanas completas. */
const MIRA = {
  valor: { lee: ({ i, m }) => ({ v: valorDe(m, i), piso: Boolean(m.alMenos) || puedeSubir(i) }), dice: (v, m) => `${cifraDe(m, v)}`, corte: (v, m) => cifraDe(m, v), sirve: (m) => m.tipo !== 'nivel' },
  tasa: {
    completas: true,
    lee({ i, m, serie, filas }) { const t = reciente(serie, 2), g = gente(m, i, filas); return t.falta || !g ? SIN : { v: CIEN_MIL * t.valor / g }; },
    dice: (v) => `${fmtNumber(v, 1)} por 100 000 hab. ${PERIODO[2]}`, corte: (v) => `${fmtNumber(v, 1)} por 100 000 hab. ${PERIODO[2]}`, sirve: (m) => m.serie === true && Boolean(m.habitantes),
  },
  'crece-1': deCrece(1), 'crece-2': deCrece(2), 'crece-4': deCrece(4),
  anual: deCambio(contraElAno, 2, 'contra las mismas 2 semanas del año pasado', (m) => Boolean(m.anual)),
  acumulado: { lee: ({ i, serie }) => ({ v: desdeInicio(serie).valor ?? null, piso: puedeSubir(i) }), dice: (v) => `${fmtNumber(v)} desde el 1 de noviembre`, corte: (v) => `${fmtNumber(v)} desde el 1 de noviembre`, sirve: (m) => m.serie === true },
};

const DE_QUIEN = { propuesta: 'una propuesta que el equipo todavía no acuerda', acordado: 'un criterio del equipo' };

/** Un corte en casos o en camas es del país: 1000 camas libres son pocas para el Perú y muchas para Tacna. En un departamento solo vale lo que no
 * depende de su tamaño: un porcentaje, una tasa o un cambio. */
const sinTamano = (corte, m) => ['porcentaje', 'tasa', 'nivel'].includes(m.tipo) || [...corte.rojo, ...corte.ambar].flat().every((c) => !['valor', 'acumulado'].includes(c.mira));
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
  const { v, pocos, piso } = MIRA[c.mira].lee(de), alza = c.hasta === undefined;
  if (pocos) return false;
  if (v === null) return null;
  const si = alza ? comoSeVe(v) >= c.desde : comoSeVe(v) <= c.hasta;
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
const cortesDe = (regla, m) => regla.map((c) => `${lado(c)} ${MIRA[c.mira].corte(c[lado(c)], m)}`).join(' y ');
/** Todo lo que miran sus cortes y se sabe, cumpla o no: el color solo no dice si crece o si ya es mucho. */
function loQueSeVe(corte, de) {
  const miras = [...new Set([...corte.rojo, ...corte.ambar, ...(corte.mejora || [])].flat().map((c) => c.mira))].map((id) => [MIRA[id], MIRA[id].lee(de)]);
  const ve = miras.filter(([, { v, pocos }]) => v !== null && !pocos), hasta = ve.some(([mira]) => mira.completas) ? `; semanas completas, hasta el ${fechaCorta(hastaDe(cerrada(de.serie)))}` : '';
  return ve.map(([mira, { v, piso, nota = '' }]) => `${piso ? 'al menos ' : ''}${mira.dice(v, de.m)}${nota}`).join('; ') + hasta;
}
/** [color, la regla que se cumplió], o ``null`` si falta algo que podría cambiarlo. */
function colorDe(corte, de) {
  for (const color of ['rojo', 'ambar']) {
    const regla = cualSeCumple(corte[color], de);
    if (regla === null) return null;
    if (regla) return [color, regla];
  }
  return ['verde', null];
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
  const c = [...corte.rojo, ...corte.ambar].flat().find((x) => x.mira.startsWith('crece-'));
  const { v, pocos } = c ? MIRA[c.mira].lee(de) : SIN;
  if (v === null || pocos) return null;
  return Math.abs(v) < QUIETO ? 'igual' : v > 0 === (c.hasta === undefined) ? 'peor' : 'mejor';
}
/** El color y con qué se explica. ``mejora`` y ``rumbo`` no lo cambian. */
function explica([color, regla], corte, de) {
  return { color, dice: loQueSeVe(corte, de), corte: regla ? cortesDe(regla, de.m) : 'no llega a ninguno', mejora: mejoraDe(color, regla, corte, de), rumbo: rumboDe(corte, de), quien: DE_QUIEN[corte.estado], propuesta: corte.estado !== 'acordado', porque: corte.porque, ojo: corte.ojo || null };
}

function conCorte(corte, de) {
  const es = colorDe(corte, de);
  return es && explica(es, corte, de);
}

const corteDe = (id, cortes) => cortes.find((c) => c.medida === id && esCorte(c));
export const hayCorte = (id, cortes) => Boolean(corteDe(id, cortes));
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
  return conNumero(i) ? conCorte(corte, { i, m, serie: serieEn(m, i, filas), filas, minimo: corte.minimo || 0 }) : null;
}
