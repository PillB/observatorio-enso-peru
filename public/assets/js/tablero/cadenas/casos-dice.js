// Las frases de «En la chacra», los próximos meses. Dicen qué pasaría con cada calor, en condicional, y no cuál de los tres vendrá.
import { fmtNumber, MESES } from '../../lib/format.js';
import { MES } from '../tiempo.js';
import { conZona, grados, mesDe } from './chacra-dice.js';
import { SD } from './origen-dice.js';
import { aSu, conArticulo, deSu } from './origen-nombres.js';
import { cuantosPasan, deValle, esUsual, laPeor, mayoYJulio, pierdeAlgo, sobreLoUsual, suyo } from './casos-modelo.js';

export const entero = (v) => Math.round(Math.abs(v));
/** «de 10 a 35 %». Si lo que se pierde de menos da cero, «hasta 3 %»; con más calor del que probó ningún estudio no se sabe hasta dónde, «al menos 60 %». */
function cuanto(c) {
  if (c.alMenos) return `al menos ${entero(c.menos)}\u00a0%`;
  return `${!entero(c.menos) ? 'hasta ' : entero(c.menos) === entero(c.mas) ? '' : `de ${entero(c.menos)} a `}${entero(c.mas)}\u00a0%`;
}
export const menos = (c) => (pierdeAlgo(c) ? `${cuanto(c)} menos` : 'como cada año');
const deNoche = ({ regla }) => regla.variable === 'minima';
/** Por qué esos dos años: quien no los vivió no lo sabe. Va en el titular de la papa y en los botones de los demás. */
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
  const { de, a, meses } = sobreLoUsual(x, i), cuando = meses ? `${deMesAMes(meses)}, ` : '', dos = conSigno(de) !== conSigno(a);
  if (de > -0.05) return `${cuando}${dos ? `de ${conSigno(de)} a ` : ''}${grados(a)} sobre lo usual`;
  return a < 0.05 ? `${cuando}${dos ? `de ${conSigno(-a)} a ` : ''}${grados(-de)} bajo lo usual` : `${cuando}entre ${conSigno(de)} y +${grados(a)} contra lo usual`;
}
export const siembras = (x) => x.siembras.map((s) => s.siembra);
/** De qué habla la cifra que junta las siembras de un lugar: no son todas las del año, y los meses cambian con él. */
export const todoLoSembrado = (x) => [x.siembras.length > 1 ? 'Todo lo sembrado' : 'Lo sembrado', `${x.siembras.length > 1 ? 'de' : 'en'} ${corto(siembras(x))}`];

const enteros = (l) => [Math.min(...l), Math.max(...l)].map(Math.round), entre = ([a, b]) => (a === b ? `${a}` : `${a} a ${b}`);
/** Qué son los «3 de cada 100 kg» de cada provincia. */
export const losSuyos = ({ nombre, semanas: l, regla: { casos: { abasto } } }) => (abasto ? `de cada 100\u00a0kg de ${nombre.toLowerCase()} que llegan a Lima de ${corto(abasto.temporadas[0])}, según el año` : `${deSu(nombre)} que entró a Lima ${deMesAMes([l[0], l.at(-1)])}`);
/** Lo que mandan, entre todas, unas provincias. */
const entreTodas = (l) => Math.round(l.reduce((s, x) => s + (x.manda ?? 0), 0));
/** Solo las que lo pasan: «en 2 de 7 provincias, que mandan 70 de cada 100 kg» se leía como si esas 2 mandaran 70. */
function queMandan(f, i) {
  const kilos = entreTodas(deValle(f).filter((x) => x.pasa[i].length));
  return `que mandan ${kilos > 98 ? 'casi todo lo que llega' : `${kilos} de cada 100\u00a0kg`}`;
}

// --- La papa: cuánto rendiría cada siembra ------------------------------------------------------------------------------------

const rendiria = (f, x) => [`En ${conZona(x)}, la hectárea${x.juntas ? '' : ` sembrada en ${mesDe(laPeor(x, 2).siembra)}`} rendiría `, menos(x.juntas ? suyo(x, 1) : laPeor(x, 2).da[1]), ` con ${como(f, 1)}, y `, menos(suyo(x, 2)), ` con ${suOtro(f)}.`];
/** «de 2 a 7», o «menos de 1». */
const deCada100 = ([a, b]) => (b <= 1 ? 'menos de 1' : a === b ? `${a}` : `de ${a} a ${b}`);
/** Lo que le importa a Lima, si el documento trae la suma de todas las provincias: con la hectárea de un solo lugar arriba, el que más pierde se leía como lo que faltaría en los mercados. Tampoco dice
 *  que eso falte en Lima: cuando los valles mandan menos, otras regiones mandan más. */
const sumaDeLima = ({ regla: { casos: { lima } } }) => (lima?.da[2] ? lima : null);
/** «de setiembre a diciembre de 2027»: sin el año, los lectores la tomaban por la temporada que acaba de terminar. */
const deSuAno = (l) => `${deMesAMes(l)} de ${l.at(-1).slice(0, 4)}`;
/** ``null`` no es un cero: con esas noches ningún lugar pierde. */
const enLima = (f, { meses: l, da }) => [`${conCual(f, 2).replace('noches como', 'noches tan calurosas como')}, de cada 100\u00a0kg de ${f.nombre.toLowerCase()} que entran a Lima ${deSuAno(l)}, los valles de la costa dejarían de mandar `, deCada100(da[2]), `, solo por el calor. Con ${deNoche(f) ? 'las' : 'el'} de ${f.nombres[1]}, `, ...(da[1] ? [deCada100(da[1]), '.'] : ['ningún lugar', ' rendiría menos.'])];
/** Lo que mandaron de verdad la última vez, esos valles y los demás, y si cayó más de lo que quita el calor: las frases del documento, que se renuevan solas cada temporada. */
export const laUltimaVez = (f) => { const paso = sumaDeLima(f)?.paso; return [paso?.frase, paso?.calor?.frase].filter(Boolean); };
const papa = {
  pregunta: (f, x) => (sumaDeLima(f) ? `¿Cuánta ${f.nombre.toLowerCase()} dejarían de mandar los valles de la costa ${deSuAno(sumaDeLima(f).meses)}?` : `¿Cuánto rendiría ${conArticulo(f.nombre)} que se siembra ${deMesAMes(siembras(x))}?`),
  titular: (f, x) => (sumaDeLima(f) ? enLima(f, sumaDeLima(f)) : rendiria(f, x)).map(deElNino),
  gris: () => '',
  aparte: ({ regla: { limite, pierde } }) => `Cada grado sobre ${grados(limite)} de noche quita ${entero(pierde.pct)}\u00a0% (de ${entero(pierde.menos)} a ${entero(pierde.mas)}), según estudios.`,
};

// --- Los otros: en qué meses se pasaría ------------------------------------------------------------------------------------------

const enSuEtapa = (etapa) => (etapa === 'floración' ? ' para florecer' : etapa.startsWith('cuando ') ? ` ${etapa}` : '');
const meses = (n) => (n ? `${n} ${n === 1 ? 'mes' : 'meses'}` : 'ningún mes');
const otros = {
  pregunta: (f) => `¿Cuántos meses haría más calor del que le conviene ${aSu(f.nombre)}${enSuEtapa(f.regla.etapa)}?`,
  titular(f, x) {
    const [, a, b] = x.pasa.map((l) => l.length), n = x.valores.size, en = `En ${conZona(x)}, `, mucho = `haría demasiado calor para ${conArticulo(f.nombre)}`, dos = [[a, 1], [b, 2]].sort(([p], [q]) => (p === 0) - (q === 0));
    if (!a && !b) return [en, `ninguno de ${n} meses`, ` ${mucho}, ni con ${como(f, 1)} ni con ${suOtro(f)}.`];
    if (a === b) return [`${en}${mucho} `, `${a}\u00a0de\u00a0${n}\u00a0meses`, `, tanto con ${como(f, 1)} como con ${suOtro(f)}.`];
    return [`${en}${mucho} `, `${dos[0][0]}\u00a0de\u00a0${n}\u00a0meses`, ` con ${como(f, dos[0][1])}, y `, `${dos[1][0] || 'ninguno'}`, ` con ${deNoche(f) ? 'las' : 'el'} de ${f.nombres[dos[1][1]]}.`];
  },
  segunda(f, x, i) {
    const n = cuantosPasan(f, i), todas = deValle(f).length;
    return n ? `haría demasiado calor algún mes en ${n === todas ? `las ${todas}` : `${n} de ${todas}`} provincias de la costa, ${queMandan(f, i)}.` : `no haría demasiado calor en ninguna provincia de la costa.`;
  },
  gris: ({ regla }) => regla.quePasa,
  aparte: () => '',
  enElBoton: (f, x, i) => meses(x.pasa[i].length),
};
const dice = (f) => (f.enSiembras ? papa : otros);

// --- Cómo va este año ---------------------------------------------------------------------------------------------------------------

const QUIEN = { minima: ['las noches', 'estuvieron'], media: ['la temperatura', 'estuvo'], maxima: ['los días', 'estuvieron'] };
const contraLoUsual = (v) => `${grados(Math.abs(v))} ${v < 0 ? 'bajo' : 'sobre'} lo usual`;
/** El calor de hoy no decide las siembras que vienen si sus noches son de meses después. */
const lasQueCuentan = (l, hasta) => { const de = l.map((s) => s.desde).sort()[0], a = l.map((s) => s.hasta).sort().at(-1); return de > hasta ? `Para estas siembras cuentan las noches ${deMesAMes([de, a])}.` : ''; };
/** Las mismas semanas de esos dos años: sin esto, 1983 se leía como lo peor que puede pasar. De agosto a diciembre son las de antes de su verano. */
export function esteAnio({ nombres, regla: { variable, casos: { ahora } } }, { lugar, nombre }) {
  const da = ahora?.lugares.find((x) => x.lugar === lugar)?.da, [quien, va] = QUIEN[variable];
  if (!da) return '';
  const esas = ahora.entonces.map((t, i) => (t.hasta.slice(0, 4) === nombres[i + 1] ? `en ${nombres[i + 1]}` : `antes del${i ? '' : ' verano'} de ${nombres[i + 1]}`) + `, ${conSigno(da[i + 1])}`), dia = `${Number(ahora.hasta.slice(8))} de ${mesDe(ahora.hasta)}`;
  return `En las cuatro semanas al ${dia}, ${quien} de ${nombre} ${va} ${contraLoUsual(da[0])}; ${esas.join(', y ')}.`;
}
const ANTES = (mes) => MESES[(Number(mes) + 10) % 12];
/** Desde qué mes se distinguieron esos dos años: hasta ahí, mirar las noches de hoy no dice a cuál se parece este. Donde ya se distinguían antes, no se dice nada. */
function seSepararon({ nombres, regla: { casos: { anos = [] } } }, { lugar }) {
  const mes = anos.find((x) => x.lugar === lugar)?.separan;
  return mes ? `Hasta ${ANTES(mes)}, ${nombres[2]} y ${nombres[1]} iban parecidos, a menos de 1\u00a0°C; se separaron en ${MESES[Number(mes) - 1]}.` : '';
}
export const queNoches = (f, x) => [seSepararon(f, x), x.siembras && f.regla.casos.ahora ? lasQueCuentan(x.siembras, f.regla.casos.ahora.hasta) : ''].filter(Boolean).join(' ');
export const pregunta = (f, x) => dice(f).pregunta(f, x);
/** La respuesta con los dos años, siempre la misma: con uno solo, en el lugar que más pierde, ese se leía como el que viene. Los pedazos impares van resaltados. */
export const titular = (f, x) => dice(f).titular(f, x);
/** El detalle del calor que se escogió, en los que van por mes. */
export const segunda = (f, x, i) => `${conCual(f, i)}, ${otros.segunda(f, x, i)}`;
/** «Las dos habrían rendido de 15 a 49 % menos»: con un punto de diferencia en cada punta son la misma cifra, y se da la más ancha. */
const casiIgual = (c, d) => c.alMenos === d.alMenos && ['menos', 'mas'].every((k) => Math.abs(entero(c[k]) - entero(d[k])) <= 1);
const lasDos = (c, d) => menos({ ...c, menos: Math.max(c.menos, d.menos), mas: Math.min(c.mas, d.mas) });
/** Las dos frases firmadas de sembrar antes o después. No aconsejan: dicen lo que hizo el calor en dos años de verdad, y en uno no dio lo mismo que en el otro. */
export function antesODespues(f, x) {
  const par = mayoYJulio(f, x);
  if (!par) return [];
  const { luego: [a, b], ya: [c, d], ano } = par;
  return [`${conCual(f, 2)}, una hectárea de ${x.nombre} sembrada en mayo rendiría ${menos(a)}, y una sembrada en julio, ${menos(b)}.`, `Con las noches que hubo en ${ano}, ${casiIgual(c, d) ? `las dos habrían rendido ${lasDos(c, d)}` : `la de mayo habría rendido ${menos(c)}, y la de julio, ${menos(d)}`}.`];
}
export const gris = (f) => dice(f).gris(f);
/** Lo que va con la tabla: «quita 7 %, de 4 a 13» junto a «de 7 a 23 % menos» se confundía. */
export const aparte = (f) => dice(f).aparte(f);
/** «4 a 9 kg», de la temporada en que menos mandó a la que más. La que no pierde en ninguno no trae cuánto. */
const enCadaUna = ({ temporadas: l, sinNombre }) => (sinNombre ? SD : l ? `${entre(enteros(l).map((v) => Math.max(1, v)))}\u00a0kg` : '');
export const manda = (x) => (x.temporadas !== undefined ? enCadaUna(x) : x.manda === null ? 'menos de 2' : `${Math.max(1, Math.round(x.manda))} de cada 100\u00a0kg`);
export const enElBoton = (f, x, i) => otros.enElBoton(f, x, i);
export const enVoz = (f, x, i) => (f.enSiembras ? `${f.nombre}. ${rendiria(f, x).join('')}` : `${f.nombre} en ${conZona(x)}: ${enElBoton(f, x, i)}. ${segunda(f, x, i)}`);
