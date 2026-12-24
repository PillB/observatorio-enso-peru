// Subpestaña «fen» (public/assets/js/tablero/publico/fen.js). Se corre con `node --test` (la lanza tests/test_tablero_publico_fen.py).
import assert from 'node:assert/strict';
import { it } from 'node:test';

globalThis.document ??= { baseURI: 'https://observatorio.example/', addEventListener() {} };
const T = await import('../../../public/assets/js/tablero/publico/fen.js');

it('un dato vigente en la foto sale atrasado al día siguiente de cumplirse su plazo', () => {
  const i = { estado: 'vigente', corte: '2026-12-24T15:34:00Z', maxDias: 2 };
  assert.deepEqual(T.estadoHoy(i, '2026-12-26'), ['ok', 'Vigente']);
  assert.deepEqual(T.estadoHoy(i, '2026-12-27'), ['watch', 'Atrasado: dato de hace 3 días']);
  assert.deepEqual(T.estadoHoy({ estado: 'sin_dato' }, '2026-12-24'), ['na', 'Sin dato']);
});

it('el día es el de Lima: cambia a las 05:00 UTC', () => {
  assert.equal(T.hoyLima(Date.parse('2026-12-25T04:59:59Z')), '2026-12-24');
  assert.equal(T.hoyLima(Date.parse('2026-12-25T05:00:00Z')), '2026-12-25');
});

it('lee comas, comillas, saltos de línea y celdas vacías de un CSV', () => {
  assert.deepEqual(T.leerCsv('a,b,c\n"Piura, Castilla","dijo ""no""",\n,"dos\nlíneas",3\n'), [
    ['a', 'b', 'c'], ['Piura, Castilla', 'dijo "no"', ''], ['', 'dos\nlíneas', '3'],
  ]);
  assert.deepEqual(T.leerCsv('a,b\r\n1,2'), [['a', 'b'], ['1', '2']]); // sin salto final
});

it('busca sin tildes ni mayúsculas en cualquier columna', () => {
  const rows = [['Áncash', 'Huaraz'], ['Piura', 'Talara']];
  assert.deepEqual(T.buscar(rows, ' ancash '), [rows[0]]);
  assert.deepEqual(T.buscar(rows, ''), rows);
});

it('un departamento sin dato no se escribe como cero', () => {
  assert.equal(T.textoValor({ porDepartamento: {} }, null), 'sin dato');
  assert.equal(T.textoValor({ porDepartamento: {} }, 0), '0');
  assert.equal(T.textoValor({ rangoPorDepartamento: {} }, 3), 'Rojo');
});

it('una celda con dos direcciones da las dos, y un texto con una barra no es un enlace', () => {
  assert.deepEqual(T.direcciones('https://a.pe/x | https://b.pe/y'), ['https://a.pe/x', 'https://b.pe/y']);
  assert.deepEqual(T.direcciones('https://a.pe/x'), ['https://a.pe/x']);
  for (const c of ['', 'Piura | Talara', 'ver https://a.pe | nada']) assert.deepEqual(T.direcciones(c), []);
});

it('un tema que no existe abre el panorama', () => {
  assert.equal(T.temaDe('agua').id, 'agua');
  assert.equal(T.temaDe('x'), null);
  assert.equal(T.temaDe(''), null);
});
