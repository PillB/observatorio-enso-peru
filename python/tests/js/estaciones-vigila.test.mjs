// Vigilancia del control de estaciones (.github/scripts/estaciones-vigila.cjs) con un `github` de mentira.
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { test } from 'node:test';

const { run } = createRequire(import.meta.url)('../../../.github/scripts/estaciones-vigila.cjs');
const context = { repo: { owner: 'o', repo: 'r' } };
const AHORA = Date.parse('2027-01-10T02:00:00Z');
const BIEN = { PRUEBAS: 'success', REVISAR: 'success', CORRIDA: 'https://c.test/1' };

/** Un repositorio con el documento publicado (o el error que daría pedirlo) y sus issues. */
function mundo(doc, issues = []) {
  const hechos = [], pedidos = [];
  const busca = (n) => issues.find((i) => i.number === n);
  const github = { rest: {
    repos: { getContent: async (p) => {
      pedidos.push(`${p.ref}/${p.path}`);
      if (doc instanceof Error) throw doc;
      return { data: JSON.stringify(doc) };
    } },
    issues: {
      listForRepo: async (p) => ({ data: issues.filter((i) => i.state !== 'closed' && i.labels.includes(p.labels)) }),
      create: async (p) => { hechos.push('abre'); issues.push({ number: 7, ...p }); },
      createComment: async () => { hechos.push('comenta'); },
      update: async (p) => { hechos.push(p.state || 'actualiza'); Object.assign(busca(p.issue_number), p); },
    },
  } };
  return { mira: (env = BIEN) => run({ github, context, core: { info() {} }, env, ahora: AHORA }), hechos, pedidos, issues };
}
const doc = (horas = 1, avisos = []) => ({ generadoEn: new Date(AHORA - horas * 36e5).toISOString(), hasta: '2027-01-08', avisos });
const noEsta = Object.assign(new Error('Not Found'), { status: 404 });

test('36 horas no avisa y un minuto más sí, también desde el vigilante', async () => {
  const justo = mundo(doc(36)), pasado = mundo(doc(36 + 1 / 60));
  await justo.mira({});
  await pasado.mira({});
  assert.deepEqual([justo.hechos, pasado.hechos], [[], ['abre']]);
  assert.deepEqual(justo.pedidos, ['data-estaciones/pluviometros.json']);
  assert.deepEqual(pasado.issues[0].labels, ['incidente-datos']);
});

for (const [que, env] of [['las pruebas (failure)', { ...BIEN, PRUEBAS: 'failure' }], ['la revisión (cancelled)', { ...BIEN, REVISAR: 'cancelled' }]]) {
  test(`si no terminó bien se dice qué: ${que}`, async () => {
    const m = mundo(doc());
    await m.mira(env);
    assert.deepEqual(m.hechos, ['abre']);
    assert.ok(m.issues[0].body.startsWith(`Falló la corrida https://c.test/1: ${que}.\n`), m.issues[0].body);
  });
}

test('la primera corrida que falla avisa aunque la rama todavía no exista', async () => {
  const falla = mundo(noEsta), vigilante = mundo(noEsta);
  await falla.mira({ ...BIEN, REVISAR: 'failure' });
  await vigilante.mira({});
  assert.deepEqual([falla.hechos, vigilante.hechos], [['abre'], []]);
});

test('no poder leer la rama no se toma por silencio', async () => {
  await assert.rejects(mundo(Object.assign(new Error('Server Error'), { status: 500 })).mira({}), /Server Error/);
});

test('un aviso que se arregla solo no molesta y uno desconocido sí', async () => {
  const unaNoche = ['satelite_incompleto', 'satelite_ilegible', 'capa_sin_respuesta', 'capas_a_medias', 'sumas_no_cuadran',
    'faltan_codigos', 'sin_dueno', 'filas_vacias'];
  const pasajero = mundo(doc(1, unaNoche.map((c) => `${c}: 2027-01-08 trae 30 de 48`)));
  const nuevo = mundo(doc(1, ['satelite_incompleto: x', 'algo_nuevo: `@todos`\nmira ##[error]y', 'otro: enso-fp:site-stale']));
  await pasajero.mira();
  await nuevo.mira();
  assert.deepEqual([pasajero.hechos, nuevo.hechos], [[], ['abre']]);
  assert.match(nuevo.issues[0].body, /^- `algo_nuevo: {2}@todos {2}mira # #\[error\]y`$/m);
  assert.doesNotMatch(nuevo.issues[0].body, /satelite_incompleto/);
  assert.deepEqual(nuevo.issues[0].body.match(/enso-fp:[\w-]+/g), ['enso-fp:estaciones'], 'solo su propia marca: con otra, el vigilante del sitio lo cerraría');
});

test('una falla pequeña que ya salió varias noches sí avisa', async () => {
  const m = mundo(doc(1, ['satelite_incompleto: x', 'se_repite: satelite_incompleto salió en 3 de las últimas 5 noches']));
  await m.mira();
  assert.deepEqual(m.hechos, ['abre']);
  assert.match(m.issues[0].body, /se_repite: satelite_incompleto salió en 3/);
});

test('con más de diez avisos dice cuántos faltan', async () => {
  const m = mundo(doc(1, Array.from({ length: 12 }, (_, i) => `algo_${i}: x`)));
  await m.mira();
  assert.equal(m.issues[0].body.match(/^- `algo_/gm).length, 10);
  assert.match(m.issues[0].body, /^- y 2 más, en `pluviometros\.json`$/m);
});

test('el mismo problema no se repite, uno distinto actualiza el texto, y solo una corrida buena cierra', async () => {
  const issues = [];
  await mundo(doc(40), issues).mira({});
  const igual = mundo(doc(40), issues), otro = mundo(doc(50), issues), vigilante = mundo(doc(), issues), buena = mundo(doc(), issues);
  await igual.mira({});
  await otro.mira({});
  await vigilante.mira({});
  await buena.mira();
  assert.deepEqual([igual.hechos, otro.hechos, vigilante.hechos, buena.hechos], [[], ['actualiza'], [], ['comenta', 'closed']]);
  assert.equal(issues.length, 1);
});

test('no toca los issues de otras vigilancias', async () => {
  const m = mundo(doc(), [{ number: 1, body: '<!-- enso-fp:tablero-callado -->', labels: ['incidente-datos'] }]);
  await m.mira();
  assert.deepEqual(m.hechos, []);
});
