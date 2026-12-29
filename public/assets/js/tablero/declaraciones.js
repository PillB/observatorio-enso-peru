// Lo que dijo una autoridad, según el titular de un medio. Va aparte: no es un dato comprobado, no lleva nivel y no entra en
// ningún conteo, titular ni color de «Afuera». Funciones puras.
import { horasDesde } from './tiempo.js';

/** También el hueco que deja su fuente si no se pudo leer («declaraciones:PE»). */
export const esDeclaracion = (i) => /^declaracion(?:es)?:/.test(i.id);

/** Con más de tres días, o con el robot callado un día, ya no se muestra como lo que se dice hoy. */
const HORAS = 72, HORAS_SIN_ROBOT = 24;
/** Las vías y evacuaciones no se muestran: la regla no se ha medido en ellas con titulares que no conocía (T310). */
const MEDIDOS = ['emergencia', 'cifras'];
/** ``_declaracion`` en ext_sitio.py lo escribe siempre igual: ««titular» (medio). Autoridad: quién». */
const TEXTO = /^«(.+)» \((.*)\)\. Autoridad: (.+)$/s;

function deUna(i) {
  const m = TEXTO.exec(i.nombre);
  return m && { id: i.id, quien: m[3], titular: m[1], medio: m[2], tema: i.unidad, lugar: i.ambito, hora: i.datosHasta, enlace: i.enlace };
}

/** ``[{ quien, titular, medio, tema, lugar, hora, enlace }]``, la más nueva primero. ``hora`` es la de la nota, no la de la
 * declaración. ``tema``: cifras o emergencia. */
export function declaracionesDe({ externo }, ahora) {
  if (!externo || horasDesde(externo.generadoEn, ahora) > HORAS_SIN_ROBOT) return [];
  return externo.indicadores.filter((i) => esDeclaracion(i) && MEDIDOS.includes(i.unidad) && i.estado === 'vigente' && horasDesde(i.datosHasta, ahora) <= HORAS)
    .map(deUna).filter(Boolean).sort((a, b) => b.hora.localeCompare(a.hora));
}
