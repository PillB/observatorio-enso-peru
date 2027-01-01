// La tarjeta del costo de alimentos básicos: solo su titular y su cifra. node --test python/tests/js/tablero-alimentos-tarjeta.test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const PUBLICO = new URL('../../../public/', import.meta.url), JS = new URL('assets/js/tablero/', PUBLICO);
const leeJson = (ruta) => JSON.parse(readFileSync(new URL(ruta, PUBLICO), 'utf8'));
const { revisa } = await import(new URL('publico/alimentos-documento.js', JS));
const { nota } = await import(new URL('publico/alimentos-notas.js', JS));
const { secciones } = await import(new URL('publico/alimentos-vistas.js', JS));
const { VACIA } = await import(new URL('pantallas-suyas.js', JS));

const DOC = revisa(leeJson('assets/tablero/alimentos/precios.json')), PAIS = leeJson('assets/peru-map.json'), AHORA = Date.parse('2026-12-30T15:00:00Z');
const plano = (x) => String(x).replace(/<[^>]+>/g, ' ').replace(/\u00a0/g, ' ').replace(/\s+/g, ' ').trim();
const vista = (doc, elegida = '') => secciones({ doc, elegida, marcado: '', orden: 'precio', ahora: AHORA, geo: { pais: PAIS, falla: '' }, suya: { ...VACIA, periodo: 'mes' }, per: { es: null, falla: '' }, extra: { es: null, falla: '' } }, (lista, todas) => ({ son: todas, pie: '' }));
const primera = (doc) => plano(/<li class="tb-tema ali-critica">([^]*?)<\/li>/.exec(vista(doc)['ali-criticas'].cuerpo)[1]);
/** Los 25 departamentos con su costo: 1 % de alza, salvo los que se piden. */
const conCosto = (valores) => { const d = structuredClone(DOC); for (const x of d.departamentos) x.conjunto = { cambio: valores[x.codigo] ?? 1, costo: 100.4, mas: 14.6, empuja: [['Papa', 58, 9]], kilos: { Papa: 60 } }; return d; };
const PERSONA = 'Costo mensual de alimentos básicos por persona';

test('la tarjeta del costo termina en su cifra: cuántos críticos hay, quién sube más y cuánto', () => {
  assert.equal(primera(conCosto({ 20: 14, 24: 11, 14: 7 })), `${PERSONA}: 2 departamentos en nivel crítico. Mayor variación mensual: Piura i ▲ +14 %`);
  assert.equal(primera(conCosto({ 20: 14 })), `${PERSONA}: un departamento en nivel crítico. Mayor variación mensual: Piura i ▲ +14 %`);
  assert.equal(primera(conCosto({ 14: 7 })), `${PERSONA}: ningún departamento en nivel crítico. Mayor variación mensual: Lambayeque i ▲ +7 %`);
  assert.doesNotMatch(/<li class="tb-tema ali-critica">([^]*?)<\/li>/.exec(vista(DOC)['ali-criticas'].cuerpo)[1], /<p[ >]/, 'ni un párrafo vacío');
  assert.equal(primera(conCosto({ '03': 17.3, 20: 16.8 })), `${PERSONA}: 2 departamentos en nivel crítico. Mayor variación mensual: Apurímac y Piura i ▲ +17 %`);
});

test('las otras tarjetas conservan su renglón', () => {
  const [, ...otras] = [...String(vista(DOC)['ali-criticas'].cuerpo).matchAll(/<li class="tb-tema ali-critica">([^]*?)<\/li>/g)].map((m) => m[1]);
  assert.ok(otras.length >= 3);
  for (const h of otras) assert.ok(plano(/<p>([^]*?)<\/p>/.exec(h)[1]).length > 20, plano(h));
});

test('la «i» nombra a cada crítico con su cifra y dice de qué alimento dependen; sin críticos, no lleva ese renglón', () => {
  const de = (doc) => Object.fromEntries(nota(doc, 'conjunto').lineas.map(([que, dice]) => [que, plano(dice)]))['En nivel crítico'];
  assert.match(de(DOC), /^8 de 19 departamentos con dato: Junín \(\+17 %\), .* y Lambayeque \(\+12 %\)\. Sin el alza en papa, solo Piura seguiría en nivel crítico\.$/);
  assert.equal(de(conCosto({ 14: 7 })), undefined);
});

test('los departamentos sin dato se siguen nombrando en el mapa del costo, y no se leen como tranquilos', () => {
  assert.match(plano(vista(DOC, 'costo')['ali-mapa'].cuerpo), /Sin dato en 6 departamentos: Amazonas, Áncash, Cusco, Puno, San Martín y Tumbes\. Ver por qué/);
});
