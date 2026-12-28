// Pruebas de la propuesta de cortes de luz. fixtures/cortes-luz/consulta-alerta.json es un extracto de la respuesta
// real de Osinergmin del 28 de diciembre de 2026 a las 8:29; los valores esperados se leyeron en ella, no con este código.
import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { PROPOSALS } from '../build.mjs';

const require = createRequire(import.meta.url);
const luz = require('../lib/luz.js');
const GEO = require('../lib/luz-ubigeo.json');
const leer = (p) => readFileSync(new URL(p, import.meta.url), 'utf8');
const real = () => JSON.parse(leer('fixtures/cortes-luz/consulta-alerta.json'));
const AHORA = Date.parse('2026-12-28T08:29:43-05:00');
const unir = (previas, actuales) => luz.unir(previas, actuales, AHORA);
const cortes = (r = real()) => luz.leerCortes(r, GEO, AHORA);
const uno = (filas, registro) => filas.find((f) => f.registro === registro);
const flujo = PROPOSALS['cortes-luz/enso-n8n-cortes-luz.json'];
const nodo = (n) => flujo.nodes.find((x) => x.name === n);

test('cortes de luz: un corte con varios lugares es una sola fila y sus usuarios no se suman', () => {
  assert.equal(real().d.filter((f) => f.Reg_cod === '20266258').length, 2);
  assert.equal(cortes().filter((f) => f.registro === '20266258').length, 1);
  const c = uno(cortes(), '20266258');
  assert.deepEqual([c.inicio, c.fin, c.horas, c.usuarios], ['2026-12-27 16:07:00', '2026-12-27 16:31:00', '0.4', '18105']);
  assert.deepEqual([c.departamentos, c.provincias], ['Cajamarca; Lambayeque', 'Chiclayo; San Miguel']);
  assert.equal(uno(cortes(), '20266257').horas, '10.77', 'de 06:02:05 a 16:48:15 son 10 h 46 min');
});

test('cortes de luz: la hora de fin en blanco queda vacía, nunca en cero', () => {
  const crudo = real().d.find((f) => f.Reg_cod === '20266264');
  assert.equal(crudo.Fec_fin.trim(), '');
  const c = uno(cortes(), '20266264');
  assert.deepEqual([c.fin, c.horas], ['', '']);
});

test('cortes de luz: un ubigeo que solo dice el departamento no inventa la provincia', () => {
  const f = real().d[0];
  const [c] = cortes({ d: [{ ...f, Sis_ubigeo: '200000' }] });
  assert.deepEqual([c.departamentos, c.provincias], ['Piura', '']);
});

test('cortes de luz: el registro doble se señala y no se cuenta dos veces', () => {
  const filas = unir([], cortes());
  assert.equal(uno(filas, '20266061').repetido_de, '20266060');
  assert.equal(uno(filas, '20266060').repetido_de, '');
  assert.equal(uno(filas, '20265990').repetido_de, '20265989');
  const conFin = (registro) => {
    const par = cortes().map((c) => (['20266060', '20266061'].includes(c.registro) ? { ...c, fin: c.registro === registro ? '2026-12-26 23:00:00' : '' } : c));
    return unir([], par).filter((f) => f.repetido_de).map((f) => f.registro).filter((r) => r.startsWith('2026606'));
  };
  assert.deepEqual(conFin('20266061'), ['20266060'], 'se cuenta el que trae la hora de fin');
  assert.deepEqual(conFin('20266060'), ['20266061']);
  const otra = cortes().map((c) => (c.registro === '20266061' ? { ...c, lugares: 'OTRO' } : c));
  assert.equal(uno(unir([], otra), '20266061').repetido_de, '', 'con otro lugar es otro corte');
});

test('cortes de luz: el CSV se vuelve a leer igual, con comas, comillas y saltos', () => {
  const filas = unir([], cortes());
  filas[0].detalle = 'Dice "falla", en\ndos líneas';
  assert.deepEqual(luz.leerCsv(luz.escribirCsv(filas)), filas);
  assert.throws(() => luz.leerCsv('registro,inicio\n1,2\n'), /columnas esperadas/);
  assert.throws(() => luz.leerCsv(luz.escribirCsv(filas).replace(/,no\n$/, '\n')), /columnas esperadas/);
});

test('cortes de luz: lo que sale de los 30 días se conserva y lo que la empresa retira se señala', () => {
  const todas = unir([], cortes());
  const viejo = { ...todas[0], registro: '20260001', inicio: '2026-11-01 00:00:00' };
  const sinUno = cortes().filter((c) => c.registro !== '20266264');
  const filas = unir([...todas, viejo], sinUno);
  assert.equal(uno(filas, '20260001').retirado, 'no');
  assert.equal(uno(filas, '20266264').retirado, 'si');
  assert.equal(uno(unir(filas, cortes()), '20266264').retirado, 'no', 'si vuelve a aparecer, vuelve a contar');
  assert.throws(() => unir(todas, cortes().filter((c) => c.registro < '20266000' || c.registro === '20266267')), /respuesta parece incompleta/);
});

test('cortes de luz: una fecha mal escrita no alarga los 30 días y una respuesta recortada no los encoge', () => {
  const salidos = Array.from({ length: 5 }, (_, i) => ({ ...cortes()[0], registro: String(20260001 + i), inicio: '2026-11-20 00:00:00' }));
  const todas = unir([], [...cortes(), ...salidos]);
  const r = real();
  for (const f of r.d) if (f.Reg_cod === '20265989') Object.assign(f, { Fec_ini: '18/12/2025 12:59:53' });
  assert.ok(unir(todas, cortes(r)).every((f) => f.retirado === 'no'));
  // Solo los últimos 7 días: faltan los cuatro cortes del 18 y el 20 de diciembre, de los diez que se conocían.
  assert.throws(() => unir(todas, cortes().filter((c) => c.inicio >= '2026-12-21')), /Faltan 4 de 10 cortes/);
});

test('cortes de luz: una hora de fin que llega después actualiza el corte sin duplicarlo', () => {
  const previas = unir([], cortes());
  const r = real();
  for (const f of r.d) if (f.Reg_cod === '20266264') f.Fec_fin = '27/12/2026 23:41:45';
  const filas = unir(previas, cortes(r));
  assert.equal(filas.length, previas.length);
  assert.equal(uno(filas, '20266264').horas, '3');
  const s = luz.resumir(filas, previas, AHORA);
  assert.deepEqual([s.nuevos, s.actualizados], [0, 1]);
});

test('cortes de luz: el resumen cuenta las últimas 24 horas', () => {
  // Del extracto, desde el 27 a las 08:29 solo empezaron 20266264 (20:41, lluvias, sin fin) y 20266258 (16:07, lluvias).
  const filas = unir([], cortes());
  assert.deepEqual(luz.resumir(filas, [], AHORA).ultimas_24_horas, { cortes: 2, por_fenomenos_naturales: 2, sin_hora_de_fin: ['20266264'] });
  const futuro = filas.map((f) => (f.registro === '20266264' ? { ...f, inicio: '2027-12-27 20:41:00' } : f));
  assert.deepEqual(luz.resumir(futuro, [], AHORA).ultimas_24_horas, { cortes: 1, por_fenomenos_naturales: 1, sin_hora_de_fin: [] }, 'un inicio en el futuro no cuenta');
  assert.equal(luz.resumir(filas, [], Date.parse(`${uno(filas, '20266264').inicio.replace(' ', 'T')}-05:00`)).ultimas_24_horas.sin_hora_de_fin.includes('20266264'), true, 'al empezar ya cuenta');
  const limite = Date.parse('2026-12-28T16:07:00-05:00');
  assert.equal(luz.resumir(filas, [], limite).ultimas_24_horas.cortes, 2, 'a las 24 horas exactas todavía cuenta');
  assert.equal(luz.resumir(filas, [], limite + 1000).ultimas_24_horas.cortes, 1);
});

test('cortes de luz: el resumen no cuenta los repetidos ni los retirados', () => {
  const doble = { ...uno(cortes(), '20266264'), registro: '20266300' };
  const filas = unir([], [...cortes(), doble]);
  assert.equal(filas.length, cortes().length + 1);
  assert.equal(luz.resumir(filas, [], AHORA).ultimas_24_horas.cortes, 2);
  const retirado = unir(filas, [...cortes(), doble].filter((c) => c.registro !== '20266258'));
  assert.equal(luz.resumir(retirado, [], AHORA).ultimas_24_horas.cortes, 1);
});

test('cortes de luz: solo se crea la rama si no existe; otra falla de GitHub detiene la corrida', () => {
  const rama = { statusCode: 200, body: { commit: { sha: 'c1', commit: { tree: { sha: 'a1' } } } } };
  assert.equal(luz.leerPublicado({ statusCode: 404 }, { statusCode: 404 }).nueva, true);
  assert.deepEqual(luz.leerPublicado(rama, { statusCode: 200, data: 'x' }), { nueva: false, anterior: 'x', parents: ['c1'], base: { base_tree: 'a1' } });
  assert.throws(() => luz.leerPublicado({ statusCode: 503 }, { statusCode: 200, data: 'x' }), /503/);
  assert.throws(() => luz.leerPublicado(rama, { statusCode: 404 }), /404/, 'sin el CSV no se empieza de cero');
  assert.throws(() => luz.leerPublicado(rama, { statusCode: 200, data: '' }), /vacío/);
});

test('cortes de luz: una respuesta vacía, vieja o con otro formato detiene la corrida', () => {
  assert.throws(() => cortes({ d: [] }), /no devolvió cortes/);
  assert.throws(() => cortes({ Message: 'error' }), /no devolvió cortes/);
  assert.throws(() => cortes('<html>'), /no devolvió cortes/);
  const cambia = (campos) => cortes({ d: [{ ...real().d[0], ...campos }] });
  assert.throws(() => cambia({ Fec_ini: '12/27/2026 10:00:00' }), /formato de Fec_ini/);
  assert.throws(() => cambia({ Fec_ini: '31/11/2026 10:00:00' }), /formato de Fec_ini/);
  assert.throws(() => cambia({ Sis_ubigeo: '2001' }), /Ubigeo inesperado/);
  assert.throws(() => cambia({ Sis_ubigeo: '990101' }), /Ubigeo inesperado/);
  assert.throws(() => cambia({ Sis_ubigeo: '990000' }), /Ubigeo inesperado/);
  assert.throws(() => cambia({ Sis_ubigeo: '209901' }), /Ubigeo inesperado/);
  assert.throws(() => cambia({ Afec_usuarios: '18,105' }), /Usuarios inesperados/);
  assert.equal(cambia({ Afec_usuarios: ' ' })[0].usuarios, '');
  assert.throws(() => cambia({ Mot_causa: 'SISMO' }), /valor nuevo en Mot_causa: «SISMO»/);
  assert.equal(cambia({ Mot_causa: 'FENÓMENOS NATURALES' })[0].causa, 'Fenómenos naturales', 'con tilde es la misma causa');
  const { Mot_causa: _quitada, ...sinCausa } = real().d[0];
  assert.throws(() => cortes({ d: [sinCausa] }), /falta Mot_causa/);
  // Lo último registrado es del 28 a las 05:52:40; tres días después, justo, todavía vale.
  const tres = Date.parse('2026-12-31T05:52:40-05:00');
  assert.ok(luz.leerCortes(real(), GEO, tres).length);
  assert.throws(() => luz.leerCortes(real(), GEO, tres + 1000), /no registra cortes desde 2026-12-28 05:52:40/);
});

test('cortes de luz: el detalle sale sin correos, celulares ni DNI, y conserva los códigos de equipos', () => {
  assert.equal(luz.sinContacto('Llamar al 987 654 321 o +51987654321, a@b.pe, DNI: 12345678'), 'Llamar al [teléfono] o [teléfono], [correo] [documento]');
  for (const t of ['DNI12345678', 'D.N.I. 12345678', 'DNI Nro. 12345678', 'DNI N° 12345678', '987.654.321', '+51.987.654.321']) assert.doesNotMatch(luz.sinContacto(t), /\d/, t);
  for (const t of ['estructura EMT 2117721', 'recloser I404199', 'línea L-6168 de 60 kV', 'NMT011250', 'medidor 12987654321']) assert.equal(luz.sinContacto(t), t);
  const [c] = cortes({ d: [{ ...real().d[0], Mot_detalle: '=HYPERLINK("x")' }] });
  assert.equal(c.detalle, 'HYPERLINK("x")');
});

test('cortes de luz: los nombres de lugar son los del ubigeo del repositorio', () => {
  const u = JSON.parse(leer('../../python/enso/data/ubigeo.json'));
  assert.deepEqual(GEO, Object.fromEntries([...u.departments, ...u.provinces].map((x) => [x.ubigeo, x.name])));
});

test('cortes de luz: el flujo se importa apagado, sin claves, y escribe solo en su rama de datos', () => {
  assert.equal(flujo.active, false);
  const t = JSON.stringify(flujo);
  assert.doesNotMatch(t, /gh[pousr]_\w{10}|github_pat_|AIza|"accessToken"|[\w.]+@[\w-]+\.(com|pe)/);
  const cfg = Object.fromEntries(nodo('Configuración').parameters.assignments.assignments.map((a) => [a.name, a.value]));
  assert.deepEqual([cfg.repo, cfg.rama, cfg.archivo], ['PillB/observatorio-enso-peru', 'data-cortes-luz', 'cortes_luz.csv']);
  assert.equal(nodo('Seis veces al día').parameters.rule.interval[0].expression, '10 7,10,13,16,19,22 * * *');
  assert.equal(flujo.settings.timezone, 'America/Lima');
});

test('cortes de luz: cada nodo Code compila con sus bibliotecas, tal como lo recibe n8n', () => {
  const nodos = flujo.nodes.filter((n) => n.type.endsWith('.code'));
  assert.equal(nodos.length, 4);
  for (const n of nodos) assert.doesNotThrow(() => new Function('$', '$input', n.parameters.jsCode), n.name);
});
