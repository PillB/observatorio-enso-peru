// Cómo se bajan los archivos del sitio (public/assets/js/lib/archivo.js). Se corre con `node --test` (la lanza
// tests/test_archivos_que_faltan.py, que además abre las páginas con cada archivo cortado o sin respuesta).
import assert from 'node:assert/strict';
import { afterEach, beforeEach, it, mock } from 'node:test';

import { alFaltar, ANSWER_MS, archivo, espera, opcional, pedido, pide } from '../../../public/assets/js/lib/archivo.js';

let pedidos, contesta;
const bien = (v) => ({ ok: true, status: 200, json: async () => v });
beforeEach(() => {
  mock.timers.enable({ apis: ['setTimeout'] });
  mock.method(console, 'warn', () => {});
  pedidos = [];
  mock.method(globalThis, 'fetch', (url, opt) => { pedidos.push(url); return contesta(url, opt); });
});
afterEach(() => { mock.timers.reset(); mock.restoreAll(); alFaltar(() => () => {}); });

/** Deja correr las promesas pendientes, sin mover el reloj. */
const turno = () => new Promise((ok) => setImmediate(ok));
/** Adelanta el reloj a pasos, con las promesas de cada paso resueltas. */
async function pasan(ms) { for (let t = 0; t < ms; t += 100) { mock.timers.tick(100); await turno(); } }

it('un corte de un segundo no se nota: se pide otra vez, y una sola', async () => {
  contesta = () => (pedidos.length === 1 ? Promise.reject(new TypeError('red')) : Promise.resolve(bien({ a: 1 })));
  const faltas = [];
  alFaltar((p) => () => faltas.push(p));
  const p = archivo('uno.json');
  await pasan(1000);
  assert.deepEqual(await p, { a: 1 });
  assert.equal(pedidos.length, 2);
  assert.deepEqual(faltas, []);
});

it('si no llega, se avisa a quien lo pidió, y la próxima vez se vuelve a bajar', async () => {
  // Una página de error también puede traer un JSON: lo que manda es que el servidor dijo que falló.
  contesta = () => Promise.resolve({ ok: false, status: 503, json: async () => ({ error: 'x' }) });
  const faltas = [];
  alFaltar((p) => () => faltas.push(p));
  const p = opcional('dos.json');
  await pasan(1000);
  assert.equal(await p, null);
  assert.equal(pedidos.length, 2);
  assert.deepEqual(faltas, ['dos.json']);
  assert.equal(pedido('dos.json'), false);
  contesta = () => Promise.resolve(bien([7]));
  assert.deepEqual(await opcional('dos.json'), [7]);
});

it('uno que llegó no se baja dos veces, aunque dos módulos lo preparen distinto', async () => {
  contesta = () => Promise.resolve(bien({ n: 2 }));
  const doble = (d) => d.n * 2, triple = (d) => d.n * 3;
  assert.equal(await archivo('tres.json', doble), 4);
  assert.equal(await archivo('tres.json', triple), 6);
  assert.equal(await archivo('tres.json', doble), 4);
  assert.deepEqual(pedidos, ['tres.json']);
});

it('uno que llega sin lo que la página necesita cuenta como que no llegó', async () => {
  contesta = () => Promise.resolve(bien(null));
  const faltas = [];
  alFaltar((p) => () => faltas.push(p));
  const nombres = (d) => d.nombres;
  assert.equal(await opcional('cuatro.json', nombres), null);
  assert.deepEqual(faltas, ['cuatro.json']);
  contesta = () => Promise.resolve(bien({ nombres: ['Piura'] }));
  assert.deepEqual(await opcional('cuatro.json', nombres), ['Piura']);
});

it('un servidor que acepta y no contesta cuenta como fallo al vencer el plazo, no antes', async () => {
  contesta = (url, { signal }) => new Promise((_, no) => signal.addEventListener('abort', () => no(signal.reason)));
  let fallo = null;
  pide('cinco.json').catch((e) => { fallo = e; });
  await pasan(ANSWER_MS - 100);
  assert.equal(fallo, null);
  await pasan(100);
  assert.match(String(fallo), /cinco\.json: sin respuesta en 20 s/);
});

it('si ya empezó a contestar, un archivo grande puede tardar más que el plazo', async () => {
  let termina, cortado = false;
  contesta = (url, { signal }) => {
    signal.addEventListener('abort', () => { cortado = true; });
    return Promise.resolve({ ok: true, status: 200, json: () => new Promise((ok) => { termina = ok; }) });
  };
  const p = pide('seis.json');
  await pasan(ANSWER_MS * 2);
  termina({ grande: true });
  assert.deepEqual(await p, { grande: true });
  assert.equal(cortado, false);
});

it('la página no espera a un archivo lento más de lo que se le dice', async () => {
  let llega;
  const lento = new Promise((ok) => { llega = ok; });
  let r;
  espera(lento, 4000).then((v) => { r = v; });
  await pasan(3900);
  assert.equal(r, undefined);
  await pasan(100);
  assert.equal(r, false);
  llega(1);
  assert.equal(await espera(lento, 4000), true);
});
