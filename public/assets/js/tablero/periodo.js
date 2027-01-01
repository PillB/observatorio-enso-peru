// Qué periodo se mira en el Tablero: desde el 1 de noviembre, el último mes, la última semana o solo lo de hoy. Aquí está la cuenta de un indicador en un
// periodo: cuánto suma, o cuánto promedia, y cuánto cambió. Funciones puras. Qué se escribe en cada número lo decide periodo-temas.js.
import { serieEn } from './formulas.js';
import { cerrada, contraElAno, crecimiento, hastaDe, reciente, serieDe, sinPerdidas, TEMPORADA } from './serie.js';
import { DIA, ms, rangoDeDias, sumaDias } from './tiempo.js';

/** ``breve``: lo mismo en la tarjeta; vacío, el año con que se compara. ``semanas``: cuántas completas entran; ``null``, todas desde noviembre. ``contra``: con qué se compara. Un total desde noviembre se compara con las mismas
 * fechas del año pasado, porque antes de noviembre no hay otro tramo igual. */
export const PERIODOS = [
  { id: 'temporada', nombre: 'Total', semanas: null, contra: 'fechas', frente: 'las mismas semanas del año pasado', breve: '', muertes: 'desde nov' },
  { id: 'mes', nombre: 'Último mes', semanas: 4, contra: 'previo', frente: 'las 4 semanas anteriores', breve: 'vs. 4 sem. antes', muertes: 'en 4 semanas' },
  { id: 'semana', nombre: 'Última semana', semanas: 1, contra: 'previo', frente: 'la semana anterior', breve: 'vs. sem. antes', muertes: 'en la semana' },
  { id: 'hoy', nombre: 'Hoy' },
];
export const DE_BASE_PERIODO = 'temporada';
export const esPeriodo = (id) => PERIODOS.some((p) => p.id === id);
/** La columna de la derecha de las tarjetas (dos-columnas.js). No se elige: no es un botón. */
export const BIMESTRE = { id: 'bimestre', nombre: 'Últimos 2 meses', semanas: 8, contra: 'previo', frente: 'las 8 semanas anteriores', breve: 'vs. 8 sem. antes', muertes: 'en 8 semanas' };
export const periodoDe = (id) => [...PERIODOS, BIMESTRE].find((p) => p.id === id);

/** Las medidas con historia que en medidas.js no la dicen, porque su cifra de hoy no es la de un día ni la de una semana: las muertes de la fila son las del año,
 * y su serie, las de cada semana. */
const CON_SERIE = { 'dengue-muertes': true, 'leptospirosis-muertes': true, 'mercado-total': 'promedio', 'camas-uviclin-libres': 'promedio' };
export const enPeriodo = (m) => ({ ...m, serie: m.serie || (m.saca === 'ocupadas' ? 'promedio' : CON_SERIE[m.id]) });

/** Qué parte de las camas estaba ocupada cada día. Sin el total de ese día, no se sabe. */
function ocupadas(serie) {
  if (serie.falta || !serie.totales) return { falta: 'Su fuente no trae cuántas camas había cada día' };
  const { haceUnAno: _, totales, ...queda } = serie;
  return { ...queda, valores: serie.valores.map((v, k) => (v === null || !totales[k] ? null : 100 * (1 - v / totales[k]))) };
}
const SIN_UN_ANO = 52; // semanas: pasadas esas, la suma juntaría dos temporadas

/** Cuántas semanas completas hay desde noviembre; con menos historia, las que haya. */
function desdeNoviembre(serie) {
  const antes = Math.max(0, Math.ceil((ms(`${TEMPORADA}T00:00:00Z`) - ms(`${serie.desde}T00:00:00Z`)) / DIA / serie.dias));
  return (cerrada(serie).valores.length - antes) * serie.dias / 7;
}
/** Lo de las semanas que todavía pueden subir: ya son casos y entran en el total desde noviembre, pero no en su cambio ni en su color. */
const porCompletar = (serie) => serie.valores.slice(serie.valores.length - serie.incompletos).reduce((a, v) => a + (v ?? 0), 0);

/** «sin contar 13–26 dic»: las semanas que la fuente dejó de mostrar a medio completar. Las seguidas van en un solo tramo. */
function sinContar(fuera, dias) {
  const tramos = fuera.reduce((l, d) => (l.at(-1)?.sigue === d ? [...l.slice(0, -1), { desde: l.at(-1).desde, sigue: sumaDias(d, dias) }] : [...l, { desde: d, sigue: sumaDias(d, dias) }]), []);
  return `sin contar ${tramos.map(({ desde, sigue }) => rangoDeDias({ desde, hasta: sumaDias(sigue, -1) })).join(' ni ')}`;
}

/** Una serie en un periodo: {valor, completas, semanas, desde, hasta, completo, sube, parcial, previo, fechas}, o {falta}. ``completas``: lo mismo sin lo que todavía
 * puede subir, hasta el día ``completo``. Desde noviembre, sin las semanas perdidas: ``nota`` dice cuáles, y
 * ``semanas`` cuenta las demás. Un mes o una semana no se dan sin ellas. ``parcial``: la historia empieza después que el periodo. ``previo`` y ``fechas``: {ahora, antes, valor}, con el cambio en
 * %, o {falta}. */
export function tramoDe(serie, periodo) {
  if (serie.falta) return serie;
  if (!Number.isInteger(serie.incompletos)) return { falta: 'Su fuente no dice qué semanas todavía pueden subir' };
  const { semanas: pide } = periodoDe(periodo), hay = cerrada(serie).valores.length * serie.dias / 7, semanas = Math.min(pide ?? desdeNoviembre(serie), hay);
  if (noAlcanza(semanas)) return { falta: noAlcanza(semanas) };
  const desde = sumaDias(hastaDe(cerrada(serie)), 1 - Math.round(semanas * 7)), { corta, fuera } = pide ? { corta: serie, fuera: [] } : sinPerdidas(serie, desde);
  const cuentan = semanas - fuera.length * serie.dias / 7, falta = noAlcanza(cuentan) || reciente(corta, cuentan).falta;
  return falta ? { falta } : { ...conCambio(serie, { corta, desde, semanas, cuentan }, pide), ...(fuera.length && { nota: sinContar(fuera, serie.dias) }) };
}
function noAlcanza(semanas) {
  if (semanas <= 0) return 'Todavía no hay ninguna semana completa en este periodo';
  return semanas > SIN_UN_ANO ? 'Ya empezó otra temporada y no se actualizó desde cuándo sumar' : '';
}
function conCambio(serie, { corta, desde, semanas, cuentan }, pide) {
  const { valor } = reciente(corta, cuentan), completo = hastaDe(cerrada(serie)), sube = !pide && !serie.promedio && serie.incompletos > 0;
  return {
    valor: sube ? valor + porCompletar(serie) : valor, completas: valor, semanas: cuentan, desde, completo, hasta: sube ? hastaDe(serie) : completo, sube,
    parcial: pide ? semanas < pide : desde > TEMPORADA, promedio: serie.promedio, previo: crecimiento(corta, cuentan), fechas: contraElAno(corta, cuentan),
  };
}

/** Los días que tiene un tramo, con sus dos puntas. */
const DIAS_DE = ({ desde, hasta }) => (ms(`${hasta}T00:00:00Z`) - ms(`${desde}T00:00:00Z`)) / DIA + 1;
/** La cifra que ya viene calculada de la fuente, porque no sale de sumar días: el mayor caudal, los lugares distintos. No trae con qué comparar. */
function yaContado(suyos, periodo) {
  const de = suyos[periodo], semanas = periodoDe(periodo).semanas;
  if (!de || de.desde > de.hasta) return { falta: 'Su fuente no trae la cifra de este periodo' };
  const nada = { falta: 'Su fuente no trae otro periodo con que compararlo' };
  return { ...de, completas: de.valor, semanas: DIAS_DE(de) / 7, completo: de.hasta, sube: false, parcial: semanas ? DIAS_DE(de) < 7 * semanas : de.desde > TEMPORADA, promedio: false, calculado: true, previo: nada, fechas: nada };
}
/** Lo que hubo de una medida en un lugar, en un periodo. */
export function tramoEn(medida, i, filas, periodo) {
  if (i?.periodos && !medida.saca) return yaContado(i.periodos, periodo);
  const m = enPeriodo(medida);
  if (!m.serie) return { falta: 'Su fuente no trae la historia' };
  const serie = serieEn(m, i, filas);
  return tramoDe(m.saca === 'ocupadas' ? ocupadas(serie) : serie, periodo);
}
/** La misma cuenta sin lo que un solo hecho dejó anotado muchas veces: una falla del sistema nacional son 65 registros, y no 65 cortes más que la semana pasada. */
function sinJuntos(cuenta, juntos) {
  const quita = new Map(juntos.map((j) => [j.dia, j.cuantos]));
  return { ...cuenta, valores: cuenta.valores.map((v, k) => Math.max(0, v - (quita.get(sumaDias(cuenta.desde, k)) || 0))) };
}
/** Una falla puede empezar antes de medianoche y seguir después: llega repartida en dos días. Con menos de veinte, un día no es otra falla (ext_acumulado.py): se cuenta
 * con la de al lado, en el día que tuvo más. */
const SON_FALLA = 20;
const seSiguen = (a, b) => a && sumaDias(a.hasta, 1) === b.dia && Math.min(a.cuantos, b.cuantos) < SON_FALLA;
const unaSola = (a, b) => ({ dia: b.cuantos > a.cuantos ? b.dia : a.dia, cuantos: a.cuantos + b.cuantos, hasta: b.dia });
const fallas = (juntos) => [...juntos].sort((a, b) => a.dia.localeCompare(b.dia))
  .reduce((l, j) => (seSiguen(l.at(-1), j) ? [...l.slice(0, -1), unaSola(l.at(-1), j)] : [...l, { ...j, hasta: j.dia }]), []).map(({ dia, cuantos }) => ({ dia, cuantos }));
/** Cuántos hechos distintos empezaron en el periodo: ``cual`` es «nuevos» o «huaicos» (ext_acumulado.py). Cada uno cuenta una vez, aunque dure varios días. ``atraso``: cuántos días le faltan
 * a su tabla para llegar a ayer. ``juntos``: los registros de un solo hecho dentro del periodo. ``quitados``: los que no entran en el cambio, que pueden estar en el tramo de antes. */
export function hechosEn(i, cual, periodo) {
  if (!i?.acumula?.[cual]) return { falta: 'Todavía no llegó cuántos hubo cada día' };
  const { juntos = [], atraso = 0, ...cuenta } = i.acumula[cual], hoy = `${sumaDias(hastaDe(cuenta), 1 + atraso)}T12:00:00Z`; // la tabla puede ir más al día que la cifra de hoy
  const lee = (c) => tramoDe(serieDe({ serie: true }, { ...i, serie: { ...c, incompletos: 0 }, datosHasta: [i.datosHasta || '', hoy].sort().at(-1) }), periodo);
  const tramo = lee(cuenta);
  if (tramo.falta) return tramo;
  const { previo, fechas } = juntos.length ? lee(sinJuntos(cuenta, juntos)) : tramo, desde = periodoDe(periodo).contra === 'previo' ? sumaDias(tramo.desde, -7 * tramo.semanas) : tramo.desde;
  return { ...tramo, previo, fechas, atraso, juntos: fallas(juntos.filter((j) => j.dia >= tramo.desde)), quitados: fallas(juntos.filter((j) => j.dia >= desde)) };
}
