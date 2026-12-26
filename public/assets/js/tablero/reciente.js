// Qué es nuevo y qué es antecedente. «Afuera» muestra solo lo reciente; lo anterior agrava lo que viene y va en «Lo que
// viene» y al final de cada «Detalle». Funciones puras, sin HTML.
import { diaLima, horasDesde, ms } from './tiempo.js';

/** Hechos sueltos que el robot lista uno por uno: un corte de agua, un tramo cortado, una protesta. Su hora es la del hecho. */
const EVENTOS = new Set(['corte-imprevisto', 'corte-programado', 'tramo', 'protesta', 'emergencia-suministro', 'medicina-falta']);
export const esEvento = (i) => EVENTOS.has(i.familia);
/** Un hecho suelto que ya resume su conteo: todos menos las protestas. */
export const esCorte = (i) => esEvento(i) && i.familia !== 'protesta';
/** Los que se pintan de rojo por acuerdo del equipo. No es un nivel oficial, y por eso no entra en «No cuadra». */
const ROJOS = new Set(['corte-imprevisto', 'tramo', 'emergencia-suministro']);
export const esRojoPropio = (i) => ROJOS.has(i.familia);

/** El tema con que se muestra un indicador. El contrato no tiene dimensión para combustible ni para medicinas: llegan como
 * transporte y salud, y aquí se separan por su familia (que, si la fuente cayó, es el nombre de la fuente). */
const TEMA = {
  combustible: 'combustible', 'emergencia-suministro': 'combustible', 'minem-emergencias': 'combustible', 'minem-emergencia': 'combustible',
  medicinas: 'medicinas', 'medicina-falta': 'medicinas', 'contraloria-medicinas': 'medicinas', 'contraloria-faltantes': 'medicinas',
};
/** Lo registrado a mano no trae familia: lo dice su texto. */
const ESCRITO = [['combustible', /\b(?:combustibles?|gasolina|di[eé]sel|petr[oó]leo|GLP|gas natural|bal[oó]n(?:es)? de gas)\b/i],
  ['medicinas', /\b(?:medicinas?|medicamentos?|paracetamol|sueros?|vacunas?|reactivos)\b/i]];
const DE_ESCRITO = { transporte: 'combustible', alimentos: 'combustible', impacto: 'combustible', salud: 'medicinas' };
export function temaDe(i) {
  if (i.clase !== 'manual') return TEMA[i.familia] || i.dimension;
  const hallado = ESCRITO.find(([, dice]) => dice.test(i.nombre))?.[0];
  return hallado && DE_ESCRITO[i.dimension] === hallado ? hallado : i.dimension;
}

/** Días en que un dato todavía es nuevo. Las cifras de salud salen por semana cerrada, varios días después: con siete no
 * quedaría ninguna, y el INEI publica los precios por ciudad una vez al mes. El estado del ENFEN rige hasta su próximo
 * comunicado y lo anotado a mano trae su propio término. Una emergencia de suministro que lleva más de un mes abierta ya no
 * es la crisis de hoy: es el fondo sobre el que ocurre. */
const DIAS = { salud: 14, 'precios-anual': 36, 'emergencia-suministro': 30 }, DIAS_COMUN = 7;
const dias = (i) => DIAS[i.familia] ?? (esEvento(i) ? Infinity : DIAS[i.dimension] ?? DIAS_COMUN);
const conPlazoPropio = (i) => i.clase === 'manual' || i.dimension === 'enfen' || i.rango !== null;

export const esAntiguo = (i, ahora) => i.estado === 'vigente' && !conPlazoPropio(i)
  && horasDesde(i.datosHasta, ahora) > dias(i) * 24;

const porHora = (a, b) => (b.datosHasta || '').localeCompare(a.datosHasta || '');
export const eventosDe = (lista, ...familias) => lista.filter((i) => i.estado === 'vigente' && familias.includes(i.familia)).sort(porHora);

/** El orden del detalle: primero los hechos y después las cifras, siempre del día más nuevo al más antiguo; en un mismo
 * día manda ``peso``. Lo que no tiene fecha (falta el dato) va al final. */
export function ordena(lista, peso) {
  const dia = (i) => (i.datosHasta ? diaLima(ms(i.datosHasta)) : '');
  return [...lista].sort((a, b) => esEvento(b) - esEvento(a) || (esEvento(a) ? porHora(a, b) : dia(b).localeCompare(dia(a)) || peso(a, b)));
}

/** Un antecedente por línea: de cada tema, su total del país. Primero uno de cada tema; el cambio semanal no cuenta. */
export function agravantes(filas, max) {
  const porTema = filas.map((f) => f.antiguos.filter((i) => i.ambito.nivel === 'nacional' && (i.valor !== null || esEvento(i)) && !i.familia.endsWith('-cambio'))
    .sort((a, b) => (b.denominador !== null) - (a.denominador !== null)).map((i) => ({ tema: f.id, titulo: f.titulo, i })));
  const largo = Math.max(0, ...porTema.map((l) => l.length));
  return Array.from({ length: largo }, (_, k) => porTema.map((l) => l[k]).filter(Boolean)).flat().slice(0, max);
}
