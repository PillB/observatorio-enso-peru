// Cuánto ancho lleva cada sección: las cuentas. Sin navegador: node --test python/tests/js/tablero-anchos.test.mjs
import assert from 'node:assert/strict';
import test from 'node:test';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url);
const A = await import(new URL('anchos.js', JS));
const P = await import(new URL('preferencias.js', JS));
const suma = (x) => Object.values(x).reduce((t, n) => t + n, 0);

test('mover un borde solo cambia las dos secciones que separa, y la suma sigue en 100', () => {
  assert.deepEqual(A.conAncho(A.NORMAL, 'afuera', 'mapa', 50), { afuera: 50, mapa: 30, adentro: 20 });
  for (let n = -50; n <= 150; n += 7.3) assert.ok(Math.abs(suma(A.conAncho(A.NORMAL, 'afuera', 'mapa', n)) - 100) < 0.11, String(n));
});

test('ninguna baja de su mínimo, por más que se arrastre', () => {
  assert.deepEqual(A.conAncho(A.NORMAL, 'afuera', 'mapa', 999), { afuera: 52, mapa: 28, adentro: 20 });
  assert.deepEqual(A.conAncho(A.NORMAL, 'afuera', 'mapa', -999), { afuera: 34, mapa: 46, adentro: 20 });
});

test('con una plegada, las abiertas se reparten todo el ancho en la misma proporción', () => {
  assert.deepEqual(A.partes(['afuera', 'mapa'], { afuera: 45, mapa: 30, adentro: 25 }), { afuera: 60, mapa: 40 });
  assert.deepEqual(A.partes(['mapa'], {}), { mapa: 100 });
});

test('un ancho guardado que no se entiende vuelve al normal y no se lleva la vista', () => {
  for (const malo of [{ afuera: '50' }, { afuera: NaN }, { afuera: -4 }, { constructor: 50 }, { lluvia: 50 }, null, 3, [50]]) {
    const v = P.revisa({ ...P.DE_SIEMPRE, plegadas: ['mapa'], anchos: malo });
    assert.deepEqual([v.anchos, v.plegadas], [{}, ['mapa']], JSON.stringify(malo));
  }
  assert.deepEqual(P.revisa({ ...P.DE_SIEMPRE, anchos: { afuera: 50, mapa: 30, adentro: 20 } }).anchos, { afuera: 50, mapa: 30, adentro: 20 });
});

test('cada vista lista se reconoce, deja algo abierto y no toca lo plegado en «Lo que viene»', () => {
  for (const r of A.REPARTOS) {
    const p = P.conReparto({ ...P.DE_SIEMPRE, plegadas: ['medidas'] }, r);
    assert.equal(A.repartoDe(p.plegadas, p.anchos), r.id);
    assert.ok(p.plegadas.includes('medidas') && P.SECCIONES.amanecio.some((id) => !p.plegadas.includes(id)), r.id);
  }
  assert.equal(A.repartoDe([], { afuera: 50, mapa: 30, adentro: 20 }), '');
  assert.ok(P.esDeSiempre(P.conReparto(P.DE_SIEMPRE, A.REPARTOS[0])));
});

test('ninguna sección se dibuja bajo su mínimo, aunque lo guardado lo pida, y todo suma 100', () => {
  const I = ['afuera', 'mapa', 'adentro'];
  for (const g of [{ afuera: 5, mapa: 5, adentro: 100 }, { mapa: 28, adentro: 72 }, { afuera: 34, adentro: 66 }, { afuera: 100, mapa: 5, adentro: 5 }]) {
    const son = A.partes(I, g);
    for (const id of I) assert.ok(son[id] >= A.MINIMO[id] - 1e-9, `${JSON.stringify(g)}: ${id} ${son[id]}`);
    assert.ok(Math.abs(suma(son) - 100) < 1e-9);
  }
  assert.deepEqual(A.partes(I, { afuera: 5, mapa: 5, adentro: 100 }), { afuera: 34, mapa: 28, adentro: 38 });
});

test('lo que se cambia con una plegada se guarda con el lugar de la plegada, y al volver al normal no se guarda nada', () => {
  assert.deepEqual(A.junta({}, { mapa: 50, adentro: 50 }), { afuera: 46, mapa: 27, adentro: 27 });
  assert.deepEqual(A.partes(['mapa', 'adentro'], A.junta({}, { mapa: 50, adentro: 50 })), { mapa: 50, adentro: 50 });
  assert.deepEqual([A.junta({ afuera: 50, mapa: 30, adentro: 20 }, A.NORMAL), A.junta({ afuera: 50, mapa: 30, adentro: 20 }, {})], [{}, {}]);
});
