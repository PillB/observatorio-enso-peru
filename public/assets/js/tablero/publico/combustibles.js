// Combustibles (#/publico/combustibles): la mayor alza de cada uno, el mapa y su evolución; debajo, un departamento y los cuadros de apoyo.
// Todo sigue el periodo de los botones de arriba. El documento es una foto con fecha: cómo se arma y qué falta para que se renueve sola,
// en docs/tablero/combustibles-visor.md. Las emergencias y el precio por provincia están en #/publico/combustible (temas.js).
import { $, html } from '../../lib/dom.js';
import { suma } from '../explica.js';
import { HORA } from '../tiempo.js';
import { revisaMapa } from './alimentos-documento.js';
import { cuadros, departamento, internacionales, metodo } from './combustibles-detalle.js';
import { revisa } from './combustibles-documento.js';
import { cercana, marca } from './combustibles-linea.js';
import { direccion, pedido, tarjetas, TODOS } from './combustibles-modelo.js';
import { nota } from './combustibles-notas.js';
import { lineasDe, secciones, titular } from './combustibles-vistas.js';
import { pide } from './dengue-geo.js';

const PARTES = { '.com-titulo': titular, '.com-depto': departamento, '.com-cuadros': cuadros };
const pinta = (e) => e.vista.otraVez();

async function pideMapa(e) {
  try {
    e.geo.pais = revisaMapa(await pide('assets/peru-map.json'));
  } catch (x) {
    e.geo.falla = x.message;
  }
  if (e.caja.isConnected) pinta(e); // las tablas no esperan al mapa
}
/** Los límites de un departamento, una sola vez. Si no llegan, su tabla sigue. */
async function acerca(e, depto) {
  if (e.geo.distritos[depto] || e.geo.pedidos.has(depto)) return;
  e.geo.pedidos.add(depto);
  try {
    const { districts } = await pide(`assets/distritos/${depto}.json`);
    if (!districts) throw new Error('llegó incompleto');
    e.geo.distritos[depto] = districts;
  } catch {
    e.geo.faltan.add(depto);
  }
  if (e.caja.isConnected) pinta(e);
}

function escribe(e, cual) {
  const donde = $(cual, e.caja), nuevo = String(PARTES[cual](e));
  if (e.puesto[cual] === nuevo) return;
  donde.innerHTML = e.puesto[cual] = nuevo;
}
/** Lo que pide la vista de la persona. Lo de abajo se escribe aquí mismo, solo si cambió: así nada queda con otro periodo. */
function alDia(e, suya) {
  e.pide = { ...e.pide, periodo: suya.periodo };
  for (const cual of Object.keys(PARTES)) escribe(e, cual);
  return secciones({ ...e, periodo: suya.periodo }, suya.visibles);
}

function cambia(e, nuevo) {
  const { depto = e.depto, ...suPedido } = nuevo;
  e.pide = { ...e.pide, ...suPedido };
  e.depto = depto || e.depto;
  e.anota(direccion({ ...e.pide, depto: e.depto }));
  pinta(e);
  acerca(e, e.depto);
}
const filtra = (e, name, value) => { const [, id, campo] = name.split(':'); e.filtros[id] = { ...e.filtros[id], [campo]: value }; pinta(e); };
const CAMBIA = {
  producto: (e, q) => cambia(e, { q, medida: q === TODOS ? 'cambio' : e.pide.medida }), medida: (e, medida) => cambia(e, { medida }), depto: (e, depto) => cambia(e, { depto }), tramo: (e, tramo) => { e.tramo = tramo; pinta(e); },
};
function alCambiar(e, { target }) {
  const { name, value } = target, seccion = target.closest('[data-seccion], .com-depto, .com-cuadros');
  if (name.startsWith('filtro:')) filtra(e, name, value);
  else if (Object.hasOwn(CAMBIA, name)) CAMBIA[name](e, value);
  else return;
  // Hay dos listas de departamentos: el foco vuelve a la que se tocó, que pudo dibujarse otra vez.
  const lugar = seccion.dataset.seccion ? `[data-seccion=${seccion.dataset.seccion}]` : `.${seccion.classList[0]}`;
  $(`${lugar} [name="${name}"]`, e.caja)?.focus({ preventScroll: true });
}
function alTocar(e, ev) {
  const el = ev.target.closest('button[data-producto], path[data-depto]');
  if (!el) return;
  ev.stopPropagation(); // las pantallas con cuenta usan las mismas marcas y no deben moverse
  if (el.dataset.depto) { cambia(e, { depto: el.dataset.depto }); return; }
  cambia(e, { q: el.dataset.producto, medida: 'cambio', depto: el.dataset.de });
  const mapa = $('[data-seccion=com-mapa]', e.caja), r = mapa.getBoundingClientRect();
  if (r.top < 0 || r.top > innerHeight / 2) mapa.scrollIntoView({ block: 'start' }); // en un teléfono el mapa está más abajo
}

const SERIES = { precio: lineasDe, internacional: ({ doc }) => internacionales(doc) };
const deLaFigura = (e, figura) => SERIES[figura.dataset.linea](e);
function escuchaLineas(e) {
  e.caja.addEventListener('input', ({ target }) => {
    if (target.name === 'dia') { const figura = target.closest('figure'); marca(figura, deLaFigura(e, figura), Number(target.value)); }
  });
  e.caja.addEventListener('pointermove', ({ target, clientX }) => {
    const svg = target.closest('.com-linea svg');
    if (!svg) return;
    const figura = svg.closest('figure'), r = svg.getBoundingClientRect(), series = deLaFigura(e, figura);
    marca(figura, series, cercana(series, (clientX - r.left) / r.width));
  });
}
function escucha(e) {
  e.caja.addEventListener('click', (ev) => alTocar(e, ev));
  e.caja.addEventListener('change', (ev) => alCambiar(e, ev));
  escuchaLineas(e);
}

/** Una pestaña puede quedar abierta días: cada hora, y al volver a ella, se mira otra vez qué fuente ya se atrasó. */
function vigila(e) {
  const mira = () => {
    if (!e.caja.isConnected) { clearInterval(cada); document.removeEventListener('visibilitychange', mira); return; }
    e.ahora = Date.now();
    pinta(e);
  };
  const cada = setInterval(mira, HORA);
  document.addEventListener('visibilitychange', mira);
  const abreMetodo = () => { if (e.caja.isConnected) $('.com-metodo', e.caja).open = true; else globalThis.removeEventListener('beforeprint', abreMetodo); };
  globalThis.addEventListener('beforeprint', abreMetodo); // en papel no se puede tocar para abrirlo
}

export async function montar(caja, { resto, anota, vista }) {
  const doc = revisa(await pide('assets/tablero/combustibles/visor.json'));
  if (!caja.isConnected) return;
  const { depto, q, medida } = pedido(resto), periodo = vista.periodo();
  const e = { caja, doc, anota, vista, pide: { q, medida, periodo }, depto: depto || (tarjetas(doc, periodo)[0].alto?.c ?? '15'), tramo: 'mes', filtros: {}, geo: { pais: null, falla: '', distritos: {}, pedidos: new Set(), faltan: new Set() }, ahora: Date.now(), puesto: {} };
  caja.innerHTML = String(html`<header class="com-titulo"></header><div class="com-arriba"></div><section class="com-depto"></section><section class="com-cuadros"></section>${metodo(doc)}`);
  suma('combustibles', (id) => nota(doc, id, e.pide.periodo));
  vista.dibuja($('.com-arriba', caja), (suya) => alDia(e, suya));
  escucha(e);
  vigila(e);
  pideMapa(e);
  acerca(e, e.depto);
}
