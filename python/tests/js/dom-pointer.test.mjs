// lib/dom.js: pointerMoved. Se corre con `node --test` (la lanza tests/test_puntero_quieto.py).
import assert from 'node:assert/strict';
import { it } from 'node:test';

import { pointerMoved, trackPointer } from '../../../public/assets/js/lib/dom.js';

const ev = (x, y, trusted = true) => ({ clientX: x, clientY: y, isTrusted: trusted });
// El oyente en captura del documento anota cada evento antes de que lo vea el mapa: se reproduce ese orden.
const seen = (ptr, e) => { trackPointer(ptr, e); return pointerMoved(e, ptr); };

it('un movimiento real cuenta, también el primero', () => {
  const ptr = { px: NaN, py: NaN, x: NaN, y: NaN };
  assert.equal(seen(ptr, ev(10, 10)), true);
  assert.equal(seen(ptr, ev(11, 10)), true);
  assert.equal(seen(ptr, ev(11, 12)), true);
});

it('tras tocar un botón, un pointermove en el mismo punto (la página se movió debajo) no cuenta', () => {
  const ptr = { px: NaN, py: NaN, x: NaN, y: NaN };
  seen(ptr, ev(304, 627)); // llega al botón «Siguiente»
  trackPointer(ptr, ev(304, 627)); // pointerdown
  trackPointer(ptr, ev(304, 627)); // pointerup
  assert.equal(seen(ptr, ev(304, 627)), false); // WebKit: el mapa redibujado debajo recibe un pointermove
  assert.equal(seen(ptr, ev(305, 627)), true); // la persona mueve el puntero: vuelve el tooltip
});

it('un mouseover sin pointermove propio se compara con el lugar anterior', () => {
  const ptr = { px: NaN, py: NaN, x: NaN, y: NaN };
  trackPointer(ptr, ev(5, 5));
  trackPointer(ptr, ev(9, 9)); // el pointermove que precede al mouseover
  assert.equal(pointerMoved(ev(9, 9), ptr), true);
  trackPointer(ptr, ev(9, 9)); // pointermove de un puntero quieto
  assert.equal(pointerMoved(ev(9, 9), ptr), false);
});

it('la demostración del tutorial (evento armado por la página) siempre cuenta, aunque repita el punto', () => {
  const ptr = { px: NaN, py: NaN, x: NaN, y: NaN };
  seen(ptr, ev(50, 50, false));
  assert.equal(seen(ptr, ev(50, 50, false)), true);
});
