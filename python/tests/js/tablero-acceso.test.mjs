// Lo que cada cuenta ve del tablero, en la página: node --test python/tests/js/tablero-acceso.test.mjs
// Que lo demás no se envíe lo prueba tablero_cuentas.test.mjs; aquí, que la página no muestre puertas que no abren.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url);
const { laQueToca, porQueOtra, seQuita, siguiente, sinEnlaces, susBloques, suyos } = await import(new URL('acceso.js', JS));
const { consultor } = await import(new URL('consulta.js', JS));
const { sala } = await import(new URL('sala.js', JS));

const ejemplo = (n) => JSON.parse(readFileSync(new URL(`../../../docs/tablero/contrato/ejemplos/${n}.json`, import.meta.url), 'utf8'));
const DOCS = { externo: ejemplo('externo'), interno: ejemplo('interno'), prospectiva: ejemplo('prospectiva') };
const de = (interno, ...pantallas) => ({ pantallas, interno });
const AHORA = Date.parse('2027-01-04T12:10:00Z');

test('la dirección que no toca lleva a la primera que sí, y se dice; entrar sin pedir ninguna no se comenta', () => {
  const solo = de(false, 'viene', 'indicadores');
  assert.deepEqual([1, 2, 3, 4].map((n) => laQueToca(solo, n)), [2, 2, 2, 4]);
  assert.match(porQueOtra(solo, 3, '#/detalle/agua')[0], /no incluye «Detalle»: se muestra «Lo que viene»/);
  for (const hash of ['', '#', '#/']) assert.deepEqual(porQueOtra(solo, 1, hash), []);
  assert.deepEqual(porQueOtra(solo, 2, '#/viene'), []);
});

test('los enlaces a pantallas que no toca quedan como texto, sin perder lo que dicen ni tocar los demás', () => {
  const texto = '<a class="x" href="#/viene"><b>Lluvia</b> mañana</a> <a href="#/detalle/agua">Agua</a> <a href="#/publico/x">Público</a> <a href="https://a.pe/#/detalle">Fuera</a>';
  assert.equal(sinEnlaces(texto, de(false, 'amanecio', 'detalle')), texto.replace('<a class="x" href="#/viene"><b>Lluvia</b> mañana</a>', '<span><b>Lluvia</b> mañana</span>'));
  assert.equal(sinEnlaces(texto, de(false, 'amanecio', 'viene', 'detalle', 'indicadores')), texto);
  assert.equal(sinEnlaces('<a href="#/">Agencias</a> <a href="#/publico">P</a> <a href="#/detalle/agua">D</a>', de(false, 'viene')), '<span>Agencias</span> <a href="#/publico">P</a> <span>D</span>');
});

test('se quita algo al perder lo interno o una pantalla, y no al ganar', () => {
  const todo = de(true, 'amanecio', 'viene');
  assert.equal(seQuita(todo, de(false, 'amanecio', 'viene')), true);
  assert.equal(seQuita(todo, de(true, 'viene')), true, 'con solo «Lo que viene» ya no llega la salud del personal');
  assert.equal(seQuita(todo, todo), false);
  assert.equal(seQuita(de(false, 'viene'), todo), false);
});

test('con solo «Lo que viene», un bloque del que no se envían datos no cuenta como vencido', () => {
  const bloques = ['continuidad', 'infraestructura', 'salud_personal', 'medida'].map((id) => ({ id }));
  assert.deepEqual(susBloques(bloques, de(true, 'viene')).map((b) => b.id), ['continuidad', 'infraestructura']);
  assert.equal(susBloques(bloques, de(true, 'viene', 'detalle')), bloques);
  assert.equal(susBloques(null, de(true, 'viene')), null);
});

/** Un consultor que recibe, uno tras otro, los cuerpos de ``llegan``. */
async function tras(...llegan) {
  const c = consultor({ pide: async () => new Response(JSON.stringify(llegan.shift()), { headers: { ETag: '"a"' } }), visible: () => true, avisa() {}, ahora: () => AHORA, reloj: { setInterval() {}, clearInterval() {}, setTimeout() {}, clearTimeout() {} } });
  while (llegan.length) await c.consulta();
  return c;
}

test('si a alguien le quitan lo interno o «Lo que viene» con la página abierta, se borra de la memoria en la consulta siguiente', async () => {
  const todo = { ...DOCS, acceso: de(true, 'amanecio', 'viene') };
  const c = await tras(todo, { externo: DOCS.externo, interno: null, prospectiva: null, acceso: de(false, 'amanecio') });
  const { docs, acceso } = c.estado();
  assert.deepEqual([docs.interno, docs.prospectiva, docs.externo !== null], [null, null, true]);
  assert.deepEqual(acceso, de(false, 'amanecio'));
});

test('un documento que el servidor no tiene ahora, pero que sí le toca, se conserva', async () => {
  const acceso = de(true, 'amanecio', 'viene');
  const c = await tras({ ...DOCS, acceso }, { ...DOCS, interno: null, prospectiva: null, acceso });
  assert.ok(c.estado().docs.interno && c.estado().docs.prospectiva);
});

test('un servidor anterior, que no dice qué incluye la cuenta, muestra todo; al salir no queda el acceso de quien estuvo', async () => {
  const c = await tras({ ...DOCS });
  assert.equal(c.estado().acceso.pantallas.length, 4);
  assert.ok(c.estado().docs.interno);
  const otra = await tras({ ...DOCS, acceso: de(false, 'viene') });
  otra.olvida();
  assert.equal(otra.estado().acceso.interno, true);
  assert.equal(suyos(DOCS, de(false, 'viene')).interno, null);
});

test('el modo sala gira solo entre las que la cuenta incluye, y con una sola se queda quieto', () => {
  assert.equal(siguiente(de(false, 'amanecio', 'viene'), 1), '#/viene');
  assert.equal(siguiente(de(false, 'amanecio', 'viene'), 2), '#/');
  assert.equal(siguiente(de(false, 'viene', 'detalle'), 2), null);
  assert.equal(siguiente(de(false, 'viene', 'detalle'), 3), '#/viene');
  const loc = { hash: '#/viene' }, doc = { querySelector: () => null, addEventListener() {}, documentElement: { classList: { toggle() {} } } };
  let gira = null, dibujos = 0;
  const s = sala({ redibuja() { dibujos += 1; }, expira: () => AHORA + 12 * 3600e3, pantalla: () => 2, siguiente: () => siguiente(de(false, 'viene'), 2), loc, doc, reloj: { setInterval: (f) => { gira = f; }, clearInterval() {}, setTimeout() {}, clearTimeout() {} } });
  s.cambia();
  gira();
  assert.ok(dibujos > 0);
  assert.equal(loc.hash, '#/viene');
});
