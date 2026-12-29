// «Para mirar»: cada enfermedad abre su propia sala diaria del CDC.
import assert from 'node:assert/strict';
import test from 'node:test';
import { mirar } from '../../../public/assets/js/tablero/mirar.js';

globalThis.document ??= { baseURI: 'https://x.pe/' };
const SALA = 'https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf=';
const enlaces = (id) => [...mirar(id).toString().matchAll(/href="([^"]+)"/g)].map((m) => m[1]);

test('dengue y leptospirosis no comparten enlace', () => {
  assert.deepEqual(enlaces('salud'), [`${SALA}dengue`]);
  assert.deepEqual(enlaces('enfermedades'), [`${SALA}leptospirosis`]);
});
