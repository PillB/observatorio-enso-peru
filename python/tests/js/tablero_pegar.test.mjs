// Lo que la consola entiende de una tabla pegada y de un número escrito a mano. Sin navegador.
import assert from 'node:assert/strict';
import test from 'node:test';

import { alReves, fueraDeDistrito, leerTabla, reconocer, revisar } from '../../../public/admin/tablero-pegar.js';
import { aLima, aUtc, numeroDe } from '../../../public/admin/tablero-piezas.js';

const vigente = { tipo: 'sede', id: 'sede:DEMO-01', rev: 4, autor: 'x', corte: '2027-01-04T12:00:00Z', sede: 'DEMO-01', nombre: 'Uno', clase: 'agencia', ubigeo: '010101', lat: -6.2, lon: -77.8, clientesDia: 300, respaldo: null, activa: true, umbralRio: { estacion: 'Est', caudalAlerta: 100, caudalDesborde: 200, unidad: 'm3/s', confirmadoPor: 'Área técnica' }, nota: 'Nota' };
const DISTRITOS = { '010101': 'Chachapoyas', 200101: 'Piura' };
const ver = (texto, extra = {}) => revisar(texto, { vigentes: [vigente], distritos: DISTRITOS, ...extra });

test('una celda con saltos, comillas o el separador adentro es una sola celda', () => {
  assert.deepEqual(leerTabla('\ufeffa\tb\r\n"uno\ndos"\t"di ""ya"""\r\n\r\n\t\r\nx\t'), [['a', 'b'], ['uno\ndos', 'di "ya"'], ['x']]);
  assert.deepEqual(leerTabla('a;b;c\n1;;3'), [['a', 'b', 'c'], ['1', '', '3']]);
  assert.deepEqual(leerTabla('a,b\n"1,5",2'), [['a', 'b'], ['1,5', '2']]);
});

test('las columnas se unen por nombre, nunca por posición, y una repetida no pisa a la primera', () => {
  const r = reconocer(['LATITUD', 'Código de agencia', 'teléfono', 'Latitud']);
  assert.deepEqual(r.campos.map((c) => c?.ruta ?? null), ['lat', 'sede', null, null]);
  assert.deepEqual(r.ignoradas, ['teléfono', 'Latitud']);
});

test('una columna que no vino conserva lo guardado; una que vino vacía lo borra', () => {
  const [f] = ver('sede,nombre\nDEMO-01,Uno').filas;
  assert.equal(f.que, 'igual');
  assert.deepEqual(f.registro.umbralRio, vigente.umbralRio);
  const [g] = ver('sede,clientesDia,nota\nDEMO-01,,').filas;
  assert.deepEqual([g.que, g.registro.clientesDia, g.registro.nota, g.cambios.map((c) => c.id)], ['cambia', null, '', ['nota', 'clientesDia']]);
  assert.equal(g.rev, 4);
});

test('el umbral se arma con sus columnas: todo vacío es «no hay» y a medias es una falla', () => {
  const t = 'sede,umbralRio.estacion,umbralRio.caudalAlerta,umbralRio.caudalDesborde\nDEMO-01,';
  assert.equal(ver(`${t},,`).filas[0].fallas.length, 0, 'borrar la estación y los caudales borra el umbral, aunque alguien lo hubiera confirmado');
  assert.equal(ver(`${t},,`).filas[0].registro.umbralRio, null);
  assert.deepEqual(ver(`${t},5,`).filas[0].fallas.map((x) => x.campo), ['umbralRio.estacion', 'umbralRio.caudalDesborde']);
});

test('una celda «Activa» vacía no reabre una sede cerrada, y en una nueva quiere decir que sí', () => {
  const cerrada = { ...vigente, activa: false };
  assert.equal(revisar('sede,activa\nDEMO-01,', { vigentes: [cerrada] }).filas[0].que, 'igual');
  const [n] = ver('sede,nombre,clase,ubigeo,lat,lon,activa\nDEMO-02,Dos,agencia,200101,-5.1,-80.6,').filas;
  assert.deepEqual([n.que, n.registro.activa], ['nueva', true]);
});

test('Excel borra el cero inicial del UBIGEO: se repone', () => {
  assert.equal(ver('sede,ubigeo\nDEMO-01,10101').filas[0].que, 'igual');
});

test('códigos repetidos, respaldo inexistente y distrito inexistente se dicen en su fila', () => {
  const r = ver('sede,nombre,clase,ubigeo,lat,lon,respaldo\nDEMO-02,Dos,agencia,200101,-5.1,-80.6,DEMO-01\nDEMO-02,Dos,agencia,200101,-5.1,-80.6,DEMO-77\nDEMO-03,Tres,agencia,209999,-5.1,-80.6,');
  assert.deepEqual(r.filas.map((f) => f.fallas.map((x) => x.campo)), [[], ['sede', 'respaldo'], ['ubigeo']]);
});

test('sin columna de código, sin filas, o con más de 500, no se intenta adivinar', () => {
  assert.match(ver('nombre\nUno').error, /columna del código/);
  assert.match(ver('sede,nombre').error, /al menos una sede/);
  assert.match(ver(`sede\n${Array.from({ length: 501 }, (_, i) => `D-${i}`).join('\n')}`).error, /501/);
});

test('coordenadas al revés y punto fuera de su distrito', () => {
  assert.equal(alReves({ lat: -80.6, lon: -5.1 }), true);
  assert.equal(alReves({ lat: -5.1, lon: -80.6 }), false);
  const cajas = { 200101: [-80700, -5300, -80500, -5000] };
  assert.equal(fueraDeDistrito({ ubigeo: '200101', lat: -5.1, lon: -80.6 }, cajas), false);
  assert.equal(fueraDeDistrito({ ubigeo: '200101', lat: -5.1, lon: -80.4 }, cajas), true);
  assert.equal(fueraDeDistrito({ ubigeo: '200101', lat: -4.9, lon: -80.6 }, cajas), true);
  assert.equal(fueraDeDistrito({ ubigeo: '010101', lat: 0, lon: -80.6 }, cajas), false, 'sin caja no se avisa');
});

test('números como los escribe la gente; lo que tiene dos lecturas se devuelve tal cual', () => {
  const caudal = { tipo: 'numero' }, personas = { tipo: 'entero' };
  for (const [s, n] of [['1 200,5', 1200.5], ['1.200,5', 1200.5], ['1,200.5', 1200.5], ['1200.5', 1200.5], ['0,125', 0.125], ['3.1250', 3.125], ['1.234.567', 1234567]]) assert.equal(numeroDe(s, caudal), n, s);
  for (const s of ['3,800', '3.800', '1.125', '1,775', '12 a', '1,2,3', '']) assert.equal(numeroDe(s, caudal), s, s);
  assert.equal(numeroDe('3,800', personas), 3800);
  assert.equal(numeroDe('-12,046', { tipo: 'numero', min: -18.5, max: 0.1 }), -12.046);
});

test('las horas van y vuelven entre Lima y UTC, también al cruzar el año', () => {
  assert.equal(aLima('2027-01-01T03:30:00Z'), '2026-12-31T22:30');
  assert.equal(aUtc('2026-12-31T22:30'), '2027-01-01T03:30:00Z');
});
