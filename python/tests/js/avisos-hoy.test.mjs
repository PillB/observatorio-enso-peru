// La franja de avisos de hoy de la portada (public/assets/js/avisos-hoy.js) y el orden de los avisos en «Mi zona». Se
// corre con `node --test` (la lanza tests/test_avisos_hoy.py).
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { it } from 'node:test';

import { franjaHoy, motivoDe, nivelesHoy } from '../../../public/assets/js/avisos-hoy.js';
import { alertList, byLevelHere } from '../../../public/assets/js/zona.js';

// Aviso real del SENAMHI, como salió en data/feed.json el 20-12-2026. Las zonas rojas de ese día, leídas a mano en el
// archivo: Cajamarca, Lambayeque, Piura y Tumbes; el aviso toca otros 11 departamentos con naranja o amarillo.
const A522 = JSON.parse(fs.readFileSync(new URL('../fixtures/alertas-mapa/aviso-senamhi-522-2026-zonas.json', import.meta.url)));
const NOCHE = Date.parse('2026-12-21T01:50:00Z'); // 20:50 del 20 de diciembre en Lima
const feed = (items, ok = 1, total = 1) => ({ generatedAt: '2026-12-20T22:50:00Z', groups: [{ id: 'alertas', items, sources: Array.from({ length: total }, (_, i) => ({ ok: i < ok })) }] });
const texto = (h) => String(h).replace(/<[^>]+>/g, '').replace(/\s+/g, ' ').trim();

// Sintético: un aviso de incendios forestales en rojo para Lima, con la forma de los del SENAMHI.
const INCENDIO = { id: 'fwi', kind: 'pronostico', title: 'SENAMHI · peligro extremo de incendios forestales (índice FWI > 97): Lima', institution: 'SENAMHI', hazards: ['incendio'],
  date: '2026-12-20T14:00:00Z', valid: { from: '2026-12-20T05:00:00Z', until: '2026-12-21T04:59:00Z' }, severity: { scale: 'fwi', rank: 3, label: 'Extremo' }, geo: { places: [{ code: '15' }] } };

it('cuenta los departamentos en rojo de ahora, no todos los que toca el aviso', () => {
  const n = nivelesHoy(feed([A522]), NOCHE);
  assert.deepEqual(n[3], ['06', '14', '20', '24']);
  assert.equal(n[3].length + n[2].length + n[1].length, 15);
});

it('dice de qué es cada rojo: un incendio forestal en Lima no se lee como lluvias en Lima', () => {
  const t = texto(franjaHoy(feed([A522, INCENDIO]), NOCHE));
  assert.match(t, /en rojo ahora, en zonas de 5 departamentos\./);
  assert.match(t, /Lluvias: Cajamarca, Lambayeque, Piura y Tumbes\./);
  assert.match(t, /Incendios forestales: Lima\./);
  assert.match(t, /115 \(Defensa Civil\)/);
});

it('el motivo es el de los avisos de ahora, no el de uno que ya venció', () => {
  const lluviaVencida = { ...INCENDIO, id: 'v', title: 'Aviso de lluvias', hazards: ['lluvias'], valid: { from: '2026-12-19T05:00:00Z', until: '2026-12-20T04:59:00Z' } };
  assert.deepEqual([...nivelesHoy(feed([lluviaVencida, INCENDIO]), NOCHE).motivos], [['Incendios forestales', ['15']]]);
});

it('un aviso que llegó sin clasificar se busca por su título', () => {
  assert.equal(motivoDe([{ hazards: [], title: 'SENAMHI · aviso de precipitaciones para 24 horas, nivel 4: Piura' }]), 'Lluvias');
  assert.equal(motivoDe([{ hazards: ['emergencia'], title: 'Aviso meteorológico N° 533 del SENAMHI' }]), 'Otros avisos');
});

it('un aviso vencido no deja la portada en rojo, y uno que empieza mañana no cuenta como de hoy', () => {
  assert.deepEqual(nivelesHoy(feed([A522]), Date.parse('2026-12-28T12:00:00Z'))[3], []);
  const antes = nivelesHoy(feed([A522]), Date.parse('2026-12-18T04:00:00Z'));
  assert.deepEqual([antes[3], antes.luego], [[], ['06', '14', '20', '24']]);
});

it('sin rojo no tranquiliza, y dice cuántas fuentes faltaron', () => {
  const t = texto(franjaHoy(feed([], 13, 15), NOCHE));
  assert.match(t, /Ahora no hay avisos oficiales en rojo\. Eso no quiere decir que no haya peligro\./);
  assert.match(t, /2 de 15 fuentes de avisos no respondieron/);
  assert.match(texto(franjaHoy(feed([], 14, 15), NOCHE)), /1 de 15 fuentes de avisos no respondió/);
});

it('si no se pudo leer, o ninguna fuente contestó, no dice que no hay rojo', () => {
  for (const f of [null, feed([], 0, 15), feed([A522], 0, 15)]) {
    const t = texto(franjaHoy(f, NOCHE));
    assert.match(t, /No se pudieron leer los avisos oficiales/);
    assert.doesNotMatch(t, /no hay avisos/i);
  }
  assert.match(texto(franjaHoy(undefined, NOCHE)), /Leyendo/);
});

// Sintético: avisos sin zonas que tocan Piura, con el nivel que se indica (null: sin nivel).
const aviso = (n, rank) => ({ title: `Aviso ${n}`, institution: 'SENAMHI', url: 'https://www.senamhi.gob.pe/', date: '2026-12-24T12:00:00Z',
  severity: rank === null ? null : { rank, label: ['Verde', 'Amarillo', 'Naranja', 'Rojo'][rank] }, geo: { places: [{ code: '20' }] } });
const titulos = (h) => [...String(h).matchAll(/>(Aviso \d+)</g)].map((m) => m[1]);

it('«Mi zona» pone primero el rojo aunque llegue noveno, y entre iguales respeta el orden de la fuente', () => {
  const ocho = [1, null, 1, 2, 1, 2, 1, 0].map((r, i) => aviso(i + 1, r));
  const html = alertList([...ocho, aviso(9, 3)], '20', NOCHE);
  assert.deepEqual(titulos(html), ['Aviso 9', 'Aviso 4', 'Aviso 6', 'Aviso 1', 'Aviso 3', 'Aviso 5', 'Aviso 7', 'Aviso 8']);
  assert.match(texto(html), /Y 1 más en Noticias/);
  assert.equal(byLevelHere(ocho, '20', NOCHE).at(-1).title, 'Aviso 2'); // sin nivel, al final
});

it('«Mi zona» nunca deja un rojo detrás de «y tantos más»', () => {
  const html = alertList([aviso(1, 1), ...Array.from({ length: 10 }, (_, i) => aviso(i + 2, 3))], '20', NOCHE);
  assert.equal(titulos(html).length, 10);
  assert.match(texto(html), /Y 1 más en Noticias/);
});
