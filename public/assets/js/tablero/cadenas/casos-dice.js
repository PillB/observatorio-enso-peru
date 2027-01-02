// Las frases de «En la chacra», los próximos meses. Dicen qué pasaría con cada calor, en condicional, y no cuál de los tres vendrá.
import { fmtNumber, MESES } from '../../lib/format.js';
import { MES } from '../tiempo.js';
import { conZona, grados, mesDe } from './chacra-dice.js';
import { aSu, conArticulo, deSu } from './origen-nombres.js';
import { cuantosPasan, deValle, esUsual, sobreLoUsual } from './casos-modelo.js';

const deNoche = ({ regla }) => regla.variable === 'minima';
/** Por qué esos dos años: quien no los vivió no lo sabe. */
const deElNino = (t) => t.replace(/ (de|en) (1983|1998)\b/g, ' $1 El Niño de $2');
/** Cómo se llama cada caso en su botón y en la tabla. */
export const suNombre = (f, i) => (esUsual(f.nombres[i]) ? `${deNoche(f) ? 'Noches usuales' : 'Calor usual'}` : deElNino(`Como en ${f.nombres[i]}`));
const como = (f, i) => `${deNoche(f) ? 'noches como las' : 'calor como el'} de ${f.nombres[i]}`, suOtro = (f) => `${deNoche(f) ? 'las' : 'el'} de ${f.nombres[2]}`;
export const conCual = (f, i) => (esUsual(f.nombres[i]) ? `Con ${suNombre(f, i).toLowerCase()}` : `Con ${como(f, i)}`);

const primerMes = (ym) => MES[Number(ym.slice(5, 7)) - 1];
/** «de abril a julio», o «en julio» si es uno solo. */
export const deMesAMes = (l) => (l.length > 1 && l[0] !== l.at(-1) ? `de ${mesDe(l[0])} a ${mesDe(l.at(-1))}` : `en ${mesDe(l[0])}`);
export const corto = (l) => (l.length > 1 ? `${primerMes(l[0])} a ${primerMes(l.at(-1))}` : primerMes(l[0]));
const conSigno = (v) => `${v > -0.05 ? '' : '−'}${fmtNumber(Math.abs(v), 1).replace(/,0$/, '')}`;
/** Cuánto más calor que el de siempre, en ese lugar: «aflojó desde abril» era cierto en Lima y falso en Sullana. */
export function queFue(f, x, i) {
  if (esUsual(f.nombres[i])) return 'lo de siempre en esos meses';
  const { v, meses } = sobreLoUsual(x, i);
  return `${deMesAMes(meses)}, ${contraLoUsual(v > -0.05 ? Math.max(0, v) : v)}`;
}
/** Qué son los «3 de cada 100 kg» de cada provincia. */
export const losSuyos = ({ nombre, semanas: l }) => `${deSu(nombre)} que entró a Lima ${deMesAMes([l[0], l.at(-1)])}`;
/** Lo que mandan, entre todas, unas provincias. */
const entreTodas = (l) => Math.round(l.reduce((s, x) => s + (x.manda ?? 0), 0));
/** Solo las que lo pasan: «en 2 de 7 provincias, que mandan 70 de cada 100 kg» se leía como si esas 2 mandaran 70. */
function queMandan(f, i) {
  const kilos = entreTodas(deValle(f).filter((x) => x.pasa[i].length));
  return `que mandan ${kilos > 98 ? 'casi todo lo que llega' : `${kilos} de cada 100\u00a0kg`}`;
}

// --- En qué meses se pasaría ------------------------------------------------------------------------------------------

const enSuEtapa = (etapa) => (etapa === 'floración' ? ' para florecer' : etapa.startsWith('cuando ') ? ` ${etapa}` : '');
const meses = (n) => (n ? `${n} ${n === 1 ? 'mes' : 'meses'}` : 'ningún mes');
export const pregunta = (f) => `¿Cuántos meses haría más calor del que le conviene ${aSu(f.nombre)}${enSuEtapa(f.regla.etapa)}?`;
/** La respuesta con los dos años, siempre la misma: con uno solo, ese se leía como el que viene. Los pedazos impares van resaltados. */
export function titular(f, x) {
  const [, a, b] = x.pasa.map((l) => l.length), n = x.valores.size, en = `En ${conZona(x)}, `, mucho = `haría demasiado calor para ${conArticulo(f.nombre)}`, dos = [[a, 1], [b, 2]].sort(([p], [q]) => (p === 0) - (q === 0));
  if (!a && !b) return [en, `ninguno de ${n} meses`, ` ${mucho}, ni con ${como(f, 1)} ni con ${suOtro(f)}.`];
  if (a === b) return [`${en}${mucho} `, `${a}\u00a0de\u00a0${n}\u00a0meses`, `, tanto con ${como(f, 1)} como con ${suOtro(f)}.`];
  return [`${en}${mucho} `, `${dos[0][0]}\u00a0de\u00a0${n}\u00a0meses`, ` con ${como(f, dos[0][1])}, y `, `${dos[1][0] || 'ninguno'}`, ` con ${deNoche(f) ? 'las' : 'el'} de ${f.nombres[dos[1][1]]}.`];
}
/** El detalle del calor que se escogió. */
export function segunda(f, x, i) {
  const n = cuantosPasan(f, i), todas = deValle(f).length;
  return `${conCual(f, i)}, ${n ? `haría demasiado calor algún mes en ${n === todas ? `las ${todas}` : `${n} de ${todas}`} provincias de la costa, ${queMandan(f, i)}.` : 'no haría demasiado calor en ninguna provincia de la costa.'}`;
}
export const gris = ({ regla }) => regla.quePasa;
export const enElBoton = (f, x, i) => meses(x.pasa[i].length);

// --- Cómo va este año ---------------------------------------------------------------------------------------------------------------

const QUIEN = { minima: ['las noches', 'estuvieron'], media: ['la temperatura', 'estuvo'], maxima: ['los días', 'estuvieron'] };
const contraLoUsual = (v) => `${grados(Math.abs(v))} ${v < 0 ? 'bajo' : 'sobre'} lo usual`;
/** Las mismas semanas de esos dos años: sin esto, 1983 se leía como lo peor que puede pasar. De agosto a diciembre son las de antes de su verano. */
export function esteAnio({ nombres, regla: { variable, casos: { ahora } } }, { lugar, nombre }) {
  const da = ahora?.lugares.find((x) => x.lugar === lugar)?.da, [quien, va] = QUIEN[variable];
  if (!da) return '';
  const esas = ahora.entonces.map((t, i) => (t.hasta.slice(0, 4) === nombres[i + 1] ? `en ${nombres[i + 1]}` : `antes del${i ? '' : ' verano'} de ${nombres[i + 1]}`) + `, ${conSigno(da[i + 1])}`), dia = `${Number(ahora.hasta.slice(8))} de ${mesDe(ahora.hasta)}`;
  return `En las cuatro semanas al ${dia}, ${quien} de ${nombre} ${va} ${contraLoUsual(da[0])}; ${esas.join(', y ')}.`;
}
export const manda = (x) => (x.manda === null ? 'menos de 2' : `${Math.max(1, Math.round(x.manda))} de cada 100\u00a0kg`);
export const enVoz = (f, x, i) => `${f.nombre} en ${conZona(x)}: ${enElBoton(f, x, i)}. ${segunda(f, x, i)}`;
