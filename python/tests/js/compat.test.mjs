// Lo que un teléfono de hace pocos años no entiende. Una expresión regular que el motor no conoce es un error de sintaxis: el
// módulo entero no carga y el sitio se queda en «Cargando…». El Chromium de las pruebas la acepta, así que no lo muestra.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';

const PUBLIC = join(import.meta.dirname, '../../../public');
/** «(?<=» y «(?<!» llegaron a Safari en la versión 16.4 (marzo de 2023). */
const LOOKBEHIND = /\(\?<[=!]/;

test('ninguna página usa una expresión regular que Safari 16.3 no entiende', () => {
  const files = readdirSync(PUBLIC, { recursive: true }).filter((f) => /\.(js|mjs|html)$/.test(f));
  assert.ok(files.length > 20, 'se leyeron los archivos del sitio');
  const code = (f) => readFileSync(join(PUBLIC, f), 'utf8').split('\n').filter((l) => !/^\s*(\/\/|\/?\*)/.test(l)).join('\n');
  assert.deepEqual(files.filter((f) => LOOKBEHIND.test(code(f))), []);
});
