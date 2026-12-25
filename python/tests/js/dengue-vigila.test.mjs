// Vigilancia de la lista de dengue (.github/scripts/dengue-vigila.cjs) con un `github` de mentira y resúmenes en disco.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { createRequire } from 'node:module';
import os from 'node:os';
import path from 'node:path';
import { test } from 'node:test';

const { run } = createRequire(import.meta.url)('../../../.github/scripts/dengue-vigila.cjs');
const context = { repo: { owner: 'o', repo: 'r' } };
const carpeta = fs.mkdtempSync(path.join(os.tmpdir(), 'dengue-'));

function mundo(issues = []) {
  const hechos = [];
  const github = { rest: { issues: {
    listForRepo: async () => ({ data: issues.filter((i) => i.state !== 'closed') }),
    create: async (p) => { hechos.push('abre'); issues.push({ number: 7, body: p.body, labels: p.labels }); },
    createComment: async () => { hechos.push('comenta'); },
    update: async (p) => { hechos.push(p.state); issues.find((i) => i.number === p.issue_number).state = p.state; },
  } } };
  return { hechos, issues, mira: async (texto, ahora) => {
    const ruta = path.join(carpeta, 'resumen.json');
    if (texto === null) fs.rmSync(ruta, { force: true }); else fs.writeFileSync(ruta, texto);
    await run({ github, context, core: { info() {} }, ruta, ahora: Date.parse(ahora) });
  } };
}
const con = (corte, ...codigos) => JSON.stringify({ corte, avisos: codigos.map((codigo) => ({ codigo, texto: `texto de ${codigo}` })) });
const HOY = '2026-12-28T20:00:00-05:00';

test('un corte de siete días no avisa y uno de ocho sí, contados en Lima', async () => {
  const justo = mundo(), pasado = mundo();
  await justo.mira(con('2026-12-24'), '2026-12-31T23:59:00-05:00');
  await pasado.mira(con('2026-12-24'), '2027-01-01T00:01:00-05:00');
  assert.deepEqual([justo.hechos, pasado.hechos], [[], ['abre']]);
  assert.match(pasado.issues[0].body, /corte del 2026-12-24, hace 8 días/);
  assert.deepEqual(pasado.issues[0].labels, ['incidente-datos']);
});

test('avisa lo que pide que alguien haga algo, y no lo que se arregla solo', async () => {
  const pide = mundo(), solo = mundo();
  await pide.mira(con('2026-12-28', 'den-silencio', 'den-peor-que-el-mapa'), HOY);
  await solo.mira(con('2026-12-28', 'den-silencio', 'den-semana-hueco', 'den-total-baja'), HOY);
  assert.deepEqual([pide.hechos, solo.hechos], [['abre'], []]);
  assert.match(pide.issues[0].body, /texto de den-peor-que-el-mapa/);
  assert.doesNotMatch(pide.issues[0].body, /den-silencio/);
});

test('sin resumen, o con uno dañado, avisa', async () => {
  for (const texto of [null, '', '{"corte":']) {
    const m = mundo();
    await m.mira(texto, HOY);
    assert.deepEqual(m.hechos, ['abre']);
  }
});

test('un resumen sin una fecha legible avisa', async () => {
  for (const corte of [undefined, 'ayer']) {
    const m = mundo();
    await m.mira(JSON.stringify({ corte, avisos: [] }), HOY);
    assert.deepEqual(m.hechos, ['abre']);
  }
});

test('no abre dos veces, se cierra al arreglarse y no toca otros issues', async () => {
  const issues = [{ number: 1, body: '<!-- enso-fp:tablero-ingesta -->' }];
  await mundo(issues).mira(con('2026-12-10'), HOY);
  const otra = mundo(issues);
  await otra.mira(con('2026-12-10'), HOY);
  assert.deepEqual(otra.hechos, []);
  const vuelve = mundo(issues);
  await vuelve.mira(con('2026-12-28'), HOY);
  assert.deepEqual(vuelve.hechos, ['comenta', 'closed']);
  assert.equal(issues[0].state, undefined);
});
