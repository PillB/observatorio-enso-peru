// Qué es nuevo y qué es antecedente. «Frente externo» muestra solo lo reciente; lo anterior agrava lo que viene y va en «Lo que
// viene» y al final de cada «Detalle». Funciones puras, sin HTML.
import { comoSeVe } from './cifras.js';
import { CORTES as SEMAFORO } from './cortes-gravedad.js';
import { temaEscrito } from './tema-escrito.js';
import { diaLima, horasDesde, ms } from './tiempo.js';

/** Hechos sueltos que el robot lista uno por uno: un corte de agua, un tramo cerrado o restringido, una protesta. Su hora es la del hecho. */
const EVENTOS = new Set(['agua-nota', 'corte-imprevisto', 'corte-programado', 'corte-desague', 'corte-anunciado', 'cortes-anunciados', 'tramo', 'via-limitada', 'via-demora', 'protesta', 'emergencia-suministro', 'emergencia-anunciada', 'medicina-falta', 'ayuda-alimento', 'luz-sin-retorno', 'luz-otro']);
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
/** El Chira en Sullana lleva el color de su corte provisional, el mismo de cortes-gravedad.js. Por debajo no dice nada: no se sabe que esté bien. */
const CHIRA = SEMAFORO.find((c) => c.medida === 'caudal-sullana'), desde = ([[{ desde: v }]]) => v;
const deCorteChira = (v) => (v >= desde(CHIRA.rojo) ? 3 : v >= desde(CHIRA.ambar) ? 2 : 0);
/** Con un decimal, como se lee y como lo compara el semáforo (gravedad.js): si no, 2499,95 iría en rojo arriba y en naranja aquí. */
const deChira = (i) => (i.familia !== 'caudal-maximo' || i.ambito.codigo !== 'PECHP-SULLANA' || i.valor === null ? 0 : deCorteChira(comoSeVe(i.valor)));
export const colorPropio = (i) => deCorte(i) ?? (conHoras(i) ? 0 : COLOR[i.familia] ?? deChira(i));
/** Un corte del que falta la densidad, o uno programado sin horas: ni verde ni rojo. */
export const sinColor = (i) => colorPropio(i) === 0 && deCorte(i) === undefined;
/** Su color sale de un corte que el equipo aceptó con pocos datos. */
export const esProvisional = (i) => i.estado === 'vigente' && deChira(i) > 0;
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
/** Lo registrado a mano no trae familia: quien lo anota elige el tema y se respeta (``temaElegido``); en lo de antes, lo dice su texto. */
export function temaDe(i) {
  if (i.clase !== 'manual') return TEMA[i.familia] || (DE_CONTAGIO.test(i.familia) ? 'enfermedades' : i.dimension);
  return i.temaElegido ? i.dimension : temaEscrito(i.dimension, i.nombre);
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
