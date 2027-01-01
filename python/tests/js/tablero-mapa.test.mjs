// El mapa del Tablero sin navegador: que conozca los lugares que hay en el código y que las marcas no se pierdan ni se
// deformen de ida y vuelta. node --test python/tests/js/tablero-mapa.test.mjs
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import test from 'node:test';

const RAIZ = new URL('../../../', import.meta.url), JS = new URL('public/assets/js/tablero/', RAIZ), MAPA = new URL('docs/tablero/mapa/', RAIZ);
const L = await import(new URL('fuente/logica.mjs', MAPA));
const { DIMENSIONES } = await import(new URL('modelo1.js', JS));
const { BLOQUES, DECIDIR } = await import(new URL('pantalla3.js', JS));
const { SUBPESTANAS } = await import(new URL('subpestanas.js', JS));

const fuente = JSON.parse(readFileSync(new URL('fuente/lugares.json', MAPA), 'utf8'));
const pagina = readFileSync(new URL('mapa-tablero.html', MAPA), 'utf8');
const capturas = JSON.parse(/id="capturas">([\s\S]*?)<\/script>/.exec(pagina)[1]);
const pantallas = L.arma(fuente, capturas), lugares = L.indice(pantallas);
const AL_DIA = 'El Tablero cambió. Desde python/: python -m tools.tablero_mapa --capturas';

test('el mapa tiene los mismos temas y vistas públicas que el código', () => {
  const pares = (lista) => lista.map(([id, nombre]) => [id, nombre]);
  assert.deepEqual(capturas.temas, { 'Frente externo': pares(DIMENSIONES), 'Frente interno': pares(BLOQUES), Decidir: pares(DECIDIR), publicas: SUBPESTANAS.filter((s) => !s.desde).map((s) => [s.id, s.enMenu || s.nombre]) }, AL_DIA);
  for (const [id] of [...DIMENSIONES, ...BLOQUES, ...DECIDIR]) assert.ok(lugares.has(`detalle/${id}`), `${id}: ${AL_DIA}`);
});

test('cada lugar dice qué es, y quien lo dibuja existe', () => {
  assert.ok(lugares.size > 100, `solo ${lugares.size} lugares`);
  for (const l of lugares.values()) {
    assert.ok(l.nombre && l.que, `${l.id} no tiene nombre o no dice qué es`);
    if (!l.archivo) continue;
    const ruta = new URL(l.archivo, RAIZ);
    assert.ok(existsSync(ruta), `${l.id}: no existe ${l.archivo}`);
    if (l.funcion) assert.match(readFileSync(ruta, 'utf8'), new RegExp(`(function|const) ${l.funcion}\\b`), `${l.id}: ${l.archivo} no define ${l.funcion}`);
  }
});

test('ningún lugar de lugares.json se quedó sin aparecer en una pantalla', () => {
  const ids = (lista) => lista.flatMap((l) => [l.id, ...ids(l.lugares || [])]);
  const fijos = [...ids(fuente.comunes.lugares), ...fuente.pantallas.filter((p) => !(p.id === 'publico' && SUBPESTANAS.length)).flatMap((p) => ids(p.lugares))];
  assert.deepEqual(fijos.filter((id) => !lugares.has(id)), [], 'su selector ya no encuentra nada');
  const deDetalle = new Set([...lugares.keys()].filter((id) => /^detalle\/.+\//.test(id)).map((id) => id.split('/')[2]));
  assert.deepEqual([...deDetalle].sort(), fuente.detalle.lugares.map((l) => l.id).sort());
  for (const r of fuente.relaciones) assert.ok([r.de, r.a].every((id) => lugares.has(id) || /^detalle:/.test(id)), r.que);
});

test('el camino de un lugar se lee como se llega a él', () => {
  assert.equal(L.donde(lugares, 'amanecio/afuera/servicios'), 'Cómo amaneció › Frente externo › Servicios esenciales');
  assert.equal(L.donde(lugares, 'detalle/agua/tabla'), 'Detalle › Agua › Tabla');
  assert.equal(L.donde(lugares, 'cabecera/menu'), 'Las tres pantallas con cuenta › Cabecera › Menú de pantallas');
  assert.equal(L.donde(lugares, 'viene/nada'), 'viene/nada (ya no está en el mapa)');
  assert.equal(lugares.get('amanecio/afuera/servicios').lleva, 'ventana/tema');
  assert.equal(lugares.get('amanecio/adentro/continuidad').lleva, 'detalle/continuidad');
});

const NOTA = 'Con $& y $1, </script><b>etiquetas</b>, ```cercos```, "comillas" \\ barras\ny otra línea}';
const marca = (mas) => ({ id: 'm1', lugar: 'amanecio/afuera/servicios', accion: 'poner', bloques: ['agua'], posicion: 'despues', nota: NOTA, vista: 'telefono', recuadro: { x: 1, y: 2, ancho: 30, alto: 40 }, hecha: false, pr: null, ...mas });
const DOC = L.normaliza({ guardado: '2027-01-04T12:00:00.000Z', marcas: [marca()], respuestas: { quien: 'La gerencia, a las 7' } }, fuente);

for (const [como, texto] of [['el archivo guardado', L.mete(pagina, DOC)], ['el texto copiado', L.paraAgente(DOC, fuente, lugares)], ['el JSON solo', JSON.stringify(DOC)], ['lo copiado dentro de otro mensaje', `hola\n\n${L.paraAgente(DOC, fuente, lugares)}\ngracias {}`]]) {
  test(`las marcas vuelven iguales desde ${como}`, () => {
    assert.deepEqual(L.normaliza(L.lee(texto), fuente), DOC);
    assert.equal(DOC.marcas[0].nota, NOTA);
  });
}

test('meter marcas no toca nada más del archivo, y se puede repetir', () => {
  const con = L.mete(pagina, DOC), sin = L.mete(con, L.VACIO);
  assert.equal(L.mete(con, DOC), con);
  assert.equal(sin, L.mete(pagina, L.VACIO));
  assert.equal(con.split('</script>').length, pagina.split('</script>').length);
});

test('sin marcas, el error dice qué hace falta', () => {
  for (const malo of ['', 'hola', '{}', '```json\n{"a":1}\n```', '[1]']) assert.throws(() => L.lee(malo), /Hace falta el HTML guardado/, malo);
  for (const malo of [null, 3, {}, { marcas: 'm1' }]) assert.throws(() => L.normaliza(malo, fuente), /falta la lista/);
});

test('una marca torcida queda en su forma, y la de un lugar que ya no existe se conserva', () => {
  const doc = L.normaliza({ guardado: 'ayer', marcas: [
    { lugar: 'viene/otro', accion: 'bailar', bloques: ['agua', 'xx'], recuadro: { x: 1 }, vista: 'reloj', pr: -4 }, marca({ id: '<img>', recuadro: { x: -3, y: 1.6, ancho: 9, alto: 0 } }),
    marca({ id: 'm2' }), marca({ id: 'm2', accion: 'cambiar' }), null, { nota: 'sin lugar' }] }, fuente);
  assert.equal(doc.guardado, null);
assert.equal(new Set(doc.marcas.map((m) => m.id)).size, 4, 'dos marcas con el mismo id');
  assert.deepEqual(doc.marcas[0], { id: 'm1', lugar: 'viene/otro', accion: 'preguntar', bloques: ['agua'], posicion: null, nota: '', vista: 'escritorio', recuadro: null, hecha: false, pr: null });
  assert.equal(doc.marcas[1].recuadro, null);
  assert.match(L.resumen(doc, fuente, lugares), /viene\/otro \(ya no está en el mapa\)/);
});

test('cada acción se puede decir en una frase', () => {
  const frase = (accion, mas) => L.frase(L.normaliza({ marcas: [marca({ accion, ...mas })] }, fuente).marcas[0], fuente, lugares);
  assert.equal(frase('poner'), 'Poner «Agua» en Cómo amaneció › Frente externo › Servicios esenciales, después o debajo');
  assert.equal(frase('reemplazar', { bloques: ['agua', 'mapa'] }), 'Reemplazar Cómo amaneció › Frente externo › Servicios esenciales por «Agua» y «Mapa»');
  assert.equal(frase('poner', { bloques: [] }), 'Poner lo que dice la nota en Cómo amaneció › Frente externo › Servicios esenciales, después o debajo');
  assert.deepEqual(['cambiar', 'quitar', 'preguntar'].map((a) => frase(a)), ['Cambiar Cómo amaneció › Frente externo › Servicios esenciales', 'Quitar Cómo amaneció › Frente externo › Servicios esenciales', 'Pregunta sobre Cómo amaneció › Frente externo › Servicios esenciales']);
});

test('el resumen dice qué falta: bloques sin lugar y preguntas sin responder', () => {
  const texto = L.resumen(DOC, fuente, lugares), sin = /sin lugar:\*\* (.*)\./.exec(texto)[1].split(', ');
  assert.deepEqual(sin, fuente.bloques.map((b) => b.nombre).filter((n) => n !== 'Agua'));
  const [dichas, calladas] = texto.split('**Sin responder**');
  assert.match(dichas, /qué decide con ella\? La gerencia, a las 7/);
  assert.equal(calladas.match(/^- /gm).length, fuente.preguntas.length - 1);
  assert.match(texto, /30 × 40 px, a 1 px del borde izquierdo y 2 px de arriba, en una pantalla de 390 px/);
});

test('«cambiar» o «preguntar» sobre un sitio no le da lugar a un bloque', () => {
  const doc = L.normaliza({ marcas: [marca({ accion: 'cambiar' }), marca({ id: 'm2', accion: 'preguntar' })] }, fuente);
  assert.equal(L.colocados(doc.marcas, fuente.bloques).find((b) => b.id === 'agua').veces, 0);
  assert.equal(L.cuenta(doc.marcas, 'amanecio'), 2);
  assert.equal(L.cuenta(doc.marcas, 'amanecio/afuera/ag'), 0);
  assert.equal(L.siguiente(doc.marcas), 'm3');
});

test('una copia vieja no deshace lo hecho, y lo que falta se avisa', () => {
  const hecha = marca({ hecha: true, pr: 260 }), otra = marca({ id: 'm2', nota: 'otra' });
  assert.deepEqual(L.hereda([marca()], [hecha, otra]), [hecha]);
  assert.deepEqual(L.hereda([marca({ nota: 'cambió' })], [hecha])[0].hecha, false);
  assert.deepEqual(L.perdidas([marca()], [hecha, otra]), [otra]);
});

test('el borrador del navegador gana solo si es posterior al archivo', () => {
  const con = (guardado) => ({ guardado });
  assert.deepEqual([[con('2027-01-02'), con('2027-01-01')], [con('2027-01-01'), con('2027-01-02')], [con('2027-01-01'), con(null)], [null, con(null)], [con(null), con(null)]].map(([b, a]) => L.masNuevo(b, a)), [true, false, true, false, false]);
});

test('el texto de una persona nunca se vuelve etiqueta', () => {
  assert.equal(String(L.html`<p title="${'"><img>'}">${['a<b', L.html`<i>${"d'e"}</i>`]}${null}${false}${0}</p>`), '<p title="&quot;&gt;&lt;img&gt;">a&lt;b<i>d&#39;e</i>0</p>');
});
