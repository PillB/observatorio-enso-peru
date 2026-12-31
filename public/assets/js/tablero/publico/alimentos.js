// Alimentos y cosechas (#/publico/alimentos): variaciones críticas, el mapa y qué subió más; debajo, los indicadores, un alimento y un departamento.
// Todo sigue el periodo de los botones de arriba. Lo elegido por cada persona lo guarda ../pantalla-suya.js; aquí se calcula y se dibuja.
// El documento es una foto con fecha. Cómo se arma y qué falta para que se renueve solo: docs/tablero/alimentos.md.
import { $, html } from '../../lib/dom.js';
import { suma } from '../explica.js';
import { HORA } from '../tiempo.js';
import { revisa, revisaMapa } from './alimentos-documento.js';
import { clave, direccion, laVista, pedido, primero, vistaDe } from './alimentos-modelo.js';
import { estaSemana, fichaDeAlimento, sello, titular } from './alimentos-ficha.js';
import { generales, notaDeNumero } from './alimentos-generales.js';
import { revisaGenerales } from './alimentos-indicadores.js';
import { mandosDeAlimentos } from './alimentos-armador.js';
import { nota } from './alimentos-notas.js';
import { corteDe, enPeriodo, revisaPeriodos } from './alimentos-periodos.js';
import { sigueSenales } from './alimentos-senales.js';
import { departamento, metodo, secciones } from './alimentos-vistas.js';
import { pide } from './dengue-geo.js';

async function pideMapa(geo) {
  try {
    geo.pais = revisaMapa(await pide('assets/peru-map.json'));
  } catch (e) {
    geo.falla = e.message;
  }
}

/** Un archivo que completa la página: si no llega o no se entiende, lo demás sigue y se dice cuál faltó. */
async function pideOtro(ruta, lee) {
  try {
    return { es: lee(await pide(ruta)), falla: '' };
  } catch (e) {
    return { es: null, falla: e.message };
  }
}

const PARTES = { '.ali-titulo': titular, '.ali-generales': generales, '.ali-semana': estaSemana, '.ali-alimento': fichaDeAlimento, '.ali-depto': departamento };

const pinta = (e) => e.vista.otraVez();
const CASILLAS = { senales: (e, si) => { e.sinSenales = !si; pinta(e); } };

/** Lo que pide la vista de la persona: las tres secciones, con su periodo y lo que eligió. Lo de abajo se escribe aquí mismo, solo si cambió: así nada queda con otro periodo. */
function alDia(e, suya) {
  const corte = corteDe(suya.periodo, suya.opciones.comparacion);
  Object.assign(e, { suya, senales: e.leeSenales(e.ahora), doc: e.cortes[corte] ??= conCosechas(enPeriodo(e.base, e.per.es, corte), e.extra.es) });
  for (const cual of Object.keys(PARTES)) escribe(e, cual);
  return secciones(e, suya.visibles);
}
const conCosechas = (doc, extra) => (extra ? { ...doc, cosechas: extra.riesgo } : doc);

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
  pinta(e);
}
/** La misma vista con otra medida: «papa», «papa-anual», «papa-soles». */
const mide = (e, v) => { const x = laVista(e.doc, e.elegida); compara(e, `${clave(x.alimento)}${v === 'cambio' ? '' : `-${v}`}`, ''); };
const CAMBIA = { medida: mide, depto: (e, v) => elige(e, v, false), vista: (e, v) => compara(e, v, ''), alimento: muestra, orden: (e, v) => { e.orden = v; pinta(e); } };

function escucha(e) {
  e.caja.addEventListener('click', (ev) => {
    const boton = ev.target.closest('button[data-vista], path[data-depto]');
    if (!boton) return;
    ev.stopPropagation(); // las pantallas con cuenta usan las mismas marcas y no deben moverse
    if (boton.dataset.vista !== undefined) compara(e, boton.dataset.vista, boton.dataset.de);
    else elige(e, boton.dataset.depto, true);
  });
  e.caja.addEventListener('change', (ev) => {
    const { name, value, checked } = ev.target;
    if (Object.hasOwn(CASILLAS, name)) { CASILLAS[name](e, checked); $(`[name=${name}]`, e.caja).focus({ preventScroll: true }); return; }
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
  const geo = { pais: null, falla: '' }, llegaElMapa = pideMapa(geo);
  const [base, per, extra] = await Promise.all([pide('assets/tablero/alimentos/precios.json').then(revisa), pideOtro('assets/tablero/alimentos/periodos.json', revisaPeriodos), pideOtro('assets/tablero/alimentos/generales.json', revisaGenerales)]);
  if (!caja.isConnected) return;
  const { depto, vista: elegida } = pedido(resto, conCosechas(base, extra.es)), e = { caja, base, doc: base, per, extra, cortes: {}, geo, anota, vista, elegida, marcado: elegida && depto, depto: depto || primero(base), ficha: '', orden: 'precio', ahora: Date.now(), puesto: {} };
  caja.innerHTML = String(html`<header class="ali-titulo"></header><div class="ali-arriba"></div><section class="ali-generales" aria-label="Indicadores de alimentación"></section><section class="ali-semana tb-panel"></section><section class="ali-alimento"></section><section class="ali-depto"></section>${metodo(enPeriodo(base, per.es, 'mes'))}`);
  $('.tb-cab h1', caja.parentElement).textContent = sello(base);
  suma('alimentos', (tipo) => notaDeNumero(e, tipo) ?? nota(e.doc, tipo));
  e.leeSenales = sigueSenales(caja, () => pinta(e));
  vista.dibuja($('.ali-arriba', caja), (suya) => alDia(e, suya), mandosDeAlimentos(() => ({ doc: e.doc, extra: e.extra.es, ahora: e.ahora })));
  escucha(e);
  vigila(e);
  llegaElMapa.then(() => { if (caja.isConnected) vista.otraVez(); }); // las tablas no esperan al mapa
}
