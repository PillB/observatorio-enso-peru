// /data/alimentos/*.json (functions/_lib/alimentos-datos.js) con una rama y una copia de mentira.
import assert from 'node:assert/strict';
import { mock, test } from 'node:test';

import { onRequest } from '../../../functions/data/alimentos/[archivo].js';
import { ARCHIVOS, sirve } from '../../../functions/_lib/alimentos-datos.js';

const env = { ASSETS: { fetch: async (r) => new Response(JSON.stringify({ schema: 'la copia', de: new URL(r.url).pathname })) } };
const pedido = (nombre, init) => new Request(`https://s.test/data/alimentos/${nombre}`, init);
/** ``rama``: lo que responde GitHub, o el error que lanza. Devuelve también a qué dirección se preguntó. */
async function pide(nombre, rama, init) {
  const callado = mock.method(console, 'warn', () => {}), a = [];
  try {
    const r = await sirve(pedido(nombre, init), env, nombre, async (url) => { a.push(url); if (rama instanceof Error) throw rama; return rama; });
    return { status: r.status, origen: r.headers.get('X-Origen'), cache: r.headers.get('Cache-Control'), texto: await r.text(), a, avisos: callado.mock.callCount() };
  } finally { callado.mock.restore(); }
}
const buena = (nombre) => JSON.stringify({ schema: ARCHIVOS[nombre], n: 1 });

test('sirve lo de la rama, y ni Cloudflare ni el navegador lo guardan más de un minuto', async () => {
  for (const nombre of Object.keys(ARCHIVOS)) {
    const r = await pide(nombre, new Response(buena(nombre)));
    assert.deepEqual([r.status, r.origen, r.texto, r.cache, r.avisos], [200, 'rama', buena(nombre), 'public, max-age=60', 0]);
    assert.deepEqual(r.a, [`https://raw.githubusercontent.com/PillB/observatorio-enso-peru/data-alimentos/${nombre}`]);
  }
});

test('si la rama no existe, se cae, llega cortada o trae otra cosa, sirve la copia del sitio y deja escrito el porqué', async () => {
  const malas = [new Response('404: Not Found', { status: 404 }), new Response('', { status: 503 }), new TypeError('red'), new Response(buena('periodos.json').slice(0, -3)), new Response('<html>Just a moment...</html>'), new Response('null'),
    new Response(buena('generales.json')), new Response(JSON.stringify({ schema: ARCHIVOS['periodos.json'], x: 'x'.repeat(2_000_001) }))];
  for (const mala of malas) {
    const r = await pide('periodos.json', mala);
    assert.deepEqual([r.status, r.origen, JSON.parse(r.texto).de, r.avisos], [200, 'sitio', '/assets/tablero/alimentos/periodos.json', 1]);
  }
});

test('sin el estado no se inventa una hora de revisión', async () => {
  const r = await pide('estado.json', new Response('', { status: 404 }));
  assert.deepEqual([r.status, r.origen, r.cache], [503, null, 'no-store']);
});

test('no sirve para pedir otra cosa', async () => {
  for (const nombre of ['otro.json', '../../main/README.md', 'constructor', '__proto__', '']) {
    const r = await onRequest({ request: pedido('x'), env, params: { archivo: nombre } });
    assert.equal(r.status, 404, nombre);
  }
  assert.equal((await pide('estado.json', null, { method: 'POST' })).status, 405);
});
