// «En la chacra», la lluvia: las frases. La regla es la que firmó quien la revisó y va tal cual; lo demás cuenta lo que ya pasó. Ninguna dice qué va a pasar este año.
import { fmtNumber } from '../../lib/format.js';
import { fechaCorta, MES } from '../tiempo.js';
import { aEstaAltura, pasoLaRaya, veniaBajo } from './lluvia-modelo.js';
import { conArticulo } from './origen-nombres.js';

const LARGOS = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'setiembre', 'octubre', 'noviembre', 'diciembre'];
const CUANTOS = ['', 'uno', 'dos', 'tres', 'cuatro', 'cinco', 'seis', 'siete', 'ocho', 'nueve'];
const cuantos = (n) => CUANTOS[n] ?? String(n);
export const redondo = (v) => String(Math.round(v));
/** La cosecha va con una cifra más: redondeadas, 41 menos 31 daba 11. La diferencia sale de las dos como se escriben. */
const decima = (v) => Math.round(v * 10) / 10;
export const mil = (v) => fmtNumber(v, 1);
export const milimetros = (v) => `${redondo(v)} mm`;
const pct = (v) => `${redondo(Math.abs(v))} % ${v <= 0 ? 'menos' : 'más'}`;

export const pregunta = ({ nombre, r }) => `¿Qué pasó con ${conArticulo(nombre)} cuando llovió fuerte en ${r.zona}?`;
/** La frase firmada tiene dos partes: la regla, y cuántas veces pasó con sus años. Los años son las filas del dibujo. */
const partes = ({ frase }) => { const [regla, veces = ''] = frase.split(/\. (?=Pasó)/); return { regla, veces: veces.split(':')[0].replace(/^Pasó/, 'pasó') }; };
export const titular = ({ nombre, r }) => [`Meses después hubo menos ${nombre.toLowerCase()}`, partes(r).veces];
export const regla = ({ r }) => `${partes(r).regla.replace(/\.$/, '')}.`;
/** «En los otros 16 años faltó tanto una sola vez, en 2013.» Viene firmada, y sin ella se creía que los demás años fueron normales. Si los datos ya no la sostienen, no viene. */
export const enLosOtros = ({ r: { secos } }) => secos.frase;
/** «enero a abril» */
export const ventana = ({ mesesDeLluvia: [de, a] }) => `${LARGOS[de - 1]} a ${LARGOS[a - 1]}`;
export const corta = ({ mesesDeLluvia: [de, a] }) => `${MES[de - 1]}–${MES[a - 1]}`;

/** «7 mil t menos». La resta es de las dos cifras sin redondear. */
export const deMenos = ({ hay, usual }) => `${mil(Math.abs(decima(usual) - decima(hay)))} mil t ${hay <= usual ? 'menos' : 'más'}`;

// --- Este año -------------------------------------------------------------------------------------------------------------

/** Antes de la primera semana de enero hay lluvia y no hay suma. Con 400 en el título y 593 aquí, cuatro de seis lectores creyeron que la raya ya había pasado: primero va de qué año es y
 *  que no entra. */
function antesDeSumar({ anos, ahora, r }) {
  if (ahora.antes === null) return '';
  const otros = anos.map((a) => a.antes), contra = otros.every(Number.isFinite) ? ` En los ${cuantos(anos.length)} años de arriba, esos dos meses dieron ${milimetros(Math.max(...otros))} o menos.` : '';
  return `En noviembre y diciembre de ${ahora.ano - 1} cayeron ${milimetros(ahora.antes)} en ${r.nombre}. No entran en los ${r.umbral}, que se cuentan de ${ventana(r)}.${contra}`;
}
/** «De enero a abril» si ya terminó; si no, hasta qué día. */
const ventanaDe = ({ r }) => (r.ahora.completa ? `De ${ventana(r)}` : `Desde ${LARGOS[r.mesesDeLluvia[0] - 1]}, hasta el ${fechaCorta(r.ahora.hasta)},`);
function sumando(f) {
  const { ahora, r } = f, x = aEstaAltura(f);
  return `${ventanaDe(f)} cayeron ${milimetros(ahora.suma)} en ${r.nombre}. A esa fecha esos ${cuantos(f.anos.length)} años llevaban de ${redondo(x.de)} a ${redondo(x.a)}, y ninguno de los otros ${r.secos.anos} pasaba de ${redondo(x.otros)}.`;
}
const yaPaso = (f) => `${ventanaDe(f)} cayeron ${milimetros(f.ahora.suma)} en ${f.r.nombre}: pasó de ${f.r.umbral}.`;
const noPaso = (f) => `${ventanaDe(f)} cayeron ${milimetros(f.ahora.suma)} en ${f.r.nombre}, menos de ${f.r.umbral}.`;
/** Lo que se escribió antes de empezar el año, y cómo salió. Las dos cifras, salga como salga, y sin «pasó» ni «no pasó»: la cosecha del país va al lado y puede ir por su cuenta. */
export const primera = (p, nombre) => `En agosto y setiembre llegó a Lima ${pct(p.sale)} ${nombre.toLowerCase()} por día que de mayo a julio; se esperaba ${pct(p.pide)}.`;
export function esteAnio(f) {
  if (f.ahora.suma === null) return antesDeSumar(f);
  const p = f.r.ahora.apuesta?.primera;
  if (pasoLaRaya(f)) return [yaPaso(f), p ? primera(p, f.nombre) : ''].filter(Boolean).join(' ');
  return f.r.ahora.completa ? noPaso(f) : sumando(f);
}

// --- Para quien no ve el dibujo -------------------------------------------------------------------------------------------

const suLluvia = (x, r) => {
  if (x.suma !== null) return `${milimetros(x.suma)} de ${ventana(r)}`;
  return x.antes === null ? 'sin lluvia medida' : `${milimetros(x.antes)} en noviembre y diciembre`;
};
export const BAJO = 'venía bajo desde enero';
const suCosecha = (x, nombre) => (x.cosecha ? `; en agosto y setiembre, ${mil(x.cosecha.hay)} mil toneladas de ${nombre.toLowerCase()}, y lo usual son ${mil(x.cosecha.usual)}${veniaBajo(x) ? `; ${BAJO}` : ''}` : '');
export const enVoz = (x, { nombre, r }) => `${x.ano}: ${suLluvia(x, r)}${suCosecha(x, nombre)}.`;
