// Consola de los reportes de problemas (docs/qa-reportes.md): la lista, buscar, descargar y abrir uno. Usa la sesión del tablero.
// Todo lo que escribió la persona se inserta como texto. Qué se ve lo decide el servidor: aquí solo se esconden los botones.
import { ficha, marcas, nombreEstado, qa, resumen } from './reportes-ficha.js';
import { IDS_ESTADOS } from './reportes-estados.js';
import { salida } from './salida.js';
import { api, cuando, guardaArchivo, h, muestraCuenta, pon, urlDe } from './tablero-piezas.js';

const $ = (id) => document.getElementById(id);
let cuenta = null; // { usuario, clasifica, administra }
const viendo = { estado: '', cola: '', q: '' };

const di = (t) => { $('t-estado').textContent = t || ''; };

function falla(e) {
  if (e === VIEJO) return;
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
  pon(mas, sigue !== null && h('button', { type: 'button', class: 'btn', onclick: intenta(async () => { parte(await turno()(qa(`reportes?${consulta({ desde: sigue })}`)), ul, mas); }) }, 'Mostrar más'));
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

/**
 * Cada cosa que se pide toma un turno. Al llegar la respuesta se mira si sigue valiendo: si la persona abrió otra cosa, salió o entró otra
 * cuenta, no se muestra nada de lo anterior, tampoco su error.
 */
let pedido = 0;
const VIEJO = new Error('Respuesta que ya no se muestra');
function turno() {
  const este = ++pedido;
  const vale = (x) => { if (este !== pedido) throw VIEJO; return x; };
  return (promesa) => promesa.then(vale, (e) => { throw vale(e); });
}

const lista = intenta(async () => {
  const pasa = turno();
  di('Cargando…');
  const [l, n] = await pasa(Promise.all([qa(`reportes?${consulta()}`), qa('conteos')]));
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

const abre = intenta(async (n) => { pinta(await turno()(qa(`reportes/${n}`))); });

const NO_VALE = 'Se guardó, pero no cuenta para cerrar: lo que vio es anterior al arreglo. Recargue la pantalla y pruebe otra vez.';

/** Guarda y vuelve a pedirlo entero. Si otra persona lo cambió, se muestra cómo quedó: lo escrito no se guardó. */
const envia = intenta(async (r, ruta, datos, control) => {
  const alerta = $('r-vista').querySelector('.gc-error'), pasa = turno();
  control.inert = true;
  let dice;
  try {
    const { vale } = await pasa(qa(`reportes/${r.n}/${ruta}`, { rev: r.rev, ...datos }));
    dice = vale === false ? NO_VALE : 'Guardado.';
  } catch (e) {
    control.inert = false;
    if (e.status === 400) { alerta.textContent = e.message; return; }
    if (e.status !== 409 || !e.data.reporte) throw e;
    dice = e.message;
  }
  pinta(await pasa(qa(`reportes/${r.n}`)), dice);
  pasa(qa('conteos')).then(cuentas, () => {}); // lo guardado ya está: si esto falla, los números se corrigen al volver a la lista
});

const TIPO = { csv: 'text/csv;charset=utf-8', json: 'application/json' };
const descarga = intenta(async (forma) => {
  const quien = cuenta;
  const r = await fetch(urlDe(`../qa/descargar?${consulta({ forma })}`), { credentials: 'same-origin', cache: 'no-store', headers: { 'X-Tablero-Usuario': cuenta.usuario } });
  const texto = await r.text();
  if (cuenta !== quien) return; // salió, o entró otra persona
  if (!r.ok) throw Object.assign(new Error('No se pudo descargar.'), { status: r.status });
  guardaArchivo(`reportes.${forma}`, texto, TIPO[forma]);
  di('Se descargó el archivo, sin capturas.');
});

// --- Sesión ---------------------------------------------------------------------------------------------------------------

function verIngreso(motivo) {
  pedido += 1; // lo que todavía viene en camino era de la cuenta que salió
  cuenta = null;
  Object.assign(viendo, { estado: '', cola: '', q: '' });
  $('r-q').value = '';
  muestraCuenta(null);
  pon($('r-vista'));
  pon($('r-estados'));
  espera({});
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
