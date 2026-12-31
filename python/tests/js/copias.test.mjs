// Lo que el sitio dice de una copia de los avisos del SENAMHI (public/assets/js/lib/copias.js). Se corre con `node --test`
// (la lanza tests/test_js_sueltas.py).
import assert from 'node:assert/strict';
import { it } from 'node:test';

import { prepare } from '../../../public/assets/js/alertmap.js';
import { faltaPorLectura } from '../../../public/assets/js/avisos-hoy.js';
import { copiadas, deQuien, faltan, notas } from '../../../public/assets/js/lib/copias.js';

globalThis.document ??= { baseURI: 'https://observatorio.example/' };

// Las filas que publica el sitio con la copia real del INDECI del 28-12-2026 a las 21:25 UTC, que ya había terminado, y con la del
// 26-12-2026 a las 02:00 UTC, que aún regía (tests/test_respaldos.py).
const QUEBRADAS = { id: 'senamhi-quebradas', name: 'SENAMHI · avisos de activación de quebradas (GeoServer IDESEP del SENAMHI)', url: 'https://www.senamhi.gob.pe/', latest: null, copyFrom: 'INDECI' };
const RECHAZADA = { ...QUEBRADAS, ok: false, error: 'ConnectTimeout: timed out', noticeDay: '2026-12-27',
  copyRejected: 'su último aviso es del 27 de diciembre y terminó el 28 de diciembre a las 12:00' };
const SIRVE = { ...QUEBRADAS, ok: true, noticeDay: '2026-12-25' };
const DIRECTA = { id: 'senamhi-lluvias', name: 'SENAMHI · avisos de lluvias', ok: true, latest: null };
const ICONOS = ['', ''];
const texto = (h) => String(h).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();

it('una copia que ya terminó se dice como un dato que falta, con el porqué', () => {
  const t = texto(notas([RECHAZADA, DIRECTA], ICONOS));
  assert.match(t, /^Falta lo que dice ahora el SENAMHI \(avisos de activación de quebradas\): no se pudo leer de su servidor y la copia del INDECI no sirve/);
  assert.match(t, /es del 27 de diciembre y terminó el 28 de diciembre a las 12:00\./);
  assert.match(t, /Un lugar sin color puede tener un aviso\./);
  assert.doesNotMatch(t, /se leyó de una copia/);
  assert.equal(faltan([RECHAZADA, SIRVE, DIRECTA]).length, 1);
});

it('sin la copia del INDECI, la que no sirve es la que guardó el sitio', () => {
  const { copyFrom, ...propia } = RECHAZADA;
  assert.match(faltan([propia])[0], /y la última copia guardada no sirve/);
});

it('una fuente caída sin ninguna copia también se dice en el mapa', () => {
  const caida = (id, name) => ({ id, name, ok: false, error: 'ConnectTimeout: timed out' });
  const incendios = caida('senamhi-incendios', 'SENAMHI · peligro de incendios forestales, índice FWI (GeoServer IDESEP del SENAMHI)');
  const dhn = caida('dhn-avisos', 'DHN · avisos especiales de oleaje y de viento');
  const una = texto(notas([DIRECTA, incendios], ICONOS));
  assert.match(una, /^No hay una lectura completa y al día de: SENAMHI · peligro de incendios forestales, índice FWI\. Un lugar sin color puede tener un aviso\./);
  assert.doesNotMatch(una, /copia/);
  assert.deepEqual(faltan([DIRECTA, incendios, RECHAZADA, dhn]).map((t) => t.slice(0, 40)), ['Falta lo que dice ahora el SENAMHI (avis', 'No hay una lectura completa y al día de:']);
  assert.match(faltan([DIRECTA, incendios, dhn])[0], /índice FWI; DHN · avisos especiales de oleaje y de viento\.$/);
  // Los focos de calor y los sismos medidos no dan un nivel, y si no respondió ninguna el mapa lo dice en su propio recuadro.
  assert.deepEqual(faltan([DIRECTA, caida('firms-focos', 'NASA FIRMS'), caida('usgs-sismos', 'USGS')]), []);
  assert.deepEqual(faltan([incendios, dhn]), []);
});

it('una copia que sirve se llama copia, con la institución y el día de su aviso', () => {
  assert.equal(deQuien(SIRVE), 'copia del INDECI con el aviso del 25 de diciembre');
  const t = texto(notas([SIRVE, DIRECTA], ICONOS));
  assert.equal(t, 'El servidor del SENAMHI no respondió y esto se leyó de una copia: avisos de activación de quebradas (copia del INDECI con el aviso del 25 de diciembre).');
  assert.equal(deQuien({ ...SIRVE, noticeDay: undefined }), 'copia del INDECI');
});

it('lo leído del SENAMHI no lleva ninguna nota', () => {
  assert.equal(texto(notas([DIRECTA], ICONOS)), '');
  assert.deepEqual([deQuien(DIRECTA), deQuien(RECHAZADA), copiadas([DIRECTA, RECHAZADA])], ['', '', '']);
});

it('la portada, Mi zona y el mapa saben que falta la fuente: sin avisos no es calma', () => {
  const feed = (...sources) => ({ generatedAt: '2026-12-28T21:25:00Z', groups: [{ id: 'alertas', items: [], sources }] });
  const now = Date.parse('2026-12-28T21:40:00Z');
  assert.deepEqual(faltaPorLectura(feed(DIRECTA, SIRVE), now), []);
  assert.match(faltaPorLectura(feed(DIRECTA, RECHAZADA), now).join(' '), /1 de 2 fuentes de avisos no respondió.*quebradas/);
  const { sources } = prepare(feed(DIRECTA, RECHAZADA), now);
  assert.deepEqual([sources.ok, sources.total], [1, 2]);
  assert.match(texto(notas(sources.filas, ICONOS)), /puede tener un aviso/);
});
