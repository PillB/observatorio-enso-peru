// El color provisional del Chira en Sullana: desde 1800 m³/s, ámbar; desde 2500, rojo. Solo del máximo de 24 horas en la presa Sullana.
// Sin navegador: node --test python/tests/js/tablero-chira.test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url), trae = (f) => import(new URL(f, JS));
const { afuera, alertasRojas, titular } = await trae('modelo1.js');
const { conSemaforo, lineasDe } = await trae('semaforo.js');
const { cortesDe } = await trae('cortes-periodo.js');
const { enSuPeriodo } = await trae('periodo-filas.js');
const { cincoTemas } = await trae('temas.js');
const { explicaTema, tarjeta } = await trae('temas-vista.js');
const { detalleDimension } = await trae('pantalla1.js');

const AHORA = Date.parse('2026-12-30T15:00:00Z'), HORA = '2026-12-30T12:00:00Z';
const BASE = JSON.parse(readFileSync(new URL('../../../docs/tablero/contrato/ejemplos/externo.json', import.meta.url), 'utf8'));
const texto = (h) => String(h).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
const PECHP = { dimension: 'rios', clase: 'observado', institucion: 'PECHP', fuente: 'pechp-chira-piura', unidad: 'm3/s', denominador: null, anterior: null, enlace: null, motivo: null, nivel: null, datosHasta: HORA, estado: 'vigente' };
const punto = (codigo, valor, mas = {}) => ({ ...PECHP, id: `caudal-maximo:${codigo}`, nombre: 'Caudal, máximo en 24 horas', ambito: { nivel: 'estacion', codigo, nombre: codigo === 'PECHP-SULLANA' ? 'Río Chira, Sullana (Piura)' : codigo }, valor, ...mas });
const chira = (valor, mas) => punto('PECHP-SULLANA', valor, mas);
const senamhi = (rango) => ({ ...PECHP, id: 'rio-estacion:S1', fuente: 'senamhi-rios', institucion: 'SENAMHI', unidad: 'nivel', valor: null, nombre: 'Umbral', ambito: { nivel: 'estacion', codigo: 'S1', nombre: 'Puente Simón Rodríguez' }, nivel: { rango, texto: 'x', escala: 'x', original: 'x' } });
const FUENTE = { ...BASE.fuentes[0], estado: 'ok', datosHasta: HORA, maxAtrasoHoras: 36 };
const filas = (...l) => afuera({ externo: { ...BASE, indicadores: l, fuentes: [{ ...FUENTE, id: 'pechp-chira-piura' }, { ...FUENTE, id: 'senamhi-rios' }] }, interno: null, prospectiva: null }, AHORA);
const inundacion = (f, cortes) => conSemaforo(cincoTemas(f), f, cortes).find((t) => t.id === 'inundacion');
const numero = (...l) => inundacion(filas(...l)).despues.find((x) => x.id === 'caudal-sullana');
const detalle = (...l) => texto(detalleDimension(filas(...l).find((f) => f.id === 'rios'), AHORA));
const nivelEnDetalle = (...l) => /Fuente (\S+(?: dato)?) Río Chira, Sullana/.exec(detalle(...l))?.[1];

test('ámbar justo desde 1800 y rojo justo desde 2500, igual en su número y en su fila del detalle', () => {
  const casos = [[1799, 'verde', 'Conteo'], [1799.94, 'verde', 'Conteo'], [1799.95, 'ambar', 'Naranja'], [1800, 'ambar', 'Naranja'], [2434, 'ambar', 'Naranja'], [2499, 'ambar', 'Naranja'], [2499.94, 'ambar', 'Naranja'], [2499.95, 'rojo', 'Rojo'], [2500, 'rojo', 'Rojo'], [3060, 'rojo', 'Rojo']];
  for (const [v, color, fila] of casos) assert.deepEqual([v, numero(chira(v)).semaforo.color, nivelEnDetalle(chira(v))], [v, color, fila]);
});

test('siempre dice que el corte es provisional y del equipo: en su ventana, en el color del tema y sobre la tabla', () => {
  const t = inundacion(filas(chira(2730))), dicho = lineasDe(numero(chira(2730)).semaforo).map((l) => l.join(': ')).join('\n');
  assert.match(dicho, /^Rojo: 2[\s\u00a0]?730 m³\/s\n/, 'es un punto y no el país');
  assert.match(dicho, /desde 2[\s\u00a0]?500 m³\/s\. Es un corte provisional del equipo, no un aviso oficial/);
  const tema = explicaTema(t, AHORA).lineas.map((l) => l.join(': ')).join('\n');
  assert.match(tema, /Manda: [^\n]*Chira en Sullana[^\n]*Corte: desde 2[\s\u00a0]?500 m³\/s \(corte provisional\)/);
  assert.match(tema, /corte provisional del equipo, no un aviso oficial/);
  assert.match(texto(tarjeta(t, AHORA)), /En rojo: río Chira en Sullana \(corte provisional\)/, 'un rojo se nombra en la tarjeta');
  assert.equal(numero(chira(2730)).donde.vacio, 'Se mide en un solo lugar: el que dice su nombre.');
  assert.match(detalle(chira(1800)), /1800 m³\/s\. Corte provisional del equipo/, 'también en su fila');
  assert.match(detalle(chira(2730)), /Color del equipo, no oficial\. En rojo, el caudal máximo en 24 horas del Chira en Sullana, desde 2500 m³\/s; en naranja, desde 1800\. Es un corte provisional/);
  assert.doesNotMatch(detalle(chira(1799)), /provisional/);
});

test('no vale para otro punto, ni para el caudal de las 07:00, que es menor', () => {
  const otros = [punto('PECHP-POECHOS', 4200), punto('PECHP-ARDILLA', 4200), chira(4200, { id: 'caudal:PECHP-SULLANA', nombre: 'Caudal, a las 07:00' })];
  const t = inundacion(filas(chira(1000), ...otros));
  assert.equal(t.color.cuentan.some((x) => x.rango), false);
  assert.doesNotMatch(detalle(chira(1000), ...otros), /Rojo|Naranja/);
});

test('un informe atrasado o sin la cifra no pinta ni da verde', () => {
  for (const malo of [chira(2730, { estado: 'atrasado', motivo: 'no respondió' }), chira(null, { estado: 'sin_dato', motivo: 'en blanco' })]) {
    assert.equal(numero(malo).semaforo, null, malo.estado);
    assert.ok(inundacion(filas(malo)).color.falta.some((x) => /Chira/.test(x)), malo.estado);
    assert.doesNotMatch(nivelEnDetalle(malo) || '', /Rojo|Conteo/, malo.estado);
    assert.doesNotMatch(detalle(malo), /Corte provisional del equipo/, malo.estado);
  }
});

test('el nivel del SENAMHI sigue mandando: el verde nuestro no lo baja, y nuestro rojo no entra como aviso ni en el titular', () => {
  const bajo = inundacion(filas(chira(1500), senamhi(3)));
  assert.deepEqual([bajo.color.rango, bajo.color.equipo, bajo.color.mandan.map((x) => x.oficial)], [3, false, [true]]);
  const alto = filas(chira(2730), senamhi(0)), tema = inundacion(alto);
  assert.deepEqual([tema.color.rango, tema.color.equipo], [3, true]);
  assert.deepEqual(alertasRojas(alto), []);
  assert.doesNotMatch(titular(alto), /Rojo|Chira/);
  assert.equal(alto.find((f) => f.id === 'rios').chip, 'r0');
});

test('al mirar otro periodo conserva el color de hoy, y lo dice', () => {
  for (const p of ['semana', 'mes', 'temporada']) {
    const x = inundacion(filas(chira(2730)), cortesDe(p)).despues.find((y) => y.id === 'caudal-sullana');
    assert.deepEqual([x.semaforo.color, x.semaforo.dice.startsWith('hoy, ')], ['rojo', true], p);
  }
});

test('en «Indicadores», el caudal máximo de un periodo sigue diciendo el mayor de sus estaciones y no solo el de Sullana', () => {
  const semana = (valor) => ({ periodos: { semana: { valor, desde: '2026-12-24', hasta: '2026-12-30' } } });
  const f = filas(chira(2730, semana(3060)), punto('PECHP-ARDILLA', 1324, semana(4200)));
  assert.match(enSuPeriodo(f.find((x) => x.id === 'rios').lista, f, 'semana'), /^el mayor, PECHP-ARDILLA: 4200/);
});
