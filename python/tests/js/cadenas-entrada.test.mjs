// Desde qué alimentos se abre «Ruta de los alimentos»: node --test python/tests/js/cadenas-entrada.test.mjs
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';

const SITIO = new URL('../../../public/assets/', import.meta.url);
const { aLaRuta, suRuta } = await import(new URL('js/tablero/cadenas/entrada.js', SITIO));
const lee = async (ruta) => JSON.parse(await readFile(new URL(ruta, SITIO), 'utf8'));

test('cada alimento de la ruta se abre desde el suyo en «Alimentos», y los demás no ofrecen lo que no hay', async () => {
  const { alimentos } = await lee('tablero/alimentos/precios.json'), { origenes, nodos } = await lee('tablero/cadenas/cadenas.json');
  const a = (enlace) => /href="#\/publico\/cadenas\/([a-z]+)"/.exec(String(enlace))?.[1];
  const abren = alimentos.map(({ n }) => [n, a(suRuta(n))]).filter(([, va]) => va);
  for (const { n } of alimentos) assert.equal(a(aLaRuta(n)), a(suRuta(n)), `${n}: la ficha y el renglón van al mismo sitio`);
  const enLaRuta = new Map(origenes.map(({ nodo }) => [nodo.replace('abasto-', ''), nodos.find((x) => x.id === nodo).nombre]));
  assert.deepEqual(abren.map(([, va]) => va).sort(), [...enLaRuta.keys()].sort());
  for (const [n, va] of abren) assert.ok(enLaRuta.get(va).toLowerCase().includes(n.toLowerCase()), `${n} abre ${va}, que es ${enLaRuta.get(va)}`);
});

test('el nombre de un alimento que no está no se confunde con algo del lenguaje', () => {
  for (const n of ['Pollo', 'constructor', '']) assert.equal(`${aLaRuta(n)}${suRuta(n)}`, '');
});
