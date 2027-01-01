// Las frases de «En la chacra», los próximos meses. Dicen qué pasaría con cada calor, en condicional, y no cuál de los tres vendrá.
import { fmtNumber } from '../../lib/format.js';
import { MES } from '../tiempo.js';
import { conZona, grados, mesDe } from './chacra-dice.js';
import { aSu, conArticulo } from './origen-nombres.js';
import { cuantosPasan, esUsual, laMayor, laPeor, pierdeAlgo, sobreLoUsual, suyo } from './casos-modelo.js';

export const entero = (v) => Math.round(Math.abs(v));
/** «de 10 a 35 %». Si lo que se pierde de menos da cero, «hasta 3 %»; con más calor del que probó ningún estudio no se sabe hasta dónde, «al menos 60 %». */
function cuanto(c) {
  if (c.alMenos) return `al menos ${entero(c.menos)}\u00a0%`;
  return `${!entero(c.menos) ? 'hasta ' : entero(c.menos) === entero(c.mas) ? '' : `de ${entero(c.menos)} a `}${entero(c.mas)}\u00a0%`;
}
export const menos = (c) => (pierdeAlgo(c) ? `${cuanto(c)} menos` : 'como cada año');
const deNoche = ({ regla }) => regla.variable === 'minima';
/** Cómo se llama cada caso en su botón, y en el titular. */
export const suNombre = (f, i) => (esUsual(f.nombres[i]) ? `${deNoche(f) ? 'Noches usuales' : 'Calor usual'}` : `Como en ${f.nombres[i]}`);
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
export const todoLoSembrado = (x) => `${x.siembras.length > 1 ? 'Todo lo sembrado de' : 'Lo sembrado en'} ${corto(siembras(x))}`;

// --- La papa: cuánto rendiría cada siembra ------------------------------------------------------------------------------------

/** Una siembra es chica al lado de otra si no llega a la mitad. */
const CHICA = 0.5;
const deCadaCien = (s) => `${entero(s.parte)} de cada 100 hectáreas del año en la región`;
const papa = {
  pregunta: (f, x) => `¿Cuánto rendiría ${conArticulo(f.nombre)} que se siembra ${deMesAMes(siembras(x))}?`,
  titular: (f, x) => [`En ${conZona(x)}, la hectárea${x.juntas ? '' : ` sembrada en ${mesDe(laPeor(x, 2).siembra)}`} rendiría `, menos(x.juntas ? suyo(x, 1) : laPeor(x, 2).da[1]), ` con ${como(f, 1)}, y `, menos(suyo(x, 2)), ` con ${suOtro(f)}.`],
  /** La siembra que más pierde puede ser muy chica: va con su tamaño, y al lado, la más grande. */
  segunda(f, x, i) {
    const peor = laPeor(x, i), mayor = laMayor(x), c = peor.da[i], su = (s) => `a de ${mesDe(s.siembra)}`;
    if (!pierdeAlgo(c)) return `cada siembra rendiría como cada año; la más grande es l${su(mayor)}: ${deCadaCien(mayor)}.`;
    if (peor === mayor) return `l${su(peor)} perdería más, ${cuanto(c)}, y es la más grande: ${deCadaCien(peor)}.`;
    return `l${su(peor)} perdería más, ${cuanto(c)}, ${peor.parte < mayor.parte * CHICA ? 'pero' : 'y'} es ${deCadaCien(peor)}; l${su(mayor)}, que es ${entero(mayor.parte)}, rendiría ${menos(mayor.da[i])}.`;
  },
  gris: ({ regla: { limite, pierde } }) => `Cada grado sobre ${grados(limite)} de noche quita ${entero(pierde.pct)}\u00a0% (de ${entero(pierde.menos)} a ${entero(pierde.mas)}), según estudios.`,
  enElBoton: (f, x, i) => menos(suyo(x, i)),
};

// --- Los otros: en qué meses se pasaría ------------------------------------------------------------------------------------------

const enSuEtapa = (etapa) => (etapa === 'floración' ? ' para florecer' : etapa.startsWith('cuando ') ? ` ${etapa}` : '');
const meses = (n) => (n ? `${n} ${n === 1 ? 'mes' : 'meses'}` : 'ningún mes');
const otros = {
  pregunta: (f) => `¿Cuántos meses haría más calor del que le conviene ${aSu(f.nombre)}${enSuEtapa(f.regla.etapa)}?`,
  titular(f, x) {
    const [, a, b] = x.pasa.map((l) => l.length), n = x.valores.size, paso = (k) => ` pasaría${k > 1 ? 'n' : ''} de ${grados(f.regla.limite)}`, deTodos = (k) => `${k || 'ninguno'} de ${n} meses`, en = `En ${conZona(x)}, `;
    return a === b ? [en, deTodos(a), `${paso(a)}, ${a ? 'tanto' : 'ni'} con ${como(f, 1)} ${a ? 'como' : 'ni'} con ${suOtro(f)}.`] : [en, deTodos(a), `${paso(a)} con ${como(f, 1)}, y `, `${b || 'ninguno'}`, ` con ${suOtro(f)}.`];
  },
  segunda(f, x, i) {
    const n = cuantosPasan(f, i), todas = f.lugares.length, que = `pasaría de ${grados(f.regla.limite)}`;
    return n ? `algún mes ${que} en ${n === todas ? `las ${todas}` : `${n} de ${todas}`} provincias.` : `ningún mes ${que} en ninguna provincia.`;
  },
  gris: ({ regla }) => regla.quePasa,
  enElBoton: (f, x, i) => meses(x.pasa[i].length),
};
const dice = (f) => (f.enSiembras ? papa : otros);

// --- Cómo va este año ---------------------------------------------------------------------------------------------------------------

const QUIEN = { minima: ['las noches', 'estuvieron'], media: ['la temperatura', 'estuvo'], maxima: ['los días', 'estuvieron'] };
const contraLoUsual = (v) => `${grados(Math.abs(v))} ${v < 0 ? 'bajo' : 'sobre'} lo usual`;
const hoyHace = ([hoy, ...otros]) => (otros.every((v) => hoy - v >= 0.1) ? 'Hoy hace más calor que entonces: en' : otros.every((v) => v - hoy >= 0.1) ? 'Hoy hace menos calor que entonces: en' : 'En');
/** El calor de hoy no decide las siembras que vienen si sus noches son de meses después. */
const lasQueCuentan = (l, hasta) => { const de = l.map((s) => s.desde).sort()[0], a = l.map((s) => s.hasta).sort().at(-1); return de > hasta ? ` Para estas siembras cuentan las noches ${deMesAMes([de, a])}.` : ''; };
/** Las mismas semanas de esos dos años: sin esto, 1983 se leía como lo peor que puede pasar. De agosto a diciembre son las de antes de su verano. */
export function esteAnio({ nombres, regla: { variable, casos: { ahora } } }, { lugar, nombre, siembras: l }) {
  const da = ahora?.lugares.find((x) => x.lugar === lugar)?.da, [quien, va] = QUIEN[variable];
  if (!da) return '';
  const esas = ahora.entonces.map((t, i) => (t.hasta.slice(0, 4) === nombres[i + 1] ? `en ${nombres[i + 1]}` : `antes del${i ? '' : ' verano'} de ${nombres[i + 1]}`) + `, ${conSigno(da[i + 1])}`), dia = `${Number(ahora.hasta.slice(8))} de ${mesDe(ahora.hasta)}`;
  return `${hoyHace(da)} las cuatro semanas al ${dia}, ${quien} de ${nombre} ${va} ${contraLoUsual(da[0])}; ${esas.join(', y ')}.${l ? lasQueCuentan(l, ahora.hasta) : ''}`;
}
export const pregunta = (f, x) => dice(f).pregunta(f, x);
/** La respuesta con los dos años, siempre la misma: con uno solo, en el lugar que más pierde, ese se leía como el que viene. Los pedazos impares van resaltados. */
export const titular = (f, x) => dice(f).titular(f, x);
/** El detalle del calor que se escogió. */
export const segunda = (f, x, i) => `${conCual(f, i)}, ${dice(f).segunda(f, x, i)}`;
export const gris = (f) => dice(f).gris(f);
export const enElBoton = (f, x, i) => dice(f).enElBoton(f, x, i);
export const enVoz = (f, x, i) => `${f.nombre} en ${conZona(x)}: ${enElBoton(f, x, i)}. ${segunda(f, x, i)}`;
