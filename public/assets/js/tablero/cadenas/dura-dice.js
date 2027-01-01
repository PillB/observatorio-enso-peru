// Las frases de «El Niño en 2027». Lo que se espera va siempre primero, en los tres caminos, y los otros dos van en condicional y con su posibilidad al lado: nadie tiene que salir creyendo que dura todo el año.
import { html } from '../../lib/dom.js';
import { mesDe } from './chacra-dice.js';
import { deMesAMes, menos } from './casos-dice.js';
import { lista } from '../publico/alimentos-modelo.js';
import { deMas, loDeEntonces, quePasan, suLima, suParte, seguidos, susMeses } from './dura-modelo.js';

const entre = ([a, b]) => (a === b ? `en ${mesDe(a)}` : `entre ${mesDe(a)} y ${mesDe(b)}`);
export const pregunta = () => '¿Hasta cuándo dura El Niño y a qué siembras alcanza?';
const loQueSeEspera = ({ termina, fin }) => (termina ? html`Se espera que El Niño termine <strong>${entre(fin)}</strong>, según el ENFEN.` : html`Lo más probable es que El Niño siga <strong>hasta ${mesDe(fin[1])}</strong>, según el ENFEN.`);
/** Lo mismo con cualquier camino: son las posibilidades de El Niño y no las del botón. Van las dos, la de que siga y la de que siga fuerte: con la segunda sola, parece que pasar de agosto fuera casi imposible. */
export function titular(m) {
  const { mes, calida, fuerte } = m.tabla.at(-1);
  return html`${loQueSeEspera(m)} <span class="dur-posible" data-desde="1">En ${mesDe(mes)}, <strong>${calida} posibilidades de 100</strong> de que siga y <strong>${fuerte}</strong> de que siga fuerte.</span>`;
}
/** «hasta noviembre», «todo 2027». */
export const suLargo = (m, c) => (c.termina ? `hasta ${mesDe(c.termina)}` : `todo ${m.ano}`);
export const siDurara = (m, c) => (c.base ? `Con ${comoSeLlama(c).toLowerCase()}` : `Si durara ${suLargo(m, c)}`);
const comoSeLlama = (c) => (c.esperado ? 'Lo que se espera' : 'Lo más parecido a lo que se espera');
const minuscula = (t) => t[0].toLowerCase() + t.slice(1), mayuscula = (t) => t[0].toUpperCase() + t.slice(1);
/** De qué años son las noches de un camino: «como en 1998», o «como en 1983 y, desde julio, como en 2026» si junta dos. */
export const comoCuando = (c) => (c.anos ?? [{ ano: c.id }]).map(({ ano, desde }) => `${desde ? `y, desde ${mesDe(desde)}, ` : ''}como en ${ano}`).join(' ');
/** Lo que dice cada botón: cómo se llama y de qué año es el calor con que se calcula. «Como El Niño de 1998» se leía como que iba a ser igual que aquel. Sin posibilidades: un número ahí se lee como la posibilidad del botón, y el ENFEN no da una por camino. */
export function enElBoton(m, c) {
  const l = c.esperado ? [...new Set(m.fin)] : [c.termina];
  return { nombre: c.base ? `${comoSeLlama(c)}: hasta ${l.map(mesDe).join(' o ')}` : c.peor ? `El peor caso: ${suLargo(m, c)}` : mayuscula(suLargo(m, c)), dice: `Con el calor de ${(c.anos ?? [{ ano: c.id }]).map(({ ano, desde }) => (desde ? `y, desde ${mesDe(desde)}, el de ${ano}` : ano)).join(' ')}` };
}
const deCada100 = ([a, b]) => (b <= 1 ? 'menos\u00a0de\u00a01' : a === b ? `${a}` : `de ${a} a ${b}`);
/** Lo que dejaría de llegar a Lima del alimento que se mira. Hoy solo lo trae la papa, que es la que tiene estudios; con otro abierto, hablar de papa confunde. */
export function segunda(m, f, c) {
  if (!f || !suLima(f, m.base) || !suLima(f, c)) return '';
  return html`<strong>Solo por el calor</strong>, de cada 100\u00a0kg de ${f.nombre.toLowerCase()} que entran a Lima ${deMesAMes(f.lima.meses)}, los valles de la costa dejarían de mandar <strong>${deCada100(suLima(f, m.base))}</strong>.${c.base ? '' : html` ${siDurara(m, c)}, <strong>${deCada100(suLima(f, c))}</strong>.`}`;
}
/** Qué pasaría si se repitiera el calor de 2026. Es una frase del documento, y va con la tabla: no es ninguno de los caminos. */
export const tope = (m) => m.l.map((f) => f.lima?.tope?.frase).find(Boolean) ?? '';
/** Los que más mandan, con su nombre, y cuántos más son. */
const NOMBRES = 6;
const quienes = (l) => (l.length > NOMBRES + 1 ? `${l.slice(0, NOMBRES).map((x) => x.nombre).join(', ')} y ${l.length - NOMBRES} lugares más` : lista(l.map((x) => x.nombre)));
const enQueMeses = (l) => (l.length ? `, en lo que se cosecha ${lista(l.map(deMesAMes))}` : '');
const suSitio = (f, c) => `en ${quienes(quePasan(f, c))}${enQueMeses(susMeses(f, c))}`;
/** En qué lugares haría más calor del que le conviene, y en qué cosechas: con lo que se espera y en el camino elegido. */
export function donde(m, f, c) {
  const con = siDurara(m, m.base), si = siDurara(m, c), ya = quePasan(f, m.base).length, espera = ya ? `${con}, haría calor de más ${suSitio(f, m.base)}.` : `${con}, no haría calor de más en ningún lugar.`;
  if (c.base) return espera;
  return quePasan(f, c).length ? `${espera} ${si}, ${ya ? '' : 'sí: '}${suSitio(f, c)}.` : `Ni ${minuscula(con)} ni ${minuscula(si)} haría calor de más en ningún lugar.`;
}
/** Dos cuentas del mismo año, las dos chicas y para el mismo lado, son «algo más»: «de 1 a 8 % más» se leía como el rango de un pronóstico, y a cuatro lectores los dejó preguntando por qué la papa costó el doble. */
const ALGO = 10, pct = (v) => Math.abs(v), masOMenos = (v) => (v < 0 ? 'menos' : 'más');
function cambio(l) {
  const [a, b = a] = l.toSorted((p, q) => p - q), [poco, mucho] = [a, b].map(pct).sort((p, q) => p - q);
  if (a < 0 && b > 0) return `de ${pct(a)}\u00a0% menos a ${b}\u00a0% más`;
  if (l.length > 1 && mucho < ALGO) return `algo ${masOMenos(a)}`;
  return `${poco === mucho ? poco : `de ${poco} a ${mucho}`}\u00a0% ${masOMenos(a)}`;
}
/** Lo que se cosechó de verdad esos años, en todo el país: «El país cosechó 21 % menos en 1998.» */
export function entonces(f) {
  const l = loDeEntonces(f);
  return l.length ? `El país cosechó ${lista(l.map((x) => `${cambio(x.pct)} en ${x.ano}${x.hectareas ? `, cuando se cosecharon ${pct(x.hectareas)}\u00a0% menos hectáreas` : ''}`))}.` : '';
}
/** Qué dicen las dos filas de la lluvia. Es cuánto viene de donde llueve fuerte: no dice que esa lluvia le haga daño. */
export const llueve = () => 'De cada 100\u00a0kg que se cosechan ese mes:';
export const lluviaFuerte = (f) => `${f.nombre} de donde llueve fuerte: de donde caen ${f.lluvia.mm}\u00a0mm o más en una semana.`;
/** Hasta cuándo este verano le gana a los dos años de los caminos: por eso esos meses del mar van sin cifra. */
export const piso = (m) => m.l.map((f) => f.piso).find(Boolean) ?? '';
/** Cuánto de lo que llega ese mes vendría de donde haría calor de más, en palabras: «83» se lee como que van a faltar 83. Las cifras van en la tabla. Lo que pasa igual en un año cualquiera no es noticia. Si no pasa del límite, lo mismo en largo y en corto. */
const CUANTO = [[100, 'todo'], [75, 'casi todo'], [60, 'la mayoría'], [40, 'la mitad'], [15, 'una parte'], [0, 'muy poco']];
const cuanto = (x) => CUANTO.find(([desde]) => x.pasa >= desde)[1];
/** De lo más claro a lo más corto, en renglones: «casi todo» solo, sobre una casilla naranja, se leía como que se perdía casi todo. */
const EN = 'calor en';
export function enPalabras(s, x) {
  if (!x.pasa) return [[SIN], ['nada de más']];
  return deMas(s, x) ? [[`${EN} ${cuanto(x)}`], [EN, cuanto(x)], [cuanto(x)]] : [['como siempre']];
}
/** Lo mismo en una línea, para un teléfono: ahí las casillas no llevan palabras. */
export function enUnaLinea(m, f, c) {
  const l = f.cosechas.filter((s) => s && suParte(f, s, c) && deMas(s, suParte(f, s, c)));
  return l.length ? `${c.base ? 'Calor' : `${siDurara(m, c)}, calor`} de más: ${l.map((s) => `${mesDe(s.cosecha)}, en ${cuanto(suParte(f, s, c))}`).join('; ')}.` : '';
}
/** Cómo se dice que no pasa del límite: nunca un cero, que se lee como que no le pasa nada. */
export const SIN = 'sin calor de más';
const DE = { siembra: ['Sembrada en', 'Se siembra'], flor: ['Florece en', 'Florece'] };
export const suComienzo = ({ de }) => DE[de][1];
const conAno = ({ ano }, ym) => `${mesDe(ym)}${ym.startsWith(ano) ? '' : ` de ${ym.slice(0, 4)}`}`;
export const cuando = (m, s) => [conAno(m, s.siembra), conAno(m, s.cosecha)];
/** Lo que le pasa a una siembra, en la tabla: cuántos kilos pasan calor de más y, solo si hay estudios, cuánto menos rendiría. */
export function loSuyo(f, s, c) {
  const x = suParte(f, s, c);
  if (!x) return `según el calor ${suVerano(s)}`;
  return x.pasa ? `${x.pasa} de 100\u00a0kg${Number.isFinite(x.mas) ? `, que rendirían ${menos(x)}` : ''}` : SIN;
}
const suVerano = (s) => `del verano de ${s.riesgo[1].slice(0, 4)}`;
const deOido = (x, s) => (x ? x.pasa || SIN : `según el calor ${suVerano(s)}`);
/** Un alimento entero, para quien no ve el dibujo. */
export const deViva = (m, f, c) => `${f.nombre}, de cada 100\u00a0kg que llegan a Lima en cada mes de cosecha, cuántos vendrían de donde haría calor de más. ${siDurara(m, c)}: ${f.cosechas.filter(Boolean).map((s) => `${mesDe(s.cosecha)}, ${deOido(suParte(f, s, c), s)}`).join('; ')}.`;
export const laTablaDeViva = (m) => `De cada 100 posibilidades, cuántas de que El Niño siga, y cuántas de que siga fuerte: ${m.tabla.map((x) => `${mesDe(x.mes)}, ${x.calida} y ${x.fuerte}`).join('; ')}.`;
