// El tema de un hecho anotado a mano antes del 29 dic 2026. El formulario de entonces no ofrecía combustible, electricidad, medicinas ni
// enfermedades: lo dice su texto. Lo usan las pantallas y también la consola y el servidor, al completar un registro de antes.
/** Nombrar el combustible no basta: «Cisterna de combustible volcada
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
export function temaEscrito(dimension, hecho) {
  const texto = hecho.normalize('NFD').replace(/[\u0300-\u036f]/g, ''); // ``\w`` no incluye la «ó» de «se agotó»
  if (dimension === 'transporte' && VIA_CORTADA.test(texto) && !SIN_COMBUSTIBLE.test(texto)) return dimension;
  return ESCRITO.find(([tema, dice]) => DE_ESCRITO[dimension]?.includes(tema) && dice.test(texto))?.[0] || dimension;
}
