// Formatos de lib/format.js que leen las personas.
import assert from 'node:assert/strict';
import { it } from 'node:test';

import { weekAge } from '../../../public/assets/js/lib/format.js';

// La semana de OISST del lunes 7 de diciembre se veía el 19 como «hace 12 días» junto a un «Al día» (informe UX).
it('la semana de OISST dice si sigue siendo la última que publicó NOAA', () => {
  assert.equal(weekAge(12), 'hace 12 días: es la última; NOAA publica cada lunes');
  assert.equal(weekAge(16), 'hace 16 días: es la última; NOAA publica cada lunes');
  assert.equal(weekAge(17), 'hace 17 días: NOAA ya debió publicar una más nueva');
  assert.equal(weekAge(null), '');
});
