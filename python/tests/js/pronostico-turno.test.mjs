// ¿Falta en el sitio algo que el SENAMHI ya publicó, y qué se hace? (.github/scripts/pronostico-turno.cjs), sin red ni GitHub.
// Las fechas son las del 28 de diciembre de 2026: la capa cambió a las 2:40 y el sitio tenía el pronóstico del 27.
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { test } from 'node:test';

const { run, CAPAS } = createRequire(import.meta.url)('../../../.github/scripts/pronostico-turno.cjs');
const [LLUVIA, QUEBRADAS] = Object.keys(CAPAS);
const HOY = '2026-12-28', AYER = '2026-12-27', AHORA = Date.parse('2026-12-28T20:00:00Z');
const hace = (horas) => new Date(AHORA - horas * 3_600_000).toISOString();
const caido = () => { throw new Error('red'); };
const lista = (...props) => () => Response.json({ features: props.map((properties) => ({ properties })) });
const capa = (...dias) => lista(...dias.map((d) => ({ fecha: `${d}Z` })));
const rio = (num, nivel) => ({ num_aviso: num, nivel });
const aviso = (source, dia) => ({ source, valid: { from: `${dia}T17:00:00Z` } });
/** El sitio siempre conoce el aviso meteorológico 540 y el hidrológico 2000. */
const CONOCIDOS = [{ source: 'news-senamhi-avisos', aviso: { num: 540, year: 2026 } }, { source: 'news-senamhi-hidrologicos', title: 'aviso hidrológico N° 2000 (nivel rojo)' }];
const sitio = (...items) => () => Response.json({ groups: [{ id: 'medios', items: [aviso(LLUVIA, '2027-01-01')] }, { id: 'alertas', items: [...CONOCIDOS, ...items] }] });
const corrida = (mas = {}) => ({ status: 'completed', conclusion: 'success', event: 'workflow_dispatch', created_at: hace(5), actor: { login: 'github-actions[bot]' }, display_title: 'observatory', ...mas });
const por = (claves, mas = {}) => corrida({ display_title: `Falta en el sitio: ${claves}`, ...mas });

async function revisa({ lluvia = capa(HOY), quebradas = capa(HOY), rios = lista(rio(2000, 3)), feed = alDia, corridas = [], incidencias = [] }) {
  const pedidos = [], avisos = [], hechos = [];
  const fetch = async (url) => {
    if (url.includes('/data/feed.json')) return feed();
    if (url.includes('aviso_hidro_pub')) return rios();
    if (url.includes('g_aviso:view_aviso&')) return Response.json({ features: [] });
    return url.endsWith(CAPAS[LLUVIA]) ? lluvia() : quebradas();
  };
  const core = { info() {}, notice() {}, warning: (t) => avisos.push(t) };
  const anota = (que) => async (p) => hechos.push([que, p.body ?? p.state, p]);
  const github = { rest: {
    actions: { createWorkflowDispatch: async (p) => pedidos.push(p),
      listWorkflowRuns: async (p) => { assert.equal(p.branch, 'main'); return { data: { workflow_runs: corridas } }; } },
    issues: { listForRepo: async () => ({ data: incidencias }), create: anota('abre'), update: anota('cambia'), createComment: anota('comenta') } } };
  await run({ github, context: { repo: { owner: 'o', repo: 'r' } }, core, fetch, env: { SITE_URL: 'https://t.test' }, ahora: AHORA });
  return { pedidos: pedidos.map((p) => p.inputs.motivo), crudos: pedidos, avisos, hechos };
}
const alDia = sitio(aviso(LLUVIA, HOY), aviso(QUEBRADAS, HOY), aviso(LLUVIA, AYER));
const atrasado = sitio(aviso(LLUVIA, AYER), aviso(QUEBRADAS, AYER), { source: LLUVIA });

test('pide una sola publicación por todo lo que falta, con su motivo', async () => {
  const { crudos } = await revisa({ feed: atrasado, rios: lista(rio(2000, 3), rio(2001, 3)) });
  assert.deepEqual(crudos, [{ owner: 'o', repo: 'r', workflow_id: 'observatory.yml', ref: 'main', inputs: { motivo: `L${HOY} Q${HOY} H2001` } }]);
});

test('basta que falte uno de los dos pronósticos, o que el sitio no tenga ninguno', async () => {
  for (const [feed, motivo] of [[sitio(aviso(LLUVIA, AYER), aviso(QUEBRADAS, HOY)), `L${HOY}`], [sitio(aviso(LLUVIA, HOY), aviso(QUEBRADAS, AYER)), `Q${HOY}`], [sitio(), `L${HOY} Q${HOY}`]]) {
    assert.deepEqual((await revisa({ feed })).pedidos, [motivo]);
  }
});

test('no pide nada con el sitio al día, ni si el SENAMHI todavía no publica el nuevo o deja la capa vacía', async () => {
  for (const caso of [{ feed: alDia }, { feed: atrasado, lluvia: capa(AYER), quebradas: capa(AYER) }, { feed: atrasado, lluvia: capa(), quebradas: capa() }]) {
    const { pedidos, avisos } = await revisa(caso);
    assert.deepEqual([pedidos, avisos], [[], []]);
  }
});

test('una capa que no responde no tapa a las otras, y sin nada que comparar no pide', async () => {
  const una = await revisa({ feed: atrasado, lluvia: caido });
  assert.deepEqual([una.pedidos, una.avisos.length], [[`Q${HOY}`], 1]);
  const soloRio = await revisa({ feed: atrasado, lluvia: caido, quebradas: caido, rios: lista(rio(2001, 2)) });
  assert.deepEqual([soloRio.pedidos, soloRio.avisos.length], [['H2001'], 2]);
  const ninguna = await revisa({ feed: atrasado, lluvia: caido, quebradas: () => new Response('x', { status: 503 }), rios: caido });
  assert.deepEqual([ninguna.pedidos.length, ninguna.avisos.length], [0, 3]);
  for (const feed of [caido, () => new Response('x', { status: 502 }), () => Response.json({ groups: [] })]) {
    const sinSitio = await revisa({ feed });
    assert.deepEqual([sinSitio.pedidos.length, sinSitio.avisos.length, sinSitio.hechos.length], [0, 1, 0]);
  }
});

test('espera si hay una publicación en curso o en espera', async () => {
  for (const status of ['in_progress', 'queued', 'pending', 'waiting', 'requested']) {
    const { pedidos, avisos } = await revisa({ feed: atrasado, corridas: [corrida(), corrida({ status, conclusion: null, event: 'push' })] });
    assert.deepEqual([pedidos.length, avisos.length], [0, 1], status);
  }
});

test('un amarillo espera a que pasen 3 horas desde la última publicación; un naranja o rojo, no', async () => {
  const con = async (nivel, horas, mas = {}) => (await revisa({ rios: lista(rio(2001, nivel)), corridas: [corrida({ created_at: hace(horas), event: 'push', ...mas })] })).pedidos.length;
  assert.deepEqual([await con(1, 2.9), await con(1, 3), await con(2, 0.1), await con(3, 0.1)], [0, 1, 1, 1]);
  assert.equal(await con(1, 1, { conclusion: 'failure' }), 1, 'una que falló no publicó nada');
});

test('no pasa de 12 pedidos en 24 horas, y solo cuenta los suyos', async () => {
  const con = async (n, mas = {}) => (await revisa({ feed: atrasado, corridas: Array(n).fill(corrida(mas)) })).pedidos.length;
  assert.deepEqual([await con(11), await con(12)], [1, 0]);
  for (const otra of [{ created_at: hace(24) }, { event: 'push' }, { actor: { login: 'persona' } }, { actor: null }]) assert.equal(await con(12, otra), 1, JSON.stringify(otra));
});

test('si el sitio sigue sin un aviso después de tres publicaciones por él, deja de pedir y abre una incidencia que lo nombra', async () => {
  const falta = { rios: lista(rio(2001, 3)) };
  const dos = await revisa({ ...falta, corridas: [por('H2001'), por('L2026-12-28 H2001')] });
  assert.deepEqual([dos.pedidos, dos.hechos], [['H2001'], []]);
  const tres = await revisa({ ...falta, corridas: [por('H2001'), por('L2026-12-28 H2001'), por('H2001 M2026-541')] });
  assert.deepEqual([tres.pedidos, tres.hechos.map(([que]) => que)], [[], ['abre']]);
  assert.match(tres.hechos[0][1], /aviso hidrológico N° 2001 \(`H2001`\)/);
});

test('para darlo por perdido no cuentan las que fallaron, las de otro aviso, ni un número que solo empieza igual', async () => {
  for (const c of [por('H2001', { conclusion: 'failure' }), por('H2002'), por('H20011'), por('H200'), por('H2001', { event: 'push' })]) {
    assert.deepEqual((await revisa({ rios: lista(rio(2001, 3)), corridas: Array(3).fill(c) })).pedidos, ['H2001'], c.display_title);
  }
});

test('uno perdido no frena la publicación de otro que recién sale', async () => {
  const r = await revisa({ rios: lista(rio(2001, 3), rio(2002, 3)), corridas: Array(3).fill(por('H2001')) });
  assert.deepEqual([r.pedidos, r.hechos.map(([que]) => que)], [['H2002'], ['abre']]);
});

test('la incidencia no se repite, suma los nuevos y se cierra cuando el sitio los tiene; si no se pudo mirar todo, sigue abierta', async () => {
  const corridas = Array(3).fill(por('H2001 H2002')), una = await revisa({ rios: lista(rio(2001, 3)), corridas });
  const previa = { number: 7, body: una.hechos[0][1] };
  const sigue = await revisa({ rios: lista(rio(2001, 3)), corridas, incidencias: [previa] });
  assert.deepEqual(sigue.hechos, []);
  const suma = await revisa({ rios: lista(rio(2001, 3), rio(2002, 3)), corridas, incidencias: [previa] });
  assert.deepEqual(suma.hechos.map(([que]) => que), ['cambia', 'comenta']);
  assert.match(suma.hechos[1][1], /^Se suma: aviso hidrológico N° 2002\.$/);
  const vuelve = await revisa({ incidencias: [previa] });
  assert.deepEqual(vuelve.hechos.map(([que, x]) => [que, x === 'closed']), [['comenta', false], ['cambia', true]]);
  assert.deepEqual((await revisa({ incidencias: [previa], rios: caido })).hechos, [], 'sin leer la capa no se sabe si volvió');
  assert.deepEqual((await revisa({ incidencias: [{ number: 9, body: 'de otra cosa' }] })).hechos, []);
});
