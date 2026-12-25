// La franja de avisos de hoy de la portada (public/assets/js/avisos-hoy.js). Se corre con `node --test` (la lanza
// tests/test_avisos_hoy.py).
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { it } from 'node:test';

import { dudas, franjaHoy, motivoDe, nivelesHoy } from '../../../public/assets/js/avisos-hoy.js';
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
const NAVIDAD = Date.parse('2026-12-25T03:40:00Z'); // 22:40 del 24 de diciembre en Lima
const deNavidad = (items) => ({ ...feed(items), generatedAt: '2026-12-25T03:29:16Z' });
const texto = (h) => String(h).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();

// Sintético: un aviso de incendios forestales en rojo para Lima, con la forma de los del SENAMHI.
const INCENDIO = { id: 'fwi', kind: 'pronostico', title: 'SENAMHI · peligro extremo de incendios forestales (índice FWI > 97): Lima', institution: 'SENAMHI', hazards: ['incendio'],
  date: '2026-12-20T14:00:00Z', valid: { from: '2026-12-20T05:00:00Z', until: '2026-12-21T04:59:00Z' }, severity: { scale: 'fwi', rank: 3, label: 'Extremo' }, geo: { places: [{ code: '15' }] } };

// Sintético: un aviso rojo vigente de ese peligro en esos departamentos.
const rojo = (id, hazards, deps) => ({ ...INCENDIO, id, hazards, title: `Aviso ${id}`, geo: { places: deps.map((code) => ({ code })) } });
const motivos = (items) => Object.fromEntries([...nivelesHoy(feed(items), NOCHE).motivos].map(([m, x]) => [m, x.deps]));

it('cuenta los departamentos en rojo de ahora, no todos los que toca el aviso', () => {
  const n = nivelesHoy(feed([A522]), NOCHE);
  assert.deepEqual(n[3], ['06', '14', '20', '24']);
  assert.equal(n[3].length + n[2].length + n[1].length, 15);
});

it('dice de qué es cada rojo: un incendio forestal en Lima no se lee como lluvias en Lima', () => {
  const t = texto(franjaHoy(feed([A522, INCENDIO]), NOCHE));
  assert.match(t, /^Avisos oficiales en rojo ahora, en zonas de: Lluvias: Cajamarca, Lambayeque, Piura y Tumbes\. Incendios forestales: Lima\./);
  assert.match(t, /Incendios forestales , SENAMHI: Lima, hasta el domingo 20, 23:59\./);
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
  assert.match(t, /Ríos e inundaciones , SENAMHI: Piura, emitido el jueves 24, 12:00, sin hora de término\./);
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
  const t = texto(franjaHoy(deNavidad([A533, A533I]), NAVIDAD));
  const [arriba, detalle] = t.split('Quién los dio');
  assert.doesNotMatch(arriba, /Otros avisos/);
  assert.match(detalle, /Otros avisos , INDECI: Cajamarca y La Libertad, hasta el jueves 24/);
  const otro = rojo('o', ['emergencia'], ['20', '10']);
  assert.match(texto(franjaHoy(feed([rojo('ll', ['lluvias'], ['20']), otro]), NOCHE)), /Lluvias: Piura\. Otros avisos: Huánuco\. Quién/);
  assert.match(texto(franjaHoy(feed([otro]), NOCHE)), /Otros avisos: Huánuco y Piura\. Quién/);
});

it('un rojo que su fuente publicó sin departamento sale en la franja: una amenaza de tsunami para todo el litoral', () => {
  // Sintético, con la forma en que quedan los mensajes del PTWC: nivel 3 y ningún lugar.
  const tsunami = { ...rojo('ptwc', ['sismo'], []), title: 'Amenaza de tsunami', institution: 'PTWC' };
  const solo = texto(franjaHoy(feed([tsunami]), NOCHE));
  assert.match(solo, /^Avisos oficiales en rojo ahora: Tsunami: su fuente no indica el departamento\. .*Tsunami , PTWC: su fuente no indica el departamento, hasta el/);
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
  // Ya rojo por incendios y mañana por lluvias: el segundo se dice en el detalle. El mismo peligro no se repite.
  const lima = { ...sube, detail: { zones: sube.detail.zones.map((z) => ({ ...z, levels: Object.fromEntries(Object.keys(z.levels).map((k) => [k, ['150101']])) })) } };
  assert.match(texto(franjaHoy(feed([INCENDIO, lima]), NOCHE)), /Incendios forestales: Lima\. Quién.*Llegan a rojo en los próximos días: Lluvias , SENAMHI: Lima, desde el lunes 21/);
  assert.doesNotMatch(texto(franjaHoy(feed([rojo('hoy', ['lluvias'], ['15']), lima]), NOCHE)), /próximos días/);
  // Dos de la misma institución: desde el que empieza antes.
  const desde = (id, dia) => ({ ...rojo(id, ['viento'], ['20']), valid: { from: `2026-12-${dia}T05:00:00Z`, until: '2026-12-25T04:59:00Z' } });
  for (const orden of [['22', '23'], ['23', '22']]) assert.match(texto(franjaHoy(feed(orden.map((x) => desde(`v${x}`, x))), NOCHE)), /Viento , SENAMHI: Piura, desde el martes 22, 00:00\./);
  // Uno que empieza mañana y cuya fuente no indica el departamento.
  const todo = { ...rojo('t', ['oleaje'], []), valid: { from: '2026-12-21T05:00:00Z', until: '2026-12-22T04:59:00Z' } };
  assert.match(texto(franjaHoy(feed([todo]), NOCHE)), /^Este sitio no leyó ningún aviso oficial vigente\. Llega a rojo en los próximos días: Oleaje: su fuente no indica el departamento\./);
});

it('con muchos departamentos dice cuántos, y los nombres van en el detalle', () => {
  const costa = ['20', '24', '14', '13', '02', '15', '07', '11', '04', '18', '23'];
  const t = texto(franjaHoy(feed([rojo('ll', ['lluvias'], costa), rojo('c', ['calor'], ['15'])]), NOCHE));
  assert.match(t, /Lluvias: 11 departamentos\. Calor: Lima\..*Lluvias , SENAMHI: Áncash, Arequipa, Callao, Ica,[^.]* y Tumbes, hasta el domingo 20/);
  assert.match(texto(franjaHoy(feed([rojo('ll', ['lluvias'], costa)]), NOCHE)), /Lluvias: 11 departamentos\./);
  assert.match(texto(franjaHoy(feed([rojo('ll', ['lluvias'], costa.slice(0, 10))]), NOCHE)), /Lluvias: Áncash, [^.]*Tumbes\./);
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
  // La lectura es de las 22:50 UTC: a las 12 horas todavía vale; un minuto después, no.
  assert.doesNotMatch(texto(franjaHoy(feed([]), Date.parse('2026-12-21T10:50:00Z'))), NO_SABE);
  assert.match(texto(franjaHoy(feed([]), Date.parse('2026-12-21T10:51:00Z'))), /la última lectura es de hace 12 h/);
  assert.match(texto(franjaHoy({ ...feed([]), generatedAt: undefined }, NOCHE)), NO_SABE);
});

it('una copia vieja no es una lectura de ahora, y una fuente que nunca da niveles no pone nada en duda', () => {
  const con = (...sources) => ({ ...feed([]), groups: [{ id: 'alertas', items: [], sources }] });
  const de = (copyAt, id = 'indeci-coen') => ({ ok: true, id, name: 'INDECI · COEN, boletines de avisos (servidor)', channel: 'relay-peru', copyAt });
  // La hora de la noche es 01:50 UTC del 21: 36 horas antes, las 13:50 del 19.
  assert.match(texto(franjaHoy(con(de('2026-12-19T13:50:00Z')), NOCHE)), /^Este sitio no leyó .*Leído hace 3 h; una parte, en una copia de hace 2 días/);
  assert.match(texto(franjaHoy(con(de('2026-12-19T13:49:00Z')), NOCHE)), /^No sabemos .*: lo último de una fuente \(INDECI · COEN, boletines de avisos\) es de hace 2 días\./);
  assert.match(texto(franjaHoy(con(de('2026-12-16T01:00:00Z'), de('2026-12-19T13:49:00Z'), { ok: true }), NOCHE)), /lo último de 2 fuentes .* es de hace 5 días/);
  assert.match(texto(franjaHoy(con(de('no es una fecha')), NOCHE)), /^No sabemos/);
  assert.match(texto(franjaHoy(con(de('2026-12-10T00:00:00Z', 'firms-focos'), { ok: false, id: 'usgs-sismos' }, { ok: true }), NOCHE)), /^Este sitio no leyó/);
  const caida = (name) => ({ ok: false, name });
  assert.match(texto(franjaHoy(con(caida('IGP · alertas (CENVUL)'), { ok: true }), NOCHE)), /1 de 2 fuentes de avisos no respondió \(IGP · alertas\)\./);
  assert.match(texto(franjaHoy(con(caida('A'), caida('B'), caida('C'), { ok: true }), NOCHE)), /3 de 4 fuentes de avisos no respondieron\./);
});

it('dos fuentes oficiales que no coinciden, y la DHN que todavía evalúa, ponen en duda que no haya rojo', () => {
  // El PDF dice naranja y la capa del SENAMHI, rojo (sourcefeed.py escribe ``levelConflict``).
  const naranja = { ...rojo('n', ['lluvias'], ['20']), severity: { rank: 2, label: 'Naranja' } };
  const con = (label) => texto(franjaHoy(feed([{ ...naranja, levelConflict: { label, basis: 'capa' } }]), NOCHE));
  assert.match(con('Nivel rojo'), /^No sabemos .*: otra fuente oficial da rojo a un aviso que aquí sale con un nivel menor\./);
  assert.match(con('Rojo'), /^No sabemos/);
  assert.match(con('Amarillo'), /^Ninguno/);
  // Si las zonas de esa capa ya lo pintan de rojo, no hay duda que agregar.
  const pintado = { ...naranja, levelConflict: { label: 'Rojo' }, detail: { zones: [{ from: '2026-12-20T05:00:00Z', until: '2026-12-21T04:59:59Z', levels: { 3: ['200101'] } }] } };
  assert.doesNotMatch(texto(franjaHoy(feed([pintado]), NOCHE)), /Puede haber más/);
  // Sintético, con la forma en que queda hoy un boletín de la DHN: un reporte de un sismo ya ocurrido.
  const dhn = (date) => ({ id: 'dhn', kind: 'reporte', title: 'DHN · boletín: se intensifica vigilancia', institution: 'DHN', hazards: ['sismo'], date, occurred: date, levelStatus: { code: 'en-evaluacion' }, geo: { places: [] } });
  assert.match(texto(franjaHoy(feed([dhn('2026-12-20T01:50:00Z')]), NOCHE)), /^No sabemos .*: la DHN todavía evalúa si un sismo genera un tsunami\./);
  assert.match(texto(franjaHoy(feed([dhn('2026-12-20T01:49:00Z')]), NOCHE)), /^Este sitio no leyó/);
});

it('un río en rojo por poca agua no se lee como inundación, ni un tsunami como un sismo', () => {
  assert.equal(motivoDe({ hazards: ['sequia'], title: 'SENAMHI · aviso hidrológico N° 1900 (nivel rojo): descenso del nivel del río Amazonas' }), 'Falta de agua');
  assert.equal(motivoDe({ hazards: ['sismo'], title: 'DHN · Alarma de tsunami en el litoral' }), 'Tsunami');
  assert.equal(motivoDe({ hazards: ['sismo'], title: 'Sismo de magnitud 7' }), 'Sismo');
});

it('con rojo a la vista también dice si puede haber más', () => {
  const t = texto(franjaHoy(feed([INCENDIO], 14, 15), NOCHE));
  assert.match(t, /^Avisos oficiales en rojo ahora, .*Puede haber más: 1 de 15 fuentes de avisos no respondió\./);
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
    assert.match(t, /No se pudieron leer los avisos oficiales/);
    assert.doesNotMatch(t, /no hay avisos|ninguno/i);
  }
  assert.match(texto(franjaHoy(undefined, NOCHE)), /Leyendo/);
});
