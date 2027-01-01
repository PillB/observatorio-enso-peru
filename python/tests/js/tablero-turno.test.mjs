// El turno de tablero.yml (.github/scripts/tablero-turno.cjs) con un `fetch` y un `github` de mentira.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { test } from 'node:test';

const { run, alimentos } = createRequire(import.meta.url)('../../../.github/scripts/tablero-turno.cjs');
const AHORA = Date.parse('2027-01-10T12:00:00Z');
const MAIN = 'refs/heads/main';

/** `memoria`: horas desde la última lectura de GitHub; null si nunca hubo, o el error que da la API. */
async function turno(respuesta, eventName = 'schedule', memoria = 1, cual = run, ref = MAIN) {
  const salidas = {}, avisos = [], pedidas = [];
  const fetch = async () => { if (respuesta instanceof Error) throw respuesta; return respuesta; };
  const core = { info() {}, warning: (t) => avisos.push(t), setOutput: (k, v) => { salidas[k] = v; } };
  const github = { rest: { actions: { getActionsCacheList: async (p) => {
    pedidas.push(p);
    if (memoria instanceof Error) throw memoria;
    return { data: { actions_caches: memoria === null ? [] : [{ created_at: new Date(AHORA - memoria * 36e5).toISOString() }] } };
  } } } };
  await cual({ github, context: { eventName, ref, repo: { owner: 'o', repo: 'r' } }, core, fetch, env: { SITE_URL: 'https://t.test' }, ahora: AHORA });
  return { toca: salidas.toca, avisos, pedidas };
}
const toca = async (...x) => (await turno(...x)).toca;
const salud = (horas, horasDesdeAlimentos = null) => Response.json({ configurado: true, horasDesdeExterno: horas, horasDesdeAlimentos });

test('GitHub calla mientras Google envía, y lo cubre a los 45 minutos', async () => {
  for (const evento of ['schedule', 'repository_dispatch']) {
    assert.deepEqual([await toca(salud(0), evento), await toca(salud(0.74), evento), await toca(salud(0.75), evento), await toca(salud(4), evento)], ['false', 'false', 'true', 'true']);
  }
});

test('con Google al día lee cada cinco horas y media sin enviar: así se ven las fuentes caídas y se guarda la memoria', async () => {
  assert.deepEqual([await toca(salud(0.1), 'schedule', 5.4), await toca(salud(0.1), 'schedule', 5.5), await toca(salud(0.1), 'schedule', null)], ['false', 'revisa', 'revisa']);
  const { pedidas: [p] } = await turno(salud(0.1));
  assert.deepEqual([p.sort, p.direction, p.per_page, p.ref], ['created_at', 'desc', 1, MAIN]);
  assert.match(readFileSync(new URL('../../../.github/workflows/tablero.yml', import.meta.url), 'utf8'), new RegExp(`key: ${p.key}\\$`), 'busca la memoria con el nombre con que el flujo la guarda');
});

test('si no se sabe cuándo fue la última, no lee y lo dice; con el tablero atrasado envía igual', async () => {
  const r = await turno(salud(0.1), 'schedule', new Error('HTTP 502'));
  assert.equal(r.toca, 'false');
  assert.match(r.avisos[0], /HTTP 502/);
  assert.equal(await toca(salud(1), 'schedule', new Error('HTTP 502')), 'true');
});

test('a pedido siempre envía', async () => {
  assert.equal(await toca(salud(0.1), 'workflow_dispatch'), 'true');
});

test('ante la duda, envía', async () => {
  assert.deepEqual([await toca(salud(null)), await toca(new Response('x', { status: 502 })), await toca(new Error('red'))], ['true', 'true', 'true']);
});

test('los alimentos llevan su propia cuenta: un externo al día no los da por leídos', async () => {
  const de = (...x) => toca(...x, 1, alimentos);
  assert.deepEqual([await de(salud(5, 0.1), 'schedule'), await de(salud(0.1, 0.75), 'schedule'), await de(salud(0.1, null), 'schedule'), await de(new Error('red'), 'schedule'), await de(salud(0, 0), 'workflow_dispatch')],
    ['false', 'true', 'true', 'true', 'true']);
  assert.equal(await toca(salud(0, 0), 'schedule', 1, alimentos, 'refs/heads/otra'), 'true');
});
