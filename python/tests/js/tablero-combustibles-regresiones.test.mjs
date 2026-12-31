import assert from 'node:assert/strict';
import test from 'node:test';
import { ESQUEMA, PRODUCTOS, revisa } from '../../../public/assets/js/tablero/publico/combustibles-documento.js';
import { cambioDe, capaPais, contraElPais, primero, precioDe } from '../../../public/assets/js/tablero/publico/combustibles-modelo.js';

const ANTES = '2026-12-29', CORTE = '2026-12-30';
function documento() {
  const fuentes = ['precios', 'planta', 'boletin', 'existencias', 'referencia', 'petroleo'].map((id) => (
    { id, datosHasta: CORTE, maxDias: 2, url: 'https://example.invalid' }
  ));
  return {
    schema: ESQUEMA, extraido: CORTE, minimo: 5, fuentes, fechas: [ANTES, CORTE],
    fotos: { [ANTES]: { PE: {} }, [CORTE]: { PE: {}, '04': { diesel: [20, 12] } } },
    serie: Object.fromEntries(PRODUCTOS.map((q) => [q, { PE: [null, null], ...(q === 'diesel' && { '04': [19, 20] }) }])),
    planta: { filas: [] }, abastecimiento: { filas: [] }, referencia: { filas: [] }, internacional: { diesel: [] },
  };
}

test('sin precio nacional se conserva el precio regional sin comparación ni color', () => {
  const doc = revisa(documento());
  assert.equal(precioDe(doc, 'diesel', '04').v, 20);
  assert.equal(contraElPais(doc, 'diesel', '04'), null);
  const pide = { q: 'diesel', medida: 'precio', periodo: 'hoy' };
  assert.equal(capaPais(doc, pide, '04').deptos.has('04'), false);
  doc.fotos[CORTE].PE.diesel = [21, 80];
  assert.equal(contraElPais(doc, 'diesel', '04'), -4.8);
  assert.equal(capaPais(doc, pide, '04').deptos.has('04'), true);
});

test('el cambio sin conteo anterior aparece en el mapa pero no encabeza el titular', () => {
  const doc = revisa(documento());
  assert.deepEqual(cambioDe(doc, 'diesel', '04', 'hoy'), { v: 5.3, de: 19, a: 20, n: null });
  assert.equal(primero(doc, 'diesel', 'hoy'), null);
  const mapa = capaPais(doc, { q: 'diesel', medida: 'cambio', periodo: 'hoy' }, '04');
  assert.match(mapa.deptos.get('04').dice, /sin conteo de establecimientos/);
  doc.fotos[ANTES]['04'] = { diesel: [19, 11] };
  assert.equal(primero(doc, 'diesel', 'hoy').n, 11);
});

test('se rechazan fechas imposibles, precios escritos como texto y conteos no enteros', () => {
  const fecha = documento(), precio = documento(), conteo = documento();
  fecha.extraido = '2027-02-30';
  precio.fotos[CORTE]['04'].diesel[0] = '20';
  conteo.fotos[CORTE]['04'].diesel[1] = 5.5;
  assert.throws(() => revisa(fecha), /no trae qué día/);
  assert.throws(() => revisa(precio), /trae algo imposible/);
  assert.throws(() => revisa(conteo), /establecimientos/);
});
