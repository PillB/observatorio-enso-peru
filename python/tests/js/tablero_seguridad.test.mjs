// Ataques al tablero: otro sitio, fuerza bruta, cuerpos enormes, HTML y fórmulas en notas, Cloudflare Access, borrado
// de salud, respaldo y mudanza.
import assert from 'node:assert/strict';
import { afterEach, beforeEach, describe, it, mock } from 'node:test';

import { olvidarLlaves } from '../../../functions/_lib/tablero-access.js';
import { validarDocumento } from '../../../functions/_lib/tablero-documento.js';
import { columnas } from '../../../functions/_lib/tablero-registros.js';
import { handle } from '../../../functions/_lib/tablero.js';
import { FakeD1 } from './fake-d1.mjs';
import { conSedes, deTipo, editable, ejemplo, entorno, entrar, filas, guardar, hace, ingestar, lote, ORIGEN, pedir } from './tablero_ayuda.mjs';

let env;
beforeEach(async () => { env = await entorno(); });
afterEach(() => { mock.timers.reset(); mock.restoreAll(); });

describe('peticiones desde otro sitio', () => {
  it('con la cookie puesta, otro origen no escribe; sin origen, tampoco', async () => {
    await conSedes(env);
    const c = await entrar(env, 'canales');
    const cuerpo = { tipo: 'continuidad', demo: true, expectedRev: 0, registro: editable(deTipo('continuidad')[0]) };
    const intento = (o) => pedir(env, 'registros', { method: 'POST', cookie: c, body: cuerpo, ...o });
    assert.equal((await intento({ origen: 'https://malo.example' })).status, 403);
    assert.equal((await intento({ origen: '' })).status, 403);
    assert.equal((await intento({ headers: { 'Content-Type': 'text/plain' } })).status, 415);
    assert.equal(filas(env, "SELECT COUNT(*) AS n FROM registros WHERE tipo = 'continuidad'")[0].n, 0);
    assert.equal((await intento({})).status, 201);
  });

  it('la cookie no viaja desde otros sitios ni la lee un script', async () => {
    const r = await pedir(env, 'login', { method: 'POST', body: { username: 'canales', password: 'clave-1' } });
    assert.match(r.headers.get('Set-Cookie'), /^__Host-tablero_session=[\w-]{43}; Path=\/; HttpOnly; Secure; SameSite=Strict; Max-Age=43200$/);
    assert.equal(r.headers.get('Access-Control-Allow-Origin'), null);
  });
});

describe('fuerza bruta y tamaño', () => {
  it('ocho fallos bloquean la cuenta 15 minutos, también con la clave buena', async () => {
    mock.timers.enable({ apis: ['Date'], now: Date.parse('2027-01-04T12:00:00Z') });
    for (let i = 0; i < 8; i += 1) assert.equal((await pedir(env, 'login', { method: 'POST', body: { username: 'canales', password: `mal${i}` } })).status, 401);
    assert.equal((await pedir(env, 'login', { method: 'POST', body: { username: 'canales', password: 'clave-1' } })).status, 429);
    mock.timers.tick(15 * 60e3);
    assert.ok(await entrar(env, 'canales'));
  });

  it('un cuerpo enorme se rechaza antes de leerlo como JSON', async () => {
    const g = await conSedes(env);
    const antes = filas(env, 'SELECT COUNT(*) AS n FROM registros')[0].n;
    assert.equal((await pedir(env, 'registros', { method: 'POST', cookie: g, body: JSON.stringify({ x: 'x'.repeat(33 * 1024) }) })).status, 413);
    assert.equal((await pedir(env, 'registros/lote', { method: 'POST', cookie: g, body: JSON.stringify({ x: 'x'.repeat(769 * 1024) }) })).status, 413);
    assert.equal((await lote(env, g, 'sede', Array(501).fill({ expectedRev: 0, registro: {} }))).status, 400);
    assert.equal(filas(env, 'SELECT COUNT(*) AS n FROM registros')[0].n, antes);
  });

  it('más de 5000 filas en una hora se detiene', async () => {
    const g = await conSedes(env);
    env.TABLERO_DB.sqlite.exec("UPDATE intentos SET count = 4999 WHERE key = 'write:gestion_riesgo'");
    const uno = editable(deTipo('continuidad')[0]);
    assert.equal((await lote(env, g, 'continuidad', [{ expectedRev: 0, registro: uno }, { expectedRev: 0, registro: { ...uno, sede: 'DEMO-02' } }])).status, 429);
    assert.equal((await guardar(env, g, 'continuidad', uno)).status, 201);
  });
});

describe('contenido hostil', () => {
  it('una nota con HTML se guarda y se devuelve como texto en JSON, nunca como página', async () => {
    await conSedes(env);
    const c = await entrar(env, 'canales');
    const nota = '<img src=x onerror=alert(1)>"\'; DROP TABLE registros; --';
    assert.equal((await guardar(env, c, 'continuidad', { ...editable(deTipo('continuidad')[0]), nota })).status, 201);
    const r = await pedir(env, 'registros?tipo=continuidad', { cookie: c });
    assert.match(r.headers.get('Content-Type'), /^application\/json/);
    assert.equal(r.headers.get('X-Content-Type-Options'), 'nosniff');
    assert.equal((await r.json()).registros[0].nota, nota);
  });

  it('un enlace que no es https no entra', async () => {
    const s = await entrar(env, 'seguimiento');
    const h = editable(deTipo('registro_externo')[0]);
    for (const enlace of ['javascript:alert(1)', 'http://x.pe', ' https://x.pe']) {
      const r = await guardar(env, s, 'registro_externo', { ...h, vigenteHasta: hace(-5), enlace }, 0, { clave: 'a' });
      assert.deepEqual((await r.json()).fallas.map((f) => f.campo), ['enlace'], enlace);
    }
  });

  it('el CSV no lleva fórmulas activas, y los números negativos siguen siendo números', async () => {
    const g = await conSedes(env);
    const [s] = deTipo('sede');
    const notas = ['=1+1', '+51 999', '-ver', '@SUM(A1)', "'=ya escapada", 'normal, con "coma"'];
    for (const [i, nota] of notas.entries()) await guardar(env, g, 'sede', { ...editable(s), nota }, i + 1);
    const { revisiones } = await (await pedir(env, 'historial?id=sede:DEMO-01', { cookie: g })).json();
    assert.equal(revisiones.length, 7);
    const celdas = [];
    for (const nota of notas) {
      const e2 = await entorno();
      const g2 = await conSedes(e2);
      await guardar(e2, g2, 'sede', { ...editable(s), nota }, 1);
      const csv = await (await pedir(e2, 'exportar?tipo=sede', { cookie: g2 })).text();
      const linea = csv.split('\r\n')[1];
      assert.match(linea, /,-5\.19,-80\.63,/);
      celdas.push(linea.slice(linea.indexOf(',') + 1, linea.indexOf(',DEMO-01')));
    }
    assert.deepEqual(celdas, ["'=1+1", "'+51 999", "'-ver", "'@SUM(A1)", "''=ya escapada", '"normal, con ""coma"""']);
    assert.equal(columnas('sede')[1], 'nota');
  });

  it('las horas van en UTC y el título de su columna lo dice; las demás columnas no cambian de nombre', async () => {
    await conSedes(env);
    const c = await entrar(env, 'canales');
    const corte = hace(1);
    await guardar(env, c, 'continuidad', { ...editable(deTipo('continuidad')[0]), corte });
    const [titulos, fila] = (await (await pedir(env, 'exportar?tipo=continuidad', { cookie: c })).text()).replace('\ufeff', '').split('\r\n').map((l) => l.split(','));
    assert.deepEqual(titulos, ['corte (UTC)', 'nota', 'sede', 'estado', 'causas', 'clientesImpactados', 'cajerosSinServicio', 'reaperturaEstimada (UTC)', 'atiendeEn']);
    assert.equal(fila[0], corte);
  });
});

describe('id de otra área', () => {
  it('Canales no llega a salud por el historial, el CSV, el lote ni un tipo que no coincide con el id', async () => {
    await conSedes(env);
    const p = await entrar(env, 'personas');
    await guardar(env, p, 'salud_personal', { ...editable(deTipo('salud_personal')[0]), dotacion: 4242 });
    const c = await entrar(env, 'canales');
    for (const ruta of ['historial?id=salud_personal:20', 'exportar?tipo=salud_personal', 'registros?tipo=salud_personal', 'estado', 'registros?tipo=sede&tipo=salud_personal']) {
      assert.doesNotMatch(await (await pedir(env, ruta, { cookie: c })).text(), /4242/, ruta);
    }
    assert.equal((await pedir(env, 'historial?id=salud_personal:20', { cookie: c })).status, 403);
  });
});

// --- Cloudflare Access -------------------------------------------------------------------------------------------------

const b64u = (x) => Buffer.from(typeof x === 'string' ? x : JSON.stringify(x)).toString('base64url');
const RSA = { name: 'RSASSA-PKCS1-v1_5', modulusLength: 2048, publicExponent: new Uint8Array([1, 0, 1]), hash: 'SHA-256' };

async function firmar(par, carga, cabeza = {}) {
  const cuerpo = `${b64u({ alg: 'RS256', kid: 'k1', ...cabeza })}.${b64u(carga)}`;
  return `${cuerpo}.${Buffer.from(await crypto.subtle.sign('RSASSA-PKCS1-v1_5', par.privateKey, Buffer.from(cuerpo))).toString('base64url')}`;
}

describe('Cloudflare Access', () => {
  const ahora = () => Math.floor(Date.now() / 1000);
  const carga = (x = {}) => ({ iss: 'https://equipo-demo.cloudflareaccess.com', aud: ['aud-1'], exp: ahora() + 600, ...x });
  let bueno;
  let otro;
  let pedidos;
  beforeEach(async () => {
    olvidarLlaves();
    [bueno, otro] = await Promise.all([1, 2].map(() => crypto.subtle.generateKey(RSA, true, ['sign', 'verify'])));
    const jwk = await crypto.subtle.exportKey('jwk', bueno.publicKey);
    pedidos = [];
    mock.method(globalThis, 'fetch', async (u) => { pedidos.push(String(u)); return new Response(JSON.stringify({ keys: [{ ...jwk, kid: 'k1' }] })); });
    env = await entorno({}, { TABLERO_ACCESS_EQUIPO: 'equipo-demo', TABLERO_ACCESS_AUD: 'aud-1' });
  });
  const con = (pase, ruta = 'me') => pedir(env, ruta, { headers: pase ? { 'Cf-Access-Jwt-Assertion': pase } : {} });

  it('pase ausente, vencido, de otra aplicación, de otro equipo, de otra llave, sin firma o cambiado: 403 sin tocar la base', async () => {
    const valido = await firmar(bueno, carga());
    const [cab, , firma] = valido.split('.');
    const malos = {
      ausente: '', basura: 'a.b.c', vencido: await firmar(bueno, carga({ exp: ahora() - 1 })), 'sin vencimiento': await firmar(bueno, carga({ exp: undefined })),
      'otra aplicación': await firmar(bueno, carga({ aud: ['aud-2'] })), 'otro equipo': await firmar(bueno, carga({ iss: 'https://malo.cloudflareaccess.com' })),
      'otra llave': await firmar(otro, carga()), 'kid desconocido': await firmar(bueno, carga(), { kid: 'k9' }),
      'alg none': `${b64u({ alg: 'none', kid: 'k1' })}.${b64u(carga())}.`, 'carga cambiada': `${cab}.${b64u(carga({ exp: ahora() + 99999 }))}.${firma}`,
    };
    const viajes = env.TABLERO_DB.trips;
    for (const [nombre, pase] of Object.entries(malos)) {
      for (const ruta of ['me', 'estado', 'login']) assert.equal((await con(pase, ruta)).status, 403, `${nombre} ${ruta}`);
    }
    assert.equal(env.TABLERO_DB.trips, viajes);
    assert.equal((await con(valido)).status, 401, 'con el pase bueno llega a la sesión, que todavía falta');
    assert.deepEqual([...new Set(pedidos)], ['https://equipo-demo.cloudflareaccess.com/cdn-cgi/access/certs']);
    assert.ok(pedidos.length <= 2, `las llaves se piden una vez, no en cada solicitud: ${pedidos.length}`);
  });

  it('el robot y la salud no pasan por Access: tienen su propia puerta', async () => {
    assert.equal((await ingestar(env, 'externo', { ...ejemplo('externo'), generadoEn: hace(1) })).status, 201);
    assert.equal((await con('', 'salud')).status, 200);
  });

  it('configurado a medias, o con las llaves fuera de alcance, se cierra', async () => {
    const valido = await firmar(bueno, carga());
    env.TABLERO_ACCESS_AUD = '';
    assert.equal((await con(valido)).status, 503);
    env.TABLERO_ACCESS_AUD = 'aud-1';
    olvidarLlaves();
    globalThis.fetch.mock.mockImplementation(async () => { throw new Error('red'); });
    assert.equal((await con(valido)).status, 403);
  });
});

// --- Borrado, respaldo y mudanza -----------------------------------------------------------------------------------------

/** Como `wrangler d1 export`: el esquema y las filas en SQL. */
function volcar(db) {
  const cita = (v) => (v === null ? 'NULL' : typeof v === 'number' ? String(v) : `'${String(v).replace(/'/g, "''")}'`);
  const objetos = db.prepare("SELECT type, name, sql FROM sqlite_master WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%' ORDER BY type = 'trigger'").all();
  const inserts = objetos.filter((o) => o.type === 'table').flatMap((o) => db.prepare(`SELECT * FROM ${o.name}`).all()
    .map((f) => `INSERT INTO ${o.name} (${Object.keys(f).join(',')}) VALUES (${Object.values(f).map(cita).join(',')});`));
  return [...objetos.map((o) => `${o.sql};`), ...inserts].join('\n');
}

async function todoCargado(e) {
  await conSedes(e);
  const quien = { continuidad: 'canales', infraestructura: 'mantenimiento', salud_personal: 'personas', equipo_seguridad: 'seguridad', entorno: 'seguridad', inspeccion: 'gestion_riesgo', medida: 'seguimiento' };
  for (const [tipo, rol] of Object.entries(quien)) {
    const r = await guardar(e, await entrar(e, rol), tipo, editable(deTipo(tipo)[0]), 0, { clave: '1' });
    if (r.status !== 201) throw new Error(`${tipo}: ${await r.text()}`);
  }
}
const internoDe = async (e, h = pedir) => (await (await h(e, 'estado', { cookie: await entrar(e, 'lectura') })).json()).interno;

describe('borrado de salud, respaldo y mudanza', () => {
  it('la salud se borra a los 90 días de la hora del dato, no de cuándo se cargó; lo demás queda', async () => {
    mock.timers.enable({ apis: ['Date'], now: Date.parse('2027-04-10T12:00:00Z') });
    const p = await entrar(env, 'personas');
    const salud = (dep, corte) => guardar(env, p, 'salud_personal', { ...editable(deTipo('salud_personal')[0], corte), departamento: dep });
    // Las tres se cargan hoy: 90 días y 1 s, 90 días justos y ayer. 10 de abril − 90 días = 10 de enero.
    await salud('20', '2027-01-10T11:59:59Z');
    await salud('14', '2027-01-10T12:00:00Z');
    await salud('15', '2027-04-09T12:00:00Z');
    const g = await conSedes(env);
    await guardar(env, g, 'continuidad', editable(deTipo('continuidad')[0], '2027-01-01T12:00:00Z'));
    await ingestar(env, 'externo', { ...ejemplo('externo'), generadoEn: '2027-04-10T12:00:00Z' });
    for (const t of ['registros_salud', 'vigentes']) {
      assert.deepEqual(filas(env, `SELECT id FROM ${t} WHERE tipo = 'salud_personal' ORDER BY id`).map((f) => f.id), ['salud_personal:14', 'salud_personal:15'], t);
    }
    assert.equal(filas(env, "SELECT COUNT(*) AS n FROM registros WHERE tipo = 'continuidad'")[0].n, 1);
  });

  it('el respaldo en una base vacía da el mismo documento, y se puede seguir escribiendo', async () => {
    mock.timers.enable({ apis: ['Date'], now: Date.parse('2027-01-04T12:00:00Z') });
    await todoCargado(env);
    const antes = await internoDe(env);
    const otra = await entorno();
    otra.TABLERO_DB.sqlite.exec(volcar(env.TABLERO_DB.sqlite));
    const despues = await internoDe(otra);
    assert.deepEqual(despues, antes);
    assert.equal(antes.registros.length, 10);
    assert.deepEqual(validarDocumento(despues), []);
    assert.throws(() => otra.TABLERO_DB.sqlite.exec('DELETE FROM registros'), /solo se agrega/);
    const c = await entrar(otra, 'canales');
    assert.equal((await guardar(otra, c, 'continuidad', { ...editable(deTipo('continuidad')[0]), nota: 'después' }, 1)).status, 201);
  });

  it('funciona en otro dominio y con otra base, sin nada de la consola de lugares', async () => {
    const banco = 'https://tablero.ejemplo.internal';
    const nueva = { TABLERO_DB: new FakeD1(), TABLERO_USERS: env.TABLERO_USERS };
    const en = (ruta, o = {}) => handle(new Request(`${banco}/api/tablero/${ruta}`, { ...o, headers: { Origin: banco, 'Content-Type': 'application/json', ...o.headers } }), nueva);
    const r = await en('login', { method: 'POST', body: JSON.stringify({ username: 'gestion_riesgo', password: 'clave-1' }) });
    const Cookie = r.headers.get('Set-Cookie').split(';')[0];
    const guardarSede = await en('registros', { method: 'POST', headers: { Cookie }, body: JSON.stringify({ tipo: 'sede', demo: true, expectedRev: 0, registro: editable(deTipo('sede')[2]) }) });
    assert.equal(guardarSede.status, 201);
  });
});

describe('quinientas filas', () => {
  const muchas = (n) => Array.from({ length: n }, (_, i) => ({ expectedRev: 0, registro: { ...editable(deTipo('sede')[2]), sede: `DEMO-${1000 + i}`, nota: 'n'.repeat(500) } }));

  it('500 filas entran en una transacción de 4 sentencias; con una mala no entra ninguna', async () => {
    const g = await entrar(env, 'gestion_riesgo');
    const lotes = [];
    const real = env.TABLERO_DB.batch.bind(env.TABLERO_DB);
    env.TABLERO_DB.batch = (s) => { lotes.push(s); return real(s); };
    const conMala = muchas(500);
    conMala[499].registro.lat = 12;
    const mal = await lote(env, g, 'sede', conMala);
    assert.deepEqual([mal.status, (await mal.json()).fallas.map((f) => [f.fila, f.campo])], [400, [[499, 'lat']]]);
    assert.equal(filas(env, 'SELECT COUNT(*) AS n FROM registros')[0].n, 0);
    lotes.length = 0;
    const r = await lote(env, g, 'sede', muchas(500));
    assert.deepEqual([r.status, (await r.json()).guardadas], [201, 500]);
    assert.deepEqual(lotes.map((l) => l.length), [4]);
    // Límites de D1: 100 parámetros por consulta y 2 MB por valor.
    const mayor = Math.max(...lotes[0].flatMap((s) => s.args.map((a) => Buffer.byteLength(String(a)))));
    assert.ok(mayor < 2e6 && lotes[0].every((s) => s.args.length <= 100), `${mayor} bytes`);
    assert.equal(filas(env, 'SELECT COUNT(*) AS n FROM vigentes')[0].n, 500);
  });

  it('una fila que otro cambió detiene el lote entero y dice cuál', async () => {
    const g = await conSedes(env);
    const r = await lote(env, g, 'sede', [{ expectedRev: 0, registro: muchas(1)[0].registro }, { expectedRev: 0, registro: { ...editable(deTipo('sede')[0]), nota: 'otra' } }]);
    const d = await r.json();
    assert.deepEqual([r.status, d.conflictos.map((x) => [x.fila, x.vigente.rev])], [409, [[1, 1]]]);
    assert.equal(filas(env, 'SELECT COUNT(*) AS n FROM registros')[0].n, 3);
    const doble = await lote(env, g, 'sede', [muchas(1)[0], muchas(1)[0]]);
    assert.equal(doble.status, 400);
  });
});
