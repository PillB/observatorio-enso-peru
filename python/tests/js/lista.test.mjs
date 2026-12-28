// La lista cortada que dice cuántos faltan. Los casos son los mismos que corre test_boletin.py con ``join_es``.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { it } from 'node:test';
import { corta, joinEs } from '../../../public/assets/js/lib/lista.js';

const { casos } = JSON.parse(readFileSync(new URL('../fixtures/listas.json', import.meta.url), 'utf8'));

for (const [lista, tope, texto] of casos) {
  it(`[${lista}] con tope ${tope || 'ninguno'} dice «${texto}»`, () => assert.equal(joinEs(lista, tope || undefined), texto));
}

it('entre las que van y las que faltan están todas, y nunca falta una sola', () => {
  for (let n = 0; n < 12; n++) {
    const { van, faltan } = corta(Array.from({ length: n }, (_, i) => i), 4);
    assert.equal(van.length + faltan, n);
    assert.notEqual(faltan, 1);
  }
});
