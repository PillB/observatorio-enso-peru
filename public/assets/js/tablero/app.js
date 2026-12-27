// El tablero: ingreso, consulta cada minuto, dos pantallas y el modo sala. Sin sesión no se dibuja ni un dato.
import { $, html } from '../lib/dom.js';
import { fmtNumber } from '../lib/format.js';
import { DEP_NAMES } from '../lib/departamentos.js';
import { deAyer } from './ayer.js';
import { avances } from './avances.js';
import { cinta } from './cinta.js';
import { CADA, consultor } from './consulta.js';
import { contrastar } from './contraste.js';
import { registros, tablaMedidas, tablaPeligros } from './detalle.js';
import { adentro, afuera, alertasRojas, conAyer, fuentesAlDia, titular, vencidos } from './modelo1.js';
import { comprobado, corridaDe, diasTabla, lluvia, medidas, proximo, senales, zonas } from './modelo2.js';
import { agencias, peligros } from './modelo3.js';
import { CABEN, detalleDimension, detalleGrupo, opcionesTemas, pantalla1 } from './pantalla1.js';
import { AGRAVANTES, detalleTabla, detalleVerificacion, detalleZona, filaMedida, pantalla2, tablaZonas } from './pantalla2.js';
import { pantalla3, subpestana } from './pantalla3.js';
import { abrirDetalle, cierraDetalle } from './piezas.js';
import { leerPreferencias, guardarPreferencias, recuerdaPrioridades } from './preferencias.js';
import { anfitrion } from './publico.js';
import { agravantes } from './reciente.js';
import { sala } from './sala.js';
import { SUBPESTANAS } from './subpestanas.js';
import { TARJETAS } from './tarjetas.js';
import { cuando, diaLima, fechaCorta, hace, horasDesde, reloj } from './tiempo.js';

const API = '/api/tablero/';
const RUTAS = { '#/viene': 2 };
let vista = null; // lo último dibujado: de aquí sale el detalle
let origenDetalle = null;
let estaciones = {};
let expira = null;
const almacen = () => window.localStorage;
let preferencias = leerPreferencias(almacen);
let prioridades = new Set(); // no se guarda ni se comparte entre sesiones

const pantallaActual = () => (subpestana(location.hash) ? 3 : RUTAS[location.hash] || 1);
const pideJson = (ruta, cuerpo) => fetch(API + ruta, { method: 'POST', headers: { 'Content-Type': 'application/json' }, credentials: 'same-origin', body: JSON.stringify(cuerpo) });

const c = consultor({
  pide: (etag) => fetch(`${API}estado`, { headers: etag ? { 'If-None-Match': etag } : {}, credentials: 'same-origin', cache: 'no-store' }),
  visible: () => !document.hidden,
  expira: () => expira,
  avisa: dibuja,
});
const ayer = deAyer({
  pide: () => fetch(`${API}ayer`, { credentials: 'same-origin' }),
  avisa: () => dibuja(c.estado()),
});
const propios = avances({
  lista: TARJETAS,
  pide: (documento) => fetch(new URL(documento, new URL('../../../tablero/', import.meta.url)), { cache: 'no-cache' }),
  avisa: () => dibuja(c.estado()),
});
const banda = cinta({ raiz: $('#cinta') });
const publico = anfitrion({ raiz: $('#publica'), lista: SUBPESTANAS });
const ahora = () => Date.now() + c.estado().desfase;

// --- Armar y dibujar ----------------------------------------------------------------------------------------------

const esDemo = (docs) => Object.fromEntries(Object.entries(docs).map(([k, d]) => [k, Boolean(d && d.demo)]));

function calcula(e) {
  const t = ahora(), { docs } = e;
  const contraste = contrastar(docs, t, { estaciones });
  const tablaSedes = agencias(docs, t, estaciones);
  const filas = afuera(docs, t), bloques = conAyer(adentro(docs.interno, t, tablaSedes), ayer.doc());
  for (const x of contraste.lineas) x.zona = nombreZona(docs, x.lugar);
  return {
    t, docs, contraste, filas, bloques, agencias: tablaSedes, demo: esDemo(docs), proximo: proximo(docs, t), tabla: lluvia(docs, t), dias: diasTabla(t),
    zonas: zonas(docs, t), medidas: medidas(docs.interno, t), senales: senales(docs, t), agravantes: agravantes(filas, AGRAVANTES), avances: propios.lineas(docs.interno, t), corrida: corridaDe(docs.prospectiva, 'ecmwf-ens', t),
    comprobado: comprobado(docs.prospectiva), hayInterno: Boolean(docs.interno),
  };
}

function nombreZona(docs, codigo) {
  const lugares = [...(docs.externo?.indicadores || []), ...(docs.prospectiva?.pronosticos || [])].map((x) => x.ambito);
  return lugares.find((a) => a.codigo === codigo)?.nombre || DEP_NAMES[codigo] || `la zona ${codigo}`;
}

const SIN_SESION = { vencida: 'La sesión venció: se ocultó lo interno.', permiso: 'Su cuenta ya no ve el tablero: se ocultó lo interno.' };
const SIN_PERMISO = 'Su cuenta carga datos, pero no ve el tablero. Para cargar, abra /admin/tablero.html.';

/** Lo que falla ahora mismo y qué sigue valiendo. Nunca reemplaza la pantalla: va encima. */
function avisos(e, v) {
  const lista = [];
  const ult = e.vista ? ` Lo que ve es de las ${cuando(new Date(e.vista).toISOString(), v.t)}.` : '';
  if (e.fallo) lista.push(`${e.fallo}.${ult} Se vuelve a intentar cada minuto.`);
  if (!e.sesion) lista.push(`${SIN_SESION[e.porque] || SIN_SESION.vencida} Lo de afuera sigue a la vista con su hora.`);
  const NOMBRE = { externo: 'los indicadores externos', interno: 'los datos internos', prospectiva: 'la proyección' };
  for (const r of e.raros) lista.push(`Llegó una versión nueva de ${NOMBRE[r]} que esta página no sabe leer: queda la anterior. Recargue la página.`);
  const x = v.docs.externo, p = v.docs.prospectiva;
  if (x && horasDesde(x.generadoEn, v.t) > 3) lista.push(`Los indicadores externos no se actualizan desde ${hace(horasDesde(x.generadoEn, v.t))}.`);
  if (p && horasDesde(p.generadoEn, v.t) > 36) lista.push(`La proyección es de ${hace(horasDesde(p.generadoEn, v.t))}: los días que ya pasaron no se muestran.`);
  return lista;
}

function franja(v) {
  const f = fuentesAlDia(v.docs.externo, v.t), venc = vencidos(v.bloques);
  const corte = v.docs.externo ? cuando(v.docs.externo.corte, v.t) : 'sin dato';
  return html`<ul class="tb-franja">
    <li>Corte <b>${corte}</b></li><li>Fuentes al día <b>${f ? `${f.bien} de ${f.total}` : 'sin dato'}</b></li>
    <li>Datos internos vencidos <b>${venc === null ? 'sin dato' : fmtNumber(venc)}</b></li></ul>`;
}

const FRASE = {
  1: (v) => titular(v.filas, v.contraste),
  2: (v) => (v.proximo ? v.proximo.titular : 'Sin proyección de lluvia vigente'),
  3: (v) => titular(v.filas, v.contraste),
};

const pestana = (n, href, texto) => html`<a href="${href}" ${n === pantallaActual() ? html`aria-current="page"` : ''}>${texto}</a>`;

function cabecera(v, e) {
  const demo = Object.values(v.demo).some(Boolean);
  return html`<header class="tb-cab"><div class="tb-cab-1"><h1>${FRASE[pantallaActual()](v)}</h1>${demo ? html`<span class="tb-ejemplo tb-ejemplo-g">Datos de ejemplo</span>` : ''}</div>
    <div class="tb-cab-2">${franja(v)}<nav class="tb-nav" aria-label="Pantallas">${pestana(1, '#/', 'Cómo amaneció')}${pestana(2, '#/viene', 'Lo que viene')}${pestana(3, '#/detalle', 'Detalle')}${SUBPESTANAS.length ? pestana(0, '#/publico', 'Datos públicos') : ''}</nav>
    <div class="tb-botones"><button type="button" class="tb-btn" data-sala aria-pressed="${String(modo.activo())}">Modo sala</button>${modo.activo() ? html`<button type="button" class="tb-btn" data-pausa>${modo.pausado() ? 'Seguir' : 'Pausar'}</button>` : ''}<button type="button" class="tb-btn" data-imprimir>Imprimir</button><button type="button" class="tb-btn" data-salir>${e.sesion ? 'Salir' : 'Ingresar'}</button></div></div>
    <div class="tb-avisos" role="status">${[...avisos(e, v), ...modo.avisos(ahora()), ...[preferencias.aviso].filter(Boolean)].map((a) => html`<p>${a}</p>`)}</div></header>`;
}

/** La subpestaña de detalle que pide la dirección. Se arma solo si se mira. */
function hojaDetalle(e) {
  const id = subpestana(location.hash);
  return id ? hoja(3, pantalla3(id, tema(id)), e) : '';
}

/** Qué elemento tenía el foco, para devolvérselo tras redibujar. */
function marcaDe(el) {
  const d = el && el.closest?.('#pantallas') ? Object.entries(el.dataset || {})[0] : null;
  return d ? `[data-${d[0]}="${CSS.escape(d[1])}"]` : null;
}

/** Nada que mostrar todavía: solo el ingreso, con lo que falló si algo falló. */
function dibujaIngreso(e) {
  $('#pantallas').replaceChildren();
  vista = null;
  if (e.fallo) $('#ingreso-error').textContent = `${e.fallo}. Se vuelve a intentar cada minuto.`;
}

const NOMBRE_HOJA = { 1: 'Cómo amaneció', 2: 'Lo que viene', 3: 'Detalle' };

/** Lo que encabeza cada hoja impresa: sin la fecha entera, un papel de ayer pasa por el de hoy. */
function paraPapel(n, v, e) {
  const t = new Date(v.t).toISOString();
  return html`<div class="tb-papel"><b>${FRASE[n](v)}</b><span>${NOMBRE_HOJA[n]} · Impreso el ${fechaCorta(diaLima(v.t))} de ${diaLima(v.t).slice(0, 4)} a las ${reloj(t)}${Object.values(v.demo).some(Boolean) ? ' · DATOS DE EJEMPLO' : ''}</span>
    ${avisos(e, v).map((a) => html`<span>${a}</span>`)}</div>`;
}

const hoja = (n, contenido, e) => html`<div class="tb-hoja" data-pantalla="${n}" ${pantallaActual() === n ? '' : html`hidden`}>${paraPapel(n, vista, e)}${contenido}</div>`;

/** Qué se ve: la subpestaña pública que pide la dirección o, si no pide ninguna, las pantallas o el ingreso. */
function reparte(nadie) {
  const abierta = publico.abre(location.hash);
  $('#publica').hidden = !abierta;
  $('#ingreso').hidden = abierta || !nadie;
  $('#pantallas').hidden = abierta || nadie;
}

function dibuja(e) {
  ayer.sigue(e.sesion);
  propios.sigue(e.sesion);
  const nadie = !e.sesion && !e.docs.externo && !e.docs.prospectiva;
  reparte(nadie);
  if (!e.sesion) { prioridades = new Set(); cierraDetalle($('#detalle')); } // el detalle también es interno
  if (nadie) { dibujaIngreso(e); banda.pone(null); return; }
  vista = calcula(e);
  prioridades = recuerdaPrioridades(vista.filas, prioridades);
  banda.pone($('#pantallas').hidden ? null : alertasRojas(vista.filas), vista.t);
  const marca = marcaDe(document.activeElement);
  $('#pantallas').innerHTML = html`${cabecera(vista, e)}
    ${hoja(1, pantalla1(vista, vista.t, preferencias.valor, prioridades), e)}${hoja(2, pantalla2(vista, vista.t), e)}
    ${hojaDetalle(e)}`.toString();
  if (marca) $(`#pantallas ${marca}`)?.focus();
}

// --- Detalle, sesión y botones ------------------------------------------------------------------------------------

function abre(titulo, cuerpo, selector = marcaDe(document.activeElement)) {
  origenDetalle = { selector, ruta: location.hash };
  abrirDetalle($('#detalle'), titulo, cuerpo);
}

/** El redibujado de cada minuto puede haber reemplazado el botón que abrió el diálogo. */
function alCerrarDetalle() {
  const origen = origenDetalle;
  origenDetalle = null;
  $('#detalle').replaceChildren();
  if (!origen?.selector || origen.ruta !== location.hash || !c.estado().sesion || $('#pantallas').hidden) return;
  $(`#pantallas ${origen.selector}`)?.focus();
}

const BLOQUE = {
  continuidad: ['R1', 'R2', 'R3', 'R4', 'R7'], infraestructura: ['R6'], salud_personal: ['R5'], equipo_seguridad: [], entorno: ['R1', 'R3'], inspeccion: ['R6'],
};

/** Lo que se lista entero y no resume ningún bloque de la primera pantalla. */
const LISTAS = {
  peligros: () => ({ titulo: 'Peligros, en orden de prioridad', cuerpo: tablaPeligros(peligros(vista)) }),
  medida: () => ({ titulo: 'Medidas de corto, mediano y largo plazo', cuerpo: tablaMedidas(vista) }),
  inspeccion: () => ({ titulo: 'Inspecciones y pendientes', cuerpo: detalleBloque('inspeccion') }),
};

/** El detalle de un tema, para la ventana y para su subpestaña: {titulo, cuerpo}. */
function tema(id) {
  const f = vista.filas.find((x) => x.id === id);
  if (f) return { titulo: f.titulo, cuerpo: detalleDimension(f, vista.t) };
  if (!vista.hayInterno) return { titulo: 'Sin datos internos', cuerpo: html`<p>Ingrese para verlos.</p>` };
  if (LISTAS[id]) return LISTAS[id]();
  const b = vista.bloques.find((x) => x.id === id);
  return { titulo: b.titulo, cuerpo: detalleBloque(id, b) };
}

function detalleBloque(id, b) {
  const suyas = vista.contraste.lineas.flatMap((x) => x.incluye).filter((x) => BLOQUE[id].includes(x.regla));
  const faltan = vista.docs.interno.faltantes.filter((f) => f.tipo === id);
  return html`${b ? html`<p><b>${b.grande}</b>: ${b.texto}. ${b.extra}</p>` : ''}
    ${registros(id, vista, (codigo) => nombreZona(vista.docs, codigo))}
    ${faltan.length ? html`<h3>Vencidos o sin reporte</h3><ul>${faltan.map((f) => html`<li>${f.ambito}: ${f.ultimoCorte ? `último ${hace(horasDesde(f.ultimoCorte, vista.t))}` : 'nunca reportó'}; el plazo es de ${f.maxHoras} h</li>`)}</ul>` : ''}
    ${suyas.length ? html`<h3>Por verificar</h3>${detalleGrupo(suyas, vista.t)}` : html`<p>Nada por verificar en este bloque.</p>`}`;
}

const abreTema = (id) => { const t = tema(id); abre(t.titulo, t.cuerpo); };

const zonaDe = (codigo) => vista.tabla.find((z) => z.codigo === codigo || z.codigo.slice(0, 2) === codigo);

function detalleDeZona(codigo) {
  const z = zonaDe(codigo);
  if (z) abre(z.nombre, detalleZona(z, vista.dias));
  else abre('Sin proyección de lluvia', html`<p>El modelo de lluvia no trae esta zona hoy.</p>`);
}

async function salir() {
  if (c.estado().sesion) await pideJson('logout', {}).catch(() => {});
  c.olvida();
  expira = null;
  $('#ingreso-motivo').textContent = 'Acceso solo para personas autorizadas.';
  dibuja(c.estado());
  $('#usuario').focus();
}

/** Solo cambian preferencias visuales; no se vuelve a pedir ningún documento. */
function cambiaPreferencias(cambio) {
  const valor = { ...preferencias.valor, ...cambio };
  preferencias = { valor, aviso: guardarPreferencias(almacen, valor) };
  dibuja(c.estado());
}

function aplicaTemas(restablecer = false) {
  const ocultos = restablecer ? [] : [...$('#detalle').querySelectorAll('input[name="tema"]:not(:checked)')].map((el) => el.value);
  cierraDetalle($('#detalle'));
  cambiaPreferencias({ ocultos });
  $('[data-personalizar]')?.focus();
}

/** Cada botón de las pantallas, por su atributo data-. */
const ACCIONES = {
  plegar: () => cambiaPreferencias({ plegado: !preferencias.valor.plegado }),
  personalizar: () => abre('Personalizar temas', opcionesTemas(vista.filas, preferencias.valor, prioridades), '[data-personalizar]'),
  aplicarTemas: () => aplicaTemas(),
  restablecerTemas: () => aplicaTemas(true),
  dimension: abreTema,
  alerta: abreTema,
  bloque: abreTema,
  grupo: (k) => abre('Casos iguales', detalleGrupo(vista.contraste.lineas[Number(k)].incluye, vista.t)),
  todas: () => abre('Todo lo que hay que verificar', detalleGrupo(vista.contraste.lineas.slice(CABEN).flatMap((x) => x.incluye), vista.t)),
  zona: detalleDeZona,
  zonas: () => abre('Todas las zonas', tablaZonas(vista.zonas)),
  tabla: () => abre('Probabilidad de más de 20 mm, todas las zonas', detalleTabla(vista.tabla, vista.dias)),
  medidas: () => abre('Todas las medidas', html`<ul class="tb-medidas">${vista.medidas.map(filaMedida)}</ul>`),
  verificacion: () => abre('Qué significa la probabilidad', detalleVerificacion(vista.docs.prospectiva?.verificacion || [])),
  sala: () => modo.cambia(),
  pausa: () => modo.pausa(),
  detiene: () => banda.pausa(),
  imprimir: () => window.print(),
  salir,
  cerrar: () => cierraDetalle($('#detalle')),
};

function alTocar(ev) {
  const el = ev.target.closest('button');
  const [accion, valor] = el ? Object.entries(el.dataset)[0] || [] : [];
  if (ACCIONES[accion]) ACCIONES[accion](valor);
}

/** Con la cuenta ya reconocida: a los datos, o por qué no los ve. */
async function entra(cuenta) {
  if (cuenta.veTablero === false) { $('#ingreso-error').textContent = SIN_PERMISO; return; }
  expira = Date.parse(cuenta.expiresAt || '') || null;
  await c.consulta();
}

/** Quien entra aquí reemplaza la salida que la consola de carga dejó sin confirmar (public/admin/salida.js). Con esa marca
 * puesta, abrir la consola cerraría esta sesión nueva. */
function olvidaSalida() {
  try { localStorage.removeItem('salida-pendiente-tablero'); } catch { /* almacenamiento bloqueado: no hay marca que quitar */ }
}

async function ingresar(ev) {
  ev.preventDefault();
  const error = $('#ingreso-error');
  error.textContent = '';
  try {
    const r = await pideJson('login', { username: $('#usuario').value.trim(), password: $('#clave').value });
    const cuerpo = await r.json().catch(() => ({}));
    if (!r.ok) { error.textContent = cuerpo.error || `No se pudo ingresar (${r.status}).`; return; }
    olvidaSalida();
    $('#clave').value = '';
    await entra(cuerpo);
  } catch {
    error.textContent = 'Sin conexión con el servidor. Vuelva a intentar.';
  }
}

const modo = sala({ redibuja: () => { if (vista) dibuja(c.estado()); }, expira: () => expira, pantalla: pantallaActual });

function usaTema() {
  try {
    const tema = localStorage.getItem('enso-theme');
    if (tema === 'dark' || tema === 'light') document.documentElement.dataset.theme = tema;
  } catch { /* almacenamiento bloqueado: queda el tema del sistema */ }
}

/** En papel siempre va el tema claro: con el oscuro saldrían letras blancas sobre blanco. */
function alImprimir() {
  const raiz = document.documentElement;
  let antes;
  window.addEventListener('beforeprint', () => { antes = raiz.dataset.theme; raiz.dataset.theme = 'light'; });
  window.addEventListener('afterprint', () => { if (antes) raiz.dataset.theme = antes; else delete raiz.dataset.theme; });
}

function escucha() {
  alImprimir();
  document.addEventListener('click', alTocar);
  $('#detalle').addEventListener('close', alCerrarDetalle);
  $('#ingreso-form').addEventListener('submit', ingresar);
  document.addEventListener('visibilitychange', () => c.vuelve());
  window.addEventListener('hashchange', () => { dibuja(c.estado()); window.scrollTo(0, 0); });
}

/** Si ya hay sesión, va directo a los datos. Si no, el ingreso: antes de eso no se pide ni se dibuja nada. */
async function retoma() {
  try {
    const r = await fetch(`${API}me`, { credentials: 'same-origin', cache: 'no-store' });
    if (r.status === 401) return;
    if (!r.ok) throw new Error(String(r.status));
    await entra(await r.json());
  } catch {
    $('#ingreso-error').textContent = 'El servidor del tablero no responde. Se vuelve a intentar cada minuto.';
    // Un televisor que arranca durante un corte tiene que volver solo. Si alguien ingresó mientras tanto, ya no hace falta.
    setTimeout(() => { if (!c.estado().sesion) retoma(); }, CADA);
  }
}

async function empieza() {
  usaTema();
  escucha();
  $('#ingreso-publico').hidden = !SUBPESTANAS.length;
  $('#publica').hidden = !publico.abre(location.hash); // lo público no espera a la sesión ni a la API
  const lugares = fetch(new URL('estaciones.json', import.meta.url)).then((r) => r.json()).then((x) => { estaciones = x.estaciones; }).catch(() => {});
  await Promise.all([lugares, retoma()]);
  if (!vista) dibuja(c.estado());
  c.empieza();
}

empieza();
