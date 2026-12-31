// Manejar las cuentas desde la consola, solo para quien administra: verlas, crearlas, cambiarlas, suspenderlas, darlas de baja,
// invitar, cerrar sus sesiones, y leer o descargar el registro.
//
//   GET  cuentas                      {cuentas, porRevisarDias}
//   POST cuentas {accion, usuario, expectedRev, cuenta?}     crear, cambiar, suspender, reactivar, baja, invitar, revisar, cerrar-sesiones
//   GET  cuentas/ingresos?usuario=                           desde dónde y cuándo entró en el último mes
//   GET  cuentas/registro?usuario=&evento=&antes=            50 filas del registro, de la más nueva a la más vieja
//   GET  cuentas/exportar?que=cuentas|registro               CSV
//
// Reglas que no dependen de la pantalla:
//   - Nadie cambia su propia cuenta, tampoco quien administra. Las de rescate (secreto de Cloudflare) no se cambian aquí.
//   - Todo cambio pide haber escrito la contraseña hace menos de 15 minutos (OWASP ASVS 5.0, 7.5).
//   - Cada cambio dice sobre qué revisión se hizo. Va en una transacción con su fila en `cuentas_historia` y en `auditoria`.
//   - Siempre queda alguien que administra.
//   - Quitar el acceso cierra las sesiones abiertas (7.4.2). Un permiso menos vale desde la solicitud siguiente.

import { fallasDeCuenta, IDS_PERMISOS, normaliza, USUARIO_RE } from '../../public/admin/tablero-accesos.js';
import { delSecreto, esRescate, saludCerrada, sinPermisoDeAdmin, situacion } from './tablero-cuentas.js';
import { resumenDeIngresos, verIngresos } from './tablero-ingresos.js';
import { nuevaInvitacion } from './tablero-invitaciones.js';
import { celda } from './tablero-registros.js';
import { epoch, fail, json, nowIso } from './sesion.js';

export const RECIENTE_MIN = 15;
/** El reglamento de la Ley 29733 (art. 46.1.c) pide revisar los permisos al menos cada seis meses. */
export const REVISAR_DIAS = 180;
const CAMBIOS_POR_HORA = 200;
const POR_PAGINA = 50;
const EXPORTA_MAX = 5000;

const dias = (iso) => (Date.now() - Date.parse(iso)) / 864e5;

// --- Ver --------------------------------------------------------------------------------------------------------------------

const permisosDelSecreto = (u) => ({ roles: u.roles.filter((r) => IDS_PERMISOS.includes(r)), pantallas: u.pantallas, interno: u.interno });

function filaSecreta(usuario, u, secretas) {
  return { usuario, rev: 0, nombre: null, correo: null, ...permisosDelSecreto(u), desde: null, vence: null, situacion: 'activa',
    origen: esRescate(secretas, usuario) ? 'rescate' : 'secreto', porRevisar: false };
}

function filaDelPanel(env, f, secretas) {
  return { usuario: f.usuario, rev: f.rev, nombre: f.nombre, correo: f.correo, ...JSON.parse(f.permisos), desde: f.desde, vence: f.vence,
    situacion: situacion(f), origen: 'panel', creadaEn: f.creada_en, creadaPor: f.creada_por, cambiadaEn: f.cambiada_en, cambiadaPor: f.cambiada_por,
    revisadaEn: f.revisada_en, porRevisar: f.estado !== 'baja' && dias(f.revisada_en || f.creada_en) > REVISAR_DIAS,
    cerradaPorSalud: f.estado === 'activa' && saludCerrada(env, f), tambienEnSecreto: Object.hasOwn(secretas, f.usuario) };
}

const porUsuario = ({ results }, campo) => new Map(results.map((r) => [r.usuario, r[campo]]));

async function todas({ db, env }) {
  const secretas = delSecreto(env);
  const [filas, ingresos, abiertas, invitaciones, delMes] = await Promise.all([
    db.prepare('SELECT * FROM cuentas ORDER BY usuario').all(),
    db.prepare("SELECT username AS usuario, MAX(at) AS en FROM auditoria WHERE event = 'login' GROUP BY username").all(),
    db.prepare('SELECT username AS usuario, COUNT(*) AS n FROM sesiones WHERE expires_at > ? GROUP BY username').bind(nowIso()).all(),
    db.prepare('SELECT usuario, vence_en FROM invitaciones').all(),
    resumenDeIngresos(db),
  ]);
  const delPanel = filas.results.filter((f) => !esRescate(secretas, f.usuario)).map((f) => filaDelPanel(env, f, secretas));
  const ya = new Set(delPanel.map((c) => c.usuario));
  const soloSecretas = Object.entries(secretas).filter(([n]) => !ya.has(n)).map(([n, u]) => filaSecreta(n, u, secretas));
  const ultimo = porUsuario(ingresos, 'en'), sesiones = porUsuario(abiertas, 'n'), invitada = porUsuario(invitaciones, 'vence_en');
  return [...delPanel, ...soloSecretas].sort((a, b) => (a.usuario < b.usuario ? -1 : 1)).map((c) => ({
    ...c, ...delMes(c.usuario), ultimoIngreso: ultimo.get(c.usuario) ?? null, sesiones: sesiones.get(c.usuario) ?? 0, invitacionVence: invitada.get(c.usuario) ?? null }));
}

const verCuentas = async (c) => json({ cuentas: await todas(c), porRevisarDias: REVISAR_DIAS });

// --- Cambiar ----------------------------------------------------------------------------------------------------------------

const leer = (db, usuario) => db.prepare('SELECT * FROM cuentas WHERE usuario = ?').bind(usuario).first();

/** Lo de ahora: la fila de la tabla o, si solo está en el secreto, la que se crearía al pasarla a la consola. */
async function actual({ db, env }, usuario) {
  const f = await leer(db, usuario);
  const secretas = delSecreto(env);
  if (f || !Object.hasOwn(secretas, usuario)) return f;
  const u = secretas[usuario];
  return { usuario, rev: 0, nombre: null, correo: null, hash: u.hash, permisos: JSON.stringify(permisosDelSecreto(u)), desde: null, vence: null, estado: 'activa', creada_en: nowIso() };
}

/** Lo que hace cada acción con la fila: {error} o {fila, cierra, sinClave, invita}. */
const ACCIONES = {
  crear: (f, n) => ({ fila: n, invita: true }),
  cambiar: (f, n) => ({ fila: n }),
  suspender: (f) => (f.estado === 'activa' ? { fila: { estado: 'suspendida' }, cierra: true } : { error: 'Esa cuenta no está activa.' }),
  reactivar: (f) => (f.estado === 'activa' ? { error: 'Esa cuenta ya está activa.' } : { fila: { estado: 'activa' }, invita: !f.hash }),
  baja: (f) => (f.estado === 'baja' ? { error: 'Esa cuenta ya se dio de baja.' } : { fila: { estado: 'baja' }, cierra: true, sinClave: true }),
  invitar: (f) => (f.estado === 'activa' ? { fila: {}, cierra: true, sinClave: true, invita: true } : { error: 'Reactive la cuenta antes de invitar.' }),
  revisar: (f, n, quien) => ({ fila: { revisada_en: nowIso(), revisada_por: quien } }),
};

function filaDe(body) {
  const { nombre, correo, desde, vence, roles, pantallas, interno } = body;
  return { nombre, correo, desde, vence, permisos: JSON.stringify({ roles, pantallas, interno }) };
}

const COLUMNAS = ['usuario', 'rev', 'nombre', 'correo', 'hash', 'permisos', 'desde', 'vence', 'estado', 'creada_en', 'creada_por', 'cambiada_en', 'cambiada_por', 'revisada_en', 'revisada_por'];
// La contraseña no se escribe al cambiar: si la persona la creó mientras alguien editaba su cuenta, guardar la edición la borraría.
const AL_CAMBIAR = COLUMNAS.filter((x) => !['usuario', 'hash', 'creada_en', 'creada_por'].includes(x)).map((x) => `${x} = excluded.${x}`).join(', ');

/** Qué permisos había y cuáles hay, para el registro. Del nombre y el correo solo se dice que cambiaron. */
function detalle(accion, antes, f) {
  const de = (x) => (x ? { ...JSON.parse(x.permisos), desde: x.desde, vence: x.vence, estado: x.estado } : null);
  const persona = ['nombre', 'correo'].filter((x) => antes && (antes[x] ?? null) !== (f[x] ?? null));
  return { accion, antes: de(antes), ahora: de(f), ...(persona.length ? { cambio: persona } : {}) };
}

/** Falla (CHECK) si nadie más administra sin plazo. Con una cuenta de rescate en el secreto no hace falta. */
const guardia = (db) => db.prepare(`INSERT INTO cuentas_guardia (uno, administran) VALUES (1, (SELECT COUNT(*) FROM cuentas, json_each(cuentas.permisos, '$.roles') r
  WHERE r.value = 'admin' AND estado = 'activa' AND hash IS NOT NULL AND vence IS NULL AND (desde IS NULL OR desde <= ?1)))
  ON CONFLICT (uno) DO UPDATE SET administran = excluded.administran`).bind(nowIso());

function sentencias({ db, env, session, ip, consola }, accion, antes, f, { cierra, sinClave, invitacion }) {
  const secretas = delSecreto(env);
  return [
    db.prepare(`INSERT INTO cuentas_historia (usuario, rev, en, por, accion, permisos, desde, vence, estado) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)`)
      .bind(f.usuario, f.rev, f.cambiada_en, session.username, accion, f.permisos, f.desde, f.vence, f.estado),
    db.prepare(`INSERT INTO cuentas (${COLUMNAS.join(', ')}) VALUES (${COLUMNAS.map(() => '?').join(', ')})
      ON CONFLICT (usuario) DO UPDATE SET ${AL_CAMBIAR}`).bind(...COLUMNAS.map((x) => f[x] ?? null)),
    ...(sinClave ? [db.prepare('UPDATE cuentas SET hash = NULL WHERE usuario = ?').bind(f.usuario), db.prepare('DELETE FROM invitaciones WHERE usuario = ?').bind(f.usuario)] : []),
    // Al pasar una cuenta del secreto a la consola, las sesiones que abrió con el secreto también se cierran.
    ...(cierra || !f.yaEnPanel ? [db.prepare('DELETE FROM sesiones WHERE username = ?').bind(f.usuario)] : []),
    ...(invitacion ? [invitacion.stmt] : []),
    ...(Object.keys(secretas).some((n) => esRescate(secretas, n)) ? [] : [guardia(db)]),
    consola.bumpStmt(db, `write:${session.username}`, 3600, epoch()),
    consola.auditStmt(db, session.username, 'cuenta', ip, `cuenta:${f.usuario}`, detalle(accion, antes, f)),
  ];
}

const CAMBIO_OTRO = 'Otra persona cambió esta cuenta mientras usted la miraba. No se guardó nada: revise cómo quedó y vuelva a intentarlo.';

/** Qué quiso decir la base al rechazar el lote entero. */
function deRechazo(e) {
  const texto = String(e?.message);
  if (/administran|CHECK/i.test(texto)) return fail(409, 'Quedaría el tablero sin nadie que lo administre sin plazo. Dé ese permiso a otra cuenta primero. No se guardó nada.');
  if (/cuentas(_correo|\.correo)/i.test(texto)) return json({ error: 'Hay datos por corregir. No se guardó nada.', fallas: [{ campo: 'correo', mensaje: 'Ese correo ya es de otra cuenta.' }] }, 400);
  if (/UNIQUE|constraint/i.test(texto)) return fail(409, CAMBIO_OTRO);
  throw e;
}

/** Lo que se comprueba antes de leer la cuenta. */
function antesDeCambiar({ env, session, body }) {
  const { accion, usuario, expectedRev } = body;
  if (Date.now() - Date.parse(session.createdAt) > RECIENTE_MIN * 60e3) {
    return json({ error: 'Para cambiar cuentas, escriba otra vez su contraseña. No se guardó nada.', confirmar: true }, 403);
  }
  if (accion !== 'cerrar-sesiones' && !Object.hasOwn(ACCIONES, accion)) return fail(400, 'No existe esa acción.');
  if (typeof usuario !== 'string' || !USUARIO_RE.test(usuario)) {
    return json({ error: 'Hay datos por corregir. No se guardó nada.', fallas: [{ campo: 'usuario', mensaje: 'De 3 a 32 letras minúsculas sin tilde, números, puntos o guiones.' }] }, 400);
  }
  if (usuario === session.username) return fail(403, 'Nadie cambia su propia cuenta: pídalo a otra persona que administre.');
  if (esRescate(delSecreto(env), usuario)) return fail(403, 'Es una cuenta de rescate: vive en Cloudflare (TABLERO_USERS) y solo se cambia ahí.');
  return Number.isInteger(expectedRev) ? null : fail(428, 'Falta la revisión sobre la que se hizo el cambio (expectedRev). Recargue la página.');
}

/** Lo que impide esa acción sobre lo que hay, o null. */
function impedimento(accion, antes, expectedRev) {
  if (accion === 'crear') {
    return antes ? json({ error: 'Hay datos por corregir. No se guardó nada.', fallas: [{ campo: 'usuario', mensaje: 'Ese usuario ya existe o existió, y no se repiten. Si lo acaba de crear y se cortó la red, la cuenta quedó hecha: búsquela en la lista y use «Nueva invitación».' }] }, 400) : null;
  }
  if (!antes) return fail(404, 'No existe esa cuenta.');
  return antes.rev === expectedRev ? null : fail(409, CAMBIO_OTRO);
}

async function cerrarSesiones({ db, session, ip, consola }, usuario) {
  const [r] = await db.batch([db.prepare('DELETE FROM sesiones WHERE username = ?').bind(usuario),
    consola.auditStmt(db, session.username, 'cuenta', ip, `cuenta:${usuario}`, { accion: 'cerrar-sesiones' })]);
  return json({ usuario, cerradas: r.meta.changes });
}

/** Los datos del formulario, normalizados: {res} si hay algo por corregir. `crear` y `cambiar` los llevan; el resto, no. */
function datosDe({ accion, cuenta }) {
  if (!['crear', 'cambiar'].includes(accion)) return { nueva: null };
  const n = normaliza(cuenta), fallas = fallasDeCuenta(n, Date.now());
  return fallas.length ? { res: json({ error: 'Hay datos por corregir. No se guardó nada.', fallas }, 400) } : { nueva: filaDe(n) };
}

async function pasadoDeCupo({ db, session }) {
  const f = await db.prepare('SELECT count FROM intentos WHERE key = ? AND window_start > ?').bind(`write:${session.username}`, epoch() - 3600).first();
  return Boolean(f) && f.count >= CAMBIOS_POR_HORA;
}

function filaNueva(c, antes, hace) {
  const ahora = nowIso(), quien = c.session.username;
  const base = antes || { usuario: c.body.usuario, rev: 0, estado: 'activa', creada_en: ahora };
  return { ...base, creada_por: base.creada_por ?? quien, ...hace.fila, rev: base.rev + 1, cambiada_en: ahora, cambiada_por: quien, yaEnPanel: base.rev > 0 };
}

const SIN_SEGUNDA = 'Con datos reales, dar acceso a la salud del personal necesita la aprobación de una segunda persona, y esta consola todavía no la tiene. No se guardó nada. Quite ese permiso, o pida el acceso a quien maneja TABLERO_USERS en Cloudflare.';

const masTarde = (vence, antes) => antes !== null && (vence === null || vence > antes);

/** ¿El cambio le da a alguien la salud del personal? También darla por más tiempo, o a una cuenta que ya la tenía y no podía entrar.
 * Pasar a la consola una del secreto que la lee, tampoco: quedaría cerrada. Quitarla, suspender o corregir un nombre siempre se puede. */
function daSalud({ env, body: { accion } }, antes, f) {
  if (!saludCerrada(env, f) || ['suspender', 'baja', 'revisar'].includes(accion)) return false;
  const yaPodia = accion === 'cambiar' && antes.rev > 0 && situacion(antes) === 'activa' && saludCerrada(env, antes);
  return !yaPodia || masTarde(f.vence, antes.vence);
}

async function aplicar(c, antes, nueva) {
  const { accion } = c.body;
  const hace = ACCIONES[accion](antes, nueva, c.session.username);
  if (hace.error) return fail(409, `${hace.error} No se guardó nada.`);
  const f = filaNueva(c, antes, hace);
  if (daSalud(c, antes, f)) return fail(403, SIN_SEGUNDA);
  const invitacion = hace.invita ? await nuevaInvitacion(c.db, c.url, f) : null;
  try {
    await c.db.batch(sentencias(c, accion, antes, f, { ...hace, invitacion }));
  } catch (e) {
    return deRechazo(e);
  }
  const cuenta = (await todas(c)).find((x) => x.usuario === f.usuario);
  return json({ cuenta, ...(invitacion ? { invitacion: { enlace: invitacion.enlace, venceEn: invitacion.venceEn } } : {}) }, accion === 'crear' ? 201 : 200);
}

async function cambiarCuenta(c) {
  const no = antesDeCambiar(c);
  if (no) return no;
  const { res, nueva } = datosDe(c.body);
  if (res) return res;
  if (await pasadoDeCupo(c)) return fail(429, 'Demasiados cambios en una hora. Espere un momento.');
  const antes = await actual(c, c.body.usuario);
  const mal = impedimento(c.body.accion, antes, c.body.expectedRev);
  if (mal) return mal;
  return c.body.accion === 'cerrar-sesiones' ? cerrarSesiones(c, c.body.usuario) : aplicar(c, antes, nueva);
}

// --- El registro ------------------------------------------------------------------------------------------------------------

function detalleLeido(texto) {
  try { return JSON.parse(texto); } catch { return texto; } // uno muy largo se guardó cortado: se muestra como quedó
}

const evento = (f) => ({ id: f.id, en: f.at, usuario: f.username, evento: f.event, sobre: f.item_id, detalle: detalleLeido(f.detail), ip: f.ip });

function filtro(url) {
  const usuario = url.searchParams.get('usuario'), que = url.searchParams.get('evento'), antes = Number(url.searchParams.get('antes'));
  const partes = [usuario && ['(username = ? OR item_id = ?)', usuario, `cuenta:${usuario}`], que && ['event = ?', que], antes > 0 && ['id < ?', antes]].filter(Boolean);
  return { donde: partes.length ? `WHERE ${partes.map(([sql]) => sql).join(' AND ')}` : '', con: partes.flatMap(([, ...v]) => v) };
}

async function verRegistro({ db, url }) {
  const { donde, con } = filtro(url);
  const { results } = await db.prepare(`SELECT * FROM auditoria ${donde} ORDER BY id DESC LIMIT ${POR_PAGINA + 1}`).bind(...con).all();
  return json({ eventos: results.slice(0, POR_PAGINA).map(evento), hayMas: results.length > POR_PAGINA });
}

// --- Descargar --------------------------------------------------------------------------------------------------------------

const EXPORTA = {
  cuentas: {
    columnas: ['usuario', 'nombre', 'correo', 'situacion', 'origen', 'pantallas', 'interno', 'roles', 'desde', 'vence', 'ultimoIngreso', 'ingresosMes', 'fallidosMes', 'revisadaEn', 'creadaEn', 'creadaPor'],
    filas: async (c) => ({ lista: await todas(c) }),
  },
  registro: {
    columnas: ['id', 'en', 'usuario', 'evento', 'sobre', 'detalle', 'ip'],
    filas: async ({ db, url }) => {
      const { donde, con } = filtro(url);
      const { results } = await db.prepare(`SELECT * FROM auditoria ${donde} ORDER BY id DESC LIMIT ${EXPORTA_MAX + 1}`).bind(...con).all();
      const lista = results.slice(0, EXPORTA_MAX).map((f) => ({ ...evento(f), detalle: f.detail }));
      return { lista, sigue: results.length > EXPORTA_MAX ? lista.at(-1).id : null };
    },
  },
};

// Última línea de un archivo al que le faltan filas, para quien lo pide por su dirección. La consola pide `partes=1` y las junta todas.
const FALTAN = `Faltan filas: aquí están las ${EXPORTA_MAX} más recientes. El registro completo se descarga desde la consola, en Cuentas, «Registro de uso».`;

async function descargar(c) {
  const que = c.url.searchParams.get('que');
  if (!Object.hasOwn(EXPORTA, que)) return fail(400, 'Indique qué descargar: cuentas o registro.');
  const { columnas, filas } = EXPORTA[que];
  const { lista, sigue } = await filas(c);
  await c.consola.auditStmt(c.db, c.session.username, 'exportar', c.ip, null, { que, filas: lista.length }).run();
  const avisa = sigue && !c.url.searchParams.has('partes');
  const csv = `\ufeff${[columnas.join(','), ...lista.map((f) => columnas.map((x) => celda(f[x])).join(',')), ...(avisa ? [celda(FALTAN)] : [])].join('\r\n')}\r\n`;
  return new Response(csv, { headers: { ...Object.fromEntries(json({}).headers), 'Content-Type': 'text/csv; charset=utf-8',
    'Content-Disposition': `attachment; filename="tablero-${que}.csv"`, 'X-Tablero-Filas': String(lista.length), ...(sigue ? { 'X-Tablero-Sigue': String(sigue) } : {}) } });
}

const soloAdmin = (f) => (c) => (c.session.roles.includes('admin') ? f(c) : sinPermisoDeAdmin());

/** Método → función de cada ruta, para el enrutador de tablero.js. */
export const RUTAS_CUENTAS = {
  cuentas: { GET: soloAdmin(verCuentas), POST: soloAdmin(cambiarCuenta) },
  'cuentas/ingresos': { GET: soloAdmin(verIngresos) },
  'cuentas/registro': { GET: soloAdmin(verRegistro) },
  'cuentas/exportar': { GET: soloAdmin(descargar) },
};
