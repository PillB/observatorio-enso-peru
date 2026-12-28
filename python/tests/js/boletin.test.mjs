// La pestaña Boletín (public/assets/js/boletin.js): qué momento de la edición se muestra a cada hora, y el nivel y el
// plazo que se escriben de cada departamento. Datos sintéticos; con los avisos reales: tests/test_nivel_del_lugar.py.
import test from 'node:test';
import assert from 'node:assert/strict';

globalThis.localStorage ||= { getItem: () => null, setItem() {}, removeItem() {} };
globalThis.location ||= { hash: '', pathname: '/', origin: 'http://x' };
const { expiredSince, alMomento, faltaParaCambio, segWhen, segExpired, evLevel, emptyText, expiredNote, tieNote, joinEs } = await import('../../../public/assets/js/boletin.js');

const T = (h) => Date.parse(`2026-12-${h}Z`);
const seg = (code, rank, position, more = {}) => ({ code, rank, position, now: true, until: null, ...more });
const EDITION = {
  cutoff: '2026-12-25T03:29:00Z', counts: { rojo: 2 }, timeline: ['corte'], summary: 'corte', headline: [], whatsapp: 'w0',
  segments: [seg('06', 3, 1), seg('20', 3, 2), seg('15', 2, 3)],
  moments: [
    { at: '2026-12-25T05:00:00Z', segments: [seg('06', 2, 3), { code: '15', position: 2 }, { code: '20', position: 1 }], counts: { rojo: 1 }, timeline: ['m1'], summary: 'm1', headline: ['h1'], whatsapp: 'w1' },
    { at: '2026-12-26T05:00:00Z', segments: [{ code: '20', rank: 2 }], counts: { rojo: 0 }, timeline: ['m2'], summary: 'm2', headline: ['h2'], whatsapp: 'w2' },
  ],
};

test('antes del primer cambio se ve el corte, y a la hora exacta de cada momento, ese momento', () => {
  assert.equal(alMomento(EDITION, T('25T04:59:59')), EDITION);
  const m1 = alMomento(EDITION, T('25T05:00:00'));
  assert.deepEqual([m1.momentAt, m1.counts.rojo, m1.summary, m1.whatsapp, m1.timeline[0], m1.headline[0]], ['2026-12-25T05:00:00Z', 1, 'm1', 'w1', 'm1', 'h1']);
  // En el orden de criticidad de ese momento, y con lo que no cambió tal como estaba.
  assert.deepEqual(m1.segments.map((s) => [s.code, s.rank]), [['20', 3], ['15', 2], ['06', 2]]);
  assert.equal(m1.cutoff, EDITION.cutoff);
});

test('cada momento parte del corte y no del momento anterior', () => {
  const m2 = alMomento(EDITION, T('28T00:00:00'));
  assert.equal(m2.whatsapp, 'w2');
  assert.deepEqual(m2.segments.map((s) => [s.code, s.rank]), [['06', 3], ['20', 2], ['15', 2]]);
  assert.equal(EDITION.segments[1].rank, 3, 'la edición no se cambia');
});

test('una edición de antes, sin momentos, se ve como está', () => {
  const old = { ...EDITION, moments: undefined };
  assert.equal(alMomento(old, T('28T00:00:00')), old);
  assert.equal(faltaParaCambio(old, T('25T03:30:00')), null);
});

test('cuánto falta para el próximo cambio', () => {
  assert.equal(faltaParaCambio(EDITION, T('25T04:00:00')), 36e5);
  assert.equal(faltaParaCambio(EDITION, T('25T05:00:00')), 24 * 36e5);
  assert.equal(faltaParaCambio(EDITION, T('26T05:00:00')), null);
});

test('un departamento cuyo último aviso terminó dice que venció, o que la fuente no dio nada nuevo', () => {
  const now = T('27T00:00:00');
  const ended = seg('20', 3, 1, { until: '2026-12-26T04:59:59Z', ended: '2026-12-26T05:00:00Z' });
  assert.ok(segExpired(ended, now));
  assert.match(segWhen(ended, now), /^Venció /);
  assert.equal(segWhen({ ...ended, until: null }, now), 'Sin dato nuevo de la fuente');
  assert.equal(segWhen(seg('20', 3, 1), now), 'Ahora');
  assert.ok(!segExpired(seg('20', 3, 1), now));
  assert.equal(segWhen(seg('20', -1, 1, { ended: ended.ended }), now), '—');
});

test('lo que sigue cuando termina el nivel de hoy se dice, y la tabla vacía por un filtro no dice que no hay avisos', () => {
  const now = T('25T04:00:00'), until = '2026-12-25T04:59:59Z';
  assert.match(segWhen(seg('20', 3, 1, { until, rankThen: 2, labelThen: 'Naranja' }), now), /^Ahora, hasta .*23:59; después, naranja$/);
  assert.match(segWhen(seg('20', 3, 1, { until, rankThen: 3, labelThen: 'Rojo' }), now), /; después, otra vez rojo$/);
  assert.match(segWhen(seg('20', 3, 1, { until }), now), /23:59$/);
  assert.match(emptyText({ level: 'rojo' }), /ahora el nivel elegido/);
  assert.match(emptyText({ level: null }), /Ningún departamento tiene avisos oficiales/);
});

test('la tabla vacía no dice que no hay avisos si de uno no se pudo leer el lugar, y la nota se va cuando termina', () => {
  const unplaced = 'Hay un aviso rojo del SENAMHI: lluvias intensas en departamentos que no se pudieron leer.';
  const doc = { segments: [], unplaced, moments: [{ at: '2026-12-26T05:00:00Z', unplaced: '' }] };
  assert.equal(emptyText({ level: null }, alMomento(doc, T('26T04:00:00'))), unplaced);
  assert.match(emptyText({ level: null }, alMomento(doc, T('26T06:00:00'))), /Ningún departamento tiene avisos oficiales/);
  assert.match(emptyText({ level: 'rojo' }, doc), /ahora el nivel elegido/);
});

test('en la fila de un departamento cada aviso lleva el nivel que tiene allí', () => {
  const e = { key: 'a', rank: 3, level: 'Nivel 4' };
  const at = (rank) => evLevel({ events: ['z', 'a'], eventRanks: [3, rank] }, e);
  assert.deepEqual(at(1), { rank: 1, label: 'Amarillo' });
  assert.deepEqual(at(3), { rank: 3, label: 'Nivel 4' });
  assert.deepEqual(at(0), { rank: 0, label: 'Sin nivel' });
  // Una edición de antes no trae los niveles por departamento.
  assert.deepEqual(evLevel({ events: ['a'] }, e), { rank: 3, label: 'Nivel 4' });
  assert.deepEqual(evLevel({ events: ['a'] }, { key: 'a', rank: 0, level: null }), { rank: 0, label: 'Sin nivel' });
});

test('el recuadro de vencidos no dice que otros avisos siguen cuando ya terminaron todos', () => {
  const at = (...segments) => String(expiredNote(2, { momentAt: '2026-12-26T05:00:00Z', segments }));
  assert.match(at(seg('20', 3, 1), seg('15', 2, 2, { ended: '2026-12-26T05:00:00Z' })), /ya son los de los avisos que siguen/);
  assert.match(at(seg('20', 3, 1, { ended: '2026-12-26T05:00:00Z' }), seg('01', -1, 2)), /vencieron \(se ven más claros\)/);
  assert.match(String(expiredNote(1, EDITION)), /1 aviso de esta edición ya venció \(se ven más claros\)/);
  assert.equal(expiredNote(0, EDITION), '');
});

test('la nota de empate cuenta solo los departamentos con avisos que siguen', () => {
  const st = { all: false, level: null };
  const many = (n, more = {}) => Array.from({ length: n }, (_, i) => seg(String(i), 2, i + 1, more));
  assert.match(String(tieNote({ segments: many(12) }, st)), /Hay 12 departamentos en naranja: aquí van 10/);
  assert.equal(tieNote({ segments: [...many(3), ...many(12, { ended: '2026-12-26T05:00:00Z' })] }, st), '');
});

test('«e» ante el sonido i', () => {
  assert.equal(joinEs(['Arequipa', 'Ica']), 'Arequipa e Ica');
  assert.equal(joinEs(['Lima', 'Huánuco', 'Ica']), 'Lima, Huánuco e Ica');
  assert.equal(joinEs(['agua', 'hielo']), 'agua y hielo');
  assert.equal(joinEs(['Ica', 'Lima']), 'Ica y Lima');
  assert.equal(joinEs(['Ica']), 'Ica');
});

test('un aviso cancelado o reemplazado no cuenta como vencido', () => {
  const events = ['vigente', 'cancelado', 'reemplazado'].map((phase) => ({ phase, until: '2026-12-26T04:59:59Z' }));
  assert.deepEqual(expiredSince({ events }, T('27T00:00:00')).map((e) => e.phase), ['vigente']);
});
