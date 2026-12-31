// Cómo se dice un número y cómo se dice que cambió. Funciones puras, sin HTML.
import { fmtNumber, NUM_LOCALE } from '../lib/format.js';
import { esFeriado } from './feriados.js';
import { DIA, diaLima, HORA, MES, ms, reloj, sumaDias } from './tiempo.js';

/** La palabra que acompaña siempre al color. */
export const PALABRA = ['Sin aviso', 'Amarillo', 'Naranja', 'Rojo'];

const UNO = {
  estaciones: 'estación', distritos: 'distrito', cortes: 'corte', conflictos: 'conflicto', personas: 'persona', casos: 'caso', episodios: 'episodio', notas: 'nota', tramos: 'tramo',
  'tramos afectados': 'tramo afectado', establecimientos: 'establecimiento', servicios: 'servicio', 'centros poblados': 'centro poblado', camas: 'cama', toneladas: 'tonelada',
};
/** Con un 1 delante, lo que cuenta va en singular: «1 corte de agua», no «1 cortes de agua». */
const EN_UNO = [[/^cortes de agua imprevistos/, 'corte de agua imprevisto'], [/^tramos de vía cerrados/, 'tramo de vía cerrado'], [/^tramos dañados/, 'tramo dañado'], [/^vías dañadas/, 'vía dañada'], [/^vías cerradas/, 'vía cerrada'], [/^provincias/, 'provincia'],
  [/^departamentos/, 'departamento'], [/^lugares/, 'lugar'], [/^sitios/, 'sitio'], [/^(estaciones|distritos|cortes|casos|episodios|camas|personas)(?= |$)/, (x) => UNO[x]]];
export const enUno = ({ grande }, texto) => (grande === '1' ? EN_UNO.reduce((t, [varios, uno]) => t.replace(varios, uno), texto) : texto);
/** Un precio va con sus céntimos y la moneda delante: «S/ 4,25», no «4,3 S/». */
const SOLES = 'S/';
export const enSoles = (v) => `${SOLES} ${v.toLocaleString(NUM_LOCALE, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
function conUnidad(v, unidad) {
  if (unidad === SOLES) return enSoles(v);
  if (!unidad || unidad === 'nivel') return fmtNumber(v, 1);
  return `${fmtNumber(v, 1)} ${unidad === 'm3/s' ? 'm³/s' : (v === 1 && UNO[unidad]) || unidad}`;
}

// --- Una comparación en % ------------------------------------------------------------------------------------------

/** Las familias «…-cambio» traen un porcentaje contra otro periodo: «Ingreso de papa frente a los cuatro lunes anteriores». */
const esCambio = (i) => Boolean(i.familia?.endsWith('-cambio')) && i.unidad === '%';
const contra = (i) => /^(.+?),? frente a(l)? (.+)$/.exec(i.nombre) || [];

/** «38 % más que los cuatro lunes anteriores», «7,9 % menos que…» o «igual que…»: el signo solo no se lee. */
export function frenteA(v, con) {
  const que = con ? ` que ${con}` : '';
  return v === 0 ? `igual${que}` : `${fmtNumber(Math.abs(v), 1)} % ${v > 0 ? 'más' : 'menos'}${que}`;
}

/** El nombre de un indicador, sin la comparación que ya dice su cifra. */
export const nombreDe = (i) => (esCambio(i) && i.valor !== null && contra(i)[1]) || i.nombre;

/** Qué es la parte y qué es el total. «20 de 26 cortes en curso» se leía como 20 en curso, y en curso están los 26. */
const PARTE = { 'agua-imprevistos': ['imprevisto', 'imprevistos', 'en curso'], vias: ['cerrado', 'cerrados', 'afectados'] };
function deParte(i) {
  const [uno, varios, total] = PARTE[i.familia] || [];
  return total && i.denominador ? `${fmtNumber(i.valor)} ${i.valor === 1 ? uno : varios} de ${fmtNumber(i.denominador)} ${total}` : '';
}

/** «6 de 24 estaciones», «1 180 m³/s» o «38 % más que…»; vacío si no hay número o el número es el propio nivel. */
export function cifra(i) {
  if (i.valor === null || i.unidad === 'nivel') return '';
  if (i.porCompletar) return 'puede subir: faltan registros';
  if (esCambio(i)) { const [, , al, con] = contra(i); return frenteA(i.valor, con && `${al ? 'el ' : ''}${con}`); }
  return deParte(i) || (i.denominador === null ? conUnidad(i.valor, i.unidad) : `${fmtNumber(i.valor, 1)} de ${conUnidad(i.denominador, i.unidad)}`);
}

// --- Contra lo de antes --------------------------------------------------------------------------------------------

const HORAS_DEL_DIA = 24, OTRA_HORA = 3;
/** Los cortes de agua suben y bajan cada día: con los de las 06:18 al lado de los de las 16:08, 25 contra 13 parecía que empeoró, y ayer a esa hora también había unos 25. */
const PORDIA = ['agua-cortes', 'agua-imprevistos'];
function aOtraHora(i) {
  if (!PORDIA.includes(i.familia)) return '';
  const lejos = Math.abs(ms(i.datosHasta) - ms(i.anterior.datosHasta)) / HORA % HORAS_DEL_DIA;
  return Math.min(lejos, HORAS_DEL_DIA - lejos) > OTRA_HORA ? ` a las ${reloj(i.anterior.datosHasta)}, a otra hora del día` : '';
}
/** De cuándo es el dato anterior, contado en días de Lima. Vacío si es la misma lectura: ahí no hubo cambio que contar.
 * «Ayer» solo si el dato es de hoy: junto a uno del martes, «desde ayer» diría el miércoles. */
export function antesDe(i, ahora) {
  const dia = diaLima(ms(i.datosHasta)), dias = Math.round((ms(`${dia}T00:00:00Z`) - ms(`${diaLima(ms(i.anterior.datosHasta))}T00:00:00Z`)) / DIA);
  if (dias <= 0) return '';
  if (dias === 7) return 'la semana anterior';
  if (dia === diaLima(ahora)) return dias === 1 ? `ayer${aOtraHora(i)}` : `hace ${dias} días`;
  return dias === 1 ? 'el día anterior' : `${dias} días antes`;
}

/** «faltan 31 reportes»: una cuenta del COEN a la que le falta leer parte lo dice en su nombre (ext_coen.py). Sin decirlo, 64 después de 90 parece que bajó. */
export const leFaltan = (i) => /^Al menos \((faltan? \d+ reportes?)\b/.exec(i.nombre)?.[1] || '';

const SEMANA = 7;
/** Las camas, contra el mismo día de la semana anterior: domingos y feriados declaran menos hospitales, y contra ayer un domingo parecería que se
 * acaban. Ese día se busca por su fecha en la historia diaria, que puede llegar solo hasta ayer; si no está, no se compara. */
export const deCamas = (i) => Boolean(i.familia?.startsWith('camas-'));
/** Con el total de camas de los dos días, cambia la parte y no la cuenta: el 30 de diciembre de 2026 había 688 camas libres menos que una semana antes porque
 * informaron 51 hospitales menos; de cada cien, las libres pasaron de 28 a 27. */
function enParte(i, antes, k) {
  const total = i.serie.totales?.[k];
  if (!total || !i.denominador) return { delta: i.valor - antes };
  const [era, es] = [antes / total, i.valor / i.denominador].map((x) => Math.round(x * 1000) / 10);
  return { delta: Math.round((es - era) * 10) / 10, unidad: ` puntos, de ${fmtNumber(era, 1)} % a ${fmtNumber(es, 1)} %,`, corta: ' puntos' };
}
export function mismoDia(i, subirEsPeor) {
  const { desde, dias, valores } = i.serie || {};
  if (dias !== 1 || !i.datosHasta) return null;
  const dia = diaLima(ms(i.datosHasta)), entonces = sumaDias(dia, -SEMANA), k = Math.round((ms(`${entonces}T00:00:00Z`) - ms(`${desde}T00:00:00Z`)) / DIA), antes = valores[k] ?? null;
  if (antes === null || i.valor === null) return null;
  const feriado = [dia, entonces].some(esFeriado); // ese día declaran menos hospitales
  return { ...enParte(i, antes, k), i, feriado, frente: `el mismo día de la semana anterior${feriado ? ' (hubo feriado)' : ''}`, subirEsPeor };
}
/** El cambio de una cifra contra el corte anterior, con la palabra que corresponde a su fecha. */
export function cambio(i, ahora) {
  if (deCamas(i)) return deUnaSemana(mismoDia(i, true));
  if (!i.anterior || i.valor === null || i.unidad === 'nivel' || esCambio(i)) return '';
  const d = i.valor - i.anterior.valor, antes = antesDe(i, ahora);
  if (!antes) return '';
  return d === 0 ? `igual que ${antes}` : `${d > 0 ? '▲' : '▼'} ${i.unidad === SOLES ? conUnidad(Math.abs(d), SOLES) : fmtNumber(Math.abs(d), 1)} desde ${antes}`;
}

function deUnaSemana(c) {
  if (!c) return '';
  const desde = `hace una semana${c.feriado ? ' (hubo feriado)' : ''}`;
  return c.delta === 0 ? `igual que ${desde}` : `${c.delta > 0 ? '▲' : '▼'} ${fmtNumber(Math.abs(c.delta), 1)}${c.corta || ''} desde ${desde}`;
}

/** Cuánto cambió un número grande: hacia dónde va, si eso es peor y con qué se compara. ``null`` sin una lectura anterior distinta:
 * entonces no va ninguna marca, porque «sin cambio» sería inventarlo. */
export function giro(c, ahora) {
  const frente = c && (c.frente || antesDe(c.i, ahora));
  if (!frente) return null;
  const contra = `frente a ${frente}`.replace(/^frente a el /, 'frente al ');
  if (c.delta === 0) return { signo: '–', tono: 'igual', dice: `Sin cambio ${contra}` };
  const sube = c.delta > 0, dice = `${sube ? 'Subió' : 'Bajó'} ${fmtNumber(Math.abs(c.delta), 1)}${c.unidad || ''} ${contra}`;
  return { signo: sube ? '▲' : '▼', ...conVeredicto(dice, sube === c.subirEsPeor, frente) };
}
/** Si es peor o mejor. Contra otra hora del día no se dice. */
function conVeredicto(dice, peor, frente) {
  if (frente.includes('otra hora')) return { tono: 'igual', dice };
  return peor ? { tono: 'peor', dice: `${dice}: empeoró` } : { tono: 'mejor', dice: `${dice}: mejoró` };
}

/** Lo que sale de un modelo lo dice, salvo que la frase ya lo diga. */
export const deModelo = (dice, es) => (es && !dice.includes('modelo') ? `${dice} (modelo)` : dice);

/** Cuentan lugares en aviso y llevan el nivel del peor: con cero lugares, ese día no había nivel; con más, no se sabe cuál. */
const CUENTAN = ['quebradas-distritos', 'rio-umbral'];

/** El nivel que tenía en el corte anterior, o null si no se sabe. Los avisos del SENAMHI van de 1 a 4 y las estaciones, de
 * −1 a 3 (docs/tablero/externo.md). */
export function rangoAntes(i) {
  if (!i.anterior || i.rango === null) return null;
  if (i.unidad === 'nivel') return Math.min(3, Math.max(0, i.anterior.valor - (i.clase === 'aviso' ? 1 : 0)));
  return CUENTAN.includes(i.familia) && i.anterior.valor === 0 ? 0 : null;
}

const nivelDicho = (rango, i) => (rango ? PALABRA[rango].toLowerCase() : i.clase === 'aviso' ? 'sin aviso' : 'bajo su umbral');

/** Cómo estaban antes estos lugares, que hoy comparten nivel: {texto, nuevo}. ``nuevo``: todos los que se sabe estaban más
 * bajo. Si solo subieron algunos, dice cuáles; ``nombra`` da sus nombres. */
export function cambioNivel(lista, ahora, nombra) {
  const antes = lista.map((i) => ({ i, a: rangoAntes(i) })).filter((x) => x.a !== null && antesDe(x.i, ahora));
  const suben = antes.filter((x) => x.a < x.i.rango), bajan = antes.filter((x) => x.a > x.i.rango);
  const son = suben.length ? suben : bajan;
  if (!son.length) return { texto: '', nuevo: false };
  const todos = son.length === antes.length;
  if (suben.length && !todos) return { texto: `▲ nuevo en ${nombra(suben.map((x) => x.i))}`, nuevo: false };
  const [alto] = [...son].sort((x, y) => y.a - x.a);
  return { texto: `${suben.length ? '▲' : '▼'} ${antesDe(alto.i, ahora)}: ${nivelDicho(alto.a, alto.i)}${todos ? '' : ` en ${nombra(son.map((x) => x.i))}`}`, nuevo: suben.length > 0 };
}

// --- El periodo de un reporte --------------------------------------------------------------------------------------

/** La semana que dice un nombre, «… del 29/11 al 05/12» → «del 29 nov al 5 dic»; vacío si no la dice. */
export function semanaDe(nombre) {
  const m = /del (\d\d)\/(\d\d) al (\d\d)\/(\d\d)/.exec(nombre);
  if (!m) return '';
  const [d1, m1, d2, m2] = m.slice(1).map(Number);
  return `del ${d1}${m1 === m2 ? '' : ` ${MES[m1 - 1]}`} al ${d2} ${MES[m2 - 1]}`;
}

/** El mes que cierra un reporte mensual, «Conflictos sociales, noviembre de 2026» → «noviembre de 2026» y «…, a noviembre» → «a noviembre»; vacío si no lo dice. */
export const mesDe = (nombre) => /, ((?:a )?(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|setiembre|septiembre|octubre|noviembre|diciembre)(?: de \d{4})?)$/.exec(nombre)?.[1] || '';

/** ¿Terminó hace tan poco que le siguen llegando casos? El dengue y la leptospirosis se notifican caso por caso: a los 9 días de cerrar una
 * semana falta cerca de una décima parte, y a los 14, una quincuagésima (docs/tablero/dengue.md). ``hasta``: el corte de la fuente. */
const SE_COMPLETA = 14 * 864e5;
export function todaviaSube(nombre, hasta) {
  const m = / al (\d\d)\/(\d\d)/.exec(nombre), corte = Date.parse(hasta);
  if (!m || !Number.isFinite(corte)) return false;
  const anio = new Date(corte).getUTCFullYear(), fin = [anio, anio - 1].map((a) => Date.UTC(a, m[2] - 1, m[1])).find((t) => t <= corte);
  return corte - fin < SE_COMPLETA;
}

/** Una cifra que nunca pasa del tramo en que se pinta: 49,6 se dice 49, y no 50. Lo que no es cero no se dice cero. */
export function sinSubir(v, decimales = v < 10 ? 1 : 0) {
  const k = 10 ** decimales, x = Math.floor(v * k + 1e-9) / k;
  return v > 0 && x === 0 ? `menos de ${fmtNumber(1 / k, decimales)}` : fmtNumber(x, decimales);
}

/** Un porcentaje de camas ocupadas, con redondeo normal: hacia abajo mostraba menos presión de la que hay. Si queda una libre no dice 100, y si hay una ocupada no dice 0. */
export const ocupadas = (v) => `${v > 0 && v < 100 ? Math.min(99, Math.max(1, Math.round(v))) : v} %`;

/** Un boletín por semana o por mes: su hora no es la de lo que cuenta, sino hasta dónde llega la edición. */
export const deBoletin = (i) => i.clase === 'reporte' && ['salud', 'social'].includes(i.dimension);

/** Con menos de 5 personas el número se reserva. Se pinta como si fuera una: es lo menos que puede ser, y no es «sin dato». */
export const sonPocos = (i) => i.valor === null && /^Menos de 5 personas/.test(i.motivo || '');
/** Más camas libres que camas, o una cantidad negativa, es un dato mal escrito: no da un porcentaje, ni mucho menos un verde. */
export const camasOcupadas = (libres, todas) => (Number.isFinite(libres) && todas > 0 && libres >= 0 && libres <= todas ? (1 - libres / todas) * 100 : null);
