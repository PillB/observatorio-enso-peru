// Pruebas del vigilante (.github/scripts/watchdog.cjs) con un `github` y un `fetch` de mentira.
// Se corren con `node --test` (las lanza tests/test_watchdog.py).
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { describe, it } from 'node:test';

const require = createRequire(import.meta.url);
const { run, HEARTBEAT_MAX_HOURS, PROBE_MAX_DAYS, SCHEDULED } = require('../../../.github/scripts/watchdog.cjs');

const NOW = Date.parse('2026-10-22T12:00:00Z');
const ago = (h) => new Date(NOW - h * 36e5).toISOString().replace('.000Z', '+00:00');
const context = { repo: { owner: 'o', repo: 'r' }, payload: { repository: { default_branch: 'main' } } };
const notFound = () => Object.assign(new Error('Not Found'), { status: 404 });

function beat(hours, extra = {}) {
  return {
    schema: 'enso-relay-heartbeat/1', at: ago(hours), result: 'ok', reachable: '9/11',
    collector: { host: 'MacBook-de-Zoraidina.local', kit: '2026.10.3', runner: 'collector_service/1' }, ...extra,
  };
}

// Corrida de la sonda semanal en main.
const probeRun = (hours, extra = {}) => ({
  head_branch: 'main', event: 'schedule', status: 'completed', conclusion: 'success', created_at: ago(hours), ...extra,
});

// GitHub de mentira: `branches` da el latido de cada rama (un objeto, un Error o nada → 404); `runs`, las corridas
// de cada flujo (por omisión, una sonda semanal buena de hace 2 días).
// ``jobs``: cómo terminó cada trabajo de una corrida, por su ``id``; por omisión, los cuatro bien.
const trabajos = (de) => Object.entries({ corrida: 'success', incidencias: 'success', pruebas: 'success', aviso: 'success', ...de })
  .map(([name, c]) => ({ name, conclusion: c === 'en cola' ? 'cancelled' : c, steps: c === 'en cola' || c === 'skipped' ? [] : [{}] }));
function fake({ branches = {}, issues = [], runs = {}, jobs = {} } = {}) {
  const byWorkflow = { 'probe-sources.yml': [probeRun(48)], ...Object.fromEntries(Object.keys(SCHEDULED).map((k) => [k, [probeRun(20)]])), ...runs };
  const calls = [];
  const all = issues.map((i) => ({ state: 'open', updated_at: ago(1), ...i }));
  const github = {
    rest: {
      actions: {
        enableWorkflow: async () => {},
        listWorkflowRuns: async (p) => ({ data: { workflow_runs: byWorkflow[p.workflow_id] || [] } }),
        listJobsForWorkflowRun: async (p) => ({ data: { jobs: jobs[p.run_id] || trabajos() } }),
        createWorkflowDispatch: async (p) => { calls.push(['dispatch', p.ref, p.workflow_id]); },
      },
      issues: {
        listForRepo: async (p) => {
          assert.equal(p.labels, 'incidente-datos');
          return { data: all.filter((i) => i.state === 'open') };
        },
        create: async (p) => {
          const i = { number: 100 + all.length, state: 'open', updated_at: ago(0), ...p };
          all.push(i);
          calls.push(['create', i.number, p.title, p.body, p.labels]);
          return { data: i };
        },
        createComment: async (p) => { calls.push(['comment', p.issue_number, p.body]); },
        update: async (p) => {
          Object.assign(all.find((i) => i.number === p.issue_number), p);
          calls.push(['update', p.issue_number, p.state]);
        },
      },
      repos: {
        getContent: async (p) => {
          assert.equal(p.path, 'heartbeat.json');
          const hb = branches[p.ref];
          if (hb === undefined) throw notFound();
          if (hb instanceof Error) throw hb;
          const text = typeof hb === 'string' ? hb : JSON.stringify(hb);
          return { data: { content: Buffer.from(text).toString('base64').replace(/(.{60})/g, '$1\n'), encoding: 'base64' } };
        },
      },
    },
  };
  return { github, calls, issues: all };
}

function core() {
  const c = { warnings: [], failed: [] };
  return Object.assign(c, { info() {}, warning: (m) => c.warnings.push(m), setFailed: (m) => c.failed.push(m) });
}

const site = (hours) => async () => ({ ok: true, json: async () => ({ generatedAt: ago(hours), publicationId: 'pub-1', health: { worst: 'warning' } }) });
const env = { SITE_URL: 'https://sitio.example/', MAX_AGE_HOURS: '30' };
const go = (f, c = core(), extra = {}) => run({ github: f.github, context, core: c, fetch: site(2), env, now: NOW, ...extra });

describe('vigilante: latidos de los recolectores', () => {
  it('un latido de 50 h en data-peru abre un issue con el recolector y el resultado, sin el nombre del equipo', async () => {
    const f = fake({ branches: { 'data-peru': beat(50, { result: 'sin-fuentes', reachable: '0/11' }) } });
    await go(f);
    const created = f.calls.filter((c) => c[0] === 'create');
    assert.equal(created.length, 1);
    const [, , title, body, labels] = created[0];
    assert.match(title, /recolector del Perú/);
    assert.deepEqual(labels, ['incidente-datos']);
    assert.ok(body.includes('<!-- enso-fp:collector-silent-data-peru -->'));
    for (const s of ['recolector del Perú', '2026.10.3', 'sin-fuentes', '0/11', 'hace 50 horas']) assert.ok(body.includes(s), s);
    assert.ok(!f.calls.some((c) => JSON.stringify(c).includes('Zoraidina')), 'el issue es público: no nombra el equipo');
    assert.ok(!f.calls.some((c) => c[0] === 'dispatch'), 'el sitio está al día: no se relanza');
  });

  it('un latido reciente cierra el issue abierto, con un comentario', async () => {
    const f = fake({
      branches: { 'data-peru': beat(3) },
      issues: [{ number: 7, body: 'callado\n\n<!-- enso-fp:collector-silent-data-peru -->' }],
    });
    await go(f);
    assert.deepEqual(f.calls.map((c) => c.slice(0, 2)), [['comment', 7], ['update', 7]]);
    assert.match(f.calls[0][2], /volvió a latir/);
    assert.equal(f.issues[0].state, 'closed');
  });

  it('una rama que no existe (404) no se revisa', async () => {
    const f = fake({ issues: [{ number: 7, body: '<!-- enso-fp:collector-silent-data-n8n -->' }] });
    await go(f);
    assert.deepEqual(f.calls, []);
  });

  it('mientras sigue callado recuerda una vez al día, sin abrir otro issue', async () => {
    const issue = { number: 8, body: '<!-- enso-fp:collector-silent-data-n8n -->' };
    const hb = beat(60, { collector: { kind: 'n8n', host: 'n8n-aws', workflow: 'enso-n8n-recolector' } });
    let f = fake({ branches: { 'data-n8n': hb }, issues: [{ ...issue, updated_at: ago(5) }] });
    await go(f);
    assert.deepEqual(f.calls, []);
    f = fake({ branches: { 'data-n8n': hb }, issues: [{ ...issue, updated_at: ago(25) }] });
    await go(f);
    assert.deepEqual(f.calls.map((c) => c.slice(0, 2)), [['comment', 8]]);
    assert.ok(f.calls[0][2].includes('flujo de n8n') && f.calls[0][2].includes('enso-n8n-recolector'));
  });

  it('un latido ilegible cuenta como callado; un error de la API no abre ni cierra nada', async () => {
    const f = fake({ branches: { 'data-peru': 'no es json', 'data-n8n': Object.assign(new Error('boom'), { status: 500 }) } });
    const c = core();
    await go(f, c);
    assert.deepEqual(f.calls.map((x) => x[0]), ['create']);
    assert.ok(f.calls[0][3].includes('no tiene fecha legible'));
    assert.ok(c.warnings.some((w) => w.includes('data-n8n')));
  });

  it(`el límite es de ${HEARTBEAT_MAX_HOURS} horas, como RELAY_STALE_HOURS en el pipeline`, async () => {
    const f = fake({ branches: { 'data-peru': beat(HEARTBEAT_MAX_HOURS - 1), 'data-n8n': beat(HEARTBEAT_MAX_HOURS + 1) } });
    await go(f);
    const created = f.calls.filter((c) => c[0] === 'create');
    assert.equal(created.length, 1);
    assert.ok(created[0][3].includes('collector-silent-data-n8n'));
  });
});

describe('vigilante: antigüedad del sitio (como antes)', () => {
  it('un sitio de 40 h relanza el flujo diario y abre su issue; los latidos se revisan igual', async () => {
    const f = fake({ branches: { 'data-peru': beat(50) } });
    await go(f, core(), { fetch: site(40) });
    assert.deepEqual(f.calls.filter((c) => c[0] === 'dispatch'), [['dispatch', 'main', 'observatory.yml']]);
    const bodies = f.calls.filter((c) => c[0] === 'create').map((c) => c[3]);
    assert.equal(bodies.length, 2);
    assert.ok(bodies[0].includes('enso-fp:site-stale') && bodies[0].includes('se relanzó la actualización'));
    assert.ok(bodies[1].includes('enso-fp:collector-silent-data-peru'));
  });

  it('una corrida de prueba en otra rama (no despliega) no impide relanzar main', async () => {
    const branchRun = { head_branch: 'claude/x', event: 'workflow_dispatch', status: 'in_progress', created_at: ago(1) };
    const f = fake({ runs: { 'observatory.yml': [branchRun] } });
    await go(f, core(), { fetch: site(40) });
    assert.deepEqual(f.calls.filter((c) => c[0] === 'dispatch'), [['dispatch', 'main', 'observatory.yml']]);
    const g = fake({ runs: { 'observatory.yml': [{ ...branchRun, head_branch: 'main' }] } });
    await go(g, core(), { fetch: site(40) });
    assert.deepEqual(g.calls.filter((c) => c[0] === 'dispatch'), []);
  });

  it('un sitio al día cierra el issue del sitio atrasado', async () => {
    const f = fake({ issues: [{ number: 3, body: '<!-- enso-fp:site-stale -->' }] });
    await go(f);
    assert.deepEqual(f.calls.map((c) => c.slice(0, 2)), [['comment', 3], ['update', 3]]);
  });

  it('sin SITE_URL falla el paso, pero revisa los latidos', async () => {
    const f = fake({ branches: { 'data-peru': beat(50) } });
    const c = core();
    await go(f, c, { env: { MAX_AGE_HOURS: '30' } });
    assert.equal(c.failed.length, 1);
    assert.equal(f.calls.filter((x) => x[0] === 'create').length, 1);
  });

  it('si una revisión lanza un error, la otra corre y el paso falla', async () => {
    const f = fake({ branches: { 'data-peru': beat(50) } });
    f.github.rest.actions.listWorkflowRuns = async () => { throw new Error('API caída'); };
    await assert.rejects(go(f, core(), { fetch: site(40) }), /API caída/);
    assert.equal(f.calls.filter((x) => x[0] === 'create' && x[3].includes('collector-silent')).length, 1);
  });
});

describe('vigilante: los demás flujos programados', () => {
  const said = (f) => f.calls.filter((c) => c[0] !== 'dispatch');
  const fp = (file) => `<!-- enso-fp:scheduled-${file} -->`;
  const DRIFT = 'drift-audit.yml';

  it('si la prueba semanal de n8n falló, abre un issue una sola vez', async () => {
    const f = fake({ runs: { 'n8n.yml': [probeRun(5, { status: 'in_progress', conclusion: null }), probeRun(30, { conclusion: 'failure' }), probeRun(200)] } });
    await go(f);
    await go(f);
    assert.deepEqual(said(f).map((c) => c[0]), ['create']);
    assert.match(said(f)[0][3], /falló el/);
    assert.ok(said(f)[0][3].includes(fp('n8n.yml')));
  });

  it('una corrida cancelada o la de un PR no dice nada: vale la anterior', async () => {
    const before = [probeRun(1, { conclusion: 'cancelled' }), probeRun(2, { event: 'pull_request', conclusion: 'failure' })];
    const good = fake({ runs: { 'n8n.yml': [...before, probeRun(30)] } });
    await go(good);
    assert.deepEqual(said(good), []);
    const bad = fake({ runs: { 'n8n.yml': [...before, probeRun(30, { conclusion: 'failure' })] } });
    await go(bad);
    assert.equal(said(bad).length, 1);
  });

  for (const [file, { days }] of Object.entries(SCHEDULED)) {
    it(`${file}: avisa si no corre en ${days} días, y no antes`, async () => {
      for (const [age, opens] of [[days - 0.1, 0], [days + 0.1, 1]]) {
        const f = fake({ runs: { [file]: [probeRun(age * 24)] } });
        await go(f);
        assert.equal(said(f).length, opens, `${age} días`);
      }
      const never = fake({ runs: { [file]: [] } });
      await go(never);
      assert.match(said(never)[0][3], /ninguna corrida/);
    });
  }

  it('lo que la auditoría de deriva halló y contó en su issue no abre otro; si se rompió antes de contarlo, sí', async () => {
    const own = { number: 5, body: 'halló algo\n\n<!-- enso-fp:drift-audit -->' };
    const run = (conclusion) => ({ [DRIFT]: [probeRun(3, { conclusion })] });
    const told = fake({ runs: run('failure'), issues: [{ ...own, updated_at: ago(2) }] });
    await go(told);
    assert.deepEqual(said(told), []);
    for (const [conclusion, issues] of [['failure', []], ['failure', [{ ...own, updated_at: ago(100) }]], ['timed_out', []], ['startup_failure', []]]) {
      const f = fake({ runs: run(conclusion), issues });
      await go(f);
      assert.equal(said(f).length, 1, `${conclusion} ${issues.length}`);
    }
  });

  it('el issue de las pruebas no tapa la falla del trabajo que escribe las incidencias', async () => {
    const own = { number: 6, body: 'fallan dos\n\n<!-- enso-fp:pruebas-tras-publicar -->', updated_at: ago(2) };
    const runs = { 'despues-de-publicar.yml': [probeRun(3, { id: 77, conclusion: 'failure' })] };
    for (const [de, abre] of [[{}, 0], [{ incidencias: 'skipped' }, 0], [{ incidencias: 'failure' }, 1], [{ aviso: 'failure' }, 1]]) {
      const f = fake({ runs, issues: [own], jobs: { 77: trabajos({ pruebas: 'failure', ...de }) } });
      await go(f);
      assert.equal(said(f).length, abre, JSON.stringify(de));
    }
  });

  // Una publicación que otra reemplazó en la cola, o que no salió, deja una corrida que termina bien sin haber probado nada.
  const nada = trabajos({ incidencias: 'skipped', pruebas: 'skipped', aviso: 'skipped' });
  const tras = (...conclusiones) => ({ 'despues-de-publicar.yml': conclusiones.map((conclusion, i) => probeRun(3 + i, { id: i + 1, conclusion })) });
  for (const [que, corridas, jobs, abre] of [
    ['una suite que falló y no se contó', ['success', 'failure'], { 1: nada, 2: trabajos({ pruebas: 'failure', aviso: 'failure' }) }, /falló el 2026-10-22T08/],
    ['una suite que pasó su límite de tiempo', ['success', 'cancelled'], { 1: nada, 2: trabajos({ pruebas: 'cancelled', aviso: 'skipped' }) }, /falló el 2026-10-22T08/],
    ['una suite que otra reemplazó en la espera', ['cancelled', 'success'], { 1: trabajos({ pruebas: 'en cola', aviso: 'skipped' }) }, null],
    ['unas incidencias que fallaron y ya se repusieron', ['success', 'success', 'failure'],
      { 1: nada, 2: trabajos({ pruebas: 'skipped', aviso: 'skipped' }), 3: trabajos({ incidencias: 'failure' }) }, null],
    ['unas incidencias que fallaron y no se han repuesto', ['success', 'failure', 'success'],
      { 1: nada, 2: trabajos({ incidencias: 'failure', pruebas: 'skipped', aviso: 'skipped' }) }, /falló el 2026-10-22T08/],
    ['un flujo mal escrito, que no llega a tener trabajos', ['startup_failure', 'success'], { 1: [] }, /falló el 2026-10-22T09/],
    ['el mismo flujo, ya corregido', ['success', 'startup_failure', 'success'], { 1: nada, 2: [] }, null],
  ]) {
    it(`la revisión de después de publicar: ${que}`, async () => {
      const f = fake({ runs: tras(...corridas), jobs });
      await go(f);
      if (abre) assert.match(said(f)[0]?.[3] || 'no abrió nada', abre);
      else assert.deepEqual(said(f), []);
    });
  }

  it('avisa si en dos días hubo corridas y ninguna llegó a probar el sitio', async () => {
    const f = fake({ runs: { 'despues-de-publicar.yml': [probeRun(3, { id: 1 }), probeRun(49, { id: 2 })] }, jobs: { 1: nada } });
    await go(f);
    assert.match(said(f)[0]?.[3] || 'no abrió nada', /no corre desde el 2026-10-20/);
  });

  it('cuando vuelve, lo cierra y dice la verdad: «salir bien» o solo «correr»', async () => {
    const f = fake({ issues: [{ number: 9, body: `x\n\n${fp('n8n.yml')}` }] });
    await go(f);
    assert.deepEqual(said(f).map((c) => c[0]), ['comment', 'update']);
    assert.match(said(f)[0][2], /volvió a salir bien/);
    const d = fake({ runs: { [DRIFT]: [probeRun(3, { conclusion: 'failure' })] },
      issues: [{ number: 9, body: fp(DRIFT) }, { number: 5, body: '<!-- enso-fp:drift-audit -->', updated_at: ago(2) }] });
    await go(d);
    assert.match(said(d)[0][2], /volvió a correr/);
    assert.doesNotMatch(said(d)[0][2], /bien/);
  });
});

describe('vigilante: sonda semanal del registro', () => {
  const dispatched = (f) => f.calls.filter((c) => c[0] === 'dispatch');

  it(`sin sonda buena en main en ${PROBE_MAX_DAYS} días la relanza en main`, async () => {
    const c = core();
    const f = fake({ runs: { 'probe-sources.yml': [probeRun(24 * (PROBE_MAX_DAYS + 1))] } });
    await go(f, c);
    assert.deepEqual(dispatched(f), [['dispatch', 'main', 'probe-sources.yml']]);
    assert.ok(c.warnings.some((w) => w.includes('se relanzó')));
    assert.ok(!f.calls.some((x) => x[0] === 'create'), 'no abre issue');
  });

  it('una sonda que nunca corrió en main también se relanza; las de otras ramas no cuentan', async () => {
    const f = fake({ runs: { 'probe-sources.yml': [probeRun(2, { head_branch: 'claude/x', event: 'push' })] } });
    await go(f);
    assert.deepEqual(dispatched(f), [['dispatch', 'main', 'probe-sources.yml']]);
  });

  it('una sonda buena reciente, una en curso o una relanzada hoy no se relanzan', async () => {
    for (const runs of [[probeRun(24 * (PROBE_MAX_DAYS - 1))],
      [probeRun(1, { status: 'in_progress', conclusion: null }), probeRun(24 * 30)],
      [probeRun(3, { event: 'workflow_dispatch', conclusion: 'failure' }), probeRun(24 * 30)]]) {
      const c = core();
      const f = fake({ runs: { 'probe-sources.yml': runs } });
      await go(f, c);
      assert.deepEqual(dispatched(f), [], JSON.stringify(runs));
      if (runs[0].conclusion === 'failure') assert.ok(c.warnings.some((w) => w.includes('failure')));
    }
  });
});
