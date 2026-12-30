// Los ríos encima del mapa, sin navegador: no tapan un aviso y un archivo con otra forma no detiene el mapa.
// node --test python/tests/js/tablero-cauces.test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url), CAPAS = new URL('../../../public/assets/', import.meta.url);
const { botonCauces, cauces, dibujaCauces, pieCauces } = await import(new URL('cauces.js', JS));
const { mapaDepto, mapaDetalle, mapaPais } = await import(new URL('mapa.js', JS));
const { afuera } = await import(new URL('modelo1.js', JS));
const { mapaVivo } = await import(new URL('mapa-vivo.js', JS));
const lee = (ruta) => JSON.parse(readFileSync(new URL(ruta, CAPAS), 'utf8'));

const PAIS = lee('peru-map.json'), TUMBES = lee('distritos/24.json').districts, RIOS = { pais: lee('capas/rios/pais.json'), 24: lee('capas/rios/24.json') };
const CORRALES = TUMBES['240102'], ZARUMILLA = TUMBES['240301'];
const capa = (finos, depto = { rango: 3 }) => ({ id: 'lluvia', titulo: 'Lluvia', corte: 'distrito', niveles: 'oficial', deptos: new Map([['24', depto]]), finos: new Map(Object.entries(finos)) });
/** Lo que va encima del agua: {2: trazo, 3: trazo}. */
const encima = (svg) => { const [, despues = ''] = String(svg).split('class="tb-sobre"'); return Object.fromEntries([...despues.matchAll(/class="tb-sobre-(\d)" d="([^"]*)"/g)].map(([, r, d]) => [r, d])); };

test('con los ríos encendidos, el contorno de lo que está en naranja o en rojo va encima, y el rojo al final', () => {
  const c = capa({ 240102: { rango: 3 }, 240301: { rango: 2 }, 240101: { rango: 1 } }), agua = dibujaCauces(RIOS.pais);
  for (const svg of [mapaDetalle(c, PAIS, { 24: TUMBES }, '', agua), mapaDepto(c, '24', TUMBES, '', dibujaCauces(RIOS[24]))]) {
    assert.deepEqual(encima(svg), { 2: ZARUMILLA, 3: CORRALES });
    assert.ok(String(svg).indexOf('tb-cauces') < String(svg).indexOf('tb-sobre-2') && String(svg).indexOf('tb-sobre-2') < String(svg).indexOf('tb-sobre-3'));
  }
  assert.deepEqual(encima(mapaPais(c, PAIS, '', agua)), { 3: PAIS.departments.find((x) => x.code === '24').d });
});

test('sin ríos no hay nada encima, y lo que no se sabe no lleva un contorno de aviso', () => {
  const rojo = capa({ 240102: { rango: 3 } });
  for (const svg of [mapaPais(rojo, PAIS), mapaDetalle(rojo, PAIS, { 24: TUMBES }), mapaDepto(rojo, '24', TUMBES)]) assert.doesNotMatch(String(svg), /tb-sobre/);
  assert.deepEqual(encima(mapaDepto(capa({ 240102: { rango: 3, aMedias: true }, 240301: { rango: 0 } }), '24', TUMBES, '', dibujaCauces(RIOS[24]))), {});
});

const RARO = { 'un objeto vacío': {}, nada: null, 'una lista': [], 'sin trazos': { anchos: [], rios: [], chicos: [], quebradas: [] }, 'una lista que ya no es lista': { ...RIOS[24], rios: { a: 1 } },
  'un trazo sin su dibujo': { ...RIOS[24], rios: [['Río Tumbes']] }, 'sin las quebradas': { anchos: [], rios: RIOS[24].rios, chicos: [] } };
for (const [como, doc] of Object.entries(RARO)) {
  test(`un archivo de ríos con otra forma (${como}) es una falla que se dice y se vuelve a pedir`, async () => {
    let llega = doc, avisos = 0;
    const red = cauces({ avisa: () => { avisos += 1; }, pide: async () => llega });
    await red.trae('24');
    assert.deepEqual([red.falla('24'), red.datos['24'], avisos], [true, undefined, 1]);
    assert.equal(String(dibujaCauces(red.datos['24'])), '');
    assert.match(String(pieCauces({ cauces: { depto: '24', doc: red.datos['24'], falla: red.falla('24') } })), /Los ríos no cargaron/);
    llega = RIOS[24];
    await red.trae('24');
    assert.deepEqual([red.falla('24'), red.datos['24']], [false, RIOS[24]]);
  });
}

test('los 26 archivos del sitio pasan esa revisión', async () => {
  const claves = ['pais', ...PAIS.departments.map((x) => x.code)], red = cauces({ avisa() {}, pide: async (ruta) => lee(ruta.replace('assets/', '')) });
  await Promise.all(claves.map((k) => red.trae(k)));
  assert.deepEqual(claves.filter((k) => red.falla(k) || !red.datos[k]), []);
  assert.equal(claves.length, 26);
});

const EXTERNO = lee('../../docs/tablero/contrato/ejemplos/externo.json');
const FILAS = afuera({ externo: { ...EXTERNO, indicadores: EXTERNO.indicadores.filter((i) => !i.id.startsWith('dengue')) }, interno: null, prospectiva: null }, Date.parse(EXTERNO.generadoEn));
test('el pie habla de los ríos solo si hay un mapa debajo, y el botón sigue encendido', () => {
  const con = (pais, falla = false) => {
    const m = mapaVivo({ raiz: () => null, limites: { trae() {}, datos: { pais, distritos: {}, falla } }, avisa() {}, rios: { datos: RIOS, falla: () => false, trae() {} } });
    m.sigue(FILAS);
    m.acciones.cauces();
    return m;
  };
  const dicen = (m) => { const v = m.sigue(FILAS); return [v.capa.falta, String(pieCauces(v)) !== '', /aria-pressed="true"/.test(botonCauces(v))]; };
  const visto = con(PAIS);
  assert.deepEqual(dicen(visto), [false, true, true]);
  visto.acciones.capa('dengue');
  assert.deepEqual(dicen(visto), [true, false, true], 'una capa sin dato');
  assert.deepEqual([dicen(con(null)), dicen(con(null, true))], [[false, false, true], [false, false, true]], 'el mapa del país no llegó');
});
