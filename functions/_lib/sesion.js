// Sesión de las consolas de administración: cuentas en un secreto, contraseñas PBKDF2, cookie, bloqueo por intentos y
// auditoría. La usan la consola de lugares (geo-console.js) y la del tablero (tablero.js), cada una con su base, su
// cookie y su secreto: una sesión de una consola no sirve en la otra.
//
// No importa nada de otras carpetas a propósito: el tablero se muda a otro proyecto copiando sus archivos y este.

// El plan gratuito de Workers da 10 ms de CPU por solicitud; en workerd PBKDF2-SHA256 toma ~4 ms con 5 000
// iteraciones y ~49 ms con 100 000. Las contraseñas son aleatorias de 16 caracteres (~93 bits): con 5 000
// iteraciones una RTX 4090 prueba ~1,8 millones por segundo y tardaría ~10^14 años en adivinar una. Se aceptan
// hashes de hasta 8 000 iteraciones para no pasar nunca de los 10 ms (ver docs/georreferenciacion.md).
export const ITERATIONS = 5000;
const MAX_ITERATIONS = 8000;
export const SESSION_HOURS = 12;
const LOGIN_WINDOW_S = 15 * 60;
const LOGIN_MAX_USER = 8; // fallos por usuario en la ventana
const LOGIN_MAX_IP = 30; // fallos por IP en la ventana
const ATTEMPTS_KEEP_S = 24 * 3600; // contadores viejos (llevan la IP), que se borran en la limpieza
export const IP_KEEP_DAYS = 30; // cuánto queda la IP en el registro: alcanza para revisar un ingreso ajeno
const PURGE_EVERY_S = 3600;

const SECURITY_HEADERS = {
  'Cache-Control': 'no-store',
  'X-Content-Type-Options': 'nosniff',
  'Referrer-Policy': 'no-referrer',
  'X-Frame-Options': 'DENY',
  'Content-Security-Policy': "default-src 'none'; frame-ancestors 'none'",
  'X-Robots-Tag': 'noindex, nofollow',
};

const enc = new TextEncoder();

export function json(body, status = 200, extra = {}) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json; charset=utf-8', ...SECURITY_HEADERS, ...extra },
  });
}

export const fail = (status, error, extra) => json({ error }, status, extra);
export const nowIso = () => new Date().toISOString().replace(/\.\d{3}Z$/, 'Z');
export const epoch = () => Math.floor(Date.now() / 1000);
export const noTable = (e) => /no such table/i.test(String(e && e.message));
export const clientIp = (request) => request.headers.get('CF-Connecting-IP') || '';

// --- Criptografía --------------------------------------------------------------------

const b64 = (bytes) => btoa(String.fromCharCode(...bytes));
const unb64 = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
const b64url = (bytes) => b64(bytes).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');

/** sha256 en hexadecimal de un texto (en UTF-8) o de unos bytes. */
export async function sha256(data) {
  const d = new Uint8Array(await crypto.subtle.digest('SHA-256', typeof data === 'string' ? enc.encode(data) : data));
  return [...d].map((b) => b.toString(16).padStart(2, '0')).join('');
}

async function pbkdf2(password, salt, iterations) {
  const key = await crypto.subtle.importKey('raw', enc.encode(password), 'PBKDF2', false, ['deriveBits']);
  const bits = await crypto.subtle.deriveBits({ name: 'PBKDF2', hash: 'SHA-256', salt, iterations }, key, 256);
  return new Uint8Array(bits);
}

function sameBytes(a, b) {
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a[i] ^ b[i];
  return diff === 0;
}

/** Compara dos secretos en tiempo constante: se comparan sus sha256, así tampoco se filtra el largo. */
export async function sameSecret(a, b) {
  const [x, y] = await Promise.all([sha256(String(a)), sha256(String(b))]);
  return sameBytes(enc.encode(x), enc.encode(y));
}

/** «pbkdf2-sha256$5000$<sal base64>$<hash base64>», como lo escribe python/tools/geo_users.py. */
export async function hashPassword(password, salt = crypto.getRandomValues(new Uint8Array(16)), iterations = ITERATIONS) {
  return `pbkdf2-sha256$${iterations}$${b64(salt)}$${b64(await pbkdf2(password, salt, iterations))}`;
}

export async function verifyPassword(password, stored) {
  const parts = String(stored || '').split('$');
  if (parts.length !== 4 || parts[0] !== 'pbkdf2-sha256') return false;
  const iterations = Number(parts[1]);
  if (!Number.isInteger(iterations) || iterations < 1000 || iterations > MAX_ITERATIONS) return false;
  try {
    return sameBytes(await pbkdf2(password, unb64(parts[2]), iterations), unb64(parts[3]));
  } catch {
    return false;
  }
}

// Hash de relleno: un usuario inexistente tarda lo mismo que una contraseña equivocada.
const DUMMY = 'pbkdf2-sha256$5000$AAAAAAAAAAAAAAAAAAAAAA==$AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=';

/** Lee un secreto con cuentas, {"usuario": {"hash": "…", …}} o {"usuario": "hash"}; `rol(v)` da lo propio de cada consola. */
export function readUsers(secret, rol) {
  let raw;
  try {
    raw = JSON.parse(secret || '{}');
  } catch {
    return {};
  }
  const out = {};
  for (const [name, v] of Object.entries(raw || {})) {
    const hash = typeof v === 'string' ? v : v?.hash;
    if (/^[a-z0-9._-]{3,32}$/.test(name) && hash) out[name] = { hash, ...rol(v) };
  }
  return out;
}

// --- Solicitudes ---------------------------------------------------------------------

/** null si el pedido sale del propio sitio. */
export function otherOrigin(request, url) {
  const origin = request.headers.get('Origin');
  const site = request.headers.get('Sec-Fetch-Site');
  return (origin ? origin !== url.origin : site !== 'same-origin') ? fail(403, 'Origen no permitido.') : null;
}

/** Escrituras solo desde la propia consola: mismo origen y cuerpo JSON (protección contra CSRF). */
export function checkWrite(request, url) {
  const otro = otherOrigin(request, url);
  if (otro) return otro;
  if (!(request.headers.get('Content-Type') || '').toLowerCase().startsWith('application/json')) {
    return fail(415, 'Se espera JSON.');
  }
  return null;
}

/** El cuerpo como objeto JSON. Lanza {status: 413 | 400} sin repetir nada de lo recibido. */
export async function readJson(request, maxBytes) {
  if (Number(request.headers.get('Content-Length') || 0) > maxBytes) throw Object.assign(new Error('grande'), { status: 413 });
  const text = await request.text();
  if (text.length > maxBytes) throw Object.assign(new Error('grande'), { status: 413 });
  try {
    const body = JSON.parse(text || '{}');
    if (body && typeof body === 'object' && !Array.isArray(body)) return body;
  } catch { /* abajo */ }
  throw Object.assign(new Error('json'), { status: 400 });
}

const ownAccount = (users) => (env, name) => { const all = users(env); return Object.hasOwn(all, name) ? all[name] : null; };
const zulu = (ms) => new Date(ms).toISOString().replace(/\.\d{3}Z$/, 'Z');
/** Hasta cuándo vale una sesión que se abre ahora: 12 horas, o lo que le quede a la cuenta si es menos. */
const sessionEnd = (u) => Math.min(Date.now() + SESSION_HOURS * 3600e3, u.until ? Date.parse(u.until) : Infinity);

/** ¿Es su contraseña? Una cuenta que no existe, o que todavía no la creó, tarda lo mismo y no entra nunca. */
async function knows(u, password) {
  const ok = await verifyPassword(String(password || '').slice(0, 200), u?.hash || DUMMY);
  return ok && Boolean(u?.hash);
}

const live = (row, windowS, now) => (row && now - row.window_start < windowS ? row.count : 0);
const isLocal = (url) => url.hostname === 'localhost' || url.hostname === '127.0.0.1';

/**
 * Una consola con sesión propia.
 *   db(env)      base D1      cookie   nombre de la cookie      users(env)  {usuario: {hash, …}}
 *   tables       {sessions, attempts, audit}, con las columnas de la consola de lugares
 *   sessionRole(user) lo que se anota en la fila de la sesión     profile(name, user, env) lo que responde el ingreso
 * Una consola que además guarda cuentas en su base (tablero-cuentas.js) agrega:
 *   account(env, name)  la cuenta o null; con `closed` (un texto) existe, pero hoy no puede entrar, y con `until` sus sesiones no pasan de esa hora
 *   names(env)          todas las que existen, para la limpieza     extraPurge(env) lo suyo que también se borra
 *   mark(user)          lo que se antepone al token antes de su huella; `marks`, todas las que hay: ver tablero-cuentas.js
 */
export function createConsole({
  db, cookie, users, tables, sessionRole, profile, account = ownAccount(users), names = (env) => Object.keys(users(env)),
  extraPurge = () => [], mark = () => '', marks = [''],
}) {
  const { sessions, attempts, audit } = tables;
  const cookieRe = new RegExp(`(?:^|;\\s*)${cookie}=([A-Za-z0-9_-]{20,100})`);

  function auditStmt(base, username, event, ip, itemId = null, detail = null) {
    return base.prepare(`INSERT INTO ${audit} (at, username, event, item_id, detail, ip) VALUES (?, ?, ?, ?, ?, ?)`)
      .bind(nowIso(), username, event, itemId, detail === null ? null : JSON.stringify(detail).slice(0, 4000), ip);
  }

  /**
   * Borra lo que solo se guarda por un tiempo: la IP del registro y los contadores de intentos. También el nombre de un
   * ingreso fallido que nunca fue de una cuenta: quien se equivoca de casilla escribe ahí su contraseña, y el registro lo
   * leen todas las cuentas de la consola. El de una cuenta dada de baja queda (tiene otros eventos en el registro): es lo
   * que se mira para saber qué se intentó con ella.
   */
  async function purgeStmts(env) {
    const base = db(env);
    const known = await names(env);
    const old = new Date(Date.now() - IP_KEEP_DAYS * 864e5).toISOString();
    return [
      base.prepare(`UPDATE ${audit} SET ip = NULL WHERE ip IS NOT NULL AND at < ?`).bind(old),
      base.prepare(`DELETE FROM ${attempts} WHERE window_start < ?`).bind(epoch() - ATTEMPTS_KEEP_S),
      // Sin cuentas (un secreto mal pegado) no se sabe cuáles existen: no se toca nada.
      ...(known.length ? [base.prepare(`UPDATE ${audit} SET username = NULL WHERE username IS NOT NULL
        AND event IN ('login-fallido', 'login-bloqueado') AND username NOT IN (SELECT value FROM json_each(?))
        AND username NOT IN (SELECT username FROM ${audit} WHERE username IS NOT NULL
          AND event NOT IN ('login-fallido', 'login-bloqueado'))`).bind(JSON.stringify(known))] : []),
      ...extraPurge(env),
    ];
  }

  /**
   * La limpieza. En Pages no hay un reloj: la mueven los ingresos y lo que cada consola recibe todos los días. Va aparte y
   * después de lo pedido: si falla, el ingreso o la lectura que la movió salen igual, y se vuelve a intentar con el próximo.
   */
  async function purge(env) {
    try {
      await db(env).batch(await purgeStmts(env));
    } catch (e) {
      console.error('limpieza del registro', e && e.stack ? e.stack : e);
    }
  }

  let askedAt = 0;
  /**
   * Para una lectura pública: a lo más una vez por hora, porque recorre el registro entero. La hora de la última está en la
   * base: Cloudflare abre instancias cuando quiere, y con la hora solo en la memoria cada una limpiaría por su cuenta.
   */
  async function duePurge(env) {
    const now = epoch();
    if (now - askedAt < PURGE_EVERY_S) return;
    askedAt = now;
    try {
      const { meta } = await db(env).prepare(`INSERT INTO ${attempts} (key, count, window_start) VALUES ('limpieza', 1, ?)
        ON CONFLICT (key) DO UPDATE SET window_start = excluded.window_start WHERE ${attempts}.window_start <= ?`)
        .bind(now, now - PURGE_EVERY_S).run();
      if (!meta.changes) return;
    } catch (e) {
      console.error('hora de la limpieza', e && e.stack ? e.stack : e);
      return;
    }
    await purge(env);
  }

  /** Suma `by` al contador `key` (ventana fija de `windowS` segundos que se reinicia al vencer). */
  function bumpStmt(base, key, windowS, now = epoch(), by = 1) {
    return base.prepare(`INSERT INTO ${attempts} (key, count, window_start) VALUES (?, ?, ?)
      ON CONFLICT (key) DO UPDATE SET
        count = CASE WHEN ? - window_start >= ? THEN excluded.count ELSE count + excluded.count END,
        window_start = CASE WHEN ? - window_start >= ? THEN ? ELSE window_start END`)
      .bind(key, by, now, now, windowS, now, windowS, now);
  }

  /** Las huellas que puede tener el token de este navegador, una por marca; [] si no trae ninguno. */
  async function tokenHashes(request) {
    const m = (request.headers.get('Cookie') || '').match(cookieRe);
    return m ? Promise.all(marks.map((x) => sha256(x + m[1]))) : [];
  }

  async function currentSession(request, env) {
    const hashes = await tokenHashes(request);
    if (!hashes.length) return null;
    const row = await db(env).prepare(`SELECT token_hash, username, created_at, expires_at FROM ${sessions} WHERE token_hash IN (SELECT value FROM json_each(?))`)
      .bind(JSON.stringify(hashes)).first();
    if (!row || row.expires_at <= nowIso()) return null;
    const u = await account(env, row.username);
    if (!u || u.closed) return null; // dada de baja, suspendida o fuera de su plazo: la sesión deja de valer
    if (row.token_hash !== hashes[marks.indexOf(mark(u))]) return null; // abierta cuando la cuenta era de otra clase
    const { hash, ...rest } = u;
    return { username: row.username, ...rest, tokenHash: row.token_hash, createdAt: row.created_at, expiresAt: row.expires_at };
  }

  async function readFails(base, ipKey, userKey, now) {
    const { results } = await base.prepare(`SELECT key, count, window_start FROM ${attempts} WHERE key IN (?, ?)`).bind(ipKey, userKey).all();
    const of = (k) => live(results.find((r) => r.key === k), LOGIN_WINDOW_S, now);
    return { ip: of(ipKey), user: of(userKey) };
  }

  async function rejectLogin(base, t) {
    const blocked = t.fails.ip + 1 >= LOGIN_MAX_IP || (t.known && t.fails.user + 1 >= LOGIN_MAX_USER);
    // Solo se cuentan fallos por usuario de cuentas que existen: inventar nombres no llena la tabla.
    await base.batch([
      bumpStmt(base, t.ipKey, LOGIN_WINDOW_S, t.now),
      ...(t.known ? [bumpStmt(base, t.userKey, LOGIN_WINDOW_S, t.now)] : []),
      // El nombre, solo si la cuenta existe: en la casilla del usuario se escribe a veces la contraseña.
      auditStmt(base, t.known ? t.username : null, blocked ? 'login-bloqueado' : 'login-fallido', t.ip, null, t.seen),
    ]);
    return fail(401, 'Usuario o contraseña incorrectos.');
  }

  async function openSession(env, url, t, u) {
    const base = db(env);
    const token = b64url(crypto.getRandomValues(new Uint8Array(32)));
    const end = sessionEnd(u), tokenHash = await sha256(mark(u) + token);
    await base.batch([
      base.prepare(`DELETE FROM ${sessions} WHERE expires_at <= ?`).bind(nowIso()),
      // Quien vuelve a escribir su contraseña recibe otra sesión, y la que tenía se cierra (OWASP ASVS 5.0, 7.2.4).
      base.prepare(`DELETE FROM ${sessions} WHERE token_hash IN (SELECT value FROM json_each(?))`).bind(JSON.stringify(t.previous)),
      base.prepare(`DELETE FROM ${attempts} WHERE key = ?`).bind(t.userKey),
      base.prepare(`INSERT INTO ${sessions} (token_hash, username, role, created_at, expires_at) VALUES (?, ?, ?, ?, ?)`)
        .bind(tokenHash, t.username, sessionRole(u), nowIso(), zulu(end)),
      auditStmt(base, t.username, 'login', t.ip, null, t.seen),
    ]);
    await purge(env);
    const secure = url.protocol === 'https:' || isLocal(url);
    return json({ ...profile(t.username, u, env), expiresAt: new Date(end).toISOString(), ...await t.extra(tokenHash) }, 200, {
      'Set-Cookie': `${cookie}=${token}; Path=/; HttpOnly; ${secure ? 'Secure; ' : ''}SameSite=Strict; Max-Age=${Math.ceil((end - Date.now()) / 1000)}`,
    });
  }

  // Ingreso: una lectura (los dos contadores), una escritura en lote y, si entró, la limpieza aparte. Un intento bloqueado no escribe nada, para
  // que una avalancha de intentos no gaste las 100 000 escrituras diarias del plan gratuito; el bloqueo queda en
  // el registro una vez, con el fallo que lo provoca.
  /** Con la contraseña correcta se puede decir por qué no entra: solo lo lee quien ya la sabe. */
  async function refuseClosed(env, t, u) {
    await auditStmt(db(env), t.username, 'login-cuenta-cerrada', t.ip, null, t.seen).run();
    return fail(403, u.closed);
  }

  const admit = (env, url, t, u) => (u.closed ? refuseClosed(env, t, u) : openSession(env, url, t, u));

  /** `previous`: las huellas posibles de la sesión que este navegador ya tenía (`tokenHashes`). `seen`: lo que se anota además de la IP.
   * `extra(huella de la sesión nueva)`: lo que esa consola agrega a la respuesta. */
  async function login(env, url, body, ip, { previous = [], seen = null, extra = () => ({}) } = {}) {
    const username = String(body.username || '').trim().toLowerCase().slice(0, 40);
    const t = { username, ip, previous, seen, extra, ipKey: `ip:${ip}`, userKey: `user:${username}`, now: epoch() };
    t.fails = await readFails(db(env), t.ipKey, t.userKey, t.now);
    if (t.fails.ip >= LOGIN_MAX_IP || t.fails.user >= LOGIN_MAX_USER) {
      return fail(429, 'Demasiados intentos. Espere 15 minutos.', { 'Retry-After': String(LOGIN_WINDOW_S) });
    }
    const u = await account(env, username);
    t.known = Boolean(u);
    return await knows(u, body.password) ? admit(env, url, t, u) : rejectLogin(db(env), t);
  }

  async function logout(env, session, ip) {
    if (session) {
      const base = db(env);
      await base.batch([
        base.prepare(`DELETE FROM ${sessions} WHERE token_hash = ?`).bind(session.tokenHash),
        auditStmt(base, session.username, 'logout', ip),
      ]);
    }
    return json({ ok: true }, 200, { 'Set-Cookie': `${cookie}=; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age=0` });
  }

  return { auditStmt, bumpStmt, currentSession, duePurge, login, logout, purge, tokenHashes };
}
