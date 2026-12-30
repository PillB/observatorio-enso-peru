// Lo que se saca de la historia semanal de un indicador: cuánto creció, cuánto suma desde que empezó la temporada y cuántos casos hubo por
// habitante. Funciones puras. Un indicador trae ``serie``: {desde, dias, valores, incompletos}, con el primer día del primer período y un
// valor por período; ``null`` es un período sin dato o con menos de 5 personas, y no un cero.
//
// ``incompletos`` son los últimos períodos que todavía pueden subir, porque faltan notificaciones. Lo dice el lector de la fuente. El
// crecimiento los deja fuera: el 28 de diciembre de 2026, contar la semana del 13 al 19 daba +21,9 % de dengue en 2 semanas, y sin ella era
// +39 %. ``haceUnAno``, si viene, son los valores de las mismas semanas epidemiológicas del año anterior.
// ``perdidas``, si viene, son los primeros días de los períodos que su fuente dejó de mostrar a medio completar: ya nadie los sabrá, y un total puede darse sin ellos si lo dice. Si la fuente no dice cuántos son, no hay crecimiento: suponer que ninguno sería volver a ese error.
import { sonPocos } from './cifras.js';
import { DIA, fechaCorta, ms, sumaDias } from './tiempo.js';

/** Desde cuándo se cuenta la temporada: el primer día de la semana epidemiológica 44. */
export const TEMPORADA = '2026-11-01';
export const SEMANAS = [1, 2, 4];
const UN_ANO = 364 * DIA; // 52 semanas: pasadas esas, la suma juntaría dos temporadas

const suma = (l) => l.reduce((a, b) => a + b, 0);
const SON_POCOS = { falta: 'Uno tiene menos de 5 personas: no se da su historia' };
const SIN_SERIE = { falta: 'Su fuente no trae la historia por semana' }, SIN_SABER = { falta: 'Su fuente no dice qué semanas todavía pueden subir' }, FALTA_UNA = { falta: 'Falta una semana: no llegó o son menos de 5 personas' };
const inicioDe = (serie, k) => ms(`${serie.desde}T00:00:00Z`) + k * serie.dias * DIA;

/** El último día que cubre: «2026-12-12». */
export const hastaDe = (serie) => sumaDias(serie.desde, serie.valores.length * serie.dias - 1);

const seSabe = (serie) => Number.isInteger(serie.incompletos) && serie.incompletos >= 0 && serie.incompletos <= serie.valores.length;
/** La misma serie sin los períodos que todavía pueden subir. */
export function cerrada(serie) {
  const van = serie.valores.length - serie.incompletos, { haceUnAno } = serie;
  return { ...serie, valores: serie.valores.slice(0, van), incompletos: 0, ...(haceUnAno && { haceUnAno: haceUnAno.slice(0, van) }) };
}

// --- Leerla ------------------------------------------------------------------------------------------------------------------------

/** El 31 de septiembre no existe: ``Date`` lo pasa al 1 de octubre sin decir nada. */
const esFecha = (d) => /^\d{4}-\d\d-\d\d$/.test(d) && Number.isFinite(Date.parse(d)) && sumaDias(d, 0) === d;
const sonValores = (l) => Array.isArray(l) && l.length > 0 && l.every((v) => v === null || (Number.isFinite(v) && v >= 0));
const seEntiende = (s) => esFecha(s.desde) && [1, 7].includes(s.dias) && sonValores(s.valores);
/** Los períodos perdidos de verdad: con su fecha en la historia y sin número. */
const perdidasDe = ({ perdidas, ...s }) => (Array.isArray(perdidas) ? s.valores.map((v, k) => (v === null ? sumaDias(s.desde, k * s.dias) : '')).filter((d) => d && perdidas.includes(d)) : []);
const conPerdidas = (perdidas) => (perdidas.length ? { perdidas } : {});
/** Una historia que se quedó atrás no dice qué pasa ahora, aunque la última cifra sea de hoy. */
const DIAS_AL_DIA = 28;
/** Termina después que el dato, con un día de margen por la hora de Lima: la fecha está mal. */
const esFutura = (serie, i) => inicioDe(serie, serie.valores.length) - Date.parse(i.datosHasta) > DIA;
const esVieja = (serie, i) => Date.parse(i.datosHasta) - inicioDe(serie, serie.valores.length) > DIAS_AL_DIA * DIA;

/** La serie de un indicador, o {falta} con el motivo: no vino, no se entiende o se quedó atrás. Una mal escrita no puede tumbar la página ni dar un
 * color. ``promedio``: si sus períodos se promedian (camas, cortes en curso: contarlos cada día no los multiplica) o se suman (casos). Lo dice la
 * medida. */
export function serieDe(m, i) {
  if (!i?.serie) return i && sonPocos(i) ? SON_POCOS : SIN_SERIE;
  if (!seEntiende(i.serie) || esFutura(i.serie, i)) return { falta: 'Su historia por semana llegó mal escrita y no se usa' };
  if (esVieja(i.serie, i)) return { falta: `Su historia por semana se quedó en el ${fechaCorta(hastaDe(i.serie))}` };
  const { haceUnAno, perdidas: _, ...serie } = i.serie;
  return { ...serie, ...conPerdidas(perdidasDe(i.serie)), promedio: m.serie === 'promedio', ...(sonValores(haceUnAno) && haceUnAno.length === serie.valores.length && { haceUnAno }) };
}

/** La de un departamento, con las mismas semanas que la del país y las mismas por completar. Una fuente puede adelantarle una semana a unos
 * departamentos y a otros no: contarla compararía semanas distintas. */
export function alPais(serie, pais) {
  if (pais.falta && !serie.falta) return { falta: pais.falta };
  if (serie.falta || !seSabe(serie) || !seSabe(pais)) return serie;
  const fin = (s) => inicioDe(s, s.valores.length), sobran = Math.round((fin(serie) - fin(pais)) / (serie.dias * DIA)), van = serie.valores.length - sobran;
  if (fin(serie) - fin(pais) !== sobran * serie.dias * DIA) return { falta: 'Sus semanas no empiezan el mismo día que las del país' };
  if (sobran < 0) return { falta: 'No llegó su última semana, y la del país sí' };
  const { haceUnAno } = serie;
  return { ...serie, valores: serie.valores.slice(0, van), incompletos: Math.max(serie.incompletos - sobran, pais.incompletos), ...(haceUnAno && { haceUnAno: haceUnAno.slice(0, van) }) };
}

const SIN_PAIS = { falta: 'Sin la historia del país no se sabe qué semanas contar' };
/** Hasta qué semana comparar si no llegó la del país: la más temprana que cierran juntos al menos la cuarta parte de los departamentos, y nunca uno solo. No
 * la de la mayoría: en diciembre de 2026, trece de 25 traían una semana de más que todavía podía subir. */
export function sinElPais(series) {
  const van = series.filter((s) => !s.falta && seSabe(s)).map((s) => [hastaDe(cerrada(s)), s]), bastan = Math.max(2, van.length / 4);
  const [hasta] = van.map(([fin]) => fin).sort().filter((fin) => van.filter(([f]) => f === fin).length >= bastan);
  return hasta ? cerrada(van.find(([fin]) => fin === hasta)[1]) : SIN_PAIS;
}

/** La suma de varias series, período por período; {falta} si a una le falta algo o si no son de los mismos períodos: sumarlas mezclaría semanas. */
export function sumaSeries(series) {
  const [una] = series, mala = series.find((s) => s.falta);
  if (mala) return mala;
  const otra = (s) => ['desde', 'dias', 'incompletos'].some((k) => s[k] !== una[k]) || s.valores.length !== una.valores.length;
  if (series.slice(1).some(otra)) return { falta: 'No llegaron las mismas semanas de todos los que eligió' };
  const junta = (cual) => una[cual].map((_, k) => (series.some((s) => s[cual][k] === null) ? null : suma(series.map((s) => s[cual][k]))));
  const { haceUnAno, perdidas: _, ...sola } = una;
  return { ...sola, ...conPerdidas([...new Set(series.flatMap((s) => s.perdidas || []))].sort()), valores: junta('valores'), ...(series.every((s) => s.haceUnAno) && { haceUnAno: junta('haceUnAno') }) };
}

/** {corta, fuera}: la serie sin los períodos que se perdieron desde ``desde``, tampoco los del año pasado, y cuáles son. Sus fechas ya no corren seguidas: sirve
 * para sumar y para comparar, no para decir hasta cuándo llega. */
export function sinPerdidas(serie, desde) {
  const fuera = (serie.perdidas || []).filter((d) => d >= desde), { haceUnAno } = serie;
  if (!fuera.length) return { corta: serie, fuera };
  const quedan = (l) => l.filter((_, k) => !fuera.includes(sumaDias(serie.desde, k * serie.dias)));
  return { corta: { ...serie, valores: quedan(serie.valores), ...(haceUnAno && { haceUnAno: quedan(haceUnAno) }) }, fuera };
}

// --- Sus cuentas ---------------------------------------------------------------------------------------------------------------------

/** Días sin dato que se le perdonan a un promedio. A una suma, ninguno: le faltarían casos. */
const CON_DATO = 0.7;
function resume(van, promedio) {
  const con = van.filter((v) => v !== null);
  if (con.length < van.length * (promedio ? CON_DATO : 1)) return null;
  return promedio ? suma(con) / con.length : suma(con);
}
/** Los últimos períodos completos de ``semanas`` semanas, o {falta}. */
function ultimos(serie, semanas) {
  if (serie.falta) return serie;
  if (!seSabe(serie)) return SIN_SABER;
  const n = Math.round(semanas * 7 / serie.dias), van = cerrada(serie).valores.slice(-n);
  return van.length < n ? { falta: `Hacen falta ${semanas} semanas completas, y su historia trae ${Math.floor(cerrada(serie).valores.length * serie.dias / 7)}` } : { van };
}
/** Lo de las últimas ``semanas``: {valor}, o {falta}. */
export function reciente(serie, semanas) {
  const { van, falta } = ultimos(serie, semanas);
  if (falta) return { falta };
  const valor = resume(van, serie.promedio);
  return valor === null ? FALTA_UNA : { valor };
}
/** Dos tramos del mismo largo, sin los días que falten en uno de los dos: si se cayeran solo de un lado, se compararían días distintos, y los domingos
 * no son como los martes. {ahora, antes, con, de}: ``con`` de ``de`` períodos tienen dato en los dos; o {falta}. */
function dePar(ahora, antes, { promedio, dias }) {
  const van = ahora.map((_, k) => k).filter((k) => !promedio || (ahora[k] !== null && antes[k] !== null)), de = ahora.length;
  if (van.length < de * CON_DATO) return FALTA_UNA;
  const [a, b] = [ahora, antes].map((l) => resume(van.map((k) => l[k]), promedio));
  return a === null || b === null ? FALTA_UNA : { ahora: a, antes: b, con: van.length, de, dias };
}
/** {ahora, antes, con, de}: las últimas ``semanas`` y las otras tantas de antes; o {falta}. */
export function dosTramos(serie, semanas) {
  const { van, falta } = ultimos(serie, 2 * semanas);
  return falta ? { falta } : dePar(van.slice(van.length / 2), van.slice(0, van.length / 2), serie);
}
/** «, con dato en 10 de 14 días», si a los dos tramos les falta alguno. */
export const conCuantos = ({ con, de, dias }) => (con < de ? `, con dato en ${con} de ${de} ${dias === 7 ? 'semanas' : 'días'}` : '');

/** ¿Pudo haber ``minimo`` o más casos en uno de los dos tramos, y no se sabe por una semana sin número? Si las que faltan son de menos de 5 personas
 * y las otras suman poco, se sabe que no. */
const DE_POCOS = 4;
export function quizasLlega(serie, semanas, minimo) {
  const { van, falta } = ultimos(serie, 2 * semanas);
  if (falta) return true;
  const tope = (x) => suma(x.map((v) => v ?? DE_POCOS));
  return van.includes(null) && Math.max(tope(van.slice(0, van.length / 2)), tope(van.slice(van.length / 2))) >= minimo;
}

/** {ahora, antes}: las últimas ``semanas`` y las mismas del año pasado; o {falta}. */
function dosAnos(serie, semanas) {
  const ahora = reciente(serie, semanas);
  if (ahora.falta) return ahora;
  if (!serie.haceUnAno) return { falta: 'Su fuente no trae las mismas semanas del año pasado' };
  const [este, pasado] = [serie, { ...cerrada(serie), valores: cerrada(serie).haceUnAno }].map((x) => ultimos(x, semanas).van), par = dePar(este, pasado, serie);
  return par.falta ? { falta: 'Falta una de esas semanas del año pasado' } : par;
}

/** Cuánto creció, en porcentaje: {valor, ahora, antes}, o {falta}. Desde cero no hay porcentaje. */
function enPorcentaje(t) {
  if (t.falta) return t;
  return t.antes ? { ...t, valor: 100 * (t.ahora - t.antes) / t.antes } : { ...t, falta: t.ahora ? `Antes no había ninguno y ahora hay ${t.ahora}` : 'No hubo ninguno en los dos períodos' };
}

export const crecimiento = (serie, semanas) => enPorcentaje(dosTramos(serie, semanas));
/** Lo mismo contra las mismas semanas del año pasado: lo que sube y baja con la estación se compara así. */
export const contraElAno = (serie, semanas) => enPorcentaje(dosAnos(serie, semanas));

/** Lo que suma desde que empezó la temporada: {valor, periodos}, o {falta}. Cuenta también los que todavía pueden subir: ya son casos. */
export function desdeInicio(serie, inicio = TEMPORADA) {
  if (serie.falta) return serie;
  if (!seSabe(serie)) return SIN_SABER;
  if (inicioDe(serie, serie.valores.length) - ms(`${inicio}T00:00:00Z`) > UN_ANO) return { falta: 'Ya empezó otra temporada y no se actualizó desde cuándo sumar' };
  const van = serie.valores.filter((_, k) => inicioDe(serie, k) >= ms(`${inicio}T00:00:00Z`));
  if (inicioDe(serie, 0) > ms(`${inicio}T00:00:00Z`)) return { falta: 'Su historia empieza después del 1 de noviembre' };
  if (!van.length) return { falta: 'Todavía no hay ninguna semana desde el 1 de noviembre' };
  return van.includes(null) ? FALTA_UNA : { valor: suma(van), periodos: van.length };
}
