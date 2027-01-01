// «Pedir datos»: quién puede, cada cuánto, qué pasa con dos pedidos a la vez y cuándo alcanza con esperar la lectura de siempre.
// La API corre sobre una D1 de mentira y el reloj de Cloudflare es el de verdad, con un GitHub de mentira.
import assert from 'node:assert/strict';
import { beforeEach, describe, it, mock } from 'node:test';

import reloj, { actualiza } from '../../../cloudflare/reloj-tablero/worker.js';
import { situacion } from '../../../functions/_lib/tablero-actualizacion.js';
import { ejemplo, entorno, entrar, filas, ingestar, pedir } from './tablero_ayuda.mjs';

const MIN = 60e3, HORA = 60 * MIN;
const T0 = Date.parse('2026-12-29T12:01:00Z');
const z = (ms) => new Date(ms).toISOString().replace(/\.\d{3}Z$/, 'Z');
const corrida = (haceMin, { id = 1, status = 'completed', event = 'workflow_dispatch', ahora = T0 } = {}) => ({ id, created_at: z(ahora - haceMin * MIN), status, event });

// --- El reloj ---------------------------------------------------------------------------------------------------------

/** Lo que decide el reloj con un documento de hace `leido` minutos (null: nunca llegó) y esas corridas. */
async function decide({ leido = 30, corridas = [corrida(35)], ahora = T0, activo = 'si', estados = {}, despues = null } = {}) {
  const posts = [];
  const fetch = async (url, { method = 'GET', headers, body } = {}) => {
    assert.match(url, /^https:\/\/api\.github\.com\/repos\/PillB\/observatorio-enso-peru\/actions\/workflows\/tablero\.yml\//);
    assert.equal(headers.Authorization, 'Bearer t0k');
    if (method === 'POST') {
      posts.push(body);
      if (estados.post === 'cortado') throw new TypeError('red');
      return new Response(null, { status: estados.post ?? 204 });
    }
    const tras = posts.length > 0; // la segunda mirada, después de pedir
    return Response.json({ workflow_runs: tras && despues ? despues : corridas }, { status: (tras ? estados.otra : estados.lista) ?? 200 });
  };
  const r = await actualiza({ ACTIVO: activo, GITHUB_TOKEN: 't0k' }, leido === null ? 0 : ahora - leido * MIN, fetch, ahora, async () => {});
  return { ...r, en: r.hacia && Math.round((r.hacia - ahora) / MIN), posts };
}

describe('el reloj: pedir, avisar que ya va o esperar la de siempre', () => {
  it('lejos de la de siempre pide una corrida de main', async () => {
    const r = await decide();
    assert.deepEqual([r.estado, r.en, r.posts], ['pedida', 5, ['{"ref":"main"}']]);
  });

  it('con una lectura en camino no pide otra, y dice cuándo debería llegar', async () => {
    for (const [status, en] of [['queued', 5], ['in_progress', 3], ['pending', 5], ['waiting', 5]]) { // en cola le falta la lectura entera
      const r = await decide({ corridas: [corrida(2, { status }), corrida(60)] });
      assert.deepEqual([r.estado, r.en, r.posts], ['en-curso', en, []], status);
    }
  });

  it('la que tarda más de lo previsto no promete una hora que ya pasó', async () => {
    assert.equal((await decide({ corridas: [corrida(17, { status: 'queued' })] })).en, 5);
    assert.equal((await decide({ corridas: [corrida(17, { status: 'in_progress' })] })).en, 2);
  });

  it('una sin terminar cuenta desde un minuto antes de los 45: pregunta si le toca al arrancar, no al crearse', async () => {
    const con = async (leido, hace) => (await decide({ leido, corridas: [corrida(hace, { status: 'in_progress', event: 'schedule' })] })).estado;
    assert.deepEqual([await con(43.9, 0.2), await con(44, 0.2), await con(45.2, 0.4)], ['pedida', 'en-curso', 'en-curso']);
  });

  it('una de siempre en cola cuenta desde los 30 minutos: cuando arranque puede tocarle leer, y serían dos', async () => {
    const con = async (leido, status) => (await decide({ leido, corridas: [corrida(2, { status, event: 'schedule' })] })).estado;
    assert.deepEqual([await con(29.9, 'queued'), await con(30, 'queued'), await con(30, 'pending'), await con(30, 'in_progress')], ['pedida', 'en-curso', 'en-curso', 'pedida']);
  });

  it('la encuentra aunque no sea la más nueva', async () => {
    assert.equal((await decide({ corridas: [corrida(1), corrida(3, { status: 'in_progress' })] })).estado, 'en-curso');
  });

  it('una atascada de más de 3 horas, o un turno que se va a saltar, no cuentan', async () => {
    assert.equal((await decide({ corridas: [corrida(181, { status: 'queued' })] })).estado, 'pedida');
    // Documento de hace 30 minutos: tablero-turno.cjs salta los turnos de GitHub y de n8n hasta los 45.
    assert.equal((await decide({ corridas: [corrida(1, { status: 'in_progress', event: 'schedule' })] })).estado, 'pedida');
    assert.equal((await decide({ leido: 50, corridas: [corrida(1, { status: 'in_progress', event: 'schedule' })] })).estado, 'en-curso');
  });

  it('si la de siempre empieza en 15 minutos o menos, no pide nada y da su hora', async () => {
    // Son las 12:01 y el reloj despierta a las 12:15. Pide si el documento pasa de 75 minutos: a las 12:15 los pasa el de las 10:59.
    const r = await decide({ leido: 62, corridas: [corrida(65)] });
    assert.deepEqual([r.estado, r.en, r.posts], ['programada', 19, []]);
    // El de las 11:01 los cumple a las 12:16: le toca a las 12:30, y eso ya es lejos.
    assert.equal((await decide({ leido: 60, corridas: [corrida(65)] })).estado, 'pedida');
  });

  it('no promete el turno que la hora redondeada hace saltar', async () => {
    // A las 12:15 el documento tendría 75 minutos y 10 segundos: la API dice 1,25 horas y el reloj no pide hasta las 12:30.
    assert.equal((await decide({ leido: 61 + 10 / 60, corridas: [corrida(65)] })).estado, 'pedida');
    assert.equal((await decide({ leido: 61.3, corridas: [corrida(65)] })).estado, 'programada', 'con 75 minutos y 18 segundos ya dice 1,26');
  });

  it('el borde: faltan 15 minutos justos espera; 16, pide', async () => {
    // Documento de las 11:05 y corrida de las 11:02: su turno es a las 12:30.
    const en = (hora) => { const ahora = Date.parse(`2026-12-29T${hora}:00Z`); return decide({ ahora, leido: (ahora - Date.parse('2026-12-29T11:05:00Z')) / MIN, corridas: [{ ...corrida(0), created_at: '2026-12-29T11:02:00Z' }] }); };
    assert.deepEqual([(await en('12:14')).estado, (await en('12:15')).estado], ['pedida', 'programada']);
  });

  it('no promete un turno que ya pasó y no trajo nada: si el reloj no despierta, el pedido sale', async () => {
    // Desde hace horas debería haber pedido una.
    assert.equal((await decide({ leido: 300, corridas: [corrida(305)] })).estado, 'pedida');
    assert.equal((await decide({ leido: null, corridas: [] })).estado, 'pedida');
  });

  it('en el minuto del turno todavía espera; dos minutos después, pide', async () => {
    const en = (hora) => { const ahora = Date.parse(`2026-12-29T${hora}Z`); return decide({ ahora, leido: (ahora - Date.parse('2026-12-29T10:50:00Z')) / MIN, corridas: [{ ...corrida(0), created_at: '2026-12-29T10:47:00Z' }] }); };
    assert.deepEqual([(await en('12:16:00')).estado, (await en('12:17:00')).estado], ['programada', 'pedida']);
  });

  it('cuenta con n8n solo si está pidiendo, y no con el turno que se va a saltar', async () => {
    const n8n = (haceMin) => corrida(haceMin, { event: 'repository_dispatch' });
    const con = (leido, corridas) => decide({ leido, corridas }); // 12:01: n8n pide a las 12:07
    const r = await con(49, [n8n(54)]);
    assert.deepEqual([r.estado, r.en], ['programada', 11]);
    assert.equal((await con(49, [corrida(54)])).estado, 'pedida', 'sin n8n');
    assert.equal((await con(49, [corrida(54), n8n(121)])).estado, 'pedida', 'n8n callado hace dos horas');
    assert.equal((await con(20, [corrida(25), n8n(54)])).estado, 'pedida', 'a las 12:07 el documento tendría 26 minutos: se salta');
  });

  it('apagado no pregunta ni pide', async () => {
    const r = await decide({ activo: 'no', estados: { lista: 500 } });
    assert.deepEqual([r.estado, r.hacia, r.posts], ['apagado', null, []]);
  });

  it('si GitHub falla, falla: nunca dice que pidió', async () => {
    await assert.rejects(decide({ estados: { lista: 401 } }), /HTTP 401/);
    await assert.rejects(decide({ estados: { post: 422 } }), /HTTP 422/);
  });

  it('si se pierde la respuesta de GitHub, busca la corrida; y si no la ve, dice que no se sabe', async () => {
    const mudo = mock.method(console, 'error', () => {});
    try {
      const antes = [corrida(35)], nueva = corrida(0, { id: 2, status: 'queued' });
      for (const post of ['cortado', 502]) {
        assert.equal((await decide({ corridas: antes, despues: [nueva, ...antes], estados: { post } })).estado, 'pedida', String(post));
        for (const caso of [{}, { despues: [{ ...nueva, event: 'schedule' }, ...antes] }, { estados: { otra: 500 } }]) {
          const r = await decide({ corridas: antes, ...caso, estados: { post, ...caso.estados } });
          assert.deepEqual([r.estado, r.hacia, r.posts.length], ['incierta', null, 1]);
        }
      }
    } finally { mudo.mock.restore(); }
  });

  it('desde el sitio solo se le puede pedir eso, y el error no cuenta el porqué', async () => {
    const pide = (ruta, init) => reloj.fetch(new Request(`https://reloj${ruta}`, init), { ACTIVO: 'si', GITHUB_TOKEN: 't0k' });
    assert.equal((await pide('/actualiza')).status, 404);
    assert.equal((await pide('/otra', { method: 'POST', body: '{"leido":0}' })).status, 404);
    assert.equal((await pide('/actualiza', { method: 'POST', body: '{}' })).status, 400);
    assert.equal((await pide('/actualiza', { method: 'POST', body: 'no es json' })).status, 400);
    const [red, registro] = [mock.method(globalThis, 'fetch', async () => new Response(null, { status: 403 })), mock.method(console, 'error', () => {})];
    try {
      const r = await pide('/actualiza', { method: 'POST', body: '{"leido":0}' });
      assert.deepEqual([r.status, await r.json()], [502, { estado: 'fallo', hacia: null }]);
      assert.match(registro.mock.calls[0].arguments[0], /api\.github\.com respondió HTTP 403/);
    } finally { red.mock.restore(); registro.mock.restore(); }
  });
});

// --- La API ------------------------------------------------------------------------------------------------------------

/** Retiene las primeras `n` lecturas de los pedidos hasta que estén todas: así las `n` deciden con lo mismo, el peor caso de una carrera. */
function juntaLecturas(db, n) {
  const prepara = db.prepare.bind(db);
  let faltan = n, suelta;
  const juntas = new Promise((ok) => { suelta = ok; });
  db.prepare = (sql) => {
    const q = prepara(sql);
    if (!/^SELECT n, usuario/.test(sql) || faltan <= 0) return q;
    const all = q.all.bind(q);
    q.all = async () => { const r = await all(); faltan -= 1; if (!faltan) suelta(); await juntas; return r; };
    return q;
  };
}

describe('la API: quién puede y cada cuánto', () => {
  let env, ana, beto, llamadas, responde;

  beforeEach(async () => {
    mock.timers.enable({ apis: ['Date'], now: T0 });
    llamadas = [];
    responde = async () => Response.json({ estado: 'pedida', hacia: Date.now() + 5 * MIN });
    env = await entorno({ ana: ['lectura', 'pedir_datos'], beto: ['lectura', 'pedir_datos'], caro: ['lectura', 'pedir_datos'] }, { RELOJ: { fetch: async (url, init) => { llamadas.push([url, JSON.parse(init.body)]); return responde(); } } });
    [ana, beto] = [await entrar(env, 'ana'), await entrar(env, 'beto')];
  });
  const alFinal = (f) => async () => { try { await f(); } finally { mock.timers.reset(); } };
  const prueba = (nombre, f) => it(nombre, alFinal(f));
  const pasa = (ms) => mock.timers.setTime(Date.now() + ms);
  /** Las sesiones duran 12 horas: quien vuelve al otro turno entra otra vez. */
  const pideCon = async (cookie) => (await pedir(env, 'actualizacion', { method: 'POST', cookie, body: {} })).json();
  const mira = async (cookie) => (await pedir(env, 'actualizacion', { cookie })).json();
  const llega = (haceMin = 0) => ingestar(env, 'externo', { ...ejemplo('externo'), demo: false, generadoEn: z(Date.now() - haceMin * MIN) });

  prueba('pide una, dice cuándo llega y lo deja anotado con su cuenta', async () => {
    await llega(40);
    assert.deepEqual(await mira(ana), { estado: 'lista', hacia: null, desde: null, datosDe: z(T0 - 40 * MIN) });
    assert.deepEqual(await pideCon(ana), { estado: 'pedida', hacia: z(T0 + 5 * MIN), desde: null, datosDe: z(T0 - 40 * MIN) });
    assert.deepEqual(llamadas, [['https://reloj/actualiza', { leido: T0 - 40 * MIN }]]);
    assert.deepEqual(filas(env, "SELECT username, item_id FROM auditoria WHERE event = 'pide-datos'"), [{ username: 'ana', item_id: 'pedida' }]);
  });

  prueba('sin el permiso, 403; sin sesión, 401; y el permiso solo no abre nada más', async () => {
    for (const rol of ['lectura', 'admin', 'pedir_datos']) { // pedir_datos sin pantallas tampoco: se pide desde ellas
      const cookie = await entrar(env, rol);
      for (const method of ['GET', 'POST']) assert.equal((await pedir(env, 'actualizacion', { method, cookie, body: method === 'POST' ? {} : undefined })).status, 403, `${rol} ${method}`);
    }
    assert.equal((await pedir(env, 'actualizacion', { method: 'POST', body: {} })).status, 401);
    assert.equal((await pedir(env, 'actualizacion', { method: 'POST', cookie: ana, body: {}, origen: 'https://otro.example' })).status, 403);
    assert.equal(llamadas.length, 0);
  });

  prueba('el botón se ofrece solo con el permiso y con el sitio conectado al reloj', async () => {
    const acceso = async (cookie, e = env) => (await (await pedir(e, 'estado', { cookie })).json()).acceso.pideDatos;
    assert.equal(await acceso(ana), true);
    assert.equal(await acceso(await entrar(env, 'lectura')), undefined);
    const sin = { ...env, RELOJ: undefined };
    assert.equal(await acceso(ana, sin), undefined);
    assert.equal((await pedir(sin, 'actualizacion', { method: 'POST', cookie: ana, body: {} })).status, 503);
    assert.equal(filas(env, 'SELECT * FROM actualizaciones').length, 0);
  });

  prueba('veinte pedidos a la vez, de tres cuentas, hacen una sola llamada', async () => {
    const caro = await entrar(env, 'caro');
    juntaLecturas(env.TABLERO_DB, 20);
    const estados = (await Promise.all(Array.from({ length: 20 }, (_, i) => pideCon([ana, beto, caro][i % 3])))).map((r) => r.estado).sort();
    assert.equal(llamadas.length, 1);
    assert.deepEqual(estados, [...Array(19).fill('en-curso'), 'pedida']);
  });

  prueba('mientras va en camino, a los demás se les dice cuándo llega, sin decir quién la pidió', async () => {
    await pideCon(ana);
    pasa(2 * MIN);
    const r = await pideCon(beto);
    assert.deepEqual(r, { estado: 'en-curso', hacia: z(T0 + 5 * MIN), desde: null, datosDe: null });
    assert.equal(llamadas.length, 1);
  });

  prueba('entre todos, una cada media hora: a los 29:59 no, a los 30:00 sí', async () => {
    await pideCon(ana);
    pasa(5 * MIN);
    await llega();
    pasa(24 * MIN + 59e3);
    assert.deepEqual(await pideCon(beto), { estado: 'espera', motivo: 'todos', hacia: null, desde: z(T0 + 30 * MIN), datosDe: z(T0 + 5 * MIN) });
    pasa(1e3);
    assert.equal((await pideCon(beto)).estado, 'pedida');
    assert.equal(llamadas.length, 2);
  });

  prueba('cada cuenta, una en 12 horas: a las 11:59:59 no, a las 12:00:00 sí', async () => {
    await pideCon(ana);
    pasa(12 * HORA - 1e3);
    const cookie = await entrar(env, 'ana');
    assert.deepEqual(await mira(cookie), { estado: 'espera', motivo: 'persona', hacia: null, desde: z(T0 + 12 * HORA), datosDe: null });
    assert.equal((await pideCon(cookie)).estado, 'espera');
    pasa(1e3);
    assert.equal((await pideCon(cookie)).estado, 'pedida');
  });

  prueba('esperar la de siempre, o que ya haya una, no gasta el turno ni vuelve a preguntar a GitHub', async () => {
    for (const estado of ['programada', 'en-curso']) {
      const [desde, antes] = [Date.now(), llamadas.length];
      responde = async () => Response.json({ estado, hacia: desde + 10 * MIN });
      assert.equal((await pideCon(ana)).estado, estado);
      pasa(9 * MIN);
      assert.deepEqual([(await pideCon(ana)).estado, (await pideCon(beto)).estado], [estado, estado]);
      assert.equal(llamadas.length, antes + 1);
      pasa(MIN); // llegó la hora y no llegó el documento: se vuelve a preguntar
      responde = async () => Response.json({ estado: 'programada', hacia: Date.now() + MIN });
      assert.equal((await pideCon(ana)).estado, 'programada');
      assert.equal(llamadas.length, antes + 2);
      pasa(2 * MIN);
    }
    responde = async () => Response.json({ estado: 'pedida', hacia: Date.now() + 5 * MIN });
    assert.equal((await pideCon(ana)).estado, 'pedida', 'su turno seguía entero');
  });

  prueba('si llega el documento antes de lo previsto, ya no dice que hay que esperarlo', async () => {
    responde = async () => Response.json({ estado: 'programada', hacia: Date.now() + 18 * MIN });
    await pideCon(ana);
    pasa(4 * MIN);
    await llega();
    assert.equal((await mira(ana)).estado, 'lista');
  });

  prueba('si el pedido no sale, no se gasta el turno, y no se insiste por dos minutos', async () => {
    const mudo = mock.method(console, 'error', () => {});
    const malas = [async () => new Response('{"estado":"fallo"}', { status: 502 }), async () => new Response(null, { status: 404 }), async () => Response.json({ estado: 'apagado', hacia: null })];
    for (const [i, mala] of malas.entries()) {
      responde = mala;
      assert.equal((await pideCon(ana)).estado, i === 2 ? 'apagado' : 'fallo', String(i));
      const r = await pideCon(beto);
      assert.deepEqual([r.estado, r.motivo, r.desde], ['espera', 'fallo', z(Date.now() + 2 * MIN)]);
      assert.equal(llamadas.length, i + 1);
      pasa(2 * MIN);
    }
    responde = async () => Response.json({ estado: 'pedida', hacia: Date.now() + 5 * MIN });
    assert.equal((await pideCon(ana)).estado, 'pedida');
    mudo.mock.restore();
  });

  prueba('si no se sabe si salió, cuenta para los dos topes: una respuesta perdida no da otro pedido', async () => {
    const mudo = mock.method(console, 'error', () => {});
    const raras = [async () => Response.json({ estado: 'incierta', hacia: null }), async () => { throw new TypeError('red'); }, async () => new Response('<h1>'), async () => new Response('error 1101', { status: 500 }),
      async () => Response.json({ estado: 'otra' }), async () => Response.json({ estado: 'pedida' })];
    for (const [i, rara] of raras.entries()) {
      responde = rara;
      const desde = Date.now(), [una, otra] = [await entrar(env, 'ana'), await entrar(env, 'beto')];
      assert.equal((await pideCon(una)).estado, 'incierta', String(i));
      pasa(2 * MIN);
      assert.deepEqual([(await pideCon(una)).motivo, (await pideCon(otra)).motivo], ['persona', 'todos']);
      pasa(28 * MIN);
      assert.deepEqual([(await mira(otra)).estado, (await mira(una)).desde], ['lista', z(desde + 12 * HORA)]);
      assert.equal(llamadas.length, i + 1);
      pasa(12 * HORA);
    }
    mudo.mock.restore();
  });

  prueba('en una base de antes, sin la tabla de los pedidos, ver y pedir funcionan, y la limpieza también', async () => {
    const quita = () => env.TABLERO_DB.sqlite.exec('DROP TABLE actualizaciones');
    quita();
    assert.equal((await mira(ana)).estado, 'lista');
    quita();
    assert.equal((await pideCon(ana)).estado, 'pedida');
    assert.equal(llamadas.length, 1);
    quita();
    const errores = mock.method(console, 'error', () => {});
    await llega();
    assert.equal(errores.mock.callCount(), 0);
    errores.mock.restore();
  });

  prueba('una lectura que no llega deja de anunciarse a los 15 minutos, y sigue contando para la media hora', async () => {
    await pideCon(ana);
    pasa(15 * MIN);
    const r = await mira(beto);
    assert.deepEqual([r.estado, r.motivo], ['espera', 'todos']);
  });

  prueba('si el servidor se corta después de reservar, cuenta como pedido: cortar a tiempo no da otro turno', async () => {
    responde = () => new Promise(() => {}); // nunca vuelve
    pideCon(ana);
    await new Promise((ok) => { setTimeout(ok, 100); });
    assert.equal(filas(env, 'SELECT estado FROM actualizaciones')[0].estado, 'reservada');
    assert.equal((await mira(beto)).estado, 'en-curso');
    pasa(MIN);
    assert.equal((await mira(beto)).motivo, 'todos', 'pudo haber salido');
    pasa(29 * MIN);
    assert.deepEqual([(await mira(beto)).estado, (await mira(ana)).motivo], ['lista', 'persona']);
  });

  prueba('quién pidió y cuándo se borra al día, aunque nadie vuelva a pedir', async () => {
    const quedan = () => filas(env, 'SELECT usuario FROM actualizaciones').length;
    await pideCon(ana);
    pasa(24 * HORA);
    await llega(); // lo mueve el envío de cada hora
    assert.equal(quedan(), 1);
    pasa(1e3);
    await llega();
    assert.equal(quedan(), 0);
    assert.equal((await pideCon(await entrar(env, 'beto'))).estado, 'pedida', 'con la tabla vacía se sigue pudiendo');
  });

  prueba('quitar el permiso vale en el momento, con la misma sesión', async () => {
    env.TABLERO_USERS = env.TABLERO_USERS.replaceAll(',"pedir_datos"]', ']');
    assert.equal((await pedir(env, 'actualizacion', { cookie: ana })).status, 403);
  });

  it('el mismo tope en cualquier orden: nunca dos en media hora, ni dos de una cuenta en 12 horas', () => {
    // Un día inventado, con semilla fija: 3 cuentas insisten a cada minuto y el reloj responde cualquier cosa.
    let semilla = 7;
    const azar = () => { semilla = (semilla * 16807) % 2147483647; return semilla / 2147483647; };
    const hechas = [], pedidas = [];
    for (let t = 0; t < 48 * HORA; t += MIN) {
      for (const u of ['a', 'b', 'c']) {
        if (situacion(hechas, 0, u, T0 + t).estado !== 'lista') continue;
        const estado = ['pedida', 'fallo', 'programada'][Math.floor(azar() * 3)];
        hechas.unshift({ usuario: u, en: T0 + t, estado, hacia: T0 + t + 5 * MIN, hasta: T0 + t + 5 * MIN, antes: 0 });
        if (estado === 'pedida') pedidas.push([u, t]);
      }
    }
    assert.equal(pedidas.length > 6, true, String(pedidas.length));
    for (const [i, [u, t]] of pedidas.entries()) {
      if (i) assert.ok(t - pedidas[i - 1][1] >= 30 * MIN);
      const otra = pedidas.slice(0, i).findLast(([v]) => v === u);
      if (otra) assert.ok(t - otra[1] >= 12 * HORA);
    }
  });
});
