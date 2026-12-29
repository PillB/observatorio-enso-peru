// Buscar un lugar y qué pasa con lo elegido que no se agregó (public/admin/lugares.js). Códigos del INEI, a mano.
import assert from 'node:assert/strict';
import test from 'node:test';

import { dia, fecha } from '../../../public/admin/comun.js';
import { alGuardar, busca, conLugar, porNombre, rotulos } from '../../../public/admin/lugares.js';

const G = {
  departments: { '01': 'Amazonas', 10: 'Huánuco', '02': 'Áncash', 15: 'Lima', 20: 'Piura' },
  provinces: { 1501: 'Lima', 2001: 'Piura' },
  districts: { 150122: 'Miraflores', 100401: 'Miraflores', 200101: 'Piura', 200104: 'Castilla' },
};

test('los departamentos salen por nombre: Áncash después de Amazonas y Huánuco no va primero', () => {
  assert.deepEqual(porNombre(G.departments).map(([, n]) => n), ['Amazonas', 'Áncash', 'Huánuco', 'Lima', 'Piura']);
  assert.deepEqual(porNombre(G.districts, '2001').map(([c]) => c), ['200104', '200101']);
  assert.match(rotulos(G)[2][0], /^Huánuco/);
});

test('un nombre dice un lugar, varios o ninguno, sin acentos ni mayúsculas', () => {
  assert.deepEqual(busca(G, 'castilla '), ['200104']);
  assert.deepEqual(busca(G, 'huanuco'), ['10']);
  assert.deepEqual(busca(G, 'Piura'), ['20', '2001', '200101']);
  assert.deepEqual(busca(G, 'Piura — provincia de Piura'), ['2001'], 'una sugerencia completa no es ambigua');
  assert.deepEqual(busca(G, 'Mira'), [], 'un pedazo de nombre no elige por la persona');
  assert.deepEqual(busca(G, '  '), []);
});

test('un lugar más preciso reemplaza al que lo contiene y no toca a los demás', () => {
  assert.deepEqual(conLugar(['20', '15'], '200104'), ['15', '200104']);
  assert.deepEqual(conLugar(['200104', '200101', '15'], '2001'), ['15', '2001']);
});

test('al guardar, lo elegido sin agregar reemplaza, se suma o hace preguntar; nunca se pierde', () => {
  const g = (elegidos, sueltos, revisados = false) => alGuardar({ elegidos, sueltos, revisados });
  assert.deepEqual(g([], ['20', '']), { elegidos: ['20'], quedan: [] });
  assert.deepEqual(g(['20'], ['200104', '']), { elegidos: ['200104'], quedan: [] }, 'precisa el que había');
  assert.deepEqual(g(['200104'], ['20', '']), { elegidos: ['20'], quedan: [] }, 'y al revés');
  assert.deepEqual(g(['150122'], ['20', '']), { elegidos: ['150122', '20'], quedan: ['150122'] }, 'el de antes, que nadie miró, se pregunta');
  assert.deepEqual(g(['150122'], ['20', ''], true), { elegidos: ['150122', '20'], quedan: [] });
  assert.deepEqual(g(['150122'], ['15', ''], true), { elegidos: ['150122'], quedan: [] }, 'el departamento que quedó en la lista tras buscar el distrito');
  assert.deepEqual(g(['150122'], ['', '']), { elegidos: ['150122'], quedan: [] });
  assert.deepEqual(g([], ['20', '150122']), { elegidos: ['20', '150122'], quedan: [] });
});

test('las fechas van en 24 horas y en hora de Lima, y un día no se corre por la zona', () => {
  assert.equal(fecha('2026-12-25T21:05:00Z').replaceAll('\u00a0', ' '), '25 dic. 2026, 16:05');
  assert.equal(dia('2026-12-20'), '20 dic. 2026');
  assert.deepEqual([dia(''), dia(null), dia('sin fecha')], ['—', '—', 'sin fecha']);
});
