// Los paneles de las pantallas 1 y 2: su orden, su pliegue y lo que se quitó de cada uno. Qué va adentro lo dibuja cada pantalla.
import { html } from '../lib/dom.js';
import { borde, MINIMO, partes } from './anchos.js';
import { deModelo } from './cifras.js';
import { enumera } from './modelo1.js';
import { ejemplo } from './piezas.js';
import { DE_SIEMPRE, esLaUltima, renglones, SE_PLIEGAN, SECCION } from './preferencias.js';

/** Las secciones como van en papel y en la sala, que no siguen la vista de nadie: ahí un título que pliega no haría nada a la vista
 * y le cambiaría la suya a quien mire después. ``pliega``: si se puede plegar. */
export const DISPOSICION = { amanecio: renglones(DE_SIEMPRE, 'amanecio'), viene: renglones(DE_SIEMPRE, 'viene'), plegadas: [], anchos: {}, pliega: false };

/** Qué secciones conoce quien dibuja. ``nombre`` y ``minimo``: {id: …}; ``pliegan``: cuáles se pliegan; ``ultima(plegadas, id)``: si es la única abierta. */
const CON_CUENTA = { nombre: SECCION, minimo: MINIMO, pliegan: SE_PLIEGAN, ultima: esLaUltima };

/** El título es el botón que pliega: su nombre no cambia y el lector de pantalla dice si está abierto. */
const titulo = (id, abierta, de, pliega = true) => html`<h2 id="t-${id}">${pliega && de.pliegan.includes(id) ? html`<button type="button" class="tb-pliega" data-pliega="${id}" aria-expanded="${String(abierta)}" title="${abierta ? 'Plegar a un lado' : 'Abrir'}">${de.nombre[id]}</button>` : de.nombre[id]}</h2>`;

/** Plegada queda una tira con su título y lo que no se puede dejar de saber de ella: cada dato con su cuenta. */
const tira = ({ id, resumen, demo, peor, de }) => html`<section class="tb-panel tb-plegada" data-seccion="${id}" aria-labelledby="t-${id}"><header>${titulo(id, false, de)}${peor || ''}</header>
  <ul class="tb-resumen">${resumen().map(([dato, que, alerta]) => html`<li class="${[alerta && 'tb-ojo', typeof dato === 'string' && dato.length > 14 && 'tb-largo'].filter(Boolean).join(' ')}"><b>${dato}</b> <span>${que}</span></li>`)}</ul>${ejemplo(demo)}</section>`;

const abierta = ({ id, junto, demo, cuerpo, pliega, otras, de }) => html`<section class="tb-panel" data-seccion="${id}" aria-labelledby="t-${id}"><header>${titulo(id, true, de, pliega && otras)}${junto}${ejemplo(demo)}</header>${cuerpo}</section>`;

/** Una tira sin datos lo dice: vacía o en cero se leería como que no pasa nada. */
export const SIN_INTERNO = [['s/d', 'sin datos internos']];

/** Los paneles de una pantalla (``cual``). Una sección que no está en ``son`` no es de esa cuenta: su ancho pasa a las demás. ``anchos``: los de la persona, o ``null`` si el diseño no deja cambiarlos. ``quieta``: se ven y no se cambian, porque se están comparando diseños. ``son``: {id: {junto, demo, cuerpo, resumen}}; ``resumen()``: lo que dice plegada; ``demo``: qué partes de lo
 * que lleva son inventadas. El orden va en la página y no en el estilo: así el teclado y el lector de pantalla siguen lo que se ve. */
export const paneles = (son, { plegadas, pliega, quieta, anchos = {}, normal, ...disposicion }, cual, de = CON_CUENTA) => disposicion[cual].map((ids) => ids.filter((id) => son[id])).filter((ids) => ids.length).map((ids) => {
  const abiertas = ids.filter((id) => !plegadas.includes(id)), con = pliega && !quieta && anchos && cual !== 'viene' ? partes(abiertas, anchos, normal, de.minimo) : null;
  /** Solo entre dos abiertas que van juntas: contra una tira no hay ancho que repartir. */
  const alLado = (id, k) => (con && id in con && ids[k + 1] in con ? borde(id, ids[k + 1], con, de.nombre[id], de.minimo) : '');
  return html`<div class="tb-cols">${ids.map((id, k) => html`${(plegadas.includes(id) ? tira : abierta)({ id, pliega, otras: !de.ultima(plegadas, id), de, ...son[id] })}${alLado(id, k)}`)}</div>`;
});

export const vencidos = (n) => `${n} ${n === 1 ? 'vencido' : 'vencidos'}`;
/** Lo que hay que saber de algo que no se ve: su nivel o su falta, y su cifra con lo que cambió o, si no lleva cifra aparte, lo que
 * dice su fila. Que «es un conteo» no dice nada, y por qué falta un dato está en su detalle. */
const hoy = (x) => [
  ['r1', 'sin_dato', 'atrasado'].includes(x.chip) && deModelo(x.palabra.toLowerCase(), x.modelo),
  x.cifra ? deModelo(x.cifra, x.dichos?.[0]?.clase === 'modelo') : x.chip && x.chip !== 'sin_dato' && deModelo(x.texto, x.modelo),
  x.cifra && x.cambio, x.grande, x.vencidos && vencidos(x.vencidos),
].filter(Boolean).join(', ');
const nombra = (x, extra) => `${x.titulo}${extra ? ` (${extra})` : ''}`;
const seguidos = (l) => enumera(l, l.length);

/** Con tres o más, la lista ocupaba dos renglones para nombrar lo que ya se ve arriba. */
const loQueSigue = (siguen) => {
  if (!siguen.length) return '';
  return siguen.length < 3 ? `Sigue a la vista: ${seguidos(siguen.map((x) => nombra(x, x.porque)))}. ` : `Siguen a la vista ${siguen.length} que quitó: están en alerta o no se quitan. `;
};
/** Lo que la persona quitó de una lista, con su nivel de hoy, y lo que se ve igual, con su motivo. */
export function quitado(que, lista) {
  const { fuera, siguen } = que || { fuera: [], siguen: [] };
  if (!fuera.length && !siguen.length) return '';
  return html`<li class="tb-otros">${fuera.length ? html`Fuera de su vista: ${seguidos(fuera.map((x) => nombra(x, hoy(x))))}. ` : ''}${loQueSigue(siguen)}<button type="button" class="tb-link" data-muestra="${lista}">Mostrar todo<span class="visually-hidden"> lo que quité de ${lista === 'tarjetas' ? 'Frente externo' : 'Frente interno'}</span></button></li>`;
}
