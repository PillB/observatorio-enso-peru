// Camas de hospital por zona, sin navegador: node --test python/tests/js/tablero-camas.test.mjs
// Los casos están escritos a mano; ninguno sale del cálculo que se prueba.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const JS = new URL('../../../public/assets/js/', import.meta.url);
const { ZONAS, enOrden, juntas, lee, secciones, titular } = await import(new URL('tablero/publico/camas.js', JS));
const { DEP_NAMES } = await import(new URL('lib/departamentos.js', JS));
const AHORA = Date.parse('2026-12-31T15:00:00Z'), HACE = (h) => new Date(AHORA - h * 36e5).toISOString();
const plano = (x) => String(x).replace(/<[^>]+>/g, ' ').replace(/\u00a0/g, ' ').replace(/\s+/g, ' ').trim();
const cama = (codigo, libres, todas, familia = 'camas-disponibles') => ({ id: `${familia}:${codigo}`, familia, dimension: 'salud', nombre: familia, valor: libres, unidad: 'camas', denominador: todas, nivel: null, ambito: codigo === 'PE' ? { nivel: 'pais', codigo, nombre: 'Perú' } : { nivel: 'departamento', codigo, nombre: DEP_NAMES[codigo] }, fuente: 'minsa-camas-dengue', datosHasta: HACE(10), estado: 'vigente', motivo: null, anterior: null, enlace: null });
const doc = (indicadores, { robot = 1, dato = 10 } = {}) => ({ schema: 'tablero-publico/1', demo: false, generadoEn: HACE(robot), corte: HACE(robot), indicadores, fuentes: [{ id: 'minsa-camas-dengue', institucion: 'MINSA', clase: 'conteo', estado: 'ok', leidoEn: HACE(robot), datosHasta: HACE(dato), maxAtrasoHoras: 60, url: 'https://www.minsa.gob.pe/' }] });
const DIA = [cama('PE', 300, 1000), cama('23', 1, 20), cama('04', 50, 100), cama('15', 200, 800), cama('07', 0, 0), cama('08', 30, 20), cama('PE', 0, 10, 'camas-uci-disponibles')];
const todas = (_id, l) => ({ son: l, pie: '' });

test('las cinco zonas reparten los 25 departamentos, sin repetir ni olvidar', () => {
  assert.deepEqual(ZONAS.flatMap((z) => z.deptos).sort(), Object.keys(DEP_NAMES).sort());
});

test('una zona suma camas, no promedia porcentajes, y nombra a quien no informó', () => {
  const d = lee(doc(DIA), AHORA), sur = juntas(d.tipos.camas.deptos, ['04', '23', '21']);
  assert.deepEqual([sur.libres, sur.todas, Math.round(sur.pct * 10) / 10, sur.faltan], [51, 120, 57.5, ['21']], 'el promedio de 95 y 50 sería 72,5');
  assert.equal(juntas(d.tipos.camas.deptos, ['21']).pct, null, 'sin nadie que informe no es 0 %');
});

test('cero camas o más libres que camas no es un dato', () => {
  const { deptos } = lee(doc(DIA), AHORA).tipos.camas;
  assert.deepEqual([...deptos.keys()].sort(), ['04', '15', '23']);
});

test('arriba va una sola cifra, la del país como la da la fuente, y qué hospitales faltan', () => {
  const texto = plano(titular({ d: lee(doc(DIA), AHORA), ahora: AHORA }));
  assert.match(texto, /^70 % de las camas de hospital del país están ocupadas ; quedan 300 de 1000\./);
  assert.match(texto, /no incluye EsSalud, clínicas ni hospitales militares o policiales/);
  assert.doesNotMatch(texto, /atrasado/);
  assert.match(plano(titular({ d: lee(doc([]), AHORA), ahora: AHORA })), /^s\/d/);
});

test('un dato viejo se dice, sea porque el robot se detuvo o porque la fuente no publicó', () => {
  for (const x of [{ robot: 25 }, { dato: 61 }]) assert.match(plano(titular({ d: lee(doc(DIA, x), AHORA), ahora: AHORA })), /Dato atrasado/, JSON.stringify(x));
});

test('una cifra vencida dice lo último que se supo, sin color ni alerta', () => {
  const d = lee(doc(DIA, { dato: 61 }), AHORA), s = secciones({ d, tipo: 'camas', marcado: '', geo: { pais: null, falla: '' } }, (_id, l) => { assert.ok(l.every((z) => z.gravedad === null)); return todas(_id, l); });
  const todo = `${titular({ d, ahora: AHORA })} ${s['cam-zonas'].cuerpo} ${s['cam-deptos'].cuerpo}`;
  assert.match(plano(todo), /70 % de las camas/);
  assert.doesNotMatch(todo, /tb-m-t\d/);
  assert.match(String(titular({ d: lee(doc(DIA), AHORA), ahora: AHORA })), /tb-m-t\d/, 'la del día sí lleva color');
  assert.deepEqual(s['cam-deptos'].resumen().map(([a, b, c]) => [plano(`${a} ${b}`), c]), [['95 % ocupadas en Tacna', false]]);
  assert.deepEqual(['cam-deptos', 'cam-zonas', 'cam-mapa'].map((x) => s[x].rango), [null, null, null]);
});

test('la tabla va del más lleno al menos y termina en los que no informaron', () => {
  const orden = enOrden(lee(doc(DIA), AHORA).tipos.camas.deptos);
  assert.deepEqual(secciones({ d: lee(doc([]), AHORA), tipo: 'uci', marcado: '', geo: { pais: null, falla: '' } }, todas)['cam-deptos'].rango, null, 'sin dato no es gris');
  assert.deepEqual([orden.slice(0, 4), orden.length], [['23', '15', '04', '01'], 25]);
});

test('el mapa escribe el porcentaje entero, también cuando la cuenta da decimales', () => {
  const pais = JSON.parse(readFileSync(new URL('../../../public/assets/peru-map.json', import.meta.url)));
  const s = secciones({ d: lee(doc([cama('23', 9, 189)]), AHORA), tipo: 'camas', marcado: '', geo: { pais, falla: '' } }, todas);
  assert.match(plano(s['cam-mapa'].cuerpo), /(^| )95( |$)/);
  assert.doesNotMatch(plano(s['cam-mapa'].cuerpo), /95[.,]\d/);
});

test('plegadas, las secciones dicen lo más lleno', () => {
  const s = secciones({ d: lee(doc(DIA), AHORA), tipo: 'camas', marcado: '', geo: { pais: null, falla: 'HTTP 500' } }, todas);
  assert.deepEqual(s['cam-deptos'].resumen().map(([a, b]) => plano(`${a} ${b}`)), ['95 % ocupadas en Tacna']);
  assert.deepEqual(s['cam-zonas'].resumen().map(([a, b]) => plano(`${a} ${b}`)), ['75 % ocupadas en Lima y Callao']);
  assert.deepEqual(['cam-deptos', 'cam-zonas', 'cam-mapa'].map((x) => [s[x].rango, s[x].resumen()[0][2]]), [[3, true], [2, false], [3, true]], 'solo el rojo alerta');
  assert.match(plano(s['cam-mapa'].cuerpo), /No llegó el mapa \(HTTP 500\)/);
});

const essalud = (codigo, ocupadas, camas, mes = 'noviembre de 2026') => ({ ...cama(codigo, ocupadas, camas, 'essalud-camas-ocupadas'), nombre: `Camas de EsSalud ocupadas en promedio en ${mes}`, fuente: 'essalud-camas', datosHasta: '2026-12-01T04:59:59Z' });
const CON_ESSALUD = [...DIA, essalud('PE', 800, 1000), essalud('15', 450, 500), essalud('07', 30, 100), essalud('23', 9, 8)];

test('EsSalud va aparte, con su mes, y no se suma con las camas del MINSA', () => {
  const d = lee(doc(CON_ESSALUD), AHORA), arriba = plano(titular({ d, ahora: AHORA })), s = secciones({ d, tipo: 'camas', marcado: '', geo: { pais: null, falla: '' } }, todas);
  assert.match(arriba, /^70 % de las camas de hospital del país/, 'la cifra del país sigue siendo la del MINSA');
  assert.match(arriba, /EsSalud: 80 % 800 de 1000 camas ocupadas, en promedio en noviembre de 2026/);
  const capital = plano(s['cam-zonas'].cuerpo).match(/Lima y Callao.*?EsSalud, noviembre de 2026 (.*?) Lima/)[1];
  assert.equal(capital, '80 % 480 de 600', 'suma camas: el promedio de 90 y 30 sería 60');
  const fila = (c) => plano(String(s['cam-deptos'].cuerpo).split(`data-fila="${c}"`)[1].split('</tr>')[0]);
  assert.match(fila('15'), / 90 % 450 de 500$/);
  assert.match(fila('23'), / s\/d$/, 'más ocupadas que camas no es un dato');
});

test('sin EsSalud, o sin su mes, la página queda como estaba', () => {
  for (const filas of [DIA, [...DIA, essalud('PE', 8, 10, 'un mes')]]) {
    const d = lee(doc(filas), AHORA), s = secciones({ d, tipo: 'camas', marcado: '', geo: { pais: null, falla: '' } }, todas);
    assert.equal(d.essalud, null);
    assert.doesNotMatch(plano(`${titular({ d, ahora: AHORA })} ${s['cam-zonas'].cuerpo} ${s['cam-deptos'].cuerpo}`).replace('no incluye EsSalud', ''), /EsSalud/);
  }
});

const clinica = (codigo, camas, n, mes = 'noviembre de 2026') => ({ ...cama(codigo, camas, null, 'clinicas-camas'), nombre: `Camas en ${n} establecimientos privados, ${mes}`, nivel: null, fuente: 'clinicas-camas', datosHasta: '2026-12-01T04:59:59Z' });
const CON_CLINICAS = [...CON_ESSALUD, clinica('PE', 6868, 317), clinica('15', 3000, 120), clinica('07', 200, 9), { ...clinica('23', 1, 1), nombre: 'Camas en 1 establecimiento privado, noviembre de 2026' }];

test('las clínicas dicen cuántas camas tienen, nunca cuántas están ocupadas, y no cambian lo demás', () => {
  const d = lee(doc(CON_CLINICAS), AHORA), arriba = plano(titular({ d, ahora: AHORA })), s = secciones({ d, tipo: 'camas', marcado: '', geo: { pais: null, falla: '' } }, todas);
  assert.match(arriba, /^70 % de las camas de hospital del país/, 'la cifra del país sigue siendo la del MINSA');
  assert.match(arriba, /EsSalud: 80 % 800 de 1000/);
  assert.match(arriba, /Clínicas: 6868 camas en total en 317 establecimientos privados, noviembre de 2026/);
  const zonas = plano(s['cam-zonas'].cuerpo);
  assert.match(zonas, /Clínicas 3200 camas/, 'Lima y Callao suman');
  assert.match(zonas, /Clínicas 1 cama /);
  assert.equal(zonas.match(/Clínicas /g).length, 2, 'una zona sin clínicas no escribe un cero');
  const fila = (c) => plano(String(s['cam-deptos'].cuerpo).split(`data-fila="${c}"`)[1].split('</tr>')[0]);
  assert.match(fila('15'), / 90 % 450 de 500 3000$/);
  assert.match(fila('20'), / s\/d$/);
});

test('sin el total de las clínicas, la página queda como estaba', () => {
  for (const filas of [CON_ESSALUD, [...CON_ESSALUD, clinica('15', 3000, 120)], [...CON_ESSALUD, clinica('PE', 6868, 317, 'un mes')]]) {
    const d = lee(doc(filas), AHORA), s = secciones({ d, tipo: 'camas', marcado: '', geo: { pais: null, falla: '' } }, todas);
    assert.equal(d.clinicas, null);
    assert.doesNotMatch(plano(`${titular({ d, ahora: AHORA })} ${s['cam-zonas'].cuerpo} ${s['cam-deptos'].cuerpo}`), /Clínicas|SUSALUD/);
  }
});

test('septiembre se lee con «p» o sin ella', () => {
  for (const mes of ['setiembre de 2026', 'septiembre de 2026']) assert.equal(lee(doc([...DIA, essalud('PE', 800, 1000, mes)]), AHORA).essalud?.mes, mes);
});
