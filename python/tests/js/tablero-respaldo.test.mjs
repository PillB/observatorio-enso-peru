// El reloj de respaldo (cloudflare/reloj-tablero/worker.js) con un `fetch` de mentira.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { revisa } from '../../../cloudflare/reloj-tablero/worker.js';

const AHORA = Date.parse('2026-12-29T12:00:00Z');
const hace = (horas) => new Date(AHORA - horas * 3_600_000).toISOString();
const corrida = (horas, status = 'completed') => ({ created_at: hace(horas), status });

/** Lo que hizo y los pedidos que llegaron a GitHub. */
async function prueba({ horas = 5, configurado = true, corridas = [corrida(5)], activo = 'si', estados = {} } = {}) {
  const pedidos = [];
  const fetch = async (url, { method = 'GET', headers = {}, body } = {}) => {
    if (url === 'https://enso-peru.pages.dev/api/tablero/salud') {
      assert.equal(headers.Authorization, undefined, 'el token no sale hacia el sitio');
      return Response.json({ configurado, horasDesdeExterno: horas }, { status: estados.salud ?? 200 });
    }
    assert.ok(url.startsWith('https://api.github.com/repos/PillB/observatorio-enso-peru/actions/workflows/tablero.yml/'), url);
    assert.equal(headers.Authorization, 'Bearer t0k');
    pedidos.push({ method, body });
    if (method === 'POST') return new Response(null, { status: estados.pedido ?? 204 });
    return Response.json({ workflow_runs: corridas }, { status: estados.corridas ?? 200 });
  };
  const r = await revisa({ ACTIVO: activo, GITHUB_TOKEN: 't0k' }, fetch, AHORA);
  return { ...r, posts: pedidos.filter((p) => p.method === 'POST'), pedidos };
}

test('con más de dos horas sin lectura pide una, y solo una, sobre main', async () => {
  const r = await prueba({ horas: 2.01 });
  assert.equal(r.hizo, 'pidió una lectura');
  assert.deepEqual(r.posts, [{ method: 'POST', body: '{"ref":"main"}' }]);
});

test('con una lectura de hasta dos horas no le pregunta nada a GitHub', async () => {
  for (const horas of [0, 1.9, 2]) assert.deepEqual((await prueba({ horas })).pedidos, []);
});

test('si nunca llegó una lectura también la pide; sin tablero configurado, no', async () => {
  assert.equal((await prueba({ horas: null, corridas: [] })).posts.length, 1);
  assert.deepEqual((await prueba({ configurado: false })).pedidos, []);
});

test('espera a la corrida en camino, y a una atascada ya no', async () => {
  for (const status of ['queued', 'in_progress', 'waiting']) {
    assert.equal((await prueba({ corridas: [corrida(2.9, status)] })).posts.length, 0, status);
    assert.equal((await prueba({ corridas: [corrida(3.1, status)] })).posts.length, 1, status);
  }
});

test('si las corridas fallan, no pide más de una por hora', async () => {
  assert.equal((await prueba({ corridas: [corrida(0.9)] })).posts.length, 0);
  assert.equal((await prueba({ corridas: [corrida(1.1)] })).posts.length, 1);
});

test('apagado mira y no pide nada', async () => {
  for (const activo of ['no', '', null, 'SI']) {
    const r = await prueba({ activo });
    assert.deepEqual(r.pedidos, []);
    assert.match(r.porque, /apagado/);
  }
});

test('un permiso vencido o un sitio caído se ven como error, no como «nada que hacer»', async () => {
  await assert.rejects(prueba({ estados: { corridas: 401 } }), /api.github.com respondió HTTP 401/);
  await assert.rejects(prueba({ estados: { pedido: 403 } }), /api.github.com respondió HTTP 403/);
  await assert.rejects(prueba({ estados: { salud: 502 } }), /enso-peru.pages.dev respondió HTTP 502/);
});

test('se guarda apagado y ninguna corrida de GitHub lo instala', () => {
  assert.match(readFileSync(new URL('../../../cloudflare/reloj-tablero/wrangler.toml', import.meta.url), 'utf8'), /^ACTIVO = "no"$/m);
});
