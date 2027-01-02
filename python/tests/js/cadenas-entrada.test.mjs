// Desde qué alimentos se abre «Ruta de los alimentos»: node --test python/tests/js/cadenas-entrada.test.mjs
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';

const SITIO = new URL('../../../public/assets/', import.meta.url);
const { aLaRuta, deDondeViene, suRuta } = await import(new URL('js/tablero/cadenas/entrada.js', SITIO));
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
  for (const n of ['Pollo', 'constructor', '']) assert.equal(`${aLaRuta(n)}${suRuta(n)}${deDondeViene(n)}`, '');
});

test('el enlace se nombra con lo que se ve, y en la tarjeta dice de qué alimento es', () => {
  const lee = (e) => /aria-label="([^"]+)"[^>]*>([^<]+)</.exec(String(e)).slice(1);
  assert.deepEqual([aLaRuta, suRuta, deDondeViene].map((f) => lee(f('Limón'))), [['Ruta de los alimentos: limón', 'Ruta de los alimentos'], ['De dónde viene: limón', 'De dónde viene'], ['De dónde viene el limón', 'De dónde viene el limón']]);
});

test('donde se lee que de algo llega menos a Lima se abre la ruta de ese mismo alimento, y las demás tarjetas no la ofrecen', async () => {
  const [{ revisa }, { secciones }, { VACIA }] = await Promise.all(['publico/alimentos-documento.js', 'publico/alimentos-vistas.js', 'pantallas-suyas.js'].map((m) => import(new URL(`js/tablero/${m}`, SITIO))));
  const crudo = await lee('tablero/alimentos/precios.json'), pais = await lee('peru-map.json'), nada = { es: null, falla: '' };
  const tarjetas = (riesgo, envio) => {
    const doc = revisa(structuredClone(crudo));
    doc.riesgo.alimentos = [{ ...doc.riesgo.alimentos[0], alimento: riesgo }];
    doc.criticas = doc.criticas.map((c) => (c.tipo === 'envio' ? { ...c, alimento: envio } : { ...c, alimento: 'Papa' }));
    const { cuerpo } = secciones({ doc, elegida: '', marcado: '', orden: 'precio', ahora: Date.parse('2026-12-30T15:00:00Z'), geo: { pais, falla: '' }, suya: { ...VACIA, periodo: 'mes' }, per: nada, extra: nada }, (lista, todas) => ({ son: todas, pie: '' }))['ali-criticas'];
    return Object.fromEntries(String(cuerpo).split('<li class="tb-tema ali-critica">').slice(1).map((t) => [/data-explica="alimentos:([\w-]+)"/.exec(t)[1], [...t.matchAll(/href="#\/publico\/cadenas\/([a-z]+)"/g)].map(([, va]) => va)]));
  };
  const { riesgo, lima, ...otras } = tarjetas('Limón', 'Cebolla');
  assert.deepEqual([riesgo, lima], [['limon'], ['cebolla']]);
  assert.deepEqual(Object.values(otras).flat(), []); // «subió de precio» no es «llega menos», aunque sea papa
  assert.deepEqual([tarjetas('Zapallo', 'Arroz')].flatMap((t) => [t.riesgo, t.lima]), [[], []]);
});
