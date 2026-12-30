// La franja de avisos de hoy de la portada (public/assets/js/avisos-hoy.js). Se corre con `node --test` (la lanza
// tests/test_avisos_hoy.py).
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { it } from 'node:test';

import { CABEN, dudas, ES_ROJO, franjaHoy, motivoDe, nivelesHoy } from '../../../public/assets/js/avisos-hoy.js';
import { DEP_NAMES } from '../../../public/assets/js/lib/departamentos.js';
import { joinEs } from '../../../public/assets/js/zona.js';

// Aviso real del SENAMHI, como salió en data/feed.json el 20-12-2026. Las zonas rojas de ese día, leídas a mano en el
// archivo: Cajamarca, Lambayeque, Piura y Tumbes; el aviso toca otros 11 departamentos con naranja o amarillo.
const A522 = JSON.parse(fs.readFileSync(new URL('../fixtures/alertas-mapa/aviso-senamhi-522-2026-zonas.json', import.meta.url)));
const NOCHE = Date.parse('2026-12-21T01:50:00Z'); // 20:50 del 20 de diciembre en Lima
const feed = (items, ok = 1, total = 1) => ({ generatedAt: '2026-12-20T22:50:00Z', groups: [{ id: 'alertas', items, sources: Array.from({ length: total }, (_, i) => ({ ok: i < ok })) }] });
// Avisos reales del 24-12-2026, como salieron en data/feed.json: el N° 533 de lluvias (el del SENAMHI y la copia que
// difundió el INDECI, con las mismas zonas) y el hidrológico N° 1956 del río Chira, en curso y sin hora de término. Días
// en rojo, leídos a mano en las zonas: Cajamarca y La Libertad, el 24; Lambayeque, 24 y 25; Piura y Tumbes, 24, 25 y 26.
const [A533, COPIA, CHIRA] = JSON.parse(fs.readFileSync(new URL('../fixtures/alertas-mapa/avisos-rojos-2026-12-24.json', import.meta.url)));
const A533I = { ...COPIA, detail: A533.detail };
// La misma copia si no se le pudo leer el número (sintética): el sitio no sabe que es el mismo aviso.
const SIN_NUMERO = { ...A533I, aviso: undefined, severity: { ...A533I.severity, basis: '' } };
const NAVIDAD = Date.parse('2026-12-25T03:40:00Z'); // 22:40 del 24 de diciembre en Lima
const deNavidad = (items) => ({ ...feed(items), generatedAt: '2026-12-25T03:29:16Z' });
// Boletines reales de la DHN, de la copia guardada de su página, con la forma en que los publica el sitio: los seis del
// sismo de Kamchatka (29-07-2025, 18:24 en Lima) y los dos del de Panamá (9-10-2026).
const DHN = JSON.parse(fs.readFileSync(new URL('../fixtures/alertas-mapa/boletines-dhn-tsunami.json', import.meta.url)));
const deDhn = (iso, ...nums) => { const now = Date.parse(iso); return texto(franjaHoy({ ...feed(DHN.filter((b) => nums.includes(b.url.split('#')[1]))), generatedAt: iso }, now)); };
const texto = (h) => String(h).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();

// Sintético: un aviso de incendios forestales en rojo para Lima, con la forma de los del SENAMHI.
const INCENDIO = { id: 'fwi', kind: 'pronostico', title: 'SENAMHI · peligro extremo de incendios forestales (índice FWI > 97): Lima', institution: 'SENAMHI', hazards: ['incendio'],
  date: '2026-12-20T14:00:00Z', valid: { from: '2026-12-20T05:00:00Z', until: '2026-12-21T04:59:00Z' }, severity: { scale: 'senamhi-fwi', rank: 3, label: 'Peligro extremo' }, geo: { places: [{ code: '15' }] } };

// Sintético: un aviso rojo vigente de ese peligro en esos departamentos.
const rojo = (id, hazards, deps) => ({ ...INCENDIO, id, hazards, title: `Aviso ${id}`, severity: { rank: 3, label: 'Rojo' }, geo: { places: deps.map((code) => ({ code })) } });
const motivos = (items) => Object.fromEntries([...nivelesHoy(feed(items), NOCHE).motivos].map(([m, x]) => [m, x.deps]));

it('cuenta los departamentos en rojo de ahora, no todos los que toca el aviso', () => {
  const n = nivelesHoy(feed([A522]), NOCHE);
  assert.deepEqual(n[3], ['06', '14', '20', '24']);
  assert.equal(n[3].length + n[2].length + n[1].length, 15);
});

it('dice de qué es cada rojo: un incendio forestal en Lima no se lee como lluvias en Lima', () => {
  const t = texto(franjaHoy(feed([A522, INCENDIO]), NOCHE));
  assert.match(t, /^Avisos oficiales en rojo ahora, en zonas de: Lluvias: Cajamarca, Lambayeque, Piura y Tumbes\. Incendios forestales: Lima\./);
  // Con la palabra que usó la institución: el SENAMHI dice «Peligro extremo» y «Nivel 4», no «rojo».
  assert.match(t, /Lluvias , SENAMHI \(Nivel 4\): Cajamarca, Lambayeque, Piura y Tumbes, hasta el domingo 20, 23:59\./);
  assert.match(t, /Incendios forestales , SENAMHI \(Peligro extremo\): Lima, hasta el domingo 20, 23:59\./);
  assert.match(t, /115 \(Defensa Civil\)/);
});

it('el motivo es el de los avisos de ahora, no el de uno que ya venció', () => {
  const lluviaVencida = { ...INCENDIO, id: 'v', title: 'Aviso de lluvias', hazards: ['lluvias'], valid: { from: '2026-12-19T05:00:00Z', until: '2026-12-20T04:59:00Z' } };
  assert.deepEqual(motivos([lluviaVencida, INCENDIO]), { 'Incendios forestales': ['15'] });
});

it('el título solo cuenta si el aviso llegó sin clasificar', () => {
  assert.equal(motivoDe({ hazards: [], title: 'SENAMHI · aviso de precipitaciones para 24 horas, nivel 4: Piura' }), 'Lluvias');
  assert.equal(motivoDe({ hazards: ['emergencia'], title: 'Aviso meteorológico N° 533 del SENAMHI' }), 'Otros avisos');
  assert.equal(motivoDe({ hazards: ['calor'], title: 'Aviso de calor por ausencia de lluvias' }), 'Calor');
  // Título real del 24-12-2026: es de huaicos aunque diga «por lluvias».
  assert.equal(motivoDe({ hazards: ['huaico'], title: 'SENAMHI · aviso de activación de quebradas por lluvias, nivel 4' }), 'Huaicos');
  assert.equal(motivoDe({ hazards: [], title: 'SENAMHI · aviso de activación de quebradas por lluvias, nivel 4' }), 'Huaicos');
});

it('con los avisos reales del 24 de diciembre: cada departamento con el fin de su rojo, no el del aviso', () => {
  const t = texto(franjaHoy(deNavidad([A533, CHIRA]), NAVIDAD));
  assert.match(t, /^Avisos oficiales en rojo ahora, en zonas de: Ríos e inundaciones: Piura\. Lluvias: Cajamarca, La Libertad, Lambayeque, Piura y Tumbes\. Quién/);
  assert.match(t, /Lluvias , SENAMHI: Cajamarca y La Libertad, hasta el jueves 24, 23:59; Lambayeque, hasta el viernes 25, 23:59; Piura y Tumbes, hasta el sábado 26, 23:59\./);
  // El del río no trae término: se dice cuándo se emitió.
  assert.match(t, /Ríos e inundaciones , SENAMHI \(Umbral rojo\): Piura, emitido el jueves 24, 12:00, sin hora de término\./);
  // Al día siguiente ya no nombra a Cajamarca ni a La Libertad.
  assert.match(texto(franjaHoy(deNavidad([A533]), Date.parse('2026-12-25T06:00:00Z'))), /Lluvias: Lambayeque, Piura y Tumbes\./);
});

it('no junta los plazos de dos instituciones, y de una sola queda el que termina después', () => {
  const vence = (id, inst, until, deps = ['20']) => ({ ...rojo(id, ['lluvias'], deps), institution: inst, valid: { from: '2026-12-20T05:00:00Z', until } });
  const t = (items) => texto(franjaHoy(feed(items), NOCHE));
  const s1 = vence('a', 'SENAMHI', '2026-12-21T04:59:00Z'), s2 = vence('b', 'SENAMHI', '2026-12-22T04:59:00Z'), i1 = vence('c', 'INDECI', '2026-12-23T04:59:00Z', ['15']);
  for (const orden of [[s1, s2, i1], [i1, s2, s1]]) {
    assert.match(t(orden), /Lluvias , SENAMHI: Piura, hasta el lunes 21, 23:59\./);
    assert.match(t(orden), /Lluvias , INDECI: Lima, hasta el martes 22, 23:59\./);
  }
  // Las dos en el mismo departamento, y los plazos en orden de fecha aunque los departamentos vengan al revés.
  const i2 = { ...i1, id: 'e', geo: { places: [{ code: '20' }] } };
  assert.match(t([s2, i2]), /SENAMHI: Piura, hasta el lunes 21, 23:59\. Lluvias , INDECI: Piura, hasta el martes 22, 23:59\./);
  assert.match(t([vence('f', 'SENAMHI', '2026-12-23T04:59:00Z', ['02']), s2]), /SENAMHI: Piura, hasta el lunes 21, 23:59; Áncash, hasta el martes 22, 23:59\./);
  // Uno sin término cubre más que uno con término.
  const sinFin = { ...s1, id: 'd', kind: 'en-curso', valid: null };
  for (const orden of [[s1, sinFin], [sinFin, s1]]) assert.match(t(orden), /Piura, emitido el domingo 20, 09:00, sin hora de término\./);
});

it('un departamento sale en cada peligro que tiene en rojo', () => {
  const rio = rojo('rio', ['inundacion'], ['20']), lluvia = rojo('ll', ['lluvias'], ['20', '24']);
  assert.deepEqual(motivos([lluvia, rio]), { 'Lluvias': ['20', '24'], 'Ríos e inundaciones': ['20'] });
  assert.match(texto(franjaHoy(feed([lluvia, rio]), NOCHE)), /Ríos e inundaciones: Piura\. Lluvias: Piura y Tumbes\./);
});

it('un rojo sin clasificar se nombra arriba donde no hay otro, y siempre en el detalle', () => {
  // La copia del INDECI con su número es el mismo aviso (``mergeCopies``): una sola línea. Sin su número, es otro.
  assert.doesNotMatch(texto(franjaHoy(deNavidad([A533, A533I]), NAVIDAD)), /Otros avisos|INDECI:/);
  const [arriba, detalle] = texto(franjaHoy(deNavidad([A533, SIN_NUMERO]), NAVIDAD)).split('Quién los dio');
  assert.doesNotMatch(arriba, /Otros avisos/);
  assert.match(detalle, /Otros avisos , SENAMHI, difundido por INDECI: Cajamarca y La Libertad, hasta el jueves 24/);
  const otro = rojo('o', ['emergencia'], ['20', '10']);
  assert.match(texto(franjaHoy(feed([rojo('ll', ['lluvias'], ['20']), otro]), NOCHE)), /Lluvias: Piura\. Otros avisos: Huánuco\. Quién/);
  assert.match(texto(franjaHoy(feed([otro]), NOCHE)), /Otros avisos: Huánuco y Piura\. Quién/);
});

it('un rojo que su fuente publicó sin departamento sale en la franja: una amenaza de tsunami para todo el litoral', () => {
  // Sintético, con la forma en que quedan los mensajes del PTWC: nivel 3 y ningún lugar.
  const tsunami = { ...rojo('ptwc', ['sismo'], []), title: 'Amenaza de tsunami', institution: 'PTWC', severity: { rank: 3, label: 'Amenaza de tsunami' } };
  const solo = texto(franjaHoy(feed([tsunami]), NOCHE));
  // El PTWC sigue su aviso y al Perú le pronostica olas de menos de 0,3 m (``tsunami._amenaza_o_leve``): no es un rojo.
  assert.equal(motivos([{ ...tsunami, severity: { rank: 0, label: 'Para el Perú, olas de menos de 0,3 m' } }]).Tsunami, undefined);
  assert.match(solo, /^Avisos oficiales en rojo ahora: Tsunami: su fuente no indica el departamento\. .*Tsunami , PTWC \(Amenaza de tsunami\): su fuente no indica el departamento, hasta el/);
  assert.match(solo, /El nivel de un tsunami para el Perú lo da la Dirección de Hidrografía y Navegación \(DHN\)/);
  const con = texto(franjaHoy(feed([tsunami, INCENDIO]), NOCHE));
  assert.match(con, /en zonas de: Tsunami: su fuente no indica el departamento\. Incendios forestales: Lima\./);
  // Uno naranja sin departamento no es rojo.
  assert.match(texto(franjaHoy(feed([{ ...tsunami, severity: { rank: 2, label: 'Naranja' } }]), NOCHE)), /^Ninguno de los avisos/);
});

it('un aviso vencido no deja la portada en rojo, y uno que empieza mañana no cuenta como de hoy', () => {
  assert.deepEqual(nivelesHoy(feed([A522]), Date.parse('2026-12-28T12:00:00Z'))[3], []);
  const antes = nivelesHoy(feed([A522]), Date.parse('2026-12-18T04:00:00Z'));
  assert.deepEqual([antes[3], antes.viene.get('Lluvias').deps], [[], ['06', '14', '20', '24']]);
  // Sintético: naranja hoy y rojo mañana en Piura.
  const sube = { ...rojo('s', ['lluvias'], ['20']), valid: { from: '2026-12-20T05:00:00Z', until: '2026-12-22T04:59:00Z' }, detail: { zones: [
    { from: '2026-12-20T05:00:00Z', until: '2026-12-21T04:59:59Z', levels: { 2: ['200101'] } }, { from: '2026-12-21T05:00:00Z', until: '2026-12-22T04:59:59Z', levels: { 3: ['200101'] } }] } };
  const n = nivelesHoy(feed([sube]), NOCHE);
  assert.deepEqual([n[3], n[2], n.viene.get('Lluvias').deps], [[], ['20'], ['20']]);
  const VIENE = /Llega a rojo en los próximos días: Lluvias: Piura\. .*Lluvias , SENAMHI: Piura, desde el lunes 21, 00:00\./;
  assert.match(texto(franjaHoy(feed([sube]), NOCHE)), /^Ninguno de los avisos .* está en rojo\. Llega a rojo/);
  assert.match(texto(franjaHoy(feed([sube]), NOCHE)), VIENE);
  // También se dice, a la vista, cuando falta una fuente.
  assert.match(texto(franjaHoy(feed([sube], 1, 2), NOCHE)), /^No sabemos .*INDECI \. Llega a rojo/);
  // Ya rojo por incendios y mañana por lluvias: el segundo también se dice a la vista.
  const lima = { ...sube, detail: { zones: sube.detail.zones.map((z) => ({ ...z, levels: Object.fromEntries(Object.keys(z.levels).map((k) => [k, ['150101']])) })) } };
  assert.match(texto(franjaHoy(feed([INCENDIO, lima]), NOCHE)), /Incendios forestales: Lima\. Llega a rojo en los próximos días: Lluvias: Lima\. Quién.*Llegan a rojo en los próximos días: Lluvias , SENAMHI: Lima, desde el lunes 21/);
  // Dos de la misma institución: desde el que empieza antes.
  const desde = (id, dia) => ({ ...rojo(id, ['viento'], ['20']), valid: { from: `2026-12-${dia}T05:00:00Z`, until: '2026-12-25T04:59:00Z' } });
  for (const orden of [['22', '23'], ['23', '22']]) assert.match(texto(franjaHoy(feed(orden.map((x) => desde(`v${x}`, x))), NOCHE)), /Viento , SENAMHI: Piura, desde el martes 22, 00:00\./);
  // Uno que empieza mañana y cuya fuente no indica el departamento.
  const todo = { ...rojo('t', ['oleaje'], []), valid: { from: '2026-12-21T05:00:00Z', until: '2026-12-22T04:59:00Z' } };
  assert.match(texto(franjaHoy(feed([todo]), NOCHE)), /^Este sitio no leyó ningún aviso oficial vigente\. Llega a rojo en los próximos días: Oleaje: su fuente no indica el departamento\./);
});

it('un rojo que termina y otro del mismo peligro que sigue: no lo da por pasado', () => {
  // El real del 23-12-2026 a las 22:00 en Lima: el de 24 horas de Piura (nivel 4, hasta las 12:00 del 24) y el N° 533,
  // que allí es rojo del 24 al 26. La primera versión decía «Piura, hasta el jueves 24, 12:00» y nada más.
  const de24 = { ...rojo('24h', [], ['20']), title: 'SENAMHI · aviso de precipitaciones para 24 horas, nivel 4: Piura', valid: { from: '2026-12-23T17:00:00Z', until: '2026-12-24T17:00:00Z' }, severity: { rank: 3, label: 'Nivel 4' } };
  const VISPERA = Date.parse('2026-12-24T03:00:00Z');
  const v = (items, now = VISPERA) => texto(franjaHoy({ ...feed(items), generatedAt: '2026-12-24T02:50:00Z' }, now));
  for (const orden of [[de24, A533], [A533, de24]]) {
    assert.match(v(orden), /Lluvias: Piura\. Llega a rojo en los próximos días: Lluvias: Cajamarca, La Libertad, Lambayeque y Tumbes\. Quién/);
    assert.match(v(orden), /Lluvias , SENAMHI \(Nivel 4\): Piura, hasta el jueves 24, 12:00, y sigue con otro aviso hasta el sábado 26, 23:59\./);
  }
  // La copia del INDECI, sin clasificar ni número, no se nombra arriba como otro peligro que viene a Piura: es el que sigue.
  const [arriba, detalle] = v([de24, A533, SIN_NUMERO]).split('Quién los dio');
  assert.doesNotMatch(arriba, /Otros avisos/);
  assert.match(detalle, /Otros avisos , SENAMHI, difundido por INDECI: Cajamarca, La Libertad, Lambayeque, Piura y Tumbes, desde/);
  // Sintéticos. Rojo hoy en Lima no esconde el de mañana en Piura, y con un hueco entre los dos son dos avisos.
  const entre = (id, from, until, deps, inst = 'SENAMHI') => ({ ...rojo(id, ['lluvias'], deps), institution: inst, valid: { from, until } });
  const hoy = (deps, until = '2026-12-21T05:00:00Z') => entre('hoy', '2026-12-20T05:00:00Z', until, deps);
  const luego = (from, inst) => entre('luego', from, '2026-12-23T05:00:00Z', ['20'], inst);
  const t = (...items) => texto(franjaHoy(feed(items), NOCHE));
  assert.match(t(hoy(['15']), luego('2026-12-21T05:00:00Z')), /Lluvias: Lima\. Llega a rojo en los próximos días: Lluvias: Piura\./);
  assert.match(t(hoy(['20']), luego('2026-12-21T06:00:00Z')), /Piura, hasta el lunes 21, 00:00, y sigue con otro aviso hasta el miércoles 23, 00:00\./);
  assert.match(t(hoy(['20']), luego('2026-12-21T06:01:00Z')), /en zonas de: Lluvias: Piura\. Otro periodo en rojo en los próximos días: Lluvias: Piura\. .*Piura, hasta el lunes 21, 00:00\..*Piura, desde el lunes 21, 01:01\./);
  assert.match(t(hoy(['20']), { ...luego('2026-12-22T05:00:00Z'), geo: { places: [{ code: '20' }, { code: '24' }] } }), /Lluvias: Piura\. Llega a rojo en los próximos días: Lluvias: Tumbes\. Otro periodo en rojo en los próximos días: Lluvias: Piura\. Quién/);
  // Lo mismo si la fuente no indica el departamento en ninguno de los dos.
  const mar = (x) => ({ ...x, hazards: ['oleaje'], geo: { places: [] } });
  assert.match(t(mar(hoy([])), mar(luego('2026-12-22T05:00:00Z'))), /Otro periodo en rojo en los próximos días: Oleaje: su fuente no indica el departamento\. Quién/);
  assert.match(t(hoy(['20']), { ...luego('2026-12-22T05:00:00Z'), geo: { places: [] } }), /Llega a rojo en los próximos días: Lluvias: su fuente no indica el departamento\. Quién/);
  assert.match(t(hoy(['20']), mar(luego('2026-12-22T05:00:00Z'))), /Llega a rojo en los próximos días: Oleaje: su fuente no indica el departamento\. Quién/);
  // Uno sin clasificar que empieza después de que el de ahora termina sí se nombra arriba.
  assert.match(t(hoy(['20']), { ...luego('2026-12-22T05:00:00Z'), title: 'Aviso', hazards: ['emergencia'] }), /Lluvias: Piura\. Llega a rojo en los próximos días: Otros avisos: Piura\. Quién/);
  // De otra institución no se encadena: cada una dio su plazo. Y si el de ahora dura más, el otro no agrega nada.
  assert.match(t(hoy(['20']), luego('2026-12-21T05:00:00Z', 'INDECI')), /Lluvias , INDECI: Piura, desde el lunes 21, 00:00\./);
  for (const inst of ['SENAMHI', 'INDECI']) assert.doesNotMatch(t(hoy(['20'], '2026-12-23T05:00:00Z'), luego('2026-12-21T05:00:00Z', inst)), /próximos días|sigue/);
  // Tres seguidos: hasta el fin del último, en cualquier orden.
  const tercero = entre('t', '2026-12-23T05:00:00Z', '2026-12-25T05:00:00Z', ['20']);
  assert.match(t(tercero, luego('2026-12-21T05:00:00Z'), hoy(['20'])), /Piura, hasta el lunes 21, 00:00, y sigue con otro aviso hasta el viernes 25, 00:00\./);
  // Uno corto que cae dentro del que sigue no le recorta el plazo.
  const corto = entre('c', '2026-12-21T12:00:00Z', '2026-12-22T05:00:00Z', ['20']);
  assert.match(t(hoy(['20']), luego('2026-12-21T05:00:00Z'), corto), /y sigue con otro aviso hasta el miércoles 23, 00:00\./);
  // Dos rojos por zonas del mismo aviso, con un día sin rojo en medio: se dice el que viene, desde su día y no desde hoy.
  const dia = (d) => ({ from: `2026-12-${d}T05:00:00Z`, until: `2026-12-${d + 1}T04:59:59Z`, levels: { 3: ['200101'] } });
  const salta = { ...entre('z', '2026-12-20T05:00:00Z', '2026-12-24T04:59:00Z', ['20']), detail: { zones: [dia(18), dia(22)] } };
  assert.match(t(salta), /Lluvias , SENAMHI: Piura, desde el martes 22, 00:00\./);
});

it('las etiquetas de rojo que reconoce son las que escribe el SENAMHI en la tabla de niveles del sitio', () => {
  const py = fs.readFileSync(new URL('../../enso/severity.py', import.meta.url), 'utf8');
  const tabla = [...py.matchAll(/"(senamhi-(?:niveles|colores|umbral))": \{[\s\S]*?\}\},/g)].map(([t]) => [...t.matchAll(/\((\d), "([^"]+)", "\w+"\)/g)].map(([, r, l]) => [Number(r), l]));
  assert.equal(tabla.length, 3);
  for (const [r, l] of tabla.flat()) assert.equal(ES_ROJO.test(l), r === 3, l);
});

it('un boletín de la DHN que no se pudo leer no borra la alerta que ya se leyó', () => {
  // Los reales del 1 al 5; el último, con el nivel sin leer, como queda si la DHN cambia la frase que se busca.
  const kam = (n) => DHN.filter((b) => b.url.includes('#31-2025-') && Number(b.url.split('-').at(-1)) <= n);
  const sinLeer = (b) => ({ ...b, severity: null, levelStatus: { code: 'no-leido' } });
  const T = Date.parse('2025-07-30T06:30:00Z');
  const ver = (items, now = T) => franjaHoy({ ...feed(items), generatedAt: new Date(now).toISOString() }, now);
  const con = (n) => kam(n).map((b) => (b.url.endsWith(`-${n}`) ? sinLeer(b) : b));
  const NO_LEIDO = /no se pudo leer el último boletín de la DHN sobre un sismo reciente\./;
  // 4 dio la alerta: sigue, y además se dice que falta leer el 5.
  assert.match(texto(ver(con(5))), /^Alerta de tsunami de la DHN por el sismo del martes 29, 18:24: .*No sabemos si hay otros avisos oficiales en rojo ahora: no se pudo leer lo último de la DHN\./);
  // Con uno que evalúa después de la alerta, lo mismo: evaluar no es cancelar. A las 31 horas la alerta sigue.
  const evalua = (b) => ({ ...b, severity: null, levelStatus: { code: 'en-evaluacion' } });
  const tras4 = kam(5).map((b) => (b.url.endsWith('-5') ? evalua(b) : b));
  assert.match(texto(ver(tras4)), /^Alerta de tsunami de la DHN .*No sabemos si hay otros avisos oficiales en rojo ahora: la DHN todavía evalúa un tsunami\. .*el último boletín de la DHN sobre un sismo reciente no dice todavía/);
  assert.match(texto(ver(tras4, Date.parse('2025-07-31T06:25:00Z'))), /^Alerta de tsunami de la DHN .*Este sitio no leyó ningún otro aviso/);
  // 3 evaluaba y el 4 no se leyó; o el único que hay no se leyó: tampoco es una lectura limpia.
  for (const items of [con(4), con(2), kam(1).map(sinLeer)]) {
    assert.match(texto(ver(items)), /^No sabemos si hay avisos/);
    assert.match(texto(ver(items)), NO_LEIDO);
    assert.match(texto(ver(items)), /Dirección de Hidrografía/);
    assert.doesNotMatch(texto(ver(items)), /no dice todavía/);
    // La duda es de un tsunami: manda a la DHN, a la vista, y no al SENAMHI ni al INDECI.
    assert.match(texto(ver(items)), /sobre un sismo reciente\. Vea el boletín en la DHN \. De cuándo/);
  }
  assert.match(texto(ver(kam(3))), /si genera un tsunami\. Vea el boletín en la DHN \. De cuándo/);
  assert.match(texto(franjaHoy({ ...feed(kam(3), 14, 15), generatedAt: '2025-07-30T06:30:00Z' }, T)), /Vea el boletín en la DHN , y los demás avisos en el SENAMHI y el INDECI \./);
  // Con otro peligro ya en rojo (sintético), el enlace a la DHN también queda a la vista, y no solo dentro del detalle.
  const lluvia = { ...rojo('ll', ['lluvias'], ['20']), valid: { from: '2025-07-30T05:00:00Z', until: '2025-07-31T04:59:00Z' } };
  assert.match(texto(ver([...kam(3), lluvia])), /Lluvias: Piura\. Puede haber más: [^.]* si genera un tsunami\. Vea el boletín en la DHN \. Quién los dio/);
  // Importa dos días, como la alerta; y si después se leyó otro, ya no.
  assert.match(texto(ver(con(5), Date.parse('2025-07-31T23:24:00Z'))), NO_LEIDO);
  assert.doesNotMatch(texto(ver(con(5), Date.parse('2025-07-31T23:25:00Z'))), NO_LEIDO);
  assert.doesNotMatch(texto(ver([...kam(6).filter((b) => !b.url.endsWith('-5')), sinLeer(kam(5).at(-1))])), /no se pudo leer|Alerta de tsunami/);
  // El 10 viene después del 9 (como texto vendría antes).
  const num = (b, n) => ({ ...b, id: `n${n}`, url: b.url.replace(/-\d+$/, `-${n}`) });
  const [uno] = kam(1), cuatro = kam(4).find((b) => b.url.endsWith('-4'));
  for (const orden of [[num(cuatro, 9), num(uno, 10)], [num(uno, 10), num(cuatro, 9)]]) assert.match(texto(ver(orden)), /^Este sitio no leyó/);
});

it('una alarma de la DHN pone la caja en rojo, y no se niega el rojo en la frase siguiente', () => {
  const cuatro = DHN.find((b) => b.url.endsWith('#31-2025-4')), T = Date.parse('2025-07-30T04:24:00Z');
  // Sintético: la DHN no ha publicado una alarma en los boletines guardados. La etiqueta es la de severity.py.
  const alarma = { ...cuatro, severity: { ...cuatro.severity, rank: 3, label: 'Alarma de tsunami' } };
  const amarillo = { ...rojo('a', ['lluvias'], ['20']), severity: { rank: 1, label: 'Amarillo' }, valid: { from: '2025-07-29T05:00:00Z', until: '2025-07-31T04:59:00Z' } };
  const ver = (...items) => franjaHoy({ ...feed(items), generatedAt: new Date(T).toISOString() }, T);
  assert.match(String(ver(alarma)), /notice-alert/);
  assert.match(String(ver(cuatro)), /notice-warn/);
  // También con una duda, que es lo normal: casi siempre hay una fuente que no contestó.
  assert.match(String(franjaHoy({ ...feed([alarma], 14, 15), generatedAt: new Date(T).toISOString() }, T)), /notice-alert.*No sabemos si hay otros/s);
  assert.match(texto(ver(alarma)), /115 \(Defensa Civil\)/);
  for (const [b, dice] of [[alarma, 'Alarma'], [cuatro, 'Alerta']]) {
    assert.match(texto(ver(b, amarillo)), new RegExp(`^${dice} de tsunami de la DHN .*Ninguno de los otros avisos oficiales vigentes que leyó este sitio \\(1\\) está en rojo\\.`));
  }
});

it('una lectura de hace más de seis días lleva su mes', () => {
  const vieja = (iso) => texto(franjaHoy({ ...feed([]), generatedAt: iso }, NOCHE));
  assert.match(vieja('2026-12-15T01:51:00Z'), /la última lectura es del lunes 14, 20:51\./);
  const copia = { ...feed([]), groups: [{ id: 'alertas', items: [], sources: [{ ok: true, id: 'indeci-coen', name: 'INDECI', copyAt: '2026-12-13T01:00:00Z' }, { ok: true }] }] };
  assert.match(texto(franjaHoy(copia, NOCHE)), /lo último de una fuente \(INDECI\) es del 12 de diciembre de 2026.*una parte, en una copia del 12 de diciembre/);
  assert.match(vieja('2026-12-15T01:49:00Z'), /la última lectura es del 14 de diciembre de 2026(,| a las) 20:49\./);
});

it('si no cabe, dice cuántos: primero ceden los que vienen, después las razones de la duda y al final los nombres de ahora', () => {
  const costa = ['20', '24', '14', '13', '02', '15', '07', '11', '04', '18', '23'];
  const manana = (h, deps) => ({ ...rojo(`m${h}`, [h], deps), valid: { from: '2026-12-22T05:00:00Z', until: '2026-12-23T04:59:00Z' } });
  const dice = (items, ok = 1, total = 1) => texto(franjaHoy(feed(items, ok, total), NOCHE));
  // Una sola lista cabe entera, y el título no manda a buscar ningún nombre.
  assert.match(dice([rojo('ll', ['lluvias'], costa), rojo('c', ['calor'], ['15'])]), /Lluvias: Áncash, [^.]*Tumbes\. Calor: Lima\. Quién los dio y hasta cuándo/);
  // Los que vienen ceden primero: los de ahora conservan sus nombres.
  const dos = dice([rojo('ll', ['lluvias'], costa.slice(0, 8)), manana('viento', costa.slice(0, 8))]);
  assert.match(dos, /en zonas de: Lluvias: Áncash, [^.]*Tumbes\. Llega a rojo en los próximos días: Viento: 8 departamentos\. Dónde, quién y hasta cuándo .*Viento , SENAMHI: Áncash, [^.]*Tumbes, desde el martes 22/);
  const otra = dice([rojo('ll', ['lluvias'], costa.slice(0, 8)), manana('lluvias', costa.slice(0, 8))]);
  assert.match(otra, /Otro periodo en rojo en los próximos días: Lluvias: 8 departamentos\. Dónde/);
  // Después, las razones de la duda, que quedan en el detalle.
  const duda = dice([rojo('ll', ['lluvias'], costa.slice(0, 7)), rojo('c', ['calor'], costa.slice(0, 3))], 11, 15);
  assert.match(duda, /Lluvias: Áncash, [^.]*Tumbes\. Calor: Lambayeque, Piura y Tumbes\. Puede haber más que este sitio no leyó\. .*Puede haber más avisos en rojo: 4 de 15 fuentes de avisos no respondieron/);
  // Y al final, con más de tres, los nombres de ahora.
  const tres = dice([rojo('ll', ['lluvias'], costa), rojo('c', ['calor'], costa), rojo('o', ['oleaje'], ['20'])]);
  assert.match(tres, /Lluvias: 11 departamentos\. Oleaje: Piura\. Calor: 11 departamentos\. Dónde, quién y hasta cuándo .*Calor , SENAMHI: Áncash, [^.]*Tumbes/);
  const seis = ['lluvias', 'calor', 'oleaje', 'viento', 'incendio', 'inundacion'].map((h) => rojo(h, [h], costa));
  assert.match(dice([...seis, manana('frio', costa)], 11, 15), /^Avisos oficiales en rojo ahora: ríos e inundaciones \(11 departamentos\), lluvias \(11\), oleaje \(11\), viento \(11\) y otros peligros\. Vendrán más en los próximos días\. Puede haber más que este sitio no leyó\. Dónde/);
  assert.match(dice([manana('viento', costa)]), /Viento: Áncash, [^.]*Tumbes\. Quién los dio y desde cuándo/);
});

/** Lo que la DHN dijo de un tsunami, o que todavía no lo dice, se ve siempre, aunque haya muchos rojos. */
function loDeLaDhn(dhn, corta) {
  if (dhn.alerta.length) {
    assert.match(corta, /^Alerta de tsunami de la DHN por el sismo del martes 29, 18:24: vea el boletín/);
    return 'alerta';
  }
  if (!dhn.evalua && !dhn.sinLeer) return '';
  assert.match(corta, /DHN/);
  return 'evalúa';
}

it('con cualquier combinación de avisos lo que se ve sin abrir nada cabe en un teléfono, y el detalle tiene lo que se acortó', () => {
  const deps = Object.keys(DEP_NAMES), hz = ['sismo', 'volcan', 'huaico', 'inundacion', 'lluvias', 'oleaje', 'viento', 'incendio', 'calor', 'frio', 'sequia'];
  let seed = 7;
  const azar = (n) => { seed = (seed * 16807) % 2147483647; return seed % n; };
  const kam = DHN.filter((b) => /#31-2025-[1-4]$/.test(b.url)), KAM = Date.parse('2025-07-30T04:24:00Z');
  const uno = (dia) => (_, k) => {
    const viene = azar(3) === 0, desde = azar(25), n = 1 + azar(azar(2) ? 25 : 4);
    return { ...rojo(`x${k}`, [hz[azar(hz.length)]], azar(20) ? [...deps, ...deps].slice(desde, desde + n) : []), valid: { from: dia(viene ? 1 : -1), until: dia(viene ? 2 : 1) } };
  };
  const todoEnElDetalle = (n, detalle) => {
    for (const x of [...n.motivos.values(), ...n.viene.values()]) for (const d of x.deps) assert.ok(detalle.includes(DEP_NAMES[d]), `${DEP_NAMES[d]} no está en el detalle`);
  };
  const vistos = new Set();
  for (let i = 0; i < 1500; i += 1) {
    const tsunami = azar(4) === 0, now = tsunami ? KAM : NOCHE, dia = (n) => new Date(now + n * 864e5).toISOString();
    const items = Array.from({ length: azar(9) }, uno(dia)), leidos = kam.filter((b) => Number(b.url.at(-1)) <= 1 + (i % 4));
    const f = { ...feed([...items, ...(tsunami ? leidos : [])], azar(3) ? 15 : azar(16), 15), generatedAt: dia(azar(5) ? 0 : -2) };
    const h = String(franjaHoy(f, now)), corta = /<p>([\s\S]*?)<\/p>/.exec(h)[1].replace(/<[^>]+>/g, '');
    assert.ok(corta.length <= CABEN, `${corta.length} letras: ${corta}`);
    todoEnElDetalle(nivelesHoy(f, now), texto(h.split('</summary>')[1] || h));
    vistos.add(loDeLaDhn(nivelesHoy(f, now).dhn, corta));
  }
  assert.deepEqual([...vistos].sort(), ['', 'alerta', 'evalúa']);
});

it('con muchos rojos, lo que la DHN no ha dicho todavía de un tsunami se ve sin abrir nada', () => {
  const now = Date.parse('2025-07-30T01:30:00Z'), dia = (n) => new Date(now + n * 864e5).toISOString();
  const hasta = (k) => DHN.filter((b) => /#31-2025-/.test(b.url) && Number(b.url.at(-1)) <= k);
  const todos = Object.keys(DEP_NAMES), en = (hz, desde, k) => ({ ...rojo(`y${k}`, [hz], todos), valid: { from: dia(desde), until: dia(desde + 1.5) } });
  const muchos = [...['inundacion', 'lluvias', 'oleaje', 'viento', 'incendio'].map((hz, k) => en(hz, -1, k)), en('calor', 1, 9)];
  const visto = (items, cuando = now, ok = 11) => {
    const f = { ...feed([...muchos, ...items], ok, 15), generatedAt: new Date(cuando).toISOString() };
    const n = nivelesHoy(f, cuando), corta = /<p>([\s\S]*?)<\/p>/.exec(String(franjaHoy(f, cuando)))[1];
    assert.ok(corta.replace(/<[^>]+>/g, '').length <= CABEN, corta);
    return { n, corta };
  };
  const enDuda = [1, 2, 3].map((k) => visto(hasta(k))).filter(({ n }) => n.dhn.evalua);
  assert.ok(enDuda.length, 'hay un boletín real que todavía evalúa');
  for (const { n, corta } of enDuda) {
    assert.match(corta, /La DHN evalúa si un sismo genera un tsunami\./);
    // Los que vienen también, porque aquí caben.
    assert.match(corta, /oleaje y otros peligros\. <strong>Vendrán más en los próximos días\.<\/strong>/);
    if (!n.dhn.alerta.length) assert.match(corta, /href="https:\/\/www\.dhn\.mil\.pe\/portal\/boletin-sismo-tsunami"/);
  }
  const mudo = hasta(1).map((b) => ({ ...b, severity: null, levelStatus: { code: 'no-leido' } }));
  assert.match(visto(mudo).corta, /No se pudo leer lo último de la DHN sobre un sismo\./);
  // Con la alerta ya dada y sin dudas, ceden los que vienen y queda de qué son los otros.
  assert.match(visto(hasta(4), Date.parse('2025-07-30T04:24:00Z'), 15).corta, /También hay otros avisos en rojo ahora:<\/strong> ríos e inundaciones, lluvias, oleaje y otros peligros\.$/);
  // Sin nada de la DHN, la duda por las fuentes que faltan tampoco se pierde.
  assert.match(visto([]).corta, /Puede haber más<\/strong> que este sitio no leyó\./);
});

it('en el teléfono el detalle empieza cerrado', () => {
  assert.match(String(franjaHoy(feed([INCENDIO]), NOCHE)), /<details class="more"><summary>/);
  assert.match(String(franjaHoy(feed([INCENDIO]), NOCHE, true)), /<details class="more" open>/);
});

it('sin rojo cuenta lo que leyó y no tranquiliza', () => {
  const amarillo = { ...rojo('a', ['lluvias'], ['20']), severity: { rank: 1, label: 'Amarillo' } };
  const t = texto(franjaHoy(feed([amarillo]), NOCHE));
  assert.match(t, /^Ninguno de los avisos oficiales vigentes que leyó este sitio \(1\) está en rojo\. Eso no quiere decir que no haya peligro\. .*En amarillo: Piura\./);
  assert.match(texto(franjaHoy(feed([]), NOCHE)), /^Este sitio no leyó ningún aviso oficial vigente\. Eso no quiere decir/);
});

it('si faltó una fuente, un nivel o la lectura es vieja, dice que no lo sabe', () => {
  const NO_SABE = /^No sabemos si hay avisos oficiales en rojo ahora: /;
  assert.match(texto(franjaHoy(feed([], 13, 15), NOCHE)), new RegExp(`${NO_SABE.source}2 de 15 fuentes de avisos no respondieron\\.`));
  assert.match(texto(franjaHoy(feed([], 14, 15), NOCHE)), /1 de 15 fuentes de avisos no respondió\./);
  // El 522 real, rojo en cuatro departamentos, cuando no se pudo leer su nivel (el 17 y 18-12-2026 pasó con todos).
  const { severity, detail, ...sinNivel } = A522;
  assert.ok(detail.zones, 'el aviso guardado trae sus zonas');
  for (const code of ['no-leido', 'pendiente', 'sin-regla', 'multinivel']) {
    const t = texto(franjaHoy(feed([{ ...sinNivel, levelStatus: { code } }]), NOCHE));
    assert.match(t, NO_SABE, code);
    assert.match(t, /el nivel de un aviso vigente no se pudo leer/);
  }
  // El mismo con sus zonas («Varios niveles» del COEN) sí se sabe leer, y uno que ya venció no pone nada en duda.
  assert.match(texto(franjaHoy(feed([{ ...sinNivel, detail, levelStatus: { code: 'multinivel' } }]), NOCHE)), /^Avisos oficiales en rojo ahora, en zonas de: Lluvias: Cajamarca, Lambayeque, Piura y Tumbes\. Quién/);
  assert.doesNotMatch(texto(franjaHoy(feed([{ ...sinNivel, levelStatus: { code: 'no-leido' }, valid: { from: '2026-12-18T05:00:00Z', until: '2026-12-20T04:59:00Z' } }]), NOCHE)), NO_SABE);
  // Un aviso de un tipo sin niveles no pone en duda a los demás.
  assert.doesNotMatch(texto(franjaHoy(feed([{ ...sinNivel, levelStatus: { code: 'sin-escala' } }]), NOCHE)), NO_SABE);
  // La lectura es de las 22:50 UTC: a las 12 horas todavía vale; un minuto después, no. Se dice su hora, no «hace 12 h»:
  // en una página abierta eso cambiaba cada hora y volvía a pintar la franja.
  assert.doesNotMatch(texto(franjaHoy(feed([]), Date.parse('2026-12-21T10:50:00Z'))), NO_SABE);
  assert.match(texto(franjaHoy(feed([]), Date.parse('2026-12-21T10:51:00Z'))), /la última lectura es del domingo 20, 17:50\./);
  assert.match(texto(franjaHoy({ ...feed([]), generatedAt: undefined }, NOCHE)), NO_SABE);
});

it('una copia vieja no es una lectura de ahora, y una fuente que nunca da niveles no pone nada en duda', () => {
  const con = (...sources) => ({ ...feed([]), groups: [{ id: 'alertas', items: [], sources }] });
  const de = (copyAt, id = 'indeci-coen') => ({ ok: true, id, name: 'INDECI · COEN, boletines de avisos (servidor)', channel: 'relay-peru', copyAt });
  // La hora de la noche es 01:50 UTC del 21: 36 horas antes, las 13:50 del 19.
  assert.match(texto(franjaHoy(con(de('2026-12-19T13:50:00Z')), NOCHE)), /^Este sitio no leyó .*Lectura del domingo 20, 17:50; una parte, en una copia del sábado 19, 08:50\./);
  assert.match(texto(franjaHoy(con(de('2026-12-19T13:49:00Z')), NOCHE)), /^No sabemos .*: lo último de una fuente \(INDECI · COEN, boletines de avisos\) es del sábado 19, 08:49\./);
  assert.match(texto(franjaHoy(con(de('2026-12-16T01:00:00Z'), de('2026-12-19T13:49:00Z'), { ok: true }), NOCHE)), /lo último de 2 fuentes .* es del martes 15, 20:00/);
  assert.match(texto(franjaHoy(con(de('no es una fecha')), NOCHE)), /^No sabemos/);
  assert.match(texto(franjaHoy(con(de('2026-12-10T00:00:00Z', 'firms-focos'), { ok: false, id: 'usgs-sismos' }, { ok: true }), NOCHE)), /^Este sitio no leyó/);
  // Un aviso de quebradas, de lluvias o de ríos vale 24 horas: en una copia de 24 horas y un minuto no puede haber uno vigente.
  for (const id of ['senamhi-quebradas', 'senamhi-lluvias', 'senamhi-hidrologicos']) {
    assert.match(texto(franjaHoy(con(de('2026-12-20T01:50:00Z', id)), NOCHE)), /^Este sitio no leyó/);
    assert.match(texto(franjaHoy(con(de('2026-12-20T01:49:00Z', id)), NOCHE)), /^No sabemos/);
  }
  const caida = (name) => ({ ok: false, name });
  assert.match(texto(franjaHoy(con(caida('IGP · alertas (CENVUL)'), { ok: true }), NOCHE)), /1 de 2 fuentes de avisos no respondió \(IGP · alertas\)\./);
  assert.match(texto(franjaHoy(con(caida('A'), caida('B'), caida('C'), { ok: true }), NOCHE)), /3 de 4 fuentes de avisos no respondieron\./);
});

it('dos fuentes oficiales que no coinciden ponen en duda que no haya rojo', () => {
  // El PDF dice naranja y la capa del SENAMHI, rojo (sourcefeed.py escribe ``levelConflict``).
  const naranja = { ...rojo('n', ['lluvias'], ['20']), severity: { rank: 2, label: 'Naranja' } };
  const con = (label) => texto(franjaHoy(feed([{ ...naranja, levelConflict: { label, basis: 'capa' } }]), NOCHE));
  // «Nivel 4» es como lo escribe el mapa del SENAMHI (senamhi_idesep._level); «Umbral rojo», la capa de los ríos.
  assert.match(con('Nivel 4'), /^No sabemos .*: otra fuente oficial da rojo a un aviso que aquí sale con un nivel menor\./);
  for (const l of ['Rojo', 'Umbral rojo', 'Nivel rojo']) assert.match(con(l), /^No sabemos/, l);
  assert.match(con('Nivel 3'), /^Ninguno/);
  assert.match(con('Amarillo'), /^Ninguno/);
  // Si las zonas de esa capa ya lo pintan de rojo, no hay duda que agregar.
  const pintado = { ...naranja, levelConflict: { label: 'Rojo' }, detail: { zones: [{ from: '2026-12-20T05:00:00Z', until: '2026-12-21T04:59:59Z', levels: { 3: ['200101'] } }] } };
  assert.doesNotMatch(texto(franjaHoy(feed([pintado]), NOCHE)), /Puede haber más/);
  assert.match(texto(franjaHoy(feed([pintado]), NOCHE)), /Lluvias , SENAMHI: Piura/); // no «SENAMHI (Naranja)» en la lista de rojos
  // Uno que ya venció no pone nada en duda.
  const vencido = { ...naranja, levelConflict: { label: 'Nivel 4' }, valid: { from: '2026-12-18T05:00:00Z', until: '2026-12-20T04:59:00Z' } };
  assert.match(texto(franjaHoy(feed([vencido]), NOCHE)), /^Este sitio no leyó/);
});

it('de cada sismo cuenta el último boletín de la DHN: evalúa, alerta o cancela', () => {
  const EVALUA = /^No sabemos .*: el último boletín de la DHN sobre un sismo reciente no dice todavía si genera un tsunami\..*Dirección de Hidrografía/;
  const ALERTA = /^Alerta de tsunami de la DHN por el sismo del martes 29, 18:24: vea el boletín de la DHN \. Este sitio no leyó ningún otro aviso oficial vigente\..*Dirección de Hidrografía/;
  const kam = (hasta) => Array.from({ length: hasta }, (_, i) => `31-2025-${i + 1}`);
  // Cinco horas después del sismo, según cuántos boletines iban: 1 no genera; 2 y 3 evalúan; 4 y 5 alerta; 6 cancela.
  const cinco = (n) => deDhn('2025-07-30T04:24:00Z', ...kam(n));
  for (const n of [1, 6]) assert.match(cinco(n), /^Este sitio no leyó ningún aviso oficial vigente\. Eso no/, `boletín ${n}`);
  for (const n of [2, 3]) assert.match(cinco(n), EVALUA, `boletín ${n}`);
  for (const n of [4, 5]) assert.match(cinco(n), ALERTA, `boletín ${n}`);
  // El 2 de Panamá descarta el tsunami con una hora anterior a la del 1.
  assert.match(deDhn('2026-10-09T19:00:00Z', '28-2026-1'), EVALUA);
  assert.match(deDhn('2026-10-09T19:00:00Z', '28-2026-1', '28-2026-2'), /^Este sitio no leyó/);
  // Una cancelación no apaga lo que se evalúa de otro sismo.
  const otro = { ...DHN.find((b) => b.url.endsWith('#28-2026-1')), date: '2025-07-30T03:00:00Z' };
  assert.match(texto(franjaHoy(feed([...DHN.filter((b) => b.url.includes('#31-')), otro]), Date.parse('2025-07-30T04:24:00Z'))), /sobre un sismo reciente no dice todavía/);
  // Contado desde el sismo (18:24:56): la evaluación importa 30 horas y la alerta, 48.
  assert.match(deDhn('2025-07-31T05:24:00Z', ...kam(3)), EVALUA);
  assert.match(deDhn('2025-07-31T05:25:00Z', ...kam(3)), /^Este sitio no leyó/);
  assert.match(deDhn('2025-07-31T23:24:00Z', ...kam(4)), ALERTA);
  assert.match(deDhn('2025-07-31T23:25:00Z', ...kam(4)), /^Este sitio no leyó/);
  // Aunque falte una fuente, la alerta de la DHN va primero.
  const falta = { ...feed(DHN.filter((b) => kam(4).includes(b.url.split('#')[1])), 14, 15), generatedAt: '2025-07-30T04:24:00Z' };
  assert.match(texto(franjaHoy(falta, Date.parse('2025-07-30T04:24:00Z'))), /^Alerta de tsunami de la DHN .* No sabemos si hay otros avisos oficiales en rojo ahora: no se pudo leer todo\. .*1 de 15 fuentes de avisos no respondió/);
  // Con otro peligro en rojo, la alerta de la DHN sigue yendo primero.
  const con = { ...feed([...DHN.filter((b) => kam(4).includes(b.url.split('#')[1])), { ...INCENDIO, valid: { from: '2025-07-29T05:00:00Z', until: '2025-07-31T04:59:00Z' } }]), generatedAt: '2025-07-30T04:24:00Z' };
  assert.match(texto(franjaHoy(con, Date.parse('2025-07-30T04:24:00Z'))), /^Alerta de tsunami de la DHN .*Avisos oficiales en rojo ahora, en zonas de: Incendios forestales: Lima\./);
});

it('un río en rojo por poca agua no se lee como inundación, ni un tsunami como un sismo', () => {
  assert.equal(motivoDe({ hazards: ['sequia'], title: 'SENAMHI · aviso hidrológico N° 1900 (nivel rojo): descenso del nivel del río Amazonas' }), 'Falta de agua');
  assert.equal(motivoDe({ hazards: ['sismo'], title: 'DHN · Alarma de tsunami en el litoral' }), 'Tsunami');
  assert.equal(motivoDe({ hazards: ['sismo'], title: 'Sismo de magnitud 7' }), 'Sismo');
});

it('el rojo de hoy termina hoy aunque vuelva dentro de dos días', () => {
  const dia = (d, levels) => ({ from: `2026-12-${d}T05:00:00Z`, until: `2026-12-${d + 1}T04:59:59Z`, levels });
  const con = (...zones) => texto(franjaHoy(feed([{ ...rojo('g', ['lluvias'], ['20']), valid: { from: '2026-12-20T05:00:00Z', until: '2026-12-25T04:59:59Z' }, detail: { zones } }]), NOCHE));
  const R = { 3: ['200101'] }, N = { 2: ['200101'] };
  assert.match(con(dia(20, R), dia(21, N), dia(22, R)), /Piura, hasta el domingo 20, 23:59/);
  assert.match(con(dia(22, R), dia(20, R)), /Piura, hasta el domingo 20, 23:59/); // en desorden
  assert.match(con({ ...dia(20, R), until: '2026-12-23T04:59:59Z' }, dia(21, R)), /Piura, hasta el martes 22, 23:59/); // uno dentro de otro
  // Y el rojo que vuelve se dice, a la vista y con su día, no solo que el de hoy termina hoy.
  assert.match(con(dia(20, R), dia(21, N), dia(22, R)), /Otro periodo en rojo en los próximos días: Lluvias: Piura\..*Llegan a rojo en los próximos días: Lluvias , SENAMHI: Piura, desde el martes 22, 00:00/);
  assert.match(con(dia(20, R), dia(22, R), dia(23, R)), /Otro periodo en rojo/);
  assert.doesNotMatch(con(dia(20, R), dia(21, R)), /Otro periodo en rojo|Llega/);
  // Otro aviso que sigue al de hoy y además vuelve: su segunda racha tampoco se calla.
  const zonas = (id, ...zones) => ({ ...rojo(id, ['lluvias'], ['20']), valid: { from: zones[0].from, until: zones.at(-1).until }, detail: { zones } });
  const dos = texto(franjaHoy(feed([zonas('hoy', dia(20, R)), zonas('sigue', dia(21, R), dia(22, N), dia(23, R))]), NOCHE));
  assert.match(dos, /hasta el domingo 20, 23:59, y sigue con otro aviso hasta el lunes 21, 23:59.*Piura, desde el miércoles 23, 00:00/);
  // Seguidos, hasta el último; en cualquier orden, y con un día vacío que no detiene la página.
  assert.match(con(dia(21, R), dia(20, R), null), /Piura, hasta el lunes 21, 23:59/);
});

it('con rojo a la vista también dice si puede haber más', () => {
  const t = texto(franjaHoy(feed([INCENDIO], 14, 15), NOCHE));
  assert.match(t, /^Avisos oficiales en rojo ahora, .*Puede haber más: 1 de 15 fuentes de avisos no respondió\. Quién/);
  assert.doesNotMatch(texto(franjaHoy(feed([INCENDIO]), NOCHE)), /Puede haber más/);
  assert.deepEqual(dudas(nivelesHoy(feed([INCENDIO]), NOCHE), NOCHE), []);
});

it('escribe «e» delante de una i', () => {
  assert.equal(joinEs(['Callao', 'Ica']), 'Callao e Ica');
  assert.equal(joinEs(['SENAMHI', 'INDECI']), 'SENAMHI e INDECI');
  assert.equal(joinEs(['agua', 'hielo']), 'agua y hielo');
  assert.equal(joinEs(['Piura', 'Tumbes']), 'Piura y Tumbes');
});

it('si no se pudo leer, o ninguna fuente contestó, no dice que no hay rojo', () => {
  for (const f of [null, feed([], 0, 15), feed([A522], 0, 15)]) {
    const t = texto(franjaHoy(f, NOCHE));
    assert.match(t, /no se pudieron leer los avisos oficiales/i);
    assert.doesNotMatch(t, /no hay avisos|ninguno/i);
  }
  // Una alerta de la DHN que ya se sabía tampoco se calla; y si el archivo no dice qué fuentes respondieron, hay duda.
  const kam = Array.from({ length: 4 }, (_, i) => `31-2025-${i + 1}`), ya = '2025-07-30T04:24:00Z';
  assert.match(texto(franjaHoy({ ...feed(DHN.filter((b) => kam.includes(b.url.split('#')[1])), 0, 15), generatedAt: ya }, Date.parse(ya))), /^Alerta de tsunami de la DHN/);
  assert.match(texto(franjaHoy(feed([A522], 0, 0), NOCHE)), /Puede haber .*no se sabe qué fuentes de avisos respondieron/);
  // Lo rojo que ya se sabía se dice igual: el mapa de la misma página lo seguía mostrando.
  assert.match(texto(franjaHoy(feed([A522], 0, 15), NOCHE)), /^Avisos oficiales en rojo ahora, .*Piura y Tumbes\. Puede haber cambiado: no se pudieron leer los avisos oficiales\. .*15 de 15 fuentes de avisos no respondieron/);
  assert.match(texto(franjaHoy(undefined, NOCHE)), /Leyendo/);
});

it('con dos rojos de incendios en un departamento, dice el más alto, en cualquier orden', () => {
  // El 30-12-2026 el SENAMHI tenía a Ica, Lima y Callao en «muy alto» y a Lima y Callao también en «extremo»: la portada ponía a los tres en «muy alto».
  const lugares = (...codes) => ({ geo: { places: codes.map((code) => ({ code })) } });
  const alto = { ...INCENDIO, id: 'alto', title: 'SENAMHI · peligro muy alto de incendios forestales (índice FWI 90 - 97): Ica, Lima y Callao', severity: { scale: 'senamhi-fwi', rank: 3, label: 'Peligro muy alto' }, ...lugares('11', '15', '07') };
  const extremo = { ...INCENDIO, ...lugares('15', '07') };
  for (const dos of [[alto, extremo], [extremo, alto]]) {
    const t = texto(franjaHoy(feed(dos), NOCHE));
    assert.match(t, /SENAMHI \(Peligro extremo\): Callao y Lima/);
    assert.match(t, /SENAMHI \(Peligro muy alto\): Ica\b/);
  }
});

it('el nivel más alto no se lleva los días en que solo rige el otro rojo: ni los de antes ni los de después', () => {
  const de = (id, label, from, until) => ({ ...INCENDIO, id, title: `SENAMHI · ${label.toLowerCase()} de incendios forestales: Lima`, severity: { scale: 'senamhi-fwi', rank: 3, label }, geo: { places: [{ code: '15' }] }, valid: { from, until } });
  const dice = (...l) => texto(franjaHoy(feed(l), NOCHE));
  const EXTREMO = 'Peligro extremo', ALTO = 'Peligro muy alto', H = 3600e3, a = (h) => new Date(NOCHE + h * H).toISOString();
  for (const orden of [(l) => l, (l) => [...l].reverse()]) {
    const ahora = dice(...orden([de('x', EXTREMO, a(-5), a(10)), de('y', ALTO, a(-5), a(60))]));
    assert.ok(/Peligro extremo\)/.test(ahora) && /Peligro muy alto\)/.test(ahora), `hoy extremo y después sigue muy alto: ${ahora}`);
    const viene = dice(...orden([de('x', EXTREMO, a(60), a(90)), de('y', ALTO, a(12), a(90))]));
    assert.ok(/Peligro extremo\)/.test(viene) && /Peligro muy alto\)/.test(viene), `viene primero muy alto: ${viene}`);
    const sube = dice(...orden([de('x', EXTREMO, a(12), a(24)), de('y', ALTO, a(-5), a(60))]));
    assert.match(sube, /Peligro extremo\)/, `rige muy alto y viene extremo dentro de su plazo: ${sube}`);
    const cubre = dice(...orden([de('x', EXTREMO, a(-5), a(60)), de('y', ALTO, a(-5), a(10))]));
    assert.ok(/Peligro extremo\)/.test(cubre) && !/muy alto/.test(cubre), `el extremo cubre todo: ${cubre}`);
  }
});
