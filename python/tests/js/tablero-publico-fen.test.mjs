// Subpestaña «fen» (public/assets/js/tablero/publico/fen.js). Se corre con `node --test` (la lanza tests/test_tablero_publico_fen.py).
import assert from 'node:assert/strict';
import { it } from 'node:test';

globalThis.document ??= { baseURI: 'https://observatorio.example/', addEventListener() {} };
const T = await import('../../../public/assets/js/tablero/publico/fen.js');
const C = await import('../../../public/assets/js/tablero/publico/fen/comun.js');
const M = await import('../../../public/assets/js/tablero/publico/fen/mapa.js');
const V = await import('../../../public/assets/js/tablero/publico/fen/vista.js');

it('un dato vigente en la foto sale atrasado al día siguiente de cumplirse su plazo', () => {
  const i = { estado: 'vigente', corte: '2026-12-24T15:34:00Z', maxDias: 2 };
  assert.deepEqual(C.estadoHoy(i, '2026-12-26'), ['ok', 'Vigente']);
  assert.deepEqual(C.estadoHoy(i, '2026-12-27'), ['watch', 'Atrasado: dato de hace 3 días']);
  assert.deepEqual(C.estadoHoy({ estado: 'sin_dato' }, '2026-12-24'), ['na', 'Sin dato']);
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
  assert.equal(M.textoValor({ porDepartamento: {} }, null), 'sin dato');
  assert.equal(M.textoValor({ porDepartamento: {} }, 0), '0');
  assert.equal(M.textoValor({ rangoPorDepartamento: {} }, 3), 'Rojo');
});

it('una celda con dos direcciones da las dos, y un texto con una barra no es un enlace', () => {
  assert.deepEqual(T.direcciones('https://a.pe/x | https://b.pe/y'), ['https://a.pe/x', 'https://b.pe/y']);
  assert.deepEqual(T.direcciones('https://a.pe/x'), ['https://a.pe/x']);
  for (const c of ['', 'Piura | Talara', 'ver https://a.pe | nada']) assert.deepEqual(T.direcciones(c), []);
});

it('un tema que no existe abre la vista única', () => {
  assert.equal(T.temaDe('agua').id, 'agua');
  assert.equal(T.temaDe('x'), null);
  assert.equal(T.temaDe(''), null);
});

it('al elegir un departamento, una fila nunca dice la cifra del país', () => {
  const capa = { id: 'b', valor: 900, porDepartamento: { 20: 7, '04': null } };
  const inds = [capa, { id: 'a', valor: 1000, capa: 'b' }, { id: 'c', valor: 5 }, { id: 'd', valor: 12.2, lugar: '20' }, { id: 'e', valor: null }];
  const dice = (dep) => inds.map((i) => V.cifraDe(i, inds, dep));
  assert.deepEqual(dice(''), ['900', '1000', '5', '12,2', 'sin dato']);
  assert.deepEqual(dice('20'), ['7', '7', 'solo país', '12,2', 'sin dato']);
  assert.deepEqual(dice('04'), ['sin dato', 'sin dato', 'solo país', 'otro lugar', 'sin dato']);
  assert.deepEqual(dice('16'), ['sin registros', 'sin registros', 'solo país', 'otro lugar', 'sin dato']);
});

it('en un embalse o una siembra, lo grave es lo bajo, y sin dato va al final', () => {
  const siembras = { sentido: 'baja', tope: 0, porDepartamento: { 20: 7.4, 14: -53.1, 15: -23.2, '07': null } };
  assert.deepEqual(M.ordenados(siembras).map(([d]) => d), ['14', '15', '20', '07']);
  assert.equal(M.peso(siembras, 7.4), 0);
  assert.equal(M.peso({ sentido: 'baja', tope: 100 }, 2), 98);
  assert.deepEqual(M.ordenados({ porDepartamento: { 20: null, 14: 0, 15: 9 } }).map(([d]) => d), ['15', '14', '20']);
});

it('varios puntos en un mismo distrito son un círculo con todos sus textos', () => {
  const geo = { points: { 200101: [1, 2], 1501: [3, 4] } };
  assert.deepEqual(M.agrupa({ puntos: [['200101', 'a'], ['1501', 'b'], ['200101', 'c'], ['999999', 'd']] }, geo), [
    { dep: '20', xy: [1, 2], textos: ['a', 'c'] }, { dep: '15', xy: [3, 4], textos: ['b'] },
  ]);
  assert.deepEqual(M.agrupa({}, geo), []);
});

it('cuenta cuántas cifras a la vista siguen al día; lo que no se ve no cuenta', () => {
  const dato = (corte, maxDias, corto = 'x') => ({ estado: 'vigente', corte, maxDias, corto });
  const inds = [dato('2026-12-24', 0), dato('2026-12-20', 2), dato('1975-01-01', null), dato('2026-12-24', 0, ''), { estado: 'sin_dato', corto: 'x' }];
  assert.deepEqual(V.alDia(inds, '2026-12-24'), { bien: 2, total: 4 });
  assert.deepEqual(V.alDia(inds, '2026-12-25'), { bien: 1, total: 4 });
});

it('un dato de otro año se fecha con su año', () => {
  assert.equal(V.diaCorto('2026-12-24T15:34:00Z', '2026-12-31'), '24 dic');
  assert.equal(V.diaCorto('2026-12-24', '2027-01-01'), '2026');
});

it('un empate nombra a los dos primeros, y si son más dice cuántos', () => {
  const nombre = { '04': 'Arequipa', 14: 'Lambayeque', 20: 'Piura' };
  const con = (porDepartamento) => V.primeros({ porDepartamento }, nombre);
  assert.equal(con({ 14: 2, '04': 2, 20: 1 }), 'Arequipa y Lambayeque: 2');
  assert.equal(con({ 14: 2, '04': 2, 20: 2 }), '3 departamentos: 2');
  assert.equal(con({ 14: 3, '04': 2, 20: null }), 'Lambayeque: 3');
});

it('un pronóstico en palabras se muestra sin cifra, y al elegir un departamento es del país', () => {
  const i = { id: 'enfen', valor: null, texto: 'superior a otros' };
  assert.equal(C.textoCifra(i), 'superior a otros');
  assert.equal(V.cifraDe(i, [i], '20'), 'solo país');
  assert.equal(V.cifraDe({ id: 'x', valor: null }, [], '20'), 'sin dato');
});

it('quien va primero se dice junto a los departamentos de los que no hay dato', () => {
  const nombre = { 15: 'Lima', 20: 'Piura', '04': 'Arequipa', '07': 'Callao' };
  const falta = (por) => V.sinDatoEn({ porDepartamento: por }, nombre);
  assert.equal(falta({ 15: 10, 20: null, '04': null }), '; sin dato en Arequipa y Piura');
  assert.equal(falta({ 15: 10, 20: null, '04': null, '07': null }), '; sin dato en 3');
  assert.equal(falta({ 15: 10, 20: 0 }), ''); // un 0 es un dato
  assert.equal(V.sinDatoEn({ rangoPorDepartamento: { 20: 3, 15: null } }, nombre), ''); // un río bajo su umbral sí se midió
});

it('en un empate del mapa de alertas va antes el que el conteo puso antes', () => {
  const i = { porDepartamento: { 19: 7, 24: 7, '04': 9 }, orden: ['04', '24', '19'] };
  assert.deepEqual(M.ordenados(i).map(([dep]) => dep), ['04', '24', '19']);
});
