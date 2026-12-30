// Consola de los reportes de problemas (docs/qa-reportes.md): la lista, buscar, descargar y abrir uno. Usa la sesión del tablero.
// Todo lo que escribió la persona se inserta como texto. Qué se ve lo decide el servidor: aquí solo se esconden los botones.
import { ficha, marcas, nombreEstado, qa as pide, resumen } from './reportes-ficha.js';
import { IDS_ESTADOS } from './reportes-estados.js';
import { salida } from './salida.js';
import { api, cuando, guardaArchivo, h, muestraCuenta, pon, urlDe } from './tablero-piezas.js';

const $ = (id) => document.getElementById(id);
let cuenta = null; // { usuario, clasifica, administra }
const TODO = { estado: '', cola: '', q: '' };
const viendo = { ...TODO };

const di = (t) => { $('t-estado').textContent = t || ''; };

const TARDE = { tarde: true };
/** Espera algo del servidor. Si mientras tanto salió quien lo pidió, no llega a nadie, tampoco su error: quien esté ahora es otra persona. */
async function mio(promesa) {
  const yo = cuenta;
  const da = await promesa.then((v) => () => v, (e) => () => { throw e; });
  if (cuenta !== yo) throw TARDE; // cada ingreso crea su `cuenta`: la misma persona que vuelve a entrar también empieza de nuevo
  return da();
}
const qa = (...x) => mio(pide(...x));

function falla(e) {
  if (e === TARDE) return;
  if (e.status === 401) { verIngreso('La sesión venció. Entre otra vez.'); return; }
  di(e.status === undefined ? 'Algo falló en la página. Recárguela.' : e.message);
}
const intenta = (f) => async (...x) => { try { await f(...x); } catch (e) { falla(e); } };

// --- La lista --------------------------------------------------------------------------------------------------------------

const consulta = (mas = {}) => new URLSearchParams(Object.entries({ ...viendo, ...mas }).filter(([, v]) => v)).toString();

const fila = (r) => h('li', { class: `gc-item${r.gravedad === 'dano' && r.estado === 'nuevo' ? ' r-dano' : ''}` },
  h('h2', {}, h('button', { type: 'button', class: 'r-abre', 'data-n': r.n, onclick: () => abre(r.n) }, r.titulo)), h('p', { class: 'gc-meta' }, resumen(r)), h('p', {}, marcas(r).filter(Boolean).flatMap((x) => [x, ' '])));

const NADA = { '': 'Todavía no hay reportes.', con: 'Ningún reporte coincide.', cola: 'No hay nada que le toque probar.' };

/** Una parte más de la lista. El botón se reemplaza por lo que sigue, y el foco pasa al primero nuevo. */
function parte({ reportes, sigue }, ul, mas) {
  const nuevas = reportes.map(fila);
  ul.append(...nuevas);
  pon(mas, sigue !== null && h('button', { type: 'button', class: 'btn', onclick: intenta(async () => { parte(await qa(`reportes?${consulta({ desde: sigue })}`), ul, mas); }) }, 'Mostrar más'));
  if (nuevas[0] && nuevas[0] !== ul.firstChild) nuevas[0].querySelector('button').focus();
}

function estados({ estados: n, cola }) {
  const total = Object.values(n).reduce((a, b) => a + b, 0);
  const boton = (id, texto, cuantos, enCola = '') => h('button', { type: 'button', 'aria-current': id === viendo.estado && enCola === viendo.cola ? 'true' : null, onclick: () => { viendo.estado = id; viendo.cola = enCola; lista(); } }, texto, ' ', h('span', { class: 'gc-count' }, `(${cuantos})`));
  pon($('r-estados'), boton('', 'Todos', total), boton('', 'Me toca probar', cola, '1'), IDS_ESTADOS.map((id) => boton(id, nombreEstado(id), n[id])));
}

const AVISOS = [
  ({ delPublico: p }) => p?.n && `Del público ${p.n === 1 ? 'espera 1 reporte' : `esperan ${p.n} reportes`}. El más antiguo llegó ${cuando(p.desde)}.`,
  ({ porVencer: n }) => n && `${n === 1 ? 'Un reporte sin cerrar se borrará' : `${n} reportes sin cerrar se borrarán`} en menos de 30 días.`,
];
function espera(n) {
  const l = AVISOS.map((f) => f(n)).filter(Boolean);
  $('r-espera').hidden = !l.length;
  $('r-espera').textContent = l.join(' ');
}

function cuentas(n) { estados(n); espera(n); }

let pedido = 0; // si se toca otra pestaña antes de que llegue una, vale la última
const lista = intenta(async () => {
  const este = ++pedido;
  di('Cargando…');
  const [l, n] = await Promise.all([qa(`reportes?${consulta()}`), qa('conteos')]);
  if (este !== pedido) return;
  cuentas(n);
  const ul = h('ul', { class: 'gc-list' }), mas = h('p');
  pon($('r-vista'), l.reportes.length ? ul : h('p', {}, NADA[viendo.cola ? 'cola' : viendo.estado || viendo.q ? 'con' : '']), mas);
  parte(l, ul, mas);
  di('');
});

// --- Uno abierto ----------------------------------------------------------------------------------------------------------

async function vuelve(n) {
  await lista();
  ($('r-vista').querySelector(`[data-n="${n}"]`) || $('r-titulo')).focus();
}

function pinta(r, dice = '') {
  const caja = ficha(r, { clasifica: cuenta.clasifica, administra: cuenta.administra, vuelve: () => vuelve(r.n), envia: (ruta, datos, control) => envia(r, ruta, datos, control) });
  pon($('r-vista'), caja);
  caja.querySelector('h2').focus();
  di(dice);
}

const abre = intenta(async (n) => { const este = ++pedido; const r = await qa(`reportes/${n}`); if (este === pedido) pinta(r); });

const NO_VALE = 'Se guardó, pero no cuenta para cerrar: lo que vio es anterior al arreglo. Recargue la pantalla y pruebe otra vez.';

/** Guarda y vuelve a pedirlo entero. Si otra persona lo cambió, se muestra cómo quedó: lo escrito no se guardó. */
const envia = intenta(async (r, ruta, datos, control) => {
  const alerta = $('r-vista').querySelector('.gc-error');
  control.inert = true;
  try {
    const { vale } = await qa(`reportes/${r.n}/${ruta}`, { rev: r.rev, ...datos });
    pinta(await qa(`reportes/${r.n}`), vale === false ? NO_VALE : 'Guardado.');
    qa('conteos').then(cuentas, () => {}); // lo guardado ya está: si esto falla, los números se corrigen al volver a la lista
  } catch (e) {
    control.inert = false;
    if (e.status === 409 && e.data.reporte) { pinta(await qa(`reportes/${r.n}`), e.message); return; }
    if (e.status !== 400) throw e;
    alerta.textContent = e.message;
  }
});

const TIPO = { csv: 'text/csv;charset=utf-8', json: 'application/json' };
async function baja(forma) {
  const r = await fetch(urlDe(`../qa/descargar?${consulta({ forma })}`), { credentials: 'same-origin', cache: 'no-store', headers: { 'X-Tablero-Usuario': cuenta.usuario } });
  if (!r.ok) throw Object.assign(new Error((await r.json().catch(() => ({}))).error || 'No se pudo descargar.'), { status: r.status });
  return r.text();
}
const descarga = intenta(async (forma) => {
  guardaArchivo(`reportes.${forma}`, await mio(baja(forma)), TIPO[forma]);
  di('Se descargó el archivo, sin capturas.');
});

// --- Sesión ---------------------------------------------------------------------------------------------------------------

function verIngreso(motivo) {
  cuenta = null;
  muestraCuenta(null);
  pon($('r-vista'));
  pon($('r-estados'));
  espera({});
  Object.assign(viendo, TODO); // lo que buscó puede llevar un nombre
  $('r-q').value = '';
  $('t-app').hidden = $('t-sesion').hidden = true;
  $('t-ingreso').hidden = false;
  if (motivo) $('t-motivo').textContent = motivo;
  di('');
  $('t-usuario').focus();
  return $('t-motivo');
}

const sesion = salida({ sesion: 'tablero', pide: (signal) => api('logout', {}, signal), tapa: verIngreso });

const SIN = {
  apagado: 'Los reportes todavía no están activos en este sitio.',
  permiso: 'Su cuenta no incluye los reportes de problemas. Pídalo a quien administra el tablero.',
};

/** Con la sesión abierta: ¿esto está encendido, y es para esta cuenta? */
async function entra(usuario) {
  const e = await qa('estado');
  $('t-ingreso').hidden = true;
  $('t-sesion').hidden = false;
  $('t-quien').textContent = usuario;
  if (!e.cuenta) { di(e.activo ? SIN.permiso : SIN.apagado); return; }
  cuenta = e.cuenta;
  muestraCuenta(cuenta.usuario);
  $('t-app').hidden = false;
  $('r-bajar').hidden = !cuenta.clasifica;
  await lista();
}

async function ingresa(ev) {
  ev.preventDefault();
  const boton = ev.target.querySelector('[type="submit"]');
  boton.disabled = true;
  $('t-ingreso-error').textContent = '';
  try {
    const me = await api('login', { username: $('t-usuario').value, password: $('t-clave').value });
    sesion.entro();
    $('t-clave').value = '';
    await entra(me.usuario);
    if (cuenta) $('r-titulo').focus();
  } catch (e) {
    $('t-ingreso-error').textContent = e.message;
  } finally { boton.disabled = false; }
}

async function empieza() {
  if (sesion.pendiente()) { sesion.sale(); return; }
  try {
    await entra((await api('me')).usuario);
  } catch (e) {
    if (e.status === 401) verIngreso();
    else di(e.status === 404 ? 'La consola solo funciona en el sitio publicado en Cloudflare (no se encontró su API).' : e.message);
  }
}

$('t-ingreso-form').addEventListener('submit', ingresa);
$('t-salir').addEventListener('click', () => sesion.sale());
$('r-buscar').addEventListener('submit', (ev) => { ev.preventDefault(); viendo.q = $('r-q').value.trim(); lista(); });
$('r-bajar').addEventListener('click', (ev) => { const { forma } = ev.target.dataset; if (forma) descarga(forma); });
empieza();
