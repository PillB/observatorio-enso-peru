import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const { esFeriado, FIJOS } = await import(new URL('../../../public/assets/js/tablero/feriados.js', import.meta.url));

test('el jueves y el viernes santos caen donde dice el calendario, y el sábado y el domingo no cuentan', () => {
  for (const [jueves, viernes, sabado] of [['2024-03-28', '2024-03-29', '2024-03-30'], ['2026-04-02', '2026-04-03', '2026-04-04'], ['2027-03-25', '2027-03-26', '2027-03-27']]) {
    assert.deepEqual([jueves, viernes, sabado].map(esFeriado), [true, true, false], jueves);
  }
  assert.deepEqual(['2026-12-25', '2027-01-01', '2026-12-24', '2026-12-28'].map(esFeriado), [true, true, false, false]);
});

test('la pantalla y el robot tienen la misma lista de feriados fijos', () => {
  const lineas = /_FIJOS = \((.+)\)\n/.exec(readFileSync(new URL('../../enso/tablero/ext_ritmo.py', import.meta.url), 'utf8'))[1];
  assert.deepEqual([...lineas.matchAll(/\((\d+), (\d+)\)/g)].map(([, m, d]) => `${m.padStart(2, '0')}-${d.padStart(2, '0')}`), FIJOS);
});
