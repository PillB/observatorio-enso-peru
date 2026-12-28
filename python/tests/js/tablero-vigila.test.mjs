// Vigilancia de las 3 horas (.github/scripts/tablero-vigila.cjs) con un `github` y un `fetch` de mentira.
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { test } from 'node:test';

const { run, salud: lee } = createRequire(import.meta.url)('../../../.github/scripts/tablero-vigila.cjs');
const context = { repo: { owner: 'o', repo: 'r' } };

function mundo(respuesta, issues = []) {
  const hechos = [], pedidos = [];
  const github = { rest: { issues: {
    listForRepo: async () => ({ data: issues.filter((i) => i.state !== 'closed') }),
    create: async (p) => { hechos.push('abre'); issues.push({ number: 7, body: p.body, labels: p.labels }); },
    createComment: async () => { hechos.push('comenta'); },
    update: async (p) => { hechos.push(p.state); issues.find((i) => i.number === p.issue_number).state = p.state; },
  } } };
  const fetch = async (url) => {
    pedidos.push(url);
    if (respuesta instanceof Error) throw respuesta;
    return respuesta;
  };
  const mira = (env = { SITE_URL: 'https://t.test' }) => run({ github, context, core: { info() {} }, fetch, env });
  return { mira, hechos, pedidos, issues };
}
const salud = (horas, configurado = true) => Response.json({ configurado, horasDesdeExterno: horas, horasDesdeProspectiva: null });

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

test('un sitio que no responde es un error, no una espera sin fin', { timeout: 5000 }, async () => {
  const mudo = (_url, { signal }) => new Promise((_, falla) => {
    const vivo = setTimeout(() => {}, 4000);
    signal.addEventListener('abort', () => { clearTimeout(vivo); falla(signal.reason); });
  });
  assert.match((await lee(mudo, 'https://t.test', 20)).error, /timeout/i);
});
