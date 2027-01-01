// Las frases de «En la chacra». Dicen cuánto calor hace donde se siembra, hasta cuánto le conviene al cultivo y, solo de la papa, cuánto menos rinde según estudios.
// «Le conviene» y no «aguanta»: pasado ese límite la planta no muere, rinde menos (probadores, ronda 6).
// Ninguna dice que por eso llegue menos a Lima ni que cueste más.
import { fmtNumber, MESES } from '../../lib/format.js';
import { fechaCorta } from '../tiempo.js';
import { aSu, conArticulo } from './origen-nombres.js';
import { MARGEN, pasados, primero } from './chacra-modelo.js';

const DE = { minima: 'de noche', media: 'de promedio', maxima: 'de día' };
export const grados = (v) => `${fmtNumber(v, 1).replace(/,0$/, '')}\u00a0°C`;
export const conMas = (v) => `${v >= 0.05 ? '+' : v <= -0.05 ? '−' : ''}${fmtNumber(Math.abs(v), 1)}`;
/** «enero». Los años no hacen falta: entre la siembra y la cosecha van cinco meses. */
export const mesDe = (ym) => MESES[Number(ym.slice(5, 7)) - 1];
const esLimaZona = (zona) => zona === 'Lima';
/** «Barranca, región Lima»: la provincia sola no la ubica todo el mundo. Una que se llama como su región dice que es la provincia: «Arequipa» se leía como la región
 *  entera, y solo es el valle de la ciudad y su sierra. */
export const conZona = ({ nombre, zona }) => (!zona ? nombre : zona === nombre ? `la provincia de ${nombre}` : `${nombre}, ${esLimaZona(zona) ? 'región Lima' : zona}`);
/** La etapa va en la pregunta: al limón le conviene una noche fresca para florecer, y no todo el año. */
const enSuEtapa = (etapa) => (etapa === 'floración' ? ' para florecer' : etapa.startsWith('cuando ') ? ` ${etapa}` : '');
export const pregunta = ({ nombre, regla: { etapa } }) => `¿Cuánto calor le conviene ${aSu(nombre)}${enSuEtapa(etapa)}?`;

/** Las noches que cuentan para una cosecha son de meses antes: sin su fecha se leen como las de hoy. */
export const cuandoFue = ({ desde, hasta }) => (desde && hasta ? `del ${fechaCorta(desde)} al ${fechaCorta(hasta)}` : '');
/** Con cuánto manda se sabe por qué se nombra a ese y no al más caliente. De una cosecha de otro mes no se dice: lo que se sabe es de las últimas cuatro semanas. */
const queManda = ({ manda, siembra }) => (!siembra && manda >= 1 ? `, que manda ${Math.round(manda)} de cada 100\u00a0kg` : '');
/** ``raro``: en otros lugares pasa cada año, y en este no. Lo usual de ahí dice por qué se nombra a uno que no es el más caliente. */
function cuantoHace(x, { variable, limite }, { noches = false, raro = false } = {}) {
  const cuando = cuandoFue(x);
  return `${grados(x.valor)} ${noches ? '' : `${DE[variable]} `}en ${conZona(x)}${cuando ? `, ${cuando}` : ''}${queManda(x)}${raro ? `${queManda(x) ? ' y donde' : ', donde'} lo usual es ${grados(x.usual)}` : ''}; le conviene hasta ${grados(limite)}`;
}
/** El titular sale del lugar que más se aparta. «Al borde»: más cerca del límite que lo que yerra la temperatura. */
export function titular(f, m) {
  const x = primero(m), pasa = x.pasa, noches = pasa && f.regla.variable === 'minima', raro = pasa && !x.usualPasa && pasados(m).l.some((y) => y.usualPasa);
  if (!x.vivo) return [m.mes ? 'Casi no hay cosecha ese mes' : 'Fuera de la etapa que el calor daña', cuantoHace(x, f.regla)]; // ahí puede hacer más calor que su límite sin que importe
  if (pasa) return [noches ? 'Noches más calientes de lo que le conviene' : 'Más calor del que le conviene', cuantoHace(x, f.regla, { noches, raro })];
  return [Math.abs(x.sobre) < MARGEN ? 'Al borde de lo que le conviene' : 'Dentro de lo que le conviene', cuantoHace(x, f.regla)];
}
const COSECHA = { antes: 'se cosechó', ahora: 'se cosecha', luego: 'se cosechará' };
const cuandoEs = (mes, hoy) => COSECHA[mes < hoy.slice(0, 7) ? 'antes' : mes === hoy.slice(0, 7) ? 'ahora' : 'luego'];
function cuantos(m) {
  const { l } = pasados(m), vivos = m.sitios.filter((x) => x.vivo), cada = l.filter((x) => x.usualPasa).length;
  if (!l.length) return '';
  const donde = l.length === vivos.length ? `En ${vivos.length === 1 ? 'su única provincia' : `las ${vivos.length} provincias`}` : `En ${l.length} de ${vivos.length} provincias`;
  return `${donde} hace más calor del que le conviene; en un año normal, ${cada ? `en ${cada}` : 'en ninguna'}.`;
}
/** De la papa, qué papa es; de los otros, en cuántas provincias pasa, y en cuántas pasa todos los años. */
export function segunda(f, m, hoy) {
  if (!m.mes) return cuantos(m);
  return `Es ${conArticulo(f.nombre)} de la costa que se sembró en ${mesDe(m.siembra)} y ${cuandoEs(m.mes, hoy)} en ${mesDe(m.mes)}.${m.completa ? '' : ' Está en la etapa que el calor daña.'}`;
}
const pct = (v) => `${Math.round(Math.abs(v))}`;
const entreCuanto = ({ menos, mas, alMenos }) => (alMenos ? `al menos ${pct(menos)}` : pct(menos) === pct(mas) ? pct(mas) : `de ${pct(menos)} a ${pct(mas)}`);
/** «de 18 a 58 % menos» que con el calor de un año normal. ``alMenos``: hace más calor del que probó ningún estudio, y hasta dónde cae no se sabe. Donde no se pasa del
 *  límite no hay cifra, y no es «lo de siempre»: Arequipa, con noches frías, rindió menos por otras causas. */
export const rinde = (x) => (!x.pasa ? '' : Math.round(x.mas) ? `${entreCuanto(x)}\u00a0% menos` : 'como cada año');
/** Lo que va en la columna de la hectárea. */
export const enLaHectarea = (x, limite) => rinde(x) || (Math.abs(x.sobre) < MARGEN ? `al borde de ${grados(limite)}` : `no pasa de ${grados(limite)}`);
/** Qué le pasa a la planta y, donde se puede decir, cuánto rinde. De un cultivo de ahora, aquí va también lo que se vio en el Perú: abajo, calmaba tarde a quien ya se
 *  había alarmado con el titular. Siempre por hectárea y siempre según estudios. Lo que se cosecha este mes o después, en «rendiría». */
export function gris(f, m, hoy) {
  const x = primero(m), verbo = m.mes && m.mes >= hoy.slice(0, 7) ? 'rendiría' : 'rinde', cifra = f.regla.pierde && x.pasa && x.vivo ? `Según estudios, con ese calor la hectárea ${verbo} ${rinde(x)}${Math.round(x.mas) ? ' que en un año normal' : ''}. ` : '';
  return [cifra + f.regla.quePasa, m.mes ? '' : f.regla.enElPeru].filter(Boolean).join(' ');
}
/** «19,5 °C de noche en Barranca, región Lima, del 12 set al 10 oct; le conviene hasta 15 °C», para la otra pantalla. Donde ahora no hay cultivo en esa etapa no dice
 *  nada. Ahí al lado van las noches de estas semanas: las de una cosecha, sin sus fechas, no se ponen. */
export const enCorto = (f, m) => { const x = primero(m); return x.vivo && (!m.mes || cuandoFue(x)) ? cuantoHace(x, f.regla) : ''; };
/** Lo que oye quien no ve la pantalla. */
export const enVoz = (f, m, hoy) => { const [a, b] = titular(f, m); return `${f.nombre}. ${a}: ${b}. ${segunda(f, m, hoy)}`; };
export const contraSuLimite = ({ sobre }) => (sobre >= MARGEN ? `${grados(sobre)} más de lo que le conviene` : Math.abs(sobre) < MARGEN ? 'al borde de lo que le conviene' : `${grados(-sobre)} menos de lo que le conviene`);
/** La fila, entera, para quien no ve el termómetro. */
export function filaEnVoz(x, { variable, limite, pierde }) {
  return `${conZona(x)}${x.sierra ? ', valle y sierra' : ''}: ${grados(x.valor)} ${DE[variable]}, y suele ser ${grados(x.usual)}; ${contraSuLimite(x)}, que es hasta ${grados(limite)}${x.vivo ? '' : '; ahí casi no hay cultivo en esa etapa'}${pierde && x.vivo && x.pasa ? `; la hectárea rinde ${rinde(x)}, según estudios` : ''}`;
}
/** «Región Lima: de cada 100 hectáreas de papa sembradas de abril a setiembre, cuántas se cosechan cada mes». */
export const titularDeMeses = (f, x) => `${esLimaZona(x.zona) ? 'Región Lima' : x.zona || x.nombre}: de cada 100 hectáreas de ${f.nombre.toLowerCase()} sembradas de ${mesDe(f.momentos[0].siembra)} a ${mesDe(f.momentos.at(-1).siembra)}, cuántas se cosechan cada mes`;
/** «15 °C de noche», «2 días bajo el agua». Una etapa sin un límite que sostenga un estudio no lleva cifra. */
export const suLimite = ({ limite, unidad, variable }) => (limite === null ? '' : unidad === '°C' ? `${grados(limite)} ${DE[variable]}` : `${fmtNumber(limite)} ${variable}`);
