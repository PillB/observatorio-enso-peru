import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { afuera, alertasRojas } from '../../../public/assets/js/tablero/modelo1.js';
import { detalleDimension } from '../../../public/assets/js/tablero/pantalla1.js';
import { puntos, tramoDe, viasDe } from '../../../public/assets/js/tablero/vias.js';

// Tramos del reporte del MTC del 26 de diciembre de 2026.
const AHORA = Date.parse('2026-12-26T21:00:00Z');
const TARDE = Date.parse('2026-12-27T21:49:00Z');
const base = { dimension: 'transporte', unidad: 'tramo', fuente: 'f', denominador: null, valor: null, nivel: null, estado: 'vigente', motivo: null, anterior: null, enlace: null };
const distrito = (codigo, nombre) => ({ nivel: 'distrito', codigo, nombre });
const hecho = (id, codigo, nombre, dia, texto) => ({ ...base, id, ambito: distrito(codigo, nombre), datosHasta: `2026-${dia}T05:00:00Z`, nombre: texto });
const total = (valor, denominador) => ({ ...base, id: 'vias:PE', nombre: 'Vías nacionales interrumpidas', unidad: 'tramos afectados', ambito: { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' }, valor, denominador, datosHasta: '2026-12-26T05:00:00Z', enlace: 'https://x.pe/r.xlsx' });
const OCONA = hecho('tramo:7133', '040206', 'Ocoña (Arequipa)', '12-25', 'Panamericana Sur, km 780+050 a 780+100, cerrada por erosión de plataforma. Tramo: Atico - Ocoña');
const OLLACHEA = hecho('tramo:7110', '210307', 'Ollachea (Puno)', '12-21', 'Corredor Víal Interoceánico Sur, km 251+520 a 253+700, cerrada por huaico. Tramo: San Gabán - Ollachea. Ruta alterna: Puerto Maldonado - Puente Inambari - Urcos - Juliaca');
const SUYO = hecho('tramo:7033', '200210', 'Suyo (Piura)', '12-08', 'PE-1NL, km 104+473 a 104+781, cerrada por colapso de puente. Tramo: Tambo Grande - Puente Macará');
const MATEO = hecho('via-limitada:7132', '150728', 'San Mateo (Lima)', '12-24', 'Carretera Central, km 95+800 a 99+000, paso restringido por huaico; un solo carril. Tramo: Pte. Ricardo Palma - La Oroya');
const TAMBO = hecho('via-limitada:6223', '120608', 'Río Tambo (Junín)', '06-04', 'PE-5SB, km 49+600 a 49+633, paso restringido por socavación de puente. Tramo: Dv. Bajo Kimiriki - Dv. Ocopa');
const TODOS = [total(3, 124), OCONA, OLLACHEA, SUYO, MATEO, TAMBO];
const MOTIVO = 'El último reporte es el del 26/12';
const ATRASADOS = TODOS.map((i) => ({ ...i, estado: 'atrasado', motivo: MOTIVO }));
const docs = (...indicadores) => ({ interno: null, prospectiva: null, externo: { generadoEn: '2026-12-26T20:59:00Z', fuentes: [{ id: 'f', clase: 'reporte', institucion: 'MTC', producto: 'x', url: 'https://x.pe/', maxAtrasoHoras: 9600 }], indicadores } });
const fila = (l, ahora = AHORA) => afuera(docs(...l), ahora).find((f) => f.id === 'transporte');
const familia = (i) => ({ ...i, familia: i.id.split(':')[0] });
const vista = (l, ahora = AHORA) => viasDe(l.map(familia), ahora);

test('la cifra dice cuántos están cerrados de todos los afectados', () => {
  assert.equal(fila(TODOS).cifra, '3 cerrados de 124 afectados');
  assert.equal(fila([total(1, 124), SUYO]).cifra, '1 cerrado de 124 afectados');
  assert.equal(fila([total(3, null), SUYO]).cifra, '3 tramos afectados', 'sin el total no se inventa la parte');
});

test('de un tramo se leen la ruta, el kilómetro, la causa, el límite, entre qué lugares va y la ruta alterna', () => {
  const o = tramoDe(familia(OLLACHEA));
  assert.deepEqual([o.via, o.km, o.que, o.entre, o.alterna, o.rango], ['Interoceánica Sur', 'km 251+520 a 253+700', 'huaico', 'San Gabán - Ollachea', 'Puerto Maldonado - Puente Inambari - Urcos - Juliaca', 3]);
  assert.deepEqual([tramoDe(familia(MATEO)).que, tramoDe(familia(MATEO)).rango], ['huaico, un solo carril', 2]);
  const sin = tramoDe(familia({ ...SUYO, nombre: 'PE-08, sin kilómetro en el reporte, cerrada por derrumbe (sin fecha del hecho)' }));
  assert.deepEqual([sin.km, sin.que, sin.desde], ['sin kilómetro en el reporte', 'derrumbe', null]);
  const duda = tramoDe(familia({ ...MATEO, nombre: 'PE-22, km 1+000, paso restringido por huaico; un solo carril (fecha del daño; no se sabe si cambió después). Tramo: A - B' }));
  assert.deepEqual([duda.que, duda.incierta, duda.entre, o.incierta], ['huaico, un solo carril', true, 'A - B', false]);
  const atico = tramoDe(familia({ ...OCONA, nombre: 'Panamericana Sur, km 722+800 a 735+000, paso restringido por derrumbe (hubo huaicos); un solo carril. Tramo: Atico - Ocoña' }));
  assert.deepEqual([atico.que, atico.entre], ['derrumbe (hubo huaicos), un solo carril', 'Atico - Ocoña']);
  const vieja = tramoDe(familia({ ...SUYO, nombre: 'PE-08, km 1+000, cerrada por derrumbe (el reporte dice que desde el 05/03/2024). Tramo: A - B' }));
  assert.deepEqual([vieja.que, vieja.desde, vieja.entre], ['derrumbe', Date.parse('2024-03-05T05:00:00Z'), 'A - B']);
  assert.equal(tramoDe(familia({ ...SUYO, nombre: 'Vía cortada' })), null);
});

test('el texto que escribe el robot es el que se lee aquí', () => {
  const py = readFileSync(new URL('../../enso/tablero/ext_mtc.py', import.meta.url), 'utf8');
  for (const trozo of ['{estado} por {', '("Tramo", "tramo")', '("Ruta alterna", "alterna")', '(sin fecha del hecho)', '(el reporte dice que desde el {', '(fecha del daño; no se sabe si cambió después)', '"sin kilómetro en el reporte"']) assert.ok(py.includes(trozo), trozo);
});

test('cada ruta principal lleva sus tramos, con más cierres antes; las demás cerradas van juntas y las limitadas, contadas', () => {
  const v = vista(TODOS);
  assert.deepEqual(v.rutas.map((r) => [r.nombre, r.cerrados, r.limitados]), [['Panamericana Sur', 1, 0], ['Interoceánica Sur', 1, 0], ['Carretera Central', 0, 1], ['Otras vías cerradas', 1, 0]]);
  assert.deepEqual([v.cerrados.length, v.limitados.length, v.conAlterna, v.nuevos, v.demoran], [3, 2, 1, 2, 119]);
  assert.deepEqual(v.otros, { cuantos: 1, donde: [['Junín', 1]] });
});

test('una vía cerrada hace años dice el año', () => {
  const vieja = { ...SUYO, datosHasta: '2025-12-26T05:00:00Z', nombre: 'PE-08, km 1+000, cerrada por derrumbe (el reporte dice que desde el 05/03/2024). Tramo: A - B' };
  assert.match(detalleDimension(fila([total(1, 1), vieja]), AHORA, { pestana: 'mapa', geo: {} }).toString(), /<td>5 mar 2024<\/td>/);
});

test('una vía limitada desde junio sigue en el detalle, y no se repite como agravante', () => {
  const f = fila(TODOS), dice = detalleDimension(f, AHORA, { pestana: 'mapa', geo: {} }).toString();
  assert.deepEqual(f.antiguos.map((i) => i.id), ['via-limitada:6223']);
  assert.equal(dice.split('data-id="via-limitada:6223"').length, 2);
  assert.doesNotMatch(dice, /Agravantes|Perú/);
});

test('con el reporte atrasado las vías se listan con su fecha, sin rojo en «Frente externo» ni en la cinta', () => {
  const f = fila(ATRASADOS, TARDE);
  assert.deepEqual([f.chip, f.grupo, f.texto], ['atrasado', 'crisis', `${MOTIVO}: vías cerradas en Ocoña (Arequipa), Ollachea (Puno) y 1 lugar más`]);
  assert.equal(alertasRojas(afuera(docs(...ATRASADOS), TARDE)).length, 0);
  assert.match(detalleDimension(f, TARDE).toString(), /El último reporte es el del 26\/12: el paso pudo cambiar/);
  assert.doesNotMatch(detalleDimension(fila(TODOS), AHORA).toString(), /pudo cambiar/);
});

test('unas notas de prensa o un modelo vigentes no reemplazan a las vías cerradas del último reporte', () => {
  const vigente = (id, nombre) => ({ ...total(13, null), id, nombre, datosHasta: '2026-12-27T21:00:00Z' });
  const l = [...ATRASADOS, vigente('titulares-transporte:PE', 'Notas de prensa'), vigente('vias-crecida:PE', 'Vía nacional en ríos con crecida')];
  assert.match(fila(l, TARDE).texto, /^El último reporte es el del 26\/12: vías cerradas en Ocoña/);
});

for (const [rango, dice] of [[0, /^El último/], [2, /^Tumbes; el último reporte es el del 26\/12: vías cerradas en Ocoña/]]) {
  test(`un nivel ${rango} registrado a mano no calla las vías cerradas del último reporte`, () => {
    const mano = { tipo: 'registro_externo', id: 'm', dimension: 'transporte', hecho: 'Puente', ambito: { nivel: 'departamento', codigo: '24', nombre: 'Tumbes' }, valor: null, rango, corte: '2026-12-27T20:00:00Z', vigenteHasta: '2026-12-28T20:00:00Z', fuente: 'MTC', enlace: null };
    const f = afuera({ ...docs(...ATRASADOS), interno: { registros: [mano] } }, TARDE).find((x) => x.id === 'transporte');
    assert.match(f.texto, dice);
    assert.equal(f.grupo, 'crisis');
  });
}

test('con tramos atrasados y sin el conteo, la fila queda sin hora y «Frente externo» se arma igual', () => {
  const f = fila(ATRASADOS.slice(1), TARDE);
  assert.deepEqual([f.chip, f.hora], ['atrasado', null]);
  assert.match(detalleDimension(f, TARDE).toString(), /Ocoña/);
});

test('la cinta dice el lugar y la causa, no el tramo ni la ruta alterna', () => {
  const textos = alertasRojas(afuera(docs(...TODOS), AHORA)).map((a) => a.texto);
  assert.ok(textos.includes('Ollachea (Puno): Corredor Víal Interoceánico Sur, km 251+520 a 253+700, cerrada por huaico'));
});

test('si no llegó la lista o un nombre no se entiende, queda la tabla común, con los departamentos en cero plegados', () => {
  assert.equal(vista([total(3, 124)]), null);
  assert.equal(vista([...TODOS, { ...SUYO, nombre: 'Vía cortada' }]), null);
  const cero = { ...total(0, 0), id: 'vias:15', ambito: { nivel: 'departamento', codigo: '15', nombre: 'Lima' } };
  const dice = detalleDimension(fila([total(3, 124), cero]), AHORA).toString();
  assert.match(dice, /Todo el país/);
  assert.match(dice.split('tb-calma')[1], /<summary>1 lugar sin vías cerradas ni alertas<.*>Lima</s);
  assert.doesNotMatch(dice.split('tb-calma')[0], />Lima</);
  assert.match(detalleDimension(fila([total(0, 0)]), AHORA).toString(), /Ningún tramo cerrado/);
});

test('el punto va en su distrito; dos tramos del mismo distrito comparten uno, con el peor color', () => {
  const pais = JSON.parse(readFileSync(new URL('../../../public/assets/peru-map.json', import.meta.url), 'utf8'));
  const otros = [{ ...MATEO, id: 'via-limitada:9', ambito: OCONA.ambito }, { ...OCONA, id: 'tramo:9' }];
  const l = puntos(pais, vista([...TODOS, ...otros]).tramos), ocona = l.find((p) => p.lugar === 'Ocoña');
  assert.equal(l.length, 5);
  assert.deepEqual([ocona.rango, ocona.cuantos], [3, 2]);
  // Ocoña está en 16,43° S y 73,11° O; la proyección es la de peru-map.json.
  const { lon0, lat1, k, cos } = pais.lonLat;
  assert.ok(Math.hypot(ocona.x - (-73.11 - lon0) * cos * k, ocona.y - (lat1 + 16.43) * k) < 12);
});

test('sin ninguna vía interrumpida, Transporte va en «Además», no en «En riesgo»', () => {
  assert.equal(fila([total(0, 124)]).grupo, 'calma');
});

// --- Las carreteras hacia las agencias, en «Frente interno» --------------------------------------------------------------

const { adentro } = await import(new URL('../../../public/assets/js/tablero/modelo1.js', import.meta.url));
const { cierresPorDepto } = await import(new URL('../../../public/assets/js/tablero/vias.js', import.meta.url));
const { agencias: tablaDe } = await import(new URL('../../../public/assets/js/tablero/modelo3.js', import.meta.url));
const { readFileSync: leeEj } = await import('node:fs');
const EJ = (n) => JSON.parse(leeEj(new URL(`../../../docs/tablero/contrato/ejemplos/${n}.json`, import.meta.url), 'utf8'));
const sedeEn = (departamento, cierres, clase = 'agencia') => ({ departamento, cierres, clase });
const lineaDe = (tabla) => { const { interno } = { interno: EJ('interno') }; return adentro(interno, Date.parse(interno.generadoEn), tabla).find((b) => b.id === 'entorno').vias; };
const cierre = (codigo, k, a, b, estado = 'vigente') => ({ id: `tramo:${k}`, familia: 'tramo', estado, valor: null, ambito: { codigo }, nombre: `PE-3N, km ${a}+000 a ${b}+000, cerrada por huaico. Tramo: A - B` });
const pais = (valor, estado = 'vigente') => ({ id: 'vias:PE', familia: 'vias', estado, valor, ambito: { codigo: 'PE' } });

test('las vías cerradas se dicen por departamento con agencias: Piura y La Libertad primero, y las demás solo si tienen', () => {
  assert.equal(lineaDe([sedeEn('Arequipa', 3), sedeEn('Lima', 0), sedeEn('La Libertad', 0), sedeEn('Piura', 1), sedeEn('Piura', 1), sedeEn('Loreto', 9, 'oficina')]),
    'Vías nacionales cerradas (MTC): Piura 1, La Libertad 0, Arequipa 3');
  assert.equal(lineaDe([sedeEn('Lima', 0), sedeEn('Ica', 0)]), 'Vías nacionales cerradas (MTC): ninguna donde hay agencias');
  assert.equal(lineaDe([sedeEn('Piura', null)]), 'Vías nacionales cerradas: sin dato', 'sin reporte no se dice cero');
  assert.equal(lineaDe([]), '');
});

test('tres cierres sin kilómetro en la misma vía pueden ser uno: no son tres lugares', () => {
  const sin = (id) => ({ ...cierre(id, 1, 1, 9), nombre: 'PE-1N, sin kilómetro en el reporte, cerrada por huaico' });
  assert.equal(cierresPorDepto([pais(3), sin('200101'), sin('200102'), sin('200103')])('20'), 1);
  const otra = { ...sin('200103'), nombre: 'PE-08, sin kilómetro en el reporte, cerrada por huaico' };
  assert.equal(cierresPorDepto([pais(3), sin('200101'), sin('200102'), otra])('20'), 2, 'dos vías sí son dos lugares');
});

test('los cierres de un departamento se cuentan por lugar, y sin toda la lista no hay cifra', () => {
  const son = [cierre('200101', 1, 1, 9), cierre('200102', 2, 3, 4), cierre('200103', 3, 20, 21)];
  const de = cierresPorDepto([pais(3), ...son]);
  assert.deepEqual([de('20'), de('13')], [2, 0]);
  assert.equal(cierresPorDepto([pais(5), ...son])('20'), null, 'faltan dos de la lista');
  assert.equal(cierresPorDepto([pais(3, 'atrasado'), ...son])('20'), null);
  assert.equal(cierresPorDepto(son)('13'), null);
});

test('la tabla de agencias dice aparte lo que vio quien está ahí y lo que el MTC dice del departamento', () => {
  const docs = { externo: EJ('externo'), interno: EJ('interno'), prospectiva: null }, ahora = Date.parse(docs.interno.generadoEn);
  docs.externo.indicadores = docs.externo.indicadores.filter((i) => !/^(vias|tramo):/.test(i.id));
  assert.ok(tablaDe(docs, ahora).every((x) => x.cierres === null));
});
