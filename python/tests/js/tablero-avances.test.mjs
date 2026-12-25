// Las líneas propias de «Lo que viene», sin navegador: node --test python/tests/js/tablero-avances.test.mjs
import assert from 'node:assert/strict';
import test from 'node:test';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url);
const { avances, reparo } = await import(new URL('avances.js', JS));
const { TARJETAS } = await import(new URL('tarjetas.js', JS));

const INTERNO = { registros: [{ tipo: 'sede', sede: 'DEMO-01', activa: true }, { tipo: 'sede', sede: 'DEMO-02', activa: false }, { tipo: 'medida', id: 'm' }] };
const cuenta = (doc, sedes) => ({ texto: doc ? `${doc.n} distritos y ${sedes.length} sedes` : 'Sin dato', hay: Boolean(doc?.n), enlace: '#/publico/uno' });
const tarjeta = (id, f, mas = {}) => ({ id, titulo: id, documento: `${id}.json`, minutos: 60, carga: async () => ({ tarjeta: f }), ...mas });
const responde = (n) => async () => new Response(JSON.stringify({ n }));

function prepara(lista, pide) {
  const reloj = { t: 0 }, dicho = [];
  let avisos = 0;
  const a = avances({ lista, pide: (d) => pide(d), avisa: () => { avisos += 1; }, ahora: () => reloj.t, registra: (...x) => dicho.push(x.join(' ')) });
  return { a, reloj, dicho, avisos: () => avisos };
}

test('cada módulo recibe su documento y solo las sedes activas; sin datos internos, ninguna', async () => {
  const { a, avisos } = prepara([tarjeta('uno', cuenta)], responde(3));
  assert.deepEqual(a.lineas(INTERNO, 0).map((x) => x.texto), ['Cargando…']);
  await a.sigue(true);
  assert.equal(avisos(), 1);
  assert.deepEqual(a.lineas(INTERNO, 0), [{ id: 'uno', titulo: 'uno', texto: '3 distritos y 1 sedes', hay: true, enlace: '#/publico/uno' }]);
  assert.equal(a.lineas(null, 0)[0].texto, '3 distritos y 0 sedes');
});

test('sin sesión no pide nada; con ella, una vez por plazo y antes si falló', async () => {
  let pedidos = 0, falla = true;
  const { a, reloj, dicho } = prepara([tarjeta('uno', cuenta)], async () => { pedidos += 1; return falla ? new Response('', { status: 503 }) : new Response('{"n":3}'); });
  await a.sigue(false);
  assert.equal(pedidos, 0);
  await Promise.all([a.sigue(true), a.sigue(true)]); // dos dibujos seguidos, un pedido
  reloj.t = 4 * 60e3;
  await a.sigue(true);
  assert.equal(pedidos, 1);
  assert.deepEqual([a.lineas(INTERNO, 0)[0].texto, a.lineas(INTERNO, 0)[0].hay], ['Sin dato', false]);
  assert.match(dicho[0], /uno\.json.*HTTP 503/);
  falla = false;
  reloj.t = 5 * 60e3;
  await a.sigue(true);
  assert.equal(a.lineas(INTERNO, 0)[0].hay, true);
  reloj.t += 59 * 60e3;
  await a.sigue(true);
  assert.equal(pedidos, 2);
  falla = true;
  reloj.t += 60e3;
  await a.sigue(true);
  assert.deepEqual([pedidos, a.lineas(INTERNO, 0)[0].texto], [3, '3 distritos y 1 sedes']); // queda el anterior
});

test('si el módulo no cargó pero su documento sí, se reintenta pronto y no al cabo de una hora', async () => {
  let cargas = 0;
  const carga = async () => { cargas += 1; if (cargas === 1) throw new Error('red'); return { tarjeta: cuenta }; };
  const { a, reloj } = prepara([tarjeta('uno', null, { carga })], responde(3));
  await a.sigue(true);
  assert.equal(a.lineas(INTERNO, 0)[0].texto, 'No se pudo leer: no cargó su módulo');
  reloj.t = 5 * 60e3;
  await a.sigue(true);
  assert.equal(a.lineas(INTERNO, 0)[0].texto, '3 distritos y 1 sedes');
});

test('una tarjeta rota dice por qué y no se lleva a las demás', async () => {
  const rotas = [
    tarjeta('modulo', null, { carga: async () => { throw new Error('404'); } }), tarjeta('calculo', () => { throw new Error('x'); }),
    tarjeta('muda', () => ({ hay: false })), tarjeta('bien', cuenta),
  ];
  const { a } = prepara(rotas, responde(1));
  await a.sigue(true);
  assert.deepEqual(a.lineas(INTERNO, 0).map((x) => x.texto), ['No se pudo leer: no cargó su módulo', 'No se pudo leer: falló al calcularse',
    'No se pudo leer: su módulo no devolvió «texto»', '1 distritos y 1 sedes']);
  assert.deepEqual(a.lineas(INTERNO, 0).map((x) => x.hay), [false, false, false, true]);
});

test('no se acepta un enlace que salga del tablero ni una respuesta que calle si hay algo', () => {
  assert.equal(reparo({ texto: 'a', hay: true, enlace: '#/publico/dengue' }), null);
  for (const enlace of ['https://ejemplo.pe', 'javascript:alert(1)', '#x']) assert.match(reparo({ texto: 'a', hay: true, enlace }), /enlace/);
  assert.match(reparo({ texto: 'a' }), /hay/);
});

/** Lo que está mal en la lista. Con más de dos líneas la pantalla deja de caber en una vista. */
const reparos = (lista) => [lista.length > 2 && 'más de dos', ...lista.flatMap((t, i) => [
  !/^[a-z][a-z0-9-]*$/.test(t.id) && 'id', lista.findIndex((x) => x.id === t.id) !== i && 'repetido', !(t.titulo?.length <= 24) && 'título de más de 24 letras',
  !t.documento && 'documento', !(t.minutos >= 5) && 'minutos', typeof t.carga !== 'function' && 'carga'])].filter(Boolean);

test('la lista del sitio está bien escrita, y la revisión sí encuentra lo que está mal', () => {
  assert.equal(reparos([{ id: 'A 1', titulo: 'x'.repeat(25), minutos: 1 }]).length, 5);
  assert.deepEqual(reparos(TARJETAS), []);
});
