// El anfitrión de las subpestañas públicas, sin navegador: node --test python/tests/js/tablero-publico.test.mjs
import assert from 'node:assert/strict';
import { existsSync } from 'node:fs';
import test from 'node:test';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url);
const { anfitrion, pedida } = await import(new URL('publico.js', JS));
const { SUBPESTANAS } = await import(new URL('subpestanas.js', JS));
const { subpestana } = await import(new URL('pantalla3.js', JS));

const LISTA = [{ id: 'uno', nombre: 'Uno' }, { id: 'dos', nombre: 'Dos' }];

for (const [hash, id, resto] of [['#/publico', 'uno', ''], ['#/publico/', 'uno', ''], ['#/publico/dos', 'dos', ''], ['#/publico/dos/agua/piura', 'dos', 'agua/piura']]) {
  test(`${hash} abre «${id}» con resto «${resto}»`, () => {
    const p = pedida(hash, LISTA);
    assert.deepEqual([p.id, p.resto, p.sub?.id], [id, resto, id]);
  });
}

test('un id que no existe se distingue de no pedir ninguna', () => {
  assert.deepEqual(pedida('#/publico/tres', LISTA), { id: 'tres', resto: '', sub: undefined });
  for (const h of ['', '#/', '#/viene', '#/detalle/rios', '#/publicodos', '#/publico?x=1']) assert.equal(pedida(h, LISTA), null, h);
});

test('sin subpestañas registradas la dirección no abre nada, y nunca se confunde con el detalle con cuenta', () => {
  assert.equal(pedida('#/publico', []), null);
  assert.equal(subpestana('#/publico/dos'), null);
});

/** Una subpestaña abierta en ``hash`` con una página, una dirección y un historial de mentira. Codifica como el navegador. */
async function abierta(hash) {
  const direccion = { hash }, escrito = [], caja = { isConnected: true, ownerDocument: null, replaceChildren() {} }, aviso = {};
  const historia = { replaceState: (_s, _t, h) => { escrito.push(h); direccion.hash = encodeURI(h); } };
  const raiz = { innerHTML: '', querySelector: (s) => (s === '.tb-avisos' ? aviso : caja), replaceChildren() {} };
  let anota, montadas = 0;
  const lista = [{ id: 'uno', nombre: 'Uno', carga: async () => ({ montar(_caja, x) { montadas += 1; anota = x.anota; } }) }];
  const a = anfitrion({ raiz, lista, reloj: { setTimeout() {}, clearTimeout() {} }, direccion, historia });
  const va = async (h) => { a.abre(h); await new Promise((listo) => { setImmediate(listo); }); return montadas; };
  await va(hash);
  return { direccion, escrito, caja, anota: (x) => anota(x), vuelve: () => va(direccion.hash) };
}

test('anotar deja lo elegido en la dirección y no rehace la caja, también con tildes y espacios', async () => {
  const x = await abierta('#/publico/uno');
  for (const [resto, queda] of [['20', '#/publico/uno/20'], ['', '#/publico/uno'], ['San Martín', '#/publico/uno/San%20Mart%C3%ADn'], ['25', '#/publico/uno/25']]) {
    x.anota(resto);
    assert.deepEqual([x.direccion.hash, await x.vuelve()], [queda, 1], resto);
  }
});

test('no anota sobre la dirección de otra pestaña ni cuando su caja ya no está (E26)', async () => {
  const x = await abierta('#/publico/uno');
  x.direccion.hash = '#/'; // la persona se va; el hashchange aún no corrió
  x.anota('20');
  assert.deepEqual([x.escrito, x.direccion.hash], [[], '#/']);
  const y = await abierta('#/publico/uno');
  y.caja.isConnected = false;
  y.anota('20');
  assert.deepEqual(y.escrito, []);
});

/** Lo que está mal en una lista de subpestañas. */
function reparos(lista) {
  const ids = lista.map((s) => s.id);
  return lista.flatMap((s, i) => [
    !/^[a-z][a-z0-9-]*$/.test(s.id) && `${s.id}: el id lleva solo minúsculas, números y guiones`,
    ids.indexOf(s.id) !== i && `${s.id}: id repetido`,
    !s.nombre && `${s.id}: falta el nombre`,
    typeof s.carga !== 'function' && `${s.id}: «carga» tiene que ser () => import(...)`,
    s.desde && !lista.some((x) => x.id === s.desde && !x.desde) && `${s.id}: se abre desde «${s.desde}», que no está en ningún menú`,
    s.estilo && !existsSync(new URL(`../../css/tablero/${s.estilo}`, JS)) && `${s.id}: no existe css/tablero/${s.estilo}`,
  ]).filter(Boolean);
}

test('la lista del sitio está bien escrita, y la revisión sí encuentra lo que está mal', () => {
  const carga = () => {};
  assert.equal(reparos([{ id: 'Foto 1', nombre: 'x', carga }, { id: 'a', carga }, { id: 'a', nombre: 'x', carga: 'a.js', estilo: 'no-existe.css' }, { id: 'b', nombre: 'x', carga, desde: 'z' }]).length, 6);
  assert.deepEqual(reparos(SUBPESTANAS), []);
});

/** El menú de una subpestaña: [texto de cada renglón, cuál está marcado]. */
function suMenu(hash, lista) {
  const raiz = { innerHTML: '', querySelector: () => ({ isConnected: true, replaceChildren() {} }), replaceChildren() {} };
  anfitrion({ raiz, lista, reloj: { setTimeout() {}, clearTimeout() {} }, direccion: { hash }, historia: {}, registra() {} }).abre(hash);
  const nav = /<nav.*?<\/nav>/s.exec(raiz.innerHTML)[0], enlaces = [...nav.matchAll(/<a href="([^"]*)" ?([^>]*)>([^<]*)</g)];
  return { nombres: enlaces.map((x) => x[3]), marcado: enlaces.filter((x) => x[2].includes('aria-current')).map((x) => x[1]), titulo: /<h1>(.*?)<\/h1>/.exec(raiz.innerHTML)[1] };
}

test('«Ruta de los alimentos» no está en ningún menú: lleva el de «Alimentos», que queda marcado para volver', () => {
  const ruta = suMenu('#/publico/cadenas/papa', SUBPESTANAS), alimentos = suMenu('#/publico/alimentos', SUBPESTANAS), dengue = suMenu('#/publico/dengue', SUBPESTANAS);
  assert.equal(ruta.titulo, 'Ruta de los alimentos');
  assert.deepEqual([ruta.nombres, ruta.marcado], [alimentos.nombres, ['#/publico/alimentos']]);
  for (const { nombres } of [ruta, dengue]) assert.ok(nombres.length > 2 && !nombres.includes('Ruta de los alimentos'), nombres.join());
});

test('la que se abre desde una sin lugar en el menú de pantallas lleva el de los datos públicos, sin nombrarse', () => {
  const carga = () => new Promise(() => {}), lista = [{ id: 'uno', nombre: 'Uno', carga }, { id: 'dos', nombre: 'Dos', carga }, { id: 'tres', nombre: 'Tres', carga, desde: 'dos' }];
  assert.deepEqual(suMenu('#/publico/tres', lista), { nombres: ['Uno', 'Dos', 'Pantallas (con cuenta)'], marcado: ['#/publico/dos'], titulo: 'Tres' });
});
