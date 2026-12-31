// Base D1 de los reportes de problemas (vínculo QA_DB), aparte de las demás: si se llena o falla, el sitio y el tablero no se enteran.
//
//   reportes          lo de ahora. `cuerpo` es lo que escribió la persona y su contexto; `cuenta` es null si no entró con ninguna.
//   reporte_imagenes  las capturas, en crudo. Solo de quien tiene cuenta.
//   reporte_hechos    qué se hizo, quién y cuándo. No se cambia; se borra con su reporte.
//   avisos            los correos pedidos y si salieron (qa-avisos.js).
//   topes             cuántos envíos van hoy. La conexión es un hash con sal del día, que se borra al día siguiente: aquí no hay ninguna IP.
//
// Los plazos y los topes están en docs/qa-reportes.md. Los decidió la persona a cargo el 30 de diciembre de 2026.

import { nowIso, sha256 } from './sesion.js';
import { connection } from './boletin-subs.js';

const ESQUEMA = [
  `CREATE TABLE IF NOT EXISTS reportes (n INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT NOT NULL, cuenta TEXT, pantalla TEXT, rev INTEGER NOT NULL,
     recibido TEXT NOT NULL, abierto_en TEXT NOT NULL, estado TEXT NOT NULL CHECK (estado IN ('nuevo', 'aceptado', 'en_curso', 'por_probar', 'cerrado')),
     motivo TEXT, duplicado_de INTEGER, cerrado_en TEXT, arreglo TEXT, aceptado INTEGER NOT NULL DEFAULT 0, dudoso INTEGER NOT NULL DEFAULT 0,
     categoria TEXT NOT NULL, gravedad TEXT NOT NULL, cuerpo TEXT, huella TEXT NOT NULL)`,
  "CREATE UNIQUE INDEX IF NOT EXISTS reportes_id ON reportes (COALESCE(cuenta, ''), id)",
  'CREATE INDEX IF NOT EXISTS reportes_estado ON reportes (estado, n)',
  'CREATE INDEX IF NOT EXISTS reportes_huella ON reportes (huella)',
  `CREATE TABLE IF NOT EXISTS reporte_imagenes (reporte INTEGER NOT NULL, i INTEGER NOT NULL, tipo TEXT NOT NULL, peso INTEGER NOT NULL, bytes BLOB NOT NULL,
     PRIMARY KEY (reporte, i))`,
  `CREATE TABLE IF NOT EXISTS reporte_hechos (h INTEGER PRIMARY KEY AUTOINCREMENT, reporte INTEGER, rev INTEGER, en TEXT NOT NULL, quien TEXT, que TEXT NOT NULL,
     detalle TEXT, UNIQUE (reporte, rev))`,
  `CREATE TRIGGER IF NOT EXISTS reporte_hechos_sin_cambios BEFORE UPDATE ON reporte_hechos
     BEGIN SELECT RAISE(ABORT, 'reporte_hechos no se cambia'); END`,
  `CREATE TABLE IF NOT EXISTS avisos (clave TEXT PRIMARY KEY, tipo TEXT NOT NULL, pedido TEXT NOT NULL, tomado TEXT, enviado TEXT, intentos INTEGER NOT NULL DEFAULT 0)`,
  'CREATE TABLE IF NOT EXISTS topes (periodo TEXT NOT NULL, k TEXT NOT NULL, n INTEGER NOT NULL, PRIMARY KEY (periodo, k))',
];
export const crearTablas = (db) => db.batch(ESQUEMA.map((s) => db.prepare(s)));

/** Lo que hace falta para recibir. La sal se pide larga: con una corta, el hash de una conexión se podría deshacer probando. */
export const configurado = (env) => Boolean(env.QA_DB) && String(env.QA_SECRETO || '').length >= 32;
/** El público solo reporta si además se enciende aparte: hace falta alguien que lea lo que llega cada día. */
export const abiertoAlPublico = (env) => configurado(env) && env.QA_PUBLICO === 'si';

// --- Quién ve qué -------------------------------------------------------------------------------------------------------

export const esSupervisor = (s) => s.roles.includes('supervisor') || s.roles.includes('admin');
export const puedeEntrar = (s) => esSupervisor(s) || s.roles.includes('probador');

/**
 * La única regla de qué reportes existen para una cuenta. La usan la lista, el detalle, la búsqueda, los conteos, las capturas, las
 * descargas y los duplicados: lo que no pasa por aquí no se nombra. Uno nacido en una pantalla del Tablero pide ver esa pantalla y lo
 * interno, y administrar no basta. Uno del público, a quien prueba, recién cuando alguien lo aceptó.
 */
export function visibles(s, t = 'r') {
  const pantallas = s.interno ? s.pantallas : [];
  const del = `(${t}.pantalla IS NULL OR ${t}.pantalla IN (SELECT value FROM json_each(?)))`;
  const publico = esSupervisor(s) ? '' : ` AND (${t}.cuenta IS NOT NULL OR ${t}.aceptado = 1)`;
  return { sql: `${del}${publico}`, args: [JSON.stringify(pantallas)] };
}

/** Un reporte que la cuenta puede ver, o null: que no exista y que no lo pueda ver se responden igual. */
export async function elReporte(db, s, n) {
  if (!Number.isSafeInteger(n) || n < 1) return null;
  const v = visibles(s);
  return db.prepare(`SELECT r.* FROM reportes r WHERE r.n = ? AND ${v.sql}`).bind(n, ...v.args).first();
}

// --- Topes --------------------------------------------------------------------------------------------------------------

const POR_CONEXION = 5, POR_RED = 30, PUBLICO_AL_DIA = 150, CUENTA_POR_HORA = 20, CUENTA_AL_DIA = 60, PRUEBAS_AL_DIA = 60;

/** Suma uno si todavía hay lugar. Uno rechazado no mueve el contador. */
async function toma(db, periodo, k, max) {
  return Boolean(await db.prepare(`INSERT INTO topes (periodo, k, n) VALUES (?1, ?2, 1)
    ON CONFLICT (periodo, k) DO UPDATE SET n = n + 1 WHERE n < ?3 RETURNING n`).bind(periodo, k, max).first());
}

/** El primero de `pasos` que ya no tiene lugar, o null. */
async function primeroLleno(db, pasos) {
  for (const [periodo, k, max, dice] of pasos) if (!await toma(db, periodo, k, max)) return dice;
  return null;
}

const DIA = (hora) => hora.slice(0, 10);
const HORA = (hora) => hora.slice(0, 13);

/** ¿Hay lugar para un envío más? null, o qué decirle a la persona. La conexión se cuenta igual que en el boletín. */
export async function sinLugar(db, env, { cuenta, ip }) {
  const ahora = nowIso();
  if (cuenta) {
    return primeroLleno(db, [
      [HORA(ahora), `cuenta:${cuenta}`, CUENTA_POR_HORA, 'Ya envió 20 reportes en esta hora. El suyo sigue en este navegador: envíelo más tarde.'],
      [DIA(ahora), `cuenta:${cuenta}`, CUENTA_AL_DIA, 'Ya envió 60 reportes hoy. El suyo sigue en este navegador: envíelo mañana.'],
    ]);
  }
  const { host, net } = connection(ip);
  const clave = (que, v) => sha256(`${DIA(ahora)}:${que}:${v}:${env.QA_SECRETO}`);
  const [c, r] = await Promise.all([clave('conexion', host), clave('red', net)]);
  return primeroLleno(db, [
    [DIA(ahora), `c:${c}`, POR_CONEXION, 'Hoy ya se enviaron varios reportes desde esta conexión. El suyo sigue en este navegador: envíelo mañana.'],
    [DIA(ahora), `r:${r}`, POR_RED, 'Hoy se enviaron muchos reportes desde su misma red, que la comparten otras personas. El suyo sigue en este navegador: envíelo mañana.'],
    [DIA(ahora), 'publico', PUBLICO_AL_DIA, 'Hoy ya se recibieron muchos reportes. El suyo sigue en este navegador: envíelo mañana.'],
  ]);
}

/** ¿Puede anotar otra prueba? Sesenta al día por cuenta: cada una es una fila que queda. */
export const lugarParaProbar = (db, cuenta) => primeroLleno(db, [[DIA(nowIso()), `prueba:${cuenta}`, PRUEBAS_AL_DIA, 'Ya anotó 60 pruebas hoy. Siga mañana.']]);

// --- Hechos -------------------------------------------------------------------------------------------------------------

/** Algo que se hizo sin cambiar el reporte: una nota, una descarga. `reporte` null: es de todos. */
export const hecho = (db, { reporte = null, quien, que, detalle = null }) => db.prepare('INSERT INTO reporte_hechos (reporte, rev, en, quien, que, detalle) VALUES (?, NULL, ?, ?, ?, ?)')
  .bind(reporte, nowIso(), quien, que, detalle === null ? null : JSON.stringify(detalle));

// --- Borrado por antigüedad ---------------------------------------------------------------------------------------------

const hace = (dias) => new Date(Date.now() - dias * 864e5).toISOString().replace(/\.\d{3}Z$/, 'Z');
/** Días desde el cierre, y desde que se abrió si nadie lo cierra. Volver a guardar no mueve ninguna de las dos fechas. */
const VENCIDO = '((cerrado_en IS NOT NULL AND cerrado_en <= ?) OR (cerrado_en IS NULL AND abierto_en <= ?))';

export function borraVencidos(db) {
  const capturas = [hace(7), hace(30)], texto = [hace(90), hace(180)], ahora = nowIso();
  return db.batch([
    db.prepare(`DELETE FROM reporte_imagenes WHERE reporte IN (SELECT n FROM reportes WHERE ${VENCIDO})`).bind(...capturas),
    db.prepare(`DELETE FROM reporte_hechos WHERE reporte IN (SELECT n FROM reportes WHERE ${VENCIDO})`).bind(...texto),
    db.prepare(`DELETE FROM reportes WHERE ${VENCIDO}`).bind(...texto),
    db.prepare('DELETE FROM reporte_hechos WHERE reporte IS NULL AND en <= ?').bind(hace(180)),
    db.prepare('DELETE FROM avisos WHERE pedido <= ?').bind(hace(30)),
    db.prepare('DELETE FROM topes WHERE periodo < ?').bind(DIA(ahora)),
  ]);
}
