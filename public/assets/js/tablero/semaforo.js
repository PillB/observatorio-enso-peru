// El semáforo del equipo junto a cada número grande: qué medida es, su color en el país y en qué departamentos está peor. Solo junta lo que
// calcula gravedad.js. Va aparte del nivel oficial de cada tema: no lo cambia ni entra en la franja de avisos. El color del tema sí los junta (color-tema.js).
import { DEP_NAMES } from '../lib/departamentos.js';
import { fmtNumber } from '../lib/format.js';
import { colorDe } from './color-tema.js';
import { CORTES } from './cortes-gravedad.js';
import { comoSeVe, indicadorDe, listo, serieEn } from './formulas.js';
import { esPorDepartamento, gravedadDe, hayCorte, minimoDe } from './gravedad.js';
import { medidaDe, MEDIDAS } from './medidas.js';
import { cerrada, crecimiento, desdeInicio, hastaDe } from './serie.js';
import { deLejos } from './temas.js';
import { diaLima, fechaCorta } from './tiempo.js';

/** Los números de siempre que son una medida. Se arma con ``ya``, y así no puede decir otra cosa que el selector. */
const DE_SIEMPRE = new Map([...MEDIDAS.filter((m) => m.ya).map((m) => [m.ya, m.id]), ...['neumonias', 'diarreas', 'respiratorias'].map((id) => [id, `${id}-se`]), ['camas', 'camas-ocupacion']]);
/** Una fórmula propia no lleva color: los cortes son de cada medida, y no de lo que alguien calculó con ella. Su id («f1») no es de ninguna. */
export const medidaDelNumero = (x) => DE_SIEMPRE.get(x.id) || medidaDe(x.id)?.id || null;

const POR_NOMBRE = Object.entries(DEP_NAMES).sort(([, a], [, b]) => a.localeCompare(b, 'es'));
/** Con pocas camas, un porcentaje asusta más de lo que hay: se dice de cuántas sale. */
const POCAS = 20;
function conTamano(m, codigo, nombre, filas) {
  const de = m.tipo === 'porcentaje' ? indicadorDe(m, codigo, filas)?.denominador : null;
  return de && de < POCAS ? `${nombre} (son ${de})` : nombre;
}
/** Los departamentos en rojo, en ámbar y sin color, por nombre. Vacío si la medida o sus cortes no son por departamento. Los que quedan sin color se
 * nombran: si no, parecería que están bien. */
function porDepto(id, filas, cortes) {
  const m = medidaDe(id), son = esPorDepartamento(id, cortes) ? POR_NOMBRE.map(([codigo, nombre]) => [conTamano(m, codigo, nombre, filas), gravedadDe(id, codigo, filas, cortes)?.color]) : [];
  const los = (color) => son.filter(([, c]) => c === color).map(([nombre]) => nombre), nada = los(undefined);
  return { rojo: los('rojo'), ambar: los('ambar'), nada: nada.length < son.length ? nada : nada.slice(0, 1).map(() => 'todos los departamentos') };
}
/** Si al país le falta un dato pero hay departamentos en rojo o en ámbar, se dice: callarlo los escondería. */
const SIN_PAIS = { color: 'nada', dice: 'le falta un dato', corte: 'no se puede comparar', mejora: null, quien: 'una comparación del equipo', porque: '', ojo: null };

const hayPeores = (en) => en.rojo.length + en.ambar.length > 0;

const alDia = (x) => x.hay && !x.viejo;
/** De quién es el color, si no es del país: el departamento que el número nombra. */
const suLugar = ({ colorDe }) => (colorDe ? DEP_NAMES[colorDe] : '');
/** El semáforo de un número: lo de gravedadDe en el país y ``en``: {rojo, ambar}, con sus departamentos. ``null`` si no tiene. Que el total del país
 * no haya llegado, o esté vencido, no calla a los departamentos: gravedadDe mira en cada uno si su dato es de hoy. */
export function semaforoDe(x, filas, cortes = CORTES) {
  const id = medidaDelNumero(x);
  if (!id) return null;
  const en = porDepto(id, filas, cortes), pais = (alDia(x) && gravedadDe(id, x.colorDe || null, filas, cortes)) || (hayPeores(en) ? SIN_PAIS : null);
  return pais && { ...pais, en, enLima: medidaDe(id).sitio === '15', lugar: suLugar(x), fuente: x.quien || '', hora: x.hora || null };
}
/** Qué tan rápido va, «subió 39 % en 2 sem al 12 dic», y cuánto suma, «113.340 desde nov». Lo que suma llega hasta la semana que
 * dice su renglón. Lo que creció termina antes, porque solo mira semanas completas, y por eso lleva su propio día. Se calla si el renglón ya compara con la semana anterior, porque dos cambios en un número confunden, y si
 * antes hubo menos casos que el mínimo de su corte: el semáforo tampoco dice entonces que creció. */
const CORRE = ['dengue', 'leptospirosis', 'neumonias', 'diarreas', 'respiratorias', 'camas-dengue'];
const medidaQueCorre = (x) => (x.hay && !x.viejo && CORRE.includes(x.id) ? medidaDe(medidaDelNumero(x)) : null);
/** Sin decimales, salvo que al redondear parezca que cruza un corte que no cruza: 24,6 % en ámbar no se escribe «25 %» si el rojo empieza en 25. */
function cifraDeCambio(v, id, cortes) {
  const suyos = cortes.filter((c) => c.medida === id).flatMap((c) => [...c.rojo, ...c.ambar, ...(c.mejora || [])].flat()).filter((c) => c.mira.startsWith('crece-'));
  const pasa = (c, n) => (c.desde === undefined ? n <= c.hasta : n >= c.desde), entero = Math.sign(v) * Math.round(Math.abs(v));
  return fmtNumber(Math.abs(v), suyos.some((c) => pasa(c, entero) !== pasa(c, comoSeVe(v))) ? 1 : 0);
}
const enDosSemanas = (v, serie, id, cortes) => `${Math.round(Math.abs(v)) ? `${v < 0 ? 'bajó' : 'subió'} ${cifraDeCambio(v, id, cortes)} %` : 'sin cambio'} en 2 sem al ${fechaCorta(hastaDe(cerrada(serie)))}`;
/** Debajo de la cifra: hasta cuándo llega si ya es la suma desde noviembre; si no, cuánto va sumado. */
function loSumado(x, serie) {
  const { valor } = x.boletin && !x.desdeNov ? desdeInicio(serie) : {};
  return x.desdeNov || (Number.isFinite(valor) ? `${fmtNumber(valor)} desde nov` : '');
}
export function ritmoDe(x, filas, cortes = CORTES) {
  const m = medidaQueCorre(x);
  if (!m) return { velocidad: '', acumulado: '' };
  const serie = serieEn(m, indicadorDe(m, m.sitio || 'PE', filas), filas), t = crecimiento(serie, 2);
  return {
    velocidad: !x.cambio?.delta && Number.isFinite(t.valor) && t.antes >= minimoDe(m.id, cortes) ? enDosSemanas(t.valor, serie, m.id, cortes) : '',
    acumulado: loSumado(x, serie),
  };
}
/** Lo que tiene corte en este tema y no está en ninguno de sus números. Va a ``despues``: da color, se ve al abrir el tema y, en rojo, se nombra en la tarjeta. Sin esto
 * el color dependería de qué números eligió cada quien, y un rojo que nadie eligió no saldría en ningún lado. Uno que
 * ni siquiera vino en el documento también entra, y dice que falta: si no, un rojo cuya fila deja de llegar pasaría a verde sin avisar. */
function conLosDemas(t, filas, cortes) {
  const estan = new Set([...t.numeros, ...t.despues].map(medidaDelNumero)), faltan = cortes.map((c) => medidaDe(c.medida)).filter((m) => m?.tema === t.id && hayCorte(m.id, cortes) && !estan.has(m.id));
  return [...t.despues, ...faltan.map((m) => listo(m, filas))];
}
/** Los temas con el semáforo puesto en cada número y, con todos juntos, el color del tema (color-tema.js). */
export function conSemaforo(temas, filas, cortes = CORTES) {
  const porQue = (x) => (x.hay && !x.formula ? (hayCorte(medidaDelNumero(x), cortes) ? 'dato' : 'corte') : null);
  const pone = (x) => { const semaforo = semaforoDe(x, filas, cortes); return { ...x, semaforo, ...ritmoDe(x, filas, cortes), sinColor: semaforo ? null : porQue(x) }; };
  return temas.map((t) => { const con = { ...t, numeros: t.numeros.map(pone), despues: conLosDemas(t, filas, cortes).map(pone) }; return { ...con, color: colorDe(con, deLejos) }; });
}

/** El mismo rango que usan los avisos: con él se elige la forma y el color. */
export const RANGO = { rojo: 3, ambar: 2, verde: 0, nada: null };
const NOMBRE = { rojo: 'Rojo', ambar: 'Ámbar', verde: 'Verde', nada: 'Sin color' };
export const nombreDe = (s) => NOMBRE[s.color];
/** Cuántos departamentos están en rojo, solo si están peor que el país: su color no puede esconderlos. */
export function peorAdentro({ color, en }) {
  const n = en.rojo.length;
  return color !== 'rojo' ? n : 0;
}
const lista = (titulo, l) => l.length > 0 && [titulo, l.join(', ')];
/** Todo lo que hay que saber del color, para su explicación y su ventana: [título, texto]. */
export const lineasDe = (s) => [
  [`${nombreDe(s)}${s.lugar ? ` en ${s.lugar}` : s.enLima ? '' : ' en el país'}`, `${s.dice}${s.parcial ? '. Falta un dato: podría ser rojo' : ''}`],
  [{ rojo: 'Corte para el rojo', ambar: 'Corte para el ámbar' }[s.color] || 'Corte', `${s.corte}. Es ${s.quien}, no un aviso oficial.`],
  ['Dato', s.fuente && `${s.fuente}${s.hora ? `, hasta el ${fechaCorta(diaLima(Date.parse(s.hora)))}` : ''}.`],
  ['Ojo', s.ojo],
  ['Mejora', s.mejora && `llegó a su corte de mejora: ${s.mejora}`],
  lista('En rojo', s.en.rojo), lista('En ámbar', s.en.ambar), lista('Sin color, porque falta un dato', s.en.nada),
].filter((l) => l && l[1]);
