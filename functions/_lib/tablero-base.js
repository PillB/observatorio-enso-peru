// Base D1 del tablero (vínculo TABLERO_DB): tablas, modo y consultas que comparten las rutas.
//
// `registros` solo se agrega: dos disparadores rechazan UPDATE y DELETE, así que ni un error del código cambia lo que
// alguien dijo. La salud del personal va aparte, en `registros_salud`, porque esa sí se borra a los 90 días.
// `vigentes` guarda la última revisión de cada registro para no recorrer el historial en cada lectura.
//
// Lo inventado (demo) y lo real no se mezclan: `demo` es parte de la clave de cada tabla.
//
// D1 admite 100 parámetros por consulta y 2 MB por valor (developers.cloudflare.com/d1/platform/limits, 24 dic 2026).
// Por eso las filas viajan como un solo parámetro JSON que la base abre con json_each: 500 filas son 2 sentencias.

import { alDia } from '../../public/admin/tablero-campos.js';

const REVISIONES = `(n INTEGER PRIMARY KEY AUTOINCREMENT, demo INTEGER NOT NULL, tipo TEXT NOT NULL,
  id TEXT NOT NULL, rev INTEGER NOT NULL, corte TEXT NOT NULL, autor TEXT NOT NULL, confirmaciones INTEGER NOT NULL,
  cuerpo TEXT NOT NULL, guardado_en TEXT NOT NULL, UNIQUE (demo, id, rev))`;

const ESQUEMA = [
  `CREATE TABLE IF NOT EXISTS registros ${REVISIONES}`,
  `CREATE TABLE IF NOT EXISTS registros_salud ${REVISIONES}`,
  `CREATE TRIGGER IF NOT EXISTS registros_sin_cambios BEFORE UPDATE ON registros
     BEGIN SELECT RAISE(ABORT, 'registros solo se agrega'); END`,
  `CREATE TRIGGER IF NOT EXISTS registros_sin_borrado BEFORE DELETE ON registros
     BEGIN SELECT RAISE(ABORT, 'registros solo se agrega'); END`,
  `CREATE TABLE IF NOT EXISTS vigentes (demo INTEGER NOT NULL, tipo TEXT NOT NULL, id TEXT NOT NULL, rev INTEGER NOT NULL,
     corte TEXT NOT NULL, autor TEXT NOT NULL, confirmaciones INTEGER NOT NULL, cuerpo TEXT NOT NULL,
     guardado_en TEXT NOT NULL, PRIMARY KEY (demo, tipo, id)) WITHOUT ROWID`,
  `CREATE TABLE IF NOT EXISTS publicaciones (n INTEGER PRIMARY KEY AUTOINCREMENT, demo INTEGER NOT NULL, tipo TEXT NOT NULL,
     generado_en TEXT NOT NULL, dia_lima TEXT NOT NULL, hora_lima TEXT NOT NULL, sha256 TEXT NOT NULL,
     cuerpo TEXT NOT NULL, recibido_en TEXT NOT NULL, UNIQUE (demo, tipo, generado_en))`,
  `CREATE TABLE IF NOT EXISTS configuracion (demo INTEGER NOT NULL, rev INTEGER NOT NULL, cuerpo TEXT NOT NULL,
     autor TEXT NOT NULL, guardado_en TEXT NOT NULL, PRIMARY KEY (demo, rev))`,
  `CREATE TABLE IF NOT EXISTS sesiones (token_hash TEXT PRIMARY KEY, username TEXT NOT NULL, role TEXT NOT NULL,
     created_at TEXT NOT NULL, expires_at TEXT NOT NULL)`,
  `CREATE TABLE IF NOT EXISTS intentos (key TEXT PRIMARY KEY, count INTEGER NOT NULL, window_start INTEGER NOT NULL)`,
  `CREATE TABLE IF NOT EXISTS auditoria (id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, username TEXT,
     event TEXT NOT NULL, item_id TEXT, detail TEXT, ip TEXT)`,
];

export const crearTablas = (db) => db.batch(ESQUEMA.map((s) => db.prepare(s)));

/** «demo» hasta que exista la aprobación del alojamiento: solo el valor exacto «real» lo cambia. */
export const modo = (env) => (env.TABLERO_MODO === 'real' ? 'real' : 'demo');
export const esDemo = (env) => (modo(env) === 'demo' ? 1 : 0);
/**
 * ¿Los hechos externos que anota el equipo se guardan como verdaderos? Con datos reales, siempre. En demostración, solo si quien
 * administra el sitio lo decidió con TABLERO_HECHOS = «real»: salen de fuentes públicas, pero hasta entonces nadie escribe nada real.
 */
export const hechosDeVerdad = (env) => modo(env) === 'real' || env.TABLERO_HECHOS === 'real';
/** En qué parte de la base vive un tipo: 1, lo inventado; 0, lo de verdad. `ejemplo`: se piden a propósito los inventados. */
export const parteDe = (env, tipo, ejemplo = false) => (tipo === 'registro_externo' && hechosDeVerdad(env) && !ejemplo ? 0 : esDemo(env));

/** Los dos documentos de tormentas, el del satélite y el del radar: los calcula una computadora con su propio token, los lee cualquiera y solo
 * sirve el último. Son de verdad en cualquier modo: con «Datos de ejemplo» encima, nadie haría caso de una real. */
export const ES_DE_TORMENTAS = new Set(['tormentas', 'radar']);
/** ¿Se admite un ejemplo de este documento? De las tormentas y del radar nunca: son públicas y se leen sin cuenta. */
export const admiteEjemplo = (env, tipo) => (ES_DE_TORMENTAS.has(tipo) ? 0 : esDemo(env));

/**
 * El último documento de un tipo que trajo un robot. Lo de las instituciones es de verdad también en demostración, y cada
 * documento dice qué es; un ejemplo solo cuenta donde se admite. Son dos búsquedas de una fila y no un IN: así la base lee
 * dos filas y no toda la historia.
 */
export function ultimoDocumento(db, env, tipo, columnas = 'generado_en, sha256, cuerpo') {
  const uno = (demo) => `SELECT * FROM (SELECT ${columnas} FROM publicaciones WHERE demo = ${demo} AND tipo = ?1 ORDER BY generado_en DESC LIMIT 1)`;
  return db.prepare(`${uno(0)}${admiteEjemplo(env, tipo) ? ` UNION ALL ${uno(1)}` : ''} ORDER BY generado_en DESC LIMIT 1`).bind(tipo).first();
}

export const horaZ = (ms) => new Date(ms).toISOString().replace(/\.\d{3}Z$/, 'Z');

/** Una hora UTC con segundos que además existe («2027-02-30T…» no). */
export const horaValida = (s) => typeof s === 'string' && !Number.isNaN(Date.parse(s)) && horaZ(Date.parse(s)) === s;

/** Día y hora de Lima (UTC−5, sin horario de verano) de una hora UTC. */
export function enLima(utc) {
  const t = new Date(Date.parse(utc) - 5 * 3600e3).toISOString();
  return { dia: t.slice(0, 10), hora: t.slice(11, 19) };
}

export const tablaDe = (tipo) => (tipo === 'salud_personal' ? 'registros_salud' : 'registros');

export async function leerVigentes(db, demo, tipo = null) {
  const q = tipo
    ? db.prepare('SELECT tipo, id, rev, corte, autor, confirmaciones, cuerpo FROM vigentes WHERE demo = ? AND tipo = ? ORDER BY id').bind(demo, tipo)
    : db.prepare('SELECT tipo, id, rev, corte, autor, confirmaciones, cuerpo FROM vigentes WHERE demo = ? ORDER BY tipo, id').bind(demo);
  return (await q.all()).results;
}

// Se parte de `vigentes` y se busca cada revisión por su índice (demo, id, rev): recorrer todo el historial gastaría el
// cupo diario de lecturas. CROSS JOIN fija ese orden en SQLite.
const AL_CORTE = (tabla, tipos) => `SELECT r.tipo, r.id, r.rev, r.corte, r.autor, r.confirmaciones, r.cuerpo
  FROM vigentes v CROSS JOIN ${tabla} r ON r.demo = v.demo AND r.id = v.id AND r.rev = (SELECT x.rev FROM ${tabla} x
    WHERE x.demo = v.demo AND x.id = v.id AND x.corte <= ?2 ORDER BY x.rev DESC LIMIT 1)
  WHERE v.demo = ?1 AND v.tipo ${tipos} ORDER BY r.tipo, r.id`;

/** Lo que valía a una hora pasada: de cada registro, la última revisión cuya hora del dato no es posterior. */
export async function leerAlCorte(db, demo, corte) {
  const consultas = [['registros', "<> 'salud_personal'"], ['registros_salud', "= 'salud_personal'"]];
  const partes = await Promise.all(consultas.map(([tabla, tipos]) => db.prepare(AL_CORTE(tabla, tipos)).bind(demo, corte).all()));
  return partes.flatMap((p) => p.results);
}

/** La fila de la base como registro del contrato. El cuerpo guarda la nota y los campos propios del tipo. */
export function aRegistro(f) {
  const r = { tipo: f.tipo, id: f.id, rev: f.rev, corte: f.corte, autor: f.autor, ...JSON.parse(f.cuerpo) };
  return alDia(f.tipo, r);
}
