// Los efectos de «Personalizar»: la barra de novedades, los bordes que quedan y lo que se mueve. Qué cambió lo dice efectos.js.
//
// Reglas (docs/tablero/efectos.md): de siempre, apagados; sin movimiento gana siempre, y lo mismo se dice con un borde quieto y en palabras; nada
// se mueve más de cinco segundos ni parpadea más de una vez por segundo; ningún número pasa por una cifra que nadie publicó.
import { DEP_NAMES } from '../lib/departamentos.js';
import { html } from '../lib/dom.js';
import { compara, diceCambio, EFECTOS, enOrdenDePeso, esFresca, foto, junta, otroTono, repaso, seMueven, tonos, TOPE } from './efectos.js';
import { PERIODOS } from './periodo.js';
import { conPeriodo } from './periodo-temas.js';
import { reloj } from './tiempo.js';

// --- «Personalizar» ---------------------------------------------------------------------------------------------------------

const casilla = (puestos) => ({ id, nombre, nota }) => html`<label class="tb-diseno"><input type="checkbox" data-efecto="${id}" ${puestos.includes(id) ? html`checked` : ''}> <span><strong>${nombre}</strong> <small data-desde="2">${nota}</small></span></label>`;
export const QUIETO = 'Se pidió menos movimiento, en este equipo o en «Lectura»: nada brilla ni late. Quedan los bordes quietos y el repaso.';
export const grupoEfectos = ({ efectos }, sinMovimiento) => html`<section class="tb-grupo-p tb-efectos"><h3>Efectos</h3><p class="tb-nota" data-desde="3">Para notar lo que cambia con el Tablero abierto. Vienen apagados. Los bordes y brillos también valen en el Modo sala, y nunca en papel.</p>
    ${sinMovimiento ? html`<p class="tb-aviso">${QUIETO}</p>` : ''}
    <div class="tb-disenos">${EFECTOS.map(casilla(efectos))}</div>
    <div class="tb-ef-prueba"><button type="button" class="tb-btn" data-ejemplo>Ver un ejemplo</button><span class="tb-ef-muestra"><b>8</b> <span>ejemplo, no es un dato; antes decía 5</span></span></div></section>`;

// --- La barra de novedades --------------------------------------------------------------------------------------------------

const ATRIBUTO = { numero: 'lista', tema: 'tema', bloque: 'bloque' };
const ver = ({ tipo, id, nombre }) => (ATRIBUTO[tipo] ? html`<button type="button" class="tb-btn" data-abre="${tipo}:${id}">Ver<span class="visually-hidden"> ${nombre}</span></button>` : '');
const textoDe = (x) => x.texto || diceCambio(x);
const hora = (x) => (x.hora ? html` · <small>cambió aquí a las ${reloj(new Date(x.hora).toISOString())}</small>` : '');
/** Toma el lugar de «Lo próximo», como la barra de comparar diseños: la pantalla no cambia de alto. En la sala nadie la toca, y va sin botones. */
export function barra(son, k, enSala) {
  const x = son[k];
  if (enSala) return html`<div class="tb-abajo tb-compara tb-novedades"><span><b>${x.rojo ? 'Rojo nuevo' : 'Cambió'}. ${x.nombre}:</b> ${textoDe(x)}${hora(x)}${son.length > 1 ? `. Y ${son.length - 1} más` : ''}</span></div>`;
  return html`<div class="tb-abajo tb-compara tb-novedades" role="group" aria-label="Novedades"><button type="button" class="tb-btn" data-novedad="-1" aria-label="Novedad anterior">‹</button>
    <span role="status"><b>${x.rojo ? 'Rojo nuevo' : 'Novedad'} ${k + 1} de ${son.length}. ${x.nombre}:</b> ${textoDe(x)}${hora(x)}</span><button type="button" class="tb-btn" data-novedad="1" aria-label="Novedad siguiente">›</button>
    ${ver(x)}<button type="button" class="tb-btn tb-si" data-visto>Visto</button></div>`;
}

// --- Lo que se mueve --------------------------------------------------------------------------------------------------------

const EASE = 'cubic-bezier(0.2, 0, 0.2, 1)';
const COLOR = 'var(--tb-ef)', NADA = 'transparent';
const sombra = (px, difusa, tono) => `0 0 ${difusa}px ${px}px ${tono}`;
/** Se enciende en el acto y se apaga despacio: quien mira a otro lado todavía alcanza a verlo. */
const brillo = (n) => [[{ boxShadow: sombra(3 * n, 14 * n, COLOR) }, { boxShadow: sombra(2 * n, 10 * n, COLOR), offset: 0.35 }, { boxShadow: sombra(0, 0, NADA) }], { duration: 2600, easing: EASE }];
const latido = (n) => [[{ boxShadow: sombra(0, 0, NADA) }, { boxShadow: sombra(4 * n, 16 * n, COLOR), offset: 0.4 }, { boxShadow: sombra(0, 0, NADA) }], { duration: 1300, iterations: 3, easing: 'ease-in-out' }];
const onda = (n) => [[{ strokeWidth: 12 * n, strokeOpacity: 0 }, { strokeWidth: 9 * n, strokeOpacity: 0.9, offset: 0.3 }, { strokeWidth: 3 * n, strokeOpacity: 1 }], { duration: 1300, iterations: 2, easing: EASE }];
const pulso = () => [[{ opacity: 0 }, { opacity: 1, offset: 0.3 }, { opacity: 0 }], { duration: 1000, easing: 'ease-in-out' }];

const MENOS = '(prefers-reduced-motion: reduce)';
/** «Sin movimiento» de «Lectura» (``data-quieto``) y el pedido del equipo valen lo mismo. */
export const sinMovimiento = (doc = document, ventana = globalThis) => doc.documentElement.dataset.quieto === 'si' || Boolean(ventana.matchMedia?.(MENOS).matches);

/** Las clases de una marca quieta: la que queda cuando el movimiento termina, o la única si no hay movimiento. */
const CLASES = ['tb-ef-cambio', 'tb-ef-rojo', 'tb-ef-puesta', 'tb-ef-fuerte'];
const BUSCA = { numero: (id) => `.tb-temas :is([data-kpi="${id}"], [data-lista="${id}"])`, tema: (id) => `.tb-temas [data-tema="${id}"]`, bloque: (id) => `.tb-bloques [data-bloque="${id}"]` };
/** El elemento de una novedad: su número; si no está a la vista, la tarjeta de su tema. */
function elementoDe(raiz, { tipo, id, tema }) {
  const el = raiz.querySelector(BUSCA[tipo]?.(CSS.escape(id)) || ':not(*)');
  if (tipo === 'numero' && el) return el.closest('.tb-kpi') || el;
  if (tipo === 'bloque') return el;
  return raiz.querySelector(BUSCA.tema(CSS.escape(tema)))?.closest('.tb-tema') || null;
}

/** El dibujo del mapa se rehace cuando cambia: las ondas se ponen encima, copiando el borde del departamento. */
function dibujaOndas(svg, codigos, fuerza) {
  svg.querySelector('.tb-ondas')?.remove();
  const son = codigos.map((c) => svg.querySelector(`path[data-depto="${c}"]`)?.getAttribute('d')).map((d, k) => [codigos[k], d]).filter(([, d]) => d);
  if (!son.length) return new Map();
  const ns = 'http://www.w3.org/2000/svg', g = svg.ownerDocument.createElementNS(ns, 'g');
  const trazo = (d, clase) => { const p = svg.ownerDocument.createElementNS(ns, 'path'); p.setAttribute('d', d); p.setAttribute('class', clase); g.append(p); return p; };
  g.setAttribute('class', `tb-ondas${fuerza > 1 ? ' tb-ef-fuerte' : ''}`);
  g.setAttribute('aria-hidden', 'true');
  for (const [, d] of son) trazo(d, 'tb-onda-halo');
  const trazos = new Map(son.map(([c, d]) => [c, trazo(d, 'tb-onda')]));
  svg.insertBefore(g, [...svg.children].find((e) => e.matches('text, .tb-pines')) || null); // debajo de las cifras y de los pines: en Tumbes, el borde taparía la suya
  return trazos;
}

// --- El estado, mientras dura la visita -------------------------------------------------------------------------------------

/**
 * ``raiz``: las pantallas. ``voz``: dónde se dice un cambio a un lector de pantalla. ``puestos()``: los efectos prendidos.
 */
export function efectos({ raiz, voz, puestos, doc = document, ventana = globalThis }) {
  let fotos = new Map(), pendientes = new Map(), nuevas = [], actual = ''; // por periodo: cada uno tiene sus propias cifras
  let mapaDe = null, ondas = new Map(), ondasNuevas = [], repasado = false, puesta = '', salta = false, eligio = false, alPrincipio = [], leidoA = null, marcha = [], dicho = '';
  const linea = doc.createElement('div');
  linea.className = 'tb-latido';
  linea.setAttribute('aria-hidden', 'true');
  raiz.before(linea);

  const con = (id) => puestos().includes(id), alguno = () => puestos().some((id) => id !== 'fuerte'), fuerza = () => (con('fuerte') ? 1.7 : 1);
  const quieto = () => sinMovimiento(doc, ventana);
  const suyas = () => pendientes.get(actual) || [];

  function mueve(el, [cuadros, como]) {
    if (!el?.animate || quieto()) return;
    marcha = [...marcha.filter((a) => a.playState === 'running'), el.animate(cuadros, como)];
  }
  ventana.matchMedia?.(MENOS).addEventListener('change', () => { if (quieto()) marcha.forEach((a) => a.cancel()); });

  /** Las fotos de los cuatro periodos: cambiar de periodo no es una novedad, y la de uno no se pierde por mirar otro. */
  function compareCon({ temas, filas, bloques, periodo, t }, vistos) {
    actual = periodo;
    nuevas = [];
    for (const { id } of PERIODOS) {
      const esta = foto(id === periodo ? temas : conPeriodo(temas, filas, id), id === periodo ? vistos : [], bloques), antes = fotos.get(id);
      const son = antes ? compara(antes, esta, t) : [];
      if (id === periodo) nuevas = son;
      pendientes.set(id, junta(pendientes.get(id) || [], son, esta));
      fotos.set(id, esta);
    }
  }
  function compareMapa(mapa, t) {
    const esta = tonos(mapa);
    ondasNuevas = otroTono(mapaDe, esta);
    if (mapaDe?.clave !== esta.clave) ondas = new Map();
    for (const c of ondasNuevas) ondas.set(c, t);
    ondas = new Map([...ondas].filter(([, desde]) => esFresca({ hora: desde }, t)));
    mapaDe = esta;
  }
  function diMapa(capa, t) {
    if (!con('mapa') || !ondas.size) return [];
    const son = [...ondas.keys()].map((c) => DEP_NAMES[c]), van = son.slice(0, 3).join(', ');
    return [{ clave: 'mapa', tipo: 'mapa', id: '', tema: '', nombre: `Mapa, ${capa.titulo}`, texto: `cambió en ${van}${son.length > 3 ? ` y ${son.length - 3} más` : ''}`, hora: Math.max(...ondas.values()) || t }];
  }

  /** Lo que lista la barra. Con «Repaso de novedades», todo; solo con «Rojo nuevo», los rojos: sin barra no habría dónde tocar «Visto». */
  function lista({ mapa, t }, enSala) {
    const son = enOrdenDePeso(suyas()), rojos = son.filter((x) => x.rojo);
    if (!con('novedades')) return con('rojo') ? rojos : [];
    if (enSala) return son.filter((x) => x.rojo || esFresca(x, t));
    const todas = [...son, ...diMapa(mapa.capa, t)];
    return [...todas, ...alPrincipio.filter((x) => !todas.some((y) => y.clave === x.clave))];
  }

  /** Los documentos llegan de a uno y cada uno redibuja: se dice lo de los últimos segundos junto, o un cambio menor taparía un rojo recién dicho. */
  function di(t) {
    if (!alguno() || !nuevas.length) return;
    const son = enOrdenDePeso(suyas().filter((x) => t - x.hora < 10e3)), [x] = son;
    if (x) dicho = voz.textContent = `${son.length === 1 ? 'Un cambio' : `${son.length} cambios`}. ${x.nombre}: ${diceCambio(x)}.`;
  }
  /** Retira solo lo que se dijo aquí: otras páginas del Tablero avisan en el mismo lugar, y borrar lo suyo callaría un aviso recién puesto. */
  function calla() {
    if (dicho && voz.textContent === dicho) voz.textContent = '';
    dicho = '';
  }

  /** Los bordes que quedan. Van como clases y no como ``data-``: por su primer ``data-`` se reconoce a un elemento al redibujar. */
  function bordes(t) {
    for (const el of raiz.querySelectorAll('.tb-ef')) el.classList.remove('tb-ef', ...CLASES);
    const pone = (x, clase) => elementoDe(raiz, x)?.classList.add('tb-ef', clase, ...(con('fuerte') ? ['tb-ef-fuerte'] : []));
    for (const x of suyas()) {
      if (con('rojo') && x.rojo) pone(x, 'tb-ef-rojo');
      else if (con('brillo') && esFresca(x, t)) pone(x, 'tb-ef-cambio');
    }
  }
  function mueveNuevas() {
    for (const x of seMueven(nuevas)) {
      if (con('rojo') && x.rojo) mueve(elementoDe(raiz, x), latido(fuerza()));
      else if (con('brillo')) mueve(elementoDe(raiz, x), brillo(fuerza()));
    }
  }
  function pintaMapa() {
    const svg = raiz.querySelector('[data-aparte="mapa"] .tb-mapa-svg');
    if (!svg) return;
    if (!con('mapa')) { svg.querySelector('.tb-ondas')?.remove(); return; }
    if (!ondasNuevas.length && svg.querySelectorAll('.tb-onda').length === ondas.size) return; // el dibujo es el mismo: lo que se mueve no vuelve a empezar
    const trazos = dibujaOndas(svg, [...ondas.keys()], fuerza());
    for (const c of ondasNuevas.slice(0, TOPE)) mueve(trazos.get(c), onda(fuerza()));
    ondasNuevas = [];
  }
  function late(ultima) {
    if (con('pulso') && leidoA !== null && ultima !== leidoA) mueve(linea, pulso());
    leidoA = ultima;
  }

  /** Lo interno llegó o se fue con la sesión. También cuenta en el color de los temas: comparar con y sin él inventaría un cambio, y lo pendiente puede decir algo de adentro. */
  function otroPublico(hay) {
    conInterno = hay;
    fotos = new Map(); pendientes = new Map(); mapaDe = null; ondas = new Map();
    calla();
  }

  let barraDe = [], conInterno = null;
  return {
    /** Cada dibujo: qué cambió. ``v``: la vista completa; ``vistos``: los temas como los ve la persona. Se sigue también con todo apagado: al prenderlos ya hay con qué comparar. */
    sigue(v, vistos) {
      if (v.hayInterno !== conInterno) otroPublico(v.hayInterno);
      compareCon(v, vistos);
      compareMapa(v.mapa, v.t);
      if (!con('novedades')) repasado = false;
      alPrincipio = repasado ? [] : repaso(vistos, v.t);
      salta ||= nuevas.some((x) => x.rojo) || (nuevas.length > 0 && !eligio); // lo nuevo pasa adelante; si la persona está pasando novedades, solo un rojo la interrumpe
      di(v.t);
    },
    /** La barra, o vacío si no hay nada que repasar. */
    barra(v, enSala) {
      barraDe = lista(v, enSala);
      if (!barraDe.length) { puesta = ''; return ''; }
      if (enSala) return barra(barraDe, 0, true);
      const k = salta ? 0 : Math.max(0, barraDe.findIndex((x) => x.clave === puesta));
      salta = false;
      puesta = barraDe[k].clave;
      return barra(barraDe, k, false);
    },
    /** Después de dibujar: los bordes y lo que se mueve. */
    pinta(v, ultima) {
      bordes(v.t);
      const cual = barraDe.find((x) => x.clave === puesta);
      if (cual) elementoDe(raiz, cual)?.classList.add('tb-ef', 'tb-ef-puesta');
      mueveNuevas();
      pintaMapa();
      late(ultima);
    },
    /** Pasa a otra novedad. Devuelve su elemento, para llevar la página hasta él. */
    pasa(paso) {
      eligio = true;
      const k = Math.max(0, barraDe.findIndex((x) => x.clave === puesta));
      puesta = barraDe[(k + Number(paso) + barraDe.length) % barraDe.length].clave;
      return elementoDe(raiz, barraDe.find((x) => x.clave === puesta));
    },
    /** «Visto»: en todos los periodos, porque es el mismo hecho. */
    visto() { pendientes = new Map(); ondas = new Map(); repasado = true; eligio = false; puesta = ''; calla(); },
    /** Sin sesión no queda nada de lo que se leía. */
    borra() {
      fotos = new Map(); pendientes = new Map(); ondas = new Map();
      nuevas = []; ondasNuevas = []; alPrincipio = []; barraDe = [];
      mapaDe = null; leidoA = null; repasado = false; eligio = false; puesta = ''; calla();
    },
  };
}

/** Lo que hace cada efecto, sobre una cifra de ejemplo dentro de la ventana: en la pantalla de verdad nunca se finge un cambio. */
export function muestra(raiz, puestos) {
  const el = raiz.querySelector('.tb-ef-muestra'), n = puestos.includes('fuerte') ? 1.7 : 1;
  el.classList.remove(...CLASES);
  void el.offsetWidth; // sin esto, la segunda vez no se ve cambiar
  el.classList.add(puestos.includes('rojo') ? 'tb-ef-rojo' : 'tb-ef-cambio', ...(n > 1 ? ['tb-ef-fuerte'] : []));
  if (!sinMovimiento(raiz.ownerDocument)) el.animate(...(puestos.includes('rojo') ? latido(n) : brillo(n)));
}
