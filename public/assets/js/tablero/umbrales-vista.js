// «Umbrales propuestos», en la ventana de cada número: desde cuánto es bajo, medio o alto, qué cambio es medio o alto en cada plazo y, al pie, con qué se decidió. El
// sustento pesa más que los números: se pide al abrir la ventana, y no con la página.
import { html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { medidaDelNumero } from './semaforo.js';
import { cortesDeLugares, cuentaLugares, nivelDeHoy, parDicho, PLAZOS, umbralDe } from './umbrales.js';
import { UMBRALES } from './umbrales-datos.js';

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
const claveDe = (x) => Object.keys(UMBRALES).find((id) => UMBRALES[id] === umbralDe(x));
export function detalleUmbrales(x, filas) {
  const u = umbralDe(x);
  if (!u) return '';
  const hoy = nivelDeHoy(x, filas), [bajo, medio, alto] = tramos(u), otro = medidaDelNumero(x) ? '' : ' Son los del indicador más cercano a este número.';
  return html`<section class="tb-umbrales" data-sustento="${claveDe(x)}"><h3>Umbrales propuestos</h3>
    <p>Los calculamos nosotros y el equipo todavía no los aprueba.${otro} El semáforo tiene su propia regla, que además puede mirar qué tan rápido crece.</p>
    <h4>Nivel, ${u.periodo}</h4><dl class="tb-de-donde">${fila('Bajo', bajo)}${fila('Medio', medio)}${fila('Alto', alto)}${hoy ? fila('Ahora', `${cifra(hoy.valor, u)}: nivel ${hoy.nivel}`) : ''}</dl><p class="tb-pie" data-pie="0"></p>
    <h4>Cambio, si ${u.peor === 'sube' ? 'sube' : 'baja'}</h4><dl class="tb-de-donde tb-plazos">${porPlazo(u).map(([que, dice]) => fila(que, dice))}</dl><p class="tb-pie" data-pie="1"></p>
    <p class="tb-pie">La flecha del número va en gris si mejora o si el cambio es bajo; en ámbar, si es medio, y en rojo, si es alto.${cuentaLugares(x) ? ` Aquí mira cuántos lugares más hay en naranja o rojo: ${cortesDeLugares()}.` : ''}</p></section>`;
}

/** «[nombre](https://…)» como enlace. Todo lo demás se escapa. */
export function conEnlaces(texto) {
  return texto.split(/(\[[^\]]+\]\(https:\/\/[^)\s]+\))/).map((trozo) => {
    const [, nombre, url] = trozo.match(/^\[([^\]]+)\]\((.+)\)$/) || [];
    return url ? html`<a href="${url}" target="_blank" rel="noopener">${nombre}</a>` : html`${trozo}`;
  });
}
const NO_LLEGO = 'No llegó el sustento. Cierre esta ventana y vuelva a abrirla.';
/** Pone el sustento cuando llega, si la ventana sigue en el mismo número. */
export async function traeSustento(ventana, pide = () => import('./umbrales-sustento.js')) {
  const caja = ventana.querySelector('[data-sustento]');
  if (!caja) return;
  const de = await pide().then((m) => m.SUSTENTO[caja.dataset.sustento], () => [NO_LLEGO, '']);
  if (caja.isConnected) caja.querySelectorAll('[data-pie]').forEach((p) => { p.innerHTML = html`${conEnlaces(de[p.dataset.pie])}`.toString(); });
}
