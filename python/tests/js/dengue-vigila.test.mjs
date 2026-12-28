// Vigilancia de la lista de dengue (.github/scripts/dengue-vigila.cjs) con un `github` y un sitio de mentira.
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { test } from 'node:test';

const { run } = createRequire(import.meta.url)('../../../.github/scripts/dengue-vigila.cjs');
const context = { repo: { owner: 'o', repo: 'r' } };
const error = (status) => Object.assign(new Error(`HTTP ${status}`), { status });

/** `rama`: lo que contesta GitHub al pedir el resumen: un texto, null si no existe (404) o un error. `listas`: cuándo se guardó en
 * la rama cada lista; GitHub devuelve las que caen entre `since` y `until`. */
function mundo(issues = []) {
  const hechos = [], pedidos = [];
  const rest = {
    issues: {
      listForRepo: async () => ({ data: issues.filter((i) => i.state !== 'closed') }),
      create: async (p) => { hechos.push('abre'); issues.push({ number: 7, body: p.body, labels: p.labels }); },
      createComment: async (p) => { hechos.push('comenta'); m.comentarios.push(p.body); },
      update: async ({ issue_number: n, state, body }) => {
        if (state) hechos.push(state);
        Object.assign(issues.find((i) => i.number === n), state ? { state } : { body });
      },
    },
  };
  const m = { hechos, issues, pedidos, comentarios: [], listas: [], mira: async (rama, ahora, mas = {}) => {
    rest.repos = { getContent: async (p) => {
      pedidos.push(`${p.ref}:${p.path}`);
      if (rama === null) throw error(404);
      if (rama instanceof Error) throw rama;
      return { data: rama };
    }, listCommits: async (p) => {
      assert.deepEqual([p.sha, p.path], ['data-dengue', 'publico/resumen.json']);
      return { data: m.listas.map((f) => Date.parse(f)).filter((f) => f >= Date.parse(p.since || 0) && f <= Date.parse(p.until)) };
    } };
    await run({ github: { rest }, context, core: { info() {} }, ahora: Date.parse(ahora), ...mas });
  } };
  return m;
}
const con = (corte, ...codigos) => JSON.stringify({ corte, generadoEn: `${corte}T20:00:00Z`, avisos: codigos.map((codigo) => ({ codigo, texto: `texto de ${codigo}` })) });
const HOY = '2026-12-28T20:00:00-05:00';

test('lee el resumen de la rama, no uno que la corrida dejó en su disco', async () => {
  const m = mundo();
  await m.mira(con('2026-12-28'), HOY);
  assert.deepEqual([m.pedidos, m.hechos], [['data-dengue:publico/resumen.json'], []]);
});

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

test('un salto del total del país, o un departamento contado dos veces, abre la incidencia: nadie más lo comprueba', async () => {
  for (const codigo of ['den-pais-salta', 'den-doble']) {
    const m = mundo();
    await m.mira(con('2026-12-28', codigo), HOY);
    assert.deepEqual(m.hechos, ['abre'], codigo);
    assert.match(m.issues[0].body, new RegExp(`texto de ${codigo}`));
  }
});

test('si la corrida falló por algo que no es la fuente, avisa aunque la lista esté al día y no cierra nada', async () => {
  const issues = [];
  await mundo(issues).mira(con('2026-12-28'), HOY, { fallo: 'publicar' });
  assert.match(issues[0].body, /falló en «publicar», y no por la fuente/);
  const otra = mundo(issues);
  await otra.mira(con('2026-12-28'), HOY, { fallo: 'publicar' });
  assert.deepEqual(otra.hechos, []);
});

test('sin resumen, con uno dañado o con una fecha ilegible, avisa', async () => {
  for (const rama of [null, '', '{"corte":', JSON.stringify({ avisos: [] }), JSON.stringify({ corte: 'ayer', avisos: [] })]) {
    const m = mundo();
    await m.mira(rama, HOY);
    assert.deepEqual(m.hechos, ['abre'], String(rama));
  }
});

test('si GitHub no contesta, la corrida falla: no se toma por «no hay lista» ni por «todo bien»', async () => {
  const m = mundo();
  await assert.rejects(m.mira(error(503), HOY), /HTTP 503/);
  assert.deepEqual(m.hechos, []);
});

test('no abre dos veces, se cierra al arreglarse y no toca otros issues', async () => {
  const issues = [{ number: 1, body: '<!-- enso-fp:tablero-ingesta -->' }];
  await mundo(issues).mira(con('2026-12-10'), HOY);
  const otra = mundo(issues);
  await otra.mira(con('2026-12-10'), '2026-12-29T20:00:00-05:00');  // «hace 19 días» en vez de 18: es el mismo motivo
  assert.deepEqual(otra.hechos, []);
  const vuelve = mundo(issues);
  await vuelve.mira(con('2026-12-28'), HOY, { bien: true });
  assert.deepEqual(vuelve.hechos, ['comenta', 'closed']);
  assert.equal(issues[0].state, undefined);
});

test('solo lo cierra una corrida que terminó bien: ni con la fuente caída ni el vigilante de cada 6 horas', async () => {
  const issues = [];
  await mundo(issues).mira(con('2026-12-28'), HOY, { fallo: 'publicar' });
  for (const [mas, hechos] of [[{ fallo: '', bien: false }, []], [{ esperaLaPrimera: true }, []], [{ fallo: '', bien: true }, ['comenta', 'closed']]]) {
    const m = mundo(issues);
    await m.mira(con('2026-12-28'), HOY, mas);
    assert.deepEqual(m.hechos, hechos, JSON.stringify(mas));
  }
});

test('si ya está abierto y aparece otro motivo, lo comenta una vez y solo ese', async () => {
  const issues = [], dos = con('2026-12-28', 'den-peor-que-el-mapa', 'den-borrado');
  await mundo(issues).mira(con('2026-12-28', 'den-peor-que-el-mapa'), HOY);
  const m = mundo(issues);
  await m.mira(dos, HOY, { bien: true });
  await m.mira(dos, HOY, { bien: true });
  assert.deepEqual(m.hechos, ['comenta']);
  assert.match(m.comentarios[0], /texto de den-borrado/);
  assert.doesNotMatch(m.comentarios[0], /den-peor-que-el-mapa/);
  assert.match(issues[0].body, /texto de den-borrado[^]*texto de den-peor-que-el-mapa[^]*enso-fp:tablero-dengue/);
});

test('el mismo distrito que cambia otra vez es otro motivo, y el mismo cambio con otros días no', async () => {
  const issues = [], de = (corte) => JSON.stringify({ ...JSON.parse(con('2026-12-28')), avisos: [{ codigo: 'den-salto', texto: `Tacna, Tacna: 2 veces lo que tenía el corte del ${corte}.` }] });
  await mundo(issues).mira(de('24/12/2026'), HOY);
  const m = mundo(issues);
  await m.mira(de('24/12/2026'), HOY);
  assert.deepEqual(m.hechos, []);
  await m.mira(de('27/12/2026'), HOY);
  assert.deepEqual(m.hechos, ['comenta']);
});

test('el vigilante de cada 6 horas abre si el flujo dejó de correr y calla antes de la primera lista', async () => {
  for (const [rama, hechos] of [[null, []], [con('2026-12-10'), ['abre']], [con('2026-12-28'), []]]) {
    const m = mundo();
    await m.mira(rama, HOY, { esperaLaPrimera: true });
    assert.deepEqual(m.hechos, hechos);
  }
});

test('avisa si el sitio dejó de recoger la lista, y no si la rama se acaba de poner al día', async () => {
  const ahora = '2026-12-28T21:00:00Z', rama = con('2026-12-28');  // la rama se rehízo hace una hora, como todos los días
  const sitio = (respuesta) => ({ sitio: 'https://sitio.example', fetch: async (url) => {
    assert.equal(url, 'https://sitio.example/tablero/dengue/resumen.json');
    if (respuesta === 'caído') throw new TypeError('fetch failed');
    return { status: respuesta ? 200 : 404, ok: Boolean(respuesta), json: async () => ({ generadoEn: respuesta }) };
  } });
  const suya = '2026-12-24T20:03:00Z', justo = '2026-12-27T08:59:00Z', reciente = '2026-12-27T09:01:00Z';
  for (const [respuesta, listas, hechos] of [
    ['2026-12-24T20:00:00Z', [suya, justo], ['abre']], ['2026-12-24T20:00:00Z', [suya, reciente], []],
    ['2026-12-28T20:00:00Z', [suya, justo], []], [null, [justo], ['abre']], [null, [reciente], []], ['caído', [justo], []]]) {
    const m = mundo();
    m.listas = listas;
    await m.mira(rama, ahora, sitio(respuesta));
    assert.deepEqual(m.hechos, hechos, `${respuesta} ${listas}`);
  }
});
