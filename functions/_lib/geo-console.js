// Consola de lugares: API para que los revisores corrijan dónde ocurre cada noticia o aviso.
//
// Corre como Pages Function en Cloudflare, con una base D1 vinculada como GEO_DB y los usuarios en el
// secreto GEO_USERS (solo hashes PBKDF2; las contraseñas nunca se guardan). Rutas, bajo /api/geo/:
//
//   POST login            {username, password} → cookie de sesión (HttpOnly, Secure, SameSite=Strict)
//   POST logout
//   GET  me               usuario de la sesión
//   GET  corrections      ?item=<id> historial de una nota; ?latest=1 la última corrección de cada nota
//   POST corrections      {item, action, places?, note?, before?, expectedRev} → 201; 200 si repite lo ya guardado;
//                         409 {current} si otra persona cambió la nota; 428 sin expectedRev; 403 si es un aviso
//                         oficial y la cuenta no administra
//   GET  audit            últimos eventos (ingresos, correcciones)
//   GET  overrides        PÚBLICA: las correcciones vigentes, sin nombres ni notas, para el pipeline diario; «admin» dice si
//                         la hizo la cuenta que administra
//
// Cada corrección es una fila nueva (nunca se borra ni se edita): el historial completo queda en D1.
// Una corrección «clear» deshace la anterior y la nota vuelve a la ubicación automática.
//
// Consumo (plan gratuito: 5 M filas leídas y 100 000 escritas por día, 50 consultas por solicitud): cada
// solicitud hace como mucho 3 viajes a D1 y lee filas por clave; solo la limpieza del registro lo recorre entero: con cada
// ingreso y, en la lectura pública, a lo más una vez por hora en cada instancia. La tabla «current»
// guarda la última corrección de cada nota, así la lista pública y la consola leen una fila por nota.
// Las tablas se crean solas la primera vez que una consulta no las encuentra.

// La sesión, las contraseñas y la auditoría están en sesion.js, que también usa la consola del tablero.
import {
  checkWrite, clientIp, createConsole, epoch, fail, json, noTable, nowIso, readJson, readUsers,
} from './sesion.js';

export {
  clientIp, fail, hashPassword, ITERATIONS, json, noTable, nowIso, SESSION_HOURS, sha256, verifyPassword,
} from './sesion.js';

export const COOKIE = '__Host-geo_session';
export const ACTIONS = ['set', 'confirm', 'none', 'foreign', 'clear'];
const WRITE_MAX_HOUR = 600; // correcciones por usuario por hora
const WRITE_WINDOW_S = 3600;
const MAX_BODY = 16 * 1024;
const ITEM_RE = /^[0-9a-f]{16}$/;
const CODE_RE = /^(0[1-9]|1\d|2[0-5])(\d{2}){0,2}$/;

const SCHEMA = [
  `CREATE TABLE IF NOT EXISTS sessions (token_hash TEXT PRIMARY KEY, username TEXT NOT NULL, role TEXT NOT NULL,
     created_at TEXT NOT NULL, expires_at TEXT NOT NULL)`,
  `CREATE TABLE IF NOT EXISTS attempts (key TEXT PRIMARY KEY, count INTEGER NOT NULL, window_start INTEGER NOT NULL)`,
  `CREATE TABLE IF NOT EXISTS corrections (id INTEGER PRIMARY KEY AUTOINCREMENT, item_id TEXT NOT NULL,
     rev INTEGER NOT NULL, action TEXT NOT NULL, places TEXT, note TEXT, before TEXT, username TEXT NOT NULL,
     created_at TEXT NOT NULL, UNIQUE (item_id, rev))`,
  `CREATE TABLE IF NOT EXISTS current (item_id TEXT PRIMARY KEY, rev INTEGER NOT NULL, action TEXT NOT NULL,
     places TEXT, note TEXT, username TEXT NOT NULL, created_at TEXT NOT NULL)`,
  // Si «current» llega después que «corrections», se llena con la última revisión de cada nota.
  `INSERT OR IGNORE INTO current (item_id, rev, action, places, note, username, created_at)
     SELECT c.item_id, c.rev, c.action, c.places, c.note, c.username, c.created_at FROM corrections c
     JOIN (SELECT item_id, MAX(rev) AS rev FROM corrections GROUP BY item_id) m ON m.item_id = c.item_id AND m.rev = c.rev`,
  `CREATE TABLE IF NOT EXISTS audit (id INTEGER PRIMARY KEY AUTOINCREMENT, at TEXT NOT NULL, username TEXT,
     event TEXT NOT NULL, item_id TEXT, detail TEXT, ip TEXT)`,
];

/** Usuarios del secreto GEO_USERS: {"usuario": {"hash": "...", "role": "tester" | "admin"}} o {"usuario": "hash"}. */
export const users = (env) => readUsers(env.GEO_USERS, (v) => ({ role: v?.role === 'admin' ? 'admin' : 'tester' }));

// --- Base de datos -------------------------------------------------------------------

/** Crea las tablas (IF NOT EXISTS): lo llama handle() solo cuando una consulta no encuentra una tabla. */
export async function ensureSchema(db) {
  await db.batch(SCHEMA.map((s) => db.prepare(s)));
}

/** Compatibilidad con las pruebas: ya no hay estado por instancia. */
export function resetSchemaCache() {}

export const { auditStmt, bumpStmt, currentSession, duePurge, login, logout } = createConsole({
  db: (env) => env.GEO_DB, cookie: COOKIE, users,
  tables: { sessions: 'sessions', attempts: 'attempts', audit: 'audit' },
  sessionRole: (u) => u.role, profile: (username, u) => ({ username, role: u.role }),
});

/** Un JSON publicado con el sitio, o null si no está o no se entiende (un archivo que falta puede llegar como HTML). */
async function published(env, url, path) {
  try {
    const r = env.ASSETS ? await env.ASSETS.fetch(new URL(path, url)) : null;
    return r && r.ok ? await r.json() : null;
  } catch {
    return null;
  }
}

// Códigos válidos: los del nomenclátor publicado con el sitio (data/geo/ubigeo.json).
let ubigeoCache = null;
async function validCodes(env, url) {
  if (ubigeoCache && Date.now() - ubigeoCache.at < 3600 * 1000) return ubigeoCache.codes;
  const g = await published(env, url, '/data/geo/ubigeo.json');
  const codes = g ? new Set([...Object.keys(g.departments || {}), ...Object.keys(g.provinces || {}), ...Object.keys(g.districts || {})]) : null;
  ubigeoCache = { at: Date.now(), codes };
  return codes;
}

/**
 * Los avisos oficiales (data/geo/official.json, python/enso/geo_overrides.py) solo los corrige la cuenta que administra:
 * sacar del mapa un aviso rojo, o llevarlo a otro departamento, se lo oculta a la gente que debe verlo. Si la lista no se
 * puede leer, una cuenta revisora espera: el sitio sigue con lo último aplicado. Devuelve la negativa, o null si puede.
 * La actualización diaria vuelve a comprobarlo con la marca «admin» de cada corrección.
 */
async function refusal(env, url, session, item) {
  if (session.role === 'admin') return null;
  const ids = (await published(env, url, '/data/geo/official.json'))?.ids;
  if (!Array.isArray(ids)) {
    return fail(503, 'No se pudo comprobar si la nota es un aviso oficial, y no se guardó nada. Inténtelo de nuevo en unos minutos.');
  }
  if (!ids.includes(item)) return null;
  return fail(403, 'Es un aviso oficial: solo la cuenta que administra puede cambiar su lugar. No se guardó nada.');
}

export function resetUbigeoCache() {
  ubigeoCache = null;
}

/** ¿La hizo una cuenta que hoy administra? Se mira ahora y no al guardar: una cuenta dada de baja deja de valer también
 * para lo que ya hizo. */
const byAdmin = (accounts, name) => Object.hasOwn(accounts, name) && accounts[name].role === 'admin';

const parseRow = (r) => ({
  item: r.item_id, rev: r.rev, action: r.action, places: r.places ? JSON.parse(r.places) : [],
  note: r.note || '', username: r.username, at: r.created_at,
});

async function listCorrections(env, url) {
  const db = env.GEO_DB;
  const item = url.searchParams.get('item');
  if (item) {
    if (!ITEM_RE.test(item)) return fail(400, 'Nota inválida.');
    const { results } = await db.prepare('SELECT * FROM corrections WHERE item_id = ? ORDER BY rev DESC').bind(item).all();
    return json({ item, corrections: results.map(parseRow) });
  }
  const { results } = await db.prepare('SELECT * FROM current ORDER BY created_at DESC LIMIT 5000').all();
  const accounts = users(env);
  return json({ corrections: results.map((r) => ({ ...parseRow(r), admin: byAdmin(accounts, r.username) })) });
}

async function createCorrection(env, url, session, body, ip) {
  const db = env.GEO_DB;
  const item = String(body.item || '');
  const action = String(body.action || '');
  if (!ITEM_RE.test(item)) return fail(400, 'Nota inválida.');
  if (!ACTIONS.includes(action)) return fail(400, 'Acción inválida.');
  let places = [];
  // «confirm» guarda los lugares que la persona vio: si el ubicador cambia después, valen esos.
  if (action === 'set' || (action === 'confirm' && Array.isArray(body.places) && body.places.length)) {
    if (!Array.isArray(body.places) || !body.places.length || body.places.length > 20) {
      return fail(400, 'Indique entre 1 y 20 lugares.');
    }
    places = [...new Set(body.places.map(String))];
    const known = await validCodes(env, url);
    const bad = places.filter((c) => !CODE_RE.test(c) || (known && !known.has(c)));
    if (bad.length) return fail(400, `Códigos UBIGEO desconocidos: ${bad.join(', ')}`);
  }
  const note = String(body.note || '').trim().slice(0, 500);
  // Bloqueo optimista: toda escritura dice sobre qué revisión la hizo la persona. Sin ella sería una escritura a
  // ciegas que pisa la de otro revisor sin enterarse (actualización perdida), así que se exige (428, RFC 6585).
  if (!Number.isInteger(body.expectedRev) || body.expectedRev < 0) {
    return fail(428, 'Falta la revisión sobre la que se hizo el cambio (expectedRev). Recargue la consola.');
  }
  const expected = body.expectedRev;
  const now = epoch();
  const writeKey = `write:${session.username}`;
  // Una sola lectura de dos filas por clave: la fila vigente de la nota y el contador de la persona.
  const st = await db.prepare(`SELECT c.rev, c.action, c.places, c.note, c.username, c.created_at,
      (SELECT count FROM attempts WHERE key = ? AND window_start > ?) AS n
      FROM (SELECT 1) LEFT JOIN current c ON c.item_id = ?`)
    .bind(writeKey, now - WRITE_WINDOW_S, item).first();
  const current = (st && st.rev) || 0;
  const placesJson = JSON.stringify(places);
  const mine = { action, placesJson, note, username: session.username };
  // Reintento de un envío que ya se guardó (se cortó la respuesta, la persona pulsó de nuevo): misma persona, mismo
  // cambio, una revisión más que la esperada. Se responde lo guardado en vez de un 409 falso: el POST es idempotente.
  if (expected + 1 === current && sameChange(st, mine)) return json(replay(item, st), 200);
  if (st && st.n >= WRITE_MAX_HOUR) return fail(429, 'Demasiadas correcciones en una hora.');
  if (expected !== current) return conflict(item, st, 'Otra persona corrigió esta nota mientras usted la editaba.');
  // Deshacer una nota ya deshecha solo agregaría una revisión vacía al historial (y gastaría una escritura).
  if (action === 'clear' && (!current || st.action === 'clear')) return fail(400, 'La nota no tiene correcciones que deshacer.');
  const before = body.before === undefined ? null : JSON.stringify(body.before).slice(0, 4000);
  const at = nowIso();
  const rev = current + 1;
  try {
    // En lote (una transacción): si otra persona ganó la carrera, UNIQUE (item_id, rev) anula todo el lote.
    await db.batch([
      db.prepare(`INSERT INTO corrections (item_id, rev, action, places, note, before, username, created_at)
          VALUES (?, ?, ?, ?, ?, ?, ?, ?)`)
        .bind(item, rev, action, placesJson, note, before, session.username, at),
      db.prepare(`INSERT INTO current (item_id, rev, action, places, note, username, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)
          ON CONFLICT (item_id) DO UPDATE SET rev = excluded.rev, action = excluded.action, places = excluded.places,
            note = excluded.note, username = excluded.username, created_at = excluded.created_at`)
        .bind(item, rev, action, placesJson, note, session.username, at),
      bumpStmt(db, writeKey, WRITE_WINDOW_S, now),
      auditStmt(db, session.username, 'correccion', ip, item, { action, places, rev }),
    ]);
  } catch (e) {
    if (!/UNIQUE|constraint/i.test(String(e && e.message))) throw e;
    // Perdió la carrera: puede ser otro revisor o el mismo envío repetido que llegó a la vez (dos pestañas, un
    // reintento). Una lectura más, solo en este caso, para saber cuál.
    const won = await db.prepare('SELECT rev, action, places, note, username, created_at FROM current WHERE item_id = ?')
      .bind(item).first();
    if (won && won.rev === rev && sameChange(won, mine)) return json(replay(item, won), 200);
    return conflict(item, won, 'Otra persona corrigió esta nota al mismo tiempo.');
  }
  return json({ item, rev, action, places, note, username: session.username, at }, 201);
}

const sameChange = (row, c) => Boolean(row && row.rev) && row.username === c.username && row.action === c.action
  && (row.places || '[]') === c.placesJson && (row.note || '') === c.note;

const replay = (item, row) => ({ ...parseRow({ ...row, item_id: item }), replayed: true });

/** 409 con la revisión vigente: la consola rehace la tarjeta con ella sin volver a pedir toda la lista. */
function conflict(item, row, message) {
  const current = row && row.rev ? parseRow({ ...row, item_id: item }) : null;
  return json({ error: `${message} Revise su cambio y vuelva a guardarlo.`, current }, 409);
}

async function listAudit(env, url) {
  const limit = Math.min(500, Math.max(1, Number(url.searchParams.get('limit')) || 200));
  const { results } = await env.GEO_DB.prepare('SELECT at, username, event, item_id, detail FROM audit ORDER BY id DESC LIMIT ?')
    .bind(limit).all();
  const parse = (t) => {
    try {
      return t ? JSON.parse(t) : null;
    } catch {
      return null;
    }
  };
  return json({ events: results.map((r) => ({ ...r, detail: parse(r.detail) })) });
}

async function saveCorrection(env, url, session, body, ip) {
  const refused = await refusal(env, url, session, String(body.item || ''));
  return refused || createCorrection(env, url, session, body, ip);
}

async function route(request, env, url, path, method, body) {
  if (path === 'overrides') return publicOverrides(env);
  const ip = clientIp(request);
  if (path === 'login') return login(env, url, body, ip);
  const session = await currentSession(request, env);
  if (path === 'logout') return logout(env, session, ip);
  if (!session) return fail(401, 'Inicie sesión.');
  if (path === 'me') return json({ username: session.username, role: session.role });
  if (path === 'corrections') return method === 'GET' ? listCorrections(env, url) : saveCorrection(env, url, session, body, ip);
  if (path === 'audit') return listAudit(env, url);
  return fail(404, 'No existe.');
}

/** Correcciones vigentes, sin usuarios ni notas: lo que lee el pipeline diario. ``admin``: ver byAdmin. Si no se pudo
 * leer ninguna cuenta, no se responde que nadie administra: la actualización usa entonces lo de la publicación anterior. */
async function publicOverrides(env) {
  const accounts = users(env);
  const { results } = await env.GEO_DB.prepare(`SELECT item_id, action, places, rev, username, created_at FROM current
      WHERE action != 'clear' ORDER BY item_id`).all();
  if (results.length && !Object.keys(accounts).length) return fail(503, 'No se pudieron leer las cuentas de la consola.');
  await duePurge(env); // la actualización diaria lee esto todos los días: es el reloj de la limpieza
  return json({
    version: 1, generatedAt: nowIso(),
    overrides: results.map((r) => ({ id: r.item_id, action: r.action, places: JSON.parse(r.places || '[]'), rev: r.rev, at: r.created_at, admin: byAdmin(accounts, r.username) })),
  }, 200, { 'Cache-Control': 'public, max-age=60' });
}

export async function handle(request, env) {
  const url = new URL(request.url);
  const path = url.pathname.replace(/^\/api\/geo\/?/, '').replace(/\/$/, '');
  const method = request.method;
  try {
    if (!env.GEO_DB) return fail(503, 'La consola no está configurada todavía (falta la base de datos GEO_DB).');
    const routes = {
      login: ['POST'], logout: ['POST'], me: ['GET'], corrections: ['GET', 'POST'], audit: ['GET'], overrides: ['GET'],
    };
    if (!routes[path]) return fail(404, 'No existe.');
    if (!routes[path].includes(method)) return fail(405, 'Método no permitido.', { Allow: routes[path].join(', ') });
    let body = null;
    if (method === 'POST') {
      const bad = checkWrite(request, url);
      if (bad) return bad;
      body = await readJson(request, MAX_BODY);
    }
    if (path === 'login' && !Object.keys(users(env)).length) return fail(503, 'No hay usuarios configurados (secreto GEO_USERS).');
    const run = () => route(request, env, url, path, method, body);
    try {
      return await run();
    } catch (e) {
      // Base recién creada: se crean las tablas y se repite. Las escrituras van en lotes (transacciones), así que
      // un intento fallido no dejó nada a medias.
      if (!noTable(e)) throw e;
      await ensureSchema(env.GEO_DB);
      return await run();
    }
  } catch (e) {
    if (e && e.status === 400) return fail(400, 'JSON inválido.');
    if (e && e.status === 413) return fail(413, 'Solicitud demasiado grande.');
    console.error('geo-console', e && e.stack ? e.stack : e);
    return fail(500, 'Error interno. Intente de nuevo.');
  }
}
