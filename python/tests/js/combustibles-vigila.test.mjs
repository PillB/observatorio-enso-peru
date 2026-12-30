// Vigilancia de los precios de combustible (.github/scripts/combustibles-vigila.cjs) con un `github` y un sitio de mentira.
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { test } from 'node:test';

const { run } = createRequire(import.meta.url)('../../../.github/scripts/combustibles-vigila.cjs');
const context = { repo: { owner: 'o', repo: 'r' } };
const AHORA = Date.parse('2027-01-10T12:00:00Z');
const hace = (horas) => new Date(AHORA - horas * 36e5).toISOString();
const doc = (leido, registros = leido) => ({ leidoEn: hace(leido), registrosHasta: hace(registros) });
const error = (status) => Object.assign(new Error(`HTTP ${status}`), { status });

/** ``enSitio``: el documento que muestra, 404 o un error de red. ``subidas``: hace cuántas horas se guardó cada archivo en la rama. */
function mundo({ rama, enSitio = rama, subidas = [], issues = [] }) {
  const hechos = [], pedidos = [];
  const github = { rest: {
    repos: {
      getContent: async (p) => { pedidos.push(`${p.ref}/${p.path}`); if (rama instanceof Error) throw rama; return { data: typeof rama === 'string' ? rama : JSON.stringify(rama) }; },
      listCommits: async (p) => ({ data: subidas.map(hace).filter((t) => (!p.since || t >= p.since) && t <= p.until) }),
    },
    issues: {
      listForRepo: async (p) => ({ data: issues.filter((i) => i.state !== 'closed' && i.labels.includes(p.labels)) }),
      create: async (p) => { hechos.push('abre'); issues.push({ number: 7, ...p }); },
      createComment: async () => { hechos.push('comenta'); },
      update: async (p) => { hechos.push(p.state || 'actualiza'); Object.assign(issues.find((i) => i.number === p.issue_number), p); },
    },
  } };
  const fetch = async (url) => {
    pedidos.push(url);
    if (enSitio instanceof Error) throw enSitio;
    return enSitio === 404 ? { status: 404, ok: false } : { status: 200, ok: true, json: async () => enSitio };
  };
  return { mira: () => run({ github, context, core: { info() {} }, sitio: 'https://s.test', fetch, ahora: AHORA }), hechos, pedidos, issues };
}
const corre = async (o) => { const m = mundo(o); await m.mira(); return m; };

test('antes de que exista la rama calla, y no poder leerla no se toma por silencio', async () => {
  assert.deepEqual((await corre({ rama: error(404), enSitio: 404 })).hechos, []);
  await assert.rejects(mundo({ rama: error(500) }).mira(), /500/);
});

test('a las 48 horas no avisa y un minuto más sí, por cualquiera de las dos fechas', async () => {
  assert.deepEqual((await corre({ rama: doc(48) })).hechos, []);
  for (const rama of [doc(48 + 1 / 60), doc(2, 48 + 1 / 60)]) {
    const m = await corre({ rama });
    assert.deepEqual(m.hechos, ['abre']);
    assert.match(m.issues[0].body, /límite es 48 horas/);
    assert.deepEqual(m.issues[0].labels, ['incidente-datos']);
    assert.deepEqual(m.pedidos, ['data-combustibles/precios.json', 'https://s.test/tablero/combustibles/precios.json']);
  }
});

test('un archivo cortado o sin fechas avisa', async () => {
  for (const rama of ['{"leidoEn": "20', {}, { leidoEn: hace(1) }]) assert.deepEqual((await corre({ rama, enSitio: doc(1) })).hechos, ['abre']);
});

test('si el contrato rechaza cada lectura, avisa aunque la rama siga renovándose', async () => {
  const subidas = [1, 13, 25, 37];
  const nunca = await corre({ rama: doc(1), enSitio: 404, subidas });
  const seQuedo = await corre({ rama: doc(1), enSitio: doc(49.2), subidas: [...subidas, 49] });
  for (const m of [nunca, seQuedo]) assert.deepEqual(m.hechos, ['abre']);
  assert.match(seQuedo.issues[0].body, /30 horas sin recoger/);
  assert.match(nunca.issues[0].body, /^La última publicación del sitio no trae los precios/);
  assert.doesNotMatch(nunca.issues[0].body, /30 horas/, 'no se sabe desde cuándo faltan');
});

test('lo que el sitio todavía no tuvo tiempo de recoger no avisa', async () => {
  assert.deepEqual((await corre({ rama: doc(1), enSitio: 404, subidas: [1, 13] })).hechos, [], 'el primer día');
  assert.deepEqual((await corre({ rama: doc(1), enSitio: doc(37.2), subidas: [1, 37] })).hechos, [], 'la computadora estuvo apagada un día');
});

test('el mismo problema no se repite, uno distinto cambia el texto, y se cierra solo cuando el sitio ya muestra una lectura reciente', async () => {
  const issues = [{ number: 1, body: '<!-- enso-fp:estaciones -->', labels: ['incidente-datos'] }];
  const pasos = [];
  for (const o of [{ rama: doc(50) }, { rama: doc(50) }, { rama: doc(60) }, { rama: doc(1), enSitio: new Error('red') }, { rama: doc(1), enSitio: doc(72), subidas: [1] }, { rama: doc(1), enSitio: 404, subidas: [1] }, { rama: doc(1) }, { rama: doc(1) }]) pasos.push((await corre({ ...o, issues })).hechos);
  assert.deepEqual(pasos, [['abre'], [], ['actualiza'], [], [], [], ['comenta', 'closed'], []]);
  assert.deepEqual(issues.map((i) => i.state), [undefined, 'closed'], 'el de otra vigilancia no se toca');
});
