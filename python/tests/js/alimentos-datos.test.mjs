// /data/alimentos/*.json (functions/_lib/alimentos-datos.js) con una rama y una copia de mentira, y con lo que envía Google en la base.
import assert from 'node:assert/strict';
import { mock, test } from 'node:test';

import { onRequest } from '../../../functions/data/alimentos/[archivo].js';
import { AL_DIA_MS, ARCHIVOS, sirve } from '../../../functions/_lib/alimentos-datos.js';
import { entorno, filas, hace, ingestar, TOKEN, TOKEN_TORMENTAS } from './tablero_ayuda.mjs';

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

// --- Lo que envía Google Cloud -------------------------------------------------------------------------------------------------

const TOKEN_NUBE = 'token-de-prueba-para-google-cloud-0123456789';
const deLaNube = (generadoEn, n = 'nube') => ({ schema: 'tablero-alimentos-nube/1', demo: false, generadoEn, archivos: {
  'periodos.json': { schema: ARCHIVOS['periodos.json'], n }, 'generales.json': { schema: ARCHIVOS['generales.json'], n }, 'estado.json': { schema: ARCHIVOS['estado.json'], revisado: generadoEn, n } } });
const conNube = () => entorno({}, { TABLERO_NUBE_TOKEN: TOKEN_NUBE });
const envia = (sitio, doc, token = TOKEN_NUBE) => ingestar(sitio, 'alimentos', doc, { token });

/** Lo que responde el sitio con la base de verdad. ``rama``: archivo → documento. Devuelve también qué se le pidió a GitHub. */
async function mira(sitio, nombre, rama = {}) {
  const callado = mock.method(console, 'warn', () => {}), a = [];
  try {
    const r = await sirve(pedido(nombre), { ...sitio, ASSETS: env.ASSETS }, nombre, async (url) => {
      const cual = url.split('/').at(-1);
      a.push(cual);
      return rama[cual] ? Response.json(rama[cual]) : new Response('', { status: 404 });
    });
    return { origen: r.headers.get('X-Origen'), doc: await r.json(), a };
  } finally { callado.mock.restore(); }
}

test('con lo de Google al día lo sirve sin preguntarle nada a GitHub, y precios.json sigue saliendo de su lugar', async () => {
  const sitio = await conNube();
  assert.equal((await envia(sitio, deLaNube(hace(0.2)))).status, 201);
  for (const nombre of ['periodos.json', 'generales.json', 'estado.json']) {
    const r = await mira(sitio, nombre);
    assert.deepEqual([r.origen, r.doc.n, r.doc.schema, r.a], ['nube', 'nube', ARCHIVOS[nombre], []]);
  }
  assert.equal((await mira(sitio, 'precios.json')).origen, 'sitio');
});

test('si Google calla, los cuatro archivos salen de quien revisó último, nunca uno de cada uno', async () => {
  const sitio = await conNube(), horas = AL_DIA_MS / 36e5 + 0.1;
  await envia(sitio, deLaNube(hace(horas)));
  const rama = (revisado) => ({ 'periodos.json': { schema: ARCHIVOS['periodos.json'], n: 'rama' }, 'estado.json': { schema: ARCHIVOS['estado.json'], revisado, n: 'rama' } });
  const quienes = async (r) => Promise.all(['periodos.json', 'estado.json'].map(async (n) => (await mira(sitio, n, r)).origen));
  assert.deepEqual(await quienes(rama(hace(0.1))), ['rama', 'rama']);
  assert.deepEqual(await quienes(rama(hace(horas + 1))), ['nube', 'nube'], 'la rama es más vieja');
  assert.deepEqual(await quienes({}), ['nube', 'nube'], 'la rama no responde: vale lo último de Google, que dice su hora');
});

test('con la base caída o sin tablas sigue la rama', async () => {
  const caida = { TABLERO_DB: { prepare() { throw new Error('D1_ERROR'); } } }, rama = { 'periodos.json': { schema: ARCHIVOS['periodos.json'], n: 'rama' } };
  for (const sitio of [caida, await conNube()]) assert.equal((await mira(sitio, 'periodos.json', rama)).origen, 'rama');
});

test('solo se guarda lo último, y nunca un ejemplo', async () => {
  const sitio = await conNube();
  for (const h of [3, 2, 1]) assert.equal((await envia(sitio, deLaNube(hace(h)))).status, 201);
  assert.deepEqual(filas(sitio, 'SELECT COUNT(*) AS n FROM publicaciones'), [{ n: 1 }]);
  assert.equal((await envia(sitio, deLaNube(hace(2)))).status, 409);
  assert.equal((await envia(sitio, { ...deLaNube(hace(0)), demo: true })).status, 409);
});

test('no recibe un archivo que la página no usa, uno con otro formato ni uno sin hora de revisión', async () => {
  const sitio = await conNube();
  const con = (archivos) => { const d = deLaNube(hace(0)); return { ...d, archivos: { ...d.archivos, ...archivos } }; };
  const malos = [[con({ 'otro.json': {} }), /uno que la página no usa/], [con({ 'constructor': {} }), /uno que la página no usa/], [con({ 'periodos.json': { schema: ARCHIVOS['estado.json'] } }), /periodos\.json con otro formato/],
    [con({ 'generales.json': null }), /generales\.json con otro formato/], [con({ 'estado.json': { schema: ARCHIVOS['estado.json'], revisado: 'ayer' } }), /cuándo se revisó/], [{ ...deLaNube(hace(0)), archivos: undefined }, /faltan/]];
  for (const [doc, dice] of malos) {
    const r = await envia(sitio, doc);
    assert.equal(r.status, 400);
    assert.match((await r.json()).error, dice);
  }
});

test('la clave de Google abre lo suyo y nada más, y anularla no detiene a GitHub', async () => {
  const sitio = await conNube();
  for (const tipo of ['prospectiva', 'tormentas', 'radar']) assert.equal((await ingestar(sitio, tipo, {}, { token: TOKEN_NUBE })).status, 401, tipo);
  for (const tipo of ['externo', 'publico']) assert.equal((await ingestar(sitio, tipo, {}, { token: TOKEN_NUBE })).status, 400, `${tipo}: pasa la clave y falla el documento`);
  assert.equal((await envia(sitio, deLaNube(hace(1)), TOKEN_TORMENTAS)).status, 401);
  delete sitio.TABLERO_NUBE_TOKEN;
  assert.deepEqual([(await envia(sitio, deLaNube(hace(1)))).status, (await envia(sitio, deLaNube(hace(1)), TOKEN)).status], [401, 201]);
});
