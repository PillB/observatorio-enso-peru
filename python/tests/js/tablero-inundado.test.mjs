// Las hectáreas inundadas y la ayuda en alimentos en la pantalla: dónde salen y qué no pueden cambiar.
// Sin navegador: node --test python/tests/js/tablero-inundado.test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url);
const { afueraDe } = await import(new URL('afuera.js', JS));
const { listo } = await import(new URL('formulas.js', JS));
const { medidaDe } = await import(new URL('medidas.js', JS));
const { afuera } = await import(new URL('modelo1.js', JS));
const { esAntiguo } = await import(new URL('reciente.js', JS));
const { detalleDimension } = await import(new URL('pantalla1.js', JS));

globalThis.document ??= { baseURI: 'https://ejemplo.pe/' }; // solo para armar los enlaces
const VACIO = JSON.parse(readFileSync(new URL('../../../docs/tablero/contrato/ejemplos/externo.json', import.meta.url), 'utf8'));
const AHORA = Date.parse('2026-12-29T15:10:00Z'), HOY = '2026-12-29T15:00:00Z', PASADA = '2026-12-29T11:01:46Z';
const LUGAR = { PE: ['nacional', 'Perú'], 20: ['departamento', 'Piura'], 200801: ['distrito', 'Sechura'], 200114: ['distrito', 'Tambo Grande'], 220201: ['estacion', 'Puente Sánchez Cerro'] };
const ind = (familia, codigo, dimension, mas = {}) => ({ id: `${familia}:${codigo}`, dimension, nombre: familia, unidad: 'ha', fuente: 'f', valor: null, denominador: null, anterior: null, enlace: null, motivo: null, nivel: null, datosHasta: HOY, estado: 'vigente',
  ambito: { codigo: String(codigo), nivel: LUGAR[codigo][0], nombre: LUGAR[codigo][1] }, ...mas });
const docs = (...l) => ({ externo: { ...VACIO, demo: false, generadoEn: HOY, fuentes: [{ ...VACIO.fuentes[0], id: 'f', institucion: 'Copernicus', clase: 'observado', estado: 'ok' }], indicadores: l }, interno: null, prospectiva: null });
const filas = (...l) => afuera(docs(...l), AHORA), fila = (id, ...l) => filas(...l).find((f) => f.id === id);
const HA = [ind('inundado-ha', 20, 'impacto', { valor: 17702, datosHasta: PASADA }), ind('inundado-ha', 200801, 'impacto', { valor: 11221, datosHasta: PASADA })];
const VICTIMAS = ind('fallecidos-lluvias', 'PE', 'impacto', { valor: 9, unidad: 'personas', nombre: 'Fallecidos por lluvias' });
const RIO = ind('rio-estacion', 220201, 'rios', { valor: 1200, nivel: { rango: 3, texto: 'Umbral rojo', escala: 'x', original: 3 } });
const seVe = (h) => String(h).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');

test('las hectáreas van con los ríos, y la fila de las víctimas no las cuenta', () => {
  assert.equal(fila('impacto', ...HA).lista.length, 0);
  assert.match(fila('impacto', ...HA, VICTIMAS).texto, /Fallecidos/);
  assert.match(seVe(detalleDimension(fila('rios', ...HA), AHORA)), /Sechura \(Piura\) distrito .*11\D?221 ha/);
});

test('un río en rojo sigue mandando en su fila', () => {
  const con = fila('rios', RIO, ...HA), sin = fila('rios', RIO);
  assert.deepEqual([con.chip, con.texto], [sin.chip, sin.texto]);
});

test('si el satélite no trae nada, los ríos no quedan sin dato ni una sede sin su aviso', () => {
  const callado = ind('inundado-ha', 200801, 'impacto', { estado: 'sin_dato', motivo: 'Copernicus: no respondió', datosHasta: null });
  assert.deepEqual([fila('rios', RIO, callado).chip, fila('rios', RIO, callado).texto], [fila('rios', RIO).chip, fila('rios', RIO).texto]);
  const lista = filas(callado).flatMap((f) => f.lista);
  assert.equal(afueraDe({ ubigeo: '200801', distrito: '200801', codigo: '200801', lat: -5.55, lon: -80.82 }, lista).falta, null);
});

test('las dos se pueden elegir como indicador, con su salvedad', () => {
  const f = filas(...HA, ind('ayuda-alimentos', 'PE', 'alimentos', { valor: 14, unidad: 'lugares' }));
  const ha = listo(medidaDe('inundado-ha'), f), ayuda = listo(medidaDe('ayuda-alimentos'), f);
  assert.deepEqual([ha.valor, ayuda.valor], [17702, 14]);
  assert.match(medidaDe('inundado-ha').nota, /dentro de las ciudades ni la altura del agua/);
  assert.match(medidaDe('ayuda-alimentos').nota, /no dónde falta comida/);
});

test('el detalle dice que las dos son señales parciales, una vez cada una, y lo demás no', () => {
  const ayuda = [ind('ayuda-alimentos', 'PE', 'alimentos', { valor: 14, unidad: 'lugares' }), ind('ayuda-alimento', 200114, 'alimentos', { nombre: 'INDECI entregó víveres' })];
  const dice = (id, ...l) => seVe(detalleDimension(fila(id, ...l), AHORA)), veces = (t) => t.split('señal parcial').length - 1;
  assert.match(dice('rios', RIO, ...HA), /Tierra inundada\. Es una señal parcial.*No ve toda el agua/);
  assert.match(dice('alimentos', ...ayuda), /Ayuda en alimentos\. Es una señal parcial.*un lugar que no figura puede necesitarla igual/);
  assert.deepEqual([veces(dice('rios', RIO, ...HA)), veces(dice('alimentos', ...ayuda)), veces(dice('rios', RIO))], [1, 1, 0]);
});

test('cada lugar de la ayuda sale con su distrito y su enlace, y no enciende un color', () => {
  const nota = ind('ayuda-alimento', 200114, 'alimentos', { nombre: 'INDECI entregó donaciones alimentarias en Tambogrande', enlace: 'https://www.gob.pe/institucion/indeci/noticias/1492603-x' });
  const f = fila('alimentos', nota), sale = String(detalleDimension(f, AHORA));
  assert.match(seVe(sale), /Ayuda Tambo Grande \(Piura\) distrito INDECI entregó/);
  assert.match(sale, /href="https:\/\/www\.gob\.pe\/institucion\/indeci\/noticias\/1492603-x"/);
  assert.ok(!/^r[1-3]$/.test(f.chip));
  assert.equal(esAntiguo({ ...f.lista[0], datosHasta: '2026-12-05T15:00:00Z' }, AHORA), false, 'una nota de hace tres semanas todavía dice a dónde fue la ayuda');
});
