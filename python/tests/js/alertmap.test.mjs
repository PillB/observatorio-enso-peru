// Fase de un aviso en el mapa (public/assets/js/alertmap.js). Se corre con `node --test`
// (la lanza tests/test_alert_map.py).
import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

import { phaseOf } from '../../../public/assets/js/alertmap.js';

const NOW = Date.parse('2026-10-21T20:40:00Z');
const AVISO = { kind: 'pronostico', date: '2026-10-19T14:18:20Z', valid: { from: '2026-10-20T05:00:00Z', until: '2026-10-23T04:59:00Z' } };

it('un aviso vigente según su vigencia', () => {
  assert.equal(phaseOf(AVISO, NOW), 'vigente');
  assert.equal(phaseOf({ ...AVISO, aviso: { num: 426, cancelled: false } }, NOW), 'vigente');
});

it('un aviso que la tabla del SENAMHI marca cancelado ya no está vigente', () => {
  assert.equal(phaseOf({ ...AVISO, aviso: { num: 425, cancelled: true } }, NOW), 'vencida');
  assert.equal(phaseOf({ ...AVISO, aviso: { num: 515, replaced: true } }, NOW), 'vencida');
});

it('un aviso sin fechas legibles rige las horas que dice la publicación, o un día', () => {
  const at = (days, more) => phaseOf({ ...AVISO, valid: null, date: new Date(NOW - days * 864e5).toISOString(), ...more }, NOW);
  assert.deepEqual([at(0.9), at(2), at(2, { currentHours: 72 }), at(4, { currentHours: 72 })], ['vigente', 'vencida', 'vigente', 'vencida']);
});

// safeUrl resuelve contra la página; en node no hay documento.
globalThis.document ??= { baseURI: 'https://observatorio.example/' };
const { copiesNote, depState, itemBadges, levelsNote, phaseText, prepare, hasNivel, aggregate, matches, nivelKey, tipHtml } = await import('../../../public/assets/js/alertmap.js');

const SIN_FILTRO = { dep: '', fase: '', nivel: '', edad: '' };

it('la etiqueta de un aviso cancelado dice «Cancelado», no «Vencido» ni una hora en que no venció', () => {
  const it = { ...AVISO, title: 'x', severity: null, aviso: { num: 425, cancelled: true } };
  const seen = (x) => String(itemBadges(x, NOW)).replace(/<[^>]*>/g, ' ');
  assert.match(seen(it), /Cancelado\s+cancelado por el SENAMHI/);
  assert.doesNotMatch(seen(it), /enci/);
  assert.match(String(itemBadges(it, NOW)), /tag-phase ph-cancelado"/); // «Vencido» lleva raya encima; «Cancelado» no
  assert.match(seen({ ...it, aviso: { num: 425, cancelled: false } }), /Vigente\s+vigente hasta/);
  // El 515, en rojo, lo reemplazó el 519, también en rojo: «cancelado» se leería como que ya no hay peligro.
  const other = { ...it, aviso: { num: 515, cancelled: false, replaced: true } };
  assert.match(seen(other), /Reemplazado\s+reemplazado por otro aviso del SENAMHI/);
  assert.doesNotMatch(seen(other), /ancelado|enci/);
});

const RATED = { ...AVISO, title: 'Aviso del SENAMHI N° 429', severity: { scale: 'senamhi-colores', rank: 3, label: 'Rojo', scaleLabel: 'SENAMHI',
  basisUrl: 'https://www.senamhi.gob.pe/?p=aviso-meteorologico-detalle&a=2026&b=29296&c=00&d=SENA',
  basisArchive: 'archive/sources/senamhi-avisos/0123456789ab.txt' } };

it('un aviso que terminó antes de su plazo dice «terminado», no cuenta como vigente ni como reporte de daños', () => {
  // Sintético: el del río Chira que otro reemplazó, un reporte de daños del COEN y uno en curso, en Piura (20).
  const geo = { places: [{ code: '20', level: 'departamento', name: 'Piura' }] };
  const rio = { ...RATED, kind: 'en-curso', valid: null, date: '2026-10-21T15:00:00Z', currentHours: 24, geo };
  const items = [{ ...rio, id: 'a' }, { ...rio, id: 'b', title: 'Aviso hidrológico N° 1978', ended: true, currentHours: 0.01 },
    { ...rio, id: 'c', title: 'Huaico en Piura', kind: 'reporte', severity: null }];
  const { alerts } = prepare({ groups: [{ id: 'alertas', items }] }, NOW);
  assert.deepEqual(Object.fromEntries(alerts.map((a) => [a.id, a.phase])), { a: 'en-curso', b: 'terminado', c: 'ocurrido' });
  const b = alerts.find((a) => a.id === 'b');
  assert.match(phaseText(b), /^terminado · aviso del .*21 oct/);
  assert.deepEqual([matches(b, { ...SIN_FILTRO, fase: 'pasado' }), matches(b, { ...SIN_FILTRO, fase: 'ahora' })], [true, false]);
  assert.equal(depState([b], '20').rank, -1); // no pinta el departamento de rojo
  const tip = String(tipHtml('Piura', alerts, { code: '20' }));
  assert.match(tip, /<b>1<\/b> vigente<.*<b>2<\/b> reportes y pasados/);
});

it('el filtro de nivel mira el del departamento, hoy o en los próximos días', () => {
  // Sintético: hoy rojo en Piura (20) y amarillo en Lima (15); mañana rojo en Tumbes (24), amarillo hoy.
  const zones = [
    { from: '2026-10-21T05:00:00Z', until: '2026-10-22T04:59:59Z', levels: { 3: ['200101'], 1: ['150101', '240101'] } },
    { from: '2026-10-22T05:00:00Z', until: '2026-10-23T04:59:59Z', levels: { 3: ['240101'], 1: ['150101', '200101'] } }];
  const places = ['20', '15', '24'].map((code) => ({ code, level: 'departamento', name: code }));
  const { alerts } = prepare({ groups: [{ id: 'alertas', items: [{ ...RATED, id: 'x', geo: { places }, detail: { zones } }] }] }, NOW);
  const [a] = alerts;
  const deps = (nivel) => Object.keys(aggregate(alerts, nivel)).sort();
  assert.deepEqual([deps('3'), deps('1'), deps('2'), deps('')], [['20', '24'], ['15', '24'], [], ['15', '20', '24']]);
  assert.deepEqual([hasNivel(a, '3', '15'), hasNivel(a, '3', '24'), hasNivel(a, '3')], [false, true, true]);
  // Uno que el SENAMHI cerró conserva sus zonas (el Boletín dice en qué departamentos terminó): no pinta ninguna.
  for (const aviso of [{ num: 429, cancelled: true }, { num: 429, replaced: true }]) {
    const { alerts: [shut] } = prepare({ groups: [{ id: 'alertas', items: [{ ...RATED, id: 'x', aviso, geo: { places }, detail: { zones } }] }] }, NOW);
    assert.deepEqual([shut.zones.size, shut.zonesNow.size, shut.zonesLater.size, shut.phase], [0, 0, 0, 'vencida']);
  }
  // Con Lima elegida, «Rojo» no trae el aviso; al contar los demás departamentos (sin mirar el elegido), sí.
  const f = { dep: '15', fase: '', nivel: '3', edad: '' };
  assert.deepEqual([matches(a, f), matches(a, f, { ignore: ['dep'] }), matches(a, { ...f, nivel: '1' })], [false, true, true]);
});

it('el nivel enlaza el aviso en el SENAMHI y la copia de su tabla', () => {
  const out = String(itemBadges(RATED, NOW));
  assert.match(out, /href="https:\/\/www\.senamhi\.gob\.pe\/\?p=aviso-meteorologico-detalle&amp;a=2026&amp;b=29296/);
  assert.match(out, /href="data\/archive\/sources\/senamhi-avisos\/0123456789ab\.txt"[^>]*>copia de la tabla/);
  // Sin esos datos (un aviso de otra institución) no aparece nada, y una ruta ajena no se enlaza.
  assert.doesNotMatch(String(itemBadges({ ...AVISO, severity: { rank: 2, label: 'Naranja' } }, NOW)), /nivel:/);
  assert.doesNotMatch(String(itemBadges({ ...RATED, severity: { ...RATED.severity, basisArchive: '../x' } }, NOW)), /copia de la tabla/);
});

it('la ficha de un aviso dice quiénes lo repitieron y dónde leerlo', () => {
  assert.equal(String(copiesNote({})) + String(copiesNote({ copies: [] })), '');
  const tg = { name: 'SENAMHI · canal oficial', url: 'https://t.me/Senamhi_Peru/1' };
  assert.match(String(copiesNote({ copies: [tg] })), /También lo difundió <a href="https:\/\/t\.me\/Senamhi_Peru\/1"[^>]*>SENAMHI · canal oficial<\/a>\.<\/p>/);
  const two = String(copiesNote({ copies: [tg, { name: 'INDECI <b>', url: 'javascript:alert(1)' }] }));
  assert.match(two, /También lo difundieron <a [^>]*>SENAMHI · canal oficial<\/a>; <a [^>]*>INDECI &lt;b&gt;<\/a>\./);
  assert.doesNotMatch(two, /javascript:|<b>/);
});

it('el pie dice de qué copia de la tabla salen los niveles y avisa si es vieja', () => {
  const levels = { url: 'https://www.senamhi.gob.pe/?p=aviso-meteorologico', copyAt: '2026-10-21T05:10:00Z',
    archive: 'archive/sources/senamhi-avisos/0123456789ab.txt', avisos: 24 };
  const feed = { groups: [{ id: 'alertas', items: [RATED], levelsFrom: levels }] };
  assert.deepEqual(prepare(feed, NOW).levels, levels);
  const fresh = String(levelsNote(levels, NOW));
  assert.match(fresh, /copiada desde el Perú/);
  assert.match(fresh, /href="data\/archive\/sources\/senamhi-avisos\/0123456789ab\.txt"/);
  assert.doesNotMatch(fresh, /figurar sin nivel/);
  assert.match(String(levelsNote(levels, NOW + 48 * 36e5)), /<strong>Esa copia tiene 3 días: los avisos emitidos después pueden faltar o figurar sin nivel/);
  assert.equal(levelsNote(null, NOW), '');
  assert.equal(prepare({ groups: [{ id: 'alertas', items: [] }] }, NOW).levels, null);
});

it('un aviso con informe (PDF) lo enlaza y el mapa lo abre en lugar de la portada', () => {
  const doc = 'https://portal.indeci.gob.pe/wp-content/uploads/2026/10/BOLET%C3%8DN-N%C2%B0435.pdf';
  const item = { ...RATED, id: 'alert-x', url: 'https://portal.indeci.gob.pe/emergencias/boletin-435/', document: doc,
    geo: { places: [{ code: '20', level: 'departamento', name: 'Piura', confidence: 0.95, method: 'campo' }] } };
  const out = String(itemBadges(item, NOW));
  assert.match(out, /href="https:\/\/portal\.indeci\.gob\.pe\/wp-content\/uploads\/2026\/10\/BOLET%C3%8DN-N%C2%B0435\.pdf"[^>]*>informe completo \(PDF\)/);
  const m = prepare({ groups: [{ id: 'alertas', items: [item] }] }, NOW);
  assert.equal(m.alerts[0].url, doc);
  assert.deepEqual(m.alerts[0].deps, ['20']);
  // Sin informe, la publicación.
  assert.equal(prepare({ groups: [{ id: 'alertas', items: [{ ...item, document: undefined }] }] }, NOW).alerts[0].url, item.url);
});

it('los lugares que no trae el aviso dicen de dónde salen', () => {
  const tg = { ...RATED, geo: { places: [{ code: '21', level: 'departamento', name: 'Puno', confidence: 0.6, method: 'region' }],
    via: { basis: 'regiones que nombra el aviso («en la sierra sur»), no departamentos de la fuente' } } };
  assert.match(String(itemBadges(tg, NOW)), /lugares: regiones que nombra el aviso/);
  const shared = { ...RATED, geo: { places: [], via: { basis: 'departamentos del boletín del COEN del aviso N° 435',
    document: 'https://portal.indeci.gob.pe/wp-content/uploads/x.pdf' } } };
  assert.match(String(itemBadges(shared, NOW)), /boletín del COEN del aviso N° 435 \(<a href="https:\/\/portal\.indeci\.gob\.pe\/wp-content\/uploads\/x\.pdf"/);
});

const { project, detailMarkup, basinsMarkup } = await import('../../../public/assets/js/alertmap.js');
const GEO = { lonLat: { lon0: -81.45, lat1: 0.05, k: 40, cos: 0.986286 } };

it('los puntos y las formas caen donde los pone la proyección del mapa (peru-map.json)', () => {
  const [x, y] = project(GEO, -77.03, -12.05);  // Lima
  assert.ok(Math.abs(x - (-77.03 + 81.45) * 0.986286 * 40) < 1e-9 && Math.abs(y - 12.1 * 40) < 1e-9);
  assert.deepEqual(project(GEO, -81.45, 0.05), [0, 0]);
});

it('el detalle de los avisos: formas y distritos de los vigentes, del nivel más bajo al más alto, y puntos de todos', () => {
  const ring = [[-80, -5], [-79, -5], [-79, -6], [-80, -6], [-80, -5]];
  const item = (id, rank, detail, extra = {}) => ({ ...RATED, id, title: `Aviso ${id}`, severity: { ...RATED.severity, rank },
    geo: { places: [{ code: '20', level: 'departamento', name: 'Piura', confidence: 0.95, method: 'campo' }] }, detail, ...extra });
  const feed = { groups: [{ id: 'alertas', items: [
    item('rojo', 3, { shapes: [{ rings: [ring] }], areas: [{ code: '200201', name: 'Ayabaca', n: 17 }] }),
    item('amarillo', 1, { shapes: [{ rings: [ring] }], areas: [{ code: '200201', name: 'Ayabaca', n: 4 }, { code: '200101', name: 'Piura', n: 2 }] }),
    item('pasado', 2, { shapes: [{ rings: [ring] }], areas: [{ code: '200301', n: 1 }],
      points: [{ name: 'Estación Chulucanas', lat: -5.1, lon: -80.16, kind: 'estacion', basin: { code: '13951', name: 'Cuenca Piura' } }] },
    { valid: { from: '2026-10-01T05:00:00Z', until: '2026-10-02T04:59:00Z' } }),
  ] }] };
  const m = prepare(feed, NOW);
  const districts = { 200201: { d: 'M1 1h2v2z' }, 200101: { d: 'M5 5h2v2z' }, 200301: { d: 'M9 9h2v2z' } };
  const out = detailMarkup(GEO, m.alerts, {}, { districts });
  // Las zonas: la del aviso vencido no se dibuja; la amarilla va antes que la roja (el rojo queda arriba).
  const shapes = [...out.matchAll(/class="amap-shape s-(r\d)/g)].map((x) => x[1]);
  assert.deepEqual(shapes, ['r1', 'r3']);
  // Ayabaca sale una sola vez, con el nivel más alto, y su cuadro dice las quebradas de cada aviso.
  const areas = [...out.matchAll(/<path class="amap-area s-(r\d)[^"]*" d="([^"]+)"[^>]*data-tip="([^"]+)"/g)];
  assert.deepEqual(areas.map((x) => [x[1], x[2]]), [['r1', 'M5 5h2v2z'], ['r3', 'M1 1h2v2z']]);
  assert.match(areas[1][3], /^Ayabaca: quebradas con probable activación\n17 quebradas · Aviso rojo\n4 quebradas · Aviso amarillo$/);
  assert.doesNotMatch(out, /M9 9h2v2z/);
  // El punto de la estación del aviso vencido sí aparece, como referencia (s-rep), con su cuenca sin repetir «cuenca».
  const [x, y] = project(GEO, -80.16, -5.1);
  assert.match(out, new RegExp(`<rect class="amap-pt k-estacion s-rep"[^>]*transform="rotate\\(45 ${x.toFixed(1)} ${y.toFixed(1)}\\)"[^>]*data-tip="Estación Chulucanas\\nAviso pasado\\nCuenca Piura"`));
  // Sin detalle no hay capa.
  assert.equal(detailMarkup(GEO, prepare({ groups: [{ id: 'alertas', items: [RATED] }] }, NOW).alerts, {}, { districts }), '');
});

it('las cuencas de la ANA, cada una con su nombre y su código', () => {
  const out = basinsMarkup({ units: { 13951: { n: 'Cuenca Piura', l: 5, d: 'M1 1h1z', c: [1, 1] } } });
  assert.equal(out, '<g class="amap-basins" aria-hidden="true"><path d="M1 1h1z" data-tip="Cuenca Piura\nUnidad hidrográfica 13951 de la ANA"></path></g>');
  assert.equal(basinsMarkup(null), '');
});

it('un río o una quebrada del reporte: su punto y el círculo de su tramo; una provincia expuesta: su trazo, debajo de los distritos', () => {
  const item = { ...RATED, id: 'coen', title: 'Aviso de corto plazo', severity: { ...RATED.severity, rank: 2 },
    geo: { places: [{ code: '20', level: 'departamento', name: 'Piura', confidence: 0.95, method: 'campo' }] },
    detail: {
      areas: [{ code: '200201', name: 'Ayabaca', n: 3 }, { code: '2002', name: 'Ayabaca', kind: 'provincia' }],
      points: [{ name: 'Quebrada Jicamarca', lat: -11.98, lon: -76.896, kind: 'cuerpo-de-agua', radiusKm: 10,
        basin: { code: '137554', name: 'Cuenca Rímac' } }],
    } };
  const m = prepare({ groups: [{ id: 'alertas', items: [item] }] }, NOW);
  const out = detailMarkup(GEO, m.alerts, {}, { districts: { 200201: { d: 'M1 1h2v2z' }, 2002: { d: 'M0 0h9v9z' } } });
  const [x, y] = project(GEO, -76.896, -11.98);
  const reach = ((10 / 111) * 40).toFixed(1);
  assert.match(out, new RegExp(`<g class="amap-pt k-cuerpo-de-agua s-r2"[^>]*data-tip="Quebrada Jicamarca\\nAviso de corto plazo\\nCuenca Rímac · ±10 km"><circle class="amap-reach" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${reach}">`));
  const areas = [...out.matchAll(/<path class="amap-area([^"]*)" d="([^"]+)"[^>]*data-tip="([^"]+)"/g)];
  assert.deepEqual(areas.map((a) => a[2]), ['M0 0h9v9z', 'M1 1h2v2z']);
  assert.match(areas[0][1], /amap-prov s-r2/);
  assert.match(areas[0][3], /^Provincia de Ayabaca: expuesta según el aviso de corto plazo\nAviso de corto plazo$/);
  // Con niveles por distrito, el trazo gris de la provincia taparía el color: no se dibuja; el de las quebradas, sí.
  const zones = [{ from: item.valid.from, until: item.valid.until, levels: { 3: ['200201'] } }];
  const [a] = prepare({ groups: [{ id: 'alertas', items: [{ ...item, detail: { ...item.detail, zones } }] }] }, NOW).alerts;
  const zoned = detailMarkup(GEO, [a], {}, { districts: { 200201: { d: 'M1 1h2v2z' }, 2002: { d: 'M0 0h9v9z' } } });
  assert.ok(!zoned.includes('amap-prov') && zoned.includes('M1 1h2v2z'));
});

it('la lista de alertas nombra el centro poblado, el río y la cuenca del aviso', async () => {
  const { fineTags } = await import('../../../public/assets/js/alertmap.js');
  const item = { detail: { points: [
    { kind: 'centro-poblado', name: 'Panamá', basin: { name: 'Cuenca Crisnejas' } },
    { kind: 'cuerpo-de-agua', name: 'Quebrada Jicamarca', basin: { name: 'Cuenca Rímac' } },
    { kind: 'estacion', name: 'Estación Chulucanas', basin: { name: 'Cuenca Piura' } },
  ] } };
  const out = String(fineTags(item));
  assert.deepEqual([...out.matchAll(/tag-fine"[^>]*>(?:<svg[\s\S]*?<\/svg>)?([^<]+)</g)].map((x) => x[1]), ['Panamá', 'Quebrada Jicamarca']);
  assert.deepEqual([...out.matchAll(/tag-basin"[^>]*>([^<]+)</g)].map((x) => x[1]), ['Cuenca Crisnejas', 'Cuenca Rímac', 'Cuenca Piura']);
  assert.equal(String(fineTags({})).trim(), '');
  // Un aviso de seis quebradas nombra las seis: tres a la vista y tres detrás de «y 3 más».
  const seis = String(fineTags({ detail: { points: Array.from({ length: 6 }, (_, i) => ({ kind: 'cuerpo-de-agua', name: `Quebrada ${i + 1}` })) } }));
  const [aLaVista, detras] = seis.split('<details');
  assert.deepEqual([aLaVista, detras].map((x) => x.match(/Quebrada \d/g).join()), ['Quebrada 1,Quebrada 2,Quebrada 3', 'Quebrada 4,Quebrada 5,Quebrada 6']);
  assert.match(detras, /<summary class="tag">y 3 más<\/summary>/);
});

// ---------------------------------------------------------------------------
// Vistas de detalle: avisos por cuenca y distritos en aviso con su historia
// ---------------------------------------------------------------------------
const { inRing, alertDistricts, alertUnits, detailView } = await import('../../../public/assets/js/alertmap.js');

it('punto dentro de un anillo, también en uno cóncavo', () => {
  const sq = [[0, 0], [10, 0], [10, 10], [0, 10]];
  assert.equal(inRing(5, 5, sq), true);
  assert.equal(inRing(11, 5, sq), false);
  const u = [[0, 0], [9, 0], [9, 9], [6, 9], [6, 3], [3, 3], [3, 9], [0, 9]];  // una «U»
  assert.equal(inRing(4.5, 6, u), false);
  assert.equal(inRing(1.5, 6, u), true);
});

// Un aviso vigente de Piura con todo lo que lo hace más fino que el departamento.
const RING = [[-80.2, -4.9], [-79.4, -4.9], [-79.4, -5.4], [-80.2, -5.4], [-80.2, -4.9]];
const FINE = { ...RATED, id: 'fino-1', title: 'Aviso fino', severity: { ...RATED.severity, rank: 2 },
  geo: { places: [{ code: '20', level: 'departamento', name: 'Piura', confidence: 0.95, method: 'campo' },
    { code: '200401', level: 'distrito', name: 'Huancabamba', confidence: 0.9, method: 'texto' },
    { code: '2007', level: 'provincia', name: 'Talara', confidence: 0.9, method: 'texto' }] },
  detail: { shapes: [{ rings: [RING] }], areas: [{ code: '200201', name: 'Ayabaca', n: 3 }],
    points: [{ kind: 'centro-poblado', name: 'Tambogrande', district: '200111', basin: { code: '13952', name: 'Cuenca Chira' } },
      { kind: 'estacion', name: 'Estación', district: '200301', basin: { code: '13951' } }] } };
const GEO2 = { ...GEO, width: 507, height: 740, departments: [{ d: 'M0 0h9v9z' }], points: {
  200101: project(GEO, -80.63, -5.19), 200105: project(GEO, -79.9, -5.1), 200111: project(GEO, -80.34, -4.91),
  200201: project(GEO, -79.71, -4.64), 200301: project(GEO, -80.16, -5.1), 200401: project(GEO, -79.45, -5.24),
  200701: project(GEO, -81.27, -4.58), 200702: project(GEO, -81.1, -4.2), 150101: project(GEO, -77.03, -12.05) } };
const CODES = Object.keys(GEO2.points);

it('los distritos de un aviso: el que nombra, su provincia, sus quebradas, sus lugares y su zona; una estación no', () => {
  const [a] = prepare({ groups: [{ id: 'alertas', items: [FINE] }] }, NOW).alerts;
  const got = Object.fromEntries(alertDistricts(a, GEO2, CODES));
  assert.deepEqual(got, { 200401: 'lugar', 200701: 'provincia', 200702: 'provincia', 200201: 'quebradas', 200111: 'punto', 200105: 'zona', 200301: 'zona' });
  // Un aviso pasado no extiende su zona; uno que solo nombra el departamento no toca ningún distrito.
  const [old] = prepare({ groups: [{ id: 'alertas', items: [{ ...FINE, id: 'fino-2', valid: { from: '2026-10-01T05:00:00Z', until: '2026-10-02T04:59:00Z' } }] }] }, NOW).alerts;
  assert.ok(![...alertDistricts(old, GEO2, CODES).values()].includes('zona'));
  const [dep] = prepare({ groups: [{ id: 'alertas', items: [{ ...RATED, id: 'dep-1', geo: { places: [{ code: '20', level: 'departamento', name: 'Piura' }] } }] }] }, NOW).alerts;
  assert.equal(alertDistricts(dep, GEO2, CODES).size, 0);
  const U = alertUnits([a, dep], GEO2, CODES, { 200401: '13951', 200201: '13952' });
  assert.deepEqual(U.coarse.map((x) => x.id), ['dep-1']);
  assert.deepEqual([...U.basin.keys()].sort(), ['13951', '13952']);  // por sus distritos y por el centro poblado; la estación no
  assert.equal(U.dist.get('200111')[0].id, 'fino-1');
});

it('el detalle por cuenca y por distrito: color del aviso, memoria y enlace a la memoria', () => {
  const alerts = prepare({ groups: [{ id: 'alertas', items: [{ ...FINE, id: 'fino-3' }] }] }, NOW).alerts;
  const row = (registros, con, cob, extra = {}) => ({ registros, aniosConEvento: con, aniosCobertura: cob, grandesNinos: 1, ultimo: '2017-03-14', muertos: 0, peligro: 0, desde: 1972, poblacion: 0, nombre: 'Huancabamba', ...extra });
  const ctx = {
    districts: Object.fromEntries(CODES.map((c) => [c, { d: `M${c.slice(-2)} 0h1v1z` }])),
    B: { units: { 13951: { n: 'Cuenca Piura', d: 'M0 0h5v5z' }, 13952: { n: 'Cuenca Chira', d: 'M5 0h5v5z' }, 1376: { n: 'Cuenca Santa', d: 'M9 9h1v1z' } },
      districts: { 200401: '13951', 200201: '13952' } },
    H: { peligros: ['Lluvia/Inundación'], distritos: new Map([['200401', row(40, 18, 45)]]), provincias: new Map(),
      cuencas: new Map([['13951', row(900, 50, 0, { nombre: 'Cuenca Piura', desde: 1925 })]]) },
  };
  const C = detailView('cuencas', GEO2, alerts, {}, ctx);
  assert.match(String(C.svg), /class="bas d-r2" d="M0 0h5v5z" data-basin="13951"/);
  assert.match(String(C.svg), /class="bas d-base" d="M9 9h1v1z" data-basin="1376"/);
  assert.match(String(C.side), /Cuenca Piura/);
  assert.match(String(C.side), /50 temporadas con registros/);
  const sel = detailView('cuencas', GEO2, alerts, {}, ctx, '13951');
  assert.match(String(sel.side), /href="#\/memoria\?vista=cuencas&amp;cuenca=13951"/);
  assert.match(String(sel.side), /Memoria: 900 registros, 50 temporadas con registros desde 1925, 1 gran Niño; lo más frecuente: lluvia o inundación\./);
  assert.match(String(sel.svg), /class="sel-ring"/);
  const D = detailView('distritos', GEO2, alerts, {}, ctx, '200401');
  // 18 de 45 años: 40 %, en el quinto tramo (35 % o más) de la escala de la memoria.
  assert.match(String(D.svg), /class="dist hz-q4 s-r2 sel"[^>]*data-dist="200401"/);
  assert.match(String(D.side), /daños en 18 de 45 años \(1970-2015\), 1 gran Niño[^<]*último registro: 14 de marzo de 2017/);
  assert.match(String(D.side), /href="#\/memoria\?nivel=distrito&amp;area=200401"/);
  // Un distrito sin memoria se dice sin registros.
  assert.match(String(D.svg), /class="dist hz-na s-r2"[^>]*data-dist="200111"[^>]*data-tip="[^"]*Sin registros en la memoria de desastres\./);
});

it('los datos de una vista no llegaron: alerta una sola vez, y el segundo intento fallido se nota', async () => {
  const { noLlego } = await import('../../../public/assets/js/lib/reintento.js');
  const [primero, repintado, segundo] = [noLlego('No llegó <X>.', 1, true), noLlego('No llegó <X>.', 1), noLlego('No llegó <X>.', 2, true)].map(String);
  for (const t of [primero, repintado, segundo]) {
    assert.match(t, /No llegó &lt;X&gt;\. .*«Reintentar»/);
    assert.match(t, /<button type="button"[^>]*>Reintentar<\/button>/);
  }
  assert.match(primero, /role="alert"/);
  assert.match(segundo, /role="alert"/);
  assert.match(repintado, /role="status"/);
  const texto = (t) => t.match(/<p [^>]*>(.*?)<\/p>/)[1];
  assert.equal(texto(repintado), texto(primero));
  assert.notEqual(texto(segundo), texto(primero));
});

it('#/variantes: los cinco experimentos con su tasa de uso, su intervalo y la decisión', async () => {
  const { statsHtml } = await import('../../../public/assets/js/alertmap.js');
  const { decide, EXPERIMENTS } = await import('../../../functions/_lib/ab.js');
  const t = (view, use) => ({ view, use, rview: view, ruse: use, hover: 0, select: use, detail: 0, choose: 0, leave: 0, keep: 0, chosen: 0 });
  const totals = {
    mapa: { A: t(10, 1), B: t(10, 2), C: t(10, 3), D: t(10, 4) },
    memoria: { resumen: t(300, 60), cuencas: t(300, 180), puntos: t(300, 70), riesgo: t(300, 65) },
    noticias: { resumen: t(50, 10), cuencas: t(60, 50), distritos: t(60, 6) },
    boletin: { mapa: t(40, 10), mosaico: t(40, 12) },
    sitio: { A: t(20, 8), B: t(20, 9) },
  };
  const experiments = Object.fromEntries(Object.entries(EXPERIMENTS).map(([x, vs]) => [x, { variants: vs, totals: totals[x], decision: decide(vs, totals[x]) }]));
  const out = String(statsHtml({ available: true, days: 30, decideDays: 60, since: '2026-09-29', totals: totals.mapa, experiments }));
  assert.equal((out.match(/<table/g) || []).length, 5);
  assert.match(out, /Versión de todo el sitio/);
  assert.match(out, /Abrieron otra pestaña/);
  assert.match(out, /Gana «cuencas»/);
  assert.match(out, /Detalle: cuencas <span class="chip chip-ok">Ganadora<\/span>/);
  assert.match(out, /60 %<div class="muted small">54–65 %<\/div>/);  // 180 de 300, con su intervalo de Wilson
  assert.match(out, /faltan en «A», 10; «B», 10; «C», 10; «D», 10/);
  assert.match(out, /faltan en «resumen», 50; «cuencas», 60; «distritos», 60\)/);
  // Un reparto desparejo (SRM) se dice, y no deja ganar: χ² = (3·50² + 150²) / 950 = 31,58.
  const skew = { mapa: { totals: totals.mapa, decision: decide(EXPERIMENTS.mapa, { A: t(1000, 600), B: t(800, 100), C: t(1000, 100), D: t(1000, 100) }) } };
  const sk = String(statsHtml({ available: true, days: 60, decideDays: 60, since: '2026-09-29', experiments: skew }));
  assert.match(sk, /no se reparten como el sorteo parejo \(χ² = 31\.6/);
  assert.doesNotMatch(sk, /Gana «A»/);
  assert.match(out, /\(no con el periodo elegido\)/);
  assert.match(String(statsHtml(null)), /No se pudo leer la analítica/);
});

// Noviembre de 2026: los avisos verdes (PAGER verde, «no genera tsunami») contaban como «sin nivel», y todo aviso sin
// nivel decía lo mismo («La fuente no asigna nivel»), fuera un reporte, un boletín de varios niveles o un nivel que el
// observatorio no pudo leer.
const GREEN = { ...AVISO, kind: 'reporte', title: 'Sismo', severity: { scale: 'usgs-pager', rank: 0, label: 'PAGER verde', scaleLabel: 'USGS' } };
const NONE = { ...AVISO, kind: 'reporte', title: 'Vientos fuertes', severity: null,
  levelStatus: { code: 'no-aplica', label: 'Reporte, sin nivel', why: 'es un reporte de un hecho ocurrido', loud: false } };
const UNREAD = { ...AVISO, title: 'SENAMHI · peligro extrema', severity: null,
  levelStatus: { code: 'no-leido', label: 'Nivel no leído', why: 'la fuente asigna niveles', loud: true } };

it('verde no es «sin nivel»: cada uno tiene su filtro', () => {
  const [r, g, n] = prepare({ groups: [{ id: 'alertas', items: [GREEN, NONE, RATED] }] }, NOW).alerts
    .sort((a, b) => a.title.localeCompare(b.title));
  assert.deepEqual([nivelKey(r), nivelKey(g), nivelKey(n)], ['3', '0', 'sin']);
  assert.equal(matches(g, { nivel: 'sin' }), false);
  assert.equal(matches(g, { nivel: '0' }), true);
  assert.equal(matches(n, { nivel: 'sin' }), true);
});

it('un aviso sin nivel dice por qué, y un nivel no leído se distingue', () => {
  const none = String(itemBadges(NONE, NOW));
  assert.match(none, /class="lvl lvl-un lvl-s" title="es un reporte de un hecho ocurrido">Reporte, sin nivel</);
  const unread = String(itemBadges(UNREAD, NOW));
  assert.match(unread, /class="lvl lvl-err lvl-s"[^>]*>Nivel no leído</);
  // Una publicación anterior, sin levelStatus, sigue mostrando «Sin nivel».
  assert.match(String(itemBadges({ ...NONE, levelStatus: undefined }, NOW)), />Sin nivel</);
});

it('dos fuentes con otro nivel para el mismo aviso: se ve el del PDF y se marca la diferencia', () => {
  const out = String(itemBadges({ ...RATED, levelConflict: { label: 'Umbral amarillo', basis: 'capa del SENAMHI' } }, NOW));
  assert.match(out, /lvl-conflict[^>]*title="SENAMHI · otra fuente: Umbral amarillo \(capa del SENAMHI\)">.*Rojo ≠/);
});

it('un nivel leído por aproximación se marca «≈» y dice qué escribió la fuente', () => {
  const out = String(itemBadges({ ...RATED, severity: { ...RATED.severity, approx: 'amarrillo' } }, NOW));
  assert.match(out, /title="SENAMHI · lectura aproximada: la fuente escribió «amarrillo»">.*Rojo ≈</);
  assert.doesNotMatch(String(itemBadges(RATED, NOW)), /≈/);
});

it('un aviso por zonas pinta cada departamento con el nivel más alto de sus distritos y lo desglosa', async () => {
  const { depState, rankIn, nivelKey, zoneBreakdown, mergedZones } = await import('../../../public/assets/js/alertmap.js');
  const { zoneLevels, byUnit, rankAt, breakdown } = await import('../../../public/assets/js/lib/zones.js');
  const NOW = Date.parse('2026-12-18T20:00:00Z');
  const zones = [{ until: '2026-12-19T04:59:59Z', levels: { 3: ['200101'], 2: ['120601'], 1: ['120101', '120102', '050401'] } },
    { until: '2026-12-20T04:59:59Z', levels: { 1: ['200101', '1201', '120601'], 7: ['150101'] } }];
  const it_ = { ...AVISO, id: 'z', title: 'Aviso N° 522', valid: { from: '2026-12-18T05:00:00Z', until: '2026-12-20T04:59:59Z' },
    severity: { rank: 3, label: 'Nivel 4', scaleLabel: 'SENAMHI' }, geo: { places: [{ code: '15', confidence: 1 }] }, detail: { zones } };
  const lv = zoneLevels(it_, NOW);
  assert.deepEqual([...lv].sort(), [['050401', 1], ['120101', 1], ['120102', 1], ['120601', 2], ['200101', 3]]);
  assert.deepEqual([...byUnit(lv, 2)].sort(), [['05', 1], ['12', 2], ['20', 3]]);
  assert.equal(rankAt(lv, '1201'), 1);
  assert.equal(rankAt(lv, '15'), 0);
  // Al día siguiente el rojo ya pasó: Piura baja a amarillo.
  assert.equal(rankAt(zoneLevels(it_, Date.parse('2026-12-19T12:00:00Z')), '20'), 1);

  const { alerts } = prepare({ groups: [{ id: 'alertas', items: [it_] }] }, NOW);
  const [a] = alerts;
  assert.deepEqual(a.deps, ['05', '12', '20'], 'las zonas mandan sobre los lugares del texto (Lima)');
  assert.deepEqual(['05', '12', '20'].map((d) => depState([a], d).cls), ['r1', 'r2', 'r3']);
  assert.equal(depState([a]).cls, 'r3');           // sin lugar: el nivel del aviso
  assert.equal(rankIn(a, '120101'), 1);
  // Sin nivel propio (boletín de varios niveles) filtra por su zona más alta y se pinta por zonas, no gris.
  const multi = { ...a, sev: null, status: { code: 'multinivel', label: 'Varios niveles' } };
  assert.equal(nivelKey(multi), '3');
  assert.equal(depState([multi], '12').cls, 'r2');
  assert.equal(nivelKey({ ...multi, zones: new Map() }), 'sin');

  const rows = breakdown(mergedZones([a]), '12');
  assert.deepEqual(rows.map((p) => [p.code, p.rank, p.districts.map((d) => d.code)]), [['1206', 2, ['120601']], ['1201', 1, ['120101', '120102']]]);
  // Al pasar el puntero, una fila por nivel (con una por provincia el cuadro medía hasta 970 px en una pantalla de 768);
  // elegido, una por provincia, con cuántos de sus distritos tienen cada nivel.
  const hover = String(zoneBreakdown([a], '12'));
  assert.match(hover, /lvl-r2[^>]*>Naranja<\/span> ubigeo 1206<\/li><li>[^]*lvl-r1[^>]*>Amarillo<\/span> ubigeo 1201<\/li>/);
  assert.doesNotMatch(hover, /<details/);
  const open = String(zoneBreakdown([a], '12', { open: true }));
  assert.equal((open.match(/<details\b/g) || []).length, 2);
  assert.match(open, /lvl-r2[^>]*>Naranja<\/span> ubigeo 1206 <span class="muted small">1 distrito: 1 naranja/);
  assert.match(open, /5 % de su superficie/);
  assert.equal(String(zoneBreakdown([a], '15')), '');
  assert.equal(String(zoneBreakdown([{ ...a, phase: 'vencida' }], '12')), '', 'lo vencido no se desglosa');
  // Un aviso vencido (o cancelado) no pinta por zonas aunque sus zonas digan otra cosa: vuelve a sus lugares.
  const [gone] = prepare({ groups: [{ id: 'alertas', items: [{ ...it_, aviso: { num: 522, cancelled: true } }] }] }, NOW).alerts;
  assert.equal(gone.zones.size, 0);
  assert.deepEqual(gone.deps, ['15']);
});

it('un distrito con quebradas amarillas dentro de una zona roja se dibuja rojo', async () => {
  const { detailMarkup } = await import('../../../public/assets/js/alertmap.js');
  const NOW = Date.parse('2026-12-18T20:00:00Z');
  const valid = { from: '2026-12-18T05:00:00Z', until: '2026-12-20T04:59:59Z' };
  const q = { ...AVISO, id: 'q', title: 'Quebradas', valid, severity: { rank: 1, label: 'Nivel 2' }, detail: { areas: [{ code: '240105', n: 3 }] } };
  const z = { ...AVISO, id: 'z', title: 'Lluvias', valid, severity: { rank: 3, label: 'Nivel 4' }, detail: { zones: [{ until: valid.until, levels: { 3: ['240105'] } }] } };
  const { alerts } = prepare({ groups: [{ id: 'alertas', items: [q, z] }] }, NOW);
  const geo = { lonLat: { lon0: -82, lat1: 0, cos: 1, k: 1 } };
  const out = detailMarkup(geo, alerts, { dep: '24' }, { districts: { 240105: { d: 'M0 0Z' } } });
  assert.equal((out.match(/class="amap-area/g) || []).length, 1, 'un solo trazo por distrito');
  assert.match(out, /amap-area s-r3/);
  assert.match(out, /Rojo · Lluvias/);
});

it('el color es el nivel de hoy y las rayas el nivel más alto que viene (Lambayeque naranja hoy, rojo mañana)', async () => {
  const { depState, fillOf, DEFS, zoneBreakdown, rankNow, rankLater } = await import('../../../public/assets/js/alertmap.js');
  const { zoneSplit } = await import('../../../public/assets/js/lib/zones.js');
  // Lima 18-12: el día 18 empezó a las 05:00 UTC y el 19 empieza a las 05:00 UTC del 19.
  const d18 = { from: '2026-12-18T05:00:00Z', until: '2026-12-19T04:59:59Z' };
  const d19 = { from: '2026-12-19T05:00:00Z', until: '2026-12-20T04:59:59Z' };
  const zones = [{ ...d18, levels: { 2: ['140101'], 1: ['140201'] } }, { ...d19, levels: { 3: ['140101'], 1: ['200101'] } }];
  const item = { ...AVISO, id: 'l', title: 'Aviso N° 526', valid: { from: d18.from, until: d19.until }, severity: { rank: 3, label: 'Nivel 4' }, detail: { zones } };
  const at = (now) => prepare({ groups: [{ id: 'alertas', items: [item] }] }, Date.parse(now)).alerts[0];

  // Un segundo antes de la medianoche de Lima: aún es el día 18.
  const night = at('2026-12-19T04:59:58Z');
  assert.deepEqual([...zoneSplit(item, Date.parse('2026-12-19T04:59:58Z')).later].sort(), [['140101', 3], ['200101', 1]]);
  assert.deepEqual(depState([night], '14'), { cls: 'r2', rank: 2, soon: false, later: 3 });
  assert.equal(fillOf(depState([night], '14')), 'url(#amap-up-r2-r3)');
  assert.deepEqual([rankNow(night, '1401'), rankLater(night, '1401')], [2, 3]);
  // Piura: nada hoy, amarillo mañana: rayas sobre gris, como lo solo próximo.
  assert.deepEqual(depState([night], '20'), { cls: 'r1', rank: 1, soon: true, later: 0 });
  assert.equal(fillOf(depState([night], '20')), 'url(#amap-soon-r1)');
  // Mañana sube a la par que lo dicho: ya es rojo, sin rayas.
  const day19 = at('2026-12-19T05:00:00Z');
  assert.deepEqual(depState([day19], '14'), { cls: 'r3', rank: 3, soon: false, later: 0 });
  assert.equal(fillOf(depState([day19], '14')), '');
  // Un nivel que baja no se raya: rojo hoy, amarillo mañana sigue rojo liso.
  const down = { ...item, detail: { zones: [{ ...d18, levels: { 3: ['140101'] } }, { ...d19, levels: { 1: ['140101'] } }] } };
  const [dn] = prepare({ groups: [{ id: 'alertas', items: [down] }] }, Date.parse('2026-12-18T20:00:00Z')).alerts;
  assert.deepEqual(depState([dn], '14'), { cls: 'r3', rank: 3, soon: false, later: 0 });

  // El desglose: la provincia naranja hoy, «luego Rojo»; el distrito de Ferreñafe solo amarillo.
  const hover = String(zoneBreakdown([night], '14'));
  assert.match(hover, /lvl-r2[^>]*>Naranja<\/span> <span class="lvl lvl-r3 lvl-s lvl-up"[^>]*>luego Rojo<\/span> ubigeo 1401/);
  assert.doesNotMatch(hover.split('ubigeo 1401')[1], /luego/);
  assert.match(String(zoneBreakdown([night], '14', { open: true })), /ubigeo 1401 <span class="muted small">1 distrito: 1 naranja<\/span>/, 'la cuenta es la de hoy, como el chip');
  const piura = String(zoneBreakdown([night], '20'));
  assert.match(piura, /lvl-r1 lvl-s lvl-up[^>]*>Amarillo próximo<\/span> ubigeo 2001/);

  // Todo relleno que puede salir existe en las definiciones del mapa.
  const defs = String(DEFS);
  for (const cls of ['un', 'r1', 'r2']) {
    for (const later of [1, 2, 3]) {
      const n = cls === 'un' ? 0 : Number(cls[1]);
      if (later <= n) continue;
      const id = fillOf({ cls, rank: n, soon: false, later }).slice(5, -1);
      assert.ok(defs.includes(`id="${id}"`), id);
    }
  }
});

it('un aviso sin nivel vigente hoy con uno rojo próximo: gris con rayas rojas; un aviso amarillo con uno rojo próximo: amarillo con rayas', () => {
  const NOW_ = Date.parse('2026-10-21T20:40:00Z');
  const now = { ...AVISO, id: 'n', title: 'Ahora', geo: { places: [{ code: '14', confidence: 1 }] } };
  const soon = { ...now, id: 's', title: 'Mañana', valid: { from: '2026-10-22T05:00:00Z', until: '2026-10-23T04:59:00Z' }, severity: { rank: 3, label: 'Nivel 4' } };
  return import('../../../public/assets/js/alertmap.js').then(({ depState, fillOf }) => {
    const st = (items) => depState(prepare({ groups: [{ id: 'alertas', items }] }, NOW_).alerts, '14');
    assert.deepEqual(st([now, soon]), { cls: 'un', rank: 0, soon: false, later: 3 });
    assert.equal(fillOf(st([now, soon])), 'url(#amap-up-un-r3)');
    const yellow = { ...now, severity: { rank: 1, label: 'Nivel 2' } };
    assert.deepEqual(st([yellow, soon]), { cls: 'r1', rank: 1, soon: false, later: 3 });
    assert.deepEqual(st([soon]), { cls: 'r3', rank: 3, soon: true, later: 0 });
    assert.deepEqual(st([now]), { cls: 'un', rank: 0, soon: false, later: 0 });
  });
});

// El aviso N° 522-2026 del SENAMHI tal como lo publicó el sitio el 20 de diciembre de 2026 (data/feed.json): un aviso
// por zonas, rojo (nivel 4) solo en parte del norte y amarillo u naranja en otros 11 departamentos. Las zonas rojas del
// 20 de diciembre (hora de Lima), leídas a mano en el archivo: 06 Cajamarca, 14 Lambayeque, 20 Piura, 24 Tumbes.
const { sinMapaHoy } = await import('../../../public/assets/js/lib/zones.js');
const { depShapes, peakDeps, highestText, scopeNote, timeline, filterItems } = await import('../../../public/assets/js/alertmap.js');
const fs = await import('node:fs');
const A522 = JSON.parse(fs.readFileSync(new URL('../fixtures/alertas-mapa/aviso-senamhi-522-2026-zonas.json', import.meta.url)));

it('el resumen del mapa nombra solo los departamentos donde el aviso llega a su nivel más alto', () => {
  const now = Date.parse('2026-12-21T01:50:00Z'); // 20:50 del 20 de diciembre en Lima
  const a = prepare({ groups: [{ id: 'alertas', items: [A522] }] }, now).alerts[0];
  assert.equal(a.deps.length, 15); // el aviso toca 15 departamentos
  assert.deepEqual(peakDeps(a), ['06', '14', '20', '24']);
  const txt = String(highestText([a]));
  assert.match(txt, / en Cajamarca, Lambayeque, Piura y Tumbes\./);
  assert.doesNotMatch(txt, /Áncash|Apurímac|y 12 más/);
});

// El mismo aviso real la noche en que aún no era rojo en ninguna parte (18 de diciembre, 23:50 en Lima).
it('«Verde» no lista un aviso naranja o rojo que aún no empieza en un lugar, ni en el filtro ni en la lista de abajo', () => {
  for (const at of ['2026-12-18T04:00:00Z', '2026-12-19T04:50:00Z', '2026-12-21T01:50:00Z']) {
    const { alerts } = prepare({ groups: [{ id: 'alertas', items: [A522] }] }, Date.parse(at));
    const [a] = alerts;
    assert.ok(a.zones.size, at);
    const f = (nivel, dep = '') => ({ dep, fase: '', nivel, edad: '' });
    for (const none of ['0', 'sin']) {
      assert.deepEqual([hasNivel(a, none), matches(a, f(none)), aggregate(alerts, none)], [false, false, {}], at);
      for (const d of a.deps) assert.equal(matches(a, f(none, d)), false, `${at} ${d}`);
      assert.deepEqual(filterItems([A522], f(none), Date.parse(at)), []);
    }
  }
  // El verde de la fuente (nivel 1, sin zonas) sí es «Verde».
  const green = prepare({ groups: [{ id: 'alertas', items: [{ ...RATED, id: 'v', severity: { ...RATED.severity, rank: 0 } }] }] }, NOW).alerts[0];
  assert.deepEqual([hasNivel(green, '0'), hasNivel(green, '3')], [true, false]);
});

// Sintético: naranja hoy en Piura (20) y rojo mañana en Tumbes (24); amarillo los dos días en Amazonas (01).
const RISING = { ...RATED, id: 'sube', institution: 'SENAMHI', severity: { ...RATED.severity, label: 'Nivel 4' }, geo: { places: ['01', '20', '24'].map((code) => ({ code, level: 'departamento', name: code })) },
  detail: { zones: [
    { from: '2026-10-21T05:00:00Z', until: '2026-10-22T04:59:59Z', levels: { 2: ['200101'], 1: ['010101'] } },
    { from: '2026-10-22T05:00:00Z', until: '2026-10-23T04:59:59Z', levels: { 3: ['240101'], 1: ['010101'] } }] } };
const text = (h) => String(h).replace(/<[^>]+>/g, '').replace(/\s+/g, ' ').trim();

it('el resumen dice el nivel de hoy donde es hoy, y aparte el más alto que viene', () => {
  const { alerts } = prepare({ groups: [{ id: 'alertas', items: [RISING] }] }, NOW);
  assert.match(text(highestText(alerts)), /^El nivel más alto ahora: Naranja de SENAMHI en Piura\. Más alto en los próximos días: Nivel 4 de SENAMHI en Tumbes\.$/);
  // Con un departamento elegido, los suyos.
  assert.match(text(highestText(alerts, '01')), /^El nivel más alto ahora: Amarillo de SENAMHI en Amazonas\.$/);
  assert.match(text(highestText(alerts, '24')), /^El nivel más alto en los próximos días: Nivel 4 de SENAMHI en Tumbes\.$/);
  // Uno que ya venció no es el más alto de ahora.
  assert.equal(text(highestText(prepare({ groups: [{ id: 'alertas', items: [RISING] }] }, NOW + 9 * 864e5).alerts)), '');
});

it('en la línea de tiempo una barra roja nombra primero donde el aviso es rojo, y con un departamento elegido lleva su nivel', () => {
  const { alerts } = prepare({ groups: [{ id: 'alertas', items: [RISING] }] }, NOW);
  const row = (dep) => { const h = String(timeline(alerts, { dep, fase: '', nivel: '', edad: '' }, NOW)); return [/tl-lbl">([^<]+)/.exec(h)[1].trim(), /tl-bar b-(\w+)/.exec(h)[1], /data-dep="(\d+)"/.exec(h)[1]]; };
  assert.deepEqual(row(''), ['Tumbes, Piura +1', 'r3', '24']);
  assert.deepEqual(row('01'), ['Amazonas, Tumbes +1', 'r1', '01']);
  // Uno que el SENAMHI cerró no llega hasta el fin que tenía; uno que venció, sí.
  const bars = (more, now = NOW) => (String(timeline(prepare({ groups: [{ id: 'alertas', items: [{ ...RISING, ...more }] }] }, now).alerts, { dep: '', fase: '', nivel: '', edad: '' }, now)).match(/tl-bar /g) || []).length;
  assert.deepEqual([bars({}), bars({ aviso: { num: 5, replaced: true } }), bars({ aviso: { num: 5, cancelled: true } })], [1, 0, 0]);
  assert.equal(bars({}, Date.parse(RISING.valid.until) + 36e5), 1);
});

// Sintético: amarillo hoy en Lima (15) y rojo mañana; naranja los dos días en Piura (20).
const LIMA_SUBE = { ...RISING, id: 'lima', geo: { places: ['15', '20'].map((code) => ({ code, level: 'departamento', name: code })) }, detail: { zones: [
  { from: '2026-10-21T05:00:00Z', until: '2026-10-22T04:59:59Z', levels: { 1: ['150101'], 2: ['200101'] } },
  { from: '2026-10-22T05:00:00Z', until: '2026-10-23T04:59:59Z', levels: { 3: ['150101'], 2: ['200101'] } }] } };

it('«Rojo» con «Vigentes ahora» mira el nivel de hoy, y con «Próximas», el que viene', () => {
  const { alerts } = prepare({ groups: [{ id: 'alertas', items: [LIMA_SUBE] }] }, NOW), [a] = alerts;
  const f = (nivel, fase, dep = '') => ({ dep, fase, nivel, edad: '' });
  const deps = (nivel, fase) => Object.keys(aggregate(alerts, nivel, fase)).sort();
  assert.equal(a.phase, 'vigente');
  assert.deepEqual([matches(a, f('3', 'ahora')), matches(a, f('3', 'proxima')), matches(a, f('3', ''))], [false, true, true]);
  assert.deepEqual([matches(a, f('2', 'ahora')), matches(a, f('2', 'proxima')), matches(a, f('', 'proxima'))], [true, false, false]);
  assert.deepEqual([matches(a, f('3', 'proxima', '15')), matches(a, f('3', 'proxima', '20'))], [true, false]);
  assert.deepEqual([deps('3', 'ahora'), deps('3', 'proxima'), deps('1', 'ahora')], [[], ['15'], ['15']]);
  // Al contar los botones de «Cuándo» sin mirar el elegido, y los de nivel sin mirar el suyo.
  assert.equal(matches(a, f('3', 'ahora'), { ignore: ['fase'] }), true);
  assert.equal(matches(a, f('3', 'proxima'), { ignore: ['nivel'] }), false);
});

it('con un filtro, un departamento que no lo cumple no se anuncia «sin avisos»', () => {
  const { alerts } = prepare({ groups: [{ id: 'alertas', items: [LIMA_SUBE] }] }, NOW);
  const geo = { ...GEO, departments: [{ code: '15', d: 'M0 0', cx: 0, cy: 0 }, { code: '20', d: 'M1 1', cx: 1, cy: 1 }] };
  const says = (f, dep) => new RegExp(`data-dep="${dep}"[^>]*aria-label="([^"]+)"`).exec(String(depShapes(geo, aggregate(alerts, f.nivel, f.fase), f)))[1];
  assert.equal(says({ dep: '', fase: '', nivel: '3', edad: '' }, '20'), 'Piura: sin avisos con este filtro');
  assert.match(says({ dep: '', fase: '', nivel: '', edad: '' }, '20'), /Nivel naranja hoy/i);
});

it('al pasar la medianoche el mapa por distritos no conserva los de ayer', () => {
  const item = { ...RISING, id: 'medianoche' };
  const at = (iso) => [...alertDistricts(prepare({ groups: [{ id: 'alertas', items: [item] }] }, Date.parse(iso)).alerts[0], GEO2, CODES).keys()].sort();
  assert.deepEqual([at('2026-10-21T20:40:00Z'), at('2026-10-22T05:00:30Z')], [['010101', '200101', '240101'], ['010101', '240101']]);
});

it('un aviso rojo solo ayer lleva hoy el nivel que le queda, y no «Rojo · Vigente»', () => {
  const dia = (d, levels) => ({ from: `2026-10-${d}T05:00:00Z`, until: `2026-10-${d + 1}T04:59:59Z`, levels });
  const it_ = { ...RISING, severity: { ...RATED.severity, rank: 3, label: 'Nivel 4' }, detail: { zones: [dia(20, { 3: ['240101'] }), dia(21, { 1: ['010101'] }), dia(22, { 2: ['200101'] })] } };
  assert.deepEqual([sinMapaHoy(it_, NOW).severity.rank, sinMapaHoy(it_, NOW).severity.label], [2, 'Naranja']);
  assert.equal(sinMapaHoy(it_, NOW - 864e5), it_); // el 20 sigue en rojo
  // Si la institución da un nivel que sus mapas nunca dieron, ese queda: no era el de un día que pasó.
  const more = { ...it_, detail: { zones: [dia(20, { 2: ['240101'] }), dia(21, { 1: ['010101'] })] } };
  assert.equal(sinMapaHoy(more, NOW), more);
  assert.doesNotMatch(String(itemBadges(it_, NOW)), /Nivel 4|Rojo/);
});

it('el cuadro de un departamento muestra primero el aviso que le da el color', () => {
  const item = (id, zones) => ({ ...RISING, id, title: `Aviso ${id}`, detail: { zones: [{ ...RISING.detail.zones[0], levels: zones }] } });
  const plain = { ...RATED, id: 'aqui', title: 'Aviso aqui', severity: { ...RATED.severity, rank: 2, label: 'Naranja' }, geo: { places: [{ code: '01', level: 'departamento', name: 'Amazonas' }] } };
  const lejos = ['a', 'b', 'c'].map((id) => item(id, { 3: ['240101'], 1: ['010101'] }));
  const { alerts } = prepare({ groups: [{ id: 'alertas', items: [...lejos, plain] }] }, NOW);
  const shown = [...String(tipHtml('Amazonas', alerts, { code: '01' })).matchAll(/amap-tip-t">([^<]+)/g)].map((m) => m[1].trim());
  assert.equal(shown[0], 'Aviso aqui');
});

it('un aviso próximo se resume por el nivel más alto que viene', () => {
  const now = Date.parse('2026-12-18T04:00:00Z'); // antes de que empiece: todo es «lo que viene»
  const a = prepare({ groups: [{ id: 'alertas', items: [A522] }] }, now).alerts[0];
  assert.equal(a.phase, 'proxima');
  assert.deepEqual(peakDeps(a), ['06', '14', '20', '24']);
  // Sin zonas, todos los departamentos del aviso tienen su nivel.
  const plain = { ...a, zones: new Map(), zonesNow: new Map(), zonesLater: new Map(), deps: ['15', '11'] };
  assert.deepEqual(peakDeps(plain), ['15', '11']);
});

it('bajo el resumen: hace cuánto se revisaron las fuentes y que el mapa cuenta más peligros que el Boletín', () => {
  const gen = '2026-12-20T10:36:50Z'; // 05:36 en Lima
  const late = String(scopeNote(gen, Date.parse('2026-12-21T01:50:00Z'))); // 20:50 en Lima: 15,2 h después
  assert.match(late, /<strong class="amap-old">Fuentes revisadas hace 15 h<\/strong>/);
  assert.match(late, /05:36/);
  assert.match(late, /href="#\/boletin">Boletín<\/a> cuenta solo lluvias, huaicos, inundaciones y oleaje/);
  // A las 3 h no se resalta (12 h es el borde: 12 h exactas tampoco).
  assert.match(String(scopeNote(gen, Date.parse(gen) + 3 * 36e5)), /<strong>Fuentes revisadas hace 3 h<\/strong>/);
  assert.doesNotMatch(String(scopeNote(gen, Date.parse(gen) + 12 * 36e5)), /amap-old/);
  assert.match(String(scopeNote(gen, Date.parse(gen) + 12 * 36e5 + 1000)), /amap-old/);
  assert.doesNotMatch(String(scopeNote(null)), /revisadas/);
});

// Los avisos de calor N° 525 a 527-2026 del 20-12-2026 llegaron dos veces, por el SENAMHI y por el COEN del INDECI:
// el mapa los contaba dos veces y nombraba solo los lugares de cada copia. Ahora cuenta uno por aviso, con los
// departamentos que nombra cualquiera de las dos.
it('el mapa de alertas cuenta una vez el aviso del SENAMHI y su copia del INDECI, con los lugares de las dos', async () => {
  const { readFile } = await import('node:fs/promises');
  const items = JSON.parse(await readFile(new URL('../fixtures/alertas-mapa/avisos-calor-senamhi-indeci-2026-12-20.json', import.meta.url), 'utf8'));
  const place = (code) => ({ code, level: 'departamento', confidence: 0.9, method: 'texto' });
  const withPlaces = items.map((it) => ({ ...it, zones: undefined,
    geo: { places: [place(it.institution === 'SENAMHI' ? '20' : '14')] } }));
  const now = Date.parse('2026-12-21T01:50:00Z');
  const m = prepare({ groups: [{ id: 'alertas', items: withPlaces }] }, now);
  assert.equal(m.alerts.length, 3);
  assert.ok(m.alerts.every((a) => a.inst === 'SENAMHI' && [...a.deps].sort().join() === '14,20'), JSON.stringify(m.alerts.map((a) => [a.inst, a.deps])));
});

// Los tres avisos rojos del 24-12-2026, como salieron en data/feed.json. El hidrológico N° 1956 solo toca Piura y es el más
// nuevo: la frase decía «Umbral rojo de SENAMHI en Piura» con otros cuatro departamentos en rojo por el N° 533.
const ROJOS = JSON.parse(fs.readFileSync(new URL('../fixtures/alertas-mapa/avisos-rojos-2026-12-24.json', import.meta.url)));
const rojos = () => prepare({ groups: [{ id: 'alertas', items: ROJOS }] }, Date.parse('2026-12-24T18:00:00Z')).alerts;

it('el nivel más alto nombra los departamentos de todos los avisos que lo tienen', () => {
  assert.equal(text(highestText(rojos())), 'El nivel más alto ahora: Rojo de SENAMHI en Cajamarca, La Libertad, Lambayeque y 2 más; Umbral rojo de SENAMHI en Piura.');
  assert.equal(text(highestText(rojos().filter((a) => a.title.includes('1956')))), 'El nivel más alto ahora: Umbral rojo de SENAMHI en Piura.');
});

// Con todo en una sola frase, una alarma de tsunami sin departamento se leía «Rojo de DHN y SENAMHI en Cusco», y cada
// institución se quedaba con los departamentos de la otra (revisión del 28-12-2026).
describe('en el nivel más alto, cada institución con sus departamentos', () => {
  const rojo = (inst, deps, label = 'Rojo') => ({ inst, deps, date: '2026-12-28T00:00:00Z', phase: 'vigente', sev: { rank: 3, label, scaleLabel: label } });
  const alarma = rojo('DHN', [], 'Alarma de tsunami');
  const dice = (avisos, dep) => text(highestText(avisos, dep)).replace('El nivel más alto ahora: ', '');

  it('la que no dice departamento va primero y no se queda con el de otra', () => {
    assert.equal(dice([rojo('SENAMHI', ['08']), alarma]), 'Alarma de tsunami de DHN (sin departamento en su fuente); Rojo de SENAMHI en Cusco.');
    assert.equal(dice([alarma]), 'Alarma de tsunami de DHN.');
    // Y si la misma institución tiene otro aviso con departamento, el nacional tampoco se queda con él.
    assert.equal(dice([rojo('DHN', ['23']), rojo('DHN', [])]), 'Rojo de DHN (sin departamento en su fuente); Rojo de DHN en Tacna.');
  });

  it('dos instituciones en departamentos distintos no se mezclan, y en los mismos se nombran juntas', () => {
    assert.equal(dice([rojo('SENAMHI', ['20']), rojo('COEN', ['08'])]), 'Rojo de SENAMHI en Piura; Rojo de COEN en Cusco.');
    assert.equal(dice([rojo('SENAMHI', ['08', '20']), rojo('COEN', ['20', '08'])]), 'Rojo de SENAMHI y COEN en Cusco y Piura.');
    assert.equal(dice([rojo('SENAMHI', ['08']), rojo('SENAMHI', ['20'])]), 'Rojo de SENAMHI en Cusco y Piura.');
  });

  it('con un departamento elegido, solo ese', () => {
    assert.equal(dice([rojo('SENAMHI', ['08', '20']), rojo('COEN', ['08'])], '08'), 'Rojo de SENAMHI y COEN en Cusco.');
  });
});

it('la lista de departamentos dice cómo está ordenada y cuántos no entraron', async () => {
  const { depRanking } = await import('../../../public/assets/js/alertmap.js');
  const f = { dep: '', fase: '', nivel: '', edad: '' }, lista = (tope) => String(depRanking(rojos(), f, tope));
  assert.equal(lista(10).match(/data-dep=/g).length, 10);
  assert.match(text(lista(10)), /^Departamentos, por su nivel más alto .*Son los 10 primeros de 19\. Todos están en «Ver el mapa como lista»\.$/);
  // Los cinco rojos van antes que cualquier otro.
  assert.deepEqual([...lista(10).matchAll(/data-dep="(\d\d)"/g)].slice(0, 5).map((x) => x[1]).sort(), ['06', '13', '14', '20', '24']);
  assert.doesNotMatch(lista(19), /primeros de/);
});
