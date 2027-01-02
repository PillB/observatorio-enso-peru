// Consola de carga del tablero: ingreso, qué puede cargar cada cuenta y qué pantalla se ve.
// Nada de lo que se escribe se guarda en el navegador. Si la sesión vence, lo escrito sigue en la página, tapado por el
// ingreso, y se puede enviar al volver a entrar con la misma cuenta.
import { TIPOS } from './tablero-campos.js';
import { vistaConfig } from './tablero-config.js';
import { esInventado } from './tablero-guardar.js';
import { vistaCuentas } from './tablero-cuentas-vista.js';
import { lugarDe, veces } from './tablero-cuentas-dichos.js';
import { vistaIndicadores } from './tablero-indicadores.js';
import { vistaTipo } from './tablero-lista.js';
import { guardia } from './tablero-guardia.js';
import { salida } from './salida.js';
import { api, conoceLugares, cuando, h, muestraCuenta, nombresDeUbigeo, pon } from './tablero-piezas.js';

const $ = (id) => document.getElementById(id);
const PROVISIONAL = { departments: {} };
let actual = null;
const abierto = guardia({ ventana: window, pregunta, direccion: () => { if (actual) history.replaceState(null, '', `#${actual}`); } });
const cx = {
  me: null, sedes: [], departamentos: [], di, falla, trae, sinSesion, ponSedes, dialogo, toca: abierto.toca, deja: abierto.deja,
  /** Cada vista lo llama justo antes de dibujarse. `alVolver`: cómo se vuelve de ella a la lista. */
  muestra(alVolver) {
    if (!cx.me) throw new Error('Se salió mientras cargaba: no se dibuja nada.');
    abierto.muestra(alVolver);
    $('t-vista').inert = false;
    di('');
  },
};

const DE_VERDAD = [h('strong', {}, 'Aquí se escribe lo real.'), ' Los hechos externos salen de fuentes públicas y se ven en el tablero. No ponga nada interno. Lo demás sigue en demostración.'];
const INTERNO = [h('strong', {}, 'Aquí se escribe lo real.'), ' Solo totales: sin nombres ni datos de una persona. Los ve quien tiene acceso al frente interno.'];
const CUENTAS = [h('strong', {}, 'Modo demostración.'), ' Son inventados los datos que se cargan. Las cuentas son de verdad: si escribe un nombre o un correo, son datos personales reales.'];
const INVENTADO = [h('strong', {}, 'Modo demostración.'), ' Solo datos inventados: no escriba nada real.'];
const DE_SU_TIPO = { cuentas: CUENTAS, indicador: INTERNO };
/** Qué se puede escribir en lo que está abierto: depende del tipo, no solo del modo. */
function banda(tipo) {
  const inventado = tipo ? esInventado(cx, tipo) : cx.me.modo === 'demo';
  $('t-demo').hidden = cx.me.modo !== 'demo';
  pon($('t-demo'), DE_SU_TIPO[tipo] ?? (inventado ? INVENTADO : DE_VERDAD));
}

function di(texto) {
  $('t-estado').textContent = texto || '';
}

/** `avisa`: dónde decirlo si no es arriba de la página, por ejemplo junto al botón que se tocó. */
function falla(e, avisa = di) {
  di('');
  if (e.status === 401) sinSesion();
  else avisa(e.status === undefined ? 'Algo falló en la página. Recárguela.' : e.message);
}

/** Trae otra vista. La de ahora se queda, sin poder tocarse, hasta que la nueva llegue: sin red no se pierde nada. */
async function trae(f, alFallar = falla) {
  const vista = $('t-vista'), foco = document.activeElement;
  di('Cargando…');
  vista.inert = true;
  try {
    await f();
  } catch (e) {
    vista.inert = false;
    if (!cx.me) return;
    foco?.focus();
    alFallar(e);
  }
}

function ponSedes(registros) {
  cx.sedes = registros.map((s) => ({ id: s.sede, etiqueta: `${s.sede} · ${s.nombre}`, clientesDia: s.clientesDia, lugar: nombresDeUbigeo(s.ubigeo).join(' ') })).sort((a, b) => a.id.localeCompare(b.id, 'es'));
}

function dialogo(titulo, cuerpo) {
  const d = $('t-dialogo');
  pon(d, h('h2', { id: 't-dialogo-titulo', tabindex: '-1' }, titulo), cuerpo, h('div', { class: 'tc-pie' }, h('button', { type: 'button', class: 'btn', onclick: () => d.close() }, 'Cerrar')));
  d.showModal();
  d.querySelector('h2').focus();
}

/** «Tiene cambios sin guardar. ¿Salir igual?» Cerrar el cuadro es quedarse.
 * Se contesta al tocar el botón: `close` llega después, y con «Atrás» enseguida contestaría la pregunta siguiente. */
function pregunta() {
  const d = $('t-dialogo');
  // Con otra vista en camino ya se contestó: si no llega, `trae` devuelve el formulario y se vuelve a preguntar.
  if (d.open || $('t-vista').inert) return Promise.resolve(false);
  return new Promise((listo) => {
    const alCerrar = () => { if (!d.open) termina(false); };
    const termina = (si) => { d.removeEventListener('close', alCerrar); listo(si); };
    const elige = (texto, clase, si) => h('button', { type: 'button', class: clase, onclick: () => { termina(si); d.close(); } }, texto);
    pon(d, h('h2', { id: 't-dialogo-titulo' }, 'Tiene cambios sin guardar. ¿Salir igual?'), h('p', {}, 'Lo que escribió aquí se borra.'),
      h('div', { class: 'tc-pie' }, elige('Seguir aquí', 'btn btn-primary', false), elige('Salir sin guardar', 'btn', true)));
    d.addEventListener('close', alCerrar);
    d.showModal();
  });
}

// --- Sesión -----------------------------------------------------------------------------------------------------------

function verIngreso(motivo) {
  $('t-app').hidden = true;
  $('t-sesion').hidden = true;
  $('t-ingreso').hidden = false;
  if (motivo) $('t-motivo').textContent = motivo;
  if ($('t-dialogo').open) $('t-dialogo').close();
  $('t-usuario').focus();
}

function sinSesion() {
  if (!cx.me) return;
  di('');
  verIngreso(`La sesión venció o en este navegador entró otra cuenta. Entre otra vez como ${cx.me.usuario}${abierto.cambiado() ? ': lo que escribió sigue ahí. Con otra cuenta se borra' : ''}.`);
}

/** Al salir o cambiar de cuenta no queda nada de la anterior en la página. */
function limpia() {
  actual = null;
  cx.me = null;
  muestraCuenta(null);
  cx.sedes = [];
  abierto.muestra();
  pon($('t-vista'));
  pon($('t-tipos'));
  pon($('t-dialogo'));
  $('t-quien').textContent = '';
  $('t-demo').hidden = true;
  $('t-anterior').textContent = '';
}

/** Desde dónde fue el ingreso de antes: si no fue suyo, la persona es quien lo nota. */
function diceAnterior({ usuario, ingresoAnterior: a }) {
  if (!a || cx.me?.usuario !== usuario) return;
  $('t-anterior').textContent = `Su ingreso anterior: ${cuando(a.en)}, ${[a.pais && lugarDe(a), a.equipo].filter(Boolean).join(', ') || 'sin más datos'}.${a.fallidos ? ` Desde entonces, ${veces(a.fallidos, 'intento fallido', 'intentos fallidos')}.` : ''} Si no fue usted, avise a quien administra.`;
}

async function entra(me) {
  const vuelve = cx.me && cx.me.usuario === me.usuario && actual;
  if (!vuelve) limpia();
  cx.me = me;
  muestraCuenta(me.usuario);
  $('t-ingreso').hidden = true;
  $('t-app').hidden = false;
  $('t-sesion').hidden = false;
  $('t-quien').textContent = me.usuario;
  banda(null);
  if (vuelve) { di(abierto.cambiado() ? 'Sesión abierta. Lo que escribió sigue aquí: vuelva a guardar.' : 'Sesión abierta.'); return; }
  // El ingreso no lo trae, y sin él la consola sirve igual.
  (me.ingresoAnterior === undefined ? api('me') : Promise.resolve(me)).then(diceAnterior).catch(() => {});
  await trae(prepara, (e) => sinCarga(prepara, e));
}

/** Lo primero que se pidió no llegó: no hay nada que conservar, y sin un botón la página quedaría vacía. */
function sinCarga(otraVez, e) {
  pon($('t-vista'), h('h1', { tabindex: '-1' }, 'No se pudo cargar'), h('p', {}, h('button', { type: 'button', class: 'btn btn-primary', onclick: () => trae(otraVez, (x) => sinCarga(otraVez, x)) }, 'Volver a intentar')));
  falla(e);
}

const leeNomenclator = () => fetch(new URL('../data/geo/ubigeo.json', import.meta.url)).then((r) => (r.ok ? r.json() : PROVISIONAL)).catch(() => PROVISIONAL);

async function prepara() {
  const [geo, sedes] = await Promise.all([leeNomenclator(), cx.me.leer.includes('sede') ? api('registros?tipo=sede') : { registros: [] }]);
  conoceLugares(geo);
  cx.departamentos = Object.entries(geo.departments).map(([id, etiqueta]) => ({ id, etiqueta })).sort((a, b) => a.etiqueta.localeCompare(b.etiqueta, 'es'));
  ponSedes(sedes.registros);
  const tipos = [...cx.me.escribir.filter(esDirecto), ...cx.me.escribir.filter((t) => !esDirecto(t)), ...(cx.me.roles.includes('admin') ? ['cuentas', 'config'] : [])];
  if (!tipos.length) {
    cx.muestra();
    pon($('t-vista'), h('h1', { tabindex: '-1' }, 'Su cuenta solo mira el tablero'), h('p', {}, 'No tiene nada que cargar aquí. ', h('a', { href: '../tablero/' }, 'Ir al tablero'), '.'));
    return;
  }
  pon($('t-tipos'), tipos.map((t) => h('button', { type: 'button', 'data-tipo': t, onclick: () => abre(t) }, nombreDe(t))));
  const pedido = location.hash.slice(1);
  await abre(tipos.includes(pedido) ? pedido : preferido(tipos));
}

/** Los totales que se escriben directamente van primero: es lo que se actualiza más seguido. */
const esDirecto = (t) => t === 'indicador';
/** Lo que se carga cada mañana va antes que el catálogo. */
const preferido = (tipos) => tipos.find((t) => !['sede', 'cuentas', 'config'].includes(t)) || tipos[0];

/** Las pestañas de quien administra, que no son datos por cargar. */
const PROPIAS = { cuentas: ['Cuentas', vistaCuentas], config: ['Configuración', vistaConfig] };
const nombreDe = (tipo) => (PROPIAS[tipo] ? PROPIAS[tipo][0] : TIPOS[tipo].titulo);

/** Cambia de pestaña. La anterior sigue a la vista, y marcada, hasta que la nueva se dibuja. */
async function abre(tipo) {
  if (!(await abierto.deja())) return;
  const dibuja = async () => {
    if (PROPIAS[tipo]) await PROPIAS[tipo][1]($('t-vista'), cx);
    else if (esDirecto(tipo)) await vistaIndicadores($('t-vista'), cx);
    else await vistaTipo($('t-vista'), cx, tipo);
    actual = tipo;
    banda(tipo);
    history.replaceState(history.state, '', `#${tipo}`);
    for (const b of $('t-tipos').children) b.toggleAttribute('aria-current', false);
    $('t-tipos').querySelector(`[data-tipo="${tipo}"]`).setAttribute('aria-current', 'true');
  };
  await trae(dibuja, (e) => (actual ? falla(e, (texto) => di(`No se abrió «${nombreDe(tipo)}». ${texto}`)) : sinCarga(dibuja, e)));
}

async function ingresar(ev) {
  ev.preventDefault();
  $('t-ingreso-error').textContent = '';
  let me;
  try {
    me = await api('login', { username: $('t-usuario').value.trim(), password: $('t-clave').value });
  } catch (e) {
    $('t-ingreso-error').textContent = e.message;
    return;
  }
  salir.entro();
  $('t-clave').value = '';
  await entra(me).catch(falla);
}

let quien = null;
const salir = salida({
  sesion: 'tablero',
  // La cuenta va con el pedido aunque ya no se vea: si en este navegador entró otra, esa sesión no se cierra.
  pide: (signal) => { muestraCuenta(quien); return api('logout', {}, signal).finally(() => muestraCuenta(cx.me?.usuario ?? null)); },
  tapa(motivo) {
    quien = cx.me?.usuario ?? quien;
    limpia();
    di('');
    verIngreso(motivo);
    return $('t-motivo');
  },
});

$('t-ingreso-form').addEventListener('submit', ingresar);
$('t-salir').addEventListener('click', async () => { if (await abierto.deja()) salir.sale(); });
// El detalle de un historial no queda en la página al cerrarlo.
// `close` llega tarde: si ya se abrió otra pregunta, vaciar el cuadro la dejaría en blanco y tapando la página.
$('t-dialogo').addEventListener('close', () => { if (!$('t-dialogo').open) pon($('t-dialogo')); });

if (salir.pendiente()) salir.sale();
else {
  api('me').then(entra).catch((e) => {
    verIngreso(e.data?.sinCanal && e.message);
    if (e.status !== 401) $('t-ingreso-error').textContent = e.message;
  });
}
