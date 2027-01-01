// «Cómo se conecta»: la pantalla. Hoy trae «¿De dónde dejó de llegar?». Pide el documento, lo revisa con documento.js, mueve las semanas y cuenta la historia.
// Qué se cuenta lo deciden origen-modelo.js y origen-historia.js; cómo se ve, origen-vistas.js y origen-tubos.js.
import { $, html } from '../../lib/dom.js';
import { revisaMapa } from '../publico/alimentos-documento.js';
import { pide } from '../publico/dengue-geo.js';
import { pintor } from '../redibujo.js';
import { fechaCorta } from '../tiempo.js';
import { revisa } from './documento.js';
import { pasos } from './origen-historia.js';
import { enPlano, mapa } from './origen-mapa.js';
import { cierres, cortadas, enPorciento, GRAVE, vencido } from './origen-caminos.js';
import { cien, enFrase } from './origen-dice.js';
import { caso, corte, entre, falto, mayores, primera, salto, tomas, tope, VENTANAS } from './origen-modelo.js';
import { semanaDe, tiempo } from './origen-semanas.js';
import { bajando, cifraEn, echados, guia } from './origen-tubos.js';
import { avisoDe, contado, despues, dicho, filas, fuente, llegada, losCortes, SENAL, sinMedir, sueltos, tabla, tubos } from './origen-vistas.js';

const DATOS = 'assets/tablero/cadenas/cadenas.json';
const ANCHA = '(min-width: 1000px)', QUIETO = '(prefers-reduced-motion: reduce)';
/** Cuánto dura una semana al moverse y cuánto, a lo más, un tramo de la historia: nada se mueve más de cinco segundos seguidos (efectos.md, regla 2). */
const PASO = 420, TRAMO = 4600;
/** Cuánto mide el tronco lleno: en una pantalla baja, lo que deja ver todo sin desplazarse; en una más alta, crece. */
const GRUESO = 124, CRECE = 0.25, BAJA = 768, EN_TELEFONO = 0.78;
/** Lo que separa al tronco de lo que va encima y de lo que va debajo. */
const AIRE = 24;

// --- Lo de un alimento que no cambia con la semana ------------------------------------------------------------------------

/** De lo que llegó no hay noticia y de lo que puede no llegar, sí: entonces las vías cortadas mandan en la pantalla. */
const sinNoticia = (c) => ['igual', 'otro-origen'].includes(caso(c));
/** El lugar que se mira al abrir: el que tiene la vía cortada, si eso es lo que manda; si no, el que más dejó de mandar. */
function primerLugar(o, cortes) {
  const c = corte(o, [], o.semanas.length - 1, VENTANAS[0]), deLaVia = sinNoticia(c) && cortes?.parte >= GRAVE ? cortes.origenes[0].lugar.slice(0, 2) : '';
  if (o.departamentos.some((d) => d.lugar === deLaVia)) return deLaVia;
  return falto(c) ? c.bajaron[0].lugar : '';
}
/** Un pronóstico sale solo si ganó su prueba: lo dice el documento, y documento.js lo revisa. Si no, sale su motivo: saber que no se sabe también sirve. */
const seMuestra = (p) => p.publicable;
function suPronostico({ pronosticos }, precio) {
  const p = pronosticos.find((x) => x.nodo === precio);
  return p && seMuestra(p) ? { pronostico: p, motivo: '' } : { pronostico: null, motivo: p?.motivo ?? '' };
}
/** Sus caminos y lo que tienen cortado. Un reporte vencido no avisa de nada, y se dice de cuándo es. */
function susVias({ caminos, nodos }, abasto, ahora) {
  const camino = caminos.find((x) => x.nodo === abasto) ?? null, { fuente = null, maxDias } = nodos.find((n) => n.id === 'vias') ?? {}, viejo = vencido(camino, maxDias, ahora);
  return { camino, viejo, cortes: viejo ? null : cortadas(camino), vias: fuente };
}
export function prepara(doc, origen, ahora = Date.now()) {
  const id = origen.nodo.replace(/^abasto-/, ''), de = (x) => doc.nodos.find((n) => n.id === x), nodo = de(origen.nodo), vias = susVias(doc, origen.nodo, ahora);
  const sinMedida = (e) => e.evidencia === 'sin-dato' && [origen.nodo, `precio-${id}`].includes(e.a) && e.de !== origen.nodo;
  return { id, origen, ...vias, nodo, nombre: nodo.nombre.split(' ')[0], precio: de(`precio-${id}`), primero: primerLugar(origen, vias.cortes), abierta: '', lista: tomas(origen),
    enlaces: doc.enlaces.filter(sinMedida).map((e) => ({ ...e, nodo: de(e.de) })), ...suPronostico(doc, `precio-${id}`) };
}
const actual = (e) => e.son.find((a) => a.id === e.alimento);
const corteDe = (a, i, n) => corte(a.origen, a.lista, i, n);
const ultima = (a) => a.origen.semanas.length - 1;
/** Las compuertas son del último reporte: mirando octubre, o contando noviembre, no van. */
const esHoy = (e) => e.i === ultima(actual(e)) && e.meta === null && (e.paso < 0 || Boolean(e.pasos[e.paso].hoy));
/** La cuenta de la semana que se mira y, si es la última, con las vías que hoy están cortadas. */
function vista(e) {
  const a = actual(e), c = corteDe(a, e.i, e.n);
  if (!a.cortes || !esHoy(e)) return c;
  const pone = (l) => { const van = cierres(a.camino, l); return l.map((x, k) => ({ ...x, cerrada: van[k] })); };
  return { ...c, tomas: pone(c.tomas), deptos: pone(c.deptos), cortes: [...new Set(a.cortes.cierres.map((x) => x.lugar))] };
}

// --- La página ------------------------------------------------------------------------------------------------------------

const esGrave = (a) => a.cortes?.parte >= GRAVE;
/** Lo que se sale de lo ordinario resalta; lo demás queda tenue, para que −5 % no grite igual que −14 %. */
const suCambio = (c) => (['falta', 'sobra'].includes(caso(c)) ? html`<small class="cad-fuera">${cien(c.cambio)}<span class="visually-hidden">, fuera de lo ordinario</span></small>` : html`<small>${cien(c.cambio)}</small>`);
const pestana = (e) => (a) => html`<button type="button" data-alimento="${a.id}" aria-pressed="${String(a.id === e.alimento)}">${a.nombre} ${suCambio(corteDe(a, ultima(a), e.n))}${esGrave(a) ? html`${SENAL}<span class="visually-hidden"> Con una vía cortada</span>` : ''}</button>`;
const VENTANA = { 4: 'Cuatro semanas', 1: 'Una semana' };
const mandos = (e) => html`<div class="cad-mandos"><div class="tb-periodo" role="group" aria-label="Alimento">${e.son.map(pestana(e))}</div><div class="tb-periodo" role="group" aria-label="Cuántas semanas se juntan">${VENTANAS.map((n) => html`<button type="button" data-ventana="${n}" aria-pressed="${String(n === e.n)}">${VENTANA[n]}</button>`)}</div></div>`;

/** El total de Lima o el lugar elegido, con sus 26 semanas. */
function mirado(a, e) {
  const x = [...a.lista, ...a.origen.departamentos].find((y) => y.lugar === e.puesta);
  if (x) return x;
  const en = new Map(a.nodo.serie), usual = (i) => a.origen.departamentos.reduce((s, d) => (d.usual[i] === null ? s : (s ?? 0) + d.usual[i]), null);
  return { lugar: '', nombre: 'Todo lo que entra a Lima', serie: a.origen.semanas.map((f) => en.get(f) ?? null), usual: a.origen.semanas.map((_, i) => usual(i)) };
}

const boton = (que, texto, { clase = '', nombre = '', apagado = false } = {}) => html`<button type="button" class="tb-btn${clase}" data-mueve="${que}" ${nombre ? html`aria-label="${nombre}"` : ''} ${apagado ? html`aria-disabled="true"` : ''}>${texto}</button>`;
const PRIMERO = { clase: ' tb-btn-1' }, FLECHA = { clase: ' cad-flecha' };
function botones(e, a) {
  const semanas = html`${boton('-1', '‹', { ...FLECHA, nombre: 'Semana anterior', apagado: e.i <= primera(e.n) })}${boton('1', '›', { ...FLECHA, nombre: 'Semana siguiente', apagado: e.i === ultima(a) })}`;
  if (e.paso < 0) return html`${e.pasos.length ? boton('historia', '▶ Ver cómo pasó', PRIMERO) : ''}${semanas}`;
  return html`${boton('atras', '‹ Atrás', { apagado: e.paso === 0 })}${e.paso === e.pasos.length - 1 ? boton('fin', 'Terminar', PRIMERO) : boton('sigue', 'Siguiente ›', PRIMERO)}${e.paso === e.pasos.length - 1 ? '' : boton('fin', 'Salir')}`;
}
const CLAVE = [['hay', 'llegó'], ['falta', 'suele llegar y no llegó'], ['demas', 'llegó de más']];
/** Arriba va la respuesta o, si se está contando, el paso. */
function arriba(e, a, c) {
  if (e.paso >= 0) return contado(e.pasos[e.paso], e.paso, e.pasos.length, a.nombre);
  const alFinal = e.i === ultima(a);
  return html`${dicho(c, a, a.origen.semanas[e.i], alFinal)}${alFinal ? despues(a) : ''}`;
}
/** Lo que oye quien no ve la pantalla: cambia al llegar, no en cada semana del camino. */
function alOido(e, a, c) {
  if (e.meta !== null) return e.oido;
  e.oido = e.paso >= 0 ? `${e.pasos[e.paso].titulo}. ${e.pasos[e.paso].texto}` : `${semanaDe(a.origen.semanas, e.i, e.n)}: ${enFrase(c, a.precio, a.origen.semanas[e.i])}`;
  return e.oido;
}
function pagina(e) {
  const a = actual(e), c = vista(e), semanas = a.origen.semanas;
  return html`${mandos(e)}${esGrave(a) && e.paso < 0 ? avisoDe(a, sinNoticia(corteDe(a, ultima(a), e.n))) : ''}
  <section class="tb-panel cad-panel${e.paso < 0 ? '' : ' cad-contando'}"><div class="cad-dice"><p class="cad-semana">${semanaDe(semanas, e.i, e.n)}</p>${arriba(e, a, c)}</div><p class="visually-hidden" role="status">${alOido(e, a, c)}</p>
    <div class="cad-maquina"><div class="cad-mapa" data-aparte></div>${filas(c, e.puesta)}<div class="cad-tubos" data-aparte></div><div class="cad-lima">${llegada(c, a.precio, semanas[e.i])}</div></div>
    <p class="cad-clave">${CLAVE.map(([id, dice]) => html`<span><i class="cad-c-${id}"></i>${dice}</span>`)}${c.cortes ? html`<span>${SENAL} vía cortada al ${fechaCorta(a.cortes.fecha)}: ${enPorciento(a.cortes.parte)} % de lo usual</span>` : ''}${a.viejo ? html`<span>El último reporte de vías que llegó es del ${fechaCorta(a.camino.fecha)}: ya no dice cómo están hoy.</span>` : ''}<span>Toque un lugar para ver sus semanas; otra vez, para abrirlo por provincias.</span></p>
    ${tiempo(mirado(a, e), a, { i: e.i, n: e.n, desde: primera(e.n), botones: botones(e, a) })}
    ${sinMedir(a.enlaces)}</section>
  <details class="cad-datos"><summary>La tabla y cómo se cuenta</summary>${tabla(c)}${salto(a.precio) ? '' : sueltos(a.nodo)}${a.cortes ? losCortes(a.cortes, a.vias) : ''}
    <p>«Lo usual» es el promedio de la misma época, dos semanas a cada lado, en los cinco años anteriores. El lugar es desde donde se despachó la carga, que casi siempre es donde se cosechó. Es una resta: dice de dónde llegó menos, no por qué. «Lo ordinario» es cuánto se aparta de lo usual 8 de cada 10 veces. El precio es el de la última semana que se mira.</p></details>
  <p class="tb-nota">${fuente(a.nodo)}. Semanas de lunes a domingo, hasta el ${semanaDe(semanas, ultima(a), 1).split('–').at(-1)}.</p>`;
}

// --- Los tubos: se dibujan después de que la página puso las filas ---------------------------------------------------------

const ancha = () => matchMedia(ANCHA).matches;
/** Del punto de cada lugar en el mapa a su fila, en los píxeles de los tubos. */
function guias(e, c, marco, en) {
  const pais = $('.cad-pais', e.caja)?.getBoundingClientRect(), izquierda = $('.cad-tomas', e.caja).getBoundingClientRect().left - marco.left - 2;
  if (!pais?.width) return [];
  const z = Math.min(pais.width / e.pais.width, pais.height / e.pais.height), x0 = pais.left + (pais.width - z * e.pais.width) / 2 - marco.left, y0 = pais.top + (pais.height - z * e.pais.height) / 2 - marco.top;
  const punto = (x) => { const [px, py] = enPlano(e.pais.lonLat, x); return [x0 + z * px, y0 + z * py]; };
  return c.tomas.flatMap((x, k) => (x.lat === undefined || x.resto ? [] : [guia(punto(x), [izquierda, en[k]])]));
}
/** El tronco baja si arriba no cabe lo que falta medir, que va encima. */
function ponTubos(e, c) {
  const a = actual(e), lugar = $('.cad-tubos', e.caja), maquina = $('.cad-maquina', e.caja), marco = lugar.getBoundingClientRect(), echada = ancha();
  const en = [...e.caja.querySelectorAll('.cad-toma')].map((x) => { const r = x.getBoundingClientRect(); return r.top + r.height / 2 - marco.top; });
  const medidas = { ancho: Math.round(marco.width), alto: Math.round(marco.height), en, k: e.k };
  const d = echada ? echados(c, { ...medidas, boca: marco.width * 0.56, libre: $('.cad-falta', e.caja).offsetHeight + 12 }) : bajando(c, { ...medidas, baja: 34 });
  if (e.pais) $('.cad-mapa', e.caja).innerHTML = String(mapa(e.pais, c.tomas, Math.max(...a.altas), e.puesta, c.cortes));
  lugar.innerHTML = String(tubos(d, c.tomas, e.puesta, echada && e.pais ? guias(e, c, marco, en) : []));
  for (const [que, v] of Object.entries(d.entra ?? {})) maquina.style.setProperty(`--${que}`, `${Math.round(v)}px`);
  maquina.dataset.cifra = d.entra ? cifraEn(d.entra['tronco-alto']) : '';
  maquina.parentElement.style.setProperty('--maquina-y', `${maquina.offsetTop}px`);
}
const grueso = (e) => (ancha() ? GRUESO + Math.max(0, innerHeight - BAJA) * CRECE : $('.cad-tubos', e.caja).clientWidth * EN_TELEFONO);
/** La escala es una por alimento y no cambia con la semana. Cada fila reserva el sitio de su tubo más ancho. */
function escala(e) {
  const a = actual(e), semanas = a.origen.semanas.length;
  a.altas = mayores(a.lista, semanas, e.n);
  e.k = grueso(e) / tope(a.lista, semanas, e.n);
  e.caja.style.setProperty('--desde', primera(e.n));
  $('.cad-maquina', e.caja).style.setProperty('min-height', ancha() ? `${$('.cad-falta', e.caja).offsetHeight + grueso(e) + AIRE}px` : '');
  e.caja.querySelectorAll('.cad-toma').forEach((x, i) => x.style.setProperty('min-height', `${Math.round(a.altas[i] * e.k + 4)}px`));
}
function pinta(e) {
  e.pintor.pinta(String(pagina(e)));
  escala(e);
  ponTubos(e, vista(e));
}

// --- Las semanas ----------------------------------------------------------------------------------------------------------

const sinMover = () => matchMedia(QUIETO).matches || document.documentElement.dataset.quieto === 'si';
const dentro = (e, i) => Math.max(primera(e.n), Math.min(ultima(actual(e)), i));
function para(e) { cancelAnimationFrame(e.cuadro); e.meta = null; }
function ponSemana(e, i) { para(e); e.i = dentro(e, i); pinta(e); }

/** Entre semana y semana solo se mueven los tubos; las cifras cambian de una vez al llegar. */
function cuadro(e, hora) {
  if (!e.caja.isConnected || e.meta === null) return;
  const a = actual(e), sentido = Math.sign(e.meta - e.i), parte = (hora - e.desde) / e.cada;
  if (parte < 1) ponTubos(e, entre(corteDe(a, e.i, e.n), corteDe(a, e.i + sentido, e.n), Math.max(0, parte)));
  else {
    e.i += sentido;
    e.desde = hora;
    if (e.i === e.meta) e.meta = null;
    pinta(e);
  }
  if (e.meta !== null) e.cuadro = requestAnimationFrame((h) => cuadro(e, h));
}
/** Lleva a una semana pasando por todas las del medio. Sin movimiento, va directo. */
function lleva(e, hasta) {
  para(e);
  const meta = dentro(e, hasta), faltan = Math.abs(meta - e.i);
  if (!faltan || sinMover()) { ponSemana(e, meta); return; }
  Object.assign(e, { meta, cada: Math.min(PASO, TRAMO / faltan) });
  pinta(e);
  e.cuadro = requestAnimationFrame((h) => { e.desde = h; cuadro(e, h); });
}

// --- Lo que se toca -------------------------------------------------------------------------------------------------------

const abre = (a, id) => { a.abierta = id; a.lista = tomas(a.origen, id); };
/** El primer paso sale de una vez. En un teléfono el botón está abajo, y el texto y los tubos, arriba. */
function alComienzo(e) {
  ponSemana(e, e.pasos[0].i);
  $('[data-mueve=sigue]', e.caja)?.focus({ preventScroll: true });
  if (!ancha()) $('.cad-panel', e.caja).scrollIntoView({ block: 'start' });
}
function cuenta(e, k) {
  const primero = e.paso < 0;
  e.paso = k;
  abre(actual(e), '');
  e.puesta = e.pasos[k].puesta;
  if (primero) alComienzo(e); else lleva(e, e.pasos[k].i);
}
function termina(e) {
  e.paso = -1;
  e.puesta = actual(e).primero;
  ponSemana(e, ultima(actual(e)));
  $('[data-mueve=historia]', e.caja)?.focus({ preventScroll: true });
}
function empieza(e, id) {
  Object.assign(e, { alimento: id, paso: -1, pasos: pasos(e.son.find((a) => a.id === id), e.n) });
  abre(actual(e), '');
  e.puesta = actual(e).primero;
  e.i = ultima(actual(e));
}
const MUEVE = { historia: (e) => cuenta(e, 0), sigue: (e) => cuenta(e, e.paso + 1), atras: (e) => cuenta(e, Math.max(0, e.paso - 1)), fin: termina, 1: (e) => ponSemana(e, e.i + 1), '-1': (e) => ponSemana(e, e.i - 1) };
const HACE = {
  alimento: (e, id) => { para(e); empieza(e, id); e.anota(id); pinta(e); },
  ventana: (e, n) => { para(e); e.n = Number(n); empieza(e, e.alimento); pinta(e); },
  toma: (e, id) => { const a = actual(e); if (id.length === 2) abre(a, a.abierta === id || e.puesta !== id ? '' : id); e.puesta = id; pinta(e); },
  sitio: (e, id) => HACE.toma(e, id),
  mueve: (e, que) => MUEVE[que](e),
};
function alTocar(e, ev) {
  const el = ev.target.closest('[data-alimento], [data-ventana], [data-toma], [data-sitio], [data-mueve]');
  if (!el || el.getAttribute('aria-disabled') === 'true') return;
  const [que, valor] = Object.entries(el.dataset)[0];
  HACE[que](e, valor);
}

async function pideMapa(e) {
  try {
    e.pais = revisaMapa(await pide('assets/peru-map.json'));
    if (e.caja.isConnected) pinta(e);
  } catch {
    $('.cad-mapa', e.caja)?.append('No llegó el mapa. La lista de al lado dice lo mismo.'); // las cifras no dependen de él
  }
}
export async function montar(caja, { resto = '', anota = () => {} } = {}) {
  const doc = revisa(await pide(DATOS));
  if (!caja.isConnected) return;
  const son = doc.origenes.map((o) => prepara(doc, o));
  const e = { caja, son, anota, n: VENTANAS[0], meta: null, oido: '', pintor: pintor(caja), pais: null, k: 0 };
  empieza(e, son.some((a) => a.id === resto) ? resto : son[0].id);
  pinta(e);
  caja.addEventListener('click', (ev) => alTocar(e, ev));
  caja.addEventListener('input', ({ target }) => { if (target.name === 'semana') { e.paso = -1; ponSemana(e, Number(target.value)); } });
  new ResizeObserver(() => { if (caja.isConnected && e.meta === null) { escala(e); ponTubos(e, vista(e)); } }).observe(caja);
  pideMapa(e);
}
