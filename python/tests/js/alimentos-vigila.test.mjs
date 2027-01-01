// Vigilancia de los datos de «Alimentos» (.github/scripts/alimentos-vigila.cjs) con un `github` y un sitio de mentira.
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { test } from 'node:test';

const { run } = createRequire(import.meta.url)('../../../.github/scripts/alimentos-vigila.cjs');
const AHORA = Date.parse('2027-01-10T12:00:00Z');
const hace = (horas) => new Date(AHORA - horas * 36e5).toISOString();
const fuente = (nombre, falla = null) => ({ id: nombre, nombre, hasta: '2027-01-08', falla: falla && { causa: 'rechaza', que: 'La fuente rechaza el pedido', quien: 'El equipo: probar desde el Perú', detalle: 'x, HTTP 403', desde: hace(1), ...falla } });
const doc = (revisado, ...fuentes) => ({ revisado: hace(revisado), fuentes });

async function mira(sitio, issues = []) {
  const hechos = [];
  const fetch = async (url) => {
    assert.equal(String(url), 'https://s.test/data/alimentos/estado.json');
    if (sitio instanceof Error) throw sitio;
    return sitio instanceof Response ? sitio : new Response(typeof sitio === 'string' ? sitio : JSON.stringify(sitio));
  };
  const github = { rest: {
    issues: {
      listForRepo: async () => ({ data: issues.filter((i) => i.state !== 'closed') }),
      create: async (p) => { hechos.push('abre'); issues.push({ number: 7, ...p }); },
      createComment: async () => { hechos.push('comenta'); },
      update: async (p) => { hechos.push(p.state || 'actualiza'); Object.assign(issues.find((i) => i.number === p.issue_number), p); },
    },
  } };
  await run({ github, context: { repo: { owner: 'o', repo: 'r' } }, core: { info() {} }, fetch, env: { SITE_URL: 'https://s.test' }, ahora: AHORA });
  return { hechos, issues };
}

test('una falla de menos de un día es pasajera; con más, se avisa con su causa, desde cuándo y quién actúa', async () => {
  assert.deepEqual((await mira(doc(0.2, fuente('SIEA', { desde: hace(24) })))).hechos, []);
  const { hechos, issues } = await mira(doc(0.2, fuente('BCRP'), fuente('SIEA', { desde: hace(24.1) })));
  assert.deepEqual(hechos, ['abre']);
  assert.match(issues[0].body, /\*\*SIEA\.\*\* La fuente rechaza el pedido, desde el 2027-01-09T11:54:00\.000Z\. Sigue lo del 2027-01-08\. Detalle: `rechaza: x, HTTP 403`\. El equipo: probar desde el Perú\./);
  assert.doesNotMatch(issues[0].body, /BCRP/);
});

test('si nadie revisa hace más de 6 horas también avisa, aunque la última vez todo estuviera bien', async () => {
  assert.deepEqual((await mira(doc(6, fuente('SIEA')))).hechos, []);
  assert.match((await mira(doc(6.1, fuente('SIEA')))).issues[0].body, /Nadie revisa las fuentes desde el/);
  for (const roto of ['{"revi', 'null', '{}', { revisado: 'ayer', fuentes: [] }]) assert.deepEqual((await mira(roto)).hechos, ['abre'], JSON.stringify(roto));
});

test('un solo issue: no repite, lo pone al día y lo cierra cuando volvió', async () => {
  const falla = doc(0.2, fuente('SIEA', { desde: hace(30) })), { issues } = await mira(falla);
  assert.deepEqual((await mira(falla, issues)).hechos, []);
  assert.deepEqual((await mira(doc(0.2, fuente('SIEA', { desde: hace(30) }), fuente('BCRP', { desde: hace(30) })), issues)).hechos, ['actualiza']);
  assert.deepEqual((await mira(doc(0.2, fuente('SIEA')), issues)).hechos, ['comenta', 'closed']);
});

test('si el sitio no da el estado también avisa: la página tampoco sabría cuándo se revisó', async () => {
  for (const [sitio, dice] of [[new Response('No se sabe cuándo se revisó', { status: 503 }), /`HTTP 503`/], [new TypeError('red'), /`red`/]]) {
    const { hechos, issues } = await mira(sitio);
    assert.deepEqual(hechos, ['abre']);
    assert.match(issues[0].body, dice);
  }
});

test('lo que dijo la fuente no puede cerrar otro issue ni nombrar a nadie', async () => {
  const { issues } = await mira(doc(0.2, fuente('SIEA', { desde: hace(30), detalle: '`@alguien` ##[error] enso-fp:tablero\n# titulo' })));
  assert.match(issues[0].body, /`rechaza: {2}@alguien {2}# #\[error\] enso-fp tablero # titulo`/);
});
