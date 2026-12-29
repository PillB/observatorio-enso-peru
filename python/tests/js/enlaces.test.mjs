// Las dos direcciones de un aviso (public/assets/js/lib/enlaces.js), también con una publicación anterior.
import { test as it } from 'node:test';
import assert from 'node:assert/strict';

globalThis.document ??= { baseURI: 'https://ejemplo.pe/', addEventListener() {} };
const { esDato, enlaces, nombra, titulo, tituloYDatos } = await import('../../../public/assets/js/lib/enlaces.js');

const WFS = 'https://idesep.senamhi.gob.pe/geoserver/ows?service=WFS&request=GetFeature&outputFormat=application/json';
const hrefs = (h) => [...String(h).matchAll(/<a href="([^"]+)"[^>]*>([^<]+)<\/a>/g)].map((m) => [m[1].replaceAll('&amp;', '&'), m[2]]);

it('qué dirección abre datos y cuál una página', () => {
  for (const u of [WFS, 'https://x.pe/a.json', 'https://x.pe/a.geojson?v=1', 'https://x.pe/q?where=1&f=json', 'https://g.pe/rest/services/A/MapServer/2/query?f=html']) assert.equal(esDato(u), true, u);
  for (const u of ['', undefined, 'https://x.pe/nota', 'https://x.pe/informe.pdf', 'https://x.pe/?p=aviso-meteorologico', 'https://x.pe/sobre-json']) assert.equal(esDato(u), false, u);
});

it('un aviso con su página: el título la abre, y no hay nada más', () => {
  const it_ = { institution: 'INDECI', url: 'https://portal.indeci.gob.pe/aviso-1' };
  assert.deepEqual(enlaces(it_), { pagina: it_.url, general: false, datos: '' });
  assert.deepEqual(hrefs(tituloYDatos(it_, 'Aviso 1')), [[it_.url, 'Aviso 1']]);
});

it('un aviso que solo es datos: el título no es un enlace; al lado, la página de la institución y el archivo con su nombre', () => {
  const nuevo = { institution: 'SENAMHI', url: 'https://www.senamhi.gob.pe/', urlOf: 'institucion', dataUrl: WFS };
  const viejo = { institution: 'SENAMHI', url: WFS };
  for (const a of [nuevo, viejo]) {
    assert.equal(String(titulo(a, 'Aviso rojo')), 'Aviso rojo');
    assert.deepEqual(hrefs(tituloYDatos(a, 'Aviso rojo')), [['https://www.senamhi.gob.pe/', 'Página del SENAMHI'], [WFS, 'archivo de datos']]);
  }
  // Una institución que no se conoce: no se inventa una página.
  assert.deepEqual(hrefs(tituloYDatos({ institution: 'Otra', url: WFS }, 'X')), [[WFS, 'archivo de datos']]);
});

it('una nota agrupada y una fuente se reconocen por su medio o su nombre', () => {
  assert.equal(enlaces({ outlet: 'SENAMHI · avisos hidrológicos (GeoServer IDESEP del SENAMHI)', url: WFS }).pagina, 'https://www.senamhi.gob.pe/');
  assert.equal(enlaces({ name: 'NASA FIRMS · focos de calor (VIIRS)', url: 'https://x.gov/a.csv' }).pagina, 'https://firms.modaps.eosdis.nasa.gov/');
});

it('un enlace que abre datos lo dice una vez', () => {
  assert.equal(nombra('data/x/a.json', 'Copia archivada'), 'Copia archivada (archivo de datos)');
  assert.equal(nombra('data/x/a.json', 'copia (archivo de datos)'), 'copia (archivo de datos)');
  assert.equal(nombra('data/x/a.html', 'Copia archivada'), 'Copia archivada');
});

it('una dirección que no es http no llega a la página', () => {
  assert.deepEqual(hrefs(titulo({ institution: 'X', url: 'javascript:alert(1)' }, 'X')), [['#', 'X']]);
});
