// Pronóstico de la semana futura con un origen rodante por semana. Se evalúa el
// mismo horizonte y agregación que se muestra. No rellena huecos ni semanas
// incompletas, ni usa un pronóstico externo como si fuera una observación.
import { cerrada, hastaDe, serieDe } from './serie.js';
import { diaLima, DIA, sumaDias } from './tiempo.js';
import { camasOcupadas, medidaDe } from './medidas.js';
import { indicadorDe } from './formulas.js';
import { medidaDelNumero } from './semaforo.js';
import { medidaSemanal } from './tendencia-indicador.js';

const media = (v) => v.reduce((a, b) => a + b, 0) / v.length;
const constante = (v, n) => Array(n).fill(v);
const pos = (v) => Math.max(0, v);
const acota = (v, tope) => v.map((x) => Math.min(tope, pos(x)));
const ses = (v, a) => v.slice(1).reduce((l, y) => a * y + (1 - a) * l, v[0]);
function holt(v, n, a, b, phi = 0.9) {
  let l = v[0], t = v[1] - v[0];
  for (const y of v.slice(1)) {
    const nuevo = a * y + (1 - a) * (l + phi * t);
    t = b * (nuevo - l) + (1 - b) * phi * t;
    l = nuevo;
  }
  let h = 0;
  return Array.from({ length: n }, (_, k) => { h += phi ** (k + 1); return pos(l + h * t); });
}
const estacional = (v, n, p) => Array.from({ length: n }, (_, k) => v[v.length - p + k % p]);
/** Holt-Winters aditivo: una semana inicial para nivel/estación y otra
 * para tendencia. Solo candidatos diarios con al menos tres semanas de entrenamiento. */
function winters(v, n, p) {
  const base = media(v.slice(0, p)), estacion = v.slice(0, p).map((x) => x - base);
  let l = base, t = (media(v.slice(p, 2 * p)) - base) / p;
  for (let k = p; k < v.length; k++) {
    const j = k % p, y = v[k], nuevo = 0.4 * (y - estacion[j]) + 0.6 * (l + t);
    t = 0.2 * (nuevo - l) + 0.8 * t;
    estacion[j] = 0.2 * (y - nuevo) + 0.8 * estacion[j];
    l = nuevo;
  }
  return Array.from({ length: n }, (_, k) => pos(l + (k + 1) * t + estacion[(v.length + k) % p]));
}
function modelos(p) {
  return [
    ['Último valor', (v, n) => constante(v.at(-1), n)],
    ['Media móvil', (v, n) => constante(media(v.slice(-2 * p)), n)],
    ...(p > 1 ? [['Ingenuo estacional', (v, n) => estacional(v, n, p)], ['Holt-Winters aditivo', (v, n) => winters(v, n, p)]] : []),
    ...[0.2, 0.5, 0.8].map((a) => [`Suavizado exponencial (α=${a})`, (v, n) => constante(ses(v, a), n)]),
    ...[0.3, 0.7].map((a) => [`Holt amortiguado (α=${a})`, (v, n) => holt(v, n, a, 0.2)]),
  ];
}
const agrega = (v, promedio) => promedio ? media(v) : v.reduce((a, b) => a + b, 0);
const objetivo = (v, h, p, promedio) => agrega(v.slice(h - p, h), promedio);
const diasEntre = (a, b) => (Date.parse(a) - Date.parse(b)) / DIA;
const fechaValida = (d) => typeof d === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(d) && Number.isFinite(Date.parse(d)) && sumaDias(d, 0) === d;
function horizonte(s, ahora) {
  const p = 7 / s.dias, fin = hastaDe(s), manana = sumaDias(diaLima(ahora), 1);
  const salto = Math.max(0, Math.ceil(diasEntre(manana, sumaDias(fin, 1)) / s.dias));
  if (salto * s.dias > 21 || fin >= manana) return null;
  const desde = sumaDias(fin, 1 + salto * s.dias);
  return { p, h: salto + p, desde, hasta: sumaDias(desde, 6), corte: fin };
}
function errores(v, fn, cortes, { h, p }, promedio, tope) {
  return cortes.map((k) => Math.abs(objetivo(acota(fn(v.slice(0, k), h), tope), h, p, promedio) - objetivo(v.slice(k, k + h), h, p, promedio)));
}
const MIN_ORIGENES = 4;
/** Lo que promete el aviso de que faltan datos: nadie tiene que activar nada. */
export const SOLO = 'El pronóstico aparecerá solo cuando lleguen.';
function origenes(v, p, h) {
  const minimo = p === 1 ? 8 : 21, k = v.length - h;
  return Array.from({ length: Math.max(0, Math.min(12, Math.floor((k - minimo) / p) + 1)) }, (_, j) => k - j * p).reverse();
}
/** Las semanas de antes de la temporada, si la fuente las trae. */
const previosDe = (s) => (Array.isArray(s.previos) ? s.previos : []);
const sinHueco = (v) => v.slice(v.lastIndexOf(null) + 1);
/** Conserva solo el tramo continuo final; una semana sin número nunca es cero. */
function tramo(s) {
  if (!s || s.falta || !Array.isArray(s.valores) || !Number.isInteger(s.incompletos) || s.incompletos < 0 || s.incompletos >= s.valores.length) return null;
  const c = cerrada(s);
  // Un dato faltante al final aumenta el horizonte; no se rellena ni se hace pasar por el corte.
  while (c.valores.at(-1) === null) c.valores.pop();
  const v = sinHueco([...previosDe(s), ...c.valores]);
  return v.length && v.every((x) => Number.isFinite(x) && x >= 0) ? { ...c, v } : null;
}
/** Un método gana al último valor solo si se equivoca al menos 10 % menos. En 581 fechas pasadas de 13 series, elegir por cualquier diferencia perdía
 * contra repetir el último precio (docs/rondas/2026-12-31-pronostico-limites.md). */
const VENTAJA = 0.9;
function elMejor(candidatos) {
  const [ingenuo] = candidatos, gana = [...candidatos].sort((a, b) => a.mae - b.mae)[0];
  return gana.mae <= VENTAJA * ingenuo.mae ? gana : ingenuo;
}
/** Con un error de más de un tercio del valor no se da el número: con series al azar casi siempre pasa eso. */
const TOPE_ERROR = 1 / 3;
/** Cuántas veces el error promedio va a cada lado. Elegido con las fechas hasta junio de 2026; en las 248 de después, lo que pasó cayó dentro en 78 de cada 100. */
const ANCHO = 2.5;
const rangoDe = (valor, mae, tope) => [pos(valor - ANCHO * mae), Math.min(tope, valor + ANCHO * mae)];
/** Por qué no se da el número que salió, o ``null`` si se da. */
function noSirve(valor, mae) {
  if (!Number.isFinite(valor) || !Number.isFinite(mae)) return { falta: 'Con esta historia ningún método dio un resultado válido.' };
  if (mae > TOPE_ERROR * valor) return { falta: 'En las semanas ya conocidas, hasta el mejor método se equivocó en más de un tercio del valor. El número aparecerá solo cuando acierte más.', varia: true };
  return null;
}
export function pronosticoSemanal(s, ahora) {
  const c = tramo(s);
  if (!c || ![1, 7].includes(c.dias) || !Number.isFinite(ahora) || !fechaValida(c.desde)) return { falta: `Todavía no hay semanas completas para pronosticar. ${SOLO}` };
  const t = horizonte(c, ahora);
  if (!t) return { falta: 'Su último dato completo es de hace más de tres semanas: desde ahí, la próxima no se puede estimar bien.' };
  const cortes = origenes(c.v, t.p, t.h);
  if (cortes.length < MIN_ORIGENES) return { falta: `Hay ${cortes.length} de las ${MIN_ORIGENES} semanas que pide el pronóstico. ${SOLO}` };
  const tope = c.tope ?? Infinity;
  const candidatos = modelos(t.p).map(([modelo, fn]) => ({ modelo, fn, mae: media(errores(c.v, fn, cortes, t, c.promedio, tope)) }));
  const mejor = elMejor(candidatos);
  const valor = objetivo(acota(mejor.fn(c.v, t.h), tope), t.h, t.p, c.promedio);
  return noSirve(valor, mejor.mae) || { ...t, valor, rango: rangoDe(valor, mejor.mae, tope), modelo: mejor.modelo, mae: mejor.mae, maeIngenuo: candidatos[0].mae, origenes: cortes.length, promedio: c.promedio, unidad: c.unidad, nuevos: Boolean(c.nuevos), foto: c.foto };
}
/** Las camas libres y el ingreso al mercado tienen historia de promedios
 * aun cuando el selector de fórmulas no la ofrezca. */
const PROMEDIOS = new Set(['camas-uviclin-libres', 'mercado-total']);
function historia(m, i) {
  const s = serieDe(m, i);
  if (s.falta) return s;
  if (m.saca === 'ocupadas') {
    const valores = s.valores.map((x, k) => camasOcupadas(x, i.serie.totales?.[k]));
    return { ...s, valores, promedio: true, tope: 100, unidad: '%' };
  }
  return { ...s, promedio: s.promedio || PROMEDIOS.has(m.id) || m.pronostico === 'promedio', unidad: i.unidad };
}
/** No se proyecta una fórmula, un total acumulado ni una alerta en vez de su medida. */
const sirve = (m) => m && !m.alMenos && m.certeza === 'ocurre' && (m.serie || m.pronostico === 'promedio' || PROMEDIOS.has(m.id) || m.saca === 'ocupadas');
export function serieParaPronostico(x, filas) {
  const suya = medidaDe(medidaDelNumero(x)), semanal = suya && medidaSemanal(suya);
  return semanal ? deLaSemana(x, semanal, filas) : deLaMedida(x, suya, filas);
}
/** De un total del año se pronostica lo nuevo de la próxima semana, y lo dice. */
function deLaSemana(x, m, filas) {
  const i = x.hay && !x.viejo ? indicadorDe(m, 'PE', filas) : null;
  return i?.estado === 'vigente' ? { ...historia(m, i), nuevos: true } : null;
}
function deLaMedida(x, m, filas) {
  if (!x.hay || x.viejo || x.formula || !sirve(m)) return null;
  const i = indicadorDe(m, m.sitio || 'PE', filas);
  return i?.estado === 'vigente' ? historia(m, i) : null;
}
