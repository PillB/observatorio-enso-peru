// Vigilancia de «Ruta de los alimentos» (docs/tablero/cadenas/operacion.md). Cómo avisa está en fuentes-vigila.cjs.
//
// Su estado trae, además de las fuentes, las dos etapas propias: sellar el pronóstico del lunes y armar el documento.
'use strict';

const { vigilante } = require('./fuentes-vigila.cjs');

module.exports = { run: vigilante({
  id: 'cadenas', nombre: 'Ruta de los alimentos', rama: 'data-cadenas', maxHoras: 12,
  guia: 'docs/tablero/cadenas/operacion.md, «Si algo falla»',
  mirar: 'la corrida de cadenas-datos.yml',
}) };
