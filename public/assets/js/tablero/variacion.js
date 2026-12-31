// Qué tan rápido va una enfermedad: cuánto cambió en su última semana completa contra la anterior, y cuánto contra la primera de noviembre. Va debajo
// del total, en su tarjeta. Funciones puras. Las semanas que todavía pueden subir no entran: compararlas con una completa
// diría que baja lo que solo no se ha terminado de contar.
import { DEP_NAMES } from '../lib/departamentos.js';
import { fmtNumber } from '../lib/format.js';
import { cortesDe } from './cortes-periodo.js';
import { indicadorDe, serieEn } from './formulas.js';
import { minimoDe } from './gravedad.js';
import { cerrada, crecimiento, hastaDe, TEMPORADA } from './serie.js';
import { DIA, ms, sumaDias } from './tiempo.js';

const UN_ANO = 52; // semanas: pasadas esas, «desde noviembre» ya sería de otra temporada
/** Cuánto cambió en %, o ``null`` si falta uno de los dos o si antes hubo menos del mínimo: de 2 a 4 casos no es «+100 %». */
const enPorciento = (ahora, antes, minimo) => (Number.isFinite(ahora) && antes > 0 && antes >= minimo ? 100 * (ahora - antes) / antes : null);
/** En qué lugar de la serie está la semana que abre noviembre, o −1 si la historia empieza después. */
const primeraDe = (serie) => (serie.desde > TEMPORADA ? -1 : Math.ceil((ms(`${TEMPORADA}T00:00:00Z`) - ms(`${serie.desde}T00:00:00Z`)) / DIA / 7));
const seCompara = (serie) => !serie.falta && serie.dias === 7 && Number.isInteger(serie.incompletos);

/** {semana, noviembre, ahora, antes, primera, inicio, hasta}: los dos cambios en %, con las cantidades de donde salen; o ``null`` si no se sabe cuánto cambió en la
 * semana. ``noviembre`` es ``null`` si no hay con qué comparar. */
export function variacionDe(serie, minimo = 0) {
  if (!seCompara(serie)) return null;
  const { ahora, antes } = crecimiento(serie, 1), semana = enPorciento(ahora, antes, minimo);
  if (semana === null) return null;
  const van = cerrada(serie).valores, k = primeraDe(serie), hay = k >= 0 && k < van.length - 1 && van.length - k <= UN_ANO;
  return { semana, noviembre: hay ? enPorciento(ahora, van[k], minimo) : null, ahora, antes, primera: hay ? van[k] : null, inicio: hay ? sumaDias(serie.desde, 7 * k) : null, hasta: hastaDe(cerrada(serie)) };
}

/** Las que van en porcentaje: casos y episodios. Las muertes y los hospitalizados que alguien elige siguen en cantidad: de 1 a 3 muertes no es «+200 %». */
const EN_PORCENTAJE = new Set(['dengue-se', 'leptospirosis-se', 'diarreas-se', 'neumonias-se', 'respiratorias-se']);
/** El mínimo que pide el semáforo y, donde no pide ninguno, 15: el mismo del dengue. Lo que no va en porcentaje no llega nunca. */
const minimoEn = (m) => (EN_PORCENTAJE.has(m.id) ? Math.max(15, minimoDe(m.id, cortesDe('semana'))) : Infinity);
/** La de una medida en el país, o ``null`` si esa medida no va en porcentaje. */
export const variacionPais = (m, filas) => variacionDe(serieEn(m, indicadorDe(m, 'PE', filas), filas), minimoEn(m));

const CUATRO = 4;
/** Los casos de las últimas 4 semanas cerradas contra los de las 4 anteriores: {pct, ahora, antes, desde, corte, hasta}, donde ``corte`` es el primer día de las últimas; o
 * {falta} si no se puede comparar. */
export function cuatroSemanas(m, filas) {
  const serie = serieEn(m, indicadorDe(m, 'PE', filas), filas);
  if (!seCompara(serie)) return { falta: 'no llegó su historia por semana' };
  const { ahora, antes } = crecimiento(serie, CUATRO), hasta = hastaDe(cerrada(serie)), pct = enPorciento(ahora, antes, minimoEn(m));
  if (!Number.isFinite(ahora) || !Number.isFinite(antes)) return { falta: 'falta alguna de las ocho semanas' };
  if (pct === null) return { falta: antes ? `antes hubo muy pocos casos, ${fmtNumber(antes)}` : 'en las 4 anteriores no hubo casos' };
  return { pct, ahora, antes, desde: sumaDias(hasta, 1 - 14 * CUATRO), corte: sumaDias(hasta, 1 - 7 * CUATRO), hasta };
}

/** Cada semana desde noviembre: {desde, hasta, valor, semana, noviembre, suma, sube}. ``sube``: todavía se está completando, y no se compara. */
export function semanasDe(m, filas) {
  const serie = serieEn(m, indicadorDe(m, 'PE', filas), filas), k = seCompara(serie) ? primeraDe(serie) : -1;
  if (k < 0) return [];
  const { valores, incompletos } = serie, completas = valores.length - incompletos, minimo = minimoEn(m);
  if (completas - k > UN_ANO) return [];
  let suma = 0;
  return valores.map((valor, j) => ({ valor, j })).slice(k).map(({ valor, j }) => {
    const sube = j >= completas;
    suma = valor === null || suma === null ? null : suma + valor; // con un hueco, lo que sigue ya no es el total
    return { desde: sumaDias(serie.desde, 7 * j), hasta: sumaDias(serie.desde, 7 * j + 6), valor, suma, sube, semana: sube ? null : enPorciento(valor, valores[j - 1], minimo), noviembre: sube || j === k ? null : enPorciento(valor, valores[k], minimo) };
  });
}

/** Los departamentos con su última semana completa, los de más casos primero: {codigo, nombre, ahora, semana, noviembre}. ``ahora`` es
 * ``null`` si no hay número: tuvo menos de 5, se oculta para que no se saque otro restando, o no llegó. La serie no dice cuál de las tres. */
export function departamentosDe(m, filas) {
  const minimo = minimoEn(m);
  return Object.entries(DEP_NAMES).map(([codigo, nombre]) => {
    const i = indicadorDe(m, codigo, filas), serie = i ? serieEn(m, i, filas) : { falta: 'no llegó' };
    if (!seCompara(serie)) return { codigo, nombre, ahora: null, semana: null, noviembre: null };
    const van = cerrada(serie).valores, ahora = van.at(-1) ?? null, k = primeraDe(serie);
    return { codigo, nombre, ahora, semana: enPorciento(ahora, van.at(-2), minimo), noviembre: k < 0 || k >= van.length - 1 || van.length - k > UN_ANO ? null : enPorciento(ahora, van[k], minimo) };
  }).sort((a, b) => (b.ahora ?? -1) - (a.ahora ?? -1) || a.nombre.localeCompare(b.nombre, 'es'));
}
