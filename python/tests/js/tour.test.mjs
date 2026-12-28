// El progreso del tutorial (public/assets/js/tour.js) con dos pestañas abiertas y en un navegador que no deja guardar.
// Cada `Tour` es una pestaña: lee al abrir y tiene su propia memoria; lo guardado es de las dos.
import assert from 'node:assert/strict';
import { afterEach, beforeEach, it } from 'node:test';
import { Tour } from '../../../public/assets/js/tour.js';
import { TOURS } from '../../../public/assets/js/tour-pasos.js';

const caja = () => {
  const m = new Map();
  return { getItem: (k) => m.get(k) ?? null, setItem: (k, v) => m.set(k, String(v)), removeItem: (k) => m.delete(k) };
};
const lanza = () => { throw new Error('no se puede'); };
const BLOQUEADO = { getItem: lanza, setItem: lanza, removeItem: lanza };

const nada = { addEventListener() {} };
const cuerpo = { innerHTML: '' };
let borrar = () => {};
const dialogo = {
  open: true,
  querySelectorAll: () => [],
  querySelector: (s) => (s === '.dlg-body' ? cuerpo : s === '[data-act="clear"]' ? { addEventListener: (_, f) => { borrar = f; } } : null),
};
beforeEach(() => {
  globalThis.location = { hash: '#/' };
  globalThis.document = { ...nada, querySelector: () => null, getElementById: (id) => (id === 'tour-dialog' ? dialogo : null) };
  globalThis.localStorage = caja();
});
afterEach(() => { for (const k of ['location', 'document', 'localStorage']) delete globalThis[k]; });

/** Una pestaña: el recorrido no se dibuja (eso lo prueba test_tour.py), el progreso es el de verdad. */
const pestana = () => Object.assign(new Tour({ getData: () => null, navigate() {} }), { show() {} });
const completa = (t, id) => { t.start(id); t.finish(); };
/** Los recorridos que el menú de esa pestaña marca como completados. */
const marcados = (t) => {
  t.openMenu();
  return [...new Set([...cuerpo.innerHTML.matchAll(/data-mode="([^"]+)"[^>]*>(?:(?!<\/button>).)*✓ completado/g)].map((x) => x[1]))].sort();
};
const promesa = (t) => { t.openMenu(); return cuerpo.innerHTML.match(/Esc lo pausa[^<]*/)[0]; };

it('dos pestañas: ninguna borra lo que completó la otra', () => {
  const a = pestana(), b = pestana();
  completa(a, 'inicio');
  completa(b, 'zona');
  completa(a, 'mapa');
  assert.deepEqual(marcados(pestana()), ['inicio', 'mapa', 'zona'], 'lo guardado, visto al abrir otra vez');
  assert.deepEqual(marcados(b), ['inicio', 'mapa', 'zona'], 'el menú de una pestaña que ya estaba abierta');
});

it('«Borrar progreso» borra lo de las dos, y la otra pestaña no lo devuelve al avanzar', () => {
  const a = pestana(), b = pestana();
  completa(a, 'inicio');
  completa(b, 'zona');
  const c = pestana(); // se abrió con progreso ya guardado y no ha tocado nada
  a.openMenu();
  completa(b, 'mapa'); // con el menú de la otra ya abierto
  borrar();
  assert.deepEqual(marcados(a), []);
  completa(b, 'datos');
  completa(c, 'costero');
  assert.deepEqual(marcados(pestana()), ['costero', 'datos']);
});

it('un recorrido en pausa en un paso que ya no existe no se ofrece, y lo completado sigue', () => {
  const guarda = (step, mode = 'inicio') => localStorage.setItem('enso-tour', JSON.stringify({ version: 3, completed: ['zona'], active: { mode, step, status: 'paused' } }));
  const menu = () => { pestana().openMenu(); return cuerpo.innerHTML; };
  const pasos = TOURS.find((m) => m.id === 'inicio').steps.length;
  guarda(pasos - 1);
  assert.match(menu(), new RegExp(`paso ${pasos} de ${pasos}`));
  for (const mal of [() => guarda(pasos), () => guarda(0, 'uno-que-se-quito')]) {
    mal();
    assert.doesNotMatch(menu(), /en pausa/);
    assert.deepEqual(marcados(pestana()), ['zona']);
  }
});

it('sin poder guardar, lo completado sigue marcado mientras la página está abierta', () => {
  globalThis.localStorage = BLOQUEADO;
  const a = pestana();
  completa(a, 'inicio');
  completa(a, 'zona');
  assert.deepEqual(marcados(a), ['inicio', 'zona']);
});

it('el menú promete guardar el progreso solo donde se puede', () => {
  assert.equal(promesa(pestana()), 'Esc lo pausa; el progreso se guarda en este navegador.');
  for (const roto of [BLOQUEADO, { ...caja(), setItem: lanza }, { ...caja(), setItem() {} }]) {
    globalThis.localStorage = roto;
    assert.equal(promesa(pestana()), 'Esc lo pausa; este navegador no deja guardar el progreso: vale hasta que cierre o recargue la página.');
  }
});

it('el menú deja de prometerlo cuando el progreso no entró en el espacio que quedaba', () => {
  const { setItem } = localStorage;
  localStorage.setItem = (k, v) => (v.length > 40 ? lanza() : setItem(k, v)); // la prueba corta entra; el progreso no
  const t = pestana();
  completa(t, 'datos');
  assert.match(promesa(t), /no deja guardar el progreso/);
  localStorage.setItem = setItem;
  completa(t, 'zona');
  assert.match(promesa(t), /el progreso se guarda en este navegador/);
});

it('un progreso guardado con otra forma no deja la página sin abrir', () => {
  for (const s of ['{"version":3}', '{"version":3,"completed":null,"active":null}', '{"version":3,"completed":{"a":1}}', 'null', '{']) {
    localStorage.setItem('enso-tour', s);
    assert.deepEqual(marcados(pestana()), [], s);
  }
});

it('el paso «Su lugar» promete recordarlo solo donde se puede', () => {
  const paso = TOURS.flatMap((t) => t.steps).find((s) => s.target === '#mine-slot');
  const dice = () => (typeof paso.text === 'function' ? paso.text(null) : paso.text);
  assert.match(dice(), /aparece aquí.*Se guarda solo en este navegador\.$/);
  globalThis.localStorage = { ...caja(), setItem: lanza };
  assert.match(dice(), /Este navegador no deja guardarlo: tendrá que elegirlo en cada visita\.$/);
  assert.doesNotMatch(dice(), /aparece aquí|Se guarda/);
});

it('todo paso que abre un lugar en Mi zona dice en su dirección que es un ejemplo', () => {
  const abren = TOURS.flatMap((t) => t.steps).map((s) => s.route || '').filter((r) => /^#\/zona\?.*area=/.test(r));
  assert.ok(abren.length >= 6);
  for (const r of abren) assert.equal(new URLSearchParams(r.split('?')[1]).get('ejemplo'), '1', r);
});
