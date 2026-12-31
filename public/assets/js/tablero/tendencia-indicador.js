// Comparaciones del indicador elegido: misma medida, fechas y unidad. No se inventa
// una lectura anterior ni se compara un acumulado del año con otro acumulado.
import { camasOcupadas, medidaDe } from './medidas.js';
import { deCamas, mismoDia } from './cifras.js';
import { esFeriado } from './feriados.js';
import { cerrada, serieDe } from './serie.js';
import { diaLima, DIA, sumaDias } from './tiempo.js';
import { UMBRALES } from './umbrales-datos.js';
import { fmtNumber } from '../lib/format.js';

const finito = Number.isFinite;
const UMBRAL_LIBRES = { 'camas-disponibles': 'camas-ocupacion', 'camas-uci-disponibles': 'camas-uci-ocupacion', 'camas-uviclin-libres': 'camas-uviclin-ocupacion' };
const peorAlSubir = (m) => UMBRALES[m.id]?.peor !== 'baja' && !m.mejora;
const completa = (s) => !s.falta && Number.isInteger(s.incompletos) && s.incompletos >= 0 && s.incompletos <= s.valores.length;
const firma = (v) => v > 0 ? '+' : v < 0 ? '−' : '';
const enUnPunto = (n, unidad) => (n === '1' ? unidad.replace('puntos', 'punto').replace('libres', 'libre') : unidad);
const DECIMA = 0.05; // menos que eso se redondea a cero, y «+0 %» al lado de una flecha se contradice
const firmado = (v, unidad) => (v !== 0 && Math.abs(v) < DECIMA ? `menos de 0,1${unidad}` : `${firma(v)}${fmtNumber(Math.abs(v), 1)}${enUnPunto(fmtNumber(Math.abs(v), 1), unidad)}`);

/** «+5 %», o «de 0 a 5» si antes no había ninguno: de cero no sale un porcentaje. */
const enPorciento = (previo, actual) => (previo > 0 ? firmado(100 * (actual - previo) / previo, ' %') : actual === previo ? '0 %' : `de ${fmtNumber(previo, 1)} a ${fmtNumber(actual, 1)}`);
/** Lo que se lee al lado de la flecha. El cambio de un indicador de siempre trae solo la diferencia: el porcentaje sale de lo que había antes. */
export function cifraDelCambio({ observado, unidad, delta, i, antes }) {
  if (observado) return observado;
  if (unidad) return firmado(delta, unidad.startsWith(' puntos') ? ' puntos' : ' %');
  const previo = antes ?? (i ? i.valor - delta : null);
  return finito(previo) ? enPorciento(previo, previo + delta) : '';
}
/** «vs semana anterior», de «la semana completa anterior»: contra qué se compara, tan corto como se pueda sin cambiarlo de fecha. */
export const contraQueCorto = (frente = '') => `vs ${frente
  .replace(/ \((?!hubo feriado)[^)]*\)/g, '').replace(', a otra hora del día', '').replace('semana completa', 'semana')
  .replace('mismo día de la semana', 'mismo día, semana').replace(/^(?:el|la|los|las) /, '')}`;

/** Cambio observado, con porcentaje real separado de la magnitud para el umbral. */
function compara(m, actual, previo, contexto) {
  if (!finito(actual) || !finito(previo)) return null;
  const delta = actual - previo, puntos = m.tipo === 'porcentaje';
  return { ...contexto, delta, subirEsPeor: peorAlSubir(m), ...(puntos ? { unidad: ' puntos' } : {}),
    observado: puntos ? firmado(delta, ' puntos') : enPorciento(previo, actual),
    // Para umbrales con mínimo no confundir la magnitud normalizada con el porcentaje observado.
    ...(puntos ? {} : { baseObservada: previo }),
  };
}
function porSemana(m, i) {
  const s = serieDe(m, i);
  if (!completa(s) || s.dias !== 7) return null;
  const [previo, actual] = cerrada(s).valores.slice(-2);
  return compara(m, actual, previo, { frente: 'la semana completa anterior', plazo: 'semana' });
}
function ocupacion(m, i) {
  const s = i.serie, t = Date.parse(i.datosHasta);
  if (!s || s.dias !== 1 || !finito(t) || !Array.isArray(s.totales) || !Array.isArray(s.valores)) return null;
  const hoy = diaLima(t), entonces = sumaDias(hoy, -7), k = (Date.parse(entonces) - Date.parse(s.desde)) / DIA;
  if (!Number.isInteger(k) || k < 0) return null;
  return compara(m, camasOcupadas(i.valor, i.denominador), camasOcupadas(s.valores[k], s.totales[k]), { frente: `el mismo día de la semana anterior${[hoy, entonces].some(esFeriado) ? ' (hubo feriado)' : ''}`, plazo: 'semana' });
}
function libres(m, i) {
  const c = ocupacion({ ...m, tipo: 'porcentaje' }, i);
  return c ? { ...c, delta: -c.delta, umbral: UMBRAL_LIBRES[m.id], observado: firmado(-c.delta, ' puntos libres') } : null;
}
function desdeLectura(m, i) {
  const a = i.anterior;
  const antes = Date.parse(a?.datosHasta), hoy = Date.parse(i.datosHasta);
  if (finito(antes) && finito(hoy) && antes < hoy) return compara(m, i.valor, a.valor, { i });
  return m.serie ? porSemana(m, i) : null;
}
const comparable = (m, i) => i.estado === 'vigente' && !m.alMenos && m.tipo !== 'nivel' && m.certeza !== 'modelo';
/** Un total del año siempre sube: su flecha es la de lo nuevo de cada semana. Qué medida lo cuenta; en las muertes es la historia de su propia fila. */
const SEMANA_DE = { 'dengue-casos': 'dengue-se', 'dengue-incidencia': 'dengue-se', 'dengue-muertes': 'dengue-muertes', 'leptospirosis-casos': 'leptospirosis-se', 'leptospirosis-muertes': 'leptospirosis-muertes', 'diarreas-casos': 'diarreas-se', 'neumonias-casos': 'neumonias-se', 'respiratorias-casos': 'respiratorias-se', 'respiratorias-razon': 'respiratorias-se' };
export const medidaSemanal = (m) => medidaDe(SEMANA_DE[m.id]);
function deSuSemana(m, semanal) {
  const suya = medidaSemanal(m), c = suya && semanal?.estado === 'vigente' ? porSemana(suya, semanal) : null;
  return c && { ...c, umbral: suya.id, observado: `${c.observado} semanal` };
}
/** Una cama, contra el mismo día de la semana anterior: contra ayer, un domingo parecería que bajan, porque informan menos hospitales. */
const deCama = (m, i) => (UMBRAL_LIBRES[m.id] && i.serie?.totales ? libres(m, i) : mismoDia(i, peorAlSubir(m)));
const deBoletin = (m, i) => (m.serie ? porSemana(m, i) : null);
const deValor = (m, i) => (deCamas(i) ? deCama : m.boletin ? deBoletin : desdeLectura)(m, i);
const deParte = (m, i) => (m.saca === 'ocupadas' ? ocupacion(m, i) : null);
/** ``semanal``: la fila con la historia por semana de un total del año (medidaSemanal). */
export function cambioElegido(m, i, semanal = null) {
  if (!comparable(m, i)) return null;
  if (SEMANA_DE[m.id]) return deSuSemana(m, semanal);
  return m.saca ? deParte(m, i) : deValor(m, i);
}
