// API del tablero (functions/_lib/tablero*.js) con una D1 de mentira: sesión, permisos, revisiones y nada sin sesión.
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { beforeEach, describe, it } from 'node:test';

import { COOKIE as COOKIE_LUGARES, handle as lugares } from '../../../functions/_lib/geo-console.js';
import { COOKIE, handle } from '../../../functions/_lib/tablero.js';
import { FakeD1 } from './fake-d1.mjs';
import {
  conSedes, deTipo, editable, ejemplo, entorno, entrar, filas, guardar, hace, ingestar, lote, ORIGEN, pedir, ROLES,
} from './tablero_ayuda.mjs';

const LIB = new URL('../../../functions/_lib/', import.meta.url);
const continuidad = (i = 0, cambios = {}) => ({ ...editable(deTipo('continuidad')[i]), ...cambios });
const cerrada = (cambios = {}) => continuidad(0, { estado: 'cerrada', causas: ['agua'], clientesImpactados: 900, ...cambios });

let env;
beforeEach(async () => { env = await entorno(); });

describe('revisiones que solo se agregan', () => {
  it('guardar dos veces deja dos filas y una vigente', async () => {
    await conSedes(env);
    const c = await entrar(env, 'canales');
    assert.equal((await guardar(env, c, 'continuidad', continuidad())).status, 201);
    assert.equal((await guardar(env, c, 'continuidad', cerrada(), 1)).status, 201);
    const historia = filas(env, "SELECT rev, cuerpo ->> 'estado' AS estado FROM registros WHERE id = 'continuidad:DEMO-01' ORDER BY rev");
    assert.deepEqual(historia, [{ rev: 1, estado: 'abierta' }, { rev: 2, estado: 'cerrada' }]);
    assert.deepEqual(filas(env, "SELECT rev FROM vigentes WHERE id = 'continuidad:DEMO-01'"), [{ rev: 2 }]);
  });

  it('ni el código ni la base pueden cambiar o borrar una revisión', async () => {
    // Una sola excepción, con su propia prueba (tablero_cifrado.test.mjs): cifrar lo guardado, que repone el disparador en la misma transacción.
    const codigo = readdirSync(LIB).filter((f) => f.startsWith('tablero') && f !== 'tablero-cifrado-admin.js').map((f) => readFileSync(new URL(f, LIB), 'utf8')).join('\n');
    assert.match(codigo, /INSERT INTO \$\{tablaDe\(tipo\)\}/);
    assert.doesNotMatch(codigo, /\b(UPDATE|DELETE\s+FROM)\s+(registros\b|\$\{tablaDe)/i);
    await conSedes(env);
    assert.throws(() => env.TABLERO_DB.sqlite.exec("UPDATE registros SET autor = 'otro'"), /solo se agrega/);
    assert.throws(() => env.TABLERO_DB.sqlite.exec('DELETE FROM registros'), /solo se agrega/);
    assert.equal(filas(env, 'SELECT COUNT(*) AS n FROM registros')[0].n, 3);
  });
});

// Copia a mano de la tabla de permisos del diseño: L = lee, E = escribe (y lee), · = nada. No se importa del código.
const TIPOS = ['sede', 'continuidad', 'infraestructura', 'salud_personal', 'equipo_seguridad', 'entorno', 'inspeccion', 'medida', 'registro_externo', 'indicador'];
const MATRIZ = {
  //               sede contin infra salud equipo entorno inspec medida externo indicador
  lectura: /*   */ 'L    L      L     L     L      L       L      L      L      L',
  canales: /*   */ 'L    E      L     ·     ·      E       ·      L      L      ·',
  mantenimiento: ' L    ·      E     ·     ·      ·       L      L      L      ·',
  personas: /*  */ 'L    ·      ·     E     ·      ·       ·      L      L      ·',
  seguridad: /* */ 'L    L      ·     ·     E      E       ·      L      L      ·',
  gestion_riesgo: 'E    E      L     ·     ·      E       E      L      E      ·',
  seguimiento: /**/'L    L      L     L     L      L       L      E      E      E',
  externo: /*   */ '·    ·      ·     ·     ·      ·       ·      ·      E      ·',
  pedir_datos: /**/'·    ·      ·     ·     ·      ·       ·      ·      ·      ·',
  admin: /*     */ 'E    ·      ·     ·     ·      ·       ·      E      L      E',
};

describe('permisos', () => {
  it('las 200 celdas de la matriz, por la API', async () => {
    let celdas = 0;
    for (const rol of ROLES) {
      const cookie = await entrar(env, rol);
      const fila = MATRIZ[rol].trim().split(/\s+/);
      for (const [i, tipo] of TIPOS.entries()) {
        const lee = await pedir(env, `registros?tipo=${tipo}`, { cookie });
        assert.equal(lee.status, fila[i] === '·' ? 403 : 200, `${rol} lee ${tipo}`);
        // Un registro vacío: con permiso llega a la validación (400), sin permiso no pasa de la puerta (403).
        const escribe = await guardar(env, cookie, tipo, {}, 0, { demo: tipo !== 'indicador' });
        assert.equal(escribe.status, fila[i] === 'E' ? 400 : 403, `${rol} escribe ${tipo}`);
        celdas += 2;
      }
    }
    assert.equal(celdas, 200);
  });

  it('el lote, el historial y el CSV piden permiso de escritura; el documento, leer todos los tipos', async () => {
    for (const rol of ROLES) {
      const cookie = await entrar(env, rol);
      const escribe = MATRIZ[rol].trim().split(/\s+/)[3] === 'E'; // salud_personal
      assert.equal((await lote(env, cookie, 'salud_personal', [{ expectedRev: 0, registro: {} }])).status, escribe ? 400 : 403, rol);
      assert.equal((await pedir(env, 'historial?id=salud_personal:20', { cookie })).status, escribe ? 200 : 403, rol);
      assert.equal((await pedir(env, 'exportar?tipo=salud_personal', { cookie })).status, escribe ? 200 : 403, rol);
      assert.equal((await pedir(env, 'estado', { cookie })).status, ['lectura', 'seguimiento'].includes(rol) ? 200 : 403, rol);
      assert.equal((await pedir(env, 'config', { cookie })).status, rol === 'admin' ? 200 : 403, rol);
      assert.equal((await pedir(env, 'config', { method: 'POST', cookie, body: { expectedRev: 0 } })).status, rol === 'admin' ? 400 : 403, rol);
    }
  });

  it('una cuenta con dos roles suma sus permisos; un rol inventado no vale nada', async () => {
    env = await entorno({ doble: ['canales', 'personas'], raro: ['superadmin'] });
    const doble = await entrar(env, 'doble');
    assert.equal((await pedir(env, 'registros?tipo=salud_personal', { cookie: doble })).status, 200);
    assert.equal((await pedir(env, 'registros?tipo=continuidad', { cookie: doble })).status, 200);
    assert.equal((await pedir(env, 'registros?tipo=equipo_seguridad', { cookie: doble })).status, 403);
    assert.equal(await entrar(env, 'raro'), null);
  });

  it('un tipo que no existe, aunque sea un nombre propio de JavaScript, no abre nada', async () => {
    const cookie = await entrar(env, 'admin');
    for (const tipo of ['constructor', '__proto__', 'toString', '']) {
      assert.equal((await pedir(env, `registros?tipo=${tipo}`, { cookie })).status, 400, tipo);
      assert.equal((await guardar(env, cookie, tipo, {})).status, 400, tipo);
    }
  });
});

describe('escribir sin pisar a otro', () => {
  let c;
  beforeEach(async () => {
    await conSedes(env);
    c = await entrar(env, 'canales');
    await guardar(env, c, 'continuidad', continuidad(0, { nota: 'uno' }));
    await guardar(env, c, 'continuidad', cerrada({ nota: 'dos' }), 1);
  });

  it('sin expectedRev, 428; con uno viejo o uno adelantado, 409 y la versión vigente', async () => {
    assert.equal((await guardar(env, c, 'continuidad', cerrada(), undefined, { expectedRev: undefined })).status, 428);
    for (const rev of [0, 1, 3, 9]) {
      const r = await guardar(env, c, 'continuidad', cerrada({ nota: `desde ${rev}` }), rev);
      const { vigente } = await r.json();
      assert.deepEqual([r.status, vigente.rev, vigente.nota], [409, 2, 'dos'], `expectedRev ${rev}`);
    }
    assert.equal(filas(env, "SELECT COUNT(*) AS n FROM registros WHERE tipo = 'continuidad'")[0].n, 2);
  });

  it('el reintento del mismo envío responde lo guardado, sin otra fila', async () => {
    const registro = cerrada({ nota: 'tres' });
    const uno = await guardar(env, c, 'continuidad', registro, 2);
    const dos = await guardar(env, c, 'continuidad', registro, 2);
    assert.deepEqual([uno.status, dos.status], [201, 200]);
    assert.deepEqual((await dos.json()).registro, (await uno.json()).registro);
    assert.equal(filas(env, 'SELECT MAX(rev) AS n FROM registros')[0].n, 3);
  });

  it('el mismo contenido enviado por otra persona no es un reintento', async () => {
    const registro = cerrada({ nota: 'tres' });
    await guardar(env, c, 'continuidad', registro, 2);
    const otra = await entrar(env, 'gestion_riesgo');
    assert.equal((await guardar(env, otra, 'continuidad', registro, 2)).status, 409);
  });

  it('dos envíos a la vez dejan un ganador', async () => {
    const otra = await entrar(env, 'gestion_riesgo');
    const r = await Promise.all([guardar(env, c, 'continuidad', cerrada({ nota: 'A' }), 2), guardar(env, otra, 'continuidad', cerrada({ nota: 'B' }), 2)]);
    assert.deepEqual(r.map((x) => x.status).sort(), [201, 409]);
    const perdedor = await r.find((x) => x.status === 409).json();
    const ganador = await r.find((x) => x.status === 201).json();
    assert.deepEqual(perdedor.vigente, ganador.registro);
    assert.equal(filas(env, "SELECT COUNT(*) AS n FROM registros WHERE tipo = 'continuidad' AND rev = 3")[0].n, 1);
  });

  // La carrera de verdad: la otra escritura entra después de que esta leyó lo vigente y antes de que guarde.
  async function conOtraEnMedio(antes, envio) {
    const real = env.TABLERO_DB.batch.bind(env.TABLERO_DB);
    env.TABLERO_DB.batch = async (s) => {
      env.TABLERO_DB.batch = real;
      await antes();
      return real(s);
    };
    return envio();
  }

  it('si la otra escritura entra justo en medio, la base la frena y se responde con lo vigente', async () => {
    const otra = await entrar(env, 'gestion_riesgo');
    const r = await conOtraEnMedio(() => guardar(env, otra, 'continuidad', cerrada({ nota: 'ganó' }), 2), () => guardar(env, c, 'continuidad', cerrada({ nota: 'perdió' }), 2));
    assert.deepEqual([r.status, (await r.json()).vigente.nota], [409, 'ganó']);
    const mismo = cerrada({ nota: 'doble clic' });
    const d = await conOtraEnMedio(() => guardar(env, c, 'continuidad', mismo, 3), () => guardar(env, c, 'continuidad', mismo, 3));
    assert.deepEqual([d.status, (await d.json()).repetido], [200, true]);
    assert.equal(filas(env, "SELECT COUNT(*) AS n FROM registros WHERE tipo = 'continuidad'")[0].n, 4);
  });

  it('el autor y la revisión los pone el servidor', async () => {
    const r = await guardar(env, c, 'continuidad', { ...cerrada(), autor: 'gerente' }, 2);
    assert.equal(r.status, 400);
    assert.equal(filas(env, "SELECT DISTINCT autor FROM registros WHERE tipo = 'continuidad'")[0].autor, 'canales');
  });

  it('el historial dice quién y cuándo, de lo más nuevo a lo más viejo', async () => {
    const { revisiones } = await (await pedir(env, 'historial?id=continuidad:DEMO-01', { cookie: c })).json();
    assert.deepEqual(revisiones.map((x) => [x.rev, x.nota, x.autor]), [[2, 'dos', 'canales'], [1, 'uno', 'canales']]);
  });

  for (const [total, partes] of [[200, [200]], [201, [200, 1]], [401, [200, 200, 1]]]) {
    it(`un historial de ${total} cambios llega entero, sin saltar ni repetir, y dice si falta algo`, async () => {
      env.TABLERO_DB.sqlite.exec(`WITH RECURSIVE k(i) AS (SELECT 3 UNION ALL SELECT i + 1 FROM k WHERE i < ${total})
        INSERT INTO registros (demo, tipo, id, rev, corte, autor, confirmaciones, cuerpo, guardado_en)
        SELECT demo, tipo, id, i, corte, autor, 0, cuerpo, guardado_en FROM registros, k WHERE id = 'continuidad:DEMO-01' AND rev = 2`);
      const revs = [], tamanos = [];
      for (let antes = 0; antes !== null;) {
        const { revisiones, anterior, sigue } = await (await pedir(env, `historial?id=continuidad:DEMO-01${antes ? `&antes=${antes}` : ''}`, { cookie: c })).json();
        revs.push(...revisiones.map((x) => x.rev));
        tamanos.push(revisiones.length);
        assert.equal(anterior?.rev ?? 0, revs.at(-1) - 1, 'la que viene después');
        antes = sigue;
      }
      assert.deepEqual(tamanos, partes);
      assert.deepEqual(revs, Array.from({ length: total }, (_, i) => total - i));
    });
  }

  it('un «antes» que no es una revisión se rechaza', async () => {
    for (const antes of ['x', '-1', '1.5']) assert.equal((await pedir(env, `historial?id=continuidad:DEMO-01&antes=${antes}`, { cookie: c })).status, 400, antes);
  });
});

describe('modo demostración', () => {
  it('sin TABLERO_MODO, o con cualquier valor que no sea «real», rechaza lo que no diga demo: true', async () => {
    await conSedes(env);
    for (const modo of [undefined, '', 'Real', 'produccion']) {
      const e = { ...env, TABLERO_MODO: modo };
      const c = await entrar(e, 'canales');
      for (const demo of [undefined, false, 'true', 1]) {
        const r = await guardar(e, c, 'continuidad', continuidad(), 0, { demo });
        assert.equal(r.status, 409, `${modo} ${demo}`);
        assert.match((await r.json()).error, /Seguridad de la Información/);
      }
    }
    assert.equal(filas(env, "SELECT COUNT(*) AS n FROM registros WHERE tipo = 'continuidad'")[0].n, 0);
  });

  it('un código de sede real tampoco entra, aunque se marque como inventado', async () => {
    const g = await entrar(env, 'gestion_riesgo');
    const r = await guardar(env, g, 'sede', { ...editable(deTipo('sede')[2]), sede: 'AG-0117' });
    assert.equal(r.status, 400);
    assert.match((await r.json()).fallas[0].mensaje, /DEMO-/);
  });

  it('lo inventado no aparece cuando el tablero pasa a datos reales, ni al revés', async () => {
    await conSedes(env);
    await ingestar(env, 'externo', { ...ejemplo('externo'), generadoEn: hace(1) });
    const real = { ...env, TABLERO_MODO: 'real' };
    const cookie = await entrar(real, 'lectura');
    const d = await (await pedir(real, 'estado', { cookie })).json();
    assert.deepEqual([d.externo, d.interno.demo, d.interno.registros], [null, false, []]);
    const g = await entrar(real, 'gestion_riesgo');
    const sede = { ...editable(deTipo('sede')[2]), sede: 'X-1' };
    assert.equal((await guardar(real, g, 'sede', sede)).status, 409, 'demo: true en modo real');
    assert.equal((await guardar(real, g, 'sede', sede, 0, { demo: undefined })).status, 201);
    assert.equal((await (await pedir(env, 'estado', { cookie })).json()).interno.registros.length, 3);
  });
});

describe('nada sin sesión', () => {
  const RUTAS = ['me', 'logout', 'estado', 'registros', 'registros?tipo=sede', 'registros/lote', 'historial?id=sede:DEMO-01', 'exportar?tipo=sede', 'config', 'no-existe', ''];
  const METODOS = ['GET', 'POST', 'PUT', 'DELETE', 'PATCH', 'OPTIONS'];

  async function sembrar() {
    await conSedes(env);
    await ingestar(env, 'externo', { ...ejemplo('externo'), generadoEn: hace(2), CANARIO: 'CANARIO' });
    const cookie = await entrar(env, 'lectura');
    const db = env.TABLERO_DB.sqlite;
    db.exec(`INSERT INTO registros (demo, tipo, id, rev, corte, autor, confirmaciones, cuerpo, guardado_en)
      VALUES (1, 'medida', 'medida:CANARIO', 1, '2027-01-01T00:00:00Z', 'CANARIO', 0, '{"nota":"CANARIO"}', '2027-01-01T00:00:00Z');
      INSERT INTO registros_salud SELECT * FROM registros WHERE id = 'medida:CANARIO';
      INSERT INTO vigentes SELECT demo, tipo, id, rev, corte, autor, confirmaciones, cuerpo, guardado_en FROM registros WHERE id = 'medida:CANARIO';
      INSERT INTO configuracion VALUES (1, 1, '{"maxHoras":{},"peligros":[],"reglas":{"CANARIO":1}}', 'CANARIO', '2027-01-01T00:00:00Z');
      INSERT INTO auditoria (at, username, event, detail) VALUES ('2027-01-01T00:00:00Z', 'CANARIO', 'x', 'CANARIO');
      INSERT INTO intentos VALUES ('CANARIO', 1, 1);
      INSERT INTO sesiones VALUES ('CANARIO', 'CANARIO', 'CANARIO', '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z');`);
    return cookie;
  }

  const texto = async (r) => `${await r.text()} ${JSON.stringify([...r.headers])}`;

  it('cada ruta y método: sin cookie, con una inventada, vencida o de una cuenta dada de baja, 401 y ningún valor', async () => {
    const cookie = await sembrar();
    const { lectura, ...sinLectura } = JSON.parse(env.TABLERO_USERS);
    const vencida = await entrar(env, 'canales');
    env.TABLERO_DB.sqlite.exec("UPDATE sesiones SET expires_at = '2026-01-01T00:00:00Z' WHERE username = 'canales'");
    const casos = [[env, undefined], [env, 'x'.repeat(43)], [env, vencida], [{ ...env, TABLERO_USERS: JSON.stringify(sinLectura) }, cookie]];
    let n = 0;
    for (const [e, ck] of casos) {
      for (const ruta of RUTAS) {
        for (const method of METODOS) {
          const r = await pedir(e, ruta, { method, cookie: ck, body: method === 'GET' ? undefined : { tipo: 'sede', nota: 'CANARIO' } });
          assert.equal(r.status, 401, `${method} ${ruta}`);
          assert.doesNotMatch(await texto(r), /CANARIO|DEMO-0|Agencia/, `${method} ${ruta}`);
          n += 1;
        }
      }
    }
    assert.equal(n, 4 * 11 * 6);
    assert.ok(lectura);
    // La misma cookie, con la cuenta en pie, sí ve los datos: la prueba no pasa porque todo esté cerrado.
    assert.match(await (await pedir(env, 'registros?tipo=sede', { cookie })).text(), /Agencia de ejemplo 1/);
  });

  it('la ruta pública de salud dice las horas de cada documento y nada más', async () => {
    await sembrar();
    const r = await pedir(env, 'salud');
    assert.deepEqual(await r.json(), { configurado: true, horasDesdeExterno: 2, horasDesdeProspectiva: null, horasDesdePublico: null, horasDesdeTormentas: null, horasDesdeRadar: null, horasDesdeAlimentos: null, indicadoresLegibles: null });
    await env.TABLERO_DB.prepare('UPDATE publicaciones SET generado_en = ?').bind(new Date(Date.now() - 181 * 60e3).toISOString()).run();
    assert.equal((await (await pedir(env, 'salud')).json()).horasDesdeExterno, 3.02, 'a las 3 h 01 min ya se debe ver que pasó de 3 horas');
    assert.deepEqual(await (await handle(new Request(`${ORIGEN}/api/tablero/salud`), {})).json(), { configurado: false, horasDesdeExterno: null, horasDesdeProspectiva: null, horasDesdePublico: null, horasDesdeTormentas: null, horasDesdeRadar: null, horasDesdeAlimentos: null, indicadoresLegibles: null });
  });

  it('los errores con sesión tampoco repiten lo que se envió', async () => {
    const c = await (async () => { await conSedes(env); return entrar(env, 'canales'); })();
    const malos = [continuidad(0, { CANARIO: 1 }), continuidad(0, { estado: 'CANARIO' }), continuidad(0, { sede: 'CANARIO' }), continuidad(0, { corte: 'CANARIO' })];
    for (const registro of malos) {
      const r = await guardar(env, c, 'continuidad', registro);
      assert.equal(r.status, 400);
      assert.doesNotMatch(await texto(r), /CANARIO/);
    }
    const roto = await pedir(env, 'registros', { method: 'POST', cookie: c, body: '{"nota": CANARIO' });
    assert.equal(roto.status, 400);
    assert.doesNotMatch(await texto(roto), /CANARIO/);
  });

  it('si la base falla, el error no sale ni en la respuesta ni en el registro de Cloudflare', async (t) => {
    const c = await (async () => { await conSedes(env); return entrar(env, 'canales'); })();
    const dichos = [];
    t.mock.method(console, 'error', (...a) => dichos.push(a.join(' ')));
    const bueno = env.TABLERO_DB.prepare.bind(env.TABLERO_DB);
    env.TABLERO_DB.prepare = (sql) => { if (/vigentes/.test(sql)) throw new Error('D1_ERROR: near "CANARIO"'); return bueno(sql); };
    const r = await guardar(env, c, 'continuidad', continuidad());
    assert.equal(r.status, 503);
    assert.doesNotMatch(await texto(r), /CANARIO/);
    assert.deepEqual(dichos, ['tablero registros Error']);
    env.TABLERO_DB.prepare = () => { throw new Error("Your account has exceeded D1's free tier daily row write limit."); };
    assert.match((await (await pedir(env, 'me', { cookie: c })).json()).error, /19:00 de Lima/);
  });

  it('las respuestas no se guardan en el navegador', async () => {
    const cookie = await sembrar();
    for (const ruta of ['estado', 'registros?tipo=sede', 'me']) {
      assert.equal((await pedir(env, ruta, { cookie })).headers.get('Cache-Control'), 'no-store', ruta);
    }
  });
});

describe('dos consolas, dos sesiones', () => {
  it('la cookie de una no abre la otra, ni con el mismo usuario y la misma contraseña', async () => {
    assert.notEqual(COOKIE, COOKIE_LUGARES);
    env = await entorno({}, { GEO_DB: new FakeD1() });
    env.GEO_USERS = env.TABLERO_USERS;
    const cuerpo = JSON.stringify({ username: 'admin', password: 'clave-1' });
    const geo = await lugares(new Request(`${ORIGEN}/api/geo/login`, { method: 'POST', body: cuerpo, headers: { Origin: ORIGEN, 'Content-Type': 'application/json' } }), env);
    assert.equal(geo.status, 200);
    const cookieGeo = geo.headers.get('Set-Cookie').split(';')[0];
    const r = await handle(new Request(`${ORIGEN}/api/tablero/me`, { headers: { Cookie: cookieGeo } }), env);
    assert.equal(r.status, 401);
    const mia = await entrar(env, 'admin');
    const alReves = await lugares(new Request(`${ORIGEN}/api/geo/me`, { headers: { Cookie: `${COOKIE}=${mia}` } }), env);
    assert.equal(alReves.status, 401);
  });
});

describe('sesión', () => {
  it('dura 12 horas, y el ingreso y «me» dicen hasta cuándo', async (t) => {
    t.mock.timers.enable({ apis: ['Date'], now: Date.parse('2027-01-04T12:00:00Z') });
    const r = await pedir(env, 'login', { method: 'POST', body: { username: 'lectura', password: 'clave-1' } });
    const cookie = r.headers.get('Set-Cookie').match(/=([^;]+)/)[1];
    assert.equal(Date.parse((await r.json()).expiresAt), Date.parse('2027-01-05T00:00:00Z'));
    const yo = await (await pedir(env, 'me', { cookie })).json();
    assert.deepEqual([yo.usuario, yo.roles, yo.modo, yo.veTablero, yo.expiresAt], ['lectura', ['lectura'], 'demo', true, '2027-01-05T00:00:00Z']);
    t.mock.timers.tick(12 * 3600e3);
    assert.equal((await pedir(env, 'me', { cookie })).status, 401);
  });
});

describe('estado', () => {
  it('trae los tres documentos y responde 304 mientras nada cambie', async () => {
    const g = await conSedes(env);
    const externo = { ...ejemplo('externo'), generadoEn: hace(1) };
    await ingestar(env, 'externo', externo);
    const cookie = await entrar(env, 'lectura');
    const r = await pedir(env, 'estado', { cookie });
    const d = await r.json();
    assert.deepEqual(d.externo, externo);
    assert.equal(d.prospectiva, null);
    assert.equal(d.interno.registros.length, 3);
    const otra = (etag) => pedir(env, 'estado', { cookie, headers: { 'If-None-Match': etag } });
    assert.equal((await otra(r.headers.get('ETag'))).status, 304);
    await guardar(env, g, 'continuidad', continuidad());
    const nuevo = await otra(r.headers.get('ETag'));
    assert.equal(nuevo.status, 200);
    await ingestar(env, 'prospectiva', { ...ejemplo('prospectiva'), generadoEn: hace(0.5) });
    assert.equal((await otra(nuevo.headers.get('ETag'))).status, 200);
  });

  it('con la base vacía responde, y dice que no hay nada', async () => {
    const cookie = await entrar(env, 'lectura');
    const d = await (await pedir(env, 'estado', { cookie })).json();
    assert.deepEqual([d.externo, d.prospectiva, d.interno.registros, d.interno.faltantes], [null, null, [], []]);
  });
});
