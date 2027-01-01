// Las frases de «En la chacra». Dicen cuánto calor hace donde se siembra, cuánto aguanta el cultivo y, solo de la papa, cuánto menos rinde según estudios.
// Ninguna dice que por eso llegue menos a Lima ni que cueste más.
import { fmtNumber, MESES } from '../../lib/format.js';
import { conArticulo } from './origen-nombres.js';
import { MARGEN, pasados, primero } from './chacra-modelo.js';

const DE = { minima: 'de noche', media: 'de promedio', maxima: 'de día' };
export const grados = (v) => `${fmtNumber(v, 1).replace(/,0$/, '')}\u00a0°C`;
export const conMas = (v) => `${v >= 0.05 ? '+' : v <= -0.05 ? '−' : ''}${fmtNumber(Math.abs(v), 1)}`;
/** «enero». Los años no hacen falta: entre la siembra y la cosecha van cinco meses. */
export const mesDe = (ym) => MESES[Number(ym.slice(5, 7)) - 1];
const esLimaZona = (zona) => zona === 'Lima';
/** «Barranca, en la región Lima»: la provincia sola no la ubica todo el mundo. Una que se llama como su región no la repite. */
export const conZona = ({ nombre, zona }) => (!zona || (zona === nombre && !esLimaZona(zona)) ? nombre : esLimaZona(zona) ? `${nombre === 'Lima' ? 'la provincia de Lima' : `${nombre}, región Lima`}` : `${nombre}, ${zona}`);
export const pregunta = (f) => `¿Cuánto calor aguanta ${conArticulo(f.nombre)}?`;

const cuantoHace = (x, { variable, limite }, noches) => `${grados(x.valor)} ${noches ? '' : `${DE[variable]} `}en ${conZona(x)}; aguanta ${grados(limite)}`;
/** El titular sale del lugar que más se aparta. «Al borde»: más cerca del límite que lo que yerra la temperatura. */
export function titular(f, m) {
  const x = primero(m), pasa = x.pasa, noches = pasa && f.regla.variable === 'minima';
  if (!x.vivo) return [m.mes ? 'Casi no hay cosecha ese mes' : 'Fuera de la etapa que el calor daña', cuantoHace(x, f.regla)]; // ahí puede hacer más calor que su límite sin que importe
  if (pasa) return [noches ? 'Noches más calientes de lo que aguanta' : 'Más calor del que aguanta', cuantoHace(x, f.regla, noches)];
  return [Math.abs(x.sobre) < MARGEN ? 'Al borde de lo que aguanta' : 'Dentro de lo que aguanta', cuantoHace(x, f.regla)];
}
const COSECHA = { antes: 'se cosechó', ahora: 'se cosecha', luego: 'se cosechará' };
const cuandoEs = (mes, hoy) => COSECHA[mes < hoy.slice(0, 7) ? 'antes' : mes === hoy.slice(0, 7) ? 'ahora' : 'luego'];
function cuantos(m) {
  const { l } = pasados(m), vivos = m.sitios.filter((x) => x.vivo), cada = l.filter((x) => x.usualPasa).length;
  if (!l.length) return '';
  const donde = l.length === vivos.length ? `En ${vivos.length === 1 ? 'su única provincia' : `las ${vivos.length} provincias`}` : `En ${l.length} de ${vivos.length} provincias`;
  return `${donde} hace más calor del que aguanta; en un año normal, ${cada ? `en ${cada}` : 'en ninguna'}.`;
}
/** De la papa, qué papa es; de los otros, en cuántas provincias pasa, y en cuántas pasa todos los años. */
export function segunda(f, m, hoy) {
  if (!m.mes) return cuantos(m);
  return `Es ${conArticulo(f.nombre)} de la costa que se sembró en ${mesDe(m.siembra)} y ${cuandoEs(m.mes, hoy)} en ${mesDe(m.mes)}.${m.completa ? '' : ' Está en la etapa que el calor daña.'}`;
}
const pct = (v) => `${Math.round(Math.abs(v))}`;
const entreCuanto = ({ menos, mas, alMenos }) => (alMenos ? `al menos ${pct(menos)}` : pct(menos) === pct(mas) ? pct(mas) : `de ${pct(menos)} a ${pct(mas)}`);
/** «de 18 a 58 % menos». Cero es cero en los dos lados: con ese calor no pierde. ``alMenos``: hace más calor del que probó ningún estudio, y hasta dónde cae no se
 *  sabe. */
export const rinde = (x) => (Math.round(x.mas) ? `${entreCuanto(x)}\u00a0% menos` : 'lo de siempre');
/** Qué le pasa a la planta y, donde se puede decir, cuánto rinde. Siempre por hectárea y siempre según estudios. */
export function gris(f, m) {
  const x = primero(m), cifra = f.regla.pierde && x.pasa && x.vivo ? `Según estudios, con ese calor la hectárea rinde ${rinde(x)}. ` : '';
  return `${cifra}${f.regla.quePasa}`;
}
/** «19,5 °C de noche en Barranca, región Lima; aguanta 15 °C», para la otra pantalla. Donde ahora no hay cultivo en esa etapa no dice nada. */
export const enCorto = (f, m) => { const x = primero(m); return x.vivo ? cuantoHace(x, f.regla) : ''; };
/** Lo que oye quien no ve la pantalla. */
export const enVoz = (f, m, hoy) => { const [a, b] = titular(f, m); return `${f.nombre}. ${a}: ${b}. ${segunda(f, m, hoy)}`; };
export const contraSuLimite = ({ sobre }) => (sobre >= MARGEN ? `${grados(sobre)} más de lo que aguanta` : Math.abs(sobre) < MARGEN ? 'al borde de lo que aguanta' : `${grados(-sobre)} menos de lo que aguanta`);
/** La fila, entera, para quien no ve el termómetro. */
export function filaEnVoz(x, { variable, limite, pierde }) {
  return `${conZona(x)}: ${grados(x.valor)} ${DE[variable]}, y suele ser ${grados(x.usual)}; ${contraSuLimite(x)}, que son ${grados(limite)}${x.vivo ? '' : '; ahí casi no hay cultivo en esa etapa'}${pierde && x.vivo ? `; la hectárea rinde ${rinde(x)}, según estudios` : ''}`;
}
/** «Región Lima: de cada 100 hectáreas de papa sembradas de abril a setiembre, cuántas se cosechan cada mes». */
export const titularDeMeses = (f, x) => `${esLimaZona(x.zona) ? 'Región Lima' : x.zona || x.nombre}: de cada 100 hectáreas de ${f.nombre.toLowerCase()} sembradas de ${mesDe(f.momentos[0].siembra)} a ${mesDe(f.momentos.at(-1).siembra)}, cuántas se cosechan cada mes`;
/** «15 °C de noche», «2 días bajo el agua». Una etapa sin un límite que sostenga un estudio no lleva cifra. */
export const suLimite = ({ limite, unidad, variable }) => (limite === null ? '' : unidad === '°C' ? `${grados(limite)} ${DE[variable]}` : `${fmtNumber(limite)} ${variable}`);
