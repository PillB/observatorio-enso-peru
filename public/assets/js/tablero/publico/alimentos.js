// Alimentos y combustibles (#/publico/alimentos): cinco temas, el mapa y dónde está peor; debajo, un departamento.
// Las vías del documento se renuevan al publicar el sitio; lo demás es una foto con fecha. Cómo se arma: docs/tablero/alimentos.md.
import { $, html } from '../../lib/dom.js';
import { HORA } from '../tiempo.js';
import { revisa, revisaMapa } from './alimentos-documento.js';
import { direccion, panorama, pedido, TEMAS } from './alimentos-modelo.js';
import { departamento, metodo, secciones } from './alimentos-vistas.js';
import { pide } from './dengue-geo.js';

async function documento() {
  return revisa(await pide('assets/tablero/alimentos/panorama.json'), TEMAS.flatMap((t) => t.fuentes));
}

async function pideMapa(geo) {
  try {
    geo.pais = revisaMapa(await pide('assets/peru-map.json'));
  } catch (e) {
    geo.falla = e.message;
  }
}

const PARTES = {
  '.ali-frase': (e) => html`${e.p.frase}`,
  '.ali-depto': (e) => departamento(e.p, e.depto),
};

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
  e.anota(direccion(codigo, e.tema));
  pinta(e);
  if (lleva) { const h = $('.ali-depto h2', e.caja); h.scrollIntoView({ block: 'start' }); h.focus({ preventScroll: true }); }
}

function eligeTema(e, id) {
  e.tema = id === e.tema ? '' : id;
  e.anota(direccion(e.depto, e.tema));
  pinta(e);
}

function escucha(e) {
  e.caja.addEventListener('click', (ev) => {
    const boton = ev.target.closest('[data-tema], [data-ver], path[data-depto]');
    if (!boton) return;
    ev.stopPropagation(); // las pantallas con cuenta usan las mismas marcas y no deben moverse
    if (boton.dataset.tema !== undefined) eligeTema(e, boton.dataset.tema);
    else elige(e, boton.dataset.ver || boton.dataset.depto, true);
  });
  e.caja.addEventListener('change', (ev) => {
    if (ev.target.name !== 'depto') return;
    elige(e, ev.target.value, false);
    $('[name=depto]', e.caja).focus({ preventScroll: true });
  });
}

/** Una pestaña puede quedar abierta días: cada hora, y al volver a ella, se mira otra vez qué fuente ya se atrasó. */
function vigila(e) {
  const mira = () => {
    if (!e.caja.isConnected) { clearInterval(cada); document.removeEventListener('visibilitychange', mira); return; }
    e.p = panorama(e.p.doc, Date.now());
    pinta(e);
  };
  const abreMetodo = () => { if (e.caja.isConnected) $('.ali-metodo', e.caja).open = true; else globalThis.removeEventListener('beforeprint', abreMetodo); };
  globalThis.addEventListener('beforeprint', abreMetodo); // en papel no se puede tocar para abrirlo
  const cada = setInterval(mira, HORA);
  document.addEventListener('visibilitychange', mira);
}

export async function montar(caja, { resto, anota, vista }) {
  const geo = { pais: null, falla: '' }, llegaElMapa = pideMapa(geo), p = panorama(await documento(), Date.now());
  if (!caja.isConnected) return;
  const { depto, tema } = pedido(resto), e = { caja, p, geo, anota, vista, tema, depto: depto || p.filas[0].codigo, puesto: {} };
  caja.innerHTML = String(html`<p class="ali-frase"></p><div class="ali-arriba"></div><section class="ali-depto"></section>${metodo(p)}`);
  vista.dibuja($('.ali-arriba', caja), ({ visibles }) => secciones(e, visibles));
  pinta(e);
  escucha(e);
  vigila(e);
  llegaElMapa.then(() => { if (caja.isConnected) vista.otraVez(); }); // la lista no espera al mapa
}
