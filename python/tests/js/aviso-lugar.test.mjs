// Lo que un aviso dice de un lugar (public/assets/js/lib/aviso-lugar.js): si llega, con qué nivel, hasta cuándo y qué pide.
// Los avisos son sintéticos, con la forma de los publicados el 28-12-2026. Se corre con `node --test` (la lanza
// tests/test_zona.py).
import assert from 'node:assert/strict';
import { it } from 'node:test';

import { POR_SABER, QUE_HACER, desdeCuando, dicho, donde, etiqueta, finDeHoy, levelHere, nombraA, quePide, reach, touches, tramos, vigencia } from '../../../public/assets/js/lib/aviso-lugar.js';
import { titulo } from '../../../public/assets/js/lib/enlaces.js';

const AHORA = Date.parse('2026-12-28T03:00:00Z'); // domingo 27, 22:00 en el Perú
const ROJO = { rank: 3, label: 'Nivel 4' };
/** El aviso de quebradas de nivel 4: nombra departamentos en el título y trae la lista de sus distritos. */
const quebradas = (areas, total = areas.reduce((n, x) => n + x.n, 0)) => ({
  title: `SENAMHI · aviso de activación de quebradas por lluvias, nivel 4: ${total} quebradas en ${areas.length} distritos de Piura y Lambayeque`,
  severity: ROJO, geo: { places: [{ code: '20', name: 'Piura' }, { code: '14', name: 'Lambayeque' }] }, detail: { areas },
});
const OLMOS = { code: '140308', name: 'Olmos', n: 30 }, HUARMACA = { code: '200304', name: 'Huarmaca', n: 12 };

it('un aviso con lista de distritos da su nivel solo a los de la lista', () => {
  const a = quebradas([OLMOS, HUARMACA]);
  assert.equal(donde(a, '140308', AHORA), 'aqui');
  assert.equal(donde(a, '1403', AHORA), 'aqui'); // su provincia y su departamento lo tienen adentro
  assert.equal(donde(a, '14', AHORA), 'aqui');
  // Chiclayo salía con «Nivel 4», su único rojo, por un aviso que no la nombra.
  assert.equal(donde(a, '140101', AHORA), 'otra');
  assert.ok(!touches(a, '140101', AHORA));
  assert.equal(donde(a, '150101', AHORA), ''); // Lima no está en el aviso
});

it('si a la lista le faltan filas no se descarta ningún distrito del departamento: no se sabe', () => {
  const a = quebradas([OLMOS, HUARMACA], 1194);
  assert.equal(donde(a, '140101', AHORA), 'parte');
  assert.equal(donde(a, '140308', AHORA), 'aqui');
  assert.equal(donde(a, '150101', AHORA), '');
  assert.equal(nombraA(a, '140101'), ''); // y no hay un nombre que dar
  // Con justo los que anuncia, la lista está completa; con uno menos, no.
  assert.equal(donde(quebradas([OLMOS, HUARMACA], 42), '140101', AHORA), 'otra');
  assert.equal(donde(quebradas([OLMOS, HUARMACA], 43), '140101', AHORA), 'parte');
});

it('un aviso que nombra un lugar más grande no dice si llega al distrito; el que no nombra ninguno, tampoco', () => {
  const incendios = { title: 'Peligro extremo de incendios', severity: { rank: 3, label: 'Peligro extremo', scale: 'senamhi-fwi' }, geo: { places: [{ code: '15', name: 'Lima' }, { code: '1301', name: 'Trujillo' }] } };
  assert.equal(donde(incendios, '150101', AHORA), 'parte');
  assert.equal(nombraA(incendios, '150101'), 'el departamento de Lima');
  assert.equal(nombraA(incendios, '130101'), 'la provincia de Trujillo');
  assert.equal(donde(incendios, '15', AHORA), 'aqui');
  assert.equal(donde(incendios, '1302', AHORA), 'otra');
  assert.ok(touches(incendios, '150101', AHORA)); // puede llegar: se muestra
  for (const geo of [undefined, { places: [] }, { places: [{ name: 'el litoral' }] }]) assert.equal(donde({ geo }, '150101', AHORA), 'sin-lugar');
});

/** Un aviso del SENAMHI por zonas: Castilla va de naranja a rojo; Sullana, solo mañana; Paita, hoy y el miércoles. */
const dia = (d, levels) => ({ from: `2026-12-${d}T05:00:00Z`, until: `2026-12-${d + 1}T04:59:00Z`, levels });
const zonas = { severity: { rank: 3, label: 'Rojo' }, valid: { from: '2026-12-27T05:00:00Z', until: '2026-12-31T04:59:00Z' },
  detail: { zones: [dia(27, { 2: ['200104', '200501'] }), dia(28, { 3: ['200104'], 1: ['200601'] }), dia(29, { 3: ['200104'], 2: ['200601'] }), dia(30, { 2: ['200501'] })] } };

it('cada distrito tiene su propio plazo, no el del aviso entero', () => {
  assert.equal(vigencia(zonas, '200104', AHORA), 'hasta hoy domingo 27, 23:59; después Rojo hasta el martes 29, 23:59');
  // Aún no empieza y cambia de nivel: dice los dos, porque la etiqueta solo trae el más alto.
  assert.equal(vigencia(zonas, '200601', AHORA), 'Amarillo desde mañana lunes 28, 00:00 hasta mañana lunes 28, 23:59; después Naranja hasta el martes 29, 23:59');
  // Se corta y vuelve: «hasta el miércoles» diría que también rige lunes y martes.
  assert.equal(vigencia(zonas, '200501', AHORA), 'hasta hoy domingo 27, 23:59; otra vez, Naranja desde el miércoles 30, 00:00 hasta el miércoles 30, 23:59');
  assert.deepEqual(tramos(zonas, '200104', AHORA).map((t) => [t.rank, t.until]), [[2, '2026-12-28T04:59:00Z'], [3, '2026-12-30T04:59:00Z']]);
  for (const sinZonas of [{}, { detail: {} }, { detail: { zones: [] } }]) assert.deepEqual(tramos(sinZonas, '200104', AHORA), []);
  assert.equal(finDeHoy(zonas, '200104', AHORA), 'hoy domingo 27, 23:59');
  assert.equal(desdeCuando(zonas, '200104', AHORA), 'mañana lunes 28, 00:00');
  assert.equal(desdeCuando(zonas, '200601', AHORA), 'el martes 29, 00:00'); // el naranja, no el amarillo del lunes
  // Pasada la medianoche, con la página abierta: el rojo ya rige y «hoy» es lunes.
  const lunes = Date.parse('2026-12-28T05:01:00Z');
  assert.equal(vigencia(zonas, '200104', lunes), 'hasta mañana martes 29, 23:59');
  assert.equal(desdeCuando(zonas, '200104', lunes), '');
});

it('todo aviso dice hasta cuándo vale o que su fuente no lo dice', () => {
  const casos = [zonas, { valid: { from: '2026-12-27T05:00:00Z', until: '2026-12-28T18:00:00Z' } }, { valid: { from: '2026-12-29T05:00:00Z', until: '2026-12-30T18:00:00Z' } },
    { date: '2026-12-27T17:00:00Z' }, { date: '2026-12-27T17:00:00Z', valid: { from: '2026-12-27T17:00:00Z' } }, {}];
  assert.deepEqual(casos.map((a) => /hasta (hoy|mañana|el) |no dice hasta cuándo$/.test(vigencia(a, '200104', AHORA))), casos.map(() => true));
  assert.equal(vigencia(casos[1], '200104', AHORA), 'hasta mañana lunes 28, 13:00');
  assert.equal(vigencia(casos[2], '200104', AHORA), 'desde el martes 29, 00:00 hasta el miércoles 30, 13:00');
  assert.equal(vigencia(casos[3], '200104', AHORA), 'publicado hoy domingo 27, 12:00; no dice hasta cuándo');
});

it('lo que un satélite ya detectó no se lee como un aviso vencido', () => {
  const fuego = (until) => ({ valid: { from: '2026-12-25T18:00:00Z', until, observed: true } });
  assert.equal(vigencia(fuego('2026-12-26T18:00:00Z'), '200104', AHORA), 'detectado hasta ayer sábado 26, 13:00');
  assert.equal(vigencia(fuego('2026-12-28T18:00:00Z'), '200104', AHORA), 'hasta mañana lunes 28, 13:00');
  const aviso = { valid: { from: '2026-12-25T18:00:00Z', until: '2026-12-26T18:00:00Z' } };
  assert.equal(vigencia(aviso, '200104', AHORA), 'hasta ayer sábado 26, 13:00'); // uno que venció de verdad no se disfraza
});

it('una hora o menos entre dos tramos es seguido; más, el aviso se corta y vuelve', () => {
  const dos = (from) => ({ severity: { rank: 3 }, detail: { zones: [{ from: '2026-12-27T05:00:00Z', until: '2026-12-28T04:00:00Z', levels: { 1: ['200104'] } }, { from, until: '2026-12-29T04:59:00Z', levels: { 2: ['200104'] } }] } });
  assert.equal(vigencia(dos('2026-12-28T05:00:00Z'), '200104', AHORA), 'hasta hoy domingo 27, 23:00; después Naranja hasta mañana lunes 28, 23:59');
  assert.equal(vigencia(dos('2026-12-28T05:01:00Z'), '200104', AHORA), 'hasta hoy domingo 27, 23:00; otra vez, Naranja desde mañana lunes 28, 00:01 hasta mañana lunes 28, 23:59');
});

it('una hora se dice en el día del Perú y, lejos, con su mes', () => {
  assert.equal(dicho('2026-12-28T04:59:00Z', AHORA), 'hoy domingo 27, 23:59');
  assert.equal(dicho('2026-12-28T05:00:00Z', AHORA), 'mañana lunes 28, 00:00'); // la medianoche no es «24:00»
  assert.equal(dicho('2026-12-26T18:00:00Z', AHORA), 'ayer sábado 26, 13:00');
  assert.equal(dicho('2027-01-02T18:00:00Z', AHORA), 'el sábado 2, 13:00'); // seis días
  assert.equal(dicho('2027-01-03T18:00:00Z', AHORA), 'el 3 de enero de 2027, 13:00'); // siete: «domingo 3» ya no basta
});

it('la etiqueta lleva las palabras de su institución y separa lo de hoy de lo que viene', () => {
  assert.equal(levelHere(zonas, '200104', AHORA).label, 'Naranja aquí, luego Rojo');
  assert.deepEqual([etiqueta(zonas, '200104', AHORA).label, etiqueta(zonas, '200104', AHORA, true).label], ['Naranja aquí', 'Rojo']);
  assert.equal(etiqueta(zonas, '200601', AHORA, true).label, 'Naranja');
  assert.equal(etiqueta({}, '200104', AHORA), null);
  const fuego = { severity: { rank: 3, label: 'Peligro extremo', scale: 'senamhi-fwi' }, detail: { zones: [dia(27, { 3: ['150101'], 1: ['150102'] })] } };
  assert.equal(levelHere(fuego, '150101', AHORA).label, 'Peligro extremo aquí');
  assert.equal(levelHere(fuego, '150102', AHORA).label, 'Amarillo aquí');
});

it('cada nivel dice qué pide, sin mandar a nadie lejos de un río por un incendio', () => {
  for (const rank of [1, 2, 3]) assert.equal(quePide(rank, 'Lluvias'), QUE_HACER.agua[rank]);
  for (const m of ['Huaicos', 'Ríos e inundaciones', 'Oleaje', 'Otros avisos']) assert.match(quePide(3, m), /Aléjese de quebradas/, m);
  for (const m of ['Calor', 'Incendios forestales', 'Viento', 'Sismo', 'Volcán', 'Frío', 'Falta de agua']) {
    assert.doesNotMatch([1, 2, 3].map((r) => quePide(r, m)).join(' '), /quebradas|techos|riberas/, m);
    assert.ok(quePide(3, m).length > 20, m);
  }
  assert.match(quePide(POR_SABER, 'Lluvias'), /puede ser rojo/);
  assert.equal(quePide(0, 'Lluvias'), '');
  assert.equal(reach({ levelStatus: { code: 'no-leido' } }, '20', AHORA), POR_SABER);
  assert.equal(quePide(reach({ levelStatus: { code: 'sin-escala' } }, '20', AHORA), 'Oleaje'), '');
});

it('el título de un aviso lleva a su página y, si no tiene una, se lee igual', (t) => {
  globalThis.document = { baseURI: 'https://enso-peru.pages.dev/' };
  t.after(() => { delete globalThis.document; });
  const de = (it) => String(titulo(it, 'Lluvias en la sierra'));
  assert.match(de({ url: 'https://www.senamhi.gob.pe/aviso/532' }), /^<a href="https:\/\/www\.senamhi\.gob\.pe\/aviso\/532"[^>]*>Lluvias en la sierra<\/a>$/);
  assert.equal(de({ url: 'https://www.senamhi.gob.pe/', urlOf: 'institucion' }), 'Lluvias en la sierra'); // la portada no habla de este aviso
  assert.equal(de({ institution: 'SENAMHI', url: 'https://idesep.senamhi.gob.pe/x?service=wfs' }), 'Lluvias en la sierra'); // ni el archivo de datos
  assert.equal(de({}), 'Lluvias en la sierra');
});
