// «Cómo se conecta»: la pantalla. Hoy trae «¿De dónde dejó de llegar?». Pide el documento, lo revisa con documento.js y mueve las semanas.
import { $, html } from '../../lib/dom.js';
import { revisaMapa } from '../publico/alimentos-documento.js';
import { pide } from '../publico/dengue-geo.js';
import { pintor } from '../redibujo.js';
import { revisa } from './documento.js';
import { enPlano, mapa } from './origen-mapa.js';
import { caso, corte, entre, mayores, primera, tomas, tope, VENTANAS } from './origen-modelo.js';
import { bajando, echados, guia } from './origen-tubos.js';
import { cien, despues, dicho, filas, fuente, llegada, semanaDe, sinMedir, tabla, tiempo, tubos } from './origen-vistas.js';

const ANCHA = '(min-width: 1000px)', QUIETO = '(prefers-reduced-motion: reduce)';
/** Cuánto dura cada semana al reproducir. Son 23 pasos: pasa de cinco segundos, y por eso «Pausa» está siempre a la vista. */
const PASO = 420;

/** El lugar que se mira al abrir: el que más dejó de mandar, si hay algo que contar de él. */
function bajoMas(o) {
  const c = corte(o, [], o.semanas.length - 1, VENTANAS[0]);
  return ['falta', 'otro-origen'].includes(caso(c)) ? c.bajaron[0].lugar : '';
}
/** Un pronóstico sale solo si ganó su prueba: lo dice el documento, y documento.js lo revisa. */
const seMuestra = (p) => p.publicable;
/** Lo de un alimento que no cambia con la semana. */
function prepara(doc, origen) {
  const nodo = doc.nodos.find((n) => n.id === origen.nodo), id = origen.nodo.replace(/^abasto-/, ''), cual = bajoMas(origen);
  return { id, origen, nodo, nombre: nodo.nombre.split(' ')[0], precio: doc.nodos.find((n) => n.id === `precio-${id}`), primero: cual, abierta: '', lista: tomas(origen), enlaces: doc.enlaces.filter((e) => e.evidencia === 'sin-dato' && [origen.nodo, `precio-${id}`].includes(e.a) && e.de !== origen.nodo).map((e) => ({ ...e, nodo: doc.nodos.find((n) => n.id === e.de) })), pronostico: doc.pronosticos.find((p) => p.nodo === `precio-${id}` && seMuestra(p)) };
}
const actual = (e) => e.son.find((a) => a.id === e.alimento) ?? e.son[0];
const corteDe = (a, i, n) => corte(a.origen, a.lista, i, n);
const fechas = (a) => a.origen.semanas;

const pestana = (e) => (a) => html`<button type="button" data-alimento="${a.id}" aria-pressed="${String(a.id === e.alimento)}">${a.nombre} <small>${cien(corteDe(a, e.i, e.n).cambio)}</small></button>`;
const VENTANA = { 4: 'Cuatro semanas', 1: 'Una semana' };
const mandos = (e) => html`<div class="cad-mandos"><div class="tb-periodo" role="group" aria-label="Alimento">${e.son.map(pestana(e))}</div><div class="tb-periodo" role="group" aria-label="Cuántas semanas se juntan">${VENTANAS.map((n) => html`<button type="button" data-ventana="${n}" aria-pressed="${String(n === e.n)}">${VENTANA[n]}</button>`)}</div></div>`;

/** El total de Lima o el lugar elegido, con sus 26 semanas. */
function mirado(a, e) {
  const x = [...a.lista, ...a.origen.departamentos].find((y) => y.lugar === e.puesta);
  if (x) return x;
  const en = new Map(a.nodo.serie), usual = (i) => a.origen.departamentos.reduce((s, d) => (d.usual[i] === null ? s : (s ?? 0) + d.usual[i]), null);
  return { lugar: '', nombre: 'Todo lo que entra a Lima', serie: fechas(a).map((f) => en.get(f) ?? null), usual: fechas(a).map((_, i) => usual(i)) };
}

const apagado = (si) => (si ? html`aria-disabled="true"` : '');
function botones(e, a) {
  const ultima = e.i === fechas(a).length - 1;
  return html`<button type="button" class="tb-btn tb-btn-1" data-mueve="toca">${e.toca ? '❚❚ Pausa' : ultima ? `▶ Ver las ${fechas(a).length} semanas` : '▶ Seguir'}</button><button type="button" class="tb-btn" data-mueve="-1" aria-label="Semana anterior" ${apagado(e.i <= primera(e.n))}>‹</button><button type="button" class="tb-btn" data-mueve="1" aria-label="Semana siguiente" ${apagado(ultima)}>›</button>`;
}
const CLAVE = [['hay', 'llegó'], ['falta', 'suele llegar y no llegó'], ['demas', 'llegó de más']];
function pagina(e) {
  const a = actual(e), c = corteDe(a, e.i, e.n), fecha = fechas(a)[e.i];
  return html`${mandos(e)}
  <section class="tb-panel cad-panel"><div class="cad-dice"><p class="cad-semana">${semanaDe(fechas(a), e.i, e.n)}</p>${dicho(c, a.nombre)}${fecha === fechas(a).at(-1) ? despues(a.precio) : ''}</div>
    <div class="cad-maquina"><div class="cad-mapa" data-aparte></div>${filas(c, e.puesta)}<div class="cad-tubos" data-aparte></div>${sinMedir(a.enlaces)}<div class="cad-lima">${llegada(c, a.precio, fecha)}</div></div>
    <p class="cad-clave">${CLAVE.map(([id, dice]) => html`<span><i class="cad-c-${id}"></i>${dice}</span>`)}<span>Toque un lugar para ver sus semanas; un departamento, también para abrirlo.</span></p>
    ${tiempo({ x: mirado(a, e), precio: a.precio, fechas: fechas(a), i: e.i, n: e.n, desde: primera(e.n), botones: botones(e, a), p: a.pronostico })}</section>
  <details class="cad-datos"><summary>La tabla y cómo se cuenta</summary>${tabla(c)}
    <p>«Lo usual» es el promedio de la misma época, dos semanas a cada lado, en los cinco años anteriores. El lugar es desde donde se despachó la carga, que casi siempre es donde se cosechó. Es una resta: dice de dónde llegó menos, no por qué.</p></details>
  <p class="tb-nota">${fuente(a.nodo)}. Semanas de lunes a domingo, hasta el ${semanaDe(fechas(a), fechas(a).length - 1, 1).split('–').at(-1)}.</p>`;
}

/** Del punto de cada lugar en el mapa a su fila, en los píxeles de los tubos. */
function guias(e, c, marco, en) {
  const pais = $('.cad-pais', e.caja)?.getBoundingClientRect(), lista = $('.cad-tomas', e.caja).getBoundingClientRect();
  if (!pais?.width) return [];
  const z = Math.min(pais.width / e.pais.width, pais.height / e.pais.height), x0 = pais.left + (pais.width - z * e.pais.width) / 2 - marco.left, y0 = pais.top + (pais.height - z * e.pais.height) / 2 - marco.top;
  return c.tomas.map((x, k) => { if (x.lat === undefined || x.resto) return ''; const [px, py] = enPlano(e.pais.lonLat, x); return guia([x0 + z * px, y0 + z * py], [lista.left - marco.left - 2, en[k]]); }).filter(Boolean);
}
/** Los tubos se dibujan después de que la página puso las filas: salen de donde quedó cada una. El tronco baja si arriba no cabe lo que falta medir. */
function ponTubos(e, c) {
  const a = actual(e), lugar = $('.cad-tubos', e.caja), marco = lugar.getBoundingClientRect(), ancha = matchMedia(ANCHA).matches;
  const en = [...e.caja.querySelectorAll('.cad-toma')].map((x) => { const r = x.getBoundingClientRect(); return r.top + r.height / 2 - marco.top; });
  const medidas = { ancho: Math.round(marco.width), alto: Math.round(marco.height), en, k: e.k }, libre = $('.cad-falta', e.caja).offsetHeight + 12;
  const d = ancha ? echados(c, { ...medidas, boca: marco.width * 0.56, libre }) : bajando(c, { ...medidas, baja: 34 });
  if (e.pais) $('.cad-mapa', e.caja).innerHTML = String(mapa(e.pais, c.tomas, Math.max(...a.altas), e.puesta));
  lugar.innerHTML = String(tubos(d, c.tomas, e.puesta, ancha && e.pais ? guias(e, c, marco, en) : []));
  if (ancha) for (const [que, v] of Object.entries(d.entra)) $('.cad-maquina', e.caja).style.setProperty(`--${que}`, `${Math.round(v)}px`);
}
/** Cuánto mide el tronco lleno: en una pantalla baja, lo que deja ver todo sin desplazarse. */
const GRUESO = 124, CRECE = 0.25, BAJA = 768;
const grueso = (e) => (matchMedia(ANCHA).matches ? GRUESO + Math.max(0, innerHeight - BAJA) * CRECE : $('.cad-tubos', e.caja).clientWidth * 0.78);
/** La escala es una por alimento y no cambia con la semana. Cada fila reserva el sitio de su tubo más ancho. */
function escala(e) {
  const a = actual(e), semanas = fechas(a).length;
  a.altas = mayores(a.lista, semanas, e.n);
  e.k = grueso(e) / tope(a.lista, semanas, e.n);
  e.caja.style.setProperty('--desde', primera(e.n));
  e.caja.querySelectorAll('.cad-toma').forEach((x, i) => x.style.setProperty('min-height', `${Math.round(a.altas[i] * e.k + 4)}px`));
}
function pinta(e) {
  e.pintor.pinta(String(pagina(e)));
  escala(e);
  ponTubos(e, corteDe(actual(e), e.i, e.n));
}

// --- Las semanas ----------------------------------------------------------------------------------------------------------

const sinMover = () => matchMedia(QUIETO).matches || document.documentElement.dataset.quieto === 'si';
function para(e) { cancelAnimationFrame(e.cuadro); e.toca = false; }
function va(e, i) {
  const fin = fechas(actual(e)).length - 1;
  e.i = Math.max(primera(e.n), Math.min(fin, i));
}
/** Entre semana y semana solo se mueven los tubos; las cifras cambian de una vez al llegar. */
function cuadro(e, hora) {
  if (!e.caja.isConnected || !e.toca) return;
  const a = actual(e), parte = Math.min(1, (hora - e.desde) / PASO);
  if (parte < 1) ponTubos(e, entre(corteDe(a, e.i, e.n), corteDe(a, e.i + 1, e.n), parte));
  else { va(e, e.i + 1); e.desde = hora; if (e.i === fechas(a).length - 1) para(e); pinta(e); }
  if (e.toca) e.cuadro = requestAnimationFrame((h) => cuadro(e, h));
}
function toca(e) {
  if (e.toca) { para(e); pinta(e); return; }
  if (e.i === fechas(actual(e)).length - 1) va(e, 0);
  e.toca = true;
  pinta(e);
  e.cuadro = requestAnimationFrame((h) => { e.desde = h; cuadro(e, h); });
}

const abre = (a, id) => { a.abierta = id; a.lista = tomas(a.origen, id); };
const HACE = {
  alimento: (e, id) => { para(e); e.alimento = id; abre(actual(e), ''); e.puesta = actual(e).primero; e.anota(id); },
  ventana: (e, n) => { e.n = Number(n); va(e, e.i); },
  toma: (e, id) => { const a = actual(e); if (id.length === 2) abre(a, a.abierta === id || e.puesta !== id ? '' : id); e.puesta = id; },
  mueve: (e, paso) => { para(e); va(e, e.i + Number(paso)); },
};
function alTocar(e, ev) {
  const el = ev.target.closest('[data-alimento], [data-ventana], [data-toma], [data-mueve]'), [que, valor] = el ? Object.entries(el.dataset)[0] : [];
  if (!el) return;
  if (valor === 'toca') { toca(e); return; }
  HACE[que](e, valor);
  pinta(e);
}

export async function montar(caja, { resto = '', anota = () => {} } = {}) {
  const doc = revisa(await pide('assets/tablero/cadenas/cadenas.json'));
  if (!caja.isConnected) return;
  const son = doc.origenes.map((o) => prepara(doc, o)), n = VENTANAS[0];
  const e = { caja, doc, son, anota, alimento: son.some((a) => a.id === resto) ? resto : son[0].id, n, i: son[0].origen.semanas.length - 1, puesta: '', toca: false, pintor: pintor(caja), pais: null, k: 0 };
  e.puesta = actual(e).primero;
  pinta(e);
  caja.addEventListener('click', (ev) => alTocar(e, ev));
  caja.addEventListener('input', ({ target }) => { if (target.name === 'semana') { para(e); va(e, Number(target.value)); pinta(e); } });
  new ResizeObserver(() => { if (caja.isConnected && !e.toca) { escala(e); ponTubos(e, corteDe(actual(e), e.i, e.n)); } }).observe(caja);
  pide('assets/peru-map.json').then((m) => { e.pais = revisaMapa(m); pinta(e); }).catch(() => $('.cad-mapa', caja)?.append('No llegó el mapa. La lista dice lo mismo.'));
}
