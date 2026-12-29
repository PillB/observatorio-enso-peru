// Existencias de medicinas: qué dice cada capa y el detalle. Las cifras se leyeron de las tablas de DIGEMID.
import assert from 'node:assert/strict';
import test from 'node:test';
import { leeCapas } from '../../../public/assets/js/tablero/capas.js';
import { detalleDimension } from '../../../public/assets/js/tablero/pantalla1.js';

const { existencias, 'existencias-provincia': porProvincia } = leeCapas([]);

test('por departamento va el indicador oficial de noviembre, con cuántos son', () => {
  assert.equal(existencias.deptos.size, 25);
  assert.equal(existencias.deptos.get('16').dice, '65 % de sus establecimientos, 320 de 486; 128 con 60 % o menos');
  assert.deepEqual([existencias.deptos.get('18').tramo, existencias.deptos.get('18').dice], [0, '0 % de sus establecimientos, 0 de 66']);
  assert.equal(existencias.hora.slice(0, 10), '2026-11-30');
  assert.match(existencias.nota, /noviembre de 2026: no se actualiza sola.*EsSalud/);
});

test('por provincia va octubre: todas, y las que no se ubicaron suman solo en su departamento', () => {
  assert.equal([...porProvincia.finos.keys()].every((c) => c.length === 4) && porProvincia.finos.size, 196);
  assert.equal(porProvincia.finos.get('1607').dice, '76 % de sus establecimientos, 50 de 65');
  assert.equal(porProvincia.deptos.get('24').dice, '2 % de sus establecimientos, 1 de 47', 'Tumbes: 43 en sus provincias y 4 sin ubicar');
});

test('no cuentan en «Dónde coinciden»: son de otro mes', () => {
  assert.equal(leeCapas([]).coinciden.falta, true);
  assert.ok(existencias.aparte && porProvincia.aparte);
});

test('el detalle de Medicinas ordena del peor al mejor y dice que es una foto', () => {
  const dice = detalleDimension({ id: 'medicinas', texto: 'x', lista: [], antiguos: [] }, Date.parse('2026-12-29T04:30:00Z')).toString();
  assert.match(dice, /Es una foto de cada mes, no de hoy/);
  assert.match(dice, /noviembre de 2026[\s\S]*Loreto[\s\S]*Piura[\s\S]*octubre de 2026[\s\S]*Datem del Marañón \(Loreto\)/);
  assert.match(dice, /Sin ningún establecimiento en 80 % o menos: Moquegua\./);
  assert.match(dice, /\(91 provincias\)[\s\S]*En 105 provincias más, ningún/);
});
