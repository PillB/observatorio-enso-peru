// Qué es nuevo y qué es antecedente. «Afuera» muestra solo lo reciente; lo anterior agrava lo que viene y va en «Lo que
// viene» y al final de cada «Detalle». Funciones puras, sin HTML.
import { diaLima, horasDesde, ms } from './tiempo.js';

/** Hechos sueltos que el robot lista uno por uno: un corte de agua, un tramo cortado, una protesta. Su hora es la del hecho. */
const EVENTOS = new Set(['corte-imprevisto', 'corte-programado', 'tramo', 'protesta']);
export const esEvento = (i) => EVENTOS.has(i.familia);
/** Un corte de agua o de vía suelto: su conteo ya lo resume. */
export const esCorte = (i) => esEvento(i) && i.familia !== 'protesta';
/** Los que se pintan de rojo por acuerdo del equipo. No es un nivel oficial, y por eso no entra en «No cuadra». */
export const esRojoPropio = (i) => i.familia === 'corte-imprevisto' || i.familia === 'tramo';

/** Días en que un dato todavía es nuevo. El boletín de salud sale 10 a 12 días después de cerrar su semana, así que lo
 * normal es verlo con hasta 19: tiene el mismo plazo que su fuente (``ext_boletines.MAX_HORAS``). El estado del ENFEN rige hasta su próximo comunicado y lo anotado a mano trae su propio término. */
const DIAS = { salud: 21 }, DIAS_COMUN = 7;
const conPlazoPropio = (i) => i.clase === 'manual' || i.dimension === 'enfen' || esEvento(i) || i.rango !== null;

export const esAntiguo = (i, ahora) => i.estado === 'vigente' && !conPlazoPropio(i)
  && horasDesde(i.datosHasta, ahora) > (DIAS[i.dimension] ?? DIAS_COMUN) * 24;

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
  const porTema = filas.map((f) => f.antiguos.filter((i) => i.ambito.nivel === 'nacional' && i.valor !== null && !i.familia.endsWith('-cambio'))
    .sort((a, b) => (b.denominador !== null) - (a.denominador !== null)).map((i) => ({ tema: f.id, titulo: f.titulo, i })));
  const largo = Math.max(0, ...porTema.map((l) => l.length));
  return Array.from({ length: largo }, (_, k) => porTema.map((l) => l[k]).filter(Boolean)).flat().slice(0, max);
}
