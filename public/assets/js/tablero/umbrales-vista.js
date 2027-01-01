// «Qué es bajo, medio y alto», en la ventana de cada número: desde cuánto lo es, y qué cambio es medio o alto en cada plazo. Con qué se decidió cada uno, y que el equipo
// todavía no los aprueba, va en docs/tablero/umbrales/: es para quien los revisa, no para quien lee la cifra.
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { medidaDelNumero } from './semaforo.js';
import { cortesDeLugares, cuentaLugares, nivelDeHoy, parDicho, PLAZOS, umbralDe } from './umbrales.js';

const NOMBRE = { dia: 'En un día', semana: 'En una semana', mes: 'En un mes', ano: 'Frente al año pasado' };
const UNIDAD = { '%': ' %', 'soles por kilo': ' soles', nivel: '' };
const cifra = (v, u) => (u.unidad === 'nivel' ? { 2: 'naranja', 3: 'rojo' }[v] : `${fmtNumber(v, 2)}${u.mira === 'anual' ? ' %' : UNIDAD[u.unidad] ?? ''}`);
/** «menos de 57», «de 57 a menos de 79» y «79 o más»; al revés si lo malo es que baje. */
function tramos(u) {
  const [medio, alto] = u.nivel.map((v) => cifra(v, u));
  if (u.unidad === 'nivel') return ['amarillo', medio, alto];
  return u.peor === 'sube' ? [`menos de ${medio}`, `de ${medio} a menos de ${alto}`, `${alto} o más`] : [`más de ${medio}`, `de ${medio} a más de ${alto}`, `${alto} o menos`];
}
const fila = (que, dice) => html`<div><dt>${que}</dt><dd>${dice}</dd></div>`;
/** Los plazos con los mismos cortes van en un renglón. */
export function porPlazo(u) {
  const son = [];
  u.cambio.forEach((c, k) => { const dice = parDicho(c, u), va = son.find((s) => s.dice === dice); if (va) va.plazos.push(NOMBRE[PLAZOS[k]]); else son.push({ dice, plazos: [NOMBRE[PLAZOS[k]]] }); });
  return son.map(({ plazos, dice }) => [plazos.length === PLAZOS.length ? 'En cualquier plazo' : plazos.map((p, k) => (k ? p[0].toLowerCase() + p.slice(1) : p)).join('; '), dice]);
}
/** Que no son oficiales se dice siempre: cambia cuánto pesa la cifra. */
const DE_QUIEN = { oficial: 'El nivel es el oficial. Qué cambio es medio o alto es un criterio del equipo.', equipo: 'Es un criterio del equipo, no un aviso oficial.' };
export function detalleUmbrales(x, filas) {
  const u = umbralDe(x);
  if (!u) return '';
  const hoy = nivelDeHoy(x, filas), [bajo, medio, alto] = tramos(u), otro = medidaDelNumero(x) ? '' : ' Son los del indicador más cercano a este número.';
  return html`<section class="tb-umbrales" data-desde="2"><h3>Qué es bajo, medio y alto</h3>
    <p>${DE_QUIEN[u.base] || DE_QUIEN.equipo} <span data-desde="3">${otro} El semáforo puede dar otro color, porque también mira qué tan rápido crece.</span></p>
    <h4>Nivel, ${u.periodo}</h4><dl class="tb-de-donde">${fila('Bajo', bajo)}${fila('Medio', medio)}${fila('Alto', alto)}${hoy ? fila('Ahora', `${cifra(hoy.valor, u)}: nivel ${hoy.nivel}`) : ''}</dl>
    <h4>Cambio, si ${u.peor === 'sube' ? 'sube' : 'baja'}</h4><dl class="tb-de-donde tb-plazos">${porPlazo(u).map(([que, dice]) => fila(que, dice))}</dl>
    <p class="tb-pie" data-desde="3">La flecha del número va en gris si mejora o si el cambio es bajo; en ámbar, si es medio, y en rojo, si es alto.${cuentaLugares(x) ? ` Aquí mira cuántos lugares más hay en naranja o rojo: ${cortesDeLugares()}.` : ''}</p></section>`;
}
