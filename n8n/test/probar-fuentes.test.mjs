// Pruebas del flujo de una sola vez que mira si las fuentes de agua, vías y luz le responden al n8n del proyecto. Los trozos de
// respuesta son los que dieron las cuatro direcciones el 28 de diciembre de 2026.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { gunzipSync } from 'node:zlib';
import { PROPOSALS } from '../build.mjs';

const flujo = PROPOSALS['probar-fuentes/enso-n8n-probar-fuentes.json'];
const nodo = (n) => flujo.nodes.find((x) => x.name === n);
const ENLACE = 'https://cdn.www.gob.pe/uploads/document/file/11177996/2826745-reporte-del-coe-mtc-24-12-26-manana.xlsx';
const BUENAS = {
  Sunass: { statusCode: 200, data: '<table class="table table-bordered table-hover" id="dataTables-Interrupcion">' },
  'Página del MTC': { statusCode: 200, data: `<a href="${ENLACE}?v=1798420178">` },
  'Excel del MTC': { statusCode: 200, data: 'PK\u0003\u0004' },
  Osinergmin: { statusCode: 200, data: '{"d":[{"Reg_cod":"20266317"}]}' },
};
function resultado(cambios = {}) {
  const r = { ...BUENAS, ...cambios };
  const codigo = new Function('$', nodo('Resultado').parameters.jsCode);
  return codigo((n) => ({ first: () => ({ json: r[n] }) }))[0].json.copiar.split('\n');
}

test('probar fuentes: ni credenciales, ni horario, ni escrituras; un pedido por fuente', () => {
  assert.equal(flujo.active, false);
  assert.ok(flujo.nodes.every((n) => !n.credentials && !n.retryOnFail && !/schedule|webhook/i.test(n.type)));
  const pedidos = flujo.nodes.filter((n) => n.type.endsWith('httpRequest'));
  assert.deepEqual(pedidos.map((n) => n.parameters.url.match(/https:\/\/([^/]+)/)?.[1]),
    ['aplicaciones.sunass.gob.pe', 'www.gob.pe', undefined, 'gisem.osinergmin.gob.pe']);
  assert.ok(pedidos.every((n) => n.onError === 'continueRegularOutput'), 'si una falla, las demás se prueban igual');
});

test('probar fuentes: el Excel se elige de la página, y sin enlace no se pide nada', () => {
  const elige = new Function('$json', `return ${nodo('Excel del MTC').parameters.url.replace(/^=\{\{|\}\}$/g, '')}`);
  assert.equal(elige(BUENAS['Página del MTC']), ENLACE);
  assert.equal(elige({ error: { message: 'aborted' } }), '');
});

test('probar fuentes: las cuatro sirven', () => {
  const l = resultado();
  assert.equal(l.length, 4);
  assert.ok(l.every((x) => x.endsWith(': SIRVE, HTTP 200')), l.join('\n'));
});

test('probar fuentes: la tabla de la Sunass sirve aunque ninguna fila traiga su ficha todavía', () => {
  for (const caso of ['cortos', 'largos']) {
    const real = readFileSync(new URL(`../../python/tests/fixtures/tablero/externo/sunass-${caso}.html.gz`, import.meta.url));
    const data = gunzipSync(real).toString('utf8');
    assert.ok(!data.includes('generaReporte('));
    assert.equal(resultado({ Sunass: { statusCode: 200, data } })[0], 'Sunass, cortes de agua: SIRVE, HTTP 200');
  }
});

test('probar fuentes: un bloqueo, una página de verificación con 200 y una falla de red no pasan por buenas', () => {
  const l = resultado({
    Sunass: { statusCode: 403, data: BUENAS.Sunass.data },
    'Página del MTC': { statusCode: 200, data: '<title>Just a moment...</title>' },
    'Excel del MTC': { error: { message: 'Invalid URL' } },
    Osinergmin: { error: { message: 'connect ETIMEDOUT' } },
  });
  assert.deepEqual(l, [
    'Sunass, cortes de agua: NO SIRVE, HTTP 403',
    'MTC, página de reportes: NO SIRVE, HTTP 200, pero no trae los datos esperados',
    'MTC, un Excel: NO SIRVE, sin respuesta (Invalid URL)',
    'Osinergmin, cortes de luz: NO SIRVE, sin respuesta (connect ETIMEDOUT)',
  ]);
});
