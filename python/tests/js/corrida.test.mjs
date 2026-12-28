// Pruebas de .github/scripts/corrida.cjs con un `github` de mentira. Se corren con `node --test` (tests/test_despues_de_publicar.py).
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { it } from 'node:test';

const require = createRequire(import.meta.url);
const { leer, incidencia, resultados, turno } = require('../../../.github/scripts/corrida.cjs');

const URL = 'https://github.com/o/r/actions/runs/7';
const job = (name, conclusion, steps = [{ name: 'paso' }]) => ({ name, conclusion, steps });
const bien = [job('build', 'success'), job('deploy', 'success'), job('archive', 'success'), job('keepalive', 'success')];

function fake({ jobs = bien, issues = [], corridas = [] } = {}) {
  const hecho = [];
  const github = { rest: {
    actions: {
      listJobsForWorkflowRun: async (p) => { assert.equal(p.run_id, 7); return { data: { jobs } }; },
      listWorkflowRuns: async (p) => {
        assert.deepEqual([p.workflow_id, p.branch, p.status], [70, 'main', 'completed']);
        return { data: { workflow_runs: corridas } };
      },
    },
    issues: {
      listForRepo: async (p) => { assert.equal(p.labels, 'incidente-datos'); return { data: issues }; },
      create: async (p) => { hecho.push(['abre', p.title, p.body, p.labels]); },
      createComment: async (p) => { hecho.push(['comenta', p.issue_number, p.body]); },
      update: async (p) => { hecho.push(['cierra', p.issue_number, p.state, p.state_reason]); },
    },
  } };
  const salidas = {};
  const context = { repo: { owner: 'o', repo: 'r' }, payload: { workflow_run: { id: 7, run_number: 91, workflow_id: 70, html_url: URL } } };
  const core = { setOutput: (k, v) => { salidas[k] = v; }, info: () => {} };
  return { github, context, core, salidas, hecho };
}
const abierto = { number: 29, body: 'La corrida falló.\n\n<!-- enso-fp:run-failed -->' };
const otro = { number: 30, body: 'x <!-- enso-fp:abc123 -->' };

it('una corrida que no llegó a empezar no se cuenta: ni falla ni arreglo', async () => {
  // Así devuelve la API una corrida reemplazada en la cola: sin jobs, o con un build sin pasos.
  for (const jobs of [[], [job('build', 'cancelled', [])]]) {
    const f = fake({ jobs });
    assert.equal(await leer(f), null);
    assert.deepEqual(f.salidas, { empezo: 'no' });
  }
});

it('un build que falla antes de su primer paso sí es una falla', async () => {
  const f = fake({ jobs: [job('build', 'failure', [])] });
  await leer(f);
  assert.equal(f.salidas.empezo, 'si');
});

it('los jobs que no corrieron salen como «skipped»', async () => {
  const f = fake({ jobs: [job('build', 'failure')] });
  await leer(f);
  assert.deepEqual(f.salidas, { empezo: 'si', build: 'failure', deploy: 'skipped', archive: 'skipped' });
});

it('una falla abre la incidencia, y la siguiente la comenta', async () => {
  for (const mala of ['failure', 'cancelled', 'timed_out']) {
    const r = resultados([job('build', 'success'), job('deploy', mala)]);
    const f = fake({ issues: [otro] });
    await incidencia({ ...f, r, url: URL });
    assert.equal(f.hecho.length, 1);
    const [que, titulo, texto, etiquetas] = f.hecho[0];
    assert.deepEqual([que, titulo, etiquetas], ['abre', '[datos] La actualización diaria falló', ['incidente-datos']]);
    assert.ok(texto.includes(URL) && texto.includes(`despliegue: ${mala}`) && texto.includes('<!-- enso-fp:run-failed -->'));
    const g = fake({ issues: [otro, abierto] });
    await incidencia({ ...g, r, url: URL });
    assert.deepEqual(g.hecho, [['comenta', 29, `Volvió a fallar: ${URL}`]]);
  }
});

it('solo una corrida completa y buena la cierra', async () => {
  const f = fake({ issues: [otro, abierto] });
  await incidencia({ ...f, r: resultados(bien), url: URL });
  assert.deepEqual(f.hecho.map((x) => x.slice(0, 2)), [['comenta', 29], ['cierra', 29]]);
  // El archivo no corrió: ni falla ni arreglo.
  const g = fake({ issues: [abierto] });
  await incidencia({ ...g, r: resultados([job('build', 'success'), job('deploy', 'success')]), url: URL });
  assert.deepEqual(g.hecho, []);
});

it('la que llega tarde, con otra más nueva ya terminada, no cuenta un estado viejo', async () => {
  const corrida = (run_number, conclusion) => ({ run_number, conclusion, html_url: `${URL}${run_number}` });
  const casos = [
    [[], 'si'], [[corrida(91, 'failure'), corrida(90, 'success')], 'si'],
    // Una cancelada puede no haber empezado nunca: no dice cómo está el sitio.
    [[corrida(92, 'cancelled'), corrida(91, 'failure')], 'si'],
    ...['success', 'failure', 'timed_out'].map((c) => [[corrida(93, 'cancelled'), corrida(92, c), corrida(91, 'failure')], 'no']),
  ];
  for (const [corridas, vale] of casos) {
    const f = fake({ corridas });
    await turno(f);
    assert.deepEqual(f.salidas, { vale }, JSON.stringify(corridas));
  }
});
