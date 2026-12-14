// lib/dom.js: routeOf y replaceRoute (E26). Se corre con `node --test` (la lanza tests/test_direccion_pestanas.py).
import assert from 'node:assert/strict';
import { it } from 'node:test';

import { replaceRoute, routeOf } from '../../../public/assets/js/lib/dom.js';

const fake = (hash) => {
  const loc = { hash };
  const calls = [];
  const hist = { replaceState: (_s, _t, h) => { calls.push(h); loc.hash = h; } };
  return { loc, hist, calls };
};

it('lee la pestaña de la dirección sin sus filtros', () => {
  assert.equal(routeOf('#/memoria?area=20&vista=cuencas'), 'memoria');
  assert.equal(routeOf('#/zona?area=20'), 'zona');
  assert.equal(routeOf('#/'), '');
  assert.equal(routeOf(''), '');
  assert.equal(routeOf(undefined), '');
  assert.equal(routeOf('#memoria'), 'memoria');
});

it('no escribe sobre la dirección de otra pestaña (la carrera de las corridas del 11 y 14 de diciembre)', () => {
  const { loc, hist, calls } = fake('#/zona?area=20');
  assert.equal(replaceRoute('memoria', new URLSearchParams('area=20'), loc, hist), false);
  assert.deepEqual(calls, []);
  assert.equal(loc.hash, '#/zona?area=20');
});

it('tampoco sobre una pestaña cuyo nombre empieza igual', () => {
  const { loc, hist, calls } = fake('#/memoria-extra');
  assert.equal(replaceRoute('memoria', 'a=1', loc, hist), false);
  assert.deepEqual(calls, []);
});

it('reescribe los filtros de su propia pestaña, y sin «?» cuando no hay filtros', () => {
  const { loc, hist, calls } = fake('#/memoria?area=20');
  assert.equal(replaceRoute('memoria', new URLSearchParams('area=15&vista=cuencas'), loc, hist), true);
  assert.equal(replaceRoute('memoria', new URLSearchParams(), loc, hist), true);
  assert.deepEqual(calls, ['#/memoria?area=15&vista=cuencas', '#/memoria']);
});

it('no toca el historial si la dirección ya es esa', () => {
  const { loc, hist, calls } = fake('#/noticias?tab=peru');
  assert.equal(replaceRoute('noticias', 'tab=peru', loc, hist), true);
  assert.deepEqual(calls, []);
});

it('sin historial disponible, dice que no escribió', () => {
  const loc = { hash: '#/boletin?dep=20' };
  const hist = { replaceState: () => { throw new Error('SecurityError'); } };
  assert.equal(replaceRoute('boletin', 'dep=15', loc, hist), false);
});
