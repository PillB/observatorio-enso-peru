// Alimentos y cosechas (#/publico/alimentos): variaciones críticas, el mapa y qué subió más; debajo, un departamento.
// El documento es una foto con fecha. Cómo se arma y qué falta para que se renueve solo: docs/tablero/alimentos.md.
import { $, html } from '../../lib/dom.js';
import { suma } from '../explica.js';
import { HORA } from '../tiempo.js';
import { revisa, revisaMapa } from './alimentos-documento.js';
import { direccion, pedido, primero, vistaDe } from './alimentos-modelo.js';
import { estaSemana, fichaDeAlimento, sello, titular } from './alimentos-ficha.js';
import { nota } from './alimentos-notas.js';
import { departamento, metodo, secciones } from './alimentos-vistas.js';
import { pide } from './dengue-geo.js';

async function pideMapa(geo) {
  try {
    geo.pais = revisaMapa(await pide('assets/peru-map.json'));
  } catch (e) {
    geo.falla = e.message;
  }
}

const PARTES = { '.ali-titulo': titular, '.ali-semana': estaSemana, '.ali-alimento': fichaDeAlimento, '.ali-depto': departamento };

/** Las secciones las dibuja la vista de la persona, que guarda el foco y el desplazamiento; lo demás se escribe solo si cambió. */
function pinta(e) {
  e.vista.otraVez();
  for (const cual of Object.keys(PARTES)) escribe(e, cual);
}

function escribe(e, cual) {
  const donde = $(cual, e.caja), nuevo = String(PARTES[cual](e));
  if (e.puesto[cual] === nuevo) return;
  donde.innerHTML = e.puesto[cual] = nuevo;
}

function elige(e, codigo, lleva) {
  e.depto = codigo;
  e.anota(direccion(codigo, e.elegida));
  pinta(e);
  if (lleva) { const h = $('.ali-depto h2', e.caja); h.scrollIntoView({ block: 'start' }); h.focus({ preventScroll: true }); }
}

/** Cambia lo que pinta el mapa. ``de``: el departamento que se tocó en una tarjeta, que queda marcado y con su detalle abajo. */
function compara(e, id, de, lleva = true) {
  Object.assign(e, { ficha: '', elegida: id, marcado: de || '', depto: de || e.depto });
  e.anota(direccion(e.depto, id));
  pinta(e);
  if (!lleva) return;
  const caja = $('[data-seccion=ali-mapa]', e.caja), r = caja.getBoundingClientRect();
  if (r.top < 0 || r.top > innerHeight / 2) caja.scrollIntoView({ block: 'start' }); // en un teléfono el mapa está más abajo
}

/** Un alimento sin mapa (el pescado) cambia la ficha y deja el mapa como está. */
function muestra(e, n) {
  e.ficha = n;
  const id = vistaDe({ alimento: n });
  if (pedido(id, e.doc).vista) { compara(e, id, '', false); return; }
  e.anota(direccion(e.depto, id));
  pinta(e);
}
const CAMBIA = { depto: (e, v) => elige(e, v, false), vista: (e, v) => compara(e, v, ''), alimento: muestra, orden: (e, v) => { e.orden = v; pinta(e); } };

function escucha(e) {
  e.caja.addEventListener('click', (ev) => {
    const boton = ev.target.closest('button[data-vista], path[data-depto]');
    if (!boton) return;
    ev.stopPropagation(); // las pantallas con cuenta usan las mismas marcas y no deben moverse
    if (boton.dataset.vista !== undefined) compara(e, boton.dataset.vista, boton.dataset.de);
    else elige(e, boton.dataset.depto, true);
  });
  e.caja.addEventListener('change', (ev) => {
    const { name, value } = ev.target;
    if (!Object.hasOwn(CAMBIA, name)) return;
    CAMBIA[name](e, value);
    $(`[name=${name}]`, e.caja).focus({ preventScroll: true });
  });
}

/** Una pestaña puede quedar abierta días: cada hora, y al volver a ella, se mira otra vez qué fuente ya se atrasó. */
function vigila(e) {
  const mira = () => {
    if (!e.caja.isConnected) { clearInterval(cada); document.removeEventListener('visibilitychange', mira); return; }
    e.ahora = Date.now();
    pinta(e);
  };
  const abreMetodo = () => { if (e.caja.isConnected) $('.ali-metodo', e.caja).open = true; else globalThis.removeEventListener('beforeprint', abreMetodo); };
  globalThis.addEventListener('beforeprint', abreMetodo); // en papel no se puede tocar para abrirlo
  const cada = setInterval(mira, HORA);
  document.addEventListener('visibilitychange', mira);
}

export async function montar(caja, { resto, anota, vista }) {
  const geo = { pais: null, falla: '' }, llegaElMapa = pideMapa(geo), doc = revisa(await pide('assets/tablero/alimentos/precios.json'));
  if (!caja.isConnected) return;
  const { depto, vista: elegida, ficha } = pedido(resto, doc), e = { caja, doc, geo, anota, vista, elegida, marcado: elegida && depto, depto: depto || primero(doc), ficha, orden: 'precio', ahora: Date.now(), puesto: {} };
  caja.innerHTML = String(html`<header class="ali-titulo"></header><div class="ali-arriba"></div><section class="ali-semana tb-panel"></section><section class="ali-alimento"></section><section class="ali-depto"></section>${metodo(doc)}`);
  $('.tb-cab h1', caja.parentElement).textContent = sello(doc);
  vista.dibuja($('.ali-arriba', caja), ({ visibles }) => secciones(e, visibles));
  suma('alimentos', (tipo) => nota(doc, tipo));
  pinta(e);
  escucha(e);
  vigila(e);
  llegaElMapa.then(() => { if (caja.isConnected) vista.otraVez(); }); // las tablas no esperan al mapa
}
