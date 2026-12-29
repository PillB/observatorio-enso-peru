// La página del mapa. No pide nada a la red: todo lo que muestra viene en este mismo archivo.
import { ANCHOS, VACIO, arma, colocados, cuenta, donde, frase, html, indice, lee, masNuevo, mete, normaliza, paraAgente, reabre, siguiente } from './logica.mjs';

// Antes de dibujar nada: es lo que se guarda, con otras marcas, al tocar «Guardar con mis marcas».
const ORIGINAL = [...document.childNodes].map((n) => (n.nodeType === 10 ? '<!doctype html>' : n.outerHTML || `<!--${n.data}-->`)).join('\n');
const BORRADOR = 'mapa-tablero', ARCHIVO = 'mapa-tablero.html', AGENDA = { escritorio: 768, telefono: 844 };

const $ = (sel, raiz = document) => raiz.querySelector(sel);
const datos = (id) => JSON.parse($(`#${id}`).textContent);
const fuente = datos('fuente'), capturas = datos('capturas');
const pantallas = arma(fuente, capturas), lugares = indice(pantallas);
const porId = new Map(pantallas.map((p) => [p.id, p]));
const bloque = (id) => fuente.bloques.find((b) => b.id === id);
const app = $('#app'), oscuro = matchMedia('(prefers-color-scheme: dark)'), estrecho = matchMedia('(max-width: 1099px)');

const e = { doc: VACIO, aviso: '', vista: '', pantalla: 'amanecio', lugar: 'amanecio', ancho: innerWidth < 720 ? 'telefono' : 'escritorio', real: false, borrador: null, dibuja: false, error: '' };

// --- Guardar y recuperar --------------------------------------------------------------------------------------------

function delNavegador() {
  try {
    return normaliza(JSON.parse(localStorage.getItem(BORRADOR)), fuente);
  } catch { return null; }
}

function carga(archivo) {
  const borrador = delNavegador();
  const usa = masNuevo(borrador, archivo) && JSON.stringify(borrador.marcas.concat(borrador.respuestas)) !== JSON.stringify(archivo.marcas.concat(archivo.respuestas));
  e.doc = structuredClone(usa ? borrador : archivo);
  e.aviso = usa ? 'borrador' : '';
}

function guarda() {
  e.doc.guardado = new Date().toISOString();
  try {
    localStorage.setItem(BORRADOR, JSON.stringify(e.doc));
  } catch { /* sin almacenamiento, las marcas viven hasta cerrar la pestaña: por eso hay dos botones para llevárselas */ }
}

// --- Piezas ---------------------------------------------------------------------------------------------------------

const hrefDe = (id) => `#/lugar/${id}`;
const numero = (id) => { const n = cuenta(e.doc.marcas, id); return n ? html`<span class="n" title="Marcas aquí">${n}</span>` : ''; };
const corto = (l) => (l.corto || '').replace('{n}', [...lugares.values()].filter((x) => x.padre === l.id).length);
const caja = (id, clase = '') => {
  const l = lugares.get(id);
  return html`<a class="caja ${clase}" href="${hrefDe(id)}" data-nodo="${id}"><b>${l.nombre}</b>${l.corto ? html`<small>${corto(l)}</small>` : ''}${numero(id)}</a>`;
};

function cabecera() {
  const n = e.doc.marcas.length, aqui = (v) => (e.vista === v ? html`aria-current="page"` : '');
  return html`<header class="cab"><h1>Mapa del Tablero</h1>
    <nav aria-label="Partes del mapa"><a href="#/" ${aqui('mapa')}>Mapa</a><a href="${hrefDe(e.lugar)}" ${aqui('ver')}>Pantallas</a><a href="#/marcas" ${aqui('marcas')}>Mis marcas ${n ? html`<span class="n">${n}</span>` : ''}</a></nav>
    <div class="fin"><button type="button" class="btn" data-do="copiar">Copiar para mi agente</button><button type="button" class="btn" data-do="guardar">Guardar con mis marcas</button></div></header>${avisos()}`;
}

const sinGuardar = () => Boolean(e.borrador) && !vacia(e.borrador);
function avisos() {
  const b = e.borrador, enMano = b && !b.id && e.vista !== 'marcas' && b.bloques.length;
  return html`${e.aviso ? html`<div class="aviso" role="status"><span>Seguimos con lo que marcaste la última vez en este navegador.</span><button type="button" class="enlace" data-do="delArchivo">Usar lo que trae el archivo</button><button type="button" class="enlace" data-do="callar">Entendido</button></div>` : ''}
    ${enMano ? html`<div class="aviso" role="status"><span>Estás ubicando <b>${b.bloques.map((x) => bloque(x).nombre).join(' y ')}</b>. Toca el lugar donde va.</span><button type="button" class="enlace" data-do="suelta">Cancelar</button></div>` : ''}
    ${e.vista === 'marcas' && sinGuardar() ? html`<div class="aviso" role="status"><span>Tienes una marca sin guardar.</span><a class="enlace" href="${hrefDe(e.lugar)}">Volver a ella</a></div>` : ''}`;
}

// --- El diagrama ----------------------------------------------------------------------------------------------------

const PLANO = { amanecio: ['amanecio/afuera', 'amanecio/mapa', 'amanecio/adentro', 'amanecio/proximo'], viene: ['viene/lluvia', 'viene/riesgo', 'viene/medidas', 'viene/senales'] };
const CABECERA = ['cabecera/titular', 'cabecera/franja', 'cabecera/menu', 'cabecera/botones'];

const tarjeta = (id) => {
  const p = porId.get(id);
  return html`<article class="pan p-${id}" data-nodo="${id}"><header><a href="${hrefDe(id)}"><b>${p.nombre}</b><code>${p.ruta}</code></a></header><div class="pan-plano">${PLANO[id].map((x) => caja(x))}</div></article>`;
};
const fichaDe = (p) => html`<li><a class="ficha" href="${hrefDe(p.id)}">${p.nombre}${numero(p.id)}</a></li>`;
const grupo = (seccion) => html`<div data-nodo="detalle:${seccion}"><h3>${seccion}</h3><ul class="fichas">${pantallas.filter((p) => p.seccion === seccion).map(fichaDe)}</ul></div>`;
const publicas = () => {
  const hay = pantallas.filter((p) => p.grupo === 'publico' && !p.maqueta);
  return hay.length ? html`<ul class="fichas publicas">${hay.map(fichaDe)}</ul>` : html`<a class="caja por-hacer" href="${hrefDe('publico')}"><b>Datos públicos</b><small>Una vista aparte, sin cuenta. Todavía no hay ninguna.</small>${numero('publico')}</a>`;
};

function bandeja() {
  const mano = e.borrador?.bloques || [], pr = fuente.propuesta.pr, hay = colocados(e.doc.marcas, fuente.bloques);
  const ficha = (b) => html`<li><button type="button" class="ficha" data-do="toma" data-id="${b.id}" aria-pressed="${mano.includes(b.id)}">${b.nombre}${b.veces ? html` <small>${b.veces} ${b.veces === 1 ? 'lugar' : 'lugares'}</small>` : ''}</button></li>`;
  return html`<section class="bandeja" aria-labelledby="t-bandeja"><h2 id="t-bandeja">Bloques del PR ${pr}</h2><p class="nota">${hay.some((b) => b.veces) ? '' : 'Todavía no tienen lugar. '}Toca uno y luego dónde va: puede ir en varios sitios.</p>${capturas.propuesta ? html`<a class="enlace" href="${hrefDe('propuesta')}">Ver esa vista</a>` : ''}
    <ul class="fichas">${hay.map(ficha)}</ul></section>`;
}

const vistaMapa = () => html`<main class="lamina">
  <ol class="pasos"><li>Toca una parte para verla en su pantalla.</li><li>Di qué quieres ahí.</li><li>Copia o guarda, y dáselo a tu agente.</li></ol>
  <div class="plano"><svg class="lineas" aria-hidden="true"></svg>
    <section class="zona cuenta" aria-labelledby="t-con"><h2 id="t-con">Tablero, con cuenta <span>· un menú arriba cambia entre las tres pantallas</span></h2>
      <div class="tira">${CABECERA.map((x) => caja(x))}</div>
      ${tarjeta('amanecio')}${tarjeta('viene')}
      ${caja('ventana/tema', 'ventanas')}${caja('ventana/zona', 'ventanas v-zona')}
      <article class="pan det" data-nodo="detalle"><header><a href="${hrefDe('detalle/lluvia')}"><b>Detalle</b><code>#/detalle/&lt;tema&gt;</code></a></header><div class="grupos">${['Frente externo', 'Frente interno', 'Decidir'].map(grupo)}</div></article></section>
    <div class="lado"><section class="zona" aria-labelledby="t-sin"><h2 id="t-sin">Sin cuenta</h2>${caja('ingreso')}${publicas()}</section>
      <section class="zona por-hacer" aria-labelledby="t-nuevo"><h2 id="t-nuevo">Un lugar nuevo</h2><p class="nota">Si ninguno de los de hoy sirve.</p><ul class="fichas">${porId.get('nuevo').lugares.map(fichaDe)}</ul></section></div></div>
  <ul class="oculto">${fuente.relaciones.map((r) => html`<li>${r.que}</li>`)}</ul>${bandeja()}</main>`;

/** El camino entre dos cajas: de frente si están a la misma altura, al costado de una ventana, o de arriba abajo. */
function traza(a, b, alCostado) {
  const x = (a.left + a.right) / 2, y = a.medio, dentro = x > b.left + 8 && x < b.right - 8;
  if (a.right <= b.left && y > b.top && y < b.bottom) return `M${a.right} ${y}H${b.left - 3}`;
  if (dentro) return `M${x} ${a.sale}V${b.top - 3}`;
  if (alCostado) return `M${x} ${a.sale}V${b.medio}H${x < b.left ? b.left - 3 : b.right + 3}`;
  return `M${x} ${a.sale}V${(a.sale + b.top) / 2}H${b.left + 40}V${b.top - 3}`;
}

function lineas() {
  const svg = $('.lineas');
  if (!svg || !svg.getClientRects().length) return;
  const o = svg.getBoundingClientRect();
  const rect = (id) => {
    const el = $(`.plano [data-nodo="${id}"]`), r = el.getBoundingClientRect(), pan = (el.closest('.pan') || el).getBoundingClientRect();
    return { left: r.left - o.left, right: r.right - o.left, top: pan.top - o.top, bottom: r.bottom - o.top, medio: (r.top + r.bottom) / 2 - o.top, sale: pan.bottom - o.top };
  };
  const caminos = fuente.relaciones.map((r) => html`<path d="${traza(rect(r.de), rect(r.a), r.a.startsWith('ventana'))}" marker-end="url(#punta)"/>`);
  svg.innerHTML = String(html`<defs><marker id="punta" viewBox="0 0 8 8" refX="6" refY="4" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L8 4L0 8z"/></marker></defs>${caminos}`);
}

// --- Una pantalla ---------------------------------------------------------------------------------------------------

const GRUPOS = [['principal', 'Pantallas principales'], ['Frente externo', 'Detalle: frente externo'], ['Frente interno', 'Detalle: frente interno'], ['Decidir', 'Detalle: decidir'], ['ventana', 'Ventanas'], ['publico', 'Sin cuenta'], ['aparte', ''], ['nuevo', 'Por construir'], ['propuesta', 'Propuesta']];
const deGrupo = (g) => pantallas.filter((p) => (p.seccion || p.grupo) === g);
const lista = () => html`<nav class="lista" aria-label="Pantallas">${GRUPOS.filter(([g]) => deGrupo(g).length).map(([g, t]) => html`${t ? html`<h2>${t}</h2>` : ''}${deGrupo(g).map((p) => html`<a href="${hrefDe(p.id)}" ${p.id === e.pantalla ? html`aria-current="page"` : ''}>${p.nombre}${numero(p.id)}</a>`)}`)}</nav>`;
const elige = () => html`<label class="elige">Pantalla<select data-cambia="pantalla">${GRUPOS.map(([g]) => deGrupo(g).map((p) => html`<option value="${p.id}" ${p.id === e.pantalla ? html`selected` : ''}>${lugares.get(p.id).camino.join(' › ')}</option>`))}</select></label>`;

function rotulo(p) {
  if (p.propuesta) return `Copia del PR ${fuente.propuesta.pr} (${capturas.propuesta.commit}), sin revisar y sin lugar todavía.`;
  if (p.maqueta) return 'Maqueta: todavía no está construido.';
  return `Así se ve hoy (${capturas.commit}), con datos de ejemplo.`;
}

const ANCHO = { escritorio: 'Escritorio', telefono: 'Teléfono' };
const escena = (p) => html`<section class="escena" aria-labelledby="t-escena"><div class="escena-cab"><h2 id="t-escena" tabindex="-1">${lugares.get(p.id).camino.join(' › ')}</h2><code>${p.ruta}</code>
    <div class="anchos">${Object.entries(ANCHO).map(([id, n]) => html`<button type="button" class="ficha" data-do="ancho" data-id="${id}" aria-pressed="${e.ancho === id}">${n}</button>`)}<button type="button" class="ficha" data-do="real" aria-pressed="${e.real}">Tamaño real</button></div></div>
  <div class="deslizar"><div class="marco ${p.maqueta || p.propuesta ? 'falta' : ''}"><div class="lienzo"></div></div></div>
  <p class="pie nota">${rotulo(p)} Toca cualquier parte, o elígela en la lista.</p></section>`;

const vistaVer = () => html`<main class="ver">${lista()}${elige()}${escena(porId.get(e.pantalla))}<aside class="panel" aria-label="Lo elegido"></aside></main>`;

const copiaDe = (p) => (p.propuesta ? capturas.propuesta : capturas.pantallas[p.id]);
function paginaCopia(p) {
  const c = copiaDe(p), estilo = p.propuesta ? c.css : capturas.css;
  return `<!doctype html><html lang="es" data-theme="${oscuro.matches ? 'dark' : 'light'}"><head><meta charset="utf-8"><style>${estilo}\n${fuente.copia}</style></head><body class="tb${c.ventana ? ' con-ventana' : ''}" inert>${(e.ancho === 'telefono' && c.telefono) || c.html}</body></html>`;
}

function altoDe(doc, base) {
  const ventana = $('dialog', doc);
  return ventana ? Math.max(base, ventana.offsetHeight + 40) : Math.max(base, doc.documentElement.scrollHeight);
}

function rectangulos(doc, ancho) {
  return [...doc.querySelectorAll('[data-lugar]')].map((el) => {
    const r = el.getBoundingClientRect(), x = Math.max(0, r.left);
    return { id: el.dataset.lugar, x, y: r.top, ancho: Math.min(ancho, r.right) - x, alto: r.height };
  }).filter((r) => r.ancho > 4 && r.alto > 4).sort((a, b) => b.ancho * b.alto - a.ancho * a.alto);
}

/** La copia va en un marco aparte para que valgan sus propias reglas de ancho; encima, un botón por lugar. */
function monta() {
  const p = porId.get(e.pantalla), ancho = ANCHOS[e.ancho], base = AGENDA[e.ancho], lienzo = $('.lienzo');
  const marco = Object.assign(document.createElement('iframe'), { title: `Copia de «${p.nombre}»`, tabIndex: -1, srcdoc: paginaCopia(p) });
  marco.setAttribute('sandbox', 'allow-same-origin');
  marco.setAttribute('aria-hidden', 'true');
  marco.style.width = `${ancho}px`;
  e.alto = Math.max(base, copiaDe(p).alto[e.ancho]); // lo medido al copiar vale hasta medirlo aquí, y si el navegador no deja medir
  marco.style.height = `${base}px`;
  marco.addEventListener('load', () => {
    const doc = marco.contentDocument;
    if (!doc || !marco.isConnected) return;
    e.alto = altoDe(doc, base);
    marco.style.height = `${e.alto}px`;
    e.rects = rectangulos(doc, ancho);
    lienzo.dataset.lista = p.id;
    toques();
    encuadra();
  });
  e.rects = [];
  lienzo.replaceChildren(marco, Object.assign(document.createElement('div'), { className: 'toques' }));
  toques();
  ajusta();
}

function toques() {
  const capa = $('.toques');
  if (!capa) return;
  const primero = new Set();
  const toque = (r) => {
    const n = primero.has(r.id) ? 0 : e.doc.marcas.filter((m) => m.lugar === r.id).length;
    primero.add(r.id);
    return html`<button type="button" tabindex="-1" class="toque ${r.id === e.lugar ? 'elegido' : ''}" data-do="lugar" data-id="${r.id}" title="${lugares.get(r.id)?.nombre}" style="left:${r.x}px;top:${r.y}px;width:${r.ancho}px;height:${r.alto}px">${n ? html`<span class="n">${n}</span>` : ''}</button>`;
  };
  const base = AGENDA[e.ancho];
  capa.setAttribute('aria-hidden', 'true');
  capa.innerHTML = String(html`${e.rects.map(toque)}${e.alto > base + 8 ? html`<div class="pliegue" style="top:${base}px"><span>Hasta aquí se ve sin desplazarse</span></div>` : ''}${dibujos()}`);
  $('.marco').classList.toggle('dibujando', e.dibuja);
}

function dibujos() {
  const aqui = new Set([e.pantalla, ...porId.get(e.pantalla).lugares.map((l) => l.id)]), b = e.borrador;
  const marcas = e.doc.marcas.filter((m) => m.id !== b?.id && aqui.has(m.lugar));
  return [...marcas, ...(b ? [{ ...b, suyo: 'suyo' }] : [])].filter((m) => m.recuadro && m.vista === e.ancho).map(({ recuadro: r, bloques, id, suyo }) => html`<div class="dibujo ${suyo}" style="left:${r.x}px;top:${r.y}px;width:${r.ancho}px;height:${r.alto}px"><span>${bloques.map((x) => bloque(x).nombre).join(' y ') || id || 'Lo tuyo'}</span></div>`);
}

function ajusta() {
  const marco = $('.marco');
  if (!marco) return;
  const ancho = ANCHOS[e.ancho], cabe = $('.deslizar').clientWidth - 2, escala = e.real ? 1 : Math.min(1, cabe / ancho);
  marco.style.setProperty('--escala', escala);
  marco.style.width = `${ancho * escala + 2}px`;
  marco.style.height = `${e.alto * escala + 2}px`;
  Object.assign($('.lienzo').style, { width: `${ancho}px`, height: `${e.alto}px`, transform: `scale(${escala})` });
}

/** Trae a la vista lo que se acaba de elegir. En el teléfono el panel tapa la mitad de abajo, así que va arriba. */
function encuadra() {
  ajusta();
  const sitio = `${e.pantalla} ${e.lugar} ${e.ancho} ${e.rects.length > 0}`, el = $('.toque.elegido');
  if (el && e.visto !== sitio) el.scrollIntoView({ block: estrecho.matches ? 'start' : 'nearest', inline: 'nearest' });
  e.visto = sitio;
}

// --- El panel -------------------------------------------------------------------------------------------------------

const irA = (id) => {
  const l = lugares.get(id);
  return l ? html` <a class="enlace" href="${hrefDe(id)}">Ver ${l.camino.join(' › ')}</a>` : '';
};
const dato = (t, v, extra = '') => (v || extra ? html`<div><dt>${t}</dt><dd>${v}${extra}</dd></div>` : '');
const tecnico = (l) => html`<details class="tec"><summary>Para tu agente</summary><p><code>${l.id}</code></p>${l.archivo ? html`<p><code>${l.archivo}</code></p>` : ''}${l.funcion ? html`<p><code>${l.funcion}()</code></p>` : ''}</details>`;

const nivel = (l, p) => Math.max(0, lugares.get(l.id).camino.length - (l.id.startsWith('cabecera') ? 2 : lugares.get(p.id).camino.length + 1));
const partes = (p) => html`<div><h4>Partes de esta pantalla</h4><ul class="partes">${p.lugares.map((l) => html`<li><button type="button" class="h${nivel(l, p)}" data-do="lugar" data-id="${l.id}" data-foco="parte-${l.id}"><span>${l.nombre}</span>${numero(l.id)}</button></li>`)}</ul></div>`;

const tarjetaMarca = (m, conLugar) => html`<li class="marca ${m.hecha ? 'hecha' : ''}"><strong>${frase(m, fuente, lugares)}</strong>${m.nota ? html`<p>${m.nota}</p>` : ''}${m.recuadro ? html`<p class="nota">Con un recuadro dibujado (${ANCHO[m.vista].toLowerCase()}).</p>` : ''}${m.hecha ? html`<p class="nota">Hecha${m.pr ? ` en el PR ${m.pr}` : ''}.</p>` : ''}
  <div class="acciones">${conLugar && lugares.has(m.lugar) ? html`<a class="enlace" href="${hrefDe(m.lugar)}">Ver el lugar</a>` : ''}<button type="button" class="enlace" data-do="edita" data-id="${m.id}">Cambiar</button>${m.accion === 'poner' && m.bloques.length ? html`<button type="button" class="enlace" data-do="repite" data-id="${m.id}">Poner también en otro lugar</button>` : ''}<button type="button" class="enlace" data-do="borra" data-id="${m.id}">Borrar</button></div></li>`;

/** En lo que no existe solo se puede poner o preguntar; un bloque de la propuesta no se pone sobre sí mismo. */
function accionesDe(l) {
  const no = l.bloque ? ['poner', 'reemplazar'] : porId.get(e.pantalla).maqueta ? ['cambiar', 'reemplazar', 'quitar'] : [];
  return fuente.acciones.filter((a) => !no.includes(a.id));
}
const cabeAqui = (l) => Boolean(e.borrador) && accionesDe(l).some((a) => a.id === e.borrador.accion);
const inicio = (l) => html`<div><h4>¿Qué quieres aquí?</h4><div class="fichas">${l.bloque ? html`<button type="button" class="ficha" data-do="toma" data-id="${l.bloque}">Elegir dónde va</button>` : ''}${accionesDe(l).map((a) => html`<button type="button" class="ficha" data-do="empieza" data-id="${a.id}" data-foco="accion-${a.id}">${a.nombre}</button>`)}</div></div>`;

const opcion = (tipo, nombre, x, puesto) => html`<label class="ficha"><input type="${tipo}" name="${nombre}" value="${x.id}" data-foco="${nombre}-${x.id}" ${puesto ? html`checked` : ''}>${x.nombre}</label>`;
const pieza = (titulo, fichas) => html`<fieldset><legend>${titulo}</legend><div class="fichas">${fichas}</div></fieldset>`;
const AYUDA = {
  poner: 'Qué se ve, con qué cifras y de qué tamaño. Si es una sola parte del bloque, dilo aquí.', cambiar: 'Qué cambia y por qué.',
  reemplazar: 'Qué se pierde de lo de hoy y qué se gana.', quitar: 'Por qué sobra. Se puede dejar vacío.', preguntar: 'Tu pregunta.',
};

function formulario(l) {
  const b = e.borrador, lleva = ['poner', 'reemplazar'].includes(b.accion);
  return html`<form data-do-envia="marca">${pieza(b.id ? 'Cambiar la marca. Para moverla, toca otro lugar' : '¿Qué quieres aquí?', accionesDe(l).map((a) => opcion('radio', 'accion', a, a.id === b.accion)))}
    ${lleva ? pieza('¿Qué va? Elige uno o más, o descríbelo abajo', fuente.bloques.map((x) => opcion('checkbox', 'bloques', x, b.bloques.includes(x.id)))) : ''}
    ${b.accion === 'poner' ? pieza('¿Dónde exactamente?', fuente.posiciones.map((x) => opcion('radio', 'posicion', x, x.id === b.posicion))) : ''}
    <div><label class="campo" for="nota">Descríbelo</label><textarea id="nota" name="nota" maxlength="4000" data-foco="nota" aria-describedby="nota-a">${b.nota}</textarea><p class="nota" id="nota-a">${AYUDA[b.accion]} El repositorio es público: no escribas nombres de personas ni cifras internas.</p></div>
    ${lleva ? html`<div class="acciones"><button type="button" class="btn" data-do="dibuja" data-foco="dibuja">${b.recuadro ? 'Volver a dibujar el recuadro' : 'Dibujar el recuadro en la pantalla'}</button>${b.recuadro ? html`<button type="button" class="enlace" data-do="sinDibujo">Quitar el recuadro</button>` : ''}</div>` : ''}
    <p class="mal" role="alert">${e.error}</p>
    <div class="acciones guarda"><button type="submit" class="btn btn-1">Guardar la marca</button><button type="button" class="enlace" data-do="suelta">Cancelar</button></div></form>`;
}

function panelDibujo() {
  return html`<p><strong>Arrastra sobre la pantalla</strong> para dibujar el espacio que ocuparía.</p><p><button type="button" class="btn" data-do="noDibuja">Cancelar el dibujo</button></p>`;
}

function contenidoPanel() {
  if (e.dibuja) return panelDibujo();
  const l = lugares.get(e.lugar), p = porId.get(e.pantalla), entera = l.id === p.id, suyas = e.doc.marcas.filter((m) => m.lugar === l.id && m.id !== e.borrador?.id), enCurso = cabeAqui(l);
  return html`${entera ? '' : html`<p><button type="button" class="enlace" data-do="lugar" data-id="${p.id}" data-foco="volver">← Todas las partes de «${p.nombre}»</button></p>`}
    <div><p class="camino">${l.camino.slice(0, -1).join(' › ')}</p><h3 tabindex="-1">${l.nombre}</h3><p>${l.que}</p></div>
    <dl>${dato('Qué cabe', l.cabe)}${dato('Al tocarlo', l.toca, l.lleva ? irA(l.lleva) : '')}</dl>
    ${suyas.length ? html`<ul class="apila">${suyas.map((m) => tarjetaMarca(m, false))}</ul>` : ''}${enCurso ? formulario(l) : inicio(l)}${entera && !enCurso ? partes(p) : ''}${tecnico(l)}`;
}

/** Vuelve a dibujar el panel sin que el teclado pierda su sitio. */
function panel() {
  const el = $('.panel');
  if (!el) return;
  const activo = document.activeElement, dentro = el.contains(activo), foco = activo?.dataset?.foco;
  el.innerHTML = String(contenidoPanel());
  el.classList.toggle('abierto', !e.dibuja && (Boolean(e.borrador) || e.lugar !== e.pantalla));
  if (dentro) (el.querySelector(`[data-foco="${CSS.escape(foco || '-')}"]`) || $('h3', el) || $('button', el)).focus();
}

// --- Mis marcas -----------------------------------------------------------------------------------------------------

function vistaMarcas() {
  const { marcas, respuestas } = e.doc;
  return html`<main class="mis"><section aria-labelledby="t-mis"><h2 id="t-mis">Mis marcas</h2>${marcas.length ? html`<ul class="apila">${marcas.map((m) => tarjetaMarca(m, true))}</ul>` : html`<p>Todavía no hay marcas. <a class="enlace" href="#/">Empieza por el mapa</a>.</p>`}
      <p class="nota">Bloques sin lugar: ${colocados(marcas, fuente.bloques).filter((b) => !b.veces).map((b) => b.nombre).join(', ') || 'ninguno'}.</p></section>
    <section aria-labelledby="t-preg"><h2 id="t-preg">Preguntas sobre tu vista</h2><p class="nota">Con esto tu agente puede proponer una maqueta. Responde las que puedas.</p>${fuente.preguntas.map((p) => html`<div class="pregunta"><label for="p-${p.id}">${p.texto}</label><textarea id="p-${p.id}" data-pregunta="${p.id}" maxlength="4000">${respuestas[p.id]}</textarea></div>`)}</section>
    <section class="entrega" aria-labelledby="t-da"><h2 id="t-da">Dáselo a tu agente</h2><p>De cualquiera de estas dos formas. Tu agente te repite lo que entendió antes de empezar.</p>
      <div class="acciones"><button type="button" class="btn btn-1" data-do="copiar">Copiar para mi agente</button><span>y pégalo en la conversación</span></div>
      <div class="acciones"><button type="button" class="btn" data-do="guardar">Guardar con mis marcas</button><span>y entrégale el archivo. También sirve para seguir en otra computadora.</span></div></section></main>`;
}

// --- Dibujar todo ---------------------------------------------------------------------------------------------------

function lugarPedido(id) {
  if (!lugares.has(id)) return dice('Ese lugar ya no está en el mapa.');
  const aqui = porId.get(e.pantalla).lugares.some((l) => l.id === id);
  e.pantalla = porId.has(id) ? id : aqui ? e.pantalla : lugares.get(id).pantalla;
  e.lugar = id;
  return true;
}

function pide() {
  const ruta = decodeURIComponent(location.hash.replace(/^#\/?/, ''));
  if (ruta === 'marcas') return 'marcas';
  return ruta.startsWith('lugar/') && lugarPedido(ruta.slice(6)) ? 'ver' : 'mapa';
}

const VISTAS = { mapa: vistaMapa, ver: vistaVer, marcas: vistaMarcas };
function pinta() {
  const antes = `${e.vista} ${e.pantalla}`, foco = document.activeElement?.dataset?.foco;
  e.vista = pide();
  const cambia = antes !== `${e.vista} ${e.pantalla}` || e.vista !== 'ver';
  if (cambia) {
    app.innerHTML = String(html`${cabecera()}${VISTAS[e.vista]()}`);
    if (e.vista === 'ver') monta();
    if (e.vista === 'mapa') lineas();
    if (antes !== ' amanecio') alEntrar(foco);
  }
  if (e.vista === 'ver') refresca();
}

function alEntrar(foco) {
  scrollTo(0, 0);
  if (!foco) $('#t-escena, #t-mis')?.focus?.({ preventScroll: true });
}

/** Cambió lo elegido o una marca, no la pantalla: la copia se queda como está. */
function refresca() {
  const nueva = document.createElement('div');
  nueva.innerHTML = String(html`${cabecera()}<div>${lista()}</div>`);
  const activo = document.activeElement?.closest?.('.cab, .lista');
  if (!activo) {
    app.querySelectorAll(':scope > .cab, :scope > .aviso').forEach((x) => x.remove());
    app.prepend(...nueva.querySelectorAll('.cab, .aviso'));
    $('.ver > .lista').innerHTML = $('.lista', nueva).innerHTML;
  }
  toques();
  panel();
  encuadra();
}

function rehace() {
  if (e.vista === 'ver') refresca(); else { e.vista = ''; pinta(); }
}

let reloj = 0;
function dice(texto) {
  $('.dicho').textContent = texto;
  clearTimeout(reloj);
  reloj = setTimeout(() => { $('.dicho').textContent = ''; }, 5000);
}

// --- Lo que se puede hacer ------------------------------------------------------------------------------------------

const nuevo = (accion, bloques = []) => ({ id: null, accion, bloques, posicion: 'dentro', nota: '', vista: e.ancho, recuadro: null });

function va(id) {
  if (location.hash === hrefDe(id)) pinta(); else location.hash = hrefDe(id);
}

/** Quien toca «Copiar» con el formulario lleno espera que eso también vaya. Fuera de su pantalla no se sabe dónde iba. */
function cierraBorrador() {
  if (!sinGuardar()) return '';
  if (e.vista !== 'ver' || !cabeAqui(lugares.get(e.lugar))) return ' Falta la marca que dejaste sin guardar.';
  guardaMarca();
  return ' Incluye la marca que estabas escribiendo.';
}

async function copiar() {
  const y = cierraBorrador(), texto = paraAgente(e.doc, fuente, lugares);
  try {
    await navigator.clipboard.writeText(texto);
    dice(`Copiado. Pégalo en la conversación con tu agente.${y}`);
  } catch {
    const d = $('#a-mano');
    $('textarea', d).value = texto;
    d.showModal();
    $('textarea', d).select();
  }
}

function guardar() {
  const y = cierraBorrador(), url = URL.createObjectURL(new Blob([mete(ORIGINAL, e.doc)], { type: 'text/html' }));
  Object.assign(document.createElement('a'), { href: url, download: ARCHIVO }).click();
  setTimeout(() => URL.revokeObjectURL(url), 60e3);
  dice(`Guardado en tus descargas. Dale ese archivo a tu agente.${y}`);
}

function edita(id) {
  const m = e.doc.marcas.find((x) => x.id === id);
  if (!lugares.has(m.lugar)) return dice('Ese lugar ya no está en el mapa. Borra la marca y ponla donde corresponda.');
  e.borrador = { ...structuredClone(m), posicion: m.posicion || 'dentro' };
  e.ancho = m.vista;
  va(m.lugar);
  return undefined;
}

function toma(id) {
  const b = e.borrador, mismo = b && !b.id && b.bloques.includes(id);
  e.borrador = mismo ? null : nuevo('poner', [id]);
  if (e.vista === 'ver') location.hash = '#/'; else rehace();
}

function repite(id) {
  const m = e.doc.marcas.find((x) => x.id === id);
  e.borrador = { ...nuevo('poner', [...m.bloques]), nota: m.nota };
  if (e.vista === 'mapa') rehace(); else location.hash = '#/';
}

const HACE = {
  copiar, guardar, repite,
  lugar: va,
  toma, edita,
  empieza: (id) => { e.borrador = nuevo(id); e.error = ''; rehace(); $('#nota')?.focus(); },
  suelta: () => { e.borrador = null; e.dibuja = false; e.error = ''; rehace(); },
  borra: (id) => { e.doc.marcas = e.doc.marcas.filter((m) => m.id !== id); guarda(); rehace(); dice('Marca borrada.'); },
  ancho: (id) => { e.ancho = id; e.vista = ''; pinta(); },
  real: () => { e.real = !e.real; $('[data-do="real"]').setAttribute('aria-pressed', e.real); ajusta(); },
  dibuja: () => { e.dibuja = true; refresca(); $('.marco').scrollIntoView({ block: 'nearest' }); },
  noDibuja: () => { e.dibuja = false; refresca(); },
  sinDibujo: () => { e.borrador.recuadro = null; refresca(); },
  callar: () => { e.aviso = ''; rehace(); },
  delArchivo: () => { e.doc = structuredClone(ARCHIVADO); e.aviso = ''; guarda(); rehace(); },
  cierra: () => $('#a-mano').close(),
};

/** Falta decir qué: una marca así no le sirve al agente. «Quitar» se entiende sola. */
const vacia = (b) => b.accion !== 'quitar' && !b.nota.trim() && !(b.bloques.length && ['poner', 'reemplazar'].includes(b.accion));

function guardaMarca() {
  const b = e.borrador, i = e.doc.marcas.findIndex((m) => m.id === b.id);
  if (vacia(b)) { e.error = b.accion === 'poner' || b.accion === 'reemplazar' ? 'Elige un bloque o descríbelo.' : 'Escribe la nota.'; return refresca(); }
  const m = { ...b, id: b.id || siguiente(e.doc.marcas), lugar: e.lugar, bloques: ['poner', 'reemplazar'].includes(b.accion) ? b.bloques : [] };
  const vieja = e.doc.marcas[i];
  e.doc.marcas.splice(i < 0 ? e.doc.marcas.length : i, i < 0 ? 0 : 1, m);
  e.doc = normaliza(e.doc, fuente);
  e.doc.marcas = e.doc.marcas.map((x) => (x.id === m.id ? reabre(x, vieja) : x));
  e.borrador = null;
  e.error = '';
  guarda();
  refresca();
  $('.panel h3')?.focus();
  return dice('Marca guardada.');
}

const CAMBIA = {
  accion: (b, v) => { b.accion = v; },
  posicion: (b, v) => { b.posicion = v; },
  bloques: (b, v, si) => { b.bloques = si ? [...b.bloques, v] : b.bloques.filter((x) => x !== v); },
};

function alCambiar({ target: t }) {
  if (t.dataset.cambia === 'pantalla') { va(t.value); return; }
  if (!CAMBIA[t.name] || !e.borrador) return;
  CAMBIA[t.name](e.borrador, t.value, t.checked);
  refresca();
}

function alEscribir({ target: t }) {
  if (t.name === 'nota' && e.borrador) e.borrador.nota = t.value;
  if (t.dataset.pregunta) { e.doc.respuestas[t.dataset.pregunta] = t.value; guarda(); }
}

// --- Dibujar un recuadro --------------------------------------------------------------------------------------------

let desde = null;
function punto(ev) {
  const r = $('.toques').getBoundingClientRect(), escala = r.width / ANCHOS[e.ancho];
  const acota = (v, tope) => Math.round(Math.min(tope, Math.max(0, v / escala)));
  return { x: acota(ev.clientX - r.left, ANCHOS[e.ancho]), y: acota(ev.clientY - r.top, e.alto) };
}

function estira(ev) {
  if (!desde) return;
  const h = punto(ev);
  e.borrador.vista = e.ancho;
  e.borrador.recuadro = { x: Math.min(desde.x, h.x), y: Math.min(desde.y, h.y), ancho: Math.abs(h.x - desde.x), alto: Math.abs(h.y - desde.y) };
  toques();
}

function suelta(ev) {
  if (!desde) return;
  estira(ev);
  desde = null;
  const { ancho, alto } = e.borrador.recuadro;
  if (ancho < 12 || alto < 12) { e.borrador.recuadro = null; toques(); dice('Muy pequeño. Arrastra de una esquina a la otra.'); return; }
  e.dibuja = false;
  refresca();
  if (estrecho.matches) $('.dibujo.suyo').scrollIntoView({ block: 'start' });
}

function empiezaDibujo(ev) {
  if (!e.dibuja || !ev.target.closest('.toques')) return;
  ev.preventDefault();
  desde = punto(ev);
}

// --- Arranque -------------------------------------------------------------------------------------------------------

function tema() {
  document.documentElement.dataset.theme = oscuro.matches ? 'dark' : 'light';
}

const ARCHIVADO = normaliza(lee(ORIGINAL), fuente);
document.body.insertAdjacentHTML('beforeend', String(html`<p class="dicho" role="status"></p><dialog id="a-mano" aria-labelledby="t-mano"><h2 id="t-mano">Copia este texto</h2><p>El navegador no dejó copiarlo solo. Está seleccionado: cópialo y pégalo en la conversación con tu agente.</p><textarea readonly aria-labelledby="t-mano"></textarea><button type="button" class="btn" data-do="cierra">Cerrar</button></dialog>`));
tema();
carga(ARCHIVADO);
document.addEventListener('click', (ev) => {
  const el = ev.target.closest('[data-do]');
  if (el) HACE[el.dataset.do](el.dataset.id);
});
document.addEventListener('change', alCambiar);
document.addEventListener('input', alEscribir);
document.addEventListener('submit', (ev) => { ev.preventDefault(); guardaMarca(); });
document.addEventListener('pointerdown', empiezaDibujo);
document.addEventListener('pointermove', estira);
document.addEventListener('pointerup', suelta);
document.addEventListener('pointercancel', () => { desde = null; });
addEventListener('hashchange', pinta);
addEventListener('resize', () => { lineas(); ajusta(); });
oscuro.addEventListener('change', () => { tema(); e.vista = ''; pinta(); });
pinta();
