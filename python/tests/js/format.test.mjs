// Formatos de lib/format.js que leen las personas.
import assert from 'node:assert/strict';
import { it } from 'node:test';

import { fmtDecimales, fmtIssued, fmtNumber, fmtValue, weekAge } from '../../../public/assets/js/lib/format.js';

// La semana de OISST del lunes 7 de diciembre se veía el 19 como «hace 12 días» junto a un «Al día» (informe UX).
it('la semana de OISST dice si sigue siendo la última que publicó NOAA', () => {
  assert.equal(weekAge(12), 'hace 12 días: es la última; NOAA publica cada lunes');
  assert.equal(weekAge(16), 'hace 16 días: es la última; NOAA publica cada lunes');
  assert.equal(weekAge(17), 'hace 17 días: NOAA ya debió publicar una más nueva');
  assert.equal(weekAge(null), '');
});

// Sintético. Los avisos hidrológicos decían «29 de diciembre de 2026 a las 12:00 a. m.»: la capa solo da el día.
it('un aviso del que solo se sabe el día no dice una hora', () => {
  assert.equal(fmtIssued('2026-12-29T05:00:00Z'), '29 de diciembre de 2026');
  assert.equal(fmtIssued('2026-12-29'), '29 de diciembre de 2026');
  assert.match(fmtIssued('2026-12-29T05:01:00Z'), /29 de diciembre de 2026.*12:01/);
  assert.match(fmtIssued('2026-12-28T23:57:00Z'), /28 de diciembre de 2026.*6:57/);
  assert.equal(fmtIssued('mal formada'), '—');
  // El mediodía de Lima es «solo el día» en las capas que lo escriben así, y una hora de verdad en las demás.
  for (const capa of ['news-senamhi-quebradas', 'news-senamhi-hidrologicos', 'news-igp-cenvul-boletines'])
    assert.equal(fmtIssued('2026-12-29T17:00:00Z', capa), '29 de diciembre de 2026');
  assert.match(fmtIssued('2026-12-29T17:00:00Z', 'news-indeci-coen'), /12:00/);
  assert.match(fmtIssued('2026-12-29T17:30:00Z', 'news-senamhi-quebradas'), /12:30/);
});

// Valores escritos a mano: coma decimal, punto de miles desde cinco cifras y redondeo hacia afuera.
it('un número se escribe igual la primera vez y las siguientes, y un formato no se mezcla con otro', () => {
  for (let vuelta = 0; vuelta < 2; vuelta++) {
    assert.equal(fmtNumber(12345.678), '12.346');
    assert.equal(fmtNumber(1234), '1234');
    assert.equal(fmtNumber(12.5, 1), '12,5');
    assert.equal(fmtNumber(12, 1), '12');
    assert.equal(fmtDecimales(12, 1, 1), '12,0');
    assert.equal(fmtDecimales(3.456, 2, 2), '3,46');
    assert.equal(fmtValue(-1.375, 'degC'), '−1,38\u202f°C');
    assert.equal(fmtNumber(NaN), 'N/D');
  }
});
