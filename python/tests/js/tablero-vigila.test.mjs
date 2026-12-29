// Vigilancia de las 3 horas (.github/scripts/tablero-vigila.cjs) con un `github` y un `fetch` de mentira.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { test } from 'node:test';

const { run, salud: lee, PERMISO_VENCE } = createRequire(import.meta.url)('../../../.github/scripts/tablero-vigila.cjs');
const context = { repo: { owner: 'o', repo: 'r' } };
const AHORA = Date.parse('2026-12-25T03:00:00Z');
const conModelos = (gfs, ec, comprobacion = { hasta: '2026-12-23' }) =>
  Response.json({ ambiente: [{ fuente: 'GFS', corrida: gfs }, { fuente: 'IFS', corrida: ec }], comprobacion });

function mundo(respuesta, issues = [], documento = conModelos('2026-12-25T00:00:00Z', '2026-12-25T00:00:00Z')) {
  const hechos = [], pedidos = [], dichos = [];
  let radar = Response.json({ ultimas: {} });
  const github = { rest: { issues: {
    listForRepo: async () => ({ data: issues.filter((i) => i.state !== 'closed') }),
    create: async (p) => { hechos.push('abre'); issues.push({ number: 7, body: p.body, labels: p.labels }); },
    createComment: async (p) => { hechos.push('comenta'); dichos.push(p.body); },
    update: async (p) => { hechos.push(p.state); issues.find((i) => i.number === p.issue_number).state = p.state; },
  } } };
  const fetch = async (url) => {
    pedidos.push(url);
    const r = url.endsWith('/tormentas') ? documento : url.endsWith('/radar') ? radar : respuesta;
    if (r instanceof Error) throw r;
    return r;
  };
  const mira = (env = { SITE_URL: 'https://t.test' }, ahora = AHORA, delRadar = radar) => (radar = delRadar) && run({ github, context, core: { info() {} }, fetch, env, ahora });
  return { mira, hechos, pedidos, dichos, issues };
}
const salud = (horas, configurado = true) => Response.json({ configurado, horasDesdeExterno: horas, horasDesdeProspectiva: null, horasDesdeTormentas: 0.2 });

test('3 h 00 no avisa y 3 h 01 sí', async () => {
  const justo = mundo(salud(3)), pasado = mundo(salud(3 + 1 / 60));
  await justo.mira();
  await pasado.mira();
  assert.deepEqual([justo.hechos, pasado.hechos], [[], ['abre']]);
  assert.equal(justo.pedidos[0], 'https://t.test/api/tablero/salud');
  assert.deepEqual(pasado.issues[0].labels, ['incidente-datos']);
});

test('no abre dos veces y se cierra sola al volver', async () => {
  const issues = [];
  await mundo(salud(5), issues).mira();
  const otra = mundo(salud(6), issues);
  await otra.mira();
  assert.deepEqual(otra.hechos, []);
  const vuelve = mundo(salud(0.2), issues);
  await vuelve.mira();
  assert.deepEqual(vuelve.hechos, ['comenta', 'closed']);
});

test('la base avisa pasados los 350 MB, y sin el dato ni abre ni cierra', async () => {
  const con = async (BASE_MB, issues = []) => { const m = mundo(salud(0.2), issues); await m.mira({ SITE_URL: 'https://t.test', BASE_MB }); return m; };
  for (const [mb, hechos] of [['350', []], ['350.1', ['abre']], ['', []], [undefined, []], ['0', []]]) assert.deepEqual((await con(mb)).hechos, hechos, String(mb));
  const issues = [];
  await con('412.7', issues);
  assert.match(issues[0].body, /ocupa 413 MB de 500/);
  for (const mb of ['', undefined, '500']) assert.deepEqual((await con(mb, issues)).hechos, [], String(mb));
  assert.deepEqual((await con('120', issues)).hechos, ['comenta', 'closed']);
});

test('el permiso del reloj de respaldo avisa 14 días antes y se cierra al renovarlo', async () => {
  // Vence el 28 de marzo de 2027: 14 días antes justos es el 14 a las 00:00Z.
  const el = async (cuando, issues = []) => { const m = mundo(salud(0.2), issues, new Error('sin tormentas')); await m.mira({ SITE_URL: 'https://t.test' }, Date.parse(cuando)); return [m.hechos, issues]; };
  assert.deepEqual((await el('2027-03-14T00:00:00Z'))[0], []);
  const [abre, issues] = await el('2027-03-14T00:00:01Z');
  assert.deepEqual([abre, /vence el 2027-03-28\./.test(issues[0].body)], [['abre'], true]);
  assert.deepEqual((await el('2027-03-20T00:00:00Z', issues))[0], [], 'no abre dos veces');
  assert.match((await el('2027-03-29T00:00:00Z'))[1][0].body, /venció el 2027-03-28/);
  assert.deepEqual((await el('2027-01-05T00:00:00Z', issues))[0], ['comenta', 'closed']);
  const doc = readFileSync(new URL('../../../docs/tablero/reloj-respaldo.md', import.meta.url), 'utf8');
  const [, dia, mes, anio] = doc.match(/permiso de GitHub vence el (\d+) de (\S+) de (\d{4})/);
  assert.equal(`${anio}-${{ enero: '01', febrero: '02', marzo: '03', abril: '04', junio: '06', septiembre: '09', diciembre: '12' }[mes]}-${dia.padStart(2, '0')}`, PERMISO_VENCE);
});

test('no toca los issues de otras vigilancias', async () => {
  const m = mundo(salud(0.2), [{ number: 1, body: '<!-- enso-fp:site-stale -->' }]);
  await m.mira();
  assert.deepEqual(m.hechos, []);
});

test('configurado y sin ningún documento avisa; sin configurar no', async () => {
  const nunca = mundo(salud(null)), apagado = mundo(salud(null, false)), sinSitio = mundo(salud(9));
  await nunca.mira();
  await apagado.mira();
  await sinSitio.mira({});
  assert.deepEqual([nunca.hechos, apagado.hechos, sinSitio.hechos], [['abre'], [], []]);
});

test('una API caída o una página que no es la API avisan', async () => {
  for (const r of [new Error('red'), new Response('x', { status: 500 }), new Response('<html>'), Response.json({ ok: true })]) {
    const m = mundo(r);
    await m.mira();
    assert.deepEqual(m.hechos, ['abre']);
  }
});

test('si solo falla el envío de la parte pública, tiene su aviso; recién publicado el sitio, no', async () => {
  const con = (publico, horas = 0.2, issues = []) => mundo(Response.json({ configurado: true, horasDesdeExterno: horas, horasDesdePublico: publico, horasDesdeTormentas: 0.2 }), issues);
  const issues = [], calla = con(3.02, 0.2, issues);
  await calla.mira();
  assert.deepEqual(calla.hechos, ['abre']);
  assert.match(issues[0].body, /^Las páginas públicas no reciben datos nuevos hace 3\.0 horas[^]*publico-callado/);
  // En el límite, sin el primer envío, y con un sitio publicado antes de que ``salud`` lo contara.
  for (const horas of [3, null, undefined]) {
    const m = con(horas);
    await m.mira();
    assert.deepEqual(m.hechos, [], String(horas));
  }
  const nada = con(9, 9, issues), vuelve = con(0.2, 0.2, issues);
  await nada.mira();
  assert.deepEqual([nada.hechos, issues[0].state], [['abre'], undefined], 'si no llega nada, basta el aviso del tablero');
  issues.length = 1;
  await vuelve.mira();
  assert.deepEqual(vuelve.dichos, ['Las páginas públicas volvieron a recibir datos. Se cierra automáticamente.']);
});

const conTormentas = (tormentas, horas = 0.2) => Response.json({ configurado: true, horasDesdeExterno: horas, horasDesdeTormentas: tormentas });

test('las tormentas tienen su propio issue: se abre a las 24 h, porque la computadora duerme, y se cierra sin tocar el del tablero', async () => {
  const justo = mundo(conTormentas(24)), issues = [];
  await justo.mira();
  assert.deepEqual(justo.hechos, []);
  await mundo(conTormentas(24.02, 9), issues).mira();
  assert.deepEqual(issues.map((i) => i.body.match(/enso-fp:([a-z-]+)/)[1]), ['tablero-callado', 'tormentas-calladas']);
  issues.forEach((i, n) => { i.number = n + 1; });
  const vuelve = mundo(conTormentas(0.1, 9), issues);
  await vuelve.mira();
  assert.deepEqual(issues.map((i) => i.state), [undefined, 'closed']);
});

test('el radar tiene el suyo: puede callarse solo, y una variable dice que fue a propósito', async () => {
  const con = (radar) => Response.json({ configurado: true, horasDesdeExterno: 0.2, horasDesdeTormentas: 0.2, horasDesdeRadar: radar }), issues = [];
  for (const horas of [null, undefined, 24]) await mundo(con(horas), issues).mira();
  assert.deepEqual(issues, []);
  await mundo(con(24.02), issues).mira({ SITE_URL: 'https://t.test', RADAR: 'no' });
  assert.deepEqual(issues, []);
  await mundo(con(24.02), issues).mira();
  assert.match(issues[0].body, /^No llega un pronóstico de radar hace 24\.0 horas [^]*enso-fp:radar-callado/);
  assert.equal(issues.length, 1);
  const detenido = mundo(con(30), [{ number: 7, body: issues[0].body }]);
  await detenido.mira({ SITE_URL: 'https://t.test', RADAR: 'no' });
  assert.deepEqual(detenido.dichos, ['Alguien detuvo el pronóstico de radar a propósito (variable `RADAR=no`). Se cierra automáticamente.']);
});

test('si se calla uno solo de los dos radares también avisa, y dice cuál', async () => {
  const s = Response.json({ configurado: true, horasDesdeExterno: 0.2, horasDesdeTormentas: 0.2, horasDesdeRadar: 0.1 }), issues = [];
  const con = (LIM) => {
    const m = mundo(s.clone(), issues);
    return { ...m, mira: (env) => m.mira(env, AHORA, Response.json({ ultimas: { PIU: '2026-12-25T02:50:00Z', LIM } })) };
  };
  await con('2026-12-24T03:00:00Z').mira();
  assert.equal(issues.length, 0, '24 horas justas');
  await con('2026-12-24T02:50:00Z').mira({ SITE_URL: 'https://t.test', RADAR: 'no' });
  assert.equal(issues.length, 0, 'detenido a propósito');
  await con('2026-12-24T02:50:00Z').mira();
  assert.match(issues[0].body, /^Hace 24\.2 horas que no se puede leer ninguna imagen del radar de Lima [^]*enso-fp:radar-callado-LIM/);
  assert.ok(issues.length === 1 && !/radar de Piura/.test(issues[0].body));
  const vuelve = con('2026-12-25T02:40:00Z');
  await vuelve.mira();
  assert.deepEqual(vuelve.hechos, ['comenta', 'closed']);
});

test('con un radar ya callado, que después se calle el otro, o todo, abre otra incidencia', async () => {
  const con = (horasDesdeRadar, PIU, issues) => mundo(Response.json({ configurado: true, horasDesdeExterno: 0.2, horasDesdeTormentas: 0.2, horasDesdeRadar }), issues)
    .mira({ SITE_URL: 'https://t.test' }, AHORA, Response.json({ ultimas: { PIU, LIM: '2026-12-20T00:00:00Z' } }));
  const marcas = (issues) => issues.filter((i) => i.state !== 'closed').map((i) => i.body.match(/enso-fp:([\w-]+)/)[1]), uno = [], todo = [];
  await con(0.1, '2026-12-25T02:50:00Z', uno);
  assert.deepEqual(marcas(uno), ['radar-callado-LIM']);
  await con(0.1, '2026-12-23T00:00:00Z', uno);
  assert.deepEqual(marcas(uno), ['radar-callado-LIM', 'radar-callado-PIU']);
  await con(0.1, '2026-12-25T02:50:00Z', todo);
  await con(30, '2026-12-25T02:50:00Z', todo);
  assert.deepEqual(marcas(todo), ['radar-callado-LIM', 'radar-callado'], 'la de Lima sigue: callado todo, de cada uno no se sabe');
});

test('no avisa si nadie las instaló todavía, ni si alguien las detuvo, ni si no se pudo preguntar', async () => {
  const nunca = mundo(conTormentas(null)), detenidas = mundo(conTormentas(30), [], conModelos(null, null));
  const sinConfigurar = mundo(Response.json({ configurado: false, horasDesdeExterno: null, horasDesdeTormentas: null }), [], Response.json(null));
  await nunca.mira();
  await detenidas.mira({ SITE_URL: 'https://t.test', TORMENTAS: 'no' });
  await sinConfigurar.mira();
  assert.deepEqual([nunca.hechos, detenidas.hechos, sinConfigurar.hechos], [[], [], []]);
  const abierta = [{ number: 4, body: '<!-- enso-fp:tormentas-calladas -->' }];
  await mundo(new Error('red'), abierta).mira();
  assert.equal(abierta[0].state, undefined, 'sin respuesta no se sabe si volvió: no se cierra');
});

test('un modelo del tiempo que falta tiene su issue, con su nombre, y se cierra cuando vuelve', async () => {
  const issues = [];
  await mundo(conTormentas(0.2), issues, conModelos('2026-12-25T00:00:00Z', null)).mira();
  assert.equal(issues.length, 1);
  assert.match(issues[0].body, /^El último cálculo de tormentas se hizo sin IFS\.\n/);
  const noSeSabe = mundo(conTormentas(0.2), issues, new Response('<html>'));
  await noSeSabe.mira();
  assert.deepEqual(noSeSabe.hechos, [], 'sin poder leer el documento no se abre ni se cierra');
  const vuelve = mundo(conTormentas(0.2), issues);
  await vuelve.mira();
  assert.deepEqual(vuelve.hechos, ['comenta', 'closed']);
});

test('la cuenta de aciertos avisa con más de 3 días de atraso, y si no hay ninguna', async () => {
  const modelo = '2026-12-25T00:00:00Z';
  const con = (comprobacion, issues) => mundo(conTormentas(0.2), issues, conModelos(modelo, modelo, comprobacion));
  const justo = con({ hasta: '2026-12-21' }), issues = [], atrasada = con({ hasta: '2026-12-21' }, issues), nunca = con(null);
  await justo.mira(undefined, Date.parse('2026-12-25T00:00:00Z'));
  await atrasada.mira(undefined, Date.parse('2026-12-25T00:01:00Z'));
  await nunca.mira();
  assert.deepEqual([justo.hechos, atrasada.hechos, nunca.hechos], [[], ['abre'], ['abre']]);
  assert.match(issues[0].body, /^El último día contado es el 2026-12-21 [^]*tormentas-sin-contar/);
  const vuelve = con({ hasta: '2026-12-23' }, issues);
  await vuelve.mira();
  assert.deepEqual(vuelve.dichos, ['Se volvió a contar un día reciente. Se cierra automáticamente.']);
});

test('al cerrar dice por qué: volvió, lo detuvieron o ya no hay tablero', async () => {
  const marcas = ['tablero-callado', 'tormentas-calladas', 'tormentas-sin-modelo', 'tormentas-sin-contar', 'tormentas-peor'];
  const todos = () => marcas.map((m, n) => ({ number: n, body: `<!-- enso-fp:${m} -->` }));
  const dice = async (respuesta, env) => {
    const m = mundo(respuesta, todos());
    await m.mira({ SITE_URL: 'https://t.test', ...env });
    return m.dichos.map((d) => d.replace(' Se cierra automáticamente.', ''));
  };
  const detenido = 'Alguien detuvo el cálculo de tormentas a propósito (variable `TORMENTAS=no`).';
  const sinTablero = 'El tablero ya no está configurado en este sitio.';
  assert.deepEqual(await dice(conTormentas(0.2)), ['El tablero volvió a recibir documentos.', 'Volvieron a llegar cálculos de tormentas.',
    'El último cálculo ya usó todos los modelos del tiempo.', 'Se volvió a contar un día reciente.', 'Los pronósticos de tormentas ya no aciertan menos que lo habitual.']);
  assert.deepEqual(await dice(conTormentas(30), { TORMENTAS: 'no' }), ['El tablero volvió a recibir documentos.', detenido, detenido, detenido, detenido]);
  assert.deepEqual(await dice(Response.json({ configurado: false }), { TORMENTAS: 'no' }), Array(5).fill(sinTablero));
});

test('un documento viejo no dice nada de la cuenta: sin cálculos parece atrasada aunque siga al día', async () => {
  const viejo = conModelos('2026-12-20T00:00:00Z', null, { hasta: '2026-12-19' });
  for (const horas of [78, 24.02]) {
    const previas = [{ number: 1, body: '<!-- enso-fp:tormentas-calladas -->' }, { number: 2, body: '<!-- enso-fp:tormentas-sin-contar -->' }];
    const limpio = mundo(conTormentas(horas), [previas[0]], viejo), conCuenta = mundo(conTormentas(horas), previas, viejo);
    await limpio.mira();
    await conCuenta.mira();
    assert.deepEqual([limpio.hechos, conCuenta.hechos], [[], []], `${horas} h`);
  }
});

test('avisa si aciertan menos que lo habitual, con todo el intervalo bajo cero', async () => {
  const con = (mejoraPct, mejoraRango, issues) => mundo(conTormentas(3), issues,
    conModelos('x', 'x', { desde: '2026-12-01', hasta: '2026-12-23', mejoraPct, mejoraRango }));
  const issues = [];
  for (const [pct, rango] of [[12, [3, 20]], [-4, [-9, 0]], [-4, [-9, 1.2]], [null, null]]) {
    const m = con(pct, rango);
    await m.mira();
    assert.deepEqual(m.hechos, [], JSON.stringify(rango));
  }
  await con(-4.5, [-9, -0.1], issues).mira();
  assert.match(issues[0].body, /^Del 2026-12-01 al 2026-12-23, los pronósticos de tormentas acertaron 4\.5 % menos que decir lo habitual a esa hora \(entre 0\.1 y 9 %\)\.[^]*tormentas-peor/);
  const vuelve = con(2, [-1, 5], issues);
  await vuelve.mira();
  assert.deepEqual(vuelve.dichos, ['Los pronósticos de tormentas ya no aciertan menos que lo habitual. Se cierra automáticamente.']);
});

test('un sitio que no responde es un error, no una espera sin fin', { timeout: 5000 }, async () => {
  const mudo = (_url, { signal }) => new Promise((_, falla) => {
    const vivo = setTimeout(() => {}, 4000);
    signal.addEventListener('abort', () => { clearTimeout(vivo); falla(signal.reason); });
  });
  assert.match((await lee(mudo, 'https://t.test', 20)).error, /timeout/i);
});
