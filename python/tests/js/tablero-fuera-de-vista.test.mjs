// Qué temas quedan fuera de la lista y hacia dónde: las cuentas. Sin navegador: node --test python/tests/js/tablero-fuera-de-vista.test.mjs
import assert from 'node:assert/strict';
import test from 'node:test';

const { lejos } = await import(new URL('../../../public/assets/js/tablero/fuera-de-vista.js', import.meta.url));
const VENTANA = { arriba: 100, abajo: 500 };
/** Cinco temas seguidos de 150 px; lo que se mira de cada uno son sus primeros 60: su título y su primer número. */
const temas = (corrida) => ['a', 'b', 'c', 'd', 'e'].map((id, i) => ({ id, arriba: 100 + i * 150 - corrida, abajo: 160 + i * 150 - corrida }));

test('sin correr la lista, faltan los de abajo; el que muestra su título y su primer número no falta aunque esté a medias', () => {
  assert.deepEqual(lejos(temas(0), VENTANA), { d: 'abajo', e: 'abajo' });
});

test('al correrla, los que pasaron quedan hacia arriba: en el medio faltan de los dos lados', () => {
  assert.deepEqual(lejos(temas(150), VENTANA), { a: 'arriba', e: 'abajo' });
  assert.deepEqual(lejos(temas(350), VENTANA), { a: 'arriba', b: 'arriba', c: 'arriba' });
});

test('un tema con el título a la vista y el número cortado falta: del título solo no se sabe cómo va', () => {
  assert.deepEqual(lejos([{ id: 'x', arriba: 470, abajo: 530 }], VENTANA), { x: 'abajo' });
});

test('un redondeo de la pantalla no esconde un tema, y tres píxeles sí', () => {
  assert.deepEqual(lejos([{ id: 'x', arriba: 98.5, abajo: 501.5 }], VENTANA), {});
  assert.deepEqual([lejos([{ id: 'x', arriba: 97, abajo: 200 }], VENTANA), lejos([{ id: 'x', arriba: 300, abajo: 503 }], VENTANA)], [{ x: 'arriba' }, { x: 'abajo' }]);
});
