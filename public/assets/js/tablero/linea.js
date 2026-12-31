// La línea corta de una tarjeta. Cada número lleva tres cosas: la cifra, su nombre y de qué periodo es. La fuente, el corte, las fechas exactas, lo que cambió y las
// aclaraciones salen en su «i». Se quedan en la tarjeta solo las que cambian lo que la cifra quiere decir: que falta, que está atrasada o que es un mínimo.
import { diaLima, fechaCorta } from './tiempo.js';

const DESDE_NOV = 'desde el 1 de noviembre';
const PERIODO = { temporada: DESDE_NOV, mes: 'en las últimas 4 semanas', semana: 'en la última semana' };
/** Los que dicen cómo está algo ahora, o que suman un plazo fijo: el periodo elegido no los cambia. */
const FIJO = { rios: 'Ahora', lluvia: 'Aviso vigente', agua: 'En curso', luz: 'En 24 horas', transporte: 'Cerrados ahora', 'camas-pais': 'Ahora', uviclin: 'Ahora', 'camas-dengue': 'Ahora', medicinas: 'En los últimos 30 días', 'huaicos-vias': 'al menos, esta semana o aún cerrados' };
const mayuscula = (t) => `${t[0].toUpperCase()}${t.slice(1)}`;
const al = (iso) => (iso ? ` al ${fechaCorta(diaLima(Date.parse(iso)))}` : '');
/** Lo que dejó de llegar hace dos días o más no puede pasar por completo. */
const hastaDonde = ({ atraso = 0, completo }) => (atraso > 1 ? `, hasta el ${fechaCorta(completo)}` : '');
/** Lo que suma una enfermedad dice sus dos fechas: una puede ir diez días detrás de otra. */
const susDias = ({ desde, hasta }) => `del ${fechaCorta(desde)} al ${fechaCorta(hasta)}`;
function delPeriodo({ tramo, minimo, boletin }) {
  if (boletin && tramo.hasta && tramo.periodo === 'temporada' && !tramo.promedio) return susDias(tramo);
  const cuando = tramo.parcial ? `desde el ${fechaCorta(tramo.desde)}` : PERIODO[tramo.periodo];
  return [minimo && 'al menos,', tramo.promedio && 'promedio', cuando].filter(Boolean).join(' ') + hastaDonde(tramo);
}
/** Las víctimas del COEN: un mínimo desde la fecha en que empieza su cuenta. */
function deVictimas({ extra }) {
  const [, dia, mes] = /desde el (\d\d)\/(\d\d)/.exec(extra) || [];
  return dia ? `al menos, desde el ${fechaCorta(`2026-${mes}-${dia}`).replace(/^1 nov$/, '1 de noviembre')}` : 'al menos';
}
/** Una enfermedad sin periodo: lo que va desde noviembre, su última semana o lo del año. */
const deEnfermedad = (x) => (x.suma ? susDias(x.suma) : x.extra === 'acumulado' ? 'acumulado del año' : 'en la última semana');
const QUIEN = [[(x) => x.linea1, (x) => x.linea1], [(x) => !x.hay, (x) => x.extra], [(x) => x.viejo, (x) => `dato atrasado, ${x.hasta || al(x.hora).trim()}`.replace(/, $/, '')], [(x) => x.tramo, delPeriodo], [(x) => x.victimas, deVictimas],
  [(x) => x.boletin && !x.elegido, deEnfermedad], [(x) => FIJO[x.id], (x) => FIJO[x.id]]];
/** Lo que eligió la persona no tiene una línea propia: la suya. */
export function lineaDe(x) {
  const [, dice] = QUIEN.find(([va]) => va(x)) || [null, (y) => y.extra];
  const linea = dice(x);
  return linea && !x.victimas ? mayuscula(linea) : linea || ''; // las víctimas la llevan seguida de su nombre: «fallecidos, al menos, desde…»
}
