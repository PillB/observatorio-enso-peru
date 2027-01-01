// Lo que dice el Tablero de cada indicador de la página de umbrales, en cada periodo. No vuelve a hacer ninguna cuenta: usa el mismo código del Tablero
// (public/assets/js/tablero/) con un documento de datos públicos. Lo que no está en el Tablero no sale aquí: la página lo cuenta con sus propios puntos.
import { afuera } from '../../../../public/assets/js/tablero/modelo1.js';
import { cincoTemas } from '../../../../public/assets/js/tablero/temas.js';
import { completo } from '../../../../public/assets/js/tablero/completo.js';
import { conPeriodo, conColorEn } from '../../../../public/assets/js/tablero/periodo-temas.js';
import { listo } from '../../../../public/assets/js/tablero/formulas.js';
import { medidaDe } from '../../../../public/assets/js/tablero/medidas.js';
import { TEMPORADA } from '../../../../public/assets/js/tablero/serie.js';
import { diaLima } from '../../../../public/assets/js/tablero/tiempo.js';
import { medidaDelNumero } from '../../../../public/assets/js/tablero/semaforo.js';

export const PERIODOS = ['temporada', 'mes', 'semana', 'hoy'];
/** Las fichas que en el Tablero llevan otro nombre. */
export const OTRO_NOMBRE = {
  'vias-cerradas': 'vias', 'hospitalizacion-ocupacion': 'camas-ocupacion', 'uci-ocupacion': 'camas-uci-ocupacion', 'uci-disponibles': 'camas-uci-disponibles',
  'uviclin-ocupacion': 'camas-uviclin-ocupacion', 'dengue-muertes-se': 'dengue-muertes', 'leptospirosis-muertes-se': 'leptospirosis-muertes', 'avisos-lluvia-nuevos': 'avisos-lluvia',
};
/** Fichas que son un hecho contado y en el Tablero son un número de los temas, no una medida. */
const NUMERO = { 'avisos-lluvia-rojo-dias': 'lluvia' };
/** Lo que en «Hoy» cuenta otra cosa que la ficha: las provincias con aviso, las muertes del año, los avisos vigentes, una semana que no es la última cerrada. */
const SIN_HOY = /^avisos-lluvia-(rojo-dias|nuevos)$|-(hospital|muertes)-se$/;
/** Su ficha es la suma del año, y en el Tablero la misma medida se mira por semanas: llevan solo lo de hoy. */
const DEL_ANIO = ['dengue-muertes', 'leptospirosis-muertes'];
/** Lo del COEN: en el Tablero es un solo total, contado desde el 1 de noviembre. */
const DEL_COEN = /-(lluvias|huaicos)$/;
/** En su tarjeta va otra medida (toneladas en vez de porcentaje): para estas fichas se toma el número suelto. */
const TARJETA_DISTINTA = ['mercado-total-cambio'];

/** «125.296» → «125 296», como escribe la página. */
export const comoEnLaPagina = (dicho) => dicho.replace(/(\d)\.(?=\d{3})/g, '$1\u00a0');
const color = (s) => (s && s.color !== 'nada' ? { color: s.color, dice: s.dice, corte: s.corte, deHoy: Boolean(s.deHoy) } : null);
const sirve = (x, p) => x?.hay && !(p !== 'hoy' && x.soloHoy) && !(p === 'hoy' && x.boletin && x.desdeNov);
function resumen(x, p) {
  const t = x.tramo;
  return { dicho: comoEnLaPagina(x.grande), que: x.que, ...(t && { desde: t.desde, hasta: t.hasta, promedio: Boolean(t.promedio), sube: Boolean(t.sube), nota: t.nota || '', parcial: Boolean(t.parcial) }), ...(p === 'hoy' && { hora: x.hora || '' }), semaforo: color(x.semaforo) };
}

/** {leido, fichas: {id: {periodo: {dicho, que, desde, hasta, …}}}} */
export function visorDe(doc, ids) {
  const externo = completo(doc), filas = afuera({ externo, interno: null, prospectiva: null, hechos: null }, Date.parse(externo.generadoEn));
  const temas = cincoTemas(filas), en = Object.fromEntries(PERIODOS.map((p) => [p, conPeriodo(temas, filas, p).flatMap((t) => [...t.numeros, ...t.despues])]));
  const deTarjeta = (id, p) => en[p].find((x) => x.id === NUMERO[id] || (!NUMERO[id] && medidaDelNumero(x) === (OTRO_NOMBRE[id] || id)));
  const suelto = (id, p) => { const m = medidaDe(OTRO_NOMBRE[id] || id); return m && conColorEn(listo(m, filas), filas, p); };
  const numero = (id, p) => (!TARJETA_DISTINTA.includes(id) && deTarjeta(id, p)) || suelto(id, p);
  const cuales = (id) => (DEL_ANIO.includes(id) || DEL_COEN.test(id) ? ['hoy'] : PERIODOS.filter((p) => p !== 'hoy' || !SIN_HOY.test(id)));
  const ficha = (id) => Object.fromEntries(cuales(id).map((p) => [p, numero(id, p)]).filter(([p, x]) => sirve(x, p)).map(([p, x]) => [p, resumen(x, p)]));
  const desdeNov = ({ hoy }) => ({ temporada: { ...hoy, desde: TEMPORADA, hasta: diaLima(Date.parse(hoy.hora)), promedio: false, sube: true, nota: '', parcial: false } });
  const todas = ids.map((id) => [id, ficha(id)]).filter(([, f]) => Object.keys(f).length).map(([id, f]) => [id, DEL_COEN.test(id) ? desdeNov(f) : f]);
  return { leido: externo.generadoEn, fichas: Object.fromEntries(todas) };
}
