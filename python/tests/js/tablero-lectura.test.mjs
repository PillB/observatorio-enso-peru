// Cómo se lee el tablero: qué se guarda, cuánto se agranda y desde qué ancho se apila. Sin navegador: node --test python/tests/js/tablero-lectura.test.mjs
import assert from 'node:assert/strict';
import test from 'node:test';

const J = '../../../public/assets/js/tablero/';
const { conLectura, contrasteDe, escalaDe, otroTamano, porEscala, revisaLectura } = await import(new URL(`${J}lectura.js`, import.meta.url));
const { DE_SIEMPRE, conMarcas, esDeSiempre, original, revisa, seVeDeSiempre } = await import(new URL(`${J}preferencias.js`, import.meta.url));
const { deshace } = await import(new URL(`${J}deshacer.js`, import.meta.url));

test('lo que no se entiende se deja y lo demás queda: un dato raro no le quita la letra grande a nadie', () => {
  assert.deepEqual(revisaLectura({ tamano: 150, contraste: 'mucho', letra: 'legible', espacio: 1, quieto: 'si', otro: true }), { tamano: 150, letra: 'legible' });
  for (const roto of [null, undefined, 7, 'x', [150], { tamano: 151 }, { tamano: '150' }, { tamano: 100 }]) assert.deepEqual(revisaLectura(roto), {});
});

test('A− y A+ recorren los tamaños y en el extremo se quedan', () => {
  const pasos = (n, paso) => { let l = {}; const van = []; for (let i = 0; i < n; i += 1) { l = conLectura(l, 'tamano', otroTamano(l, paso)); van.push(l.tamano ?? 100); } return van; };
  assert.deepEqual(pasos(6, 1), [115, 130, 150, 200, 200, 200]);
  assert.deepEqual(pasos(3, -1), [90, 90, 90]);
});

test('una consulta de ancho se mueve como al agrandar la página, sin dejar un ancho que no sea de nadie', () => {
  const [min, max] = ['(min-width: 1100px) and (min-height: 540px)', '(max-width: 1099px), (max-height: 539px)'].map((c) => porEscala(c, 1.15));
  assert.equal(min, '(min-width: 1265px) and (min-height: 621px)');
  assert.equal(max, '(max-width: 1264.98px), (max-height: 620.98px)');
  assert.equal(porEscala('screen and (forced-colors: none)', 2), 'screen and (forced-colors: none)');
  assert.equal(porEscala('(max-width: 1099px)', 1), '(max-width: 1099px)');
});

test('con la letra más chica no cambia ninguna medida: un teléfono no pasa a tres columnas', () => {
  assert.equal(escalaDe({ tamano: 90 }), 1);
  assert.equal(escalaDe({ tamano: 200 }), 2);
  assert.equal(escalaDe({ tamano: 200, espacio: 'mas' }), 2.5);
});

test('lo que ya da el equipo no se guarda, y quitarlo aquí sí', () => {
  assert.deepEqual([contrasteDe(true, true), contrasteDe(false, false), contrasteDe(true, false), contrasteDe(false, true)], [undefined, undefined, 'mas', 'no']);
});

const GUARDADA = { v: 1, orden: {}, plegadas: [], ocultos: {} };

test('una vista guardada antes de estas opciones se lee igual, y una lectura rota no se lleva la vista', () => {
  assert.deepEqual(revisa(GUARDADA).lectura, {});
  const v = revisa({ ...GUARDADA, marcas: true, lectura: 'rota' });
  assert.deepEqual([v.marcas, v.lectura], [true, {}]);
});

test('«Volver a la vista original» no le quita a nadie la letra grande; tampoco la vuelve una vista personal', () => {
  const pref = conMarcas({ ...DE_SIEMPRE, lectura: { tamano: 200 } }, true);
  assert.deepEqual(original(pref), { ...DE_SIEMPRE, lectura: { tamano: 200 } });
  assert.equal(seVeDeSiempre(original(pref)), true);
  assert.equal(esDeSiempre(original(pref)), false, 'si no, al guardar se borraba');
});

test('deshacer lo de esta ventana deja lo que otra pestaña eligió', () => {
  const de = DE_SIEMPRE, a = { ...DE_SIEMPRE, lectura: { tamano: 150 } }, ahora = { ...a, lectura: { tamano: 150, letra: 'legible' } };
  assert.deepEqual(deshace(ahora, [[de, a]]).lectura, { letra: 'legible' });
});
