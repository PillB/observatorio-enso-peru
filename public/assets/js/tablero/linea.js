// La línea corta de una tarjeta. Cada número lleva tres cosas: la cifra, su nombre y de qué periodo es. La fuente, el corte, las fechas exactas, lo que cambió y las
// aclaraciones salen en su «i». Se quedan en la tarjeta solo las que cambian lo que la cifra quiere decir: que falta, que está atrasada o que es un mínimo.
import { diaLima, fechaCorta } from './tiempo.js';

const DESDE_NOV = 'desde el 1 de noviembre';
const PERIODO = { temporada: DESDE_NOV, mes: 'en las últimas 4 semanas', semana: 'en la última semana' };
/** Los que dicen cómo está algo ahora, o que suman un plazo fijo: el periodo elegido no los cambia. */
const FIJO = { rios: 'Ahora', lluvia: 'Aviso vigente', agua: 'En curso', luz: (x) => x.extra || 'En 24 horas', transporte: 'Cerrados ahora', 'camas-pais': 'Ahora', uviclin: 'Ahora', 'camas-dengue': 'Ahora', medicinas: 'En los últimos 30 días', 'huaicos-vias': 'al menos, esta semana o aún cerrados' };
/** Su línea ya dice de cuándo es: no lleva además «Hoy» delante del nombre. */
export const diceCuando = (x) => Boolean(x.linea1 || FIJO[x.id]);
const mayuscula = (t) => `${t[0].toUpperCase()}${t.slice(1)}`;
const al = (iso) => (iso ? ` al ${fechaCorta(diaLima(Date.parse(iso)))}` : '');
/** Lo que dejó de llegar hace dos días o más no puede pasar por completo. */
const hastaDonde = ({ atraso = 0, completo }) => (atraso > 1 ? `, hasta el ${fechaCorta(completo)}` : '');
const desdeNov = ({ tramo, suma }) => (tramo ? tramo.periodo === 'temporada' && !tramo.parcial : Boolean(suma));
/** El dengue desde noviembre va al lado del de todo el año: dice que está dentro, para que nadie los sume. */
const cuandoNov = (x) => (diceCorte(x) ? '1 nov' : DESDE_NOV);
function delPeriodo(x) {
  const { tramo, minimo } = x;
  const cuando = tramo.parcial ? `desde el ${fechaCorta(tramo.desde)}` : desdeNov(x) ? cuandoNov(x) : PERIODO[tramo.periodo];
  return [minimo && 'al menos,', tramo.promedio && 'promedio', cuando].filter(Boolean).join(' ') + hastaDonde(tramo);
}
/** Las víctimas del COEN: un mínimo desde la fecha en que empieza su cuenta. */
function deVictimas({ extra }) {
  const [, dia, mes] = /desde el (\d\d)\/(\d\d)/.exec(extra) || [];
  return dia ? `al menos, desde el ${fechaCorta(`2026-${mes}-${dia}`).replace(/^1 nov$/, '1 de noviembre')}` : 'al menos';
}
/** Una enfermedad sin periodo: lo que va desde noviembre, su última semana o lo del año. */
const deEnfermedad = (x) => (x.suma ? cuandoNov(x) : x.extra === 'acumulado' ? 'acumulado del año' : 'en la última semana');
/** La luz ya dice «en 24 h» en su nombre: su línea cuenta los que siguen sin volver. */
const suFijo = (x) => (typeof FIJO[x.id] === 'function' ? FIJO[x.id](x) : FIJO[x.id]);
const QUIEN = [[(x) => x.linea1, (x) => x.linea1], [(x) => !x.hay, (x) => x.extra], [(x) => x.viejo, (x) => `dato atrasado, ${x.hasta || al(x.hora).trim()}`.replace(/, $/, '')], [(x) => x.tramo, delPeriodo], [(x) => x.victimas, deVictimas],
  [(x) => x.boletin && !x.elegido, deEnfermedad], [(x) => FIJO[x.id], suFijo]];
/** Un acumulado dice hasta qué lectura llega: sube cada día, y sin su corte dos pantallas distintas parecen contradecirse. */
const sirveElCorte = (x) => x.conCorte && x.hay && !x.viejo && Boolean(x.hora);
const esAcumulado = (x) => Boolean(x.linea1) || (desdeNov(x) && !(x.tramo?.atraso > 1));
const diceCorte = (x) => sirveElCorte(x) && esAcumulado(x);
function corteDe(x) {
  if (!diceCorte(x)) return '';
  const dia = fechaCorta((x.tramo || x.suma)?.hasta || diaLima(Date.parse(x.hora))); // la suma puede terminar antes que la lectura: con 1 a 4 casos, la semana en curso no entra
  return x.linea1 ? ` al ${dia}` : `–${dia}${x.parteDe ? `, parte de ${x.parteDe}` : ''}`;
}
/** Lo que eligió la persona no tiene una línea propia: la suya. */
export function lineaDe(x) {
  const [, dice] = QUIEN.find(([va]) => va(x)) || [null, (y) => y.extra];
  const linea = dice(x) + corteDe(x);
  return linea && !x.victimas ? mayuscula(linea) : linea || ''; // las víctimas la llevan seguida de su nombre: «fallecidos, al menos, desde…»
}
