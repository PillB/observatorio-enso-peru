// Mi zona (public/assets/js/zona.js): las funciones puras de la página. Se corre con `node --test`
// (la lanza tests/test_zona.py).
import assert from 'node:assert/strict';
import { it } from 'node:test';

import { currentAlerts, heat, lastIcen, placeLabels, placeName, seasonality, touches } from '../../../public/assets/js/zona.js';

const names = {
  departamento: { 15: 'Lima', 20: 'Piura' },
  provincia: { 1501: 'Lima', 2001: 'Piura' },
  distrito: { 150110: 'Comas', 200101: 'Piura' },
};

it('da una etiqueta única a cada lugar, aunque dos se llamen igual', () => {
  const labels = placeLabels(names);
  assert.equal(labels.get('Comas · Lima, Lima'), '150110');
  assert.equal(labels.get('Lima · departamento'), '15');
  assert.equal(labels.size, 6);
  assert.equal(new Set(labels.values()).size, 6);
});

it('nombra un código con sus niveles', () => {
  assert.equal(placeName(names, '150110'), 'Comas, Lima, Lima');
  assert.equal(placeName(names, '1501'), 'Lima, Lima');
  assert.equal(placeName(names, '20'), 'Piura');
});

it('un aviso toca el lugar si lo contiene o está dentro de él', () => {
  const a = (code) => ({ geo: { places: [{ code }] } });
  assert.ok(touches(a('15'), '150110'));
  assert.ok(touches(a('1501'), '150110'));
  assert.ok(touches(a('150110'), '15'));
  assert.ok(!touches(a('20'), '150110'));
  assert.ok(!touches({}, '15'));
});

it('cuenta peligros por mes e ignora los registros sin mes', () => {
  const rows = seasonality([{ t: 'Huayco/Alud', m: 2 }, { t: 'Huayco/Alud', m: 2 }, { t: 'Sequias', m: 7 }, { t: 'Sequias', m: 0 }]);
  assert.deepEqual(rows.map((r) => [r.t, r.n]), [['Huayco/Alud', 2], ['Sequias', 1]]);
  assert.equal(rows[0].m[1], 2);
});

it('colorea de 0 a 4 respecto del máximo de la fila', () => {
  assert.equal(heat(0, 5), 0);
  assert.equal(heat(1, 5), 1);
  assert.equal(heat(5, 5), 4);
  assert.equal(heat(3, 0), 0);
});

it('separa los avisos vigentes y los próximos con las reglas del mapa y deja fuera los vencidos y cancelados', () => {
  const now = Date.parse('2026-11-02T12:00:00Z');
  const fc = (from, until, extra = {}) => ({ kind: 'pronostico', date: from, valid: { from, until }, ...extra });
  const items = [
    fc('2026-11-02T00:00:00Z', '2026-11-03T00:00:00Z'), // vigente
    fc('2026-11-04T00:00:00Z', '2026-11-05T00:00:00Z'), // próximo
    fc('2026-10-30T00:00:00Z', '2026-11-01T11:00:00Z'), // vencido
    fc('2026-11-02T00:00:00Z', '2026-11-03T00:00:00Z', { aviso: { cancelled: true } }), // cancelado
    { kind: 'deteccion', date: '2026-10-30T00:00:00Z', currentHours: 24 }, // detección vieja
    { kind: 'deteccion', date: '2026-11-02T06:00:00Z', currentHours: 24 }, // detección de hoy
  ];
  const r = currentAlerts(items, now);
  assert.equal(r.now.length, 2);
  assert.equal(r.soon.length, 1);
});

// --- Elegir por pasos, ubicación y riesgo esperado ---
import { NEAR_MAX_KM, childrenOf, districtScenario, expectedRisk, joinEs, monthEs, nearestDistricts, scenarioPeriod, scenarioSummary } from '../../../public/assets/js/zona.js';

it('lista los lugares del nivel siguiente, por nombre', () => {
  const n = { departamento: { 15: 'Lima', '02': 'Áncash', 20: 'Piura' }, provincia: { 1501: 'Lima', 1502: 'Barranca', 2001: 'Piura' }, distrito: { 150110: 'Comas', 150101: 'Lima', 200101: 'Piura' } };
  assert.deepEqual(childrenOf(n).map((x) => x[1]), ['Áncash', 'Lima', 'Piura']);
  assert.deepEqual(childrenOf(n, '15'), [['1502', 'Barranca'], ['1501', 'Lima']]);
  assert.deepEqual(childrenOf(n, '1501').map((x) => x[0]), ['150110', '150101']);
  assert.deepEqual(childrenOf(n, '150110'), []);
});

const peru = { lonLat: { lon0: -81.45, lat1: 0.05, k: 40, cos: 0.986286 }, points: {} };
const put = (code, lat, lon) => { peru.points[code] = [(lon - peru.lonLat.lon0) * peru.lonLat.cos * 40, (peru.lonLat.lat1 - lat) * 40]; };
put('150110', -11.93, -77.05); put('200101', -5.19, -80.63); put('1501', -12.0, -77.0); put('999999', -5.2, -80.6);

it('ofrece los distritos más cercanos a una posición, en orden, y solo distritos del catálogo', () => {
  const r = nearestDistricts(peru, names, -5.2, -80.6);
  assert.deepEqual(r.map((x) => x.code), ['200101', '150110']);
  assert.ok(r[0].km < 5 && r[1].km > 700);
  assert.equal(nearestDistricts(peru, names, -5.2, -80.6, 1).length, 1);
});

it('no ofrece nada si la posición está fuera del Perú o no es válida', () => {
  assert.deepEqual(nearestDistricts(peru, names, 40.4, -3.7), []); // Madrid
  assert.deepEqual(nearestDistricts(peru, names, 0, 0), []);
  assert.deepEqual(nearestDistricts(peru, names, NaN, -77), []);
  assert.deepEqual(nearestDistricts(peru, names, undefined, undefined), []);
  assert.deepEqual(nearestDistricts(peru, names, -200, -77), []);
  assert.deepEqual(nearestDistricts({}, names, -12, -77), []);
  assert.deepEqual(nearestDistricts({ ...peru, points: {} }, names, -12, -77), []);
  assert.ok(NEAR_MAX_KM >= 100);
});

const K = {
  levels: ['Muy Alto', 'Alto', 'Medio', 'Bajo'],
  blocks: [
    [-5.19, -80.63, '200101', 'Piura', 0, 100, 30], [-5.19, -80.63, '200101', 'Piura', 1, 50, 10], [-5.19, -80.63, '200101', 'La Legua', 1, 70, 20],
    [-5.19, -80.63, '200101', 'Piura', 3, 10, 2], [-5.2, -80.6, '200104', 'Castilla', 3, 5, 1], [-5.2, -80.6, '200104', 'Castilla', 9, 999, 999],
  ],
};

it('cuenta las manzanas del CENEPRED del lugar por nivel, sin inventar un nivel propio', () => {
  const r = expectedRisk(K, '200101');
  assert.equal(r.n, 4);
  assert.deepEqual(r.by.map((x) => [x.n, x.pob, x.viv]), [[1, 100, 30], [2, 120, 30], [0, 0, 0], [1, 10, 2]]);
  assert.equal(r.worst, 0);
  assert.deepEqual(r.high, { n: 3, pob: 220, viv: 60 });
  assert.deepEqual(r.places, [['Piura', 150], ['La Legua', 70]]);
  const dep = expectedRisk(K, '20');
  assert.equal(dep.n, 5); // la manzana con un nivel desconocido no cuenta
  assert.equal(dep.distritos, 2);
});

it('el nivel más alto es el peor que aparece, y un lugar sin manzanas no tiene riesgo esperado', () => {
  const r = expectedRisk(K, '200104');
  assert.equal(r.worst, 3);
  assert.equal(r.high.n, 0);
  assert.deepEqual(r.places, []);
  assert.equal(expectedRisk(K, '150110'), null);
  assert.equal(expectedRisk(K, ''), null);
  assert.equal(expectedRisk(null, '20'), null);
  assert.equal(expectedRisk({ levels: [], blocks: [] }, '20'), null);
});

it('une nombres en español', () => {
  assert.equal(joinEs(['Lambayeque', 'Piura', 'Tumbes']), 'Lambayeque, Piura y Tumbes');
  assert.equal(joinEs(['Piura']), 'Piura');
  assert.equal(joinEs([]), '');
});

const S = {
  levels: ['Muy Alto', 'Alto', 'Medio', 'Bajo'],
  hazards: { mm: 'Movimientos en masa (huaycos y deslizamientos)', inu: 'Inundaciones' },
  scenario: { id: '103', from: '2027-01', until: '2027-03', prepared: '2026-10' },
  districts: {
    200101: [[3, 0, 0, 0, 1, 0.1], [0, 151601, 51085, 12, 359, 79.9]],
    200104: [[1, 10, 4, 0, 0, 0], [1, 20, 8, 1, 2, 3.5]],
    200105: [[2, 0, 0, 0, 0, 0], [3, 0, 0, 0, 0, 0]],
    150110: [[0, 5, 1, 0, 0, 0], null],
    150199: [null, null],
  },
};

it('un distrito muestra los dos peligros y nombra el más alto, sin combinarlos', () => {
  const d = districtScenario(S, '200101');
  assert.deepEqual(d.hazards.map((h) => [h.key, h.level]), [['mm', 3], ['inu', 0]]);
  assert.equal(d.worst, 0);
  assert.deepEqual(d.worstHazards, ['inu']);
  assert.equal(d.hazards[1].personas, 151601);
  assert.equal(d.hazards[1].viasKm, 79.9);
  assert.deepEqual(districtScenario(S, '200104').worstHazards, ['mm', 'inu']); // empate: los dos
  const one = districtScenario(S, '150110'); // solo está en una de las dos tablas
  assert.deepEqual(one.hazards.map((h) => h.key), ['mm']);
  assert.equal(districtScenario(S, '150199'), null);
  assert.equal(districtScenario(S, '999999'), null);
  assert.equal(districtScenario(null, '200101'), null);
});

it('un departamento cuenta distritos por nivel y peligro, y los que están altos por al menos uno', () => {
  const a = scenarioSummary(S, '20');
  assert.equal(a.n, 3);
  assert.deepEqual(a.by.map((x) => x.n), [[0, 1], [1, 1], [1, 0], [1, 1]]);
  assert.deepEqual(a.high, [1, 2]);
  assert.equal(a.highAny, 2);
  assert.deepEqual(a.hazards, Object.values(S.hazards));
  assert.equal(scenarioSummary(S, '15').highAny, 1);
  assert.equal(scenarioSummary(S, '01'), null);
  assert.equal(scenarioSummary(S, ''), null);
  assert.equal(scenarioSummary(null, '20'), null);
});

it('escribe el periodo y el mes del escenario', () => {
  assert.equal(scenarioPeriod(S.scenario), 'enero a marzo de 2027');
  assert.equal(scenarioPeriod({ from: '2026-11', until: '2027-01' }), 'noviembre de 2026 a enero de 2027');
  assert.equal(monthEs('2026-10'), 'octubre de 2026');
  assert.equal(monthEs(''), '');
  assert.equal(scenarioPeriod(undefined), '');
  assert.equal(scenarioPeriod({ from: '2027-13', until: 'x' }), '');
});

it('con el escenario publicado: todos los distritos del catálogo tienen sus dos niveles', async () => {
  const { readFile } = await import('node:fs/promises');
  const rd = async (rel) => JSON.parse(await readFile(new URL(`../../../public/assets/${rel}`, import.meta.url), 'utf8'));
  const real = await rd('capas/escenario-distritos.json');
  const catalog = Object.keys((await rd('historico/resumen.json')).nombres.distrito);
  assert.ok(catalog.length > 1800);
  for (const c of catalog) assert.equal(districtScenario(real, c)?.hazards.length, 2, c);
  const all = scenarioSummary(real, '');
  assert.equal(all, null);
  const total = [...new Set(Object.keys(real.districts).map((c) => c.slice(0, 2)))].map((d) => scenarioSummary(real, d));
  assert.equal(total.reduce((n, a) => n + a.n, 0), Object.keys(real.districts).length);
  assert.ok(scenarioPeriod(real.scenario) && monthEs(real.scenario.prepared));
});

it('con la capa publicada: cada manzana cae en un distrito del catálogo de tres departamentos', async () => {
  const { readFile } = await import('node:fs/promises');
  const real = JSON.parse(await readFile(new URL('../../../public/assets/capas/manzanas-riesgo.json', import.meta.url), 'utf8'));
  const all = ['14', '20', '24'].map((d) => expectedRisk(real, d));
  assert.equal(all.reduce((a, r) => a + r.n, 0), real.blocks.length);
  assert.deepEqual(real.levels, ['Muy Alto', 'Alto', 'Medio', 'Bajo']);
  assert.equal(expectedRisk(real, '15'), null);
});

it('las preguntas frecuentes dicen que no es una alerta, de cuándo son los datos y qué pasa con la ubicación', async () => {
  const { FAQ } = await import('../../../public/assets/js/zona.js');
  assert.ok(FAQ.length >= 6);
  const text = FAQ.map(([q, a]) => `${q} ${a}`).join(' ');
  for (const must of ['no emite alertas', 'censo 2017', 'áreas de mayor susceptibilidad', 'no los combina', 'No se envía a ningún servidor', 'INDECI']) assert.ok(text.includes(must), must);
  for (const [q, a] of FAQ) { assert.ok(q.startsWith('¿') && q.endsWith('?'), q); assert.ok(a.length > 40); }
});

it('la fuente del escenario dice de cuándo es la copia y qué pasa si no se pudo renovar', async () => {
  const { scenarioFreshness } = await import('../../../public/assets/js/zona.js');
  const base = { scenario: { id: '102', from: '2026-11', until: '2027-01', prepared: '2026-10' } };
  const daily = scenarioFreshness({ ...base, retrievedAt: '2026-11-10T04:40:00+00:00', listed: { next: { from: '2027-01', until: '2027-03' } } }, '2026-11');
  assert.match(daily, /consulta el SIGRID cada día; esta tabla se bajó el/);
  assert.match(daily, /ya publicó el siguiente, para enero a marzo de 2027/);
  const kept = scenarioFreshness({ ...base, retrievedAt: '2026-11-01T04:40:00+00:00', carried: true, problem: 'la lista de escenarios del SIGRID no respondió' }, '2026-11');
  assert.match(kept, /No se pudo consultar el SIGRID en la última actualización \(la lista de escenarios del SIGRID no respondió\): es el último leído/);
  assert.match(scenarioFreshness({ ...base, bundled: true }, '2026-11'), /copia incluida en el sitio/);
  assert.match(scenarioFreshness({ ...base, seed: true, retrievedAt: null }, '2026-11'), /copia incluida en el sitio/);
  assert.match(scenarioFreshness({ ...base, retrievedAt: '2026-11-10' }, '2027-02'), /Su vigencia terminó en enero de 2027/);
});

it('E22: Mi zona toma el ICEN de la publicación del día, el mismo de Resumen; el del catálogo solo si falta', () => {
  // La corrida de CI lo mostró: publicación con el ICEN de agosto (+3,98) y catálogo histórico con el de setiembre
  // (+4,50). Mi zona decía +4,50 y Resumen +3,98.
  assert.deepEqual(lastIcen({ period: '2026-08', value: 3.98, stale: false }, ['2026-09', 4.5]), ['2026-08', 3.98]);
  assert.deepEqual(lastIcen({ period: '2026-08', value: 3.98, stale: true }, ['2026-09', 4.5]), ['2026-09', 4.5]);
  assert.deepEqual(lastIcen(null, ['2026-09', 4.5]), ['2026-09', 4.5]);
  assert.deepEqual(lastIcen({ period: '2026-08', value: null }, null), []);
});

it('un aviso por zonas toca solo los distritos de sus zonas vigentes y da el nivel de cada lugar', async () => {
  const { levelHere, worstAlerts } = await import('../../../public/assets/js/zona.js');
  const NOW = Date.parse('2026-12-18T20:00:00Z');
  // Aviso nivel 4 de la costa norte: rojo en Piura (200101), amarillo en Huancayo (120101); el texto nombra Lima.
  const a = { severity: { rank: 3, label: 'Nivel 4' }, geo: { places: [{ code: '15' }] },
    detail: { zones: [{ until: '2026-12-19T04:59:59Z', levels: { 3: ['200101'], 1: ['120101'] } }] } };
  assert.ok(touches(a, '200101', NOW) && touches(a, '12', NOW) && touches(a, '1201', NOW));
  assert.ok(!touches(a, '15', NOW), 'las zonas mandan sobre los lugares del texto');
  assert.ok(!touches(a, '1202', NOW));
  assert.deepEqual([levelHere(a, '12', NOW).rank, levelHere(a, '12', NOW).label], [1, 'Amarillo aquí']);
  assert.equal(levelHere(a, '20', NOW).rank, 3);
  // Pasado el día de las zonas, vuelve a los lugares del texto y al nivel del aviso.
  const later = Date.parse('2026-12-19T12:00:00Z');
  assert.ok(touches(a, '15', later) && !touches(a, '12', later));
  assert.equal(levelHere(a, '15', later).label, 'Nivel 4');
  // El peor aviso en Junín es el naranja propio, no el nivel 4 que solo es amarillo allí.
  const b = { severity: { rank: 2, label: 'Naranja' }, geo: { places: [{ code: '12' }] } };
  const peor = (now, code) => worstAlerts({ now, soon: [] }, code, NOW);
  assert.deepEqual(peor([a, b], '12'), { hoy: b, luego: null });
  assert.deepEqual(peor([a, b], '20'), { hoy: a, luego: null });
  assert.deepEqual(peor([{ ...b, severity: null }], '12'), { hoy: null, luego: null });
});

it('Mi zona dice el nivel de hoy y, si sube en los próximos días, «luego …»', async () => {
  const { levelHere } = await import('../../../public/assets/js/zona.js');
  const NOW = Date.parse('2026-12-18T20:00:00Z');
  const a = { severity: { rank: 3, label: 'Nivel 4' }, detail: { zones: [
    { from: '2026-12-18T05:00:00Z', until: '2026-12-19T04:59:59Z', levels: { 2: ['140101'] } },
    { from: '2026-12-19T05:00:00Z', until: '2026-12-20T04:59:59Z', levels: { 3: ['140101'], 1: ['200101'] } }] } };
  assert.deepEqual([levelHere(a, '14', NOW).rank, levelHere(a, '14', NOW).label], [2, 'Naranja aquí, luego Rojo']);
  assert.deepEqual([levelHere(a, '20', NOW).rank, levelHere(a, '20', NOW).label], [1, 'Amarillo próximo aquí']);
  assert.equal(levelHere(a, '14', Date.parse('2026-12-19T05:00:00Z')).label, 'Rojo aquí');
  assert.ok(touches(a, '20', NOW), 'un lugar que solo tiene zonas mañana sigue tocado: el aviso ya está vigente');
});

// La lista de avisos de un lugar. Los avisos son sintéticos: sin zonas, tocan Piura con el nivel que se indica.
const { alertList } = await import('../../../public/assets/js/zona.js');
const NIVEL = ['Verde', 'Amarillo', 'Naranja', 'Rojo'];
const avisoDe = (n, rank) => ({ title: `Aviso ${n}`, institution: 'SENAMHI', url: 'https://www.senamhi.gob.pe/', date: '2026-12-18T12:00:00Z',
  ...(typeof rank === 'string' ? { levelStatus: { code: rank, label: rank } } : { severity: { rank, label: NIVEL[rank] } }), geo: { places: [{ code: '20' }] } });
const DIA18 = Date.parse('2026-12-18T20:00:00Z');
const titulos = (h) => [...String(h).matchAll(/>(Aviso \d+)</g)].map((m) => Number(m[1].slice(6)));

it('la línea de un aviso dice hasta cuándo o desde cuándo rige, y no solo el día en que se emitió', () => {
  const con = (from, until, extra = {}) => String(alertList([{ ...avisoDe(1, 3), kind: 'pronostico', valid: { from, until }, ...extra }], '20', DIA18));
  // El día se dice como se habla (28-12-2026): «vie 25 dic» no le decía a nadie si era hoy.
  assert.match(con('2026-12-17T05:00:00Z', '2026-12-21T04:59:00Z'), /<span class="zn-fin">hasta el domingo 20, 23:59<[^]*Emitido el 18 de diciembre de 2026\./);
  assert.match(con('2026-12-17T05:00:00Z', '2026-12-19T04:59:00Z'), /<span class="zn-fin">hasta hoy viernes 18, 23:59</);
  assert.match(con('2026-12-20T05:00:00Z', '2026-12-21T04:59:00Z'), /<span class="zn-fin">desde el domingo 20, 00:00 hasta el domingo 20, 23:59<[^]*Emitido el 18/);
  // Sin vigencia lo dice: una fecha sola se leía como «ya pasó».
  assert.match(String(alertList([avisoDe(1, 3)], '20', DIA18)), /<span class="zn-fin">publicado hoy viernes 18, 07:00; no dice hasta cuándo</);
  // El de un río no trae vigencia, sino por qué sigue en curso: lo dice esa frase, y no «no dice hasta cuándo». Lo que viene de fuera sale como texto.
  const rio = String(alertList([{ ...avisoDe(1, 3), note: 'El INDECI le dio vigencia hasta el 19-12 a las 06:00 h. <b>' }], '20', DIA18));
  assert.match(rio, /<span class="zn-fin">publicado hoy viernes 18, 07:00<[^]*<span class="zn-nota">El INDECI le dio vigencia hasta el 19-12 a las 06:00 h\. &lt;b&gt;</);
});

it('la tarjeta de la portada no dice un nivel menor que Mi zona: cuenta el que sube mañana y el que no se pudo leer', async () => {
  const { placeSummary } = await import('../../../public/assets/js/zona.js');
  const sube = { ...avisoDe(2, 3), detail: { zones: [
    { from: '2026-12-18T05:00:00Z', until: '2026-12-19T04:59:59Z', levels: { 1: ['200101'] } },
    { from: '2026-12-19T05:00:00Z', until: '2026-12-20T04:59:59Z', levels: { 3: ['200101'] } }] } };
  const de = (items) => { const s = placeSummary(items, '20', DIA18); return [s.hoy?.title, s.luego?.title, s.unread]; };
  // El de hoy y el que viene van los dos: ni el naranja de hoy ni el rojo de mañana quedan escondidos.
  for (const items of [[avisoDe(1, 2), sube], [sube, avisoDe(1, 2)]]) assert.deepEqual(de(items), ['Aviso 1', 'Aviso 2', 0]);
  assert.deepEqual(de([sube]), ['Aviso 2', 'Aviso 2', 0]);
  assert.deepEqual(de([avisoDe(1, 2), avisoDe(4, 2)]), ['Aviso 1', undefined, 0]); // empate: el primero de la fuente
  assert.deepEqual(de([sube, avisoDe(1, 3)]), ['Aviso 1', undefined, 0]);
  assert.deepEqual(de([avisoDe(1, 1), avisoDe(3, 'no-leido')]), ['Aviso 1', undefined, 1]);
  assert.deepEqual(de([avisoDe(3, 'sin-escala')]), [undefined, undefined, 0]);
  const manana = { ...sube, detail: { zones: sube.detail.zones.slice(1) } };
  const proximo = { ...avisoDe(5, 2), kind: 'pronostico', valid: { from: '2026-12-19T05:00:00Z', until: '2026-12-20T04:59:00Z' } };
  assert.deepEqual(de([manana]), [undefined, 'Aviso 2', 0]);
  assert.deepEqual(de([avisoDe(1, 1), proximo]), ['Aviso 1', 'Aviso 5', 0]);
});

/** Una publicación recién leída y con su fuente respondiendo: sin esto, la página dice que no sabe (``faltaPorLectura``). */
const LEIDO = { generatedAt: '2026-12-18T19:00:00Z' }, RESPONDEN = [{ id: 's', name: 'SENAMHI', ok: true }];

it('la tarjeta «Su lugar» escribe el nivel de hoy y, aparte, el que viene', async () => {
  const { placeCard, rememberPlace, forgetPlace } = await import('../../../public/assets/js/zona.js');
  const guardado = new Map();
  globalThis.localStorage = { getItem: (k) => guardado.get(k) ?? null, setItem: (k, v) => guardado.set(k, v), removeItem: (k) => guardado.delete(k) };
  rememberPlace('20', 'Piura');
  const linea = (items, extra = {}) => String(placeCard({ ...LEIDO, groups: [{ id: 'alertas', items, sources: RESPONDEN }], ...extra }, DIA18)).replace(/<[^>]+>/g, '').replace(/\s+/g, ' ');
  const sube = { ...avisoDe(2, 3), detail: { zones: [
    { from: '2026-12-18T05:00:00Z', until: '2026-12-19T04:59:59Z', levels: { 1: ['200101'] } },
    { from: '2026-12-19T05:00:00Z', until: '2026-12-20T04:59:59Z', levels: { 3: ['200101'] } }] } };
  try {
    assert.match(linea([avisoDe(1, 2), sube]), /Nivel más alto hoy: Naranja \(SENAMHI\)\. En los próximos días: Rojo \(SENAMHI\), desde mañana sábado 19, 00:00\./);
    assert.match(linea([sube]), /Nivel más alto hoy: Amarillo aquí \(SENAMHI\), hasta hoy viernes 18, 23:59\. En los próximos días: Rojo \(SENAMHI\), desde mañana sábado 19, 00:00\./);
    assert.match(linea([{ ...sube, detail: { zones: sube.detail.zones.slice(1) } }]), /Nivel más alto en los próximos días: Rojo \(SENAMHI\), desde mañana sábado 19, 00:00\./);
    assert.match(linea([avisoDe(1, 3)]), /Nivel más alto hoy: Rojo \(SENAMHI\)\. *Incluye/);
    // «Ninguna fuente oficial tiene un aviso» con la lista de ríos sin leer: el rojo que había sale a las 24 horas.
    const rios = { id: 'senamhi-hidrologicos', name: 'SENAMHI · avisos hidrológicos (IDESEP)', ok: false };
    assert.match(linea([], { groups: [{ id: 'alertas', items: [], sources: [rios, { id: 'indeci', name: 'INDECI', ok: true }] }] }), /Puede faltar alguno: 1 de 2 fuentes de avisos no respondió \(SENAMHI · avisos hidrológicos\)\./);
    assert.match(linea([], { generatedAt: new Date(DIA18 - 30 * 36e5).toISOString() }), /Puede faltar alguno: la última lectura es del/);
    assert.doesNotMatch(linea([]), /Puede faltar/);
  } finally { forgetPlace(); delete globalThis.localStorage; }
});

/** Un `localStorage` de mentira, con lo que se le cambie. */
const almacen = (cambios = {}) => {
  const m = new Map();
  return { getItem: (k) => m.get(k) ?? null, setItem: (k, v) => m.set(k, String(v)), removeItem: (k) => m.delete(k), ...cambios };
};
const lleno = () => { throw new Error('lleno'); };

it('el Resumen promete recordar su lugar solo en un navegador que deja guardar', async () => {
  const { placeCard } = await import('../../../public/assets/js/zona.js');
  const dice = () => String(placeCard(undefined)).replace(/<[^>]+>/g, '');
  try {
    globalThis.localStorage = almacen();
    assert.match(dice(), /El último lugar que abra allí aparecerá aquí\.$/);
    for (const roto of [{ setItem: lleno }, { setItem() {} }, { getItem: lleno, setItem: lleno, removeItem: lleno }]) {
      globalThis.localStorage = almacen(roto);
      assert.match(dice(), /Este navegador no deja guardarlo: tendrá que elegirlo en cada visita\.$/);
      assert.doesNotMatch(dice(), /aparecerá aquí/);
    }
  } finally { delete globalThis.localStorage; }
});

it('el lugar de ejemplo del tutorial no se guarda y se dice; el que elige la persona sí, aunque sea el mismo', async () => {
  const { openPlace, savedPlace } = await import('../../../public/assets/js/zona.js');
  const abre = (hash, code) => { globalThis.location = { hash }; return openPlace(names, code); };
  try {
    globalThis.localStorage = almacen();
    assert.equal(abre('#/zona?area=20', '20'), 'Piura · departamento.');
    assert.equal(abre('#/zona?area=150110&ejemplo=1', '150110'), 'Comas, Lima, Lima · distrito. Es el ejemplo del tutorial: no se guarda como su lugar.');
    assert.deepEqual(savedPlace(), { code: '20', name: 'Piura' });
    assert.equal(abre('#/zona?area=150110', '150110'), 'Comas, Lima, Lima · distrito.');
    assert.deepEqual(savedPlace(), { code: '150110', name: 'Comas, Lima, Lima' });
  } finally { delete globalThis.localStorage; delete globalThis.location; }
});

it('un lugar guardado a medias no queda con el nombre del anterior', async () => {
  const { rememberPlace, savedPlace } = await import('../../../public/assets/js/zona.js');
  try {
    globalThis.localStorage = almacen();
    rememberPlace('2005', 'Paita, Piura');
    const { setItem } = localStorage;
    // El espacio se acaba con el código ya escrito: el nombre nuevo, más largo, no entra.
    localStorage.setItem = (k, v) => (k.endsWith('-nombre') ? lleno() : setItem(k, v));
    rememberPlace('150132', 'San Juan de Lurigancho, Lima, Lima');
    assert.deepEqual(savedPlace(), { code: '150132', name: '' });
    // Ni el código entra: el nombre nuevo no se guarda junto al código viejo.
    localStorage.setItem = setItem;
    rememberPlace('20', 'Piura');
    localStorage.setItem = (k, v) => (k.endsWith('-nombre') ? setItem(k, v) : lleno());
    rememberPlace('150110', 'Comas');
    assert.equal(savedPlace(), null);
    // El navegador deja de guardar: volver a abrir el lugar ya guardado no lo borra.
    localStorage.setItem = setItem;
    rememberPlace('2005', 'Paita, Piura');
    localStorage.setItem = lleno;
    rememberPlace('2005', 'Paita, Piura');
    assert.deepEqual(savedPlace(), { code: '2005', name: 'Paita, Piura' });
  } finally { delete globalThis.localStorage; }
});

it('Mi zona pone primero el aviso rojo aunque la fuente lo mande noveno', () => {
  const ocho = [1, 'no-aplica', 1, 2, 1, 2, 1, 0].map((r, i) => avisoDe(i + 1, r));
  const lista = alertList([...ocho, avisoDe(9, 3)], '20', DIA18);
  assert.deepEqual(titulos(lista), [9, 4, 6, 1, 3, 5, 7, 8]); // el 2 es una detección: queda para «1 más»
  assert.match(String(lista), /Y 1 más en/);
});

it('Mi zona nunca deja un rojo en «y tantos más», tampoco el que llega a rojo mañana', () => {
  const diez = Array.from({ length: 10 }, (_, i) => avisoDe(i + 2, 3));
  assert.deepEqual(titulos(alertList([avisoDe(1, 1), ...diez], '20', DIA18)), [2, 3, 4, 5, 6, 7, 8, 9, 10, 11]);
  // Hoy amarillo en Piura y mañana rojo: va antes que ocho naranjas.
  const sube = { ...avisoDe(99, 3), detail: { zones: [
    { from: '2026-12-18T05:00:00Z', until: '2026-12-19T04:59:59Z', levels: { 1: ['200101'] } },
    { from: '2026-12-19T05:00:00Z', until: '2026-12-20T04:59:59Z', levels: { 3: ['200101'] } }] } };
  const lista = alertList([...Array.from({ length: 8 }, (_, i) => avisoDe(i + 1, 2)), sube], '20', DIA18);
  assert.equal(titulos(lista)[0], 99);
  assert.match(String(lista), /Amarillo aquí, luego Rojo/);
  // Entre dos que alcanzan rojo, primero el de hoy, aunque la fuente mande antes el de mañana.
  assert.deepEqual(titulos(alertList([sube, avisoDe(1, 3)], '20', DIA18)), [1, 99]);
  const manana = { ...sube, detail: { zones: sube.detail.zones.slice(1) } }; // «Rojo próximo aquí»: hoy nada
  assert.deepEqual(titulos(alertList([manana, sube, avisoDe(1, 3)], '20', DIA18)), [1, 99, 99]);
  assert.match(String(alertList([manana, sube], '20', DIA18)), /luego Rojo[^]*Rojo próximo aquí/);
});

it('un aviso cuyo nivel no se conoce puede ser rojo: va tras los rojos y nunca se corta', () => {
  // Las razones de severity.STATUS; una razón que esta página no conoce se trata igual.
  for (const razon of ['no-leido', 'pendiente', 'multinivel', 'en-evaluacion', 'sin-regla', 'una-razon-nueva']) {
    const lista = alertList([...Array.from({ length: 9 }, (_, i) => avisoDe(i + 1, 2)), avisoDe(10, razon), avisoDe(11, 3)], '20', DIA18);
    assert.deepEqual(titulos(lista), [11, 10, 1, 2, 3, 4, 5, 6], razon);
  }
  const muchos = [avisoDe(1, 1), ...Array.from({ length: 9 }, (_, i) => avisoDe(i + 2, 'no-leido'))];
  assert.deepEqual(titulos(alertList(muchos, '20', DIA18)), [2, 3, 4, 5, 6, 7, 8, 9, 10]);
});

it('un aviso de un tipo sin niveles va al final pero siempre se ve; una detección sí se puede cortar', () => {
  // Como un oleaje especial de la DHN: el sitio no le asigna un nivel, y no por eso es menos que un verde.
  const nueve = Array.from({ length: 9 }, (_, i) => avisoDe(i + 2, 1));
  const lista = alertList([avisoDe(1, 'sin-escala'), ...nueve], '20', DIA18);
  assert.deepEqual(titulos(lista), [2, 3, 4, 5, 6, 7, 8, 9, 1]);
  assert.match(String(lista), /Y 1 más en/);
  // Tres de esos no sacan a los naranjas.
  const tres = [11, 12, 13].map((n) => avisoDe(n, 'sin-escala')), naranjas = [1, 2, 3].map((n) => avisoDe(n, 2)), rojos = [4, 5, 6, 7, 8].map((n) => avisoDe(n, 3));
  assert.deepEqual(titulos(alertList([...tres, ...naranjas, ...rojos], '20', DIA18)), [4, 5, 6, 7, 8, 1, 2, 3, 11, 12, 13]);
  for (const razon of ['no-aplica', 'no-calculado'])
    assert.deepEqual(titulos(alertList([avisoDe(1, razon), ...nueve], '20', DIA18)), [2, 3, 4, 5, 6, 7, 8, 9], razon);
});

// Escribir un nombre y pulsar Enter, sin tomarlo de la lista (lo que hace casi todo el mundo). Nombres del catálogo
// publicado (assets/historico/resumen.json), comprobados a mano: Piura es departamento (20), provincia (2001) y
// distrito (200101); Castilla es provincia de Arequipa (0404) y distrito de Piura (200104).
it('el buscador toma un nombre escrito a mano, sin tildes ni mayúsculas, y pregunta si hay dos lugares', async () => {
  const { matchPlace } = await import('../../../public/assets/js/zona.js');
  const { frase, listaOpciones } = await import('../../../public/assets/js/lib/lugares.js');
  const { readFile } = await import('node:fs/promises');
  const names = JSON.parse(await readFile(new URL('../../../public/assets/historico/resumen.json', import.meta.url), 'utf8')).nombres;
  const L = placeLabels(names);
  assert.deepEqual(matchPlace(L, 'Piura'), { code: '20' });
  assert.deepEqual(matchPlace(L, '  PIÚRA '), { code: '20' });
  assert.deepEqual(matchPlace(L, 'Piura · Piura, Piura'), { code: '200101' }); // la etiqueta exacta manda
  assert.deepEqual(matchPlace(L, 'ancash'), { code: '02' });
  assert.deepEqual(matchPlace(L, 'castilla').choices.map(([, c]) => c), ['0404', '200104']);
  // Los diez distritos «Santa Rosa» del INEI, de Amazonas a San Martín: con un tope de ocho, quien vive en el de Pallasca
  // (021510) no se encontraba entre las opciones.
  assert.deepEqual(matchPlace(L, 'santa rosa').choices.map(([, c]) => c).sort(),
    ['010610', '021510', '030710', '050507', '060812', '140114', '150139', '210504', '210808', '220304']);
  assert.ok(matchPlace(L, 'santa rosa').choices.every(([l]) => l.startsWith('Santa Rosa · ')));
  assert.deepEqual(matchPlace(L, 'catacaos'), { code: '200105' });
  assert.deepEqual(matchPlace(L, 'cataca'), { code: '200105' }); // un solo nombre empieza así
  assert.deepEqual(matchPlace(L, 'ca'), {}); // dos letras no bastan para adivinar
  assert.deepEqual(matchPlace(L, 'zzzz'), {});
  assert.match(String(listaOpciones(matchPlace(L, 'castilla').choices, (c) => `#/zona?area=${c}`)), /href="#\/zona\?area=200104"[^>]*>Castilla · Piura, Piura<\/a>/);
  assert.match(frase('zzzz', {}), /No encontramos «zzzz»/);
  assert.match(frase('  ', {}), /^Escriba el nombre/); // antes no decía nada, y Enter parecía no servir
  // Lo que no se ofrece se cuenta. «San Juan» se llaman 4 lugares; «San Juan de Lurigancho» y otros empiezan igual.
  const dice = (t) => frase(t, matchPlace(L, t));
  const llano = (t) => t.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const empiezan = (t) => [...L.keys()].filter((l) => llano(l).startsWith(t)).length;
  assert.equal(matchPlace(L, 'san juan').choices.length, 4);
  assert.match(dice('san juan'), new RegExp(`Hay ${empiezan('san juan') - 4} más que empiezan así: escriba más del nombre`));
  assert.match(dice('san '), new RegExp(`de ${empiezan('san')}: si no está el suyo`));
  assert.doesNotMatch(dice('castilla'), /más que/);
});

// Los avisos de calor N° 525, 526 y 527-2026 tal como los publicó el sitio el 20 de diciembre de 2026: cada uno llegó
// dos veces, por el Telegram del SENAMHI y por el COEN del INDECI («Aviso meteorológico N° 526 del SENAMHI»), y Mi zona
// los listaba dos veces. El número de aviso está en la base del nivel de cada publicación.
it('Mi zona muestra cada aviso del SENAMHI una vez, aunque el INDECI también lo difunda', async () => {
  const { mergeCopies, avisoKey } = await import('../../../public/assets/js/zona.js');
  const { readFile } = await import('node:fs/promises');
  const items = JSON.parse(await readFile(new URL('../fixtures/alertas-mapa/avisos-calor-senamhi-indeci-2026-12-20.json', import.meta.url), 'utf8'));
  assert.equal(items.length, 6);
  assert.deepEqual(items.map(avisoKey).sort(), ['2026-525', '2026-525', '2026-526', '2026-526', '2026-527', '2026-527']);
  const merged = mergeCopies(items);
  assert.equal(merged.length, 3);
  assert.ok(merged.every((a) => a.institution === 'SENAMHI' && a.alsoBy.join() === 'INDECI'));
  assert.ok(merged.every((a) => a.title.startsWith('Aviso del SENAMHI')));
  // Si el INDECI llega primero, igual queda la publicación del SENAMHI.
  const rev = mergeCopies([...items].reverse());
  assert.ok(rev.every((a) => a.institution === 'SENAMHI' && a.alsoBy.join() === 'INDECI'));
  // Sin número de aviso no se junta nada.
  const plain = items.map((a) => ({ ...a, severity: { ...a.severity, basis: 'tabla de avisos' } }));
  assert.equal(mergeCopies(plain).length, 6);
  const now = Date.parse('2026-12-21T01:50:00Z');
  assert.equal(currentAlerts(items, now).now.length, 3);
});

// Los avisos 533 y 534-2026 tal como los publicó el sitio el 25 de diciembre de 2026: con la tabla del SENAMHI, la base
// del nivel no lleva el año («nivel del aviso N° 533 en la tabla…») y el mapa volvía a contar cada aviso dos veces.
it('un aviso con su número de la tabla del SENAMHI se cuenta una vez, y el mensaje que solo lo cita no se junta', async () => {
  const { mergeCopies, avisoKey } = await import('../../../public/assets/js/zona.js');
  const { readFile } = await import('node:fs/promises');
  const items = JSON.parse(await readFile(new URL('../fixtures/alertas-mapa/avisos-senamhi-indeci-2026-12-25.json', import.meta.url), 'utf8'));
  assert.deepEqual(items.map(avisoKey).sort(), ['2026-533', '2026-533', '2026-534', '2026-534']);
  assert.deepEqual(mergeCopies(items).map((a) => [a.aviso.num, a.institution, a.alsoBy.join()]).sort(), [[533, 'SENAMHI', 'INDECI'], [534, 'SENAMHI', 'INDECI']]);
  const cites = { ...items[0], kind: 'en-curso' };
  assert.equal(avisoKey(cites), null);
  // Una copia cuyo nivel salió del mapa («aviso N° 533-2026») es el mismo aviso que la de la tabla.
  const byMap = { ...items.find((a) => a.aviso.num === 533), aviso: undefined, severity: { basis: 'nivel más alto de los 3 mapas del aviso N° 533-2026 en el GeoServer' } };
  assert.equal(mergeCopies([...items, byMap]).length, 2);
  // El mensaje del SENAMHI ya venció y la copia del INDECI trae la vigencia alargada: el aviso sigue vigente.
  const [tg, coen] = ['SENAMHI', 'INDECI'].map((x) => items.find((a) => a.aviso.num === 533 && a.institution === x));
  const old = { ...tg, valid: { from: '2026-12-22T05:00:00Z', until: '2026-12-25T04:59:00Z' } };
  for (const list of [[old, coen], [coen, old]]) {
    const { from, until } = mergeCopies(list)[0].valid;
    assert.deepEqual([from, until], [old.valid.from, coen.valid.until]);
    assert.equal(currentAlerts(list, Date.parse('2026-12-26T12:00:00Z')).now.length, 1);
  }
});

// La entrada de la lista del SENAMHI manda sobre un mensaje más nuevo del mismo aviso, venga primero o después: el mapa y Mi
// zona muestran su título, su peligro, su nivel y su comienzo.
it('los datos de un aviso son los de la lista del SENAMHI, y nombra a quienes lo repiten', async () => {
  const { mergeCopies } = await import('../../../public/assets/js/zona.js');
  const valid = { from: '2026-12-26T05:00:00Z', until: '2026-12-29T04:59:00Z' };
  const red = { source: 'news-senamhi-avisos', institution: 'SENAMHI', kind: 'pronostico', title: 'Aviso meteorológico N° 537 del SENAMHI', hazards: ['lluvias'],
    aviso: { num: 537, year: 2026 }, severity: { rank: 3, label: 'Rojo' }, valid, copies: [{ institution: 'SENAMHI' }, { institution: 'INDECI' }, { institution: 'INDECI' }] };
  const msg = { source: 'news-senamhi-telegram', institution: 'SENAMHI', kind: 'pronostico', title: 'Aviso del SENAMHI', hazards: ['viento'],
    severity: { rank: 1, label: 'Nivel 2', basis: 'nivel del mapa del aviso N° 537-2026' }, valid: { from: '2026-12-28T05:00:00Z', until: '2026-12-30T04:59:00Z' } };
  for (const list of [[msg, red], [red, msg], [msg, { ...msg, institution: 'INDECI' }, red]]) {
    const [a, ...more] = mergeCopies(list);
    assert.deepEqual([a.title, a.hazards, a.severity.rank, a.alsoBy, more], [red.title, ['lluvias'], 3, ['INDECI'], []]);
    assert.deepEqual(a.valid, valid); // un mensaje no mueve el fin de un aviso de la lista
  }
  const sinFechas = mergeCopies([{ ...red, valid: null }, msg])[0];
  assert.deepEqual(sinFechas.valid, msg.valid);
  assert.deepEqual(mergeCopies([red])[0].alsoBy, ['INDECI']);
  assert.equal(mergeCopies([msg, { ...msg, title: 'otro' }])[0].title, msg.title); // entre iguales, el primero: el más nuevo
  // Sin la lista, manda el nivel del mensaje del SENAMHI; si no trae ninguno, vale el que dice quien lo repite.
  const aviso = { num: 537, year: 2026 }, rojo = { ...msg, aviso, institution: 'INDECI', severity: { rank: 3 } };
  const nivel = (m) => [[m, rojo], [rojo, m]].map((l) => mergeCopies(l)[0].severity?.rank);
  assert.deepEqual([nivel({ ...msg, aviso }), nivel({ ...msg, aviso, severity: null })], [[1, 1], [3, 3]]);
});

// «Inundacion fluvial» y «Desborde de rio» son los códigos del catálogo (esquema del tablero del equipo, sin tildes):
// Mi zona los mostraba tal cual en la tabla de meses (informe UX del 21-12-2026).
it('Mi zona nombra los peligros con tildes', async () => {
  const { seasonTable, seasonality } = await import('../../../public/assets/js/zona.js');
  const recs = [{ t: 'Desborde de rio', m: 2 }, { t: 'Inundacion fluvial', m: 3 }, { t: 'Inundacion fluvial', m: 3 }];
  const out = String(seasonTable(seasonality(recs)));
  assert.match(out, />Inundación fluvial</);
  assert.match(out, />Desborde de río</);
  assert.doesNotMatch(out, /Inundacion|de rio/);
});

// En Piura «Huayco/Alud» (86 registros) es el noveno peligro: la tabla mostraba ocho y callaba los otros doce.
it('la tabla de meses nombra todos los peligros, también los que no caben a la vista', async () => {
  const { seasonTable } = await import('../../../public/assets/js/zona.js');
  const fila = (t, n) => ({ t, n, m: [n, ...new Array(11).fill(0)] });
  const filas = [...Array.from({ length: 8 }, (_, i) => fila(`Peligro ${i + 1}`, 900 - i)), fila('Huayco/Alud', 86), ...Array.from({ length: 11 }, (_, i) => fila(`Raro ${i + 1}`, 20 - i))];
  const out = String(seasonTable(filas));
  const nombres = (t) => [...t.matchAll(/<th scope="row"[^>]*>(.*?)<\/th>/g)].map((m) => m[1]);
  const [aLaVista, plegado] = out.split('<details');
  assert.deepEqual(nombres(aLaVista), [...Array.from({ length: 5 }, (_, i) => `Peligro ${i + 1}`), 'Huayco o alud']);
  // Lo plegado se nombra sin abrirlo.
  const dicho = plegado.match(/<summary>Ver los otros 14 peligros \([\d.,\s]+ registros\): (.*?)<\/summary>/)[1];
  assert.deepEqual(dicho.split(/, | y /), nombres(plegado));
  assert.equal(nombres(plegado).length, 14);
  // Si todos caben a la vista no hay nada que abrir.
  assert.doesNotMatch(String(seasonTable([...filas.slice(0, 5), filas[8]])), /<details/);
});

// Las tarjetas de Mi zona decían «72 %» y «×6,5»: se leían como pronósticos (informe UX del 21-12-2026).
it('Mi zona dice sus cifras en palabras', async () => {
  const { plainEvery } = await import('../../../public/assets/js/zona.js');
  const years = [1970, 2015];
  assert.equal(plainEvery(10, 45, years), 'más o menos uno de cada 5 años, temporadas 1970-2015 (DesInventar)');
  assert.equal(plainEvery(41, 45, years), 'casi todos los años, temporadas 1970-2015 (DesInventar)');
  assert.equal(plainEvery(0, 45, years), 'temporadas 1970-2015 (DesInventar)');
  // 31 de 45 temporadas (69 %; Huamanga, Anta) salía como «casi todos los años»: uno de cada tres no tuvo daños.
  assert.equal(plainEvery(31, 45, years), 'más de dos de cada tres años, temporadas 1970-2015 (DesInventar)');
});

it('un aviso vigente cuyos mapas ya pasaron no conserva el nivel de ese día en ningún lugar', async () => {
  const { placeSummary, currentAlerts, alertList } = await import('../../../public/assets/js/zona.js');
  const { prepare, aggregate, depState } = await import('../../../public/assets/js/alertmap.js');
  const { franjaHoy } = await import('../../../public/assets/js/avisos-hoy.js');
  // Rojo en Piura y amarillo en Lima solo el 24; la vigencia sigue hasta el 26.
  const a = { id: 'x', kind: 'pronostico', institution: 'SENAMHI', title: 'Aviso de precipitaciones', url: 'https://x.pe/', date: '2026-12-24T01:00:00Z', hazards: ['lluvias'],
    severity: { rank: 3, label: 'Rojo' }, valid: { from: '2026-12-24T05:00:00Z', until: '2026-12-27T04:59:59Z' }, geo: { places: [{ code: '15' }, { code: '20' }] },
    detail: { zones: [{ from: '2026-12-24T05:00:00Z', until: '2026-12-25T04:59:59Z', levels: { 3: ['200101'], 1: ['150101'] } }] } };
  const feed = { generatedAt: '2026-12-25T12:00:00Z', groups: [{ id: 'alertas', items: [a], sources: [{ id: 's', ok: true }] }] };
  const day = (h) => Date.parse(h);
  const rank = (d, now) => depState(aggregate(prepare(feed, now).alerts)[d], d).rank;
  assert.deepEqual([rank('20', day('2026-12-24T18:00:00Z')), rank('15', day('2026-12-24T18:00:00Z'))], [3, 1]);
  const later = day('2026-12-25T18:00:00Z');
  assert.deepEqual([rank('20', later), rank('15', later)], [0, 0]);
  const s = placeSummary([a], '15', later);
  assert.deepEqual([s.n, s.hoy, s.luego, s.unread], [1, null, null, 1]);
  assert.match(String(alertList(currentAlerts([a], later).now, '15', later)), /sin nivel para hoy/);
  // La portada no lo cuenta en rojo ni da por hecho que no lo está.
  assert.match(String(franjaHoy(feed, later)), /No sabemos si hay avisos oficiales en rojo ahora:<\/strong> el nivel de un aviso vigente no se pudo leer/);
  // Vencido el aviso, conserva el nivel que tuvo (se lista entre los pasados).
  assert.equal(prepare(feed, day('2026-12-28T00:00:00Z')).alerts[0].sev.rank, 3);
});

it('sin el archivo de avisos no dice que no hay avisos: dice que no se pudo leer y dónde mirar', async () => {
  const { alertsCard } = await import('../../../public/assets/js/zona.js');
  const texto = (feed, falta) => String(alertsCard(feed, DIA18, '200101', falta)).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
  const con = (items, sources = RESPONDEN) => ({ ...LEIDO, groups: [{ id: 'medios', items: [] }, { id: 'alertas', items, sources }] });
  const NINGUNA = /Ninguna fuente oficial tiene un aviso/;
  assert.match(texto(con([])), NINGUNA);
  // No llegó; llegó sin el grupo de avisos; llegó el grupo sin su lista.
  for (const roto of [null, {}, { groups: [] }, { groups: [{ id: 'alertas' }] }]) {
    assert.doesNotMatch(texto(roto), NINGUNA);
    assert.match(texto(roto), /No se pudieron leer los avisos oficiales\. Puede haber avisos para este lugar/);
  }
  assert.match(String(alertsCard(null, DIA18, '200101')), /href="https:\/\/www\.senamhi\.gob\.pe\/\?p=aviso-meteorologico"/);
  // Mientras se lee, ni una cosa ni la otra.
  assert.doesNotMatch(texto(undefined), /Ninguna fuente|No se pudieron/);
  assert.match(texto(undefined), /Leyendo los avisos oficiales/);
  // Con el archivo, pero con una fuente caída, la misma duda que dice la portada (avisos-hoy.js).
  assert.match(texto(con([]), () => ['no se pudo leer el SENAMHI']), /tiene un aviso .* Puede faltar alguno: no se pudo leer el SENAMHI\./);
  assert.doesNotMatch(texto(con([avisoDe(1, 3)]), () => []), /Puede faltar/);
  // La duda va antes de la lista: en un teléfono, después de ocho avisos no la veía nadie.
  assert.match(texto(con([avisoDe(1, 3)]), () => ['x']), /Puede faltar alguno: x\..* Aviso 1 /);
});

it('solo promete el detalle por manzana en los departamentos que el CENEPRED evaluó', async () => {
  const { DEPS_MANZANAS } = await import('../../../public/assets/js/zona.js');
  const { readFile } = await import('node:fs/promises');
  const K = JSON.parse(await readFile(new URL('../../../public/assets/capas/manzanas-riesgo.json', import.meta.url), 'utf8'));
  const deps = new Set(K.blocks.map((b) => b[K.fields.indexOf('ubigeo')].slice(0, 2)));
  assert.deepEqual([...deps].sort(), DEPS_MANZANAS);
});

// Hasta el 28-12-2026 la tarjeta de la portada decía «Ninguna fuente oficial tiene hoy un aviso» con una lectura de tres
// días antes, mientras la franja roja y Mi zona sí decían que podía faltar alguno. Aquí, lo que la portada y Mi zona dicen
// de un lugar en cada estado de la lectura.
const llano = (h) => String(h).replace(/<[^>]+>/g, '').replace(/\s+/g, ' ');

/** Lo que un texto dice de una lectura: las dudas que calla y las tres frases que dependen de ellas. */
const loQueDice = (texto, dudas) => ({
  calla: dudas.filter((d) => !texto.includes(d)),
  ninguna: /Ninguna fuente oficial/.test(texto), noSabemos: /No sabemos si alguna fuente/.test(texto), falta: /Puede faltar alguno/.test(texto),
});

it('ni la portada ni Mi zona callan una duda de la lectura, y con dudas nunca dicen que no hay avisos', async () => {
  const { alertsCard, placeCard, rememberPlace, forgetPlace } = await import('../../../public/assets/js/zona.js');
  const { faltaPorLectura } = await import('../../../public/assets/js/avisos-hoy.js');
  const guardado = new Map();
  globalThis.localStorage = { getItem: (k) => guardado.get(k) ?? null, setItem: (k, v) => guardado.set(k, v), removeItem: (k) => guardado.delete(k) };
  rememberPlace('20', 'Piura');
  const caida = { id: 'x', name: 'DHN', ok: false }, vieja = { id: 'y', name: 'INDECI', ok: true, copyAt: '2026-12-16T19:00:00Z' };
  const rojo = { ...avisoDe(1, 3), kind: 'pronostico', valid: { from: '2026-12-18T05:00:00Z', until: '2027-01-30T04:59:00Z' } };
  const lecturas = [[RESPONDEN, false], [[...RESPONDEN, caida], true], [[...RESPONDEN, vieja], true], [[], true]];
  const casos = [[0, false], [11.9, false], [12.1, true], [72, true], [24 * 40, true]].flatMap(([horas, tarde]) =>
    lecturas.flatMap(([sources, dudosa]) => [[], [rojo]].map((items) => ({ horas, sources, items, duda: tarde || dudosa }))));
  const vistos = { true: 0, false: 0 };
  try {
    for (const { horas, sources, items, duda } of casos) {
      const feed = { ...LEIDO, groups: [{ id: 'alertas', items, sources }] }, now = Date.parse(LEIDO.generatedAt) + horas * 36e5;
      const dudas = faltaPorLectura(feed, now), nada = items.length === 0;
      assert.equal(dudas.length > 0, duda, `${horas} h, ${sources.length} fuentes`);
      for (const texto of [llano(placeCard(feed, now)), llano(alertsCard(feed, now, '20'))]) {
        assert.deepEqual(loQueDice(texto, dudas), { calla: [], ninguna: nada && !duda, noSabemos: nada && duda, falta: duda }, texto);
      }
      vistos[duda] += 1;
    }
  } finally { forgetPlace(); delete globalThis.localStorage; }
  assert.deepEqual(vistos, { true: 36, false: 4 }); // la prueba pasó por los dos lados
});

it('una detección de satélite no se cuenta como aviso oficial, ni en la portada ni en la lista de avisos', async () => {
  const { placeSummary, alertsCard } = await import('../../../public/assets/js/zona.js');
  const foco = { title: 'Focos de calor', institution: 'NASA FIRMS', kind: 'deteccion', currentHours: 24, date: '2026-12-18T12:00:00Z', url: 'https://x.pe/', levelStatus: { code: 'no-aplica', label: 'Detección, sin nivel' }, geo: { places: [{ code: '20' }] } };
  const s = placeSummary([foco], '20', DIA18);
  assert.deepEqual([s.n, s.detecciones.length], [0, 1]);
  assert.equal(placeSummary([foco, avisoDe(1, 1)], '20', DIA18).n, 1);
  const card = String(alertsCard({ ...LEIDO, groups: [{ id: 'alertas', items: [foco, avisoDe(1, 1)], sources: RESPONDEN }] }, DIA18, '20'));
  assert.match(card, /1 aviso oficial vigente toca este lugar/);
  assert.match(card, /una detección de satélite, que no es un aviso/);
  const [, vigentes, focos] = card.match(/<h3 class="zn-sub">Vigentes ahora<\/h3>([^]*?)<\/ul>[^]*<h3 class="zn-sub">Detecciones de satélite \(no son avisos\)<\/h3>([^]*?)<\/ul>/);
  assert.ok(vigentes.includes('Aviso 1') && !vigentes.includes('Focos') && focos.includes('Focos de calor'));
});

it('un aviso que no dice en qué lugares se nombra aparte, y uno en verde no', async () => {
  const { placeSummary, alertsCard } = await import('../../../public/assets/js/zona.js');
  const tsunami = (rank, label) => ({ title: 'Amenaza de tsunami para el litoral', institution: 'PTWC', kind: 'en-curso', date: '2026-12-18T19:00:00Z', url: 'https://x.pe/', severity: { rank, label }, geo: { places: [] } });
  assert.equal(placeSummary([tsunami(3, 'Amenaza de tsunami')], '20', DIA18).sinLugar.length, 1);
  assert.equal(placeSummary([tsunami(0, 'Sin amenaza')], '20', DIA18).sinLugar.length, 0);
  const card = String(alertsCard({ ...LEIDO, groups: [{ id: 'alertas', items: [tsunami(3, 'Amenaza de tsunami')], sources: RESPONDEN }] }, DIA18, '20'));
  assert.match(card, /Además, un aviso no dice en qué lugares/);
  assert.match(card, /<h3 class="zn-sub">No dicen en qué lugares<\/h3>[^]*Amenaza de tsunami para el litoral/);
});

it('un aviso que solo nombra el departamento no es el nivel de un distrito, pero si es más alto se dice', async () => {
  const { placeSummary, alertsCard } = await import('../../../public/assets/js/zona.js');
  const enDep = { ...avisoDe(1, 3), geo: { places: [{ code: '20', name: 'Piura' }] } }, aqui = { ...avisoDe(2, 1), geo: { places: [{ code: '200104', name: 'Castilla' }] } };
  const s = placeSummary([enDep, aqui], '200104', DIA18);
  assert.deepEqual([s.n, s.hoy.title, s.quiza.title], [2, 'Aviso 2', 'Aviso 1']);
  assert.equal(placeSummary([enDep, aqui], '20', DIA18).quiza, null); // para el departamento, llega
  const card = String(alertsCard({ ...LEIDO, groups: [{ id: 'alertas', items: [enDep, aqui], sources: RESPONDEN }] }, DIA18, '200104')).replace(/<[^>]+>/g, '').replace(/\s+/g, ' ');
  assert.match(card, /tocan o pueden tocar este lugar\. Nivel más alto hoy: Amarillo \(SENAMHI\)\. Otro nombra el departamento de Piura sin decir qué partes: Rojo \(SENAMHI\)\./);
  assert.match(card, /Este aviso nombra el departamento de Piura sin decir qué partes: no sabemos si llega aquí\./);
});

it('la tabla de meses muestra todos los peligros o dice cuántos faltan, y nunca esconde huaicos ni inundaciones', async () => {
  const { seasonTable, seasonality } = await import('../../../public/assets/js/zona.js');
  const { decode } = await import('../../../public/assets/js/historico-model.js');
  const { dl } = await import('../../../public/assets/js/historico.js');
  const { readFile } = await import('node:fs/promises');
  const recs = decode(JSON.parse(await readFile(new URL('../../../public/assets/historico/eventos.json', import.meta.url), 'utf8')));
  const DE_AGUA = ['Huayco/Alud', 'Deslizamiento', 'Inundacion fluvial', 'Inundacion pluvial', 'Inundacion', 'Desborde de rio', 'Lluvias intensas'];
  const num = (t) => Number(t.replace(/\D/g, ''));
  let conResto = 0;
  for (const dep of new Set(recs.map((r) => r.u.slice(0, 2)))) {
    const rows = seasonality(recs.filter((r) => r.u.startsWith(dep))), out = String(seasonTable(rows));
    const [aLaVista] = out.split('<details');
    const suma = (h) => [...h.matchAll(/class="zn-tot"><strong>([^<]*)</g)].reduce((a, m) => a + num(m[1]), 0);
    assert.equal(suma(out), rows.reduce((a, r) => a + r.n, 0), dep); // ni un registro con mes sin mostrar
    const dicho = out.match(/<summary>Ver (?:otro peligro|los otros (\d+) peligros) \(([\d\s.,]+) registros?\)/);
    assert.equal(dicho ? num(dicho[2]) : 0, suma(out) - suma(aLaVista), dep);
    for (const t of DE_AGUA) if (rows.some((r) => r.t === t)) assert.ok(aLaVista.includes(`>${dl(t)}</th>`), `${dep}: ${t}`);
    if (dicho) conResto++;
  }
  assert.ok(conResto > 20, String(conResto));
});

it('la línea que se anuncia no dice menos que la tarjeta: el rojo que viene, el que no se sabe si llega, el sin leer y el sin lugares', async () => {
  const { hoyEnBreve, alertsCard } = await import('../../../public/assets/js/zona.js');
  const breve = (items, code = '200101') => hoyEnBreve({ ...LEIDO, groups: [{ id: 'alertas', items, sources: RESPONDEN }] }, code, DIA18, () => []);
  const sube = { ...avisoDe(2, 3), detail: { zones: [
    { from: '2026-12-19T05:00:00Z', until: '2026-12-20T04:59:59Z', levels: { 3: ['200101'] } }] } };
  const hoy = { ...avisoDe(1, 1), geo: { places: [{ code: '200101', name: 'Piura' }] } };
  const conLuego = breve([hoy, sube]);
  assert.match(conLuego.texto, /Nivel más alto hoy: Amarillo\. En los próximos días: Rojo, desde mañana sábado 19, 00:00\./);
  assert.equal(conLuego.rank, 3);
  const enDep = { ...avisoDe(3, 3), geo: { places: [{ code: '20', name: 'Piura' }] } };
  assert.match(breve([hoy, enDep]).texto, /Amarillo\. Otro, que no dice si llega aquí: Rojo\./);
  assert.equal(breve([hoy, enDep]).rank, 3);
  const sinLeer = breve([hoy, { ...avisoDe(4, 'no-leido'), geo: hoy.geo }]);
  assert.match(sinLeer.texto, /puede ser más alto\./);
  assert.equal(sinLeer.rank, '');
  // Con rojo hoy, lo que no se leyó no puede ser más alto: hasta el 29-12-2026 la página decía que sí.
  const conRojo = breve([enDep, { ...hoy, severity: { rank: 3, label: 'Rojo' } }, { ...avisoDe(4, 'no-leido'), geo: hoy.geo }]);
  assert.match(conRojo.texto, /Nivel más alto hoy: Rojo\./);
  assert.match(conRojo.texto, /un nivel que no se pudo leer\./);
  assert.doesNotMatch(conRojo.texto, /no se pudo leer: puede ser más alto/);
  // La línea de la tarjeta y del Asistente, con las mismas dos caras; y un rojo que empieza mañana no calla la duda de hoy.
  const linea = (items) => String(alertsCard({ ...LEIDO, groups: [{ id: 'alertas', items, sources: RESPONDEN }] }, DIA18, '200101')).replace(/<[^>]+>/g, '').replace(/\s+/g, ' ');
  const sinNivel = { ...avisoDe(4, 'no-leido'), geo: hoy.geo };
  const rojoHoy = { ...hoy, severity: { rank: 3, label: 'Rojo' } };
  assert.match(linea([rojoHoy, sinNivel]), /Uno tiene un nivel que no se pudo leer\./);
  assert.match(linea([hoy, sinNivel]), /Uno tiene un nivel que no se pudo leer: puede ser más alto\./);
  assert.match(linea([hoy, sube, sinNivel]), /Uno tiene un nivel que no se pudo leer: puede ser más alto\./);
  assert.match(breve([hoy, sube, sinNivel]).texto, /no se pudo leer: puede ser más alto\./);
  const tsunami = { title: 'Amenaza de tsunami para el litoral', institution: 'PTWC', kind: 'en-curso', date: '2026-12-18T19:00:00Z', url: 'https://x.pe/', severity: { rank: 3, label: 'Amenaza de tsunami' }, geo: { places: [] } };
  assert.match(breve([tsunami]).texto, /Un aviso oficial no dice en qué lugares: no sabemos si llega aquí\./);
  assert.equal(breve([tsunami]).rank, '');
  assert.match(breve([hoy, tsunami]).texto, /Hay avisos que no dicen en qué lugares\./);
  assert.equal(breve([]).texto, 'Ninguna fuente oficial tiene un aviso vigente ni próximo que toque este lugar. Eso no quiere decir que no haya peligro.');
  // El cuadro de qué hacer dice desde cuándo rige un nivel que hoy todavía no está.
  const card = String(alertsCard({ ...LEIDO, groups: [{ id: 'alertas', items: [hoy, sube], sources: RESPONDEN }] }, DIA18, '200101')).replace(/<[^>]+>/g, '').replace(/\s+/g, ' ');
  assert.match(card, /Qué pide el nivel rojo, desde mañana sábado 19, 00:00/);
  const yaRige = String(alertsCard({ ...LEIDO, groups: [{ id: 'alertas', items: [{ ...avisoDe(1, 3), geo: hoy.geo }], sources: RESPONDEN }] }, DIA18, '200101')).replace(/<[^>]+>/g, '');
  assert.doesNotMatch(yaRige, /Qué pide el nivel rojo, desde/);
});

it('el «desde» del cuadro solo sale si todos los de ese nivel empiezan a la vez, y el rojo no pierde su borde', async () => {
  const { hoyEnBreve, alertsCard } = await import('../../../public/assets/js/zona.js');
  const feed = (items) => ({ ...LEIDO, groups: [{ id: 'alertas', items, sources: RESPONDEN }] });
  const aqui = { places: [{ code: '200101', name: 'Piura' }] };
  const sube = { ...avisoDe(2, 3), detail: { zones: [{ from: '2026-12-19T05:00:00Z', until: '2026-12-20T04:59:59Z', levels: { 3: ['200101'] } }] } };
  const enDep = { ...avisoDe(3, 3), geo: { places: [{ code: '20', name: 'Piura' }] } };
  const card = String(alertsCard(feed([enDep, sube]), DIA18, '200101')).replace(/<[^>]+>/g, '');
  assert.match(card, /Qué pide el nivel rojo(?!, desde)/);
  const soloDep = hoyEnBreve(feed([enDep]), '200101', DIA18, () => []);
  assert.match(soloDep.texto, /El más alto, que no dice si llega aquí: Rojo\./);
  const rojo = { ...avisoDe(1, 3), geo: aqui }, sinLeer = { ...avisoDe(4, 'no-leido'), geo: aqui };
  assert.equal(hoyEnBreve(feed([rojo, sinLeer]), '200101', DIA18, () => []).rank, 3);
});
