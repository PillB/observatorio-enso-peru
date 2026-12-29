// «Personalizar»: la ventana donde cada persona ordena, pliega y quita, y el estado de su vista mientras dura la visita.
// Cada cambio se ve al momento detrás de la ventana y se guarda solo; qué se puede quitar lo decide disposicion.js.
import { html } from '../lib/dom.js';
import { aligera, esAlta, esFijo, gravedad, personaliza, porQueSigue, porQueSigueBloque, recuerda } from './disposicion.js';
import { conOculto, conOrden, conPliegue, conTodos, DE_SIEMPRE, enOrden, esDeSiempre, esMia, guarda, lee, movido, movidoEnRenglones, renglones, SE_PLIEGAN, SECCION, SECCIONES } from './preferencias.js';
import { vencidos } from './paneles.js';
import { chip } from './piezas.js';
import { pintor } from './redibujo.js';

const PANTALLA = { 1: 'amanecio', 2: 'viene' };
const NOMBRE = { amanecio: 'Cómo amaneció', viene: 'Lo que viene' };
/** Lo que se espera antes de decir un cambio: antes, la voz que lee el botón lo tapa, y cinco toques seguidos serían cinco avisos. */
const CALLA = 500;
/** Con tantos elementos o más, llevar el último al principio pide un botón propio. */
const LARGA = 6;

/** Las listas que se ordenan en cada pantalla. */
const DE_CADA = { amanecio: ['amanecio', 'temas', 'bloques'], viene: ['viene'] };

// --- La ventana ----------------------------------------------------------------------------------------------------

/** En el borde el botón no se apaga con ``disabled``: perdería el foco de quien lo está apretando. */
const flecha = (lista, id, nombre, paso, signo, dice, borde) => html`<button type="button" class="tb-btn tb-mueve" data-mueve="${lista}:${id}:${paso}" aria-label="${dice} ${nombre}" title="${dice}" ${borde ? html`aria-disabled="true"` : ''}><span aria-hidden="true">${signo}</span></button>`;

function renglon({ lista, id, nombre, casilla, nota }, k, todos) {
  const n = todos.length;
  return html`<li>${casilla && !esFijo(id) ? html`<label class="tb-ver"><input type="checkbox" data-casilla="${lista}:${id}" ${casilla.puesta ? html`checked` : ''}> <span>${nombre}</span></label>` : html`<span class="tb-ver">${nombre}</span>`}
    ${nota || ''}<span class="tb-lugar"><span class="visually-hidden">lugar </span>${k + 1}<span class="visually-hidden"> de ${n}</span></span>
    <span class="tb-mueven">${n >= LARGA ? flecha(lista, id, nombre, -n, '⤒', 'Llevar al inicio', !k) : ''}${flecha(lista, id, nombre, -1, '↑', 'Subir', !k)}${flecha(lista, id, nombre, 1, '↓', 'Bajar', k === n - 1)}</span></li>`;
}

const grupo = (titulo, nota, cosas) => html`<section class="tb-grupo-p"><h3>${titulo}</h3><p class="tb-nota">${nota}</p><ol class="tb-orden">${cosas.map(renglon)}</ol></section>`;

const seccionesDe = (pref, pantalla, apilada) => renglones(pref, pantalla, apilada).flat().map((id) => ({
  lista: pantalla, id, nombre: SECCION[id],
  nota: SE_PLIEGAN.includes(id) ? html`<label class="tb-plegar"><input type="checkbox" data-casilla="plegadas:${id}" aria-label="Plegada: ${SECCION[id]}" ${pref.plegadas.includes(id) ? html`checked` : ''}> Plegada</label>` : '',
}));

/** Los elementos de una lista en el orden de la persona, con su casilla y lo que hay que saber antes de quitarlos. */
function elementos(lista, cosas, ids, pref, nota) {
  const ocultos = pref.ocultos[lista] || {}, por = new Map(cosas.map((x) => [x.id, x]));
  return enOrden(ids, pref.orden[lista]).filter((id) => por.has(id)).map((id) => ({ lista, id, nombre: por.get(id).titulo, casilla: { puesta: !(id in ocultos) }, nota: nota(por.get(id), id in ocultos, ocultos[id]) }));
}

const nota = (id, oculto, porque) => (esFijo(id) ? html`<span class="tb-porque">se ve siempre</span>` : oculto && porque ? html`<span class="tb-porque">se ve igual: ${porque}</span>` : '');
const notaTema = (altos) => (f, oculto, peso) => html`${nota(f.id, oculto, porQueSigue(f, altos, peso))}${chip(f.chip, f.palabra)}`;
const notaBloque = (b, oculto, peso) => html`${nota(b.id, oculto, porQueSigueBloque(b, peso))}${b.vencidos ? chip('vencido', vencidos(b.vencidos)) : ''}`;

function listas(v, pref, altos, ids) {
  return html`${grupo('Temas de «Afuera»', 'Lo rojo y lo naranja va arriba y no se quita, y un peligro sin dato tampoco. Lo demás, como usted lo ponga.', elementos('temas', v.filas, ids, pref, notaTema(altos)))}
    ${v.bloques ? grupo('Bloques de «Adentro»', 'Un bloque que quitó vuelve solo cuando sus datos vencen.', elementos('bloques', v.bloques, v.bloques.map((b) => b.id), pref, notaBloque)) : ''}`;
}

function ventana({ v, pref, altos, ids, pantalla, apilada, antes, aviso }) {
  return html`<header class="tb-dialogo-cab"><h2 id="personalizar-titulo" tabindex="-1">Personalizar «${NOMBRE[pantalla]}»</h2><button type="button" class="tb-btn" data-listo>Listo</button></header>
    <div class="tb-dialogo-cuerpo">
      <p>Cada cambio se ve al momento y se guarda solo en este navegador, también después de salir: quien lo use después encontrará esta vista. No cambia los datos ni lo que se ve en otros equipos. La hoja impresa y el Modo sala no la siguen.</p>
      ${aviso ? html`<p class="tb-aviso">${aviso}</p>` : ''}
      ${grupo('Secciones', apilada ? 'De arriba abajo.' : 'De izquierda a derecha y de arriba abajo. Una sección plegada deja su ancho a las demás.', seccionesDe(pref, pantalla, apilada))}
      ${pantalla === 'amanecio' ? listas(v, pref, altos, ids) : ''}
    </div>
    <footer class="tb-dialogo-pie"><button type="button" class="tb-btn" data-deshacer ${JSON.stringify(pref) === JSON.stringify(antes) ? html`aria-disabled="true"` : ''}>Deshacer estos cambios</button><button type="button" class="tb-btn" data-siempre ${esDeSiempre(pref) && !aviso ? html`aria-disabled="true"` : ''}>Volver a la vista original</button></footer>`;
}

// --- El estado de la vista ------------------------------------------------------------------------------------------

/**
 * ``dialogo``: la ventana, con ``.tb-pinta`` y ``[role=status]`` adentro: con ella abierta, el lector de pantalla no oye lo de
 * afuera. ``ids``: los temas de «Afuera», en el orden de siempre. ``pantalla``: la que se mira. ``apilada``: si las secciones
 * van una debajo de otra.
 */
export function personal({ dialogo, redibuja, pantalla, apilada, baja = () => false, ids, almacen = () => localStorage, reloj = globalThis, ventanaDe = globalThis }) {
  let { valor: pref, aviso } = lee(almacen);
  let altos = new Map(), entera = null, fuera = { temas: [], bloques: [] }, antes = pref, espera = null, desde = null, porDecir = '';
  let llegada = null, vieja; // la hora del último dato, y la del que había cuando otra pestaña cambió la vista
  const cuerpo = pintor(dialogo.querySelector('.tb-pinta')), voz = dialogo.querySelector('[role=status]');

  function pinta() {
    if (!dialogo.open) return;
    const cual = PANTALLA[pantalla()];
    if (!entera || !cual) { dialogo.close(); return; }
    cuerpo.pinta(ventana({ v: entera, pref, altos, ids, pantalla: cual, apilada: apilada(), antes, aviso }).toString());
    // La casilla que alguien tocó ya no mira su atributo: sin esto, «Deshacer» no la devuelve.
    for (const x of dialogo.querySelectorAll('input')) x.checked = x.hasAttribute('checked');
  }

  /** Todo cambio parte de lo guardado: otra pestaña pudo cambiarlo y su aviso venir en camino. Si lo cambió, el dato de aquí es viejo. */
  function relee() {
    if (aviso) return;
    const era = JSON.stringify(pref);
    ({ valor: pref, aviso } = lee(almacen));
    if (JSON.stringify(pref) !== era) vieja = llegada;
  }

  /** ``como``: de la vista de ahora a la nueva. */
  function cambia(como) {
    const era = aviso;
    relee();
    pref = como(pref);
    aviso = guarda(almacen, pref);
    redibuja();
    if (aviso && aviso !== era) { porDecir = aviso; dice(''); }
  }

  /** Dice un cambio cuando la persona deja de tocar: solo el último, para no leer cinco lugares seguidos. Si además no se pudo
   * guardar, también. */
  function dice(texto) {
    voz.textContent = '';
    reloj.clearTimeout(espera);
    espera = reloj.setTimeout(() => { voz.textContent = [texto, porDecir].filter(Boolean).join(' '); desde = null; porDecir = ''; }, CALLA);
  }

  /** El orden de una lista en la vista ``p``. Un tema y una sección pueden llamarse igual por dentro: ``lluvia`` es de las dos. */
  const orden = (lista, p = pref) => (lista === 'temas' ? enOrden(ids, p.orden.temas)
    : lista === 'bloques' ? enOrden((entera.bloques || []).map((b) => b.id), p.orden.bloques) : renglones(p, lista, apilada()).flat());
  const suyo = (lista, id) => (lista === 'temas' ? entera.filas : entera.bloques).find((x) => x.id === id);
  const nombreDe = (lista, id) => (SECCIONES[lista] ? SECCION[id] : suyo(lista, id).titulo);

  function mueve(cual) {
    const [lista, id, pasos] = cual.split(':'), paso = Number(pasos), era = orden(lista);
    const es = SECCIONES[lista] ? movidoEnRenglones(renglones(pref, lista, apilada()), id, paso) : movido(era, id, paso);
    if (es.join() === era.join()) return;
    if (desde?.id !== id) desde = { id, lugar: era.indexOf(id) + 1 };
    const { lugar } = desde;
    cambia((p) => conOrden(p, lista, es, orden(lista, DE_SIEMPRE)));
    dialogo.querySelector(`[data-mueve="${cual}"]`)?.closest('li').scrollIntoView({ block: 'nearest' });
    dice(`${nombreDe(lista, id)}: ahora ${orden(lista).indexOf(id) + 1} de ${es.length}, antes ${lugar}.`);
  }

  /** Con cuánto pesa hoy se quita: así se sabe si después empeora. */
  function pesoDe(lista, id) {
    const x = suyo(lista, id);
    return lista === 'temas' && esAlta(x) ? 2 : gravedad(x);
  }
  const porQue = (lista, id, peso) => (lista === 'temas' ? porQueSigue(suyo(lista, id), altos, peso) : porQueSigueBloque(suyo(lista, id), peso));

  function casilla({ dataset, checked }) {
    const [lista, id] = dataset.casilla.split(':');
    if (lista === 'plegadas') { cambia((p) => conPliegue(p, id, checked)); return; }
    const peso = checked ? null : pesoDe(lista, id), porque = checked ? '' : porQue(lista, id, peso);
    cambia((p) => conOculto(p, lista, id, peso));
    if (porque) dice(`${nombreDe(lista, id)} se ve igual: ${porque}.`); // la casilla quedó vacía y el tema sigue ahí
  }

  /** El botón que la persona acaba de usar ya no está: el teclado sigue desde «Personalizar» y no desde el principio. */
  function conFoco() {
    const doc = dialogo.ownerDocument;
    if (!doc.activeElement || doc.activeElement === doc.body) doc.querySelector('[data-personalizar="boton"]')?.focus();
  }

  /** Devuelve lo que se quitó de una lista y sigue desde lo primero que volvió. Si nada volvió porque todo estaba a la vista, desde lo
   * último: el botón está al pie, y en un teléfono ir a la cabecera, o a un tema que nunca se fue, sube toda la página. */
  function muestra(lista) {
    const volvieron = fuera[lista];
    cambia((p) => conTodos(p, lista));
    const filas = [...dialogo.ownerDocument.querySelectorAll(lista === 'temas' ? '[data-dimension]' : '[data-bloque]')];
    (filas.find((x) => volvieron.includes(x.dataset.dimension || x.dataset.bloque)) || filas.at(-1)).focus();
  }

  /** Lo que se quitó pesando algo y hoy no pesa se anota, también en lo que «Deshacer» devuelve. Solo con un dato que llegó después de
   * que otra pestaña cambiara la vista: la que quedó atrás no pide datos, y con su verde de hace horas deshacía lo que en la otra se
   * acababa de quitar en amarillo. */
  function calma(v) {
    const menos = (p) => aligera(p, v, altos);
    if (llegada === vieja) return;
    antes = menos(antes);
    if (menos(pref) === pref) return;
    relee();
    if (llegada === vieja) return; // la cambió otra pestaña y su aviso viene en camino
    pref = menos(pref);
    aviso = guarda(almacen, pref);
  }

  function abre() {
    antes = pref;
    voz.textContent = '';
    dialogo.showModal();
    pinta();
    dialogo.querySelector('h2').focus();
  }

  dialogo.addEventListener('close', () => { if (!dialogo.open) { cuerpo.borra(); conFoco(); } }); // nombra temas y bloques con su nivel: cerrada no queda nada
  dialogo.addEventListener('change', (ev) => { if (ev.target.dataset.casilla) casilla(ev.target); });
  ventanaDe.addEventListener('storage', (ev) => { if (esMia(ev)) { ({ valor: pref, aviso } = lee(almacen)); vieja = llegada; redibuja(); } }); // lo cambió otra pestaña

  return {
    /** Cada dibujo, también en la sala: qué estuvo en alerta y qué dejó de estarlo. En la sala nadie ve esta vista, pero lo que pasa
     * mientras tanto cuenta al volver. ``cuando``: la hora del último dato que llegó. */
    sigue(v, cuando) {
      entera = v;
      llegada = cuando;
      altos = recuerda(v.filas, altos);
      calma(v);
    },
    /** La vista que se dibuja, a partir de la completa. ``menos``: las filas que hoy no entran enteras. */
    vista(v, menos = 0) {
      const suya = personaliza(v, pref, { altos, ids, apilada: apilada(), baja: baja(), menos });
      // Solo los nombres: lo de adentro no puede quedar en la memoria de la página después de salir.
      fuera = Object.fromEntries(Object.entries(suya.quitado).map(([lista, x]) => [lista, x.fuera.map((y) => y.id)]));
      pinta();
      return suya;
    },
    /** Lo que dice la cabecera si la vista no es la de siempre: una captura enviada a otro lleva el aviso. */
    marca() {
      const cual = PANTALLA[pantalla()], n = cual === 'amanecio' ? fuera.temas.length + fuera.bloques.length : 0, p = pref.plegadas.filter((id) => SECCIONES[cual]?.includes(id) && !DE_SIEMPRE.plegadas.includes(id)).length;
      const que = [p && `${p}\u00a0${p === 1 ? 'plegada' : 'plegadas'}`, n && `${n}\u00a0${n === 1 ? 'quitado' : 'quitados'}`, (DE_CADA[cual] || []).some((l) => pref.orden[l]?.length) && 'orden propio'].filter(Boolean).join(', ');
      return que ? html`<button type="button" class="tb-link tb-personal" data-personalizar="vista">Vista personal: ${que}</button>` : '';
    },
    /** Distingue una vista de otra: al plegar, quitar u ordenar se vuelve a medir lo que entra. */
    clave: () => JSON.stringify(pref),
    boton: () => (PANTALLA[pantalla()] ? html`<button type="button" class="tb-btn" data-personalizar="boton">Personalizar</button>` : ''),
    avisos: () => (aviso ? [aviso] : []),
    cierra() { entera = null; pinta(); },
    acciones: {
      personalizar: abre,
      listo: () => dialogo.close(),
      deshacer: () => cambia(() => antes),
      siempre: () => cambia(() => DE_SIEMPRE),
      pliega: (id) => { const plegada = !pref.plegadas.includes(id); cambia((p) => conPliegue(p, id, plegada)); },
      muestra,
      mueve,
    },
  };
}
