// lib/dom.js: routeOf, routeOwner (E26) y noteInRoute. Se corre con `node --test` (la lanza tests/test_direccion_pestanas.py).
import assert from 'node:assert/strict';
import { it } from 'node:test';

import { noteInRoute, routeOf, routeOwner } from '../../../public/assets/js/lib/dom.js';

// Una dirección y un historial de mentira: replaceState cambia la dirección como en el navegador.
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

it('no escribe sobre otra pestaña (las corridas del 11 y 14 de diciembre)', () => {
  const { loc, hist, calls } = fake('#/memoria');
  const o = routeOwner('memoria', loc, hist);
  loc.hash = '#/zona?area=20'; // la persona pasa a Mi zona; el hashchange aún no corrió
  assert.equal(o.owns(), false);
  assert.equal(o.replace(new URLSearchParams('area=20')), false);
  assert.deepEqual(calls, []);
  assert.equal(loc.hash, '#/zona?area=20');
});

it('no escribe sobre otro enlace a la misma pestaña (el tutorial, el mapa de alertas)', () => {
  const { loc, hist, calls } = fake('#/memoria');
  const o = routeOwner('memoria', loc, hist);
  loc.hash = '#/memoria?nivel=distrito&area=200104';
  assert.equal(o.replace('vista=cuencas'), false);
  assert.deepEqual(calls, []);
});

it('tampoco sobre una pestaña cuyo nombre empieza igual', () => {
  const { loc, hist, calls } = fake('#/memoria-extra');
  assert.equal(routeOwner('memoria', loc, hist).replace('a=1'), false);
  assert.deepEqual(calls, []);
});

it('reescribe sus propios filtros una y otra vez, sin «?» cuando no hay filtros', () => {
  const { loc, hist, calls } = fake('#/memoria?area=20');
  const o = routeOwner('memoria', loc, hist);
  assert.equal(o.replace(new URLSearchParams('area=15&vista=cuencas')), true);
  assert.equal(o.owns(), true); // lo que escribió ella sigue siendo suyo
  assert.equal(o.replace(new URLSearchParams()), true);
  assert.deepEqual(calls, ['#/memoria?area=15&vista=cuencas', '#/memoria']);
});

it('no toca el historial si la dirección ya es esa', () => {
  const { loc, hist, calls } = fake('#/noticias?tab=peru');
  assert.equal(routeOwner('noticias', loc, hist).replace('tab=peru'), true);
  assert.deepEqual(calls, []);
});

it('sin historial disponible, dice que no escribió', () => {
  const loc = { hash: '#/boletin?dep=20' };
  const hist = { replaceState: () => { throw new Error('SecurityError'); } };
  assert.equal(routeOwner('boletin', loc, hist).replace('dep=15'), false);
});

const EN_PAGINA = { isConnected: true }, FUERA = { isConnected: false };

it('una parte de la vista anota lo suyo, conserva los demás filtros, y la página sigue siendo dueña', () => {
  const { loc, hist, calls } = fake('#/noticias?tab=mundo&dep=20&vista=otra');
  const page = routeOwner('noticias', loc, hist);
  assert.equal(noteInRoute(EN_PAGINA, 'vista', 'resumen'), true);
  assert.deepEqual(calls, ['#/noticias?tab=mundo&dep=20&vista=resumen']);
  assert.equal(page.replace('tab=peru&vista=resumen'), true);
  assert.equal(loc.hash, '#/noticias?tab=peru&vista=resumen');
});

it('no anota si la persona ya siguió otro enlace, ni si esa parte ya no está en la página', () => {
  const { loc, hist, calls } = fake('#/noticias');
  routeOwner('noticias', loc, hist);
  loc.hash = '#/noticias?tab=peru'; // el hashchange aún no corrió
  assert.equal(noteInRoute(EN_PAGINA, 'vista', 'cuencas'), false);
  const otra = fake('#/memoria?area=20');
  routeOwner('memoria', otra.loc, otra.hist);
  assert.equal(noteInRoute(FUERA, 'vista', 'cuencas'), false);
  assert.deepEqual([...calls, ...otra.calls], []);
});
