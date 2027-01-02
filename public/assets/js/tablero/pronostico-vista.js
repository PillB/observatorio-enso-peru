// El pronóstico de la próxima semana, como se lee en la tarjeta y en la ventana de un número. Solo escribe: el cálculo está en
// pronostico-indicador.js.
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { enSoles } from './cifras.js';
import { pronosticoSemanal, SOLO } from './pronostico-indicador.js';
import { fechaCorta } from './tiempo.js';

/** El número lo eligió la persona, o está en un tema que cambió. */
export const esPersonalizado = (x) => Boolean(x.elegido || x.personalizado);
const enCifra = ({ unidad, promedio }, v) => (unidad === 'S/' ? enSoles(v) : `${fmtNumber(v, promedio ? 1 : 0)}${unidad === '%' ? ' %' : ''}`);
/** Un error sí lleva un decimal: «se equivocó en 0» diría que acierta siempre. */
const enError = ({ unidad }, v) => (unidad === 'S/' ? enSoles(v) : `${fmtNumber(v, 1)}${unidad === '%' ? (fmtNumber(v, 1) === '1' ? ' punto' : ' puntos') : ''}`);
const PRIMERO = 'Último valor';
/** Qué método se usa y por qué. Se queda repetir el último valor mientras otro no se equivoque al menos 10 % menos. */
const porQue = (p) => (p.modelo === PRIMERO
  ? `Se repite el último valor: al probar en ${p.origenes} semanas ya conocidas se equivocó en ${enError(p, p.mae)} en promedio, y ningún otro método lo mejoró en 10 % o más.`
  : `${p.modelo.replace(/ \(.*/, '')}: fue el método que menos se equivocó al probarlo en ${p.origenes} semanas ya conocidas, ${enError(p, p.mae)} en promedio; repetir el último valor, ${enError(p, p.maeIngenuo)}.`);
const quePronostica = (p) => (p.foto ? `el promedio por día de los que hay «${p.foto}», y no de los nuevos que cuenta el número,` : p.promedio ? 'el promedio' : p.nuevos ? 'lo nuevo' : 'el total');
/** Lo que el pronóstico mide, si no es lo mismo que el número de al lado: «≈ 31 en curso», «≈ 25.833 más». */
const queMide = (p) => (p.foto ? ` ${p.foto}` : p.nuevos ? ' más' : '');
/** «(81,9–86,9 %)»: la unidad va una vez. Sin error conocido no hay rango que dar. */
const enRango = (p) => { const [a, b] = p.rango.map((v) => enCifra(p, v)); return a === b ? '' : ` (${a.replace(/ %$/, '')}–${b.replace(/^S\/ /, '')})`; };
/** «≈ 25.833 (21.000–30.000)»: cuánto se espera, sin decir de qué. */
export const cifraPronostico = (p) => `≈ ${enCifra(p, p.valor)}${enRango(p)}`;
function conValor(p) {
  return {
    breve: `Próx. sem. ${cifraPronostico(p)}${queMide(p)}`,
    detalle: `${quePronostica(p)} de la semana del ${fechaCorta(p.desde)} al ${fechaCorta(p.hasta)}, con datos hasta el ${fechaCorta(p.corte)}. ${porQue(p)} ${enRango(p) && 'Entre paréntesis va un rango orientativo: al probarlo en 13 indicadores, unas 3 de cada 4 semanas cayeron dentro; según el indicador, de 6 a 9 de cada 10. '}Es una estimación estadística, no un aviso oficial.`, propio: ', no oficial',
  };
}
const sinValor = (detalle, varia) => ({ breve: varia ? 'Pronóstico: aún no es confiable' : 'Pronóstico: aún faltan datos', detalle, propio: '' });
/** Lo que se dice de un número, o ``null`` si no se dice nada: en la tarjeta, solo de los que eligió la persona; en su ventana, de todos los que tienen
 * historia. No cambia el color ni la flecha. */
function dice(x, ahora, enVentana) {
  if (!esPersonalizado(x) && !(enVentana && x.seriePronostico)) return null;
  if (!x.seriePronostico) return sinValor(`Su fuente todavía no da una historia por día o por semana que se pueda comparar. ${SOLO}`);
  const p = pronosticoSemanal(x.seriePronostico, ahora);
  return p.falta ? sinValor(p.falta, p.varia) : conValor(p);
}
export function vistaPronostico(x, ahora) {
  const p = dice(x, ahora, false);
  return p ? html`<span class="tb-pronostico-num" title="${p.detalle}">${p.breve}</span>` : '';
}
export function notaPronostico(x, ahora) {
  const p = dice(x, ahora, true);
  return p ? html`<p class="tb-nota tb-pronostico-detalle" data-desde="1"><b>${p.breve}</b>${p.propio}<span data-desde="3">: ${p.detalle}</span></p>` : '';
}
