// ¿Falta en el sitio un pronóstico que el SENAMHI ya publicó? (.github/scripts/pronostico-turno.cjs), sin red ni GitHub.
// Las fechas son las del 28 de diciembre de 2026: la capa cambió a las 2:40 y el sitio tenía el pronóstico del 27.
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { test } from 'node:test';

const { run, CAPAS, MAX_PEDIDOS } = createRequire(import.meta.url)('../../../.github/scripts/pronostico-turno.cjs');
const [LLUVIA, QUEBRADAS] = Object.keys(CAPAS);
const HOY = '2026-12-28', AYER = '2026-12-27';
const caido = () => { throw new Error('red'); };
const capa = (...dias) => () => Response.json({ features: dias.map((d) => ({ properties: { fecha: `${d}Z` } })) });
const aviso = (source, dia) => ({ source, valid: { from: `${dia}T17:00:00Z` } });
const sitio = (...items) => () => Response.json({ groups: [{ id: 'medios', items: [aviso(LLUVIA, '2027-01-01')] }, { id: 'alertas', items }] });
const corrida = (mas = {}) => ({ status: 'completed', event: 'workflow_dispatch', created_at: `${HOY}T20:00:00Z`, actor: { login: 'github-actions[bot]' }, ...mas });

async function revisa({ lluvia = capa(HOY), quebradas = capa(HOY), feed, corridas = [] }) {
  const pedidos = [], avisos = [], urls = [];
  const fetch = async (url) => {
    urls.push(url);
    return url.includes('/data/feed.json') ? feed() : url.endsWith(CAPAS[LLUVIA]) ? lluvia() : quebradas();
  };
  const core = { info() {}, notice() {}, warning: (t) => avisos.push(t) };
  const actions = { createWorkflowDispatch: async (p) => pedidos.push(p),
    listWorkflowRuns: async (p) => { assert.equal(p.branch, 'main'); return { data: { workflow_runs: corridas } }; } };
  await run({ github: { rest: { actions } }, context: { repo: { owner: 'o', repo: 'r' } }, core, fetch, env: { SITE_URL: 'https://t.test' } });
  return { pedidos, avisos, urls };
}
const alDia = sitio(aviso(LLUVIA, HOY), aviso(QUEBRADAS, HOY), aviso(LLUVIA, AYER));
const atrasado = sitio(aviso(LLUVIA, AYER), aviso(QUEBRADAS, AYER), { source: LLUVIA });

test('pide una publicación si al sitio le falta el pronóstico que el SENAMHI ya tiene', async () => {
  const { pedidos, urls } = await revisa({ feed: atrasado });
  assert.deepEqual(pedidos, [{ owner: 'o', repo: 'r', workflow_id: 'observatory.yml', ref: 'main' }]);
  assert.match(urls.at(-1), /^https:\/\/t\.test\/data\/feed\.json\?t=\d+$/);
});

test('basta que falte uno de los dos, o que el sitio no tenga ninguno', async () => {
  for (const feed of [sitio(aviso(LLUVIA, AYER), aviso(QUEBRADAS, HOY)), sitio(aviso(LLUVIA, HOY), aviso(QUEBRADAS, AYER)), sitio()]) {
    assert.equal((await revisa({ feed })).pedidos.length, 1);
  }
});

test('no pide nada con el sitio al día, ni si el SENAMHI todavía no publica el nuevo o deja la capa vacía', async () => {
  for (const caso of [{ feed: alDia }, { feed: atrasado, lluvia: capa(AYER), quebradas: capa(AYER) }, { feed: atrasado, lluvia: capa(), quebradas: capa() }]) {
    const { pedidos, avisos } = await revisa(caso);
    assert.deepEqual([pedidos, avisos], [[], []]);
  }
});

test('una capa que no responde no tapa a la otra, y sin nada que comparar no pide', async () => {
  const una = await revisa({ feed: atrasado, lluvia: caido });
  assert.deepEqual([una.pedidos.length, una.avisos.length], [1, 1]);
  const ninguna = await revisa({ feed: atrasado, lluvia: caido, quebradas: () => new Response('x', { status: 503 }) });
  assert.deepEqual([ninguna.pedidos.length, ninguna.avisos.length], [0, 2]);
  for (const feed of [caido, () => new Response('x', { status: 502 }), () => Response.json({ groups: [] })]) {
    const sinSitio = await revisa({ feed });
    assert.deepEqual([sinSitio.pedidos.length, sinSitio.avisos.length], [0, 1]);
  }
});

test('espera si hay una publicación en curso o en espera', async () => {
  for (const status of ['in_progress', 'queued', 'pending', 'waiting', 'requested']) {
    const { pedidos, avisos } = await revisa({ feed: atrasado, corridas: [corrida(), corrida({ status, event: 'push' })] });
    assert.deepEqual([pedidos.length, avisos.length], [0, 1], status);
  }
});

test('deja de pedir si ya se pidió varias veces por ese pronóstico, y cuenta solo esos pedidos', async () => {
  const [antes, tope] = [Array(MAX_PEDIDOS - 1).fill(corrida()), Array(MAX_PEDIDOS).fill(corrida())];
  assert.equal((await revisa({ feed: atrasado, corridas: antes })).pedidos.length, 1);
  assert.equal((await revisa({ feed: atrasado, corridas: tope })).pedidos.length, 0);
  for (const otra of [{ created_at: `${AYER}T20:00:00Z` }, { event: 'push' }, { actor: { login: 'persona' } }, { actor: null }]) {
    assert.equal((await revisa({ feed: atrasado, corridas: Array(MAX_PEDIDOS).fill(corrida(otra)) })).pedidos.length, 1, JSON.stringify(otra));
  }
});
