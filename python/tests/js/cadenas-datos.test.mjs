// Lo propio de «Ruta de los alimentos» en piezas que comparte con «Alimentos»: de qué rama lee la página y qué vigila el equipo. Cómo se
// comporta cada pieza cuando algo falla se prueba en alimentos-datos.test.mjs y alimentos-vigila.test.mjs.
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { mock, test } from 'node:test';

import { onRequest } from '../../../functions/data/cadenas/[archivo].js';

const { run } = createRequire(import.meta.url)('../../../.github/scripts/cadenas-vigila.cjs');

async function pide(archivo, respuesta) {
  const calla = mock.method(console, 'warn', () => {}), red = mock.method(globalThis, 'fetch', async () => respuesta);
  const env = { ASSETS: { fetch: async (r) => new Response(new URL(r.url).pathname) } };
  try {
    const r = await onRequest({ request: new Request(`https://s.test/data/cadenas/${archivo}`), env, params: { archivo } });
    return [r.status, r.headers.get('X-Origen'), await r.text(), red.mock.calls[0]?.arguments[0].split('/').slice(-2).join('/')];
  } finally { calla.mock.restore(); red.mock.restore(); }
}

test('la página toma el documento de data-cadenas, y si viene de otro formato, el que se publicó con el sitio', async () => {
  const bueno = JSON.stringify({ schema: 'tablero-cadenas/1' });
  assert.deepEqual(await pide('cadenas.json', new Response(bueno)), [200, 'rama', bueno, 'data-cadenas/cadenas.json']);
  assert.deepEqual(await pide('cadenas.json', new Response('{"schema":"tablero-cadenas/2"}')), [200, 'sitio', '/assets/tablero/cadenas/cadenas.json', 'data-cadenas/cadenas.json']);
  assert.equal((await pide('sellos.json', null))[0], 404);
});

test('el equipo se entera si nadie revisa en medio día, y su aviso no se mezcla con el de «Alimentos»', async () => {
  const ahora = Date.parse('2027-01-10T12:00:00Z'), abiertos = [{ number: 3, body: '<!-- enso-fp:alimentos -->' }];
  const mira = async (horas) => {
    const github = { rest: {
      repos: { getContent: async ({ ref }) => { assert.equal(ref, 'data-cadenas'); return { data: JSON.stringify({ revisado: new Date(ahora - horas * 36e5).toISOString(), fuentes: [] }) }; } },
      issues: { listForRepo: async () => ({ data: abiertos }), create: async (p) => { abiertos.push({ number: 4, ...p }); }, createComment: async () => {}, update: async (p) => { assert.equal(p.issue_number, 4); } },
    } };
    await run({ github, context: { repo: {} }, core: { info() {} }, ahora });
    return abiertos.length;
  };
  assert.equal(await mira(12), 1);
  assert.equal(await mira(12.1), 2);
  assert.match(abiertos[1].body, /cadenas-datos\.yml[^]*operacion\.md[^]*enso-fp:cadenas/);
  await mira(1); // lo cierra: el número lo revisa `update`
});
