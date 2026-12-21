// Mapa de las regiones Niño (public/assets/js/map.js). Se corre con `node --test` (la lanza tests/test_alert_map.py).
import assert from 'node:assert/strict';
import { it } from 'node:test';

globalThis.document ??= { baseURI: 'https://observatorio.example/', addEventListener() {} };
const { color, legendHtml } = await import('../../../public/assets/js/map.js');

// La escala RdBu de ColorBrewer en pasos de 0,5 °C hasta +2 y de 1 °C después (map.js, STEPS). En diciembre de 2026
// Niño 1+2 semanal estuvo en +6,40 °C (NOAA OISST): su caja usa el tono «más de +4 °C», que la barra de antes
// (un degradado de −2 a +4 °C) no tenía.
it('la leyenda tiene cada tono que pinta las cajas, en orden, y nombra el de más de +4 °C', () => {
  const out = String(legendHtml());
  const swatches = [...out.matchAll(/background:(#[0-9a-f]{6})/g)].map((m) => m[1]);
  const byValue = [-3, -1.75, -1.25, -0.75, 0, 0.75, 1.25, 1.75, 2.5, 3.5, 6.4].map(color);
  assert.equal(swatches.length, 11);
  assert.deepEqual(swatches, byValue);
  assert.equal(color(6.4), '#3f0010');
  assert.equal(color(4), color(3.5)); // el borde +4 °C exacto queda en el paso de +3 a +4
  assert.notEqual(color(4.01), color(4));
  assert.match(out, /title="más de \+4 °C"/);
  assert.match(out, /title="−2 °C o menos"/);
  assert.match(out, /title="de \+0,5 a \+1 °C"/);
});
