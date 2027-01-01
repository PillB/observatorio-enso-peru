// «Visores» cuando los datos no se renovaron: node --test python/tests/js/tablero-visores-tarde.test.mjs
// Los mismos datos del 31 de diciembre, vistos el 20 de enero: el precio aguanta 12 días; la lluvia, 50.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test, { mock } from 'node:test';

mock.timers.enable({ apis: ['Date'], now: Date.parse('2027-01-20T17:00:00Z') });
const PUBLICO = new URL('../../../public/', import.meta.url), JS = new URL('assets/js/tablero/', PUBLICO);
const abre = (u) => JSON.parse(readFileSync(u, 'utf8')), FIJOS = new URL('../fixtures/visores/datos-2026-12-31.json', import.meta.url);
const DATOS = abre(FIJOS);
Object.assign(DATOS.bloques.limites, { hasta: null, estado: 'sin_dato' });
DATOS.limites = null;
DATOS.red.lazos.find((l) => l.de === 'ingreso' && l.a === 'mayor').en = 'tomate';
const { pon } = await import(new URL('visores/puesto.js', JS));
pon(DATOS, abre(new URL('assets/tablero/visores/geografia.json', PUBLICO)));
const X = await import(new URL('publico/visores-textos.js', JS));
const visor = (id) => X.VISORES.find((v) => v.id === id);

test('pasado su plazo, cada visor lo dice con su fecha, aunque el archivo diga que está al día', () => {
  assert.equal(DATOS.bloques.precio.estado, 'al_dia');
  assert.deepEqual(X.sello(visor('cascada')), { texto: 'Medido · atrasado: último dato del 27 dic 2026', clase: 'tarde' });
  assert.match(X.avisos(visor('cascada')), /el último dato es del 27 dic 2026/);
  assert.deepEqual([X.encabezado().tarde, X.encabezado().texto], [true, 'Papa en Lima. Precio atrasado, última semana completa al 27 dic 2026.']);
});

test('con datos atrasados la página no dice «hoy»', () => {
  const v = visor('quiebre');
  assert.equal(X.T(v, 'Hoy la papa está aquí, como hoy.', {}), 'Al 27 dic la papa está aquí, como al 27 dic.');
  assert.equal(X.T(v, 'El precio de hoy.', {}), 'El precio del 27 dic.');
  for (const s of v.escenas) assert.doesNotMatch(X.T(v, s.l, {}, s), /\bhoy\b/i);
});

test('un visor sin su dato no se abre a medias: dice qué no llegó', () => {
  assert.equal(visor('loma').listo, false);
  assert.match(X.porque(visor('loma')), /^No llegó: Calor contra el límite de cada cultivo\. Volverá solo cuando llegue el dato\./);
  assert.equal(X.sello(visor('loma')).clase, 'medido');
});

test('lo que se midió en otro alimento no se cuenta como de este', () => {
  const red = visor('red'), h = { hay: () => true, nn: 20, nl: 23 };
  const dice = red.escenas.flatMap((s) => [s.l, s.s, s.d]).map((x) => X.T(red, x, h)).join(' ');
  assert.match(dice, /Cuando un alimento sube/);
  assert.doesNotMatch(dice, /llega menos papa|ya pasó/);
  assert.equal(red.variables.find(([n]) => n === 'Papa que llega')[1], 'probar');
});
