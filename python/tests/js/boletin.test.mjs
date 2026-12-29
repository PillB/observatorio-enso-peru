// La pestaña Boletín (public/assets/js/boletin.js): qué momento de la edición se muestra a cada hora, y el nivel y el
// plazo que se escriben de cada departamento. Datos sintéticos; con los avisos reales: tests/test_nivel_del_lugar.py.
import test from 'node:test';
import assert from 'node:assert/strict';

globalThis.localStorage ||= { getItem: () => null, setItem() {}, removeItem() {} };
globalThis.location ||= { hash: '', pathname: '/', origin: 'http://x' };
const { expiredSince, alMomento, faltaParaCambio, segWhen, segExpired, evLevel, emptyText, expiredNote, tieNote, segRow, depDetail } = await import('../../../public/assets/js/boletin.js');
const { corta, joinEs } = await import('../../../public/assets/js/lib/lista.js');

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

test('un departamento donde venía un nivel más alto no se da por vencido', () => {
  const s = seg('20', 1, 1, { until: '2026-12-26T05:00:00Z', rankLater: 3, labelLater: 'Rojo', laterSince: '2026-12-26T05:00:00Z', coming: 'llega a rojo desde sáb 26 dic, 00:00' });
  assert.match(segWhen(s, T('25T04:00:00')), /^Ahora, hasta /);
  assert.equal(segWhen(s, T('27T00:00:00')), 'Llega a rojo desde sáb 26 dic, 00:00');
  assert.ok(!segExpired(s, T('27T00:00:00')));
  // Un boletín guardado de antes no trae la frase: no se dice que venció, porque lo que sigue es más alto.
  assert.match(segWhen({ ...s, coming: undefined }, T('27T00:00:00')), /^Ahora, hasta /);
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

// Lista cortada = lista que dice cuántos faltan. El 28-12-2026 la fila de Áncash nombraba 4 de sus 20 provincias unidas con
// «y», y las demás parecían fuera del aviso.
const texto = (h) => String(h).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
const PIURA = seg('20', 3, 1, {
  name: 'Piura', label: 'Rojo', events: [], hazards: ['lluvias', 'huaicos', 'oleaje', 'crecidas', 'inundaciones'], institutions: ['SENAMHI'], reports: 0, scenario: {},
  places: ['Piura', 'Ayabaca', 'Huancabamba', 'Morropón', 'Paita', 'Sullana', 'Talara', 'Sechura'],
});

test('cortar una lista cuenta lo que falta, y uno solo de más se nombra', () => {
  const l = ['A', 'B', 'C', 'D', 'E', 'F'];
  assert.deepEqual(corta(l, 4), { van: ['A', 'B', 'C', 'D'], faltan: 2 });
  assert.deepEqual(corta(l, 5), { van: l, faltan: 0 });
  assert.deepEqual(corta(l, 6), { van: l, faltan: 0 });
  assert.equal(joinEs(l, 4), 'A, B, C, D y 2 más');
  assert.equal(joinEs(l.slice(0, 5), 4), 'A, B, C, D y E');
});

test('la fila del boletín dice cuántas provincias y peligros no nombra, y la tarjeta los nombra todos', () => {
  assert.match(texto(segRow(PIURA, {}, T('25T04:00:00'))), /lluvias · huaicos · oleaje · y 2 más Piura, Ayabaca, Huancabamba, Morropón y 4 más /);
  const tarjeta = texto(depDetail({ segments: [PIURA] }, '20', T('25T04:00:00')));
  assert.match(tarjeta, /Paita, Sullana, Talara y Sechura/);
  assert.match(tarjeta, /Sin emergencias ocurridas en las 72 h anteriores al corte/);
});

test('la tarjeta de un departamento tiene todos sus avisos, los que pasan de cinco detrás de un botón', () => {
  const events = Array.from({ length: 9 }, (_, i) => ({ key: `e${i + 1}`, title: `Aviso ${i + 1}.`, institution: 'SENAMHI', url: 'https://www.senamhi.gob.pe/', rank: 2, valid: PIURA.valid }));
  const [aLaVista, detras] = texto(depDetail({ segments: [{ ...PIURA, events: events.map((e) => e.key) }], events }, '20', T('25T04:00:00'))).split('Ver 4 avisos más');
  assert.deepEqual([aLaVista, detras].map((x) => x.match(/Aviso \d/g).join()), ['Aviso 1,Aviso 2,Aviso 3,Aviso 4,Aviso 5', 'Aviso 6,Aviso 7,Aviso 8,Aviso 9']);
});

test('los reportes de daños que no se ven se cuentan, también los que la edición no trajo', () => {
  const reps = (n) => Array.from({ length: n }, (_, i) => ({ title: `Reporte ${i + 1}`, deps: ['20'] }));
  const dice = (reports, enLaEdicion) => texto(depDetail({ segments: [{ ...PIURA, reports }], reports: reps(enLaEdicion) }, '20', T('25T04:00:00')));
  assert.match(dice(9, 9), /\(INDECI\): 9 Reporte 1 .*Reporte 4 Ver 5 reportes más Reporte 5 .*Reporte 9/);
  assert.doesNotMatch(dice(5, 5), /más/);
  assert.match(dice(9, 6), /Ver 2 reportes más .*Y 3 más en Noticias/);
  // Ninguno llegó, pero los hubo: no puede decir que no hay.
  assert.match(dice(2, 0), /\(INDECI\): 2 .*Y 2 más en Noticias/);
  assert.doesNotMatch(dice(2, 0), /Sin emergencias|Ninguna emergencia/);
});

// Sintético, como los dos huaicos de San Ramón del 26 y el 28 de diciembre.
test('dos reportes con el mismo título dicen de qué día es cada uno, y uno solo no', () => {
  const rep = (title, occurred) => ({ title, deps: ['20'], occurred });
  const t = texto(depDetail({ segments: [{ ...PIURA, reports: 3 }], reports: [rep('Huaico en San Ramón', '2026-12-28T02:00:00Z'), rep('Huaico en San Ramón', '2026-12-26T12:18:00Z'), rep('Otro', '2026-12-25T12:00:00Z')] }, '20', T('28T20:00:00')));
  assert.match(t, /Huaico en San Ramón \(27 de diciembre de 2026\) Huaico en San Ramón \(26 de diciembre de 2026\) Otro(?! \()/);
});

test('los reportes que no son de una emergencia de estas horas van aparte y dicen de qué son', () => {
  const rep = (title, fact, occurred = null) => ({ title, deps: ['20'], fact, occurred });
  const ayer = rep('De ayer', 'reciente', '2026-12-24T01:00:00+00:00'), nov = rep('De noviembre', 'anterior', '2026-11-29T02:00:00+00:00'),
    viene = rep('Quebrada', 'inminente'), sinFecha = rep('Huaico', 'sin-fecha');
  const dice = (n, rs) => texto(depDetail({ segments: [{ ...PIURA, reports: n }], reports: rs }, '20', T('25T04:00:00')));
  assert.match(dice(1, [ayer, nov, viene]), /\(INDECI\): 1 De ayer Otros reportes publicados en esas horas: 2 Quebrada \(peligro inminente: todavía no ocurre\) De noviembre \(ocurrió el 28 de noviembre de 2026\)/);
  assert.match(dice(0, [nov]), /Sin emergencias ocurridas en las 72 h.*Otro reporte publicado en esas horas: 1 De noviembre/);
  // Sin fecha legible puede ser de hoy: no dice que no pasó nada.
  assert.match(dice(0, [nov, sinFecha]), /Ninguna emergencia con fecha en las 72 h.*: 2 Huaico \(no se leyó cuándo ocurrió; puede ser reciente\) De noviembre/);
  assert.doesNotMatch(dice(0, [nov, sinFecha]), /Sin emergencias/);
  assert.doesNotMatch(dice(1, [ayer]), /Otro/);
  assert.match(texto(segRow({ ...PIURA, reports: 0, reportsUndated: 2 }, {}, T('25T04:00:00'))), / 0 \+ 2 sin fecha/);
});

test('la nota de empate nombra, para el papel, los que quedaron fuera de la hoja', () => {
  const st = { all: false, level: null }, con = (n, rank) => Array.from({ length: n }, (_, i) => seg(String(i), rank, i + 1, { name: `Dep${rank}${i + 1}` }));
  const nota = String(tieNote({ segments: [...con(12, 3), ...con(3, 1)] }, st));
  assert.match(nota, /<span class="solo-papel">Dep311 y Dep312\.<\/span>/); // los otros dos en rojo; los amarillos no son del empate
  assert.match(String(tieNote({ segments: [...con(10, 3), ...con(2, 1)] }, st)), /Y 2 departamentos más con avisos.*<span class="solo-papel">Dep11 y Dep12\.<\/span>/);
});

// --- ¿se puede suscribir alguien aquí? -------------------------------------------------------------------------------
// Las respuestas del servicio son las de verdad (functions/_lib/boletin-subs.js); las demás, lo que llega cuando contesta otro.
const { handle } = await import('../../../functions/_lib/boletin-subs.js');
const estado = (env) => () => handle(new Request('https://x.example/api/boletin/estado'), env);
const listo = estado({ GEO_DB: {}, BOLETIN_SECRET: 's'.repeat(32), RESEND_API_KEY: 'k', BOLETIN_FROM: 'a@example.pe' });
const apagado = estado({});
const pagina = (status) => () => new Response('<!doctype html><title>Aviso</title>', { status });
const corte = () => { throw new TypeError('Failed to fetch'); };
let visitas = 0;
/** Una visita que entra tres veces al Boletín: qué se supo cada vez y cuántos pedidos costó. */
async function visita(...respuestas) {
  const antes = globalThis.fetch;
  let pedidos = 0;
  globalThis.ENSO_BACKEND = respuestas.length > 0;
  globalThis.location ??= { protocol: 'http:', hostname: 'localhost' };
  globalThis.fetch = async () => respuestas[Math.min(pedidos++, respuestas.length - 1)]();
  try {
    const { subState } = await import(`../../../public/assets/js/boletin.js?visita=${++visitas}`);
    return [await subState(), await subState(), await subState(), pedidos];
  } finally {
    globalThis.fetch = antes;
    delete globalThis.ENSO_BACKEND;
  }
}

test('un corte de un momento no es «aquí no hay suscripción», y la vez siguiente se vuelve a preguntar', async () => {
  const error = () => Response.json({ ok: false, error: 'Error del servidor.' }, { status: 500 });
  // El 404 y el 405 también: el sitio publicado los da cuando Cloudflare no atiende la API.
  for (const falla of [corte, pagina(503), pagina(429), pagina(200), pagina(404), pagina(405), error]) {
    assert.deepEqual(await visita(falla, listo), ['sin-respuesta', 'abierta', 'abierta', 2]);
  }
});

test('lo que se sabe no se vuelve a preguntar: apagada en este despliegue, o una copia del sitio sin el servicio', async () => {
  assert.deepEqual(await visita(apagado), ['apagada', 'apagada', 'apagada', 1]);
  assert.deepEqual(await visita(), ['sin-servicio', 'sin-servicio', 'sin-servicio', 0]);
});
