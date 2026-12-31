// La regla de las banderas, con números inventados: rojo si empeora, verde si mejora, gris solo si el número no se movió.
import test from 'node:test';
import assert from 'node:assert/strict';
import { conBandera } from '../../../public/assets/js/tablero/semana-antes.js';

const pais = (familia, serie, mas = {}) => ({ familia, ambito: { codigo: 'PE' }, serie, ...mas });
const semanal = (valores, incompletos = 0) => ({ desde: '2026-11-01', dias: 7, valores, incompletos });
const filasCon = (...lista) => [{ lista }];
const lluvia = (ahora, antes) => conBandera({ id: 'lluvia', hay: true, grande: String(ahora) }, [], { lluvia: { valor: antes, dia: '24 dic' } }).bandera;

test('sube es rojo, baja es verde y el porcentaje es contra hace una semana', () => {
  const sube = lluvia(30, 20), baja = lluvia(12, 20);
  assert.deepEqual([sube.tono, sube.signo, sube.cifra], ['peor', '▲', '50 %']);
  assert.deepEqual([baja.tono, baja.signo, baja.cifra], ['mejor', '▼', '40 %']);
});
test('gris solo si el número no se movió: un cambio chico lleva color y su decimal', () => {
  assert.deepEqual([lluvia(20, 20).tono, lluvia(20, 20).cifra], ['igual', '0 %']);
  assert.deepEqual([lluvia(1002, 1000).tono, lluvia(1002, 1000).cifra], ['peor', '0,2 %']);
  assert.deepEqual([lluvia(99999, 100000).tono, lluvia(99999, 100000).cifra], ['mejor', 'menos de 0,1 %']);
});
test('desde cero no hay porcentaje: van las dos cifras', () => {
  assert.deepEqual([lluvia(5, 0).tono, lluvia(5, 0).cifra], ['peor', 'de 0 a 5']);
});
test('sin una lectura de hace una semana no hay bandera, y se dice por qué', () => {
  const x = conBandera({ id: 'rios', hay: true, grande: '5' }, []);
  assert.deepEqual([x.bandera.tono, x.bandera.cifra, x.bandera.corto, x.cambio], ['no', '', 'sin semana anterior', null]);
});
test('un acumulado compara lo que sumó cada semana completa, y los fallecidos llevan la suya', () => {
  const x = conBandera({ id: 'dengue', hay: true, grande: '9.000' }, filasCon(pais('dengue-se', semanal([1000, 1100, 400], 1)), pais('dengue-muertes', semanal([20, 10, 6], 1))));
  assert.deepEqual([x.bandera.tono, x.bandera.cifra], ['peor', '10 %']);
  assert.deepEqual([x.banderaOtra.tono, x.banderaOtra.cifra], ['mejor', '50 %']);
});
test('una semana que terminó y aún se completa cuenta solo si ya pasó a la anterior', () => {
  const con = (valores) => conBandera({ id: 'dengue', hay: true, grande: '1' }, filasCon(pais('dengue-se', semanal(valores, 2)))).bandera;
  assert.equal(con([100, 200, 150, 10]).cifra, '100 %'); // la tercera va por debajo: no se dice que baja
  assert.equal(con([100, 200, 260, 10]).cifra, '30 %');
  assert.match(con([100, 200, 260, 10]).largo, /Todavía puede subir más/);
});
test('los cortes de luz no cuentan los registros que una sola falla anotó muchas veces', () => {
  const valores = [...Array(7).fill(10), ...Array(6).fill(10), 510], nuevos = { desde: '2026-12-01', valores, juntos: [{ dia: '2026-12-14', cuantos: 500 }] };
  assert.equal(conBandera({ id: 'luz', hay: true, grande: '9' }, filasCon(pais('luz-cortes', null, { acumula: { nuevos } }))).bandera.tono, 'igual');
});
test('en un periodo la lluvia cuenta días y no provincias: no se compara con las provincias de hace una semana', () => {
  const x = conBandera({ id: 'lluvia', hay: true, grande: '46', tramo: { periodo: 'temporada' } }, [], { lluvia: { valor: 20, dia: '24 dic' } });
  assert.equal(x.bandera.tono, 'no');
});
test('un número sin dato no lleva bandera ni la frase de que le falta', () => {
  assert.equal(conBandera({ id: 'rios', hay: false, grande: 's/d' }, []).bandera, undefined);
});
