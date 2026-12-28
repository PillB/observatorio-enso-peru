// El turno de tablero.yml (.github/scripts/tablero-turno.cjs) con un `fetch` de mentira.
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { test } from 'node:test';

const { run } = createRequire(import.meta.url)('../../../.github/scripts/tablero-turno.cjs');

async function turno(respuesta, eventName = 'schedule') {
  const salidas = {};
  const fetch = async () => { if (respuesta instanceof Error) throw respuesta; return respuesta; };
  const core = { info() {}, setOutput: (k, v) => { salidas[k] = v; } };
  await run({ context: { eventName }, core, fetch, env: { SITE_URL: 'https://t.test' } });
  return salidas.toca;
}
const salud = (horas) => Response.json({ configurado: true, horasDesdeExterno: horas });

test('un turno de GitHub o del reloj de n8n se salta con un envío de hace menos de 45 minutos', async () => {
  assert.deepEqual([await turno(salud(0.74), 'repository_dispatch'), await turno(salud(0.75), 'repository_dispatch')], ['false', 'true']);
  assert.deepEqual([await turno(salud(0)), await turno(salud(0.74)), await turno(salud(0.75)), await turno(salud(4))],
    ['false', 'false', 'true', 'true']);
});

test('a pedido siempre envía', async () => {
  assert.equal(await turno(salud(0.1), 'workflow_dispatch'), 'true');
});

test('ante la duda, envía', async () => {
  assert.deepEqual([await turno(salud(null)), await turno(new Response('x', { status: 502 })), await turno(new Error('red'))],
    ['true', 'true', 'true']);
});
