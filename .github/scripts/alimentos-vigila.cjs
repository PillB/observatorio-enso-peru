// Vigilancia de los datos de «Alimentos» (docs/tablero/alimentos-periodos.md). Cómo avisa está en fuentes-vigila.cjs.
//
// Las pruebas (python/tests/js/alimentos-vigila.test.mjs) le pasan un `github` de mentira.
'use strict';

const { vigilante } = require('./fuentes-vigila.cjs');

module.exports = { run: vigilante({
  id: 'alimentos', nombre: 'Alimentos', rama: 'data-alimentos', maxHoras: 6,
  guia: 'docs/tablero/alimentos-periodos.md, «Si algo falla»',
  mirar: 'el trabajo «alimentos» de tablero.yml y el reloj (docs/tablero/reloj-respaldo.md)',
}) };
