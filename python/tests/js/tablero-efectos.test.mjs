// Qué cuenta como un cambio en el Tablero, qué se marca primero y qué dice el repaso. Lo que se mueve se prueba en un navegador (test_tablero_efectos.py).
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { deDocs } from './tablero_vista.mjs';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url);
const E = await import(new URL('efectos.js', JS));
const P = await import(new URL('preferencias.js', JS));

const T = Date.parse('2027-01-04T12:10:00Z'), MIN = 60e3;
const num = (id, grande, mas = {}) => ({ id, que: 'cortes de agua', grande, hay: true, rango: null, ...mas });
const tema = (id, numeros, rango = 0) => ({ id, titulo: `Tema ${id}`, numeros, despues: [], color: { rango } });
const foto = (numeros, rango) => E.foto([tema('servicios', numeros, rango)]);
const cambios = (a, b, hora = T) => E.compara(a, b, hora);

test('lo guardado se lee en su orden, y lo que no se entiende no prende nada', () => {
  assert.deepEqual(E.revisaEfectos(['mapa', 'brillo', 'mapa', 'confeti']), ['brillo', 'mapa']);
  for (const x of [undefined, null, 'brillo', { brillo: true }, 7]) assert.deepEqual(E.revisaEfectos(x), []);
});

test('de siempre no hay ningún efecto; prender uno es una vista propia y apagarlo vuelve a la de siempre', () => {
  assert.deepEqual(P.DE_SIEMPRE.efectos, []);
  const con = P.conEfecto(P.DE_SIEMPRE, 'mapa', true);
  assert.deepEqual(con.efectos, ['mapa']);
  assert.equal(P.seVeDeSiempre(con), false);
  assert.equal(P.seVeDeSiempre(P.conEfecto(con, 'mapa', false)), true);
});

test('una cifra que cambia dice qué decía antes, y no «subió» ni «bajó»', () => {
  const [x, ...mas] = cambios(foto([num('agua', '23')]), foto([num('agua', '24')]));
  assert.equal(mas.length, 0);
  assert.equal(E.diceCambio(x), '24, antes decía 23');
  assert.deepEqual(cambios(foto([num('agua', '23')]), foto([num('agua', '23')])), []);
});

test('lo que no estaba no es un cambio, y dos cuentas distintas no se comparan', () => {
  assert.deepEqual(cambios(foto([]), foto([num('agua', '24')])), []);
  const lluvia = (n, que) => num('lluvia', n, { que: `${que} con aviso de lluvia` });
  assert.deepEqual(cambios(foto([lluvia('79', 'provincias')]), foto([lluvia('8', 'departamentos')])), []);
  assert.equal(cambios(foto([lluvia('79', 'provincias')]), foto([lluvia('80', 'provincias')])).length, 1);
  assert.equal(cambios(foto([num('agua', '23', { extra: 'acumulado' })]), foto([num('agua', '24')])).length, 0);
});

test('que un dato deje de llegar sí es una novedad', () => {
  const [x] = cambios(foto([num('agua', '23')]), foto([num('agua', '', { hay: false })]));
  assert.equal(E.diceCambio(x), 'sin dato, antes decía 23');
});

test('un rojo nuevo lo es solo al llegar al rojo; el tema no repite lo que ya dice su número', () => {
  const de = (rango) => foto([num('agua', '23', { rango })], rango);
  const [x, ...mas] = cambios(de(2), de(3));
  assert.equal(mas.length, 0, 'el tema sobra: su número explica el color');
  assert.equal(x.rojo, true);
  assert.equal(E.diceCambio(x), '23; pasó de naranja a rojo');
  assert.equal(cambios(de(3), de(2))[0].rojo, false);
  assert.equal(cambios(de(3), foto([num('agua', '25', { rango: 3 })], 3))[0].rojo, false, 'ya estaba en rojo');
  const solo = cambios(foto([num('agua', '23')], 1), foto([num('agua', '23')], 3));
  assert.deepEqual(solo.map((y) => [y.clave, y.rojo]), [['tema:servicios', true]]);
});

test('lo pendiente guarda la primera cifra; lo que vuelve a como estaba se olvida, y un rojo que bajó ya no es un rojo nuevo', () => {
  const de = (n, rango = 2) => foto([num('agua', n, { rango })], 0);
  const paso = (pend, a, b, hora = T) => E.junta(pend, cambios(a, b, hora), b);
  const uno = paso([], de('23'), de('24')), dos = paso(uno, de('24'), de('26'));
  assert.equal(E.diceCambio(dos[0]), '26, antes decía 23');
  assert.deepEqual(paso(dos, de('26'), de('23')), []);
  const rojo = paso([], de('23'), de('23', 3)), sigue = paso(rojo, de('23', 3), de('25', 3));
  assert.equal(sigue[0].rojo, true, 'otra cifra no borra que el rojo es nuevo');
  assert.deepEqual(paso(sigue, de('25', 3), de('25')).map((x) => x.rojo), [false]);
  assert.deepEqual(E.junta(rojo, [], foto([])), [], 'lo que ya no se lee no queda en memoria');
});

test('si lo pendiente contaba otra cosa, su cifra vieja no se compara, aunque entre medio faltara el dato; su color sí', () => {
  const de = (n, que, rango = 0) => foto([num('lluvia', n, { que: `${que} con aviso de lluvia`, rango })]);
  const sin = foto([num('lluvia', '', { hay: false })]);
  const sigue = (...fotos) => fotos.reduce(([pend, a], b) => [E.junta(pend, a ? cambios(a, b) : [], b), b], [[], null])[0];
  assert.deepEqual(sigue(de('78', 'provincias'), de('79', 'provincias'), de('8', 'departamentos')), []);
  assert.deepEqual(sigue(de('78', 'provincias'), de('79', 'provincias'), de('8', 'departamentos'), de('9', 'departamentos')).map(E.diceCambio), ['9, antes decía 8']);
  assert.ok(!sigue(de('78', 'provincias'), sin, de('8', 'departamentos')).map(E.diceCambio).join().includes('78'));
  assert.deepEqual(sigue(de('78', 'provincias', 2), de('79', 'provincias', 3), de('8', 'departamentos', 3)).map((x) => [E.diceCambio(x), x.rojo]), [['8; pasó de naranja a rojo', true]]);
});

test('se mueven pocos, primero el rojo, y nunca una cuenta de muertes', () => {
  const muchos = (n, mas) => foto(Array.from({ length: 9 }, (_, k) => num(`n${k}`, String(k + n), k === 7 ? mas : {})));
  const son = E.seMueven(cambios(muchos(0, { rango: 2 }), muchos(1, { rango: 3 })));
  assert.equal(son.length, E.TOPE);
  assert.equal(son[0].id, 'n7');
  const conMuertes = (n) => foto([num('dengue', '100', { que: 'casos de dengue', fallecidos: { grande: n, hora: '2027-01-04', anio: 2026 } })]);
  const muertes = cambios(conMuertes('358'), conMuertes('360'));
  assert.match(muertes[0].nombre, /^Fallecidos por dengue/);
  assert.deepEqual(E.seMueven(muertes), []);
  assert.deepEqual(E.seMueven(cambios(foto([num('v', '3', { victimas: true })]), foto([num('v', '4', { victimas: true })]))), []);
});

test('la marca de un cambio dura quince minutos', () => {
  assert.equal(E.esFresca({ hora: T }, T + 15 * MIN - 1), true);
  assert.equal(E.esFresca({ hora: T }, T + 15 * MIN), false);
});

test('un número suelto dice de qué es, aunque en su tarjeta no haga falta', () => {
  const [x] = cambios(...['7', '8'].map((n) => foto([num('lluvia', n, { que: 'departamentos con aviso de lluvia' })])));
  assert.equal(x.nombre, 'Lluvia: departamentos con aviso');
});

// --- El mapa ----------------------------------------------------------------------------------------------------------------

const capa = (deptos, mas = {}) => ({ capa: { id: 'coinciden', niveles: 'temas', deptos: new Map(Object.entries(deptos)), ...mas }, activos: ['a'] });
test('en el mapa cuenta lo que se ve: el tono y, al juntar temas, la intensidad escrita encima', () => {
  const antes = E.tonos(capa({ 16: { tramo: 1, valor: 1 }, 20: { tramo: 2, valor: 6 }, 15: { tramo: 1, valor: 2 } }));
  assert.deepEqual(E.otroTono(antes, E.tonos(capa({ 16: { tramo: 1, valor: 3 }, 20: { tramo: 3, valor: 7 }, 15: { tramo: 1, valor: 2 } }))), ['20', '16'], 'el más alto primero');
  const tasa = (valor, tramo) => E.tonos(capa({ 16: { tramo, valor } }, { niveles: undefined }));
  assert.deepEqual(E.otroTono(tasa(1.1, 1), tasa(1.2, 1)), [], 'una tasa que se mueve dentro de su tramo no se ve distinta');
  assert.deepEqual(E.otroTono(tasa(1.1, 1), tasa(9, 2)), ['16']);
});
test('un departamento que se queda sin dato, o que vuelve, se ve distinto; el primer dato de una capa no es una novedad', () => {
  const dos = E.tonos(capa({ 16: { tramo: 1, valor: 1 }, 20: { tramo: 2, valor: 6 } })), uno = E.tonos(capa({ 20: { tramo: 2, valor: 6 } }));
  assert.deepEqual(E.otroTono(dos, uno), ['16']);
  assert.deepEqual(E.otroTono(uno, dos), ['16']);
  assert.deepEqual(E.otroTono(E.tonos(capa({})), dos), []);
});
test('pasar una enfermedad a «Por habitante» pinta distinto con los mismos datos, y no es una novedad', () => {
  const de = (tramo, porCasos) => E.tonos(capa({ 15: { tramo, valor: 9 } }, { id: 'dengue', niveles: [], porCasos }));
  assert.deepEqual(E.otroTono(de(4, true), de(1, undefined)), []);
});
test('cambiar de capa, o de temas que contar, no es una novedad del mapa', () => {
  const una = capa({ 16: { tramo: 1, valor: 1 } }), otra = capa({ 16: { tramo: 3, valor: 7 } });
  assert.deepEqual(E.otroTono(null, E.tonos(otra)), []);
  assert.deepEqual(E.otroTono(E.tonos(una), E.tonos({ ...otra, activos: ['a', 'b'] })), []);
  assert.deepEqual(E.otroTono(E.tonos(una), E.tonos({ ...otra, capa: { ...otra.capa, id: 'dengue' } })), []);
});

// --- El repaso --------------------------------------------------------------------------------------------------------------

test('el repaso dice lo que cada fuente cambió, lo que empeoró primero, y calla lo vencido y lo igual', () => {
  const con = (id, delta, mas = {}) => num(id, '5', { cambio: { delta, unidad: '', frente: 'ayer', subirEsPeor: true }, ...mas });
  const son = E.repaso([tema('servicios', [con('baja', -2), con('sube', 3), con('igual', 0), con('vencido', 4, { viejo: true }), num('nada', '9')])], T);
  assert.deepEqual(son.map((x) => x.id), ['sube', 'baja']);
  assert.match(son[0].texto, /^5\. .*3/);
});

/** El ejemplo del contrato con todo aviso en amarillo, salvo los de lluvia, que van en ``rango``. */
function conLluvia(rango) {
  const externo = JSON.parse(readFileSync(new URL('../../../docs/tablero/contrato/ejemplos/externo.json', import.meta.url), 'utf8'));
  for (const i of externo.indicadores) if (i.nivel) i.nivel.rango = i.dimension === 'lluvia' ? rango : Math.min(i.nivel.rango ?? 0, 1);
  return externo;
}

/** Los efectos con una página de mentira: solo importa qué queda escrito donde lee un lector de pantalla. */
async function conVoz() {
  const { efectos } = await import(new URL('efectos-vista.js', JS));
  const nada = () => {}, voz = { textContent: '' };
  const raiz = { before: nada, querySelectorAll: () => [], querySelector: () => null };
  const atencion = efectos({ raiz, voz, puestos: () => ['rojo'], doc: { createElement: () => ({ setAttribute: nada }) }, ventana: {} });
  const llega = (rango, hayInterno, t) => {
    const v = deDocs({ externo: conLluvia(rango) }, t);
    atencion.sigue({ ...v, periodo: 'hoy', t, hayInterno }, v.temas);
  };
  return { atencion, voz, llega };
}
const RETIRAN = { 'el primer dibujo, o lo interno que llega o se va': (a, llega) => llega(3, true, T + MIN), '«Visto»': (a) => a.visto(), 'cerrar la sesión': (a) => a.borra() };

for (const [cual, retira] of Object.entries(RETIRAN)) {
  test(`${cual} retira el cambio que se dijo aquí, y no el aviso que otra página puso en el mismo lugar`, async () => {
    const { atencion, voz, llega } = await conVoz();
    llega(1, false, T);
    llega(3, false, T + 1e3);
    assert.match(voz.textContent, /cambios?\. .*[Ll]luvia/);
    retira(atencion, llega);
    assert.equal(voz.textContent, '');
    llega(1, false, T + 2 * MIN);
    llega(3, false, T + 2 * MIN + 1e3);
    voz.textContent = 'La última imagen es más vieja de lo normal.';
    retira(atencion, llega);
    assert.equal(voz.textContent, 'La última imagen es más vieja de lo normal.');
  });
}
