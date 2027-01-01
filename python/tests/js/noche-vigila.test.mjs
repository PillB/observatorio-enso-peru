// Vigilancia de las cuentas de GLP de cada noche (.github/scripts/noche-vigila.cjs) con un `github` de mentira.
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { test } from 'node:test';

const { run } = createRequire(import.meta.url)('../../../.github/scripts/noche-vigila.cjs');
const context = { repo: { owner: 'o', repo: 'r' } };
const error = (status) => Object.assign(new Error(`HTTP ${status}`), { status });
const con = (...noches) => ({ noches: Object.fromEntries(noches.map((n) => [n, {}])) });
const MARCA = '<!-- enso-fp:glp-noche -->';
const OTRO = { number: 3, state: 'open', labels: ['incidente-datos'], body: '<!-- enso-fp:combustibles -->' };

/** ``rama`` e ``interruptor``: el documento, un texto crudo o un error. ``subidas``: cuántos commits tocaron el archivo, o un error. */
async function corre({ rama, interruptor = { activo: true }, subidas = 0, issues = [], ahora = '2027-03-06T12:00:00Z' }) {
  const hechos = [], dice = [];
  const github = { rest: {
    repos: {
      getContent: async ({ path, ref }) => {
        const que = ref === 'data-combustibles' && path === 'glp-noche.json' ? rama : path === 'config/glp-noche.json' && !ref ? interruptor : assert.fail(`${ref}/${path}`);
        if (que instanceof Error) throw que;
        return { data: typeof que === 'string' ? que : JSON.stringify(que) };
      },
      listCommits: async (p) => { assert.equal(`${p.sha}/${p.path}`, 'data-combustibles/glp-noche.json'); if (subidas instanceof Error) throw subidas; return { data: Array(subidas).fill({}) }; },
    },
    issues: {
      listForRepo: async () => ({ data: issues.filter((i) => i.state !== 'closed') }),
      create: async (p) => { hechos.push('abre'); issues.push({ number: 7, ...p }); },
      createComment: async (p) => { hechos.push('comenta'); dice.push(p.body); },
      update: async (p) => { hechos.push(p.state || 'actualiza'); Object.assign(issues.find((i) => i.number === p.issue_number), p); },
    },
  } };
  await run({ github, context, core: { info: (t) => dice.push(t) }, ahora: Date.parse(ahora) });
  return { hechos, issues, dice };
}
const abierta = () => ({ number: 7, state: 'open', labels: ['incidente-datos'], body: `algo\n\n${MARCA}` });

test('antes de la primera noche calla, con rama o sin ella', async () => {
  for (const subidas of [0, error(404)]) assert.deepEqual((await corre({ rama: error(404), subidas })).hechos, []);
});

test('32: la noche del 5 termina a las 5:00 UTC del 6; a las 72 horas justas no avisa y un minuto después sí', async () => {
  assert.deepEqual((await corre({ rama: con('2027-03-04', '2027-03-05'), ahora: '2027-03-09T05:00:00Z' })).hechos, []);
  const m = await corre({ rama: con('2027-03-04', '2027-03-05'), issues: [{ ...OTRO }], ahora: '2027-03-09T05:01:00Z' });
  assert.deepEqual(m.hechos, ['abre']);
  assert.match(m.issues[1].body, /noche del|2027-03-05/);
  assert.match(m.issues[1].body, /enso-fp:glp-noche/);
});

test('32: en año nuevo cuenta igual', async () => {
  assert.deepEqual((await corre({ rama: con('2027-12-31'), ahora: '2028-01-03T12:00:00Z' })).hechos, []);
  assert.deepEqual((await corre({ rama: con('2027-12-31'), ahora: '2028-01-04T12:00:00Z' })).hechos, ['abre']);
});

test('33: un archivo que estaba y ya no está avisa', async () => {
  const m = await corre({ rama: error(404), subidas: 1 });
  assert.deepEqual(m.hechos, ['abre']);
  assert.match(m.issues[0].body, /ya no está/);
});

test('26: un archivo dañado, sin noches o con una noche futura avisa', async () => {
  for (const rama of ['{"noches": {"2027', {}, con(), { noches: null }, con('ayer'), con('2027-03-09')]) assert.deepEqual((await corre({ rama })).hechos, ['abre'], JSON.stringify(rama));
});

test('no poder leer la rama no se toma por silencio ni por buena noticia', async () => {
  for (const o of [{ rama: error(500) }, { rama: error(404), subidas: error(500) }, { rama: con('2027-03-05'), interruptor: error(500) }]) await assert.rejects(corre({ ...o, issues: [abierta()] }), /500/);
});

test('no repite el aviso, lo actualiza si cambia el motivo y lo cierra cuando vuelve, sin tocar el de los precios', async () => {
  const viejo = { rama: con('2027-02-20') };
  const uno = await corre({ ...viejo, issues: [{ ...OTRO }] });
  assert.deepEqual((await corre({ ...viejo, issues: uno.issues })).hechos, []);
  assert.deepEqual((await corre({ rama: '{', issues: uno.issues })).hechos, ['actualiza']);
  const fin = await corre({ rama: con('2027-03-05'), issues: uno.issues });
  assert.deepEqual(fin.hechos, ['comenta', 'closed']);
  assert.equal(fin.issues[0].state, 'open');
});

test('34: apagadas no avisan, y cierran el aviso diciendo por qué; un interruptor roto no las da por apagadas', async () => {
  const apagado = { rama: con('2027-02-20'), interruptor: { activo: false } };
  assert.deepEqual((await corre(apagado)).hechos, []);
  const m = await corre({ ...apagado, issues: [abierta()] });
  assert.deepEqual(m.hechos, ['comenta', 'closed']);
  assert.match(m.dice.join(), /se apagaron/);
  for (const interruptor of ['{', {}, error(404)]) assert.deepEqual((await corre({ rama: con('2027-02-20'), interruptor })).hechos, ['abre']);
});
