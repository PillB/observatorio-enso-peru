// El reloj de Cloudflare (cloudflare/reloj-tablero/worker.js) con un `fetch` de mentira.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { revisa } from '../../../cloudflare/reloj-tablero/worker.js';

const EXTERNO = 'tablero.yml';
const PROSPECTIVA = 'tablero-prospectiva.yml';
const MEDIODIA = Date.parse('2026-12-29T12:00:00Z');
const PIDIO = 'pidió una lectura';

/** Lo que hizo y los pedidos que llegaron a GitHub. Lo que viene está al día si no se dice otra cosa. */
async function prueba({ horas = 5, viene = 0.1, configurado = true, corridas = null, activo = 'si', estados = {}, ahora = MEDIODIA } = {}) {
  const pedidos = [];
  const fetch = async (url, { method = 'GET', headers = {}, body } = {}) => {
    if (url === 'https://enso-peru.pages.dev/api/tablero/salud') {
      assert.equal(headers.Authorization, undefined, 'el token no sale hacia el sitio');
      return Response.json({ configurado, horasDesdeExterno: horas, horasDesdeProspectiva: viene }, { status: estados.salud ?? 200 });
    }
    const [, flujo] = url.match(/^https:\/\/api\.github\.com\/repos\/PillB\/observatorio-enso-peru\/actions\/workflows\/([a-z-]+\.yml)\//);
    assert.equal(headers.Authorization, 'Bearer t0k');
    pedidos.push({ flujo, method, body });
    if (method === 'POST') return new Response(null, { status: estados[flujo] ?? 204 });
    return Response.json({ workflow_runs: corridas ?? [corrida(5, 'completed', ahora)] }, { status: estados.corridas ?? 200 });
  };
  const posts = () => pedidos.filter((p) => p.method === 'POST');
  try {
    return { hizo: await revisa({ ACTIVO: activo, GITHUB_TOKEN: 't0k' }, fetch, ahora), pedidos, posts: posts() };
  } catch (error) { return { error: error.message, pedidos, posts: posts() }; }
}
const corrida = (horas, status = 'completed', ahora = MEDIODIA) => ({ created_at: new Date(ahora - horas * 3_600_000).toISOString(), status });

test('a los 15 minutos de la última pide una, y solo una, sobre main', async () => {
  const r = await prueba({ horas: 0.2 });
  assert.equal(r.hizo[EXTERNO], PIDIO);
  assert.deepEqual(r.posts, [{ flujo: EXTERNO, method: 'POST', body: '{"ref":"main"}' }]);
});

test('si acaba de llegar una no le pregunta nada a GitHub: no hay lecturas dobles', async () => {
  for (const horas of [0, 0.05]) assert.deepEqual((await prueba({ horas })).pedidos, []);
});

test('si nunca llegó una lectura también la pide; sin tablero configurado, no', async () => {
  assert.equal((await prueba({ horas: null, corridas: [] })).posts.length, 1);
  assert.deepEqual((await prueba({ configurado: false })).pedidos, []);
});

test('cubre lo que viene 20 minutos después de cada turno de n8n, si no llegó', async () => {
  const pide = async (hora, viene) => (await prueba({ horas: 0, viene, ahora: Date.parse(`2026-12-29T${hora}:00Z`) })).hizo[PROSPECTIVA] === PIDIO;
  // Último documento a las 23:30 UTC del día anterior.
  assert.deepEqual([await pide('09:59', 10.4), await pide('10:00', 10.5)], [false, true]);
  // El de las 09:45 ya llegó; el turno siguiente es a las 11:25.
  assert.deepEqual([await pide('11:44', 1.98), await pide('11:45', 2), await pide('12:00', 0.5)], [false, true, false]);
  // Pasada la medianoche cuenta el turno de las 23:25.
  assert.deepEqual([await pide('02:00', 2.5), await pide('02:00', 2.7), await pide('08:00', 8.4)], [false, true, false]);
});

test('espera a la corrida en camino, y a una atascada ya no', async () => {
  for (const status of ['queued', 'in_progress', 'waiting']) {
    assert.equal((await prueba({ corridas: [corrida(2.9, status)] })).posts.length, 0, status);
    assert.equal((await prueba({ corridas: [corrida(3.1, status)] })).posts.length, 1, status);
  }
});

test('si las corridas fallan, el tablero no pide otra antes de 6 minutos, y lo que viene, antes de una hora', async () => {
  const pide = async (hace) => (await prueba({ viene: 20, corridas: [corrida(hace)] })).posts.map((p) => p.flujo);
  assert.deepEqual([await pide(0.09), await pide(0.11), await pide(0.9), await pide(1.1)], [[], [EXTERNO], [EXTERNO], [EXTERNO, PROSPECTIVA]]);
});

/** Un día entero de despertares contra un GitHub que tarda ``tarda(i)`` minutos en cada corrida. Lo más que esperó un documento al siguiente. */
async function mayorEspera(tarda) {
  const MIN = 60_000, corridas = [], llegan = [MEDIODIA - 5 * MIN];
  for (let t = MEDIODIA; t < MEDIODIA + 24 * 60 * MIN; t += 15 * MIN) {
    for (const c of corridas) if (c.status !== 'completed' && c.fin <= t) { c.status = 'completed'; llegan.push(c.fin); }
    const horas = Math.round((t - Math.max(...llegan)) / 36_000) / 100; // la API las da en centésimas
    const { posts } = await prueba({ horas, corridas: corridas.slice(0, 1), ahora: t, viene: 0 });
    if (posts.some((p) => p.flujo === EXTERNO)) corridas.unshift({ created_at: new Date(t).toISOString(), status: 'in_progress', fin: t + tarda(corridas.length) * MIN });
  }
  return Math.max(...llegan.slice(2).map((x, i) => (x - llegan[i + 1]) / MIN));
}

test('en un día entero ningún documento espera más de 15 minutos al siguiente si la corrida tarda lo mismo', async () => {
  for (const minutos of [3, 5, 10]) assert.equal(await mayorEspera(() => minutos), 15, `${minutos} min`);
});

test('una corrida que se demora una hora en la cola no hace pedir otras encima, y después sigue el paso', async () => {
  assert.equal(await mayorEspera((i) => (i === 10 ? 60 : 4)), 71);
});

test('apagado mira y no pide nada', async () => {
  for (const activo of ['no', '', null, 'SI']) {
    const r = await prueba({ activo, viene: 20 });
    assert.deepEqual(r.pedidos, []);
    assert.match(r.hizo[EXTERNO] + r.hizo[PROSPECTIVA], /apagado.*apagado/);
  }
});

test('un permiso vencido o un sitio caído se ven como error, no como «nada que hacer»', async () => {
  assert.match((await prueba({ estados: { corridas: 401 } })).error, /api.github.com respondió HTTP 401/);
  assert.match((await prueba({ estados: { salud: 502 } })).error, /enso-peru.pages.dev respondió HTTP 502/);
});

test('si un pedido falla, el otro sale igual', async () => {
  const r = await prueba({ viene: 20, estados: { [EXTERNO]: 403 } });
  assert.match(r.error, /HTTP 403/);
  assert.deepEqual(r.posts.map((p) => p.flujo).sort(), [PROSPECTIVA, EXTERNO].sort());
});

test('volver a instalarlo desde el repositorio no lo apaga', () => {
  assert.match(readFileSync(new URL('../../../cloudflare/reloj-tablero/wrangler.toml', import.meta.url), 'utf8'), /^ACTIVO = "si"$/m);
});
