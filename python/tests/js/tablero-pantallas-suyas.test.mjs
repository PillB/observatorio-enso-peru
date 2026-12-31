// Lo propio de una pantalla aparte: se guarda en su lugar y no se mezcla con «Cómo amaneció».
import assert from 'node:assert/strict';
import test from 'node:test';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url);
const S = await import(new URL('pantallas-suyas.js', JS));
const P = await import(new URL('preferencias.js', JS));
const D = await import(new URL('deshacer.js', JS));

const SECCIONES = [{ id: 'ali-temas', nombre: 'Temas', normal: 45, minimo: 30 }, { id: 'ali-mapa', nombre: 'Mapa', normal: 30, minimo: 25 }, { id: 'ali-ranking', nombre: 'Orden', normal: 25, minimo: 15 }];
const SUYA = { orden: { secciones: ['ali-mapa', 'ali-temas', 'ali-ranking'], temas: ['vias', 'precio'] }, plegadas: ['ali-ranking'], ocultos: { temas: { vias: 1 } }, anchos: { 'ali-temas': 50, 'ali-mapa': 30, 'ali-ranking': 20 } };
const almacen = (texto = null) => { const a = { texto, f: () => ({ getItem: () => a.texto, setItem: (_, x) => { a.texto = x; }, removeItem: () => { a.texto = null; } }) }; return a; };

test('lo de una pantalla aparte se guarda y se lee, y lo de «Cómo amaneció» no cambia', () => {
  const a = almacen(), antes = P.conPliegue(P.conOrden(P.DE_SIEMPRE, 'tarjetas', ['sanitario']), 'mapa', true), con = S.conSuya(antes, 'alimentos', SUYA);
  assert.deepEqual({ ...con, pantallas: {} }, antes);
  P.guarda(a.f, con);
  assert.deepEqual(P.lee(a.f), { valor: con, aviso: '' });
});

test('una vista guardada antes, sin ese campo, se lee igual y sin aviso', () => {
  const { pantallas: _, ...vieja } = P.conPliegue(P.DE_SIEMPRE, 'mapa', true), { valor, aviso } = P.lee(almacen(JSON.stringify(vieja)).f);
  assert.deepEqual([valor.plegadas, valor.pantallas, aviso], [['mapa'], {}, '']);
});

test('sola, sin nada más cambiado, también se guarda; al vaciarla no queda nada', () => {
  const a = almacen();
  P.guarda(a.f, S.conSuya(P.DE_SIEMPRE, 'alimentos', { plegadas: ['ali-mapa'] }));
  assert.deepEqual(JSON.parse(a.texto).pantallas, { alimentos: { plegadas: ['ali-mapa'] } });
  P.guarda(a.f, S.conSuya(P.lee(a.f).valor, 'alimentos', S.VACIA));
  assert.equal(a.texto, null);
});

test('«Volver a la vista original» de «Cómo amaneció» no borra lo de la otra pantalla', () => {
  assert.deepEqual(P.original(S.conSuya(P.conPliegue(P.DE_SIEMPRE, 'mapa', true), 'alimentos', SUYA)), S.conSuya(P.DE_SIEMPRE, 'alimentos', SUYA));
});

for (const [caso, mala] of Object.entries({ 'un ancho imposible': { anchos: { 'ali-temas': 900 } }, 'orden repetido': { orden: { temas: ['a', 'a'] } }, 'código por nombre': { plegadas: ['<img>'] }, 'un peso imposible': { ocultos: { temas: { vias: 7 } } }, 'no es un objeto': [] })) {
  test(`lo guardado de una pantalla no se entiende (${caso}): vuelve a la de siempre, se dice, y lo demás queda`, () => {
    const { valor, aviso } = P.lee(almacen(JSON.stringify({ ...P.conPliegue(P.DE_SIEMPRE, 'mapa', true), pantallas: { alimentos: mala, otra: { plegadas: ['x'] } } })).f);
    assert.deepEqual([valor.plegadas, valor.pantallas, aviso], [['mapa'], { otra: { plegadas: ['x'] } }, P.EN_PARTE]);
  });
}

test('deshacer quita lo que se cambió aquí y deja lo que otra pestaña cambió al lado', () => {
  const de = S.conSuya(P.DE_SIEMPRE, 'alimentos', { plegadas: ['ali-mapa'] }), a = S.conSuya(de, 'alimentos', { plegadas: ['ali-mapa'], anchos: SUYA.anchos });
  const ahora = S.conSuya(P.conMarcas(a, true), 'alimentos', { plegadas: ['ali-mapa'], anchos: SUYA.anchos, orden: { temas: ['precio'] } });
  assert.deepEqual(D.deshace(ahora, [[de, a]]).pantallas, { alimentos: { plegadas: ['ali-mapa'], orden: { temas: ['precio'] } } });
});

test('deshacer va pliegue por pliegue y tema por tema: lo que otra pestaña plegó o quitó en la misma lista queda', () => {
  const a = S.conSuya(P.DE_SIEMPRE, 'alimentos', { plegadas: ['ali-temas'], ocultos: { temas: { vias: 1 } } });
  const ahora = S.conSuya(P.DE_SIEMPRE, 'alimentos', { plegadas: ['ali-temas', 'ali-mapa'], ocultos: { temas: { vias: 1, precio: 0 } } });
  assert.deepEqual(D.deshace(ahora, [[P.DE_SIEMPRE, a]]).pantallas, { alimentos: { plegadas: ['ali-mapa'], ocultos: { temas: { precio: 0 } } } });
});

test('queda siempre una sección abierta, y una que ya no existe no estorba', () => {
  const de = S.declara({ secciones: SECCIONES });
  assert.deepEqual(S.plegadasDe(de, { plegadas: ['ali-ranking', 'ali-temas', 'ali-mapa', 'vieja'] }), ['ali-ranking', 'ali-mapa']);
  assert.deepEqual(S.plegadasDe(de, { plegadas: ['vieja', 'ali-mapa'] }), ['ali-mapa']);
});

test('lo rojo, lo que no tiene dato y lo que empeoró se ven aunque se hayan quitado', () => {
  assert.deepEqual([[{ gravedad: 0 }, 0], [{ gravedad: 1 }, 1], [{ gravedad: 1 }, 0], [{ gravedad: 2 }, 2], [{}, 0], [{ gravedad: 0, fijo: 'lo pide el equipo' }, 0]].map(([x, peso]) => S.porQueQueda(x, peso)),
    ['', '', 'empeoró desde que lo quitó', 'está en rojo', 'no tiene dato', 'lo pide el equipo']);
});

test('lo rojo va primero y lo demás queda en su orden; sin dato no es una mejora, y al bajar deja de ir primero', () => {
  const cosas = (vias) => [{ id: 'gas', gravedad: 1 }, { id: 'clima' }, { id: 'vias', gravedad: vias }], van = (l, r) => S.rojasPrimero(l, r).map((x) => x.id);
  const rojo = S.recuerdaRojas(cosas(2)), calla = S.recuerdaRojas(cosas(null), rojo), baja = S.recuerdaRojas(cosas(1), calla);
  assert.deepEqual([van(cosas(2), rojo), van(cosas(null), calla), van(cosas(1), baja)], [['vias', 'gas', 'clima'], ['vias', 'gas', 'clima'], ['gas', 'clima', 'vias']]);
});

test('lo que se deja guardar es lo que después se lee', () => {
  const lista = (n) => ({ ...S.VACIA, orden: { temas: Array.from({ length: n }, (_, k) => `t${k}`) } }), lee = (y) => S.revisaPantallas({ alimentos: y }).alimentos !== undefined;
  for (const [y, si] of [[lista(150), true], [lista(2000), true], [lista(2001), false], [{ ...S.VACIA, orden: { temas: ['Loreto'] } }, false]]) assert.deepEqual([S.seEntiende(y), lee(y)], [si, si]);
});

// --- Los indicadores, las fórmulas y el periodo de una pantalla aparte -------------------------------------------------------------------

const F = { id: 'f1', dato: 'canasta', cuenta: 'costo', donde: ['06'], alimentos: ['papa', 'arroz'], kilos: [2, 1.5] };
const CON = { numeros: { generales: ['g-inflacion', 'f1'] }, formulas: [F], opciones: { comparacion: 'semanas4' }, periodo: 'semana' };

test('lo elegido, las fórmulas y el periodo de una pantalla se guardan y se leen iguales', () => {
  const a = almacen();
  P.guarda(a.f, S.conSuya(P.DE_SIEMPRE, 'alimentos', CON));
  assert.deepEqual(S.suyaDe(P.lee(a.f).valor, 'alimentos'), { ...S.VACIA, ...CON });
  assert.equal(P.lee(a.f).valor.periodo, P.DE_SIEMPRE.periodo, 'el periodo de «Cómo amaneció» es otro');
});

for (const [caso, mala] of Object.entries({ 'un periodo que no existe': { periodo: 'siglo' }, 'código en una fórmula': { formulas: [{ ...F, dato: '<img src=x>' }] }, 'una fórmula dentro de otra': { formulas: [{ ...F, donde: [{ a: 1 }] }] },
  'fórmulas repetidas': { formulas: [F, F] }, 'más de doce': { formulas: Array.from({ length: 13 }, (_, k) => ({ ...F, id: `f${k}` })) }, 'un número que no es': { formulas: [{ ...F, kilos: [null] }] }, 'opciones con texto libre': { opciones: { comparacion: 'a b' } } })) {
  test(`${caso}: la pantalla vuelve a la de siempre y las demás quedan`, () => {
    assert.deepEqual(S.revisaPantallas({ alimentos: { ...CON, ...mala }, agua: SUYA }), { agua: SUYA });
  });
}

test('deshacer quita lo que se armó aquí y deja lo que otra pestaña agregó', () => {
  const de = S.conSuya(P.DE_SIEMPRE, 'alimentos', { formulas: [F] }), a = S.conSuya(de, 'alimentos', { formulas: [F, { ...F, id: 'f2' }], numeros: { generales: ['f2'] }, opciones: { comparacion: 'semanas4' }, periodo: 'hoy' });
  const hoy = S.conSuya(a, 'alimentos', { ...S.suyaDe(a, 'alimentos'), formulas: [F, { ...F, id: 'f2' }, { ...F, id: 'f3' }] }), queda = S.suyaDe(D.deshace(hoy, [[de, a]]), 'alimentos');
  assert.deepEqual([queda.formulas.map((f) => f.id), queda.numeros, queda.opciones], [['f1', 'f3'], {}, {}]);
  assert.equal(queda.periodo, 'hoy', 'el periodo que se mira no es un cambio de la vista: como en «Cómo amaneció»');
});
