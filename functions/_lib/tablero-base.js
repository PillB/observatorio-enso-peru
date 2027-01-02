// Base D1 del tablero (vínculo TABLERO_DB): tablas, modo y consultas que comparten las rutas.
//
// `registros` solo se agrega: dos disparadores rechazan UPDATE y DELETE, así que ni un error del código cambia lo que
// alguien dijo. La salud del personal va aparte, en `registros_salud`, porque esa sí se borra a los 90 días.
// `vigentes` guarda la revisión que vale de cada registro, para no recorrer el historial en cada lectura: la última que se escribió,
// salvo que fuera de una hora anterior a la que ya valía (tablero-registros.js).
//
// Lo inventado (demo) y lo real no se mezclan: `demo` es parte de la clave de cada tabla.
//
// D1 admite 100 parámetros por consulta y 2 MB por valor (developers.cloudflare.com/d1/platform/limits, 24 dic 2026).
// Por eso las filas viajan como un solo parámetro JSON que la base abre con json_each: 500 filas son 2 sentencias.

import { alDia } from '../../public/admin/tablero-campos.js';

const REVISIONES = `(n INTEGER PRIMARY KEY AUTOINCREMENT, demo INTEGER NOT NULL, tipo TEXT NOT NULL,
  id TEXT NOT NULL, rev INTEGER NOT NULL, corte TEXT NOT NULL, autor TEXT NOT NULL, confirmaciones INTEGER NOT NULL,
  cuerpo TEXT NOT NULL, guardado_en TEXT NOT NULL, UNIQUE (demo, id, rev))`;

/** Un despliegue anterior del sitio sigue abierto en su propia dirección, con el secreto de su día y esta misma base. Ahí una cuenta que ya se
 * maneja desde la consola no puede abrir sesión: solo el código nuevo escribe de dónde es la cuenta delante de sus roles. Las de rescate
 * también lo llevan: pueden tener una fila en `cuentas` de antes de que se les diera `admin`. Lo repone también la limpieza de cada hora,
 * por si alguien lo quitó para volver atrás. */
export const SOLO_DEL_PANEL = `CREATE TRIGGER IF NOT EXISTS sesiones_solo_del_panel BEFORE INSERT ON sesiones
     WHEN NEW.role NOT LIKE 'panel:%' AND NEW.role NOT LIKE 'rescate:%' AND EXISTS (SELECT 1 FROM cuentas WHERE usuario = NEW.username)
     BEGIN SELECT RAISE(ABORT, 'la cuenta se maneja desde la consola'); END`;

/** Los pedidos de datos del último día (tablero-actualizacion.js). Las horas van en milisegundos. Va aparte porque también la crea la
 * limpieza: en una base de antes, borrar de una tabla que no existe haría fallar la limpieza entera. */
export const ACTUALIZACIONES = `CREATE TABLE IF NOT EXISTS actualizaciones (n INTEGER PRIMARY KEY AUTOINCREMENT, usuario TEXT NOT NULL, en INTEGER NOT NULL,
     estado TEXT NOT NULL, hacia INTEGER, hasta INTEGER NOT NULL, antes INTEGER NOT NULL)`;

/** Solo cifrar lo guardado (tablero-cifrado-admin.js) lo quita, y lo repone en la misma transacción. */
export const REGISTROS_SIN_CAMBIOS = `CREATE TRIGGER IF NOT EXISTS registros_sin_cambios BEFORE UPDATE ON registros
     BEGIN SELECT RAISE(ABORT, 'registros solo se agrega'); END`;

/** Solo empezar de nuevo sin la llave (tablero-cifrado-admin.js) lo quita, y lo repone en la misma transacción. */
export const REGISTROS_SIN_BORRADO = `CREATE TRIGGER IF NOT EXISTS registros_sin_borrado BEFORE DELETE ON registros
     BEGIN SELECT RAISE(ABORT, 'registros solo se agrega'); END`;

const ESQUEMA = [
  `CREATE TABLE IF NOT EXISTS registros ${REVISIONES}`,
  `CREATE TABLE IF NOT EXISTS registros_salud ${REVISIONES}`,
  REGISTROS_SIN_CAMBIOS,
  REGISTROS_SIN_BORRADO,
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
  // Las cuentas que se manejan desde la consola (tablero-cuentas.js). `cuentas` es lo de ahora; `cuentas_historia` solo se
  // agrega, y su clave (usuario, rev) hace que de dos cambios a la vez entre uno.
  `CREATE TABLE IF NOT EXISTS cuentas (usuario TEXT PRIMARY KEY, rev INTEGER NOT NULL, nombre TEXT, correo TEXT, hash TEXT,
     permisos TEXT NOT NULL, desde TEXT, vence TEXT, estado TEXT NOT NULL CHECK (estado IN ('activa', 'suspendida', 'baja')),
     creada_en TEXT NOT NULL, creada_por TEXT NOT NULL, cambiada_en TEXT NOT NULL, cambiada_por TEXT NOT NULL, clave_en TEXT,
     revisada_en TEXT, revisada_por TEXT)`,
  "CREATE UNIQUE INDEX IF NOT EXISTS cuentas_correo ON cuentas (correo) WHERE correo IS NOT NULL AND estado <> 'baja'",
  `CREATE TABLE IF NOT EXISTS cuentas_historia (usuario TEXT NOT NULL, rev INTEGER NOT NULL, en TEXT NOT NULL, por TEXT NOT NULL,
     accion TEXT NOT NULL, permisos TEXT NOT NULL, desde TEXT, vence TEXT, estado TEXT NOT NULL, PRIMARY KEY (usuario, rev))`,
  `CREATE TRIGGER IF NOT EXISTS cuentas_historia_sin_cambios BEFORE UPDATE ON cuentas_historia
     BEGIN SELECT RAISE(ABORT, 'cuentas_historia solo se agrega'); END`,
  `CREATE TRIGGER IF NOT EXISTS cuentas_historia_sin_borrado BEFORE DELETE ON cuentas_historia
     BEGIN SELECT RAISE(ABORT, 'cuentas_historia solo se agrega'); END`,
  'CREATE TABLE IF NOT EXISTS cuentas_guardia (uno INTEGER PRIMARY KEY, administran INTEGER NOT NULL CHECK (administran > 0))',
  'CREATE TABLE IF NOT EXISTS invitaciones (usuario TEXT PRIMARY KEY, token_hash TEXT NOT NULL UNIQUE, vence_en TEXT NOT NULL)',
  'CREATE TABLE IF NOT EXISTS vistos (token_hash TEXT NOT NULL, que TEXT NOT NULL, PRIMARY KEY (token_hash, que)) WITHOUT ROWID',
  ACTUALIZACIONES,
  'CREATE INDEX IF NOT EXISTS auditoria_evento ON auditoria (event, username, at)',
  'CREATE INDEX IF NOT EXISTS auditoria_usuario ON auditoria (username, id)',
  'CREATE INDEX IF NOT EXISTS auditoria_sobre ON auditoria (item_id, id)',
  SOLO_DEL_PANEL,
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
/** Los totales del frente interno que se escriben directamente son de verdad en los dos modos: no admiten ejemplos (tablero-indicadores.js). */
export const SIEMPRE_DE_VERDAD = new Set(['indicador']);
/** En qué parte de la base vive un tipo: 1, lo inventado; 0, lo de verdad. `ejemplo`: se piden a propósito los inventados. */
export const parteDe = (env, tipo, ejemplo = false) => (SIEMPRE_DE_VERDAD.has(tipo) || (tipo === 'registro_externo' && hechosDeVerdad(env) && !ejemplo) ? 0 : esDemo(env));

/** Los dos documentos de tormentas, el del satélite y el del radar: los calcula una computadora con su propio token, los lee cualquiera y solo
 * sirve el último. Son de verdad en cualquier modo: con «Datos de ejemplo» encima, nadie haría caso de una real. */
export const ES_DE_TORMENTAS = new Set(['tormentas', 'radar']);
/** Sin ejemplos: se leen sin cuenta, y nadie sabría que son inventados. */
const SIN_EJEMPLOS = new Set([...ES_DE_TORMENTAS, 'alimentos']);
/** ¿Se admite un ejemplo de este documento? */
export const admiteEjemplo = (env, tipo) => (SIN_EJEMPLOS.has(tipo) ? 0 : esDemo(env));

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

/** Lo último que se escribió de cada uno, valga o no: dos búsquedas por su índice (demo, id, rev) y no todo el historial. */
export async function leerUltimas(db, demo, tipo, ids) {
  const tabla = tablaDe(tipo);
  return (await db.prepare(`SELECT r.id, r.rev, r.corte, r.autor, r.cuerpo FROM json_each(?2) j CROSS JOIN ${tabla} r
    ON r.demo = ?1 AND r.id = j.value AND r.rev = (SELECT MAX(x.rev) FROM ${tabla} x WHERE x.demo = ?1 AND x.id = j.value)`).bind(demo, JSON.stringify(ids)).all()).results;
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
