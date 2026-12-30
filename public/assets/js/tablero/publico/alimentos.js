// Alimentos y combustibles (#/publico/alimentos): cinco temas, el mapa y dónde está peor; debajo, un departamento.
// Las vías del documento se renuevan al publicar el sitio; lo demás es una foto con fecha. Cómo se arma: docs/tablero/alimentos.md.
import { $, $$, html } from '../../lib/dom.js';
import { HORA } from '../tiempo.js';
import { revisa, revisaMapa } from './alimentos-documento.js';
import { direccion, panorama, pedido, TEMAS } from './alimentos-modelo.js';
import { departamento, mapa, metodo, ranking, temas } from './alimentos-vistas.js';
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
  '.ali-temas': (e) => temas(e.p, e.tema),
  '.ali-mapa': (e) => mapa(e.p, e.tema, e.geo),
  '.ali-ranking': (e) => ranking(e.p, e.depto),
  '.ali-depto': (e) => departamento(e.p, e.depto),
};

/** Escribe solo lo que cambió, y devuelve el foco al mismo botón: quien usa el teclado no pierde su lugar. */
function pinta(e, ...cuales) {
  const activo = document.activeElement, enfocado = e.caja.contains(activo) ? Object.entries(activo.dataset)[0] : null;
  for (const cual of cuales.length ? cuales : Object.keys(PARTES)) escribe(e, cual);
  if (enfocado && !activo.isConnected) reenfoca(e.caja, enfocado);
}

function escribe(e, cual) {
  const donde = $(cual, e.caja), nuevo = String(PARTES[cual](e));
  if (e.puesto[cual] === nuevo) return;
  const corre = $('.ali-corre', donde)?.scrollTop;
  donde.innerHTML = e.puesto[cual] = nuevo;
  if (corre) $('.ali-corre', donde).scrollTop = corre; // la lista sigue donde estaba
}

const reenfoca = (caja, [marca, valor]) => $$(`[data-${marca}]`, caja).find((x) => x.dataset[marca] === valor)?.focus({ preventScroll: true });

function elige(e, codigo, lleva) {
  e.depto = codigo;
  e.anota(direccion(codigo, e.tema));
  pinta(e, '.ali-ranking', '.ali-depto');
  if (lleva) { const h = $('.ali-depto h2', e.caja); h.scrollIntoView({ block: 'start' }); h.focus({ preventScroll: true }); }
}

function eligeTema(e, id) {
  e.tema = id === e.tema ? '' : id;
  e.anota(direccion(e.depto, e.tema));
  pinta(e, '.ali-temas', '.ali-mapa');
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

export async function montar(caja, { resto, anota }) {
  const geo = { pais: null, falla: '' }, llegaElMapa = pideMapa(geo), p = panorama(await documento(), Date.now());
  if (!caja.isConnected) return;
  const { depto, tema } = pedido(resto), e = { caja, p, geo, anota, tema, depto: depto || p.filas[0].codigo, puesto: {} };
  caja.innerHTML = String(html`<p class="ali-frase"></p><div class="ali-arriba"><section class="tb-panel ali-temas"></section><section class="tb-panel ali-mapa"></section><section class="tb-panel ali-ranking"></section></div><section class="ali-depto"></section>${metodo(p)}`);
  pinta(e);
  escucha(e);
  vigila(e);
  llegaElMapa.then(() => { if (caja.isConnected) pinta(e, '.ali-mapa'); }); // la lista no espera al mapa
}
