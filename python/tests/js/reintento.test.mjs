// lib/reintento.js, ``pedidos``: lo que un mapa pide para cada vista cuando los archivos fallan, tardan o llegan a la vez.
// La lanza tests/test_js_sueltas.py; con el mapa de verdad, tests/test_browser.py.
import assert from 'node:assert/strict';
import { it } from 'node:test';
import { pedidos } from '../../../public/assets/js/lib/reintento.js';

/** Dos vistas cuyas cargas se resuelven a mano: ``van[k]`` guarda los pedidos hechos de cada una. */
function mapa() {
  const van = { a: [], b: [] }, dibujos = [];
  const carga = (k) => () => new Promise((si, no) => van[k].push({ si, no }));
  const P = pedidos({ a: carga('a'), b: carga('b') }, (k) => dibujos.push(k));
  return { van, dibujos, P, dice: (k) => String(P.aviso(k, 'No llegó.')).match(/<p [^>]*>(.*?)<\/p>/)?.[1] || '' };
}
const luego = () => new Promise((r) => setTimeout(r, 0));
const boton = () => { const p = {}; return { previousElementSibling: p, setAttribute(k, v) { this[k] = v; }, p }; };

it('cada redibujo mientras llega no pide otra vez, y después de una falla espera a la persona', async (t) => {
  t.mock.method(console, 'error', () => {});
  const { van, dibujos, P, dice } = mapa();
  P.falta('a'); P.falta('a');
  assert.equal(van.a.length, 1);
  assert.equal(dice('a'), '');            // todavía no se sabe
  van.a[0].no(new Error('sin red'));
  await luego();
  assert.deepEqual(dibujos, ['a']);
  assert.match(dice('a'), /^No llegó\. Revise su conexión/);
  P.falta('a');
  assert.equal(van.a.length, 1);
  P.elegida('a'); P.falta('a');           // la persona volvió a elegir la vista
  assert.equal(van.a.length, 2);
});

it('mientras reintenta lo dice también en un redibujo, y un segundo toque no pide de nuevo', async () => {
  const { van, P, dice } = mapa();
  P.falta('a'); van.a[0].si(false); await luego();
  const b = boton();
  P.reintenta('a', b);
  assert.equal(b.p.textContent, 'Intentando de nuevo…');
  assert.equal(b['aria-disabled'], 'true');
  assert.equal(dice('a'), 'Intentando de nuevo…');
  assert.match(String(P.aviso('a', 'x')), /aria-disabled="true"/);
  P.reintenta('a', b);
  assert.equal(van.a.length, 2);
  van.a[1].si(false); await luego();
  assert.match(dice('a'), /El último intento tampoco funcionó/);
  P.reintenta('a', b); van.a[2].si({}); await luego();
  assert.equal(dice('a'), '');
});

it('una vista no espera los datos de otra ni carga con su falla', async () => {
  const { van, P, dice } = mapa();
  P.falta('a');
  P.falta('b');                           // la persona cambió de vista con la primera en camino
  assert.equal(van.b.length, 1);
  van.a[0].si(false); await luego();
  assert.equal(dice('b'), '');
  assert.notEqual(dice('a'), '');
});
