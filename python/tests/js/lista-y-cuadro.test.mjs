// La lista por partes (lib/lista-larga.js), el orden de los avisos (alertmap.js) y el sitio del cuadro (lib/cuadro.js).
import { test as it } from 'node:test';
import assert from 'node:assert/strict';

globalThis.document ??= { baseURI: 'https://ejemplo.pe/', addEventListener() {} };
const { cuenta } = await import('../../../public/assets/js/lib/lista-larga.js');
const { junto, alrededor, anota } = await import('../../../public/assets/js/lib/cuadro.js');
const { orderItems, itemsLeft } = await import('../../../public/assets/js/alertmap.js');

it('siempre dice cuántas de cuántas', () => {
  assert.equal(cuenta(20, 2466, ['noticia', 'noticias']), 'Se muestran 20 de 2466 noticias');
  assert.equal(cuenta(1, 1, ['aviso', 'avisos']), 'Se muestran 1 de 1 aviso');
});

const NOW = Date.parse('2026-12-24T20:00:00Z');
const aviso = (id, rank, horas, extra = {}) => ({ id, title: id, institution: 'SENAMHI', kind: 'pronostico', date: new Date(NOW - horas * 36e5).toISOString(),
  severity: rank === null ? null : { rank, label: 'x' }, geo: { places: [{ code: '20', level: 'departamento' }] },
  valid: { from: new Date(NOW - horas * 36e5).toISOString(), until: new Date(NOW + 9e6).toISOString() }, ...extra });

it('los avisos: vigentes antes que pasados, el nivel más alto antes, lo más nuevo antes; y qué falta', () => {
  const items = [aviso('amarillo', 1, 1), aviso('sin', null, 1), aviso('rojo-viejo', 3, 30), aviso('rojo', 3, 2), aviso('naranja', 2, 1),
    aviso('vencido', 3, 5, { valid: { from: '2026-12-20T05:00:00Z', until: '2026-12-21T05:00:00Z' } }),
    aviso('mañana', 3, 1, { valid: { from: '2026-12-25T05:00:00Z', until: '2026-12-26T05:00:00Z' } })];
  const ids = orderItems(items, {}, NOW).map((i) => i.id);
  assert.deepEqual(ids, ['rojo', 'rojo-viejo', 'mañana', 'naranja', 'amarillo', 'sin', 'vencido']);
  assert.equal(items[0].id, 'amarillo', 'no cambia la lista que recibe');
  assert.equal(itemsLeft(items, {}, NOW), 'Quedan 7: 3 en rojo, 1 en naranja, 1 en amarillo, 1 sin nivel de aviso y 1 reporte o aviso pasado.');
  assert.equal(itemsLeft([aviso('a', 3, 1)], {}, NOW), 'Queda 1 en rojo.');
  assert.equal(itemsLeft([aviso('a', 2, 1), aviso('b', 2, 1)], {}, NOW), 'Quedan 2 en naranja.');
});

const VENTANAS = [[320, 640], [390, 844], [1366, 768], [683, 384]];
const [ANCHO, ALTO] = [300, 160];

/** 64 puntos repartidos por la ventana, con sus bordes. */
const puntos = (vw, vh) => Array.from({ length: 64 }, (_, i) => [(vw * (i % 8)) / 7, (vh * Math.floor(i / 8)) / 7]);
const cabe = (s, vw, vh) => Math.min(s.left, s.top, vw - s.left - ANCHO, vh - s.top - ALTO) >= 0;
const cruza = (s, r) => Math.min(r.right - s.left, s.left + ANCHO - r.left, r.bottom - s.top, s.top + ALTO - r.top) > 0;

it('el cuadro cabe en la ventana desde cualquier punto, y si hay lugar no tapa la forma', () => {
  for (const [vw, vh] of VENTANAS) {
    for (const [x, y] of puntos(vw, vh)) {
      const donde = `${vw}×${vh} ${x},${y}`;
      assert.ok(cabe(junto(x, y, ANCHO, ALTO, vw, vh), vw, vh), `junto ${donde}`);
      const forma = { left: x, top: y, right: Math.min(vw, x + 60), bottom: Math.min(vh, y + 70) };
      const a = alrededor(forma, ANCHO, ALTO, vw, vh);
      assert.ok(cabe(a, vw, vh), `alrededor ${donde}`);
      assert.equal(cruza(a, forma) && vh >= 640, false, `tapa la forma ${donde}`);
    }
  }
});

it('por dónde llega la persona: una tecla sola de mayúsculas no cuenta como teclado', () => {
  const reg = { por: 'key' };
  anota({ type: 'pointerdown' }, reg);
  assert.equal(reg.por, 'pointer');
  anota({ type: 'keydown', key: 'Shift' }, reg);
  assert.equal(reg.por, 'pointer');
  anota({ type: 'keydown', key: 'Tab' }, reg);
  assert.equal(reg.por, 'key');
});

const { prepare, tipHtml, detailMarkup } = await import('../../../public/assets/js/alertmap.js');
const GEO = { lonLat: { lon0: -81.45, lat1: 0.05, k: 40, cos: 0.986286 } };
const preparados = (items) => prepare({ groups: [{ id: 'alertas', items }] }, NOW).alerts;

it('el cuadro de un departamento nombra dos avisos y dice cuántos más hay', () => {
  const de = (n) => preparados(Array.from({ length: n }, (_, i) => aviso(`a${i}`, 2, i + 1)));
  const cuatro = String(tipHtml('Piura', de(4)));
  assert.equal(cuatro.split('class="amap-tip-t"').length - 1, 2);
  assert.match(cuatro, /y 2 más/);
  assert.doesNotMatch(String(tipHtml('Piura', de(2))), /más<\/p>/);
});

it('un punto es del departamento de su distrito; sin distrito, del único que nombra el aviso, y si nombra dos, de ninguno', () => {
  const punto = (name, district) => ({ kind: 'estacion', name, lat: -5.1, lon: -80.1, ...(district ? { district } : {}) });
  const dos = { places: [{ code: '20', level: 'departamento' }, { code: '24', level: 'departamento' }] };
  const out = detailMarkup(GEO, preparados([
    aviso('a', 3, 1, { geo: dos, detail: { points: [punto('Con distrito', '240101'), punto('Sin saberse')] } }),
    aviso('b', 2, 1, { detail: { points: [punto('Del único')] } }),
  ]), {});
  const dep = (name) => out.match(new RegExp(`data-dep="(\\d*)" data-tip="${name}\\n`))[1];
  assert.deepEqual(['Con distrito', 'Sin saberse', 'Del único'].map(dep), ['24', '', '20']);
});

it('las provincias se dibujan debajo de los distritos, y en el departamento elegido las quebradas conservan sus puntitos', () => {
  const districts = { 200101: { d: 'M5 5h2v2z' }, 2002: { d: 'M0 0h9v9z' } };
  // La provincia es roja y el distrito amarillo: se dibuja primero por ser más grande, no por su nivel.
  const out = detailMarkup(GEO, preparados([aviso('a', 1, 1, { detail: { areas: [{ code: '200101', name: 'Piura', n: 2 }] } }),
    aviso('b', 3, 1, { detail: { areas: [{ code: '2002', name: 'Ayabaca', kind: 'provincia' }] } })]), { dep: '20' }, { districts });
  assert.ok(out.indexOf('M0 0h9v9z') < out.indexOf('M5 5h2v2z'), out);
  assert.match(out, /<path d="M5 5h2v2z" style="fill:url\(#amap-queb\)"><\/path>/);
});
