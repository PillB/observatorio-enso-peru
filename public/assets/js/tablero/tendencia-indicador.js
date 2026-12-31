// Comparaciones del indicador elegido: misma medida, fechas y unidad. No se inventa
// una lectura anterior ni se compara un acumulado del año con otro acumulado.
import { camasOcupadas } from './medidas.js';
import { cerrada, serieDe } from './serie.js';
import { diaLima, DIA, sumaDias } from './tiempo.js';
import { UMBRALES } from './umbrales-datos.js';
import { fmtNumber } from '../lib/format.js';

const finito = Number.isFinite;
const UMBRAL_LIBRES = { 'camas-disponibles': 'camas-ocupacion', 'camas-uci-disponibles': 'camas-uci-ocupacion', 'camas-uviclin-libres': 'camas-uviclin-ocupacion' };
const peorAlSubir = (m) => UMBRALES[m.id]?.peor !== 'baja' && !m.mejora;
const completa = (s) => !s.falta && Number.isInteger(s.incompletos) && s.incompletos >= 0 && s.incompletos <= s.valores.length;
const firma = (v) => v > 0 ? '+' : v < 0 ? '−' : '';
const firmado = (v, unidad) => `${firma(v)}${fmtNumber(Math.abs(v), 1)}${unidad}`;

/** Cambio observado, con porcentaje real separado de la magnitud para el umbral. */
function compara(m, actual, previo, contexto) {
  if (!finito(actual) || !finito(previo)) return null;
  const delta = actual - previo, puntos = m.tipo === 'porcentaje', pct = previo > 0 ? 100 * delta / previo : null;
  return { ...contexto, delta, subirEsPeor: peorAlSubir(m), ...(puntos ? { unidad: ' puntos' } : {}),
    observado: puntos ? firmado(delta, ' pp') : pct === null ? `${firmado(delta, '')} (sin %: base no positiva)` : firmado(pct, ' %'),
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
  const k = (Date.parse(sumaDias(diaLima(t), -7)) - Date.parse(s.desde)) / DIA;
  if (!Number.isInteger(k) || k < 0) return null;
  return compara(m, camasOcupadas(i.valor, i.denominador), camasOcupadas(s.valores[k], s.totales[k]), { frente: 'el mismo día de la semana anterior', plazo: 'semana' });
}
function libres(m, i) {
  const c = ocupacion({ ...m, tipo: 'porcentaje' }, i);
  return c ? { ...c, delta: -c.delta, umbral: UMBRAL_LIBRES[m.id], observado: firmado(-c.delta, ' pp libres'), frente: 'el mismo día de la semana anterior (proporción libre)' } : null;
}
function desdeLectura(m, i) {
  const a = i.anterior;
  const antes = Date.parse(a?.datosHasta), hoy = Date.parse(i.datosHasta);
  if (finito(antes) && finito(hoy) && antes < hoy) return compara(m, i.valor, a.valor, { i });
  return m.serie ? porSemana(m, i) : null;
}
const comparable = (m, i) => i.estado === 'vigente' && !m.alMenos && m.tipo !== 'nivel' && m.certeza !== 'modelo';
export function cambioElegido(m, i) {
  if (!comparable(m, i)) return null;
  if (m.saca === 'ocupadas') return ocupacion(m, i);
  if (m.saca) return null;
  if (UMBRAL_LIBRES[m.id] && i.serie?.totales) return libres(m, i);
  return m.boletin ? (m.serie ? porSemana(m, i) : null) : desdeLectura(m, i);
}
