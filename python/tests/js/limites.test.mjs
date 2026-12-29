// «Usar mi ubicación» (public/assets/js/lib/limites.js): en qué distrito cae un punto. La verdad es ajena al sitio: las
// capitales de distrito del INEI y del IGN (python/enso/data/lugares.json.gz) y los límites que publica el INDECI
// (mapa.json). Se corre con `node --test` (la lanza tests/test_zona.py).
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { it } from 'node:test';

import { FUERA_KM, anillos, distancia, distritosEn } from '../../../public/assets/js/lib/limites.js';

const lee = (p) => JSON.parse(readFileSync(new URL(`../../../public/assets/${p}`, import.meta.url), 'utf8'));
const mapa = lee('historico/mapa.json'), { lonLat } = lee('peru-map.json');
const en = (lat, lon, n) => distritosEn(mapa, lonLat, lat, lon, n);

it('en los pueblos que no se ofrecían a sí mismos, el primero es el suyo', () => {
  // Hasta el 28-12-2026 Catacaos ofrecía La Arena, Veintiseis de Octubre y Cura Mori; Sullana, Bellavista, Salitral y
  // Miguel Checa: se medía al punto central, que en un distrito grande queda a kilómetros del pueblo.
  for (const [lugar, code, lat, lon] of [['Catacaos', '200105', -5.2667, -80.6833], ['Sullana', '200601', -4.9039, -80.6853],
    ['Plaza Mayor de Lima', '150101', -12.0459, -77.0306], ['Castilla', '200104', -5.2, -80.618]]) {
    assert.deepEqual(en(lat, lon)[0], { code, km: 0 }, lugar);
  }
});

it('la capital de un distrito está en su distrito o entre los tres que se ofrecen', () => {
  const G = JSON.parse(gunzipSync(readFileSync(new URL('../../enso/data/lugares.json.gz', import.meta.url))));
  let n = 0, primero = 0;
  const mal = [];
  for (const [code, lugares] of Object.entries(G.districts)) {
    const cap = lugares.find((x) => x[3] === 'capital de distrito');
    if (!cap || !mapa.districts[code] || (n += 1) % 4) continue; // una de cada cuatro: 450 capitales
    const cerca = en(cap[2] / G.scale, cap[1] / G.scale).map((d) => d.code);
    if (cerca[0] === code) primero++;
    if (!cerca.includes(code)) mal.push([code, cerca]);
  }
  assert.ok(n > 1700, n);
  assert.ok(mal.length <= 1, JSON.stringify(mal));
  assert.ok(primero / Math.floor(n / 4) > 0.9, `${primero} de ${Math.floor(n / 4)}`);
});

it('ordena por la distancia al límite, y fuera del Perú no ofrece ninguno', () => {
  const kms = en(-5.2667, -80.6833, 5).map((d) => d.km);
  assert.equal(kms.length, 5);
  assert.deepEqual(kms, [...kms].sort((a, b) => a - b));
  assert.ok(kms[1] > 0 && kms[4] < 25, JSON.stringify(kms));
  // Frente a la playa de Paita, a unos kilómetros de la costa: sigue siendo Paita.
  assert.equal(en(-5.08, -81.16)[0].code, '200501');
  for (const [lat, lon] of [[40.4, -3.7], [-12, -90], [-33.4, -70.6], [NaN, 1], [-12, undefined], [-120, -77]]) assert.deepEqual(en(lat, lon), [], `${lat},${lon}`);
  assert.deepEqual(distritosEn(null, lonLat, -12, -77), []);
  assert.deepEqual(distritosEn(mapa, null, -12, -77), []);
  assert.ok(FUERA_KM < 100);
});

it('lee los trazos relativos y sabe cuánto falta para entrar', () => {
  // Un cuadrado de lado 10 con un hueco de lado 2, a mano: M absoluto y pasos relativos, como los de mapa.json.
  const d = 'M0 0l10 0 0 10 -10 0zM4 4l2 0 0 2 -2 0z';
  assert.equal(anillos(d).length, 2);
  assert.deepEqual(anillos(d)[0], [[0, 0], [10, 0], [10, 10], [0, 10]]);
  assert.equal(distancia(d, 1, 1), 0);
  assert.equal(distancia(d, 5, 5), 1); // en el hueco: a 1 del borde
  assert.equal(distancia(d, 13, 14), 5); // a 3 y 4 de la esquina: 5
  assert.equal(distancia('', 0, 0), Infinity);
});
