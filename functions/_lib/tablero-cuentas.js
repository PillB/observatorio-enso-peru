// Las cuentas del tablero: de dónde salen, si hoy pueden entrar y qué ven. Se leen de la base en cada solicitud, así que
// quitar un permiso, suspender o vencer una cuenta vale desde la solicitud siguiente (OWASP ASVS 5.0, 8.3.2).
//
// Hay dos orígenes:
//   secreto  TABLERO_USERS, en Cloudflare. Las que ahí administran son las cuentas de rescate: la consola las muestra y no las
//            cambia. Si alguien toma una cuenta de la consola que administra, no puede dejar afuera a quien tiene Cloudflare.
//   panel    la tabla `cuentas`. Si el mismo usuario está en los dos, vale la de la tabla.
//
// Nadie más que su dueño conoce una contraseña: la crea el servidor al azar cuando la persona abre su invitación (así alcanzan
// las 5 000 iteraciones de sesion.js) y se muestra una vez.

import { rolesConVista, rolesDelSecreto, ROLES, vistaDeRoles } from './tablero-permisos.js';
import { fail, noTable, nowIso, readUsers } from './sesion.js';
import { leeSalud } from '../../public/admin/tablero-accesos.js';
import { ACTUALIZACIONES, crearTablas, horaZ, modo, SOLO_DEL_PANEL } from './tablero-base.js';
import { limpiezaDeIngresos } from './tablero-ingresos.js';

export const DEL_PANEL = 'panel:';
/** Lo que se anota en la fila de la sesión: de dónde es la cuenta, para el disparador `sesiones_solo_del_panel`, y sus roles. */
const DE_DONDE = { panel: DEL_PANEL, rescate: 'rescate:', secreto: '' };
export const rolDeSesion = (u) => DE_DONDE[u.origen] + u.roles.join(',');
/** El nombre y el correo de una cuenta dada de baja quedan dos años, lo que el registro debe poder decir de quién fue cada
 * acción (Reglamento de la Ley 29733, art. 46.3). Después queda solo el usuario. */
const DATOS_DE_BAJA_DIAS = 2 * 366;

const rolesDe = (v) => ({ roles: rolesDelSecreto(Array.isArray(v?.roles) ? v.roles.filter((r) => ROLES.includes(r)) : []) });

/** Las del secreto: {"usuario": {"hash": "…", "roles": ["canales"]}}. Sin roles válidos, no entra. */
export const delSecreto = (env) => Object.fromEntries(Object.entries(readUsers(env.TABLERO_USERS, rolesDe))
  .filter(([, u]) => u.roles.length).map(([n, u]) => [n, { ...u, ...vistaDeRoles(u.roles), origen: 'secreto' }]));

/** Una cuenta de rescate: administra y está en el secreto. */
export const esRescate = (secretas, usuario) => Object.hasOwn(secretas, usuario) && secretas[usuario].roles.includes('admin');

const LIMA_MS = 5 * 3600e3;
const enTexto = (utc) => { const l = new Date(Date.parse(utc) - LIMA_MS).toISOString(); return `${l.slice(8, 10)}/${l.slice(5, 7)}/${l.slice(0, 4)} a las ${l.slice(11, 16)}, hora de Lima`; };
const PIDALO = 'Pídalo a quien administra el tablero.';

/** «activa», «pendiente» (sin contraseña todavía), «futura», «vencida», «suspendida» o «baja». Al vencer deja de entrar en ese segundo. */
export function situacion(f, ahora = nowIso()) {
  if (f.estado !== 'activa') return f.estado;
  if (f.vence && f.vence <= ahora) return 'vencida';
  if (!f.hash) return 'pendiente';
  return f.desde && f.desde > ahora ? 'futura' : 'activa';
}

/** Con datos de verdad, dar la salud del personal pide que lo apruebe una segunda persona, y eso todavía no está hecho: mientras tanto la
 * consola no la da a nadie, y una cuenta suya que la tenga de cuando era demostración queda cerrada (compensación T580). Queda el secreto de Cloudflare, donde ya hacen falta otras manos. */
export const saludCerrada = (env, f) => modo(env) === 'real' && leeSalud(JSON.parse(f.permisos));

const POR_QUE_NO = {
  suspendida: () => `Su cuenta está suspendida. ${PIDALO}`,
  baja: () => `Su cuenta se dio de baja. ${PIDALO}`,
  pendiente: () => `Su cuenta espera que abra la invitación. ${PIDALO}`,
  futura: (f) => `Su acceso empieza el ${enTexto(f.desde)}.`,
  vencida: (f) => `Su acceso venció el ${enTexto(f.vence)}. Si todavía lo necesita, ${PIDALO.toLowerCase()}`,
};

const SIN_SEGUNDA = 'Su cuenta incluye la salud del personal, y con datos reales eso necesita la aprobación de otra persona, que todavía no se puede dar. Pida a quien administra el tablero que le quite ese permiso para poder entrar.';

/** Por qué hoy no puede entrar, o null. */
function cerrada(env, f) {
  const como = situacion(f);
  if (como !== 'activa') return POR_QUE_NO[como](f);
  return saludCerrada(env, f) ? SIN_SEGUNDA : null;
}

function delPanel(env, f) {
  const closed = cerrada(env, f), permisos = JSON.parse(f.permisos);
  return {
    hash: f.hash, ...permisos, roles: rolesConVista(permisos), nombre: f.nombre, origen: 'panel', until: f.vence,
    ...(closed ? { closed } : {}),
  };
}

const USUARIO_POSIBLE = /^[a-z0-9._-]{3,32}$/;

/** La cuenta con la que se entra: manda la de la consola, salvo sobre una de rescate. */
export async function cuentaDe(env, usuario) {
  const secretas = delSecreto(env);
  if (esRescate(secretas, usuario)) return { ...secretas[usuario], origen: 'rescate' };
  const f = USUARIO_POSIBLE.test(usuario) ? await env.TABLERO_DB.prepare('SELECT * FROM cuentas WHERE usuario = ?').bind(usuario).first() : null;
  if (f) return delPanel(env, f);
  return Object.hasOwn(secretas, usuario) ? secretas[usuario] : null;
}

/** Los usuarios que existen, para la limpieza del registro. La mueve también el robot: puede llegar antes que nadie a una base sin la tabla. */
export async function usuariosDe(env) {
  const lee = () => env.TABLERO_DB.prepare('SELECT usuario FROM cuentas').all();
  const { results } = await lee().catch(async (e) => {
    if (!noTable(e)) throw e;
    await crearTablas(env.TABLERO_DB);
    return lee();
  });
  const secretas = Object.keys(delSecreto(env));
  return secretas.length ? [...new Set([...secretas, ...results.map((f) => f.usuario)])] : []; // un secreto mal pegado: no se sabe cuáles faltan
}

/** Lo de las cuentas que también se borra solo: invitaciones vencidas, y nombre y correo de las bajas viejas. */
export const limpiezaDeCuentas = ({ TABLERO_DB: db }) => [
  db.prepare('DELETE FROM invitaciones WHERE vence_en <= ?').bind(nowIso()),
  db.prepare(SOLO_DEL_PANEL),
  limpiezaDeIngresos(db),
  db.prepare(ACTUALIZACIONES),
  db.prepare('DELETE FROM actualizaciones WHERE en < ?').bind(Date.now() - 864e5), // quién pidió datos y cuándo: un día (tablero-actualizacion.js)
  db.prepare('DELETE FROM vistos WHERE token_hash NOT IN (SELECT token_hash FROM sesiones)'),
  db.prepare("UPDATE cuentas SET nombre = NULL, correo = NULL WHERE estado = 'baja' AND (nombre IS NOT NULL OR correo IS NOT NULL) AND cambiada_en < ?")
    .bind(horaZ(Date.now() - DATOS_DE_BAJA_DIAS * 864e5)),
];

/** ¿Hay alguna cuenta con la que se pueda entrar? */
export async function hayCuentas(env) {
  return Object.keys(delSecreto(env)).length > 0 || Boolean(await env.TABLERO_DB.prepare("SELECT 1 AS si FROM cuentas WHERE estado = 'activa' LIMIT 1").first());
}

/**
 * Anota la primera vez que una sesión ve algo, o que se le niega: el reglamento pide registrar la visualización, y una fila por
 * cada consulta de cada minuto gastaría el cupo de escrituras. Si no se puede anotar se dice en los registros de Cloudflare y se
 * sigue: en plena emergencia el tablero no puede apagarse porque se llenó el cupo del registro.
 */
export async function anotaUnaVez({ db, session, consola, ip }, evento, que) {
  try {
    const { meta } = await db.prepare('INSERT OR IGNORE INTO vistos (token_hash, que) VALUES (?, ?)').bind(session.tokenHash, `${evento}:${que}`).run();
    if (meta.changes) await consola.auditStmt(db, session.username, evento, ip, que).run();
  } catch (e) {
    console.error('tablero', 'registro de uso', String(e?.name || 'Error'));
  }
}

export const sinPermisoDeAdmin = () => fail(403, 'Solo quien administra el tablero puede hacer esto.');
