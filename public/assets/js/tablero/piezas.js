// Piezas de HTML que comparten las dos pantallas. Todo texto que viene de un documento pasa por ``html`` (lib/dom.js).
import { html, safeUrl } from '../lib/dom.js';
import { cuando, cuandoFue } from './tiempo.js';

/** La etiqueta de estado: color o trama, y siempre su palabra. ``tipo``: r0 a r3, conteo, atrasado, sin_dato o vencido. */
/** El «%» no se queda solo al empezar un renglón. */
export const sinPartir = (t) => String(t).replace(/ %/g, '\u00a0%');
export const chip = (tipo, palabra) => html`<span class="tb-chip tb-${tipo}">${palabra}</span>`;

/** El color de un semáforo, sin su palabra a la vista. Cada nivel tiene además su forma, para quien no distingue los colores y para lo impreso: cuadrado
 * rojo, rombo naranja o ámbar, barra amarilla, círculo verde. Relleno, lo pone una institución; en contorno, el equipo. ``rango`` null: sin color. */
const FORMA = { 3: 'M2 2h12v12H2z', 2: 'M8 .8 15.2 8 8 15.2.8 8z', 1: 'M1.2 5h13.6v6H1.2z', 0: 'M8 1.5a6.5 6.5 0 1 1 0 13 6.5 6.5 0 0 1 0-13z' };
export const luz = (rango, palabra, equipo = false) => html`<span class="tb-luz tb-luz-${rango ?? 'nada'}${equipo ? ' tb-luz-equipo' : ''}"><svg viewBox="-1 -1 18 18" aria-hidden="true" focusable="false"><path d="${FORMA[rango] || 'M2 8h12'}"/></svg><span class="visually-hidden">${palabra}</span></span>`;

/** Cuánto mide una cifra, en medias cifras: un punto o una coma ocupan un tercio. La más larga de un tema da el ancho de todas, y así sus textos
 * empiezan en la misma línea. Una clase y no un estilo: la página no admite estilos en el HTML. */
const mide = (grande) => [...String(grande)].reduce((n, c) => n + (/[.,\s]/.test(c) ? 0.35 : 1), 0);
export const anchoDe = (numeros) => `tb-w-${Math.min(14, Math.max(2, ...numeros.map((x) => Math.round(mide(x.grande) * 2))))}`;

/** El color solo dice el nivel de una institución. «No cuadra» no es un nivel: va en tinta, no en naranja. */
export const chipResultado = (r) => (r === 'no_cuadra' ? chip('nocuadra', 'No cuadra') : chip('sin_dato', 'Falta dato'));

/** ``boletin``: el dato es de una edición semanal o mensual, y la fecha dice hasta dónde llega, no cuándo pasó. */
export const hora = (iso, ahora, boletin = false) => (iso ? html`<time class="tb-hora" datetime="${iso}">${boletin ? html`<small>corte</small> ` : ''}${(boletin ? cuando : cuandoFue)(iso, ahora)}</time>` : html`<span class="tb-hora">—</span>`);

export const enlace = (url, texto) => (url ? html`<a href="${safeUrl(url)}" target="_blank" rel="noopener noreferrer">${texto}<span class="visually-hidden"> (se abre en otra pestaña)</span></a>` : '');

/** Cierra la ventana y la vacía: lo que mostró no queda en la página. */
export function cierraDetalle(dialogo) {
  if (dialogo.open) dialogo.close();
  dialogo.replaceChildren();
}

const PARTE = { externo: 'Frente externo', interno: 'Frente interno', prospectiva: 'Lluvia prevista' };

/** Qué es de ejemplo entre las partes que se muestran, con su nombre: un «Datos de ejemplo» a secas al lado de un aviso de
 * verdad haría dudar del aviso. Si lo son todas, no hace falta nombrarlas; si ninguna, ''. */
export function dichoEjemplo(demo) {
  const son = Object.keys(PARTE).filter((k) => demo[k]);
  if (!son.length) return '';
  return Object.values(demo).every(Boolean) ? 'Datos de ejemplo' : `${son.map((k) => PARTE[k]).join(' y ')}: datos de ejemplo`;
}

export function ejemplo(demo, clase = '') {
  const dice = dichoEjemplo(demo);
  return dice ? html`<span class="tb-ejemplo ${clase}">${dice}</span>` : '';
}

/** En una ventana, lo que el nivel de texto esconde se puede ver sin cambiarlo. Sale solo si hay algo escondido (tablero-lectura.css). */
const VER_TODO = html`<button type="button" class="tb-link tb-ver-todo" data-todo-el-texto>Ver todo el texto</button>`;
export function verTodo(dialogo) {
  dialogo.dataset.todo = '';
  dialogo.querySelector('h2')?.focus();
}

/** Una ventana de detalle: título, contenido y cerrar. ``demo``: qué partes de lo que muestra son inventadas. Devuelve el foco a donde estaba (``dialog`` modal del navegador). */
export function abrirDetalle(dialogo, titulo, cuerpo, demo) {
  delete dialogo.dataset.todo;
  dialogo.innerHTML = html`
    <header class="tb-dialogo-cab"><h2 id="detalle-titulo" tabindex="-1">${titulo}</h2>${ejemplo(demo)}<button type="button" class="tb-btn" data-cerrar>Cerrar</button></header>
    <div class="tb-dialogo-cuerpo" tabindex="0" role="region" aria-label="Detalle">${cuerpo}${VER_TODO}</div>`.toString();
  if (!dialogo.open) dialogo.showModal();
  dialogo.querySelector('#detalle-titulo').focus();
}
