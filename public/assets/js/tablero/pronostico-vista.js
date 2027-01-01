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
/** Qué método ganó y por cuánto. Si ganó repetir el último valor, no hay con qué compararlo. */
const porQue = (p) => `${p.modelo.replace(/ \(.*/, '')}: fue el método que menos se equivocó al probarlo en ${p.origenes} semanas ya conocidas, ${enError(p, p.mae)} en promedio${p.modelo === PRIMERO ? '' : `; repetir el último valor, ${enError(p, p.maeIngenuo)}`}.`;
const quePronostica = (p) => (p.foto ? `el promedio por día de los que hay «${p.foto}», y no de los nuevos que cuenta el número,` : p.promedio ? 'el promedio' : p.nuevos ? 'lo nuevo' : 'el total');
/** Lo que el pronóstico mide, si no es lo mismo que el número de al lado: «≈ 31 en curso», «≈ 25.833 más». */
const queMide = (p) => (p.foto ? ` ${p.foto}` : p.nuevos ? ' más' : '');
function conValor(p) {
  return {
    breve: `Próx. sem. ≈ ${enCifra(p, p.valor)}${queMide(p)}`,
    detalle: `${quePronostica(p)} de la semana del ${fechaCorta(p.desde)} al ${fechaCorta(p.hasta)}, con datos hasta el ${fechaCorta(p.corte)}. ${porQue(p)} Es una estimación estadística, no un aviso oficial.`, propio: ', no oficial',
  };
}
const sinValor = (detalle) => ({ breve: 'Pronóstico: aún faltan datos', detalle, propio: '' });
/** Lo que se dice de un número, o ``null`` si no se dice nada: en la tarjeta, solo de los que eligió la persona; en su ventana, de todos los que tienen
 * historia. No cambia el color ni la flecha. */
function dice(x, ahora, enVentana) {
  if (!esPersonalizado(x) && !(enVentana && x.seriePronostico)) return null;
  if (!x.seriePronostico) return sinValor(`Su fuente todavía no da una historia por día o por semana que se pueda comparar. ${SOLO}`);
  const p = pronosticoSemanal(x.seriePronostico, ahora);
  return p.falta ? sinValor(p.falta) : conValor(p);
}
export function vistaPronostico(x, ahora) {
  const p = dice(x, ahora, false);
  return p ? html`<span class="tb-pronostico-num" title="${p.detalle}">${p.breve}</span>` : '';
}
export function notaPronostico(x, ahora) {
  const p = dice(x, ahora, true);
  return p ? html`<p class="tb-nota tb-pronostico-detalle" data-desde="1"><b>${p.breve}</b>${p.propio}<span data-desde="3">: ${p.detalle}</span></p>` : '';
}
