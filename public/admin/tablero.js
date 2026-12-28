// Consola de carga del tablero: ingreso, qué puede cargar cada cuenta y qué pantalla se ve.
// Nada de lo que se escribe se guarda en el navegador. Si la sesión vence, lo escrito sigue en la página, tapado por el
// ingreso, y se puede enviar al volver a entrar con la misma cuenta.
import { TIPOS } from './tablero-campos.js';
import { vistaConfig } from './tablero-config.js';
import { vistaTipo } from './tablero-lista.js';
import { salida } from './salida.js';
import { api, h, muestraCuenta, pon } from './tablero-piezas.js';

const $ = (id) => document.getElementById(id);
const PROVISIONAL = { departments: {} };
const cx = { me: null, sedes: [], departamentos: [], di, falla, sinSesion, ponSedes, dialogo };
let actual = null;

function di(texto) {
  $('t-estado').textContent = texto || '';
}

function falla(e) {
  if (e.status === 401) sinSesion();
  else di(e.status === undefined ? 'Algo falló en la página. Recárguela.' : e.message);
}

function ponSedes(registros) {
  cx.sedes = registros.map((s) => ({ id: s.sede, etiqueta: `${s.sede} · ${s.nombre}` })).sort((a, b) => a.id.localeCompare(b.id, 'es'));
}

function dialogo(titulo, cuerpo) {
  const d = $('t-dialogo');
  pon(d, h('h2', { id: 't-dialogo-titulo', tabindex: '-1' }, titulo), cuerpo, h('div', { class: 'tc-pie' }, h('button', { type: 'button', class: 'btn', onclick: () => d.close() }, 'Cerrar')));
  d.showModal();
  d.querySelector('h2').focus();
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
  di('');
  verIngreso('La sesión venció o en este navegador entró otra cuenta. Entre otra vez con la misma cuenta: lo que escribió sigue ahí.');
}

/** Al salir o cambiar de cuenta no queda nada de la anterior en la página. */
function limpia() {
  actual = null;
  cx.me = null;
  muestraCuenta(null);
  cx.sedes = [];
  pon($('t-vista'));
  pon($('t-tipos'));
  pon($('t-dialogo'));
  $('t-quien').textContent = '';
  $('t-demo').hidden = true;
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
  $('t-demo').hidden = me.modo !== 'demo';
  if (vuelve) { di('Sesión abierta. Lo que escribió sigue aquí: vuelva a guardar.'); return; }
  await prepara();
}

const leeNomenclator = () => fetch(new URL('../data/geo/ubigeo.json', import.meta.url)).then((r) => (r.ok ? r.json() : PROVISIONAL)).catch(() => PROVISIONAL);

async function prepara() {
  const [geo, sedes] = await Promise.all([leeNomenclator(), cx.me.leer.includes('sede') ? api('registros?tipo=sede') : { registros: [] }]);
  cx.departamentos = Object.entries(geo.departments).map(([id, etiqueta]) => ({ id, etiqueta })).sort((a, b) => a.etiqueta.localeCompare(b.etiqueta, 'es'));
  ponSedes(sedes.registros);
  const tipos = [...cx.me.escribir, ...(cx.me.roles.includes('admin') ? ['config'] : [])];
  if (!tipos.length) {
    pon($('t-vista'), h('h1', { tabindex: '-1' }, 'Su cuenta solo mira el tablero'), h('p', {}, 'No tiene nada que cargar aquí. ', h('a', { href: '../tablero/' }, 'Ir al tablero'), '.'));
    return;
  }
  pon($('t-tipos'), tipos.map((t) => h('button', { type: 'button', 'data-tipo': t, onclick: () => abre(t) }, t === 'config' ? 'Configuración' : TIPOS[t].titulo)));
  const pedido = location.hash.slice(1);
  await abre(tipos.includes(pedido) ? pedido : preferido(tipos));
}

/** Lo que se carga cada mañana va antes que el catálogo. */
const preferido = (tipos) => tipos.find((t) => !['sede', 'config'].includes(t)) || tipos[0];

async function abre(tipo) {
  actual = tipo;
  history.replaceState(null, '', `#${tipo}`);
  for (const b of $('t-tipos').children) b.toggleAttribute('aria-current', false);
  $('t-tipos').querySelector(`[data-tipo="${tipo}"]`).setAttribute('aria-current', 'true');
  di('Cargando…');
  try {
    if (tipo === 'config') await vistaConfig($('t-vista'), cx);
    else await vistaTipo($('t-vista'), cx, tipo);
  } catch (e) {
    pon($('t-vista'), h('h1', { tabindex: '-1' }, 'No se pudo cargar'), h('p', {}, h('button', { type: 'button', class: 'btn btn-primary', onclick: () => abre(tipo) }, 'Reintentar')));
    falla(e);
  }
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
$('t-salir').addEventListener('click', salir.sale);
// El detalle de un historial no queda en la página al cerrarlo.
$('t-dialogo').addEventListener('close', () => pon($('t-dialogo')));

if (salir.pendiente()) salir.sale();
else {
  api('me').then(entra).catch((e) => {
    verIngreso();
    if (e.status !== 401) $('t-ingreso-error').textContent = e.message;
  });
}
