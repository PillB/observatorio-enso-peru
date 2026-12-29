// Qué es nuevo y qué es antecedente. «Frente externo» muestra solo lo reciente; lo anterior agrava lo que viene y va en «Lo que
// viene» y al final de cada «Detalle». Funciones puras, sin HTML.
import { diaLima, horasDesde, ms } from './tiempo.js';

/** Hechos sueltos que el robot lista uno por uno: un corte de agua, un tramo cerrado o restringido, una protesta. Su hora es la del hecho. */
const EVENTOS = new Set(['corte-imprevisto', 'corte-programado', 'corte-desague', 'corte-anunciado', 'cortes-anunciados', 'tramo', 'via-limitada', 'via-demora', 'protesta', 'emergencia-suministro', 'emergencia-anunciada', 'medicina-falta', 'ayuda-alimento', 'luz-sin-retorno', 'luz-otro']);
export const esEvento = (i) => EVENTOS.has(i.familia);
/** Un hecho suelto que ya resume su conteo: todos menos las protestas. */
export const esCorte = (i) => esEvento(i) && i.familia !== 'protesta';
/** Los que llevan color por acuerdo del equipo. No es un nivel oficial, y por eso no entra en «No cuadra». Una vía cerrada va
 * en rojo; si se pasa por un carril, por horas o por un puente dañado, en naranja; si solo demora, en amarillo. */
const COLOR = { 'corte-imprevisto': 3, tramo: 3, 'emergencia-suministro': 3, 'via-limitada': 2, 'luz-sin-retorno': 2, 'via-demora': 1 };
/** Un corte de agua lleva el color de sus horas seguidas, y uno de luz aún sin retorno, el que le da el robot (``ext_luz.color``). Mientras no se conozcan, uno imprevisto va en rojo. */
const POR_HORAS = { verde: 0, amarillo: 1, naranja: 2, rojo: 3 };
const CORTES = new Set(['corte-imprevisto', 'corte-programado', 'corte-anunciado', 'luz-sin-retorno']);
const deCorte = (i) => (CORTES.has(i.familia) ? POR_HORAS[i.nivel?.original] : undefined);
/** Se saben sus horas, que no pasan de 8, y falta la densidad de su distrito: el robot lo da «sin densidad», y no lleva color. */
const conHoras = (i) => CORTES.has(i.familia) && Boolean(i.nivel);
export const colorPropio = (i) => deCorte(i) ?? (conHoras(i) ? 0 : COLOR[i.familia] ?? 0);
/** Un corte del que falta la densidad, o uno programado sin horas: ni verde ni rojo. */
export const sinColor = (i) => colorPropio(i) === 0 && deCorte(i) === undefined;
export const esRojoPropio = (i) => colorPropio(i) === 3;

/** El tema con que se muestra un indicador. El contrato no tiene dimensión para combustible, luz, lagunas, medicinas ni enfermedades:
 * llegan como transporte, ríos y salud, y aquí se separan por su familia (que, si la fuente cayó, es el nombre de la fuente). */
const TEMA = {
  combustible: 'combustible', 'emergencia-suministro': 'combustible', 'emergencia-anunciada': 'combustible', 'minem-emergencias': 'combustible', 'minem-emergencia': 'combustible',
  medicinas: 'medicinas', 'medicina-falta': 'medicinas', 'contraloria-medicinas': 'medicinas', 'contraloria-faltantes': 'medicinas',
  laguna: 'lagunas', 'inaigem-lagunas': 'lagunas',
  'inundado-ha': 'rios', 'copernicus-inundado': 'rios', // llega como impacto: lo ya inundado no es un nivel del río, y que falte no deja a una sede sin su aviso
  'luz-cortes': 'luz', 'luz-abiertos': 'luz', 'luz-sin-retorno': 'luz', 'luz-otro': 'luz', 'osinergmin-luz': 'luz', 'osinergmin-cortes': 'luz',
};
/** Las enfermedades que sube el agua sucia o el hacinamiento van en «Enfermedades»; el dengue, en «Salud», como lo pidió el dueño. */
const DE_CONTAGIO = /^(?:cdc-)?(?:diarreas|respiratorias|leptospirosis)\b/;
/** Lo registrado a mano no trae familia. Desde el 29 dic 2026 quien lo anota elige entre todos los temas, y se respeta (``temaElegido``); en lo de antes, lo dice su texto. Nombrar el combustible no basta: «Cisterna de combustible volcada
 * bloquea la Panamericana» es de transporte. Tiene que decir que falta, y entre la falta y el producto solo caben PUENTE. */
const PRODUCTO = '(?:combustibles?|gasolinas?|gasohol|di[eé]sel|petr[oó]leo|GLP|GNV|gas)';
const FALTA = '(?:sin|faltan?|escas\\w*|desabastec\\w*|agot\\w*|racion\\w*|colas?|cort\\w*|no (?:hay|llegan?|queda|tienen?|venden?))';
const PUENTE = '(?:de|del|el|la|los|en|por|para|comprar|stock|suministro|abastecimiento|venta|reservas?|reparto|balon(?:es)?|bal[oó]n)';
const SE_ACABA = '(?:agot\\w*|escas\\w*|racion\\w*|restring\\w*|interrump\\w*|no (?:llega|alcanza)n?)';
const SIN_COMBUSTIBLE = new RegExp(`\\b${FALTA}\\s+(?:${PUENTE}\\s+)*${PRODUCTO}\\b|\\b${PRODUCTO}(?:\\s+natural)?\\s+(?:se\\s+)?${SE_ACABA}`, 'i');
const ESCRITO = [['combustible', SIN_COMBUSTIBLE],
  ['medicinas', /\b(?:medicinas?|medicamentos?|paracetamol|sueros?|vacunas?|reactivos)\b/i],
  ['luz', /\b(?:sin|cortes? de|falta de) (?:la )?(?:luz|energia|electricidad|fluido electrico)\b|\bapagon(?:es)?\b/i],
  ['enfermedades', /\b(?:diarreas?|leptospirosis|neumon[ií]as?|c[oó]lera|respiratori[ao]s?)\b/i]];
/** «Huaico bloquea la Carretera Central y deja sin luz a Matucana» es primero una vía cerrada: sin esto saldría de Transporte y del titular. */
const VIA = '(?:vias?|carreteras?|puentes?(?! piedra)|autopistas?|panamericana|pistas?)', CORTADA = '(?:bloque|cierr|cerrad|cortad|interrump|restring|derrumb|colaps|cay|caid|destru)\\w*';
const VIA_CORTADA = new RegExp(`\\b${CORTADA}.*\\b${VIA}\\b|\\b${VIA}\\b.*\\b${CORTADA}`, 'i');
const DE_ESCRITO = { transporte: ['combustible', 'luz'], alimentos: ['combustible'], salud: ['medicinas', 'enfermedades'] };
export function temaDe(i) {
  if (i.clase !== 'manual') return TEMA[i.familia] || (DE_CONTAGIO.test(i.familia) ? 'enfermedades' : i.dimension);
  if (i.temaElegido) return i.dimension;
  const texto = i.nombre.normalize('NFD').replace(/[\u0300-\u036f]/g, ''); // ``\w`` no incluye la «ó» de «se agotó»
  if (i.dimension === 'transporte' && VIA_CORTADA.test(texto) && !SIN_COMBUSTIBLE.test(texto)) return i.dimension;
  return ESCRITO.find(([tema, dice]) => DE_ESCRITO[i.dimension]?.includes(tema) && dice.test(texto))?.[0] || i.dimension;
}

/** Una protesta ligada a la emergencia: su título nombra el agua, las lluvias, una vía, el combustible, los alimentos o las
 * medicinas. «Agua Blanca» y «Puente Piedra» son lugares. Las demás se dicen aparte, no en «Crisis activa». */
const LIGADA = [/\bagua\b(?! (?:blanca|dulce|salada|buena|verde))|desag[uü]e|alcantarillado/i,
  /\blluvias?\b|huaicos?|inundaci|desborde|damnificad|fen[oó]meno (?:de )?el ni[nñ]o/i,
  /bloque(?:o|an|ad)|carreteras?\b|\bv[ií]as?\b|panamericana|interoce[aá]nic|transportistas/i,
  /combustible|gasolina|di[eé]sel|\bGLP\b|\bgas\b/i, /aliment|v[ií]veres|ollas? comun|canasta|saqueo/i, /medicina|medicamento/i];
export const ligada = (i) => LIGADA.some((dice) => dice.test(i.nombre));

/** Días en que un dato todavía es nuevo. El boletín de salud sale 10 a 12 días después de cerrar su semana, así que lo
 * normal es verlo con hasta 19: tiene el plazo de su fuente (``ext_boletines.MAX_HORAS``). El INEI publica los precios por ciudad una vez al mes. El estado del ENFEN rige hasta su próximo
 * comunicado y lo anotado a mano trae su propio término. Una emergencia de suministro que lleva más de un mes abierta ya no
 * es la crisis de hoy: es el fondo sobre el que ocurre. Lo mismo una vía restringida hace más de una semana; una cerrada, no. */
const DIAS = { salud: 21, 'precios-anual': 36, 'emergencia-suministro': 30, 'via-limitada': 7, 'via-demora': 7 }, DIAS_COMUN = 7;
const dias = (i) => DIAS[i.familia] ?? (esEvento(i) ? Infinity : DIAS[i.dimension] ?? DIAS_COMUN);
const conPlazoPropio = (i) => i.clase === 'manual' || i.dimension === 'enfen' || i.rango !== null;

export const esAntiguo = (i, ahora) => i.estado === 'vigente' && !conPlazoPropio(i)
  && horasDesde(i.datosHasta, ahora) > dias(i) * 24;

const porHora = (a, b) => (b.datosHasta || '').localeCompare(a.datosHasta || '');
export const eventosDe = (lista, ...familias) => lista.filter((i) => i.estado === 'vigente' && familias.includes(i.familia)).sort(porHora);

/** Entre las vías, la cerrada va antes que la restringida aunque sea de otro día. En los demás temas manda la fecha. */
const cierre = (i) => (i.dimension === 'transporte' && i.familia !== 'emergencia-suministro' ? colorPropio(i) : 0);

/** El orden del detalle: primero los hechos y después las cifras, siempre del día más nuevo al más antiguo; en un mismo
 * día manda ``peso``. Lo que no tiene fecha (falta el dato) va al final. */
export function ordena(lista, peso) {
  const dia = (i) => (i.datosHasta ? diaLima(ms(i.datosHasta)) : '');
  return [...lista].sort((a, b) => esEvento(b) - esEvento(a) || (esEvento(a) ? cierre(b) - cierre(a) || porHora(a, b) : dia(b).localeCompare(dia(a)) || peso(a, b)));
}

/** Un antecedente por línea: de cada tema, su total del país. Primero uno de cada tema; el cambio semanal no cuenta. */
export function agravantes(filas, max) {
  const porTema = filas.map((f) => f.antiguos.filter((i) => i.ambito.nivel === 'nacional' && (i.valor !== null || esEvento(i)) && !i.familia.endsWith('-cambio'))
    .sort((a, b) => (b.denominador !== null) - (a.denominador !== null)).map((i) => ({ tema: f.id, titulo: f.titulo, i })));
  const largo = Math.max(0, ...porTema.map((l) => l.length));
  return Array.from({ length: largo }, (_, k) => porTema.map((l) => l[k]).filter(Boolean)).flat().slice(0, max);
}
