// Dengue por distrito (#/publico/dengue): dónde se esperan más casos, dónde puede empezar un brote y cuánto acierta el
// modelo. El documento lo escribe python/enso/tablero/dengue.py y se explica en docs/tablero/dengue.md.
import { DEP_NAMES } from '../../lib/departamentos.js';
import { $, $$, html } from '../../lib/dom.js';
import { HORA } from '../tiempo.js';
import { aciertos } from './dengue-aciertos.js';
import { Geografia, LIMA_CALLAO, pide } from './dengue-geo.js';
import { cercano, circulos, dibujo, encuadre, nombres } from './dengue-mapa.js';
import { autoria, cabeza, pie, pieDeAciertos } from './dengue-pie.js';
import { entre, miles } from './dengue-textos.js';
import { abreEn, zoom } from '../zoom.js';
import { dicho, direccion, filas, grises, lista, menu, otros, pedido, PRIMERAS, VISTAS } from './dengue-vistas.js';

const EL_OTRO = { valor: () => 0, max: 1 };
/** Si se llegó tocando un enlace de esta página: el anfitrión rehace la caja y el foco se perdería. */
let porEnlace = false;

async function documento() {
  const doc = await pide('tablero/dengue/lista.json');
  if (doc.schema !== 'tablero-dengue/1') throw new Error(`lista.json vino con otro formato (${doc.schema})`);
  return doc;
}

// --- Mapas ------------------------------------------------------------------------------------------------------------

function mapa(e, { id, titulo, prueba, caja, ancho, formas }) {
  const unidad = caja.w / ancho, v = VISTAS[e.vista], puntos = e.geo.pais.points, de = (x) => x.filter((f) => prueba(f.codigo));
  const van = circulos(de(e.doc[v.filas]), puntos, { valor: v.valor, max: v.max(e.doc[v.filas]), unidad });
  const fuera = circulos(de(grises(e.doc, e.vista)), puntos, { ...EL_OTRO, unidad });
  e.mapas[id] = { tocables: [...van, ...fuera], unidad };
  return html`<figure class="den-figura den-${id}"><figcaption>${titulo}</figcaption>
    ${dibujo({ id, titulo: `${titulo}: ${van.length} distritos de la lista. Los mismos datos están en la tabla.`, caja, unidad, formas, otros: fuera, lista: van, rotulos: nombres(van, caja, unidad) })}</figure>`;
}

const deLima = (c) => LIMA_CALLAO.test(c);

const capital = (e) => mapa(e, { id: 'capital', titulo: 'Lima y Callao', prueba: deLima, caja: encuadre(e.geo.puntos(deLima), 0.62), ancho: 250, formas: [...e.geo.departamentos(), ...e.geo.distritos(deLima)] });

const pais = (e) => mapa(e, { id: 'pais', titulo: 'El resto del país', prueba: (c) => !deLima(c), caja: { x: 0, y: 0, w: e.geo.pais.width, h: e.geo.pais.height }, ancho: 330, formas: e.geo.departamentos() });

/** Un distrito de cerca, con sus vecinos y su ciudad: el mapa de las demás pantallas, con lo que dice esta lista de cada uno. */
function deCerca(e) {
  const v = VISTAS[e.vista], son = e.doc[v.filas], resto = grises(e.doc, e.vista), dice = new Map([...resto.map((f) => [f.codigo, `no está en esta lista; ${miles(f.esperado)} casos esperados, ${entre(f.rango)}`]), ...son.map((f) => [f.codigo, v.globo(f)])]);
  const finos = new Map(Object.keys(e.geo.bordes[e.depto] || {}).map((c) => [c, { tramo: 0, temas: [], dice: dice.get(c) || 'menos de 10 casos esperados' }]));
  return zoom('dengue', { clase: 'den-cerca', capas: [{ capa: { id: 'dengue-lista', titulo: v.nombre, corte: 'distrito', niveles: 'temas', deptos: new Map(), finos } }] });
}
function acercaDistrito(e, codigo) {
  e.cerca = codigo;
  abreEn('dengue', codigo);
  repinta(e, true);
  marca(e, codigo);
}
/** Lo que se pidió con los mandos del mapa de cerca: otro distrito, su ciudad, o volver a los círculos. */
function sigueAlMapa(e, { detail: { donde } }) {
  const codigo = /^\d{6}/.exec(donde)?.[0] || '', depto = donde === 'pais' ? '' : donde.slice(0, 2);
  const cambia = codigo !== e.cerca;
  e.cerca = codigo;
  if (depto !== e.depto) { eligeDepto(e, depto); return; }
  if (!codigo) repinta(e, true);
  else if (cambia) marca(e, codigo);
}

/** El departamento de Lima va partido como el país: su capital no se distingue a la escala de la sierra. */
function departamento(e) {
  const todo = (c) => c.startsWith(e.depto), partido = e.depto === '15', prueba = partido ? (c) => todo(c) && !deLima(c) : todo;
  const suyo = mapa(e, { id: 'depto', titulo: partido ? 'Las otras provincias de Lima' : nombreDepto(e), prueba, caja: encuadre(e.geo.puntos(prueba), 0.9), ancho: partido ? 330 : 520, formas: [...e.geo.departamentos(), ...e.geo.distritos(todo)] });
  const aviso = e.geo.sinBordes.has(e.depto) ? html`<p class="den-falta" data-desde="1">No llegaron los límites de los distritos de ${nombreDepto(e)}. Los círculos están completos.</p>` : '';
  return partido ? html`${suyo}<div class="den-lado">${capital(e)}${leyenda(e)}${aviso}</div>` : html`<div>${suyo}${leyenda(e)}${aviso}</div>`;
}

function leyenda(e) {
  const v = VISTAS[e.vista], max = v.max(e.doc[v.filas]);
  return html`<p class="den-leyenda">${v.tamanos(e.doc).map(([n, que]) => {
    const [c] = circulos([{ codigo: 'x' }], { x: [18, 18] }, { valor: () => n, max, unidad: 1 });
    return html`<span><svg viewBox="0 0 36 36" width="36" height="36" aria-hidden="true"><circle class="den-circulo" cx="18" cy="18" r="${c.r}"/></svg>${miles(n)} ${que}</span>`;
  })}<span><svg viewBox="0 0 36 10" width="36" height="10" aria-hidden="true"><circle class="den-otro" cx="18" cy="5" r="2.5"/></svg>otro distrito con 10 casos o más</span></p>`;
}

/** La línea del mapa. Lo que se mira se lee siempre; cómo usarla es una ayuda, y con «Esencial» no sale. */
function ponLee(e, desde) {
  const linea = $('.den-lee', e.caja);
  linea.dataset.desde = desde;
  return linea;
}

function pintaMapas(e) {
  e.mapas = {};
  e.mirado = null;
  const caja = $('.den-mapas', e.caja), falla = e.geo.falla;
  if (e.cerca) { ponLee(e, '2').textContent = ''; caja.innerHTML = String(deCerca(e)); return; }
  ponLee(e, '2').textContent = !e.geo.pais ? '' : 'Pase el puntero por un círculo para leer aquí su número; tóquelo para acercarse.';
  if (!e.geo.pais) caja.innerHTML = String(html`<p class="den-falta${falla ? '' : ' den-espera'}">${falla ? `No llegó el mapa (${falla}).` : 'Cargando el mapa…'} La tabla está completa.</p>`);
  else caja.innerHTML = String(e.depto ? departamento(e) : html`${pais(e)}<div class="den-lado">${capital(e)}${leyenda(e)}</div>`);
}

// --- Tablas -----------------------------------------------------------------------------------------------------------

const nombreDepto = (e) => e.departamentos.find((d) => d.codigo === e.depto)?.nombre || '';

function pintaTabla(e) {
  const nombre = nombreDepto(e);
  $('.den-lista', e.caja).innerHTML = String(html`${lista(e.vista, filas(e.doc, e.vista, e), { completa: e.completa, nombre, orden: e.orden })}${otros(e.doc, e.vista, e.depto, nombre)}`);
}

const enTabla = (e, codigo) => $(`tr[data-cod="${codigo}"]`, e.caja);

/** Marca el distrito en el mapa y en la tabla. La página no se mueve: se llevaría el mapa de la vista. Tocado otra vez en la tabla, se quita. */
const marca = (e, codigo) => { e.elegido = null; elige(e, codigo); };
function elige(e, codigo) {
  e.elegido = codigo === e.elegido ? null : codigo;
  if (!enTabla(e, codigo)) { e.completa = true; pintaTabla(e); }
  for (const x of $$('[data-cod]', e.caja)) x.classList.toggle('den-elegido', x.dataset.cod === e.elegido);
  for (const b of $$('.den-nombre', e.caja)) b.setAttribute('aria-pressed', String(b.closest('tr').dataset.cod === e.elegido));
  diceElegido(e);
}

/** Lo del distrito marcado, sobre el mapa, con el botón para acercarse a él: lo mismo que tocarlo en el mapa de su departamento. */
function diceElegido(e) {
  if (!e.elegido || e.cerca || !e.geo.pais) return;
  const [f, texto] = dice(e, e.elegido);
  ponLee(e, '1').innerHTML = String(html`<b>${f.nombre}</b> (${f.departamento}): ${texto}. <button type="button" class="tb-link" data-acerca="${f.codigo}">Acercar el mapa a ${f.nombre}</button>`);
}
async function acercaElElegido(e, codigo) {
  const suyo = codigo.slice(0, 2);
  if (e.depto !== suyo) await eligeDepto(e, suyo);
  if (e.depto === suyo) acercaDistrito(e, codigo);
}

// --- Gestos ------------------------------------------------------------------------------------------------------------

/** El círculo que está bajo el puntero, con 14 px de tolerancia: los menores miden 7. */
function bajoPuntero(e, ev) {
  const svg = ev.target.closest?.('.den-svg');
  if (!svg) return null;
  const p = new DOMPoint(ev.clientX, ev.clientY).matrixTransform(svg.getScreenCTM().inverse()), m = e.mapas[svg.dataset.mapa];
  return cercano(m.tocables, p.x, p.y, 14 * m.unidad);
}

function dice(e, codigo) {
  const v = VISTAS[e.vista], f = e.doc[v.filas].find((x) => x.codigo === codigo);
  if (f) return [f, v.globo(f)];
  const o = grises(e.doc, e.vista).find((x) => x.codigo === codigo);
  return [o, `No está en esta lista. ${miles(o.esperado)} casos esperados, ${entre(o.rango)}`];
}

/** Lo que dice el círculo va en un renglón fijo, sobre el mapa: junto al puntero taparía a los vecinos (WCAG 1.4.13). */
function lee(e, ev) {
  const c = bajoPuntero(e, ev);
  if (!c || c.codigo === e.mirado) return;
  e.mirado = c.codigo;
  const [f, texto] = dice(e, c.codigo);
  ponLee(e, '1').innerHTML = String(html`<b>${f.nombre}</b> (${f.departamento}): ${texto}.`);
  for (const x of $$('.den-svg [data-cod]', e.caja)) x.classList.toggle('den-mirado', x.dataset.cod === c.codigo);
}

async function eligeDepto(e, codigo) {
  e.depto = codigo;
  if (!e.cerca.startsWith(codigo) || !codigo) e.cerca = '';
  e.completa = false;
  $('[name=depto]', e.caja).value = codigo;
  e.anota(direccion(e.vista, codigo));
  $('.den-menu', e.caja).outerHTML = String(menu(e.vista, codigo));
  repinta(e, false);
  await e.geo.acerca(codigo);
  if (e.depto === codigo && e.caja.isConnected) repinta(e, true);
}

/** En el teléfono la tabla va antes que el mapa: al acortarse, se llevaría el mapa de la vista. */
async function acercaDesdeElMapa(e, codigo) {
  await eligeDepto(e, codigo);
  $('.den-lienzo', e.caja)?.scrollIntoView({ block: 'nearest' });
}

/** Cada toque se acerca un paso: del país al departamento, marcando el distrito que se tocó, y de ahí al distrito. */
async function tocaMapa(e, ev) {
  if (e.cerca) return null; // el de cerca escucha lo suyo (zoom.js)
  const c = bajoPuntero(e, ev), { depto: forma, distrito } = ev.target.dataset;
  if (!c) return forma && forma !== e.depto ? acercaDesdeElMapa(e, forma) : distrito ? acercaDistrito(e, distrito) : null;
  const suyo = c.codigo.slice(0, 2);
  if (e.depto === suyo) return acercaDistrito(e, c.codigo);
  await acercaDesdeElMapa(e, suyo);
  if (e.depto === suyo) marca(e, c.codigo); // mientras llegaban los límites se pudo elegir otro
  return null;
}

function tocaTabla(e, ev) {
  if (ev.target.closest('[data-mas]')) { e.completa = true; repinta(e, false); $$('.den-nombre', e.caja)[PRIMERAS]?.focus(); }
  const b = ev.target.closest('.den-nombre');
  if (b) elige(e, b.closest('tr').dataset.cod);
}

function escucha(e) {
  const mapas = $('.den-lienzo', e.caja);
  mapas.addEventListener('pointermove', (ev) => lee(e, ev));
  mapas.addEventListener('click', (ev) => { const b = ev.target.closest('[data-acerca]'); return b ? acercaElElegido(e, b.dataset.acerca) : tocaMapa(e, ev); });
  mapas.addEventListener('zoom-mapa', (ev) => sigueAlMapa(e, ev));
  $('.den-lista', e.caja).addEventListener('click', (ev) => tocaTabla(e, ev));
  $('[name=depto]', e.caja).addEventListener('change', (ev) => eligeDepto(e, ev.target.value));
  $('[name=orden]', e.caja).addEventListener('change', (ev) => { e.orden = ev.target.value; e.completa = false; repinta(e, false); });
}

/** Dice en voz lo que cambió, solo si cambió: elegir un departamento repinta dos veces, la segunda cuando llegan sus límites. */
function anuncia(e) {
  const texto = dicho(e.doc, e.vista, { ...e, nombre: nombreDepto(e), sinLimites: e.geo.sinBordes.has(e.depto) }), donde = $('.den-dicho', e.caja);
  if (donde.textContent !== texto) donde.textContent = texto;
}

function repinta(e, conMapa) {
  if (conMapa) pintaMapas(e);
  pintaTabla(e);
  anuncia(e);
  remarca(e);
}

/** Lo recién dibujado no trae la marca del distrito elegido. */
function remarca(e) {
  const antes = e.elegido;
  e.elegido = null;
  if (antes && $(`[data-cod="${antes}"]`, e.caja)) elige(e, antes);
}

// --- Página ------------------------------------------------------------------------------------------------------------

/** Los 25, con cuántos distritos de la lista tiene cada uno. Los nombres no dependen de que llegue el mapa. */
const departamentos = (deLista) => Object.entries(DEP_NAMES).map(([codigo, nombre]) => ({ codigo, nombre, n: deLista.filter((f) => f.codigo.startsWith(codigo)).length }))
  .sort((a, b) => a.nombre.localeCompare(b.nombre, 'es'));

function filtros(e) {
  const v = VISTAS[e.vista];
  return html`<div class="den-filtros"><label>Departamento <select name="depto"><option value="">Todo el país (${e.doc[v.filas].length})</option>
    ${e.departamentos.map((d) => html`<option value="${d.codigo}" ${d.codigo === e.depto ? html`selected` : ''}>${d.nombre} (${d.n})</option>`)}</select></label>
    <label>Ordenar por <select name="orden">${Object.entries(v.orden).map(([k, [n]]) => html`<option value="${k}">${n}</option>`)}</select></label></div>`;
}

const inicio = (doc, vista, depto) => html`${menu(vista, depto)}<div class="den-cabeza" role="status">${cabeza(doc, Date.now())}</div>`;

function pagina(e) {
  const v = VISTAS[e.vista];
  return html`${inicio(e.doc, e.vista, e.depto)}<h2>${v.titulo(e.doc)}</h2><p class="den-intro" data-desde="1">${autoria(e.doc)} <span data-desde="2">${v.nota(e.doc)}</span></p>
    ${filtros(e)}<p class="visually-hidden den-dicho" role="status"></p>
    <div class="den-cuerpo"><div class="den-lienzo"><p class="den-lee" data-desde="1"></p><div class="den-mapas"></div></div><div class="den-lista"></div></div>${pie(e.doc)}`;
}

/** Una pestaña puede quedar abierta días: al volver a ella, y cada hora, se mira otra vez si la lista todavía sirve. */
function vigila(caja, doc) {
  let puesta = String(cabeza(doc, Date.now()));
  const mira = () => {
    if (!caja.isConnected) { clearInterval(cada); document.removeEventListener('visibilitychange', mira); return; }
    const ahora = String(cabeza(doc, Date.now()));
    if (ahora !== puesta) $('.den-cabeza', caja).innerHTML = puesta = ahora; // se lee en voz alta: solo si cambió
  };
  const cada = setInterval(mira, HORA);
  document.addEventListener('visibilitychange', mira);
}

/** Un enlace a otra parte de esta página, abierto aquí mismo y no en otra pestaña. */
function cambiaDeParte(ev) {
  const a = ev.target.closest('a[href^="#/publico/dengue"]');
  return a && a.hash !== location.hash && !(ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.altKey);
}

/** Lo común a las tres partes, cuando la página ya está dibujada. */
function abierta(caja, doc) {
  vigila(caja, doc);
  caja.addEventListener('click', (ev) => { if (cambiaDeParte(ev)) porEnlace = true; });
  if (porEnlace) $('.den-menu [aria-current]', caja).focus();
  porEnlace = false;
}

async function montaAciertos(caja, depto) {
  const doc = await documento();
  if (!caja.isConnected) return;
  caja.innerHTML = String(html`${inicio(doc, 'aciertos', depto)}<p class="den-intro" data-desde="1">${autoria(doc)}</p>${aciertos(doc.acierto)}${pieDeAciertos(doc)}`);
  abierta(caja, doc);
}

export async function montar(caja, { resto, anota }) {
  const { vista, depto } = pedido(resto);
  if (vista === 'aciertos') { await montaAciertos(caja, depto); return; }
  const geo = new Geografia(), llegaElMapa = geo.abre(depto), doc = await documento();
  if (!caja.isConnected) return;
  const e = { caja, doc, geo, vista, depto, anota, orden: 'casos', completa: false, elegido: null, cerca: '', mirado: null, mapas: {} };
  e.departamentos = departamentos(doc[VISTAS[vista].filas]);
  caja.innerHTML = String(pagina(e));
  pintaMapas(e);
  pintaTabla(e);
  escucha(e);
  abierta(caja, doc);
  // La lista no espera al mapa, y el anfitrión tampoco: si un límite no llega, los distritos y las advertencias ya se leen.
  llegaElMapa.then(() => {
    if (!caja.isConnected) return;
    pintaMapas(e);
    if (geo.falla) $('.den-dicho', caja).textContent = 'No llegó el mapa. La tabla está completa.';
    remarca(e);
  });
}
