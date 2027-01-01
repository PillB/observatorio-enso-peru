// Las frases de «El Niño en 2027». Lo que se espera va siempre primero, en los tres caminos, y los otros dos van en condicional y con su posibilidad al lado: nadie tiene que salir creyendo que dura todo el año.
import { html } from '../../lib/dom.js';
import { mesDe } from './chacra-dice.js';
import { deMesAMes, menos } from './casos-dice.js';
import { lista } from '../publico/alimentos-modelo.js';
import { quePasan, suLima, suParte, suTotal, yaTermino } from './dura-modelo.js';

const entre = ([a, b]) => (a === b ? `en ${mesDe(a)}` : `entre ${mesDe(a)} y ${mesDe(b)}`);
export const pregunta = () => '¿Hasta cuándo dura El Niño y a qué siembras alcanza?';
const loQueSeEspera = ({ termina, fin }) => (termina ? html`Se espera que El Niño termine <strong>${entre(fin)}</strong>, según el ENFEN.` : html`Lo más probable es que El Niño siga <strong>hasta ${mesDe(fin[1])}</strong>, según el ENFEN.`);
export const titular = (m, c) => html`${loQueSeEspera(m)} Tiene <strong>${c.sigue.fuerte} posibilidades de 100</strong> de seguir fuerte en ${mesDe(c.sigue.mes)}.`;
/** «hasta noviembre», «todo 2027». */
export const suLargo = (m, c) => (c.termina ? `hasta ${mesDe(c.termina)}` : `todo ${m.ano}`);
export const siDurara = (m, c) => (c.base ? `Con ${comoSeLlama(c).toLowerCase()}` : `Si durara ${suLargo(m, c)}`);
const comoSeLlama = (c) => (c.esperado ? 'Lo que se espera' : 'Lo más parecido a lo que se espera');
const minuscula = (t) => t[0].toLowerCase() + t.slice(1), mayuscula = (t) => t[0].toUpperCase() + t.slice(1);
/** Lo que dice cada botón: cómo se llama, a qué año se parece y qué tan posible es. */
/** El que se espera también lleva su número: con cifra solo en los dos largos, los dos largos pesan más. */
function elQueSeEspera(m, c) {
  const ya = yaTermino(m), l = c.esperado ? [...new Set(m.fin)] : [c.termina];
  return { nombre: `${comoSeLlama(c)}: hasta ${l.map(mesDe).join(' o ')}`, dice: `Como El Niño de ${c.id}${ya ? `; haber terminado en ${mesDe(ya.mes)}: ${ya.de100} de 100` : ''}` };
}
export function enElBoton(m, c) {
  if (c.base) return elQueSeEspera(m, c);
  const nombre = `${c.peor ? 'El peor caso: ' : ''}${suLargo(m, c)}`, posible = `seguir fuerte en ${mesDe(c.sigue.mes)}: ${c.sigue.fuerte} de 100`;
  return { nombre: c.peor ? nombre : mayuscula(nombre), dice: c.termina ? `Como El Niño de ${c.id}; ${posible}` : mayuscula(posible) };
}
/** De qué años son las noches de un camino: «como en 1998», o «como en 1983 y, desde julio, como en 2026» si junta dos. */
export const comoCuando = (c) => (c.anos ?? [{ ano: c.id }]).map(({ ano, desde }) => `${desde ? `y, desde ${mesDe(desde)}, ` : ''}como en ${ano}`).join(' ');
const deCada100 = ([a, b]) => (b <= 1 ? 'menos de 1' : a === b ? `${a}` : `de ${a} a ${b}`);
/** Lo que dejaría de llegar a Lima: lo de siempre, solo de la papa, que es la que tiene estudios. En un camino sin esa cuenta no se dice nada. */
export function segunda(m, c) {
  const f = m.l.find((x) => suLima(x, m.base) && suLima(x, c));
  if (!f) return '';
  return html`De cada 100\u00a0kg de ${f.nombre.toLowerCase()} que entran a Lima ${deMesAMes(f.lima.meses)}, los valles de la costa dejarían de mandar <strong>${deCada100(suLima(f, m.base))}</strong>, solo por el calor.${c.base ? '' : html` ${siDurara(m, c)}, <strong>${deCada100(suLima(f, c))}</strong>.`}`;
}
/** El tope del camino que no termina: qué pasaría si se repitiera el calor de 2026. Es una frase del documento, y solo sale en ese camino. */
export const tope = (m, c) => (c.termina ? '' : m.l.map((f) => f.lima?.tope?.frase).find(Boolean) ?? '');
/** Los que más mandan, con su nombre, y cuántos más son. */
const NOMBRES = 3;
const quienes = (l) => (l.length > NOMBRES + 1 ? `${l.slice(0, NOMBRES).map((x) => x.nombre).join(', ')} y ${l.length - NOMBRES} lugares más` : lista(l.map((x) => x.nombre)));
const alAno = (n) => `${n < 1 ? 'menos de 1' : n}`;
/** Cuánto de lo que Lima recibe en el año vendría de donde haría más calor del que le conviene, y de dónde: con lo que se espera y en el camino elegido. */
export function donde(m, f, c) {
  const l = quePasan(f, c), con = siDurara(m, m.base), si = siDurara(m, c), espera = `${con}, ${alAno(suTotal(f, m.base))} de cada 100\u00a0kg del año`;
  if (!l.length) return `En ningún lugar haría calor de más${c.base ? '' : `, ni ${minuscula(con)} ni ${minuscula(si)}`}.`;
  const cola = ` vendría${suTotal(f, c) > 1 ? 'n' : ''} de donde haría calor de más: ${quienes(l)}.`;
  return c.base ? espera + cola : `${espera}. ${si}, ${alAno(suTotal(f, c))}${cola}`;
}
const DE = { siembra: ['Sembrada en', 'Se siembra'], flor: ['Florece en', 'Florece'] };
export const suComienzo = ({ de }) => DE[de][1];
const conAno = ({ ano }, ym) => `${mesDe(ym)}${ym.startsWith(ano) ? '' : ` de ${ym.slice(0, 4)}`}`;
export const cuando = (m, s) => [conAno(m, s.siembra), conAno(m, s.cosecha)];
/** Lo que le pasa a una siembra, en la tabla: cuántos kilos pasan calor de más y, solo si hay estudios, cuánto menos rendiría. */
export function loSuyo(f, s, c) {
  const x = suParte(f, s, c);
  if (!x) return `según el calor ${suVerano(s)}`;
  return `${x.pasa} de 100\u00a0kg${Number.isFinite(x.mas) ? `; ${menos(x)}` : ''}`;
}
const suVerano = (s) => `del verano de ${s.riesgo[1].slice(0, 4)}`;
/** Un alimento entero, para quien no ve el dibujo. */
export const deViva = (m, f, c) => `${f.nombre}, de cada 100\u00a0kg que llegan a Lima en cada mes de cosecha, cuántos vendrían de donde haría calor de más. ${siDurara(m, c)}: ${f.cosechas.filter(Boolean).map((s) => `${mesDe(s.cosecha)}, ${suParte(f, s, c)?.pasa ?? `según el calor ${suVerano(s)}`}`).join('; ')}.`;
export const laTablaDeViva = (m) => `De cada 100 posibilidades, cuántas de que El Niño siga, y cuántas de que siga fuerte: ${m.tabla.map((x) => `${mesDe(x.mes)}, ${x.calida} y ${x.fuerte}`).join('; ')}.`;
