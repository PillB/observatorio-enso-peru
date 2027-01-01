// Pruebas de la API de la consola de lugares (functions/_lib/geo-console.js) con una D1 de mentira.
// Se corren con `node --test` (las lanza tests/test_geo_console.py).
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { beforeEach, describe, it } from 'node:test';

import {
  COOKIE, handle, hashPassword, resetSchemaCache, resetUbigeoCache, verifyPassword,
} from '../../../functions/_lib/geo-console.js';
import { FakeD1 } from './fake-d1.mjs';

const ORIGIN = 'https://enso-peru.pages.dev';
const ITEM = '0123456789abcdef';
// Aviso rojo real del SENAMHI (Piura, Lambayeque y Tumbes), en geo/official.json de la publicación.
const WARNING = 'f1c5d8705f3113b8';
const UBIGEO = { departments: { 15: 'Lima', 20: 'Piura' }, provinces: { 1501: 'Lima' }, districts: { 150101: 'Lima', 150122: 'Miraflores' } };

let env;
let users;

/** Los archivos publicados con el sitio: un objeto (JSON), un texto tal cual, o un 404 si no está. */
function assets(files) {
  return { fetch: async (u) => {
    const f = files[new URL(u).pathname.replace('/data/', '')];
    return f === undefined ? new Response('', { status: 404 }) : new Response(typeof f === 'string' ? f : JSON.stringify(f));
  } };
}

async function makeEnv() {
  resetSchemaCache();
  resetUbigeoCache();
  if (!users) {
    users = {
      pablo: { hash: await hashPassword('clave-admin-123'), role: 'admin' },
      revisor01: { hash: await hashPassword('clave-revisor-1'), role: 'tester' },
      revisor02: { hash: await hashPassword('clave-revisor-2'), role: 'tester' },
    };
  }
  return {
    GEO_DB: new FakeD1(),
    GEO_USERS: JSON.stringify(users),
    ASSETS: assets({ 'geo/ubigeo.json': UBIGEO, 'geo/official.json': { ids: [WARNING] } }),
  };
}

function req(path, { method = 'GET', body, cookie, origin = ORIGIN, ip = '203.0.113.7', type = 'application/json', headers = {} } = {}) {
  const h = { 'CF-Connecting-IP': ip, ...headers };
  if (origin) h.Origin = origin;
  if (cookie) h.Cookie = `${COOKIE}=${cookie}`;
  if (body !== undefined) h['Content-Type'] = type;
  return new Request(`${ORIGIN}/api/geo/${path}`, { method, headers: h, body: body === undefined ? undefined : typeof body === 'string' ? body : JSON.stringify(body) });
}

async function login(username = 'revisor01', password = 'clave-revisor-1', ip) {
  const r = await handle(req('login', { method: 'POST', body: { username, password }, ip }), env);
  const set = r.headers.get('Set-Cookie') || '';
  const m = set.match(new RegExp(`${COOKIE}=([^;]+)`));
  return { r, cookie: m ? m[1] : null, set };
}

beforeEach(async () => {
  env = await makeEnv();
});

describe('contraseñas', () => {
  it('verifica PBKDF2 y rechaza otra clave o un formato raro', async () => {
    const h = await hashPassword('secreta');
    assert.ok(await verifyPassword('secreta', h));
    assert.ok(!(await verifyPassword('Secreta', h)));
    assert.ok(!(await verifyPassword('secreta', 'md5$abc')));
    assert.ok(!(await verifyPassword('secreta', 'pbkdf2-sha256$5000000$AAAA$AAAA')));
    const slow = await hashPassword('secreta', new Uint8Array(16), 20000);
    assert.ok(!(await verifyPassword('secreta', slow)), 'más de 8 000 iteraciones no cabe en 10 ms de CPU');
  });

  it('acepta los hashes que genera python/tools/geo_users.py', { skip: !process.env.GEO_TEST_PY_HASH }, async () => {
    assert.ok(await verifyPassword('clave-de-prueba', process.env.GEO_TEST_PY_HASH));
    assert.ok(!(await verifyPassword('otra', process.env.GEO_TEST_PY_HASH)));
  });
});

describe('ingreso', () => {
  it('entrega una cookie segura y la sesión sirve para /me', async () => {
    const { r, cookie, set } = await login();
    assert.equal(r.status, 200);
    assert.match(set, /HttpOnly/);
    assert.match(set, /Secure/);
    assert.match(set, /SameSite=Strict/);
    assert.equal(r.headers.get('Cache-Control'), 'no-store');
    const me = await handle(req('me', { cookie }), env);
    assert.equal(me.status, 200);
    assert.deepEqual(await me.json(), { username: 'revisor01', role: 'tester' });
  });

  it('no guarda el token en claro', async () => {
    const { cookie } = await login();
    const rows = (await env.GEO_DB.prepare('SELECT token_hash FROM sessions').all()).results;
    assert.equal(rows.length, 1);
    assert.notEqual(rows[0].token_hash, cookie);
  });

  it('mismo mensaje para usuario inexistente y clave equivocada', async () => {
    const a = await login('revisor01', 'mal');
    const b = await login('nadie', 'mal');
    assert.equal(a.r.status, 401);
    assert.equal(b.r.status, 401);
    assert.deepEqual(await a.r.json(), await b.r.json());
  });

  it('bloquea tras varios fallos y lo registra', async () => {
    let last;
    for (let i = 0; i < 9; i++) last = await login('revisor02', `mal-${i}`);
    assert.equal(last.r.status, 429);
    const ok = await login('revisor02', 'clave-revisor-2');
    assert.equal(ok.r.status, 429, 'ni con la clave correcta mientras dure el bloqueo');
    const ev = (await env.GEO_DB.prepare("SELECT COUNT(*) AS n FROM audit WHERE event = 'login-bloqueado'").first()).n;
    assert.ok(ev >= 1);
  });

  it('rechaza escrituras de otro origen o sin JSON', async () => {
    const other = await handle(req('login', { method: 'POST', body: { username: 'revisor01', password: 'clave-revisor-1' }, origin: 'https://evil.example' }), env);
    assert.equal(other.status, 403);
    const noOrigin = await handle(req('login', { method: 'POST', body: {}, origin: null }), env);
    assert.equal(noOrigin.status, 403);
    const form = await handle(req('login', { method: 'POST', body: 'username=x', type: 'application/x-www-form-urlencoded' }), env);
    assert.equal(form.status, 415);
  });

  it('sin sesión no hay datos; la cookie de un usuario dado de baja deja de valer', async () => {
    assert.equal((await handle(req('me'), env)).status, 401);
    assert.equal((await handle(req('corrections'), env)).status, 401);
    const { cookie } = await login();
    const gone = { ...env, GEO_USERS: JSON.stringify({ pablo: users.pablo }) };
    assert.equal((await handle(req('me', { cookie }), gone)).status, 401);
  });

  it('cerrar sesión borra la sesión', async () => {
    const { cookie } = await login();
    const out = await handle(req('logout', { method: 'POST', body: {}, cookie }), env);
    assert.equal(out.status, 200);
    assert.match(out.headers.get('Set-Cookie'), /Max-Age=0/);
    assert.equal((await handle(req('me', { cookie }), env)).status, 401);
  });

  it('sin base o sin usuarios responde 503 con un mensaje claro', async () => {
    assert.equal((await handle(req('me'), { GEO_USERS: '{}' })).status, 503);
    const r = await handle(req('login', { method: 'POST', body: { username: 'a', password: 'b' } }), { ...env, GEO_USERS: '' });
    assert.equal(r.status, 503);
  });
});

describe('consumo del plan gratuito', () => {
  it('base nueva: las tablas se crean solas y luego no se vuelven a crear', async () => {
    const r = await handle(req('overrides', { origin: null }), env);
    assert.equal(r.status, 200);
    const t0 = env.GEO_DB.trips;
    await handle(req('overrides', { origin: null }), env);
    assert.equal(env.GEO_DB.trips - t0, 1, 'una sola consulta por pedido del pipeline');
  });

  it('ingreso en 3 viajes (el tercero, la limpieza); un fallo en 2; un bloqueo en 1 y sin escribir', async () => {
    await handle(req('overrides', { origin: null }), env); // crea las tablas
    let t0 = env.GEO_DB.trips;
    const { cookie } = await login();
    assert.equal(env.GEO_DB.trips - t0, 3);
    t0 = env.GEO_DB.trips;
    await handle(req('me', { cookie }), env);
    assert.equal(env.GEO_DB.trips - t0, 1);
    t0 = env.GEO_DB.trips;
    await login('revisor02', 'mal');
    assert.equal(env.GEO_DB.trips - t0, 2);
    for (let i = 0; i < 8; i++) await login('revisor02', 'mal');
    const writes = (await env.GEO_DB.prepare('SELECT COUNT(*) AS n FROM audit').first()).n;
    t0 = env.GEO_DB.trips;
    assert.equal((await login('revisor02', 'mal')).r.status, 429);
    assert.equal(env.GEO_DB.trips - t0, 1);
    assert.equal((await env.GEO_DB.prepare('SELECT COUNT(*) AS n FROM audit').first()).n, writes, 'bloqueado no escribe');
  });

  it('nombres inventados no crean contadores por usuario', async () => {
    for (let i = 0; i < 5; i++) await login(`nadie${i}`, 'mal');
    const keys = (await env.GEO_DB.prepare('SELECT key FROM attempts').all()).results.map((r) => r.key);
    assert.deepEqual(keys, ['ip:203.0.113.7']);
  });

  it('una corrección en 3 viajes; la lista vigente lee una fila por nota', async () => {
    const { cookie } = await login();
    const t0 = env.GEO_DB.trips;
    const r = await handle(req('corrections', { method: 'POST', cookie, body: { item: ITEM, action: 'none', expectedRev: 0 } }), env);
    assert.equal(r.status, 201);
    assert.equal(env.GEO_DB.trips - t0, 3);
    for (let rev = 1; rev < 4; rev++) {
      await handle(req('corrections', { method: 'POST', cookie, body: { item: ITEM, action: rev % 2 ? 'confirm' : 'none', expectedRev: rev } }), env);
    }
    const cur = (await env.GEO_DB.prepare('SELECT item_id, rev, action FROM current').all()).results;
    assert.deepEqual(cur, [{ item_id: ITEM, rev: 4, action: 'confirm' }]);
    const latest = await (await handle(req('corrections', { cookie }), env)).json();
    assert.deepEqual(latest.corrections.map((c) => [c.item, c.rev]), [[ITEM, 4]]);
    const plan = env.GEO_DB.sqlite.prepare("EXPLAIN QUERY PLAN SELECT item_id, action, places, rev, created_at FROM current WHERE action != 'clear' ORDER BY item_id").all();
    assert.ok(plan.every((p) => !/TEMP B-TREE/.test(p.detail)), JSON.stringify(plan));
  });

  it('el tope de correcciones por hora se lleva en un contador', async () => {
    const { cookie } = await login();
    await env.GEO_DB.prepare("INSERT INTO attempts (key, count, window_start) VALUES ('write:revisor01', 600, ?)").bind(Math.floor(Date.now() / 1000) - 10).run();
    const r = await handle(req('corrections', { method: 'POST', cookie, body: { item: ITEM, action: 'none', expectedRev: 0 } }), env);
    assert.equal(r.status, 429);
    await env.GEO_DB.prepare("UPDATE attempts SET window_start = window_start - 3600 WHERE key = 'write:revisor01'").run();
    const ok = await handle(req('corrections', { method: 'POST', cookie, body: { item: ITEM, action: 'none', expectedRev: 0 } }), env);
    assert.equal(ok.status, 201, 'la ventana vencida se reinicia');
  });

  it('una base creada antes de la tabla current se completa sola', async () => {
    const db = env.GEO_DB;
    db.sqlite.exec(`CREATE TABLE corrections (id INTEGER PRIMARY KEY AUTOINCREMENT, item_id TEXT NOT NULL, rev INTEGER NOT NULL,
      action TEXT NOT NULL, places TEXT, note TEXT, before TEXT, username TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE (item_id, rev));
      INSERT INTO corrections (item_id, rev, action, places, username, created_at) VALUES
        ('${ITEM}', 1, 'set', '["15"]', 'pablo', '2026-10-01T00:00:00Z'), ('${ITEM}', 2, 'set', '["20"]', 'pablo', '2026-10-02T00:00:00Z');`);
    const pub = await (await handle(req('overrides', { origin: null }), env)).json();
    assert.deepEqual(pub.overrides.map((o) => [o.rev, o.places]), [[2, ['20']]]);
  });
});

describe('lo que guarda el ingreso', () => {
  const audit = async () => (await env.GEO_DB.prepare('SELECT event, username, ip FROM audit ORDER BY id').all()).results;
  const backdate = (days) => env.GEO_DB.prepare('UPDATE audit SET at = ?').bind(new Date(Date.now() - days * 864e5).toISOString()).run();

  it('lo escrito en la casilla del usuario solo se guarda si es una cuenta', async () => {
    await login('MiClave-Secreta-2026', 'x');
    await login('revisor01', 'mal');
    assert.deepEqual((await audit()).map((r) => [r.event, r.username]), [['login-fallido', null], ['login-fallido', 'revisor01']]);
    // Tampoco sale por el registro que leen todas las cuentas.
    const { cookie } = await login();
    const { events } = await (await handle(req('audit', { cookie }), env)).json();
    assert.ok(!JSON.stringify(events).toLowerCase().includes('secreta'));
  });

  it('un ingreso borra la IP de lo que tiene más de 30 días y deja quién y cuándo', async () => {
    await login();
    await backdate(29); // todavía sirve para revisar un ingreso ajeno
    await login();
    assert.ok((await audit()).every((r) => r.ip));
    env.GEO_DB.sqlite.exec('DELETE FROM audit WHERE id > 1');
    await backdate(31);
    await login('revisor02', 'mal');
    await login();
    assert.deepEqual((await audit()).map((r) => [r.event, r.username, Boolean(r.ip)]),
      [['login', 'revisor01', false], ['login-fallido', 'revisor02', true], ['login', 'revisor01', true]]);
  });

  it('sin que nadie ingrese, lo limpia la lectura diaria de la actualización, y no en cada pedido', async () => {
    // Una instancia nueva de la función: su reloj de limpieza empieza de cero.
    const fresh = await import('../../../functions/_lib/geo-console.js?limpieza');
    await login();
    await login('clave-escrita-aqui', 'x');
    // Una fila de antes de este cambio: guardaba lo escrito.
    env.GEO_DB.sqlite.exec("UPDATE audit SET username = 'clave-escrita-aqui' WHERE username IS NULL");
    env.GEO_DB.sqlite.exec("INSERT INTO attempts (key, count, window_start) VALUES ('ip:198.51.100.1', 3, 1000)");
    await backdate(31);
    // Los contadores que frenan a quien adivina claves duran 24 horas: uno de 23 se queda y uno de 25 se va.
    const ago = (hours) => Math.floor(Date.now() / 1000) - hours * 3600;
    env.GEO_DB.sqlite.exec(`INSERT INTO attempts (key, count, window_start) VALUES ('ip:198.51.100.23', 3, ${ago(23)}), ('ip:198.51.100.25', 3, ${ago(25)})`);
    assert.equal((await fresh.handle(req('overrides', { origin: null }), env)).status, 200);
    assert.deepEqual((await env.GEO_DB.prepare("SELECT key FROM attempts WHERE key LIKE 'ip:198.51.100.2_'").all()).results.map((r) => r.key), ['ip:198.51.100.23']);
    assert.deepEqual((await audit()).map((r) => [r.event, r.username, r.ip]), [['login', 'revisor01', null], ['login-fallido', null, null]]);
    assert.equal((await env.GEO_DB.prepare("SELECT COUNT(*) AS n FROM attempts WHERE key = 'ip:198.51.100.1'").first()).n, 0);
    // El siguiente pedido, en la misma hora, solo lee: es una dirección pública y no debe gastar escrituras.
    env.GEO_DB.sqlite.exec("INSERT INTO attempts (key, count, window_start) VALUES ('ip:198.51.100.2', 3, 1000)");
    await fresh.handle(req('overrides', { origin: null }), env);
    assert.equal((await env.GEO_DB.prepare("SELECT COUNT(*) AS n FROM attempts WHERE key = 'ip:198.51.100.2'").first()).n, 1);
    // Tampoco otra instancia recién abierta: la hora está en la base. Pasada una hora, sí.
    const other = await import('../../../functions/_lib/geo-console.js?limpieza-otra');
    await other.handle(req('overrides', { origin: null }), env);
    assert.equal((await env.GEO_DB.prepare("SELECT COUNT(*) AS n FROM attempts WHERE key = 'ip:198.51.100.2'").first()).n, 1);
    env.GEO_DB.sqlite.exec("UPDATE attempts SET window_start = window_start - 3601 WHERE key = 'limpieza'");
    const later = await import('../../../functions/_lib/geo-console.js?limpieza-luego');
    await later.handle(req('overrides', { origin: null }), env);
    assert.equal((await env.GEO_DB.prepare("SELECT COUNT(*) AS n FROM attempts WHERE key = 'ip:198.51.100.2'").first()).n, 0);
  });

  it('las cinco páginas de ingreso dicen todo lo que se anota con la IP', () => {
    const root = new URL('../../../', import.meta.url);
    const read = (p) => readFileSync(new URL(p, root), 'utf8');
    // Cada evento del registro y la palabra con la que lo nombra la página. Uno nuevo se agrega aquí y en la frase.
    const said = { login: 'ingreso', 'login-fallido': 'intento', 'login-bloqueado': 'intento', logout: 'salida', correccion: 'cambio',
      'documento-subido': 'subida', registro: 'cambio', configuracion: 'cambio', exportar: 'descarga',
      cuenta: 'cambio', 'clave-creada': 'cambio', cifrar: 'cambio' };
    // Lo que solo se puede hacer en el tablero lo dicen sus dos páginas, y las otras tres no.
    const soloTablero = { 'pide-datos': 'pedido de datos' };
    // Cada llamada entera, aunque ocupe varias líneas: lo que va entre el usuario y la IP.
    const calls = readdirSync(new URL('functions/_lib/', root)).filter((f) => f.endsWith('.js'))
      .flatMap((f) => [...read(`functions/_lib/${f}`).matchAll(/(?:auditStmt|\.bind)\(\s*(?:db|base|guardadoEn),[^;]*?\bip\b/g)].map((m) => m[0]));
    const events = new Set(calls.flatMap((c) => [...c.matchAll(/'([a-z-]+)'/g)].map((m) => m[1])));
    assert.deepEqual([...events].sort(), Object.keys({ ...said, ...soloTablero }).sort());
    for (const page of ['admin/index', 'admin/documentos', 'admin/analitica', 'admin/tablero', 'tablero/index']) {
      const [phrase] = read(`public/${page}.html`).match(/Con cada [^.]*se guardan la hora y la dirección IP[^.]*\./) || [''];
      for (const word of new Set(Object.values(said))) assert.ok(phrase.includes(word), `${page}: falta «${word}»`);
      for (const word of Object.values(soloTablero)) assert.equal(phrase.includes(word), page.endsWith('tablero') || page.startsWith('tablero/'), `${page}: «${word}»`);
      assert.ok(phrase.includes('Estados Unidos') && phrase.includes('la IP se borra al mes de ese registro y, después, de sus copias'), page);
    }
  });

  it('dar de baja una cuenta no borra lo que se intentó con ella, y sí lo que nunca fue una cuenta', async () => {
    await login('revisor02', 'clave-revisor-2');
    await login('revisor02', 'mal');
    env.GEO_DB.sqlite.exec("INSERT INTO audit (at, username, event) VALUES ('2026-12-24T00:00:00Z', 'mi-clave', 'login-fallido')");
    const { revisor02: gone, ...rest } = JSON.parse(env.GEO_USERS);
    assert.ok(gone);
    env.GEO_USERS = JSON.stringify(rest);
    await login();
    assert.deepEqual((await audit()).filter((r) => r.event === 'login-fallido').map((r) => r.username), ['revisor02', null]);
  });

  it('si la limpieza falla, la lectura pública y el ingreso salen igual', async (t) => {
    const fresh = await import('../../../functions/_lib/geo-console.js?limpieza-rota');
    await login();
    // Una fila por limpiar, para que la limpieza escriba y choque con el disparador.
    env.GEO_DB.sqlite.exec("INSERT INTO audit (at, username, event) VALUES ('2026-12-24T00:00:00Z', 'mi-clave', 'login-fallido')");
    env.GEO_DB.sqlite.exec("CREATE TRIGGER roto BEFORE UPDATE ON audit BEGIN SELECT RAISE(ABORT, 'roto'); END");
    const logged = t.mock.method(console, 'error', () => {});
    assert.equal((await fresh.handle(req('overrides', { origin: null }), env)).status, 200);
    assert.equal((await login()).r.status, 200);
    assert.equal(logged.mock.callCount(), 2, 'queda dicho en el registro de la función');
  });

  it('con el secreto de cuentas mal pegado, la limpieza no borra los nombres del registro', async () => {
    const fresh = await import('../../../functions/_lib/geo-console.js?sin-cuentas');
    await login('revisor01', 'mal');
    await fresh.handle(req('overrides', { origin: null }), { ...env, GEO_USERS: '{"revisor01": ' });
    assert.equal((await audit())[0].username, 'revisor01');
  });
});

describe('avisos oficiales: solo la cuenta que administra cambia su lugar', () => {
  const post = (cookie, body, e = env) => handle(req('corrections', { method: 'POST', cookie, body }), e);
  const admin = async () => (await login('pablo', 'clave-admin-123', '198.51.100.9')).cookie;
  const stored = async () => (await env.GEO_DB.prepare('SELECT COUNT(*) AS n FROM corrections').first()).n;

  it('una cuenta revisora no puede sacarlo del mapa, moverlo, confirmarlo ni marcarlo de otro país', async () => {
    const { cookie } = await login();
    for (const change of [{ action: 'none' }, { action: 'foreign' }, { action: 'set', places: ['15'] }, { action: 'confirm', places: ['15'] }, { action: 'confirm' }]) {
      const r = await post(cookie, { item: WARNING, expectedRev: 0, ...change });
      assert.equal(r.status, 403, change.action);
      assert.match((await r.json()).error, /aviso oficial/);
    }
    assert.equal(await stored(), 0, 'nada quedó escrito');
    assert.equal((await post(cookie, { item: ITEM, action: 'none', expectedRev: 0 })).status, 201, 'una noticia sí');
  });

  it('la cuenta que administra sí, y una revisora no puede deshacer ni pisar su corrección', async () => {
    const a = await admin();
    assert.equal((await post(a, { item: WARNING, action: 'set', places: ['20'], expectedRev: 0 })).status, 201);
    const { cookie } = await login();
    for (const change of [{ action: 'clear' }, { action: 'none' }]) {
      assert.equal((await post(cookie, { item: WARNING, expectedRev: 1, ...change })).status, 403, change.action);
    }
    const pub = await (await handle(req('overrides', { origin: null }), env)).json();
    assert.deepEqual(pub.overrides.map((o) => [o.id, o.places, o.admin]), [[WARNING, ['20'], true]]);
  });

  it('la lista pública marca las del rol que administra, según las cuentas de hoy y sin nombres', async () => {
    const { cookie } = await login();
    await post(cookie, { item: ITEM, action: 'none', expectedRev: 0 });
    await post(await admin(), { item: WARNING, action: 'set', places: ['20'], expectedRev: 0 });
    const marks = async (e) => {
      const text = await (await handle(req('overrides', { origin: null }), e)).text();
      assert.ok(!/pablo|revisor01/.test(text), 'sin nombres');
      return Object.fromEntries(JSON.parse(text).overrides.map((o) => [o.id, o.admin]));
    };
    assert.deepEqual(await marks(env), { [ITEM]: false, [WARNING]: true });
    // Una cuenta que deja de administrar, o que se da de baja, deja de valer también para lo que ya corrigió.
    const demoted = { ...env, GEO_USERS: JSON.stringify({ ...users, pablo: { ...users.pablo, role: 'tester' } }) };
    assert.deepEqual(await marks(demoted), { [ITEM]: false, [WARNING]: false });
    assert.deepEqual(await marks({ ...env, GEO_USERS: JSON.stringify({ revisor01: users.revisor01 }) }), { [ITEM]: false, [WARNING]: false });
    // La consola recibe la misma marca, para decir qué correcciones no se aplican.
    const { corrections } = await (await handle(req('corrections?latest=1', { cookie }), env)).json();
    assert.deepEqual(Object.fromEntries(corrections.map((c) => [c.item, c.admin])), { [ITEM]: false, [WARNING]: true });
  });

  it('si no se puede leer ninguna cuenta, no dice que nadie administra: la actualización usa lo anterior', async () => {
    const overrides = (e) => handle(req('overrides', { origin: null }), e);
    const broken = { ...env, GEO_USERS: '{"pablo": ' };
    assert.equal((await overrides(broken)).status, 200, 'sin correcciones no hay nada que confundir');
    await post(await admin(), { item: WARNING, action: 'set', places: ['20'], expectedRev: 0 });
    assert.equal((await overrides(broken)).status, 503);
    assert.equal((await overrides(env)).status, 200);
  });

  for (const [why, file] of [['no está', undefined], ['no es JSON', '<!doctype html>'], ['no trae la lista', {}], ['trae otra cosa en la lista', { ids: 'todas' }]]) {
    it(`si la lista de avisos oficiales ${why}, la cuenta revisora espera (503) y la que administra no`, async () => {
      env.ASSETS = assets({ 'geo/ubigeo.json': UBIGEO, 'geo/official.json': file });
      const { cookie } = await login();
      const r = await post(cookie, { item: ITEM, action: 'none', expectedRev: 0 });
      assert.equal(r.status, 503);
      assert.equal(await stored(), 0);
      assert.equal((await post(await admin(), { item: ITEM, action: 'none', expectedRev: 0 })).status, 201);
    });
  }
});

describe('correcciones', () => {
  it('crea, versiona, publica sin nombres y deja auditoría', async () => {
    const { cookie } = await login();
    const c1 = await handle(req('corrections', { method: 'POST', cookie, body: { item: ITEM, action: 'set', places: ['150122'], note: 'es Miraflores de Lima', expectedRev: 0, before: { places: [{ code: '20' }] } } }), env);
    assert.equal(c1.status, 201);
    assert.equal((await c1.json()).rev, 1);
    const pub = await handle(req('overrides', { origin: null }), env);
    assert.equal(pub.status, 200);
    const body = await pub.json();
    assert.deepEqual(body.overrides.map((o) => [o.id, o.action, o.places, o.rev]), [[ITEM, 'set', ['150122'], 1]]);
    assert.ok(!JSON.stringify(body).includes('revisor01'), 'la lista pública no lleva usuarios');
    assert.ok(!JSON.stringify(body).includes('Miraflores de Lima'), 'ni notas');
    const hist = await (await handle(req(`corrections?item=${ITEM}`, { cookie }), env)).json();
    assert.equal(hist.corrections[0].username, 'revisor01');
    assert.equal(hist.corrections[0].note, 'es Miraflores de Lima');
    const audit = await (await handle(req('audit', { cookie }), env)).json();
    assert.ok(audit.events.some((e) => e.event === 'correccion' && e.item_id === ITEM));
  });

  it('detecta ediciones simultáneas (409) y deshacer devuelve la nota a la ubicación automática', async () => {
    const a = (await login('revisor01', 'clave-revisor-1')).cookie;
    const b = (await login('revisor02', 'clave-revisor-2', '198.51.100.2')).cookie;
    const ok = await handle(req('corrections', { method: 'POST', cookie: a, body: { item: ITEM, action: 'confirm', expectedRev: 0 } }), env);
    assert.equal(ok.status, 201);
    const pub0 = await (await handle(req('overrides', { origin: null }), env)).json();
    assert.deepEqual(pub0.overrides[0].places, [], 'confirmar sin lugares es válido (versiones anteriores)');
    const late = await handle(req('corrections', { method: 'POST', cookie: b, body: { item: ITEM, action: 'none', expectedRev: 0 } }), env);
    assert.equal(late.status, 409);
    const clear = await handle(req('corrections', { method: 'POST', cookie: b, body: { item: ITEM, action: 'clear', expectedRev: 1 } }), env);
    assert.equal(clear.status, 201);
    const pub = await (await handle(req('overrides', { origin: null }), env)).json();
    assert.deepEqual(pub.overrides, []);
    const hist = await (await handle(req(`corrections?item=${ITEM}`, { cookie: a }), env)).json();
    assert.deepEqual(hist.corrections.map((c) => c.action), ['clear', 'confirm'], 'el historial no se borra');
    // Deshacer otra vez no tiene nada que deshacer: no suma una revisión vacía.
    const again = await handle(req('corrections', { method: 'POST', cookie: b, body: { item: ITEM, action: 'clear', expectedRev: 2 } }), env);
    assert.equal(again.status, 400);
    const hist2 = await (await handle(req(`corrections?item=${ITEM}`, { cookie: a }), env)).json();
    assert.equal(hist2.corrections.length, 2);
    // Tras deshacer se puede volver a corregir.
    const redo = await handle(req('corrections', { method: 'POST', cookie: a, body: { item: ITEM, action: 'none', expectedRev: 2 } }), env);
    assert.equal(redo.status, 201);
  });

  it('confirmar guarda los lugares que se vieron', async () => {
    const { cookie } = await login();
    const r = await handle(req('corrections', { method: 'POST', cookie, body: { item: ITEM, action: 'confirm', places: ['150101'], expectedRev: 0 } }), env);
    assert.equal(r.status, 201);
    const pub = await (await handle(req('overrides', { origin: null }), env)).json();
    assert.deepEqual(pub.overrides[0].places, ['150101']);
    const bad = await handle(req('corrections', { method: 'POST', cookie, body: { item: ITEM, action: 'confirm', places: ['99'], expectedRev: 1 } }), env);
    assert.equal(bad.status, 400);
  });

  it('valida nota, acción y códigos', async () => {
    const { cookie } = await login();
    const post = (body) => handle(req('corrections', { method: 'POST', cookie, body }), env);
    assert.equal((await post({ item: 'xyz', action: 'set', places: ['15'] })).status, 400);
    assert.equal((await post({ item: ITEM, action: 'borrar' })).status, 400);
    assert.equal((await post({ item: ITEM, action: 'set', places: [] })).status, 400);
    assert.equal((await post({ item: ITEM, action: 'set', places: ['99'] })).status, 400);
    assert.equal((await post({ item: ITEM, action: 'set', places: ['150199'] })).status, 400, 'no existe en el nomenclátor');
    assert.equal((await post({ item: ITEM, action: 'clear', expectedRev: 0 })).status, 400, 'nada que deshacer');
    assert.equal((await handle(req('corrections', { method: 'POST', cookie, body: '{malo' }), env)).status, 400);
    assert.equal((await handle(req('corrections', { method: 'POST', cookie, body: 'x'.repeat(20000) }), env)).status, 413);
  });

  it('exige la revisión esperada: sin ella sería una escritura a ciegas (428)', async () => {
    const { cookie } = await login();
    const post = (body) => handle(req('corrections', { method: 'POST', cookie, body }), env);
    for (const expectedRev of [undefined, null, '0', -1, 1.5]) {
      const r = await post({ item: ITEM, action: 'none', expectedRev });
      assert.equal(r.status, 428, `expectedRev=${JSON.stringify(expectedRev)}`);
    }
    const n = (await env.GEO_DB.prepare('SELECT COUNT(*) AS n FROM corrections').first()).n;
    assert.equal(n, 0, 'nada se escribió');
  });

  it('repetir el mismo envío no crea otra revisión ni da un 409 falso (idempotente)', async () => {
    const { cookie } = await login();
    const body = { item: ITEM, action: 'set', places: ['150122'], note: 'Miraflores', expectedRev: 0 };
    const first = await handle(req('corrections', { method: 'POST', cookie, body }), env);
    assert.equal(first.status, 201);
    const t0 = env.GEO_DB.trips;
    const again = await handle(req('corrections', { method: 'POST', cookie, body }), env);
    assert.equal(again.status, 200);
    const out = await again.json();
    assert.equal(out.replayed, true);
    assert.equal(out.rev, 1);
    assert.deepEqual(out.places, ['150122']);
    assert.equal(env.GEO_DB.trips - t0, 2, 'sesión y una lectura: ninguna escritura');
    const hist = await (await handle(req(`corrections?item=${ITEM}`, { cookie }), env)).json();
    assert.equal(hist.corrections.length, 1);
    // Otro cambio sobre la misma revisión vieja sí es un conflicto (no es una repetición).
    const other = await handle(req('corrections', { method: 'POST', cookie, body: { ...body, note: 'otra cosa' } }), env);
    assert.equal(other.status, 409);
    // Y otra persona que manda exactamente lo mismo tampoco «repite» el envío de la primera.
    const b = (await login('revisor02', 'clave-revisor-2', '198.51.100.2')).cookie;
    assert.equal((await handle(req('corrections', { method: 'POST', cookie: b, body }), env)).status, 409);
  });

  // La carrera exacta: el otro envío escribe justo después de que este leyó la revisión vigente.
  async function racing(cookie, body, other) {
    const db = env.GEO_DB;
    const prepare = db.prepare.bind(db);
    let armed = true;
    db.prepare = (sql) => {
      const st = prepare(sql);
      if (!armed || !/LEFT JOIN current/.test(sql)) return st;
      const bind = st.bind.bind(st);
      st.bind = (...args) => {
        const b = bind(...args);
        const first = b.first.bind(b);
        b.first = async (col) => {
          const row = await first(col);
          armed = false;
          assert.equal((await handle(req('corrections', { method: 'POST', cookie: other.cookie, body: other.body }), env)).status, 201);
          return row;
        };
        return b;
      };
      return st;
    };
    try {
      return await handle(req('corrections', { method: 'POST', cookie, body }), env);
    } finally {
      db.prepare = prepare;
    }
  }

  it('dos envíos iguales al mismo tiempo dejan una revisión; el perdedor recibe la guardada', async () => {
    const { cookie } = await login();
    const body = { item: ITEM, action: 'confirm', expectedRev: 0 };
    const r = await racing(cookie, body, { cookie, body });
    assert.equal(r.status, 200, 'el mismo cambio de la misma persona: se responde lo guardado');
    assert.equal((await r.json()).replayed, true);
    const cur = (await env.GEO_DB.prepare('SELECT rev FROM corrections').all()).results;
    assert.deepEqual(cur, [{ rev: 1 }]);
  });

  it('el 409 trae la revisión vigente para rehacer la tarjeta sin recargar la lista', async () => {
    const a = (await login('revisor01', 'clave-revisor-1')).cookie;
    const b = (await login('revisor02', 'clave-revisor-2', '198.51.100.2')).cookie;
    const lose = await racing(b, { item: ITEM, action: 'none', expectedRev: 0 },
      { cookie: a, body: { item: ITEM, action: 'set', places: ['15'], expectedRev: 0 } });
    assert.equal(lose.status, 409, 'la carrera se resuelve por UNIQUE (item_id, rev), no se pisa');
    const body = await lose.json();
    assert.equal(body.current.rev, 1);
    assert.equal(body.current.action, 'set');
    assert.equal(body.current.username, 'revisor01');
    assert.equal((await env.GEO_DB.prepare('SELECT COUNT(*) AS n FROM corrections').first()).n, 1);
    assert.equal((await env.GEO_DB.prepare("SELECT COUNT(*) AS n FROM audit WHERE event = 'correccion'").first()).n, 1,
      'el lote perdedor no dejó nada (ni auditoría ni contador)');
    // Sin carrera: el 409 también trae la vigente.
    const stale = await handle(req('corrections', { method: 'POST', cookie: a, body: { item: ITEM, action: 'foreign', expectedRev: 0 } }), env);
    assert.equal(stale.status, 409);
    assert.equal((await stale.json()).current.rev, 1);
  });

  it('las rutas desconocidas o con otro método no hacen nada', async () => {
    assert.equal((await handle(req('nada'), env)).status, 404);
    assert.equal((await handle(req('overrides', { method: 'POST', body: {} }), env)).status, 405);
    assert.equal((await handle(req('me', { method: 'DELETE' }), env)).status, 405);
  });
});
