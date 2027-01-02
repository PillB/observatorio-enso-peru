// Un mapa que se acerca: del país al departamento, al distrito y a su ciudad. Es el mismo en todas las pantallas y ventanas: quien tiene un
// mapa lo entrega con ``zoom(id, …)`` y de ahí en adelante este archivo escucha los toques, pide lo que falta y lo dibuja otra vez en su sitio.
// Cada mapa recuerda por su ``id`` dónde quedó, así que una pantalla que se rehace cada minuto no lo devuelve al país.
import { html } from '../lib/dom.js';
import { leyendaMapa } from './mapa.js';
import { almacen } from './zoom-datos.js';
import { aleja, clave, lee, pasa, PAIS } from './zoom-niveles.js';
import { dibujo, eligeCapa, ficha, mandos, ubicados } from './zoom-vista.js';

const puestos = new Map(); // id → lo que entregó quien lo puso
const estados = new Map(); // id → {depto, distrito, ciudad, k}
const VUELVE = 60e3;
/** Mapas que llevan su propio estado, como el de «Cómo amaneció»: aquí solo se escuchan sus mandos. */
const ajenos = new Map();
export const escuchaA = (id, va) => { ajenos.set(id, va); };
const estadoDe = (id) => estados.get(id) || { ...PAIS, k: 0 };
let estaciones = null;

const todos = () => [...document.querySelectorAll('[data-zoom-mapa]')];
const oyen = new Set();
const tienda = almacen({ avisa: () => { todos().forEach(repinta); for (const f of oyen) f(); } });

/** Las cuatro partes de un mapa. ``capas``: [{capa, pais, lugares}]; con una sola no hay qué elegir. */
function partes(id) {
  const { capas, leyenda } = puestos.get(id), e = estadoDe(id), k = Math.min(e.k, capas.length - 1), suya = capas[k], geo = tienda.datos, lugares = ubicados(suya.lugares || [], geo, estaciones);
  return { capas: eligeCapa(capas, k), mandos: mandos(e, geo.capitales), dibujo: dibujo(e, suya, geo, lugares, { falla: tienda.falla(), estaciones }), leyenda: leyenda && suya.leyenda !== false && !suya.capa.sinColor ? leyendaMapa(suya.capa) : '', ficha: ficha(e, suya, geo, lugares, leyenda) };
}
const ORDEN = ['capas', 'mandos', 'dibujo', 'leyenda', 'ficha'];
const CAJA = { capas: 'tb-zoom-c', mandos: 'tb-zoom-m', dibujo: 'tb-mapa-caja', leyenda: 'tb-zoom-l', ficha: 'tb-zoom-ficha' };

/** El mapa, para ponerlo donde va. ``clase``: la de su caja. ``leyenda``: si quien lo pide no pone la suya. ``propio``: lo que se toca se queda en el mapa y la página no lo oye. */
export function zoom(id, { clase = '', propio = false, ...que }) {
  puestos.set(id, que);
  const p = partes(id);
  return html`<div class="tb-zoom${estadoDe(id).depto ? ' tb-zoom-cerca' : ''}" data-zoom-mapa="${id}" ${propio ? html`data-zoom-propio` : ''}>${ORDEN.map((x) => html`<div class="${CAJA[x]}${x === 'dibujo' && clase ? ` ${clase}` : ''}" data-zoom-parte="${x}" ${x === 'ficha' ? html`aria-live="polite"` : ''}>${p[x]}</div>`)}</div>`;
}

/** El mando que tenía el foco, para devolvérselo: al dibujar otra vez se hace de nuevo. */
function conFoco(caja) {
  const a = document.activeElement;
  if (!caja.contains(a)) return '';
  return a.name ? `[name="${a.name}"]` : a.dataset.zoomIr ? '[data-zoom-ir]' : a.dataset.zoomCapa ? `[data-zoom-capa="${a.dataset.zoomCapa}"]` : '';
}
function repinta(caja) {
  const id = caja.dataset.zoomMapa;
  if (!puestos.has(id)) return;
  const p = partes(id), foco = conFoco(caja);
  for (const x of caja.children) { const nuevo = String(p[x.dataset.zoomParte]); if (x.zoomPuesto !== nuevo) x.innerHTML = x.zoomPuesto = nuevo; }
  caja.classList.toggle('tb-zoom-cerca', Boolean(estadoDe(id).depto));
  if (foco && !caja.contains(document.activeElement)) caja.querySelector(foco)?.focus({ preventScroll: true });
  filtra(id);
}

// --- La lista que va con el mapa ---------------------------------------------------------------------------------------------

/** Deja en la lista solo lo que cae en el lugar que se mira, y dice cuántas filas son. La lista es lo que está en la misma ``[data-zoom-lista]``. */
function filtra(id) {
  const caja = document.querySelector(`[data-zoom-lista="${CSS.escape(id)}"]`);
  if (!caja) return;
  const e = estadoDe(id), filas = [...caja.querySelectorAll('[data-cae]')];
  for (const f of filas) f.hidden = !pasa(f.dataset.cae, e);
  for (const d of caja.querySelectorAll('details')) if (e.depto && d.querySelector('[data-cae]:not([hidden])')) d.open = true;
  const cuenta = caja.querySelector('[data-zoom-cuenta]');
  if (cuenta) cuenta.textContent = e.depto && filas.length ? `Abajo, ${filas.filter((f) => !f.hidden).length} de ${filas.length} filas: las de este lugar. «Alejar» las muestra todas.` : '';
}

// --- Los toques --------------------------------------------------------------------------------------------------------------

export function llevaA(id, donde) {
  if (ajenos.has(id)) { ajenos.get(id)(donde); return; }
  const antes = estadoDe(id), nuevo = { ...(donde === 'atras' ? aleja(antes) : lee(donde)), k: antes.k };
  estados.set(id, nuevo);
  tienda.pide(nuevo);
  for (const caja of todos()) if (caja.dataset.zoomMapa === id) { repinta(caja); caja.dispatchEvent(new CustomEvent('zoom-mapa', { bubbles: true, detail: { id, donde: clave(nuevo), antes: clave(antes) } })); }
}
/** Deja un mapa en un lugar antes de dibujarlo, sin avisar. */
export const abreEn = (id, donde) => { const e = { ...lee(donde), k: estadoDe(id).k }; estados.set(id, e); tienda.pide(e); };
export const dondeEsta = (id) => clave(estadoDe(id));
/** Vuelve a poner al día los mapas que se ven y sus listas: al abrir una ventana. */
export const refresca = () => todos().forEach(repinta);
/** Olvida dónde quedaron los mapas que empiezan así: al cerrar una ventana. */
export function olvida(prefijo) { for (const id of [...estados.keys(), ...puestos.keys()]) if (id.startsWith(prefijo)) { estados.delete(id); puestos.delete(id); } }
/** Las coordenadas de las estaciones de ríos, que llegan aparte. */
export const ponEstaciones = (x) => { estaciones = x; todos().forEach(repinta); };
/** Lo que llegó de cerca, para quien dibuja su propio mapa. ``avisa``: cuando llega algo más. */
export const deCerca = (avisa) => { oyen.add(avisa); return { datos: tienda.datos, pide: tienda.pide }; };

/** Qué pide un toque: un mando, un departamento, un distrito o un punto. Un río encima de un distrito no se lo come. */
const SE_TOCA = '[data-zoom-ir], path[data-depto], polygon[data-depto], path[data-distrito], [data-punto], g[data-lista]';
const pideDe = ({ dataset: d }) => d.zoomIr || d.distrito || d.punto || d.depto || d.lista?.split(':')[1];
function queToca(ev, caja) {
  const directo = ev.target.closest(SE_TOCA);
  if (directo || !ev.target.closest('svg')) return directo;
  return document.elementsFromPoint(ev.clientX, ev.clientY).find((x) => caja.contains(x) && x.matches(SE_TOCA));
}
function toca(ev) {
  const caja = ev.target.closest?.('[data-zoom-mapa]');
  if (!caja) return;
  const capa = ev.target.closest('[data-zoom-capa]'), el = capa || queToca(ev, caja), id = caja.dataset.zoomMapa;
  if (!el) return;
  if (caja.hasAttribute('data-zoom-propio')) ev.stopPropagation();
  if (capa) { estados.set(id, { ...estadoDe(id), k: Number(capa.dataset.zoomCapa) }); repinta(caja); } else llevaA(id, pideDe(el));
}
function elige(ev) {
  const caja = ev.target.closest?.('[data-zoom-mapa]');
  if (!caja || !/^zoom-/.test(ev.target.name)) return;
  ev.stopPropagation(); // la página tiene sus propias listas de departamentos
  llevaA(caja.dataset.zoomMapa, ev.target.value);
}
/** En la captura: las páginas detienen sus propios toques antes de que lleguen aquí. Lo que no llegó se vuelve a pedir cada minuto. */
function escucha() {
  document.addEventListener('click', toca, true);
  document.addEventListener('change', elige, true);
  tienda.pide(PAIS);
  setInterval(() => { for (const caja of todos()) tienda.pide(estadoDe(caja.dataset.zoomMapa)); }, VUELVE).unref?.(); // en las pruebas, Node no se queda esperándolo
}
if (globalThis.document?.addEventListener && document.querySelectorAll) escucha();
