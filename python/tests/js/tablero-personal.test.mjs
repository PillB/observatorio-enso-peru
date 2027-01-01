// La vista de cada persona: qué se guarda, qué se puede quitar y qué no, y qué se agrega con el ancho que sobra.
// Sin navegador: node --test python/tests/js/tablero-personal.test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { setFlagsFromString } from 'node:v8';
import { runInNewContext } from 'node:vm';

import { deDocs, deLoQueViene } from './tablero_vista.mjs';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url);
const P = await import(new URL('preferencias.js', JS));
const D = await import(new URL('../../../public/assets/js/tablero/deshacer.js', import.meta.url));
const E = await import(new URL('estilos.js', JS));
const { aligera, gravedad, personaliza, porQueSigue, recuerda } = await import(new URL('disposicion.js', JS));
const { cincoTemas, TEMAS } = await import(new URL('temas.js', JS));
const { quitado } = await import(new URL('paneles.js', JS));
const { pantalla1 } = await import(new URL('pantalla1.js', JS));
const { pantalla2, tablaZonas } = await import(new URL('pantalla2.js', JS));
const { personal } = await import(new URL('personalizar.js', JS));
const { corridaDe, modelos, zonas } = await import(new URL('modelo2.js', JS));

const ejemplo = (n) => JSON.parse(readFileSync(new URL(`../../../docs/tablero/contrato/ejemplos/${n}.json`, import.meta.url), 'utf8'));
const AHORA = Date.parse('2027-01-04T12:10:00Z'); // lunes 4, 07:10 en Lima
const IDS = TEMAS.map((t) => t.id);
const CLAVE = 'enso-tablero-preferencias-v1';

const DOCS = { externo: ejemplo('externo'), interno: ejemplo('interno'), prospectiva: ejemplo('prospectiva') };
/** La vista completa de la primera pantalla con los ejemplos del contrato. */
const hoy = (docs = DOCS) => deDocs(docs, AHORA);
const fila = (id, chip = 'conteo', mas = {}) => ({ id, titulo: id, chip, palabra: chip, grupo: 'calma', numeros: [], mas: [], texto: '', cifra: '', hora: null, lista: [], dichos: [], ...mas });
const dibujada = (filas, pref, { altos = new Map(), apilada = false, bloques = null } = {}) => personaliza({ temas: filas, bloques }, pref, { altos, ids: filas.map((f) => f.id), apilada });
const ve = (v) => v.temas.map((f) => f.id);
const sin = (...ids) => ids.reduce((p, id) => P.conOculto(p, 'tarjetas', id, 0), P.DE_SIEMPRE);

/** Un almacén de mentira. ``falla``: el navegador lo tiene bloqueado, y hasta nombrarlo da error. */
function almacen(texto = null, falla = false) {
  const s = { texto, f: () => { if (falla) throw new Error('SecurityError'); return { getItem: () => s.texto, setItem: (_, x) => { s.texto = x; }, removeItem: () => { s.texto = null; } }; } };
  return s;
}

// --- El orden ------------------------------------------------------------------------------------------------------

test('un tema nuevo entra detrás de su vecino de siempre, y uno que ya no existe no deja hueco', () => {
  assert.deepEqual(P.enOrden(['a', 'b', 'nuevo', 'c'], ['c', 'viejo', 'b', 'a']), ['c', 'b', 'nuevo', 'a']);
  assert.deepEqual(P.enOrden(['nuevo', 'a'], ['a']), ['nuevo', 'a'], 'el primero de siempre no tiene vecino: va al principio');
  assert.deepEqual(P.enOrden(['a', 'b'], undefined), ['a', 'b']);
});

test('mover se detiene en el borde', () => {
  assert.deepEqual(P.movido(['a', 'b', 'c'], 'c', -1), ['a', 'c', 'b']);
  assert.deepEqual(P.movido(['a', 'b', 'c'], 'c', 1), ['a', 'b', 'c']);
  assert.deepEqual(P.movido(['a', 'b', 'c'], 'c', -3), ['c', 'a', 'b'], '«Llevar al inicio»');
});

test('un orden guardado cuando «Lo que viene» tenía otras secciones no la deja vacía ni repite ninguna', () => {
  const de = (viene) => P.renglones({ ...P.DE_SIEMPRE, orden: { viene } }, 'viene');
  assert.deepEqual(de(['medidas', 'zonas', 'lluvia']).flat().sort(), [...P.SECCIONES.viene].sort());
  assert.equal(de(['medidas', 'zonas', 'lluvia']).length, 1, 'las tres van en un renglón');
  assert.deepEqual(de(['medidas', 'mapa-viene', 'previstos']), [['medidas', 'mapa-viene', 'previstos']]);
});

test('una sección nueva sale también en el teléfono, y toda sección tiene nombre', () => {
  P.SECCIONES.amanecio.push('turnos');
  try {
    assert.deepEqual(P.renglones(P.DE_SIEMPRE, 'amanecio', true), [['afuera', 'mapa', 'adentro', 'turnos']]);
  } finally { P.SECCIONES.amanecio.pop(); }
  for (const id of Object.values(P.SECCIONES).flat()) assert.ok(P.SECCION[id], `«${id}» no tiene nombre`);
});

test('bajar algo y volver a subirlo deja la vista original, sin nada guardado', () => {
  const original = ['lluvia', 'rios', 'agua'], bajo = P.conOrden(P.DE_SIEMPRE, 'tarjetas', P.movido(original, 'rios', 1), original);
  assert.equal(P.esDeSiempre(bajo), false);
  assert.equal(P.esDeSiempre(P.conOrden(bajo, 'tarjetas', P.movido(bajo.orden.tarjetas, 'rios', -1), original)), true);
});

// --- Guardar y leer ------------------------------------------------------------------------------------------------

test('lo guardado vuelve igual, y la vista de siempre no deja nada escrito', () => {
  const a = almacen();
  const pref = P.conPliegue(P.conOrden(P.conOculto(P.DE_SIEMPRE, 'tarjetas', 'salud', 1), 'tarjetas', ['salud', 'agua']), 'adentro', true);
  assert.equal(P.guarda(a.f, pref), '');
  assert.deepEqual(P.lee(a.f), { valor: pref, aviso: '' });
  assert.equal(P.guarda(a.f, P.conPliegue(P.conOrden(P.conTodos(pref, 'tarjetas'), 'tarjetas', []), 'adentro', false)), '');
  assert.equal(a.texto, null, 'deshacer cada cambio a mano también es volver a la vista de siempre');
});

test('una vista guardada con las doce filas de antes se lee: el mapa toma el lugar de «No cuadra» y lo de las filas no estorba', () => {
  const de = (x) => P.lee(almacen(JSON.stringify(x)).f);
  const vieja = { v: 1, orden: { amanecio: ['adentro', 'nocuadra', 'afuera'], temas: ['salud', 'agua'] }, plegadas: ['nocuadra', 'adentro'], ocultos: { temas: { lluvia: 2 }, bloques: { entorno: 0 } } };
  assert.deepEqual(de(vieja), { valor: { v: 1, orden: { amanecio: ['adentro', 'mapa', 'afuera'] }, plegadas: ['adentro'], ocultos: { bloques: { entorno: 0 } }, diseno: 'temas', numeros: {}, formulas: [], niveles: {}, anchos: {}, marcas: false, cinta: true, texto: 3, estilo: 'actual', modo: '', efectos: [], periodo: 'temporada', lectura: {}, pantallas: {} }, aviso: '' });
});

const BUENA = { v: 1, orden: { tarjetas: ['agua'] }, plegadas: ['mapa'], ocultos: { tarjetas: { salud: 0 } } };
/** Lo que podría haber en el navegador: de una versión futura, de la del borrador anterior, a medio escribir o tocado a mano. */
const ILEGIBLES = {
  'no es JSON': '{"v":1,', nulo: 'null', 'una lista': '[]', 'otra versión': { ...BUENA, v: 2 }, 'el formato del borrador anterior': { v: 1, plegado: true, ocultos: ['salud'] },
  'orden que no es lista': { ...BUENA, orden: { tarjetas: 'agua' } }, 'orden repetido': { ...BUENA, orden: { tarjetas: ['agua', 'agua'] } }, 'una lista desconocida': { ...BUENA, orden: { otra: [] } },
  'un peso imposible': { ...BUENA, ocultos: { tarjetas: { salud: 9 } } }, 'código en lugar de un tema': { ...BUENA, ocultos: { tarjetas: { '<img src=x>': 0 } } }, 'secciones ocultas': { ...BUENA, ocultos: { amanecio: { afuera: 0 } } },
};
for (const [caso, valor] of Object.entries(ILEGIBLES)) {
  test(`lo guardado no se entiende (${caso}): se ve todo, se dice y no se borra`, () => {
    const texto = typeof valor === 'string' ? valor : JSON.stringify(valor), a = almacen(texto);
    assert.deepEqual(P.lee(a.f), { valor: P.DE_SIEMPRE, aviso: P.NO_SE_LEE });
    assert.equal(a.texto, texto);
  });
}

test('en «Cómo amaneció» queda siempre una sección abierta, aunque lo guardado las pliegue todas, y un tema desconocido no estorba', () => {
  const a = almacen(JSON.stringify({ ...BUENA, plegadas: ['afuera', 'mapa', 'lluvia'], ocultos: { tarjetas: { volcanes: 0 } } }));
  const { valor, aviso } = P.lee(a.f);
  assert.deepEqual([valor.plegadas, aviso], [['afuera', 'mapa'], '']);
  assert.deepEqual(P.lee(almacen(JSON.stringify({ ...BUENA, plegadas: ['afuera', 'mapa', 'adentro', 'medidas'] })).f).valor.plegadas, ['mapa', 'adentro', 'medidas']);
  assert.deepEqual(ve(dibujada([fila('agua'), fila('salud')], valor)), ['agua', 'salud']);
  const dos = P.conPliegue(P.conPliegue(P.DE_SIEMPRE, 'afuera', true), 'mapa', true);
  assert.deepEqual([dos.plegadas, P.conPliegue(dos, 'adentro', true).plegadas], [['afuera', 'mapa'], ['afuera', 'mapa']]);
});

test('un navegador que no deja guardar lo dice, al leer y al escribir', () => {
  const a = almacen(null, true);
  assert.deepEqual(P.lee(a.f), { valor: P.DE_SIEMPRE, aviso: P.NO_SE_LEE, sinAcceso: true });
  assert.equal(P.guarda(a.f, BUENA), P.NO_GUARDA);
});

// --- Lo que no se puede quitar --------------------------------------------------------------------------------------

const alto = { rango: 2, estado: 'atrasado', clase: 'aviso', ambito: { nivel: 'departamento', codigo: '20' } };
const CASOS = [
  ['en rojo', fila('salud', 'r3'), 'en alerta'], ['en naranja', fila('salud', 'r2'), 'en alerta'],
  ['atrasado, y lo último era naranja', fila('salud', 'atrasado', { lista: [alto] }), 'lo último que se supo era una alerta'],
  ['atrasado, y un reporte lo tenía en rojo', fila('salud', 'atrasado', { lista: [{ ...alto, rango: 3, clase: 'reporte' }] }), 'lo último que se supo era una alerta'],
  ['el dengue, las camas y los muertos, sin nivel oficial', fila('sanitario', 'conteo'), 'se ve siempre'],
  ['una crisis en curso, en la versión por grupos', fila('salud', 'conteo', { grupo: 'crisis' }), 'en alerta'],
  ['un grupo que este código no conoce', fila('salud', 'conteo', { grupo: 'emergencia' }), 'en alerta'],
  ['un peligro sin dato', fila('inundacion', 'sin_dato'), 'falta su dato'], ['un peligro al que le falta un lugar', fila('huaicos', 'r0', { falta: 'Tumbes' }), 'falta su dato'],
  ['pasó de conteo a amarillo', fila('salud', 'r1'), 'empeoró desde que lo quitó'], ['dejó de llegar', fila('salud', 'atrasado'), 'empeoró desde que lo quitó'],
];
for (const [caso, f, porque] of CASOS) {
  test(`quitado, se ve igual: ${caso}`, () => {
    const v = dibujada([fila('agua'), f], sin(f.id));
    assert.deepEqual(ve(v), ['agua', f.id]);
    assert.deepEqual(v.quitado.temas.siguen.map((x) => x.porque), [porque]);
  });
}

test('un aviso rojo que llegó a su término ya no es una alerta, y un rojo escrito a mano que venció, tampoco', () => {
  const vencido = { ...alto, rango: 3, motivo: 'El aviso ya venció' };
  const manual = { ...alto, rango: 3, clase: 'manual', motivo: 'Venció el registro manual' };
  assert.deepEqual(ve(dibujada([fila('salud', 'conteo', { lista: [manual] })], sin('salud'))), []);
  const filas = [fila('lluvia', 'r2'), fila('social', 'conteo', { lista: [manual] })];
  assert.deepEqual(ve(dibujada(filas, P.conOrden(P.DE_SIEMPRE, 'tarjetas', ['social', 'lluvia']))), ['lluvia', 'social'], 'ni pasa por encima de un naranja vigente');
  assert.deepEqual(ve(dibujada([fila('salud', 'conteo', { lista: [vencido] })], sin('salud'))), []);
  assert.deepEqual(ve(dibujada([fila('salud', 'conteo', { lista: [{ ...vencido, motivo: 'No respondió' }] })], sin('salud'))), ['salud']);
});

test('lo quitado cuando ya estaba en amarillo no vuelve por seguir igual, y sí si sube', () => {
  const pref = P.conOculto(P.DE_SIEMPRE, 'tarjetas', 'salud', 2);
  assert.deepEqual(ve(dibujada([fila('salud', 'r1')], pref)), []);
  assert.deepEqual(ve(dibujada([fila('salud', 'r2')], pref)), ['salud']);
});

test('un tema que estuvo en alerta y del que la fuente calla sigue a la vista; si se confirma que bajó, no', () => {
  const pref = sin('salud');
  const antes = recuerda([fila('salud', 'r3')], new Map());
  const calla = [fila('salud', 'conteo')];
  assert.deepEqual(ve(dibujada(calla, pref, { altos: recuerda(calla, antes) })), ['salud']);
  const bajo = [fila('salud', 'r0')];
  assert.deepEqual(ve(dibujada(bajo, pref, { altos: recuerda(bajo, antes) })), []);
  const amedias = [fila('salud', 'r1', { falta: 'Tumbes' })];
  assert.deepEqual([...recuerda(amedias, antes)], [['salud', 3]], 'con un lugar sin leer no se sabe si bajó');
  assert.deepEqual([...recuerda([fila('salud', 'r2')], antes)], [['salud', 2]], 'si se confirma que bajó a naranja, eso es lo último que se supo');
});

test('en un orden propio, lo rojo cuya fuente calla sigue arriba y no cae al último lugar', () => {
  const antes = recuerda([fila('lluvia', 'r3'), fila('rios', 'r2'), fila('agua')], new Map());
  const calla = [fila('lluvia', 'sin_dato'), fila('rios', 'r2'), fila('agua')];
  const v = dibujada(calla, P.conOrden(P.DE_SIEMPRE, 'tarjetas', ['agua', 'rios', 'lluvia']), { altos: recuerda(calla, antes) });
  assert.deepEqual(ve(v), ['lluvia', 'rios', 'agua']);
});

test('lo quitado en amarillo que baja a verde y vuelve a amarillo es un aviso nuevo: se ve', () => {
  const quitado = P.conOculto(P.DE_SIEMPRE, 'tarjetas', 'salud', 2), dia = (chip) => ({ temas: [fila('salud', chip)], bloques: null });
  const trasVerde = aligera(quitado, dia('r0'), new Map());
  assert.deepEqual(trasVerde.ocultos.tarjetas, { salud: 0 });
  assert.deepEqual(ve(dibujada(dia('r1').temas, trasVerde)), ['salud']);
  assert.equal(aligera(quitado, dia('r1'), new Map()), quitado, 'si sigue igual no se escribe nada');
  assert.equal(aligera(quitado, dia('sin_dato'), new Map()), quitado, 'que la fuente calle no es que haya bajado');
  assert.equal(aligera(quitado, dia('conteo'), new Map([['salud', 3]])), quitado, 'ni un conteo de otra fuente, si lo último fue un rojo');
  const vencido = P.conOculto(P.DE_SIEMPRE, 'bloques', 'equipo', 1), con = (vencidos) => ({ temas: [], bloques: [{ id: 'equipo', titulo: 'Equipo', vencidos }] });
  assert.deepEqual(dibujada([], aligera(vencido, con(0), new Map()), { bloques: con(3).bloques }).bloques.length, 1, 'un bloque que se puso al día y vuelve a vencer');
});

// --- La vista durante la visita, sin navegador -------------------------------------------------------------------------

globalThis.document ??= {}; // lo nombra el pintor, que aquí no pinta nada
const pieza = () => ({ textContent: '', replaceChildren() {}, focus() {} });
/** Un navegador de mentira: sus pestañas comparten lo guardado, y lo que una escribe les llega a las demás como aviso. */
function navegador(guardado) {
  const n = { texto: JSON.stringify(guardado), callado: false, oyen: new Map(), salud: () => JSON.parse(n.texto).ocultos.tarjetas?.salud, pestana: () => pestana(n) };
  return n;
}
function pestana(n) {
  const mia = {}, oye = {}, escribe = (x) => { if (x === n.texto) return; n.texto = x; for (const [otra, f] of n.oyen) if (otra !== mia && !n.callado) f({ key: CLAVE }); };
  const niega = () => { throw new Error('bloqueado'); };
  const deposito = { getItem: () => (mia.sinLeer ? niega() : n.texto), setItem: (_, x) => (mia.sinEscribir ? niega() : escribe(x)), removeItem: () => escribe(null) };
  const dialogo = { open: false, querySelector: pieza, querySelectorAll: () => [], addEventListener: (que, f) => { oye[que] = f; }, close() {} };
  let v = null, hora = 0;
  const dibuja = () => { p.sigue(v, hora); return ve(p.vista(v)); };
  const p = personal({ dialogo, redibuja: () => dibuja(), pantalla: () => 1, apilada: () => false, ids: ['lluvia', 'salud'], almacen: () => deposito, reloj: { setTimeout() {}, clearTimeout() {} }, ventanaDe: { addEventListener: (_, f) => n.oyen.set(mia, f) } });
  return Object.assign(mia, {
    p, dibuja, suelta: () => { v = null; }, quita: (id) => oye.change({ target: { dataset: { casilla: `tarjetas:${id}` }, checked: false } }),
    /** Llega un dato con Salud así. Devuelve qué temas se ven. */
    llega(chip, bloques = null) { v = { temas: [fila('lluvia', 'r3'), fila('salud', chip)], bloques }; hora += 1; return dibuja(); },
  });
}
const QUITADA = P.conOculto(P.DE_SIEMPRE, 'tarjetas', 'salud', 2);

test('lo quitado en amarillo se anota sin peso apenas llega en verde, también si en el medio estuvo en naranja', () => {
  const n = navegador(QUITADA), una = n.pestana();
  assert.deepEqual(['r1', 'r2', 'r0', 'r1'].map((chip) => [una.llega(chip).includes('salud'), n.salud()]), [[false, 2], [true, 2], [false, 0], [true, 0]]);
});

test('una pestaña que quedó atrás, con un verde de hace horas, no deshace lo que en otra se quitó en amarillo', () => {
  const n = navegador(P.DE_SIEMPRE), atras = n.pestana(), delante = n.pestana();
  atras.llega('r0');
  delante.llega('r1');
  delante.quita('salud');
  assert.equal(n.salud(), 2, 'la de atrás recibió el aviso y se volvió a dibujar con su verde viejo');
  assert.deepEqual([atras.dibuja(), n.salud()], [['lluvia'], 2], 'tampoco al volver a mirarla, antes de que le llegue un dato');
  assert.deepEqual([atras.llega('r1'), delante.llega('r1'), n.salud()], [['lluvia'], ['lluvia'], 2]);
  assert.deepEqual([atras.llega('r0'), n.salud()], [['lluvia'], 0], 'con un dato nuevo, sí');
});

test('si otra pestaña cambió la vista y su aviso no llegó, no se anota nada hasta el dato siguiente', () => {
  const n = navegador(QUITADA), una = n.pestana();
  una.llega('r1');
  n.texto = JSON.stringify(P.conPliegue(QUITADA, 'adentro', true)); // sin aviso
  una.llega('r0');
  assert.deepEqual([n.salud(), JSON.parse(n.texto).plegadas], [2, ['adentro']], 'ese verde pudo llegar antes de que la otra lo quitara');
  una.dibuja();
  assert.equal(n.salud(), 2, 'volver a dibujar ese mismo verde no lo hace nuevo');
  una.llega('r0');
  assert.deepEqual([n.salud(), JSON.parse(n.texto).plegadas], [0, ['adentro']]);
});

test('si se cambia algo en la pestaña atrasada antes de que le llegue el aviso, tampoco se deshace lo de la otra', () => {
  const n = navegador(P.DE_SIEMPRE), una = n.pestana();
  una.llega('r0');
  n.texto = JSON.stringify(QUITADA); // la otra la quitó en amarillo y el aviso no llegó
  una.quita('lluvia');
  una.dibuja();
  assert.deepEqual([n.salud(), JSON.parse(n.texto).ocultos.tarjetas.lluvia !== undefined], [2, true], 'los dos cambios quedan, y el verde viejo no cuenta');
});

const plegadasDe = (una) => una.p.vista({ temas: [], bloques: null }).disposicion.plegadas;
test('lo que no se pudo guardar no se pierde cuando otra pestaña cambia algo, y se guarda en cuanto se puede', () => {
  const n = navegador(P.DE_SIEMPRE), una = n.pestana(), otra = n.pestana();
  una.llega('r0'); otra.llega('r0');
  n.callado = true;
  otra.p.acciones.pliega('mapa');
  una.sinEscribir = true;
  una.p.acciones.pliega('adentro');
  n.oyen.get(una)({ key: CLAVE }); // el aviso llega tarde
  assert.deepEqual([plegadasDe(una).toSorted(), una.p.avisos()], [['adentro', 'mapa'], [P.NO_GUARDA]]);
  una.sinEscribir = false;
  una.p.acciones.desglose();
  assert.deepEqual([JSON.parse(n.texto).plegadas.toSorted(), una.p.avisos()], [['adentro', 'mapa'], []]);
});

test('salir con algo sin guardar no deja datos de adentro en la memoria, y el aviso de otra pestaña no da error', async () => {
  setFlagsFromString('--expose-gc');
  const barre = runInNewContext('gc'), pasa = () => new Promise((listo) => { setTimeout(listo); });
  const n = navegador(P.conOculto(P.DE_SIEMPRE, 'bloques', 'entorno', 1)), una = n.pestana();
  una.sinEscribir = true;
  const bloque = (() => { const b = { id: 'entorno', titulo: 'Entorno', grande: '0', vencidos: 0, registros: [{ sede: 'A-0101' }] }; una.llega('r0', [b]); return new WeakRef(b.registros); })();
  una.p.acciones.pliega('adentro');
  una.suelta();
  una.p.cierra();
  await pasa(); barre();
  assert.equal(bloque.deref(), undefined);
  n.texto = JSON.stringify(P.conPliegue(JSON.parse(n.texto), 'mapa', true));
  una.llega('r0');
  n.oyen.get(una)({ key: CLAVE });
  assert.deepEqual(plegadasDe(una).toSorted(), ['adentro', 'mapa']);
});

test('dos pestañas que tocan el mismo tema: quedan los dos cambios, y deshacer quita solo el de esta', () => {
  const d = P.DE_SIEMPRE, mio = P.conPeso(d, 'servicios', 'papa', 0), otro = P.conPeso(d, 'servicios', 'transporte', 0.5), metodo = P.conMetodo(d, 'servicios', 'medio');
  assert.deepEqual(D.conPendiente(otro, d, mio).niveles.servicios, { metodo: 'peor', pesos: { transporte: 0.5, papa: 0 } });
  assert.deepEqual(D.conPendiente(metodo, d, mio).niveles.servicios, { metodo: 'medio', pesos: { papa: 0 } });
  assert.deepEqual(D.deshace(P.conPeso(mio, 'servicios', 'transporte', 0.5), D.conHecho([], d, mio)), otro);
  const quito = P.conOculto(d, 'tarjetas', 'salud', 1), dos = P.conOculto(quito, 'tarjetas', 'agua', 0);
  assert.deepEqual(D.deshace(dos, [[d, quito]]).ocultos, { tarjetas: { agua: 0 } });
});

test('las fórmulas se juntan una por una: dos de dos pestañas quedan las dos, y deshacer borra solo la suya', () => {
  const arma = (p, limite, tema) => { const { pref, id } = P.conFormula(p, { formula: 'contar', medida: 'lluvia-departamentos', op: 'min', limite, donde: [] }); return P.conNumerosDe(pref, tema, [id], []); };
  const d = P.DE_SIEMPRE, mia = arma(d, 3, 'inundacion'), otra = arma(d, 1, 'huaicos'), juntas = D.conPendiente(otra, d, mia);
  const limiteDe = (p, tema) => p.formulas.find((f) => f.id === p.numeros[tema][0]).limite;
  assert.deepEqual([limiteDe(juntas, 'inundacion'), limiteDe(juntas, 'huaicos'), juntas.formulas.length], [3, 1, 2]);
  const luego = arma(mia, 1, 'huaicos'), sin = D.deshace(luego, [[d, mia]]);
  assert.deepEqual([sin.formulas.map((f) => f.limite), Object.keys(sin.numeros)], [[1], ['huaicos']]);
  assert.deepEqual(D.conPendiente(luego, mia, P.sinFormula(mia, mia.formulas[0].id)).formulas.map((f) => f.limite), [1], 'una baja pendiente también se aplica');
  assert.ok(P.revisa(JSON.parse(JSON.stringify(juntas))), 'y lo que queda se puede volver a leer');
});

test('una fórmula borrada no le deja su nombre a otra: nada de la vieja pasa a la nueva', () => {
  const arma = (p, limite, tema) => { const { pref, id } = P.conFormula(p, { formula: 'contar', medida: 'dengue-se', op: 'min', limite, donde: [] }); return P.conNumerosDe(pref, tema, [id], []); };
  const a = arma(P.DE_SIEMPRE, 3, 'inundacion'), id = a.formulas[0].id, b = arma(P.sinFormula(a, id), 1, 'inundacion'), suya = b.formulas[0].id;
  assert.notEqual(suya, id);
  assert.deepEqual(D.conPendiente(b, a, P.conPeso(a, 'inundacion', id, 0)), b, 'un peso pendiente de la vieja');
  assert.deepEqual(D.conPendiente(b, a, P.sinFormula(a, id)), b, 'la baja pendiente de la vieja');
  const conCero = P.conPeso(b, 'inundacion', suya, 0);
  assert.deepEqual(D.deshace(conCero, [[a, P.conPeso(a, 'inundacion', id, 0)]]), conCero, 'deshacer el peso de la vieja');
  const llena = Array.from({ length: 11 }).reduce((p) => arma(p, 2, 'huaicos'), arma(P.DE_SIEMPRE, 5, 'servicios')), era = llena.numeros.servicios[0];
  const sin = P.sinFormula(llena, era), otra = arma(sin, 9, 'sanitario'), vuelta = D.deshace(otra, [[llena, sin]]);
  assert.equal(vuelta.formulas.find((f) => f.id === vuelta.numeros.servicios[0]).limite, 5, 'la tarjeta muestra la suya, y no la de la otra pestaña');
  assert.equal(P.lee(almacen(JSON.stringify(vuelta)).f).aviso, P.EN_PARTE, 'son trece y caben doce: al releer se dice');
});

test('con una colisión en la vista de dos pestañas, deshacer deja exactamente la de la otra', () => {
  const arma = (p, limite, tema) => { const { pref, id } = P.conFormula(p, { formula: 'contar', medida: 'lluvia-departamentos', op: 'min', limite, donde: [] }); return P.conNumerosDe(pref, tema, ['rios', 'lluvia', id], ['rios', 'lluvia']); };
  const d = P.DE_SIEMPRE, a = arma(d, 3, 'inundacion');
  for (const tema of ['inundacion', 'huaicos']) { const x = arma(d, 1, tema); assert.deepEqual(D.deshace(D.conPendiente(x, d, a), [[d, a]]), x, tema); }
});

test('al azar, con una sola pestaña deshacer deja la vista de antes, y con otra al lado lo que queda siempre se puede leer', () => {
  let s = 7; const azar = (n) => { s = (s * 1103515245 + 12345) % 2147483648; return Math.floor(s / 65536) % n; };
  const temas = ['servicios', 'inundacion', 'sanitario'];
  const PASOS = [
    (p) => P.conPliegue(p, ['afuera', 'mapa', 'adentro'][azar(3)], azar(2) === 0), (p) => P.conPeso(p, temas[azar(3)], ['agua', 'luz', ...p.formulas.map((f) => f.id)][azar(2 + p.formulas.length)], [0, 0.5, 1][azar(3)]),
    (p) => P.conMetodo(p, temas[azar(3)], ['peor', 'medio', 'promedio'][azar(3)]), (p) => P.conOculto(p, 'tarjetas', ['agua', 'salud'][azar(2)], [null, 0, 1][azar(3)]),
    (p) => { const { pref, id } = P.conFormula(p, { formula: 'contar', medida: 'lluvia-departamentos', op: 'min', limite: 1 + azar(3), donde: [] }); return id ? P.conNumerosDe(pref, temas[azar(3)], [id], []) : p; },
    (p) => (p.formulas.length ? P.sinFormula(p, p.formulas[azar(p.formulas.length)].id) : p), (p) => P.original(p),
  ];
  const pasos = (p, n) => Array.from({ length: n }).reduce((q) => P.revisa(JSON.parse(JSON.stringify(PASOS[azar(PASOS.length)](q)))), p);
  for (let k = 0; k < 4000; k += 1) {
    const base = pasos(P.DE_SIEMPRE, azar(5)), a = pasos(base, 1 + azar(4));
    assert.ok(D.mismaVista(D.deshace(a, [[base, a]]), base));
    for (const x of [D.deshace(pasos(a, 2), [[base, a]]), D.conPendiente(pasos(base, 2), base, a)]) {
      if (x.formulas.length > 12) continue; // esas se dicen al releer
      assert.ok(D.mismaVista(P.revisa(JSON.parse(JSON.stringify(x))), x), JSON.stringify(x));
      assert.equal(new Set(x.formulas.map((f) => f.id)).size, x.formulas.length);
    }
  }
});

test('los cambios seguidos de una ventana se guardan como uno solo', () => {
  const uno = P.conPliegue(P.DE_SIEMPRE, 'mapa', true), dos = P.conMetodo(uno, 'servicios', 'medio');
  assert.deepEqual(D.conHecho(D.conHecho([], P.DE_SIEMPRE, uno), uno, dos), [[P.DE_SIEMPRE, dos]]);
  assert.equal(D.conHecho([[P.DE_SIEMPRE, uno]], dos, uno).length, 2, 'otra pestaña cambió algo en el medio');
});

test('si un momento no se puede leer, un cambio no borra la vista que ya se conocía', () => {
  const n = navegador(P.conPliegue(P.DE_SIEMPRE, 'mapa', true)), una = n.pestana();
  una.llega('r0');
  una.sinLeer = true;
  una.p.acciones.pliega('adentro');
  assert.deepEqual(JSON.parse(n.texto).plegadas.toSorted(), ['adentro', 'mapa']);
});

test('deshacer quita lo de esta ventana y deja lo que otra pestaña cambió', () => {
  const de = P.DE_SIEMPRE, a = P.conPeso(P.conPliegue(de, 'mapa', true), 'servicios', 'agua', 0), b = P.conMetodo(a, 'sanitario', 'medio');
  const hechos = [[de, P.conPliegue(de, 'mapa', true)], [P.conPliegue(de, 'mapa', true), a]];
  assert.deepEqual(D.deshace(a, hechos), de);
  assert.deepEqual(D.deshace(P.conPliegue(b, 'adentro', true), hechos), P.conPliegue(P.conMetodo(de, 'sanitario', 'medio'), 'adentro', true));
  const despues = P.conPeso(a, 'servicios', 'agua', 0.5);
  assert.deepEqual(D.deshace(despues, hechos).niveles.servicios.pesos, { agua: 0.5 }, 'lo que otra pestaña volvió a cambiar no se toca');
  assert.deepEqual(D.deshace(P.original(b), [[b, P.original(b)]]), b, 'y «Volver a la vista original» también se deshace');
});

test('al salir no queda en la memoria de la página ningún dato de adentro', async () => {
  setFlagsFromString('--expose-gc');
  const barre = runInNewContext('gc'), pasa = () => new Promise((listo) => { setTimeout(listo); });
  for (const [como, sale] of [['salir', (una) => una.p.cierra()], ['vence en la sala, que no dibuja la vista de nadie', (una) => una.p.sigue({ temas: [], bloques: null }, 9)]]) {
    const una = navegador(P.conOculto(P.DE_SIEMPRE, 'bloques', 'entorno', 0)).pestana();
    const bloques = (() => { const l = ['entorno', 'inspeccion'].map((id) => ({ id, titulo: id, grande: '2', vencidos: 0, registros: [{ sede: 'A-0101' }] })); una.llega('r0', l); return l.map((b) => new WeakRef(b.registros)); })();
    await pasa(); barre();
    assert.ok(bloques.every((b) => b.deref()), 'mientras se ven, están');
    una.suelta();
    sale(una);
    await pasa(); barre();
    assert.deepEqual(bloques.map((b) => b.deref()), [undefined, undefined], como);
  }
});

test('un bloque de «Frente interno» quitado vuelve cuando sus datos vencen', () => {
  const bloque = (vencidos) => ({ id: 'equipo', titulo: 'Equipo', vencidos });
  const pref = P.conOculto(P.DE_SIEMPRE, 'bloques', 'equipo', 0);
  const ids = (vencidos) => dibujada([], pref, { bloques: [bloque(vencidos)] }).bloques.length;
  assert.deepEqual([ids(0), ids(2)], [0, 1]);
});

test('plegada, «Frente interno» dice cómo están todos sus bloques, también los quitados; y cuántas agencias atienden no se puede quitar', () => {
  const v = hoy(), pref = v.bloques.reduce((p, b) => P.conOculto(p, 'bloques', b.id, 1), P.conPliegue(P.DE_SIEMPRE, 'adentro', true));
  const suya = personaliza(v, pref, { altos: new Map(), ids: IDS });
  assert.deepEqual(suya.bloques.map((b) => b.id), ['continuidad']);
  const tira = /data-seccion="adentro"[^]*?<\/section>/.exec(String(pantalla1(suya, AHORA)))[0];
  for (const b of v.bloques) assert.ok(tira.includes(`<b>${b.grande}</b>`) && tira.includes(b.titulo), b.titulo);
});

test('sin sesión no hay bloques que quitar, y no se inventa una lista vacía', () => {
  assert.equal(dibujada([fila('agua')], P.conOculto(P.DE_SIEMPRE, 'bloques', 'equipo', 0)).bloques, null);
});

// --- El orden de la persona frente al de la gravedad ----------------------------------------------------------------

test('en un orden propio, lo rojo va primero y lo naranja después; lo demás, como lo puso la persona', () => {
  const calla = { ...alto, rango: 3 };
  const filas = [fila('lluvia', 'r2'), fila('rios', 'r1'), fila('agua'), fila('salud', 'atrasado', { lista: [calla] }), fila('social', 'r3')];
  const pref = P.conOrden(P.DE_SIEMPRE, 'tarjetas', ['agua', 'rios', 'salud', 'social', 'lluvia']);
  assert.deepEqual(ve(dibujada(filas, pref)), ['salud', 'social', 'lluvia', 'agua', 'rios'], 'también lo que era rojo cuando su fuente calló');
  assert.deepEqual(ve(dibujada(filas, P.DE_SIEMPRE)), ['lluvia', 'rios', 'agua', 'salud', 'social'], 'sin orden propio, el de siempre no cambia');
});

test('en un orden propio, el rojo del equipo también va primero, y su ámbar no', () => {
  const del = (rango) => ({ color: { rango } }), filas = [fila('lluvia', 'r2'), fila('agua', 'conteo', del(3)), fila('salud', 'conteo', del(2)), fila('rios')];
  const pref = P.conOrden(P.DE_SIEMPRE, 'tarjetas', ['rios', 'salud', 'lluvia', 'agua']);
  assert.deepEqual(ve(dibujada(filas, pref)), ['agua', 'lluvia', 'rios', 'salud']);
});

test('una crisis en curso que no lleva nivel cuenta como naranja mientras no se sepa que terminó', () => {
  const visto = recuerda([fila('social', 'conteo', { grupo: 'crisis' })], new Map());
  assert.deepEqual([...visto], [['social', 2]]);
});

test('una crisis en curso sin nivel va, en un orden propio, detrás de lo rojo y delante de lo amarillo', () => {
  const g = (id, chip, grupo) => fila(id, chip, { grupo });
  const filas = [g('a', 'r3', 'crisis'), g('b', 'r3', 'crisis'), g('c', 'conteo', 'crisis'), g('d', 'r1', 'riesgo'), g('e', 'r1', 'riesgo')];
  const v = dibujada(filas, P.conOrden(P.DE_SIEMPRE, 'tarjetas', ['e', 'd', 'c', 'b', 'a']), { altos: recuerda(filas, new Map()) });
  assert.deepEqual(ve(v), ['b', 'a', 'c', 'e', 'd']);
});

// --- Cualquier preferencia, cualquier día ---------------------------------------------------------------------------

/** Números al azar que se repiten con la misma semilla: una falla se puede volver a ver. */
function azar(semilla) {
  let s = semilla;
  return (n) => { s = (Math.imul(s, 1103515245) + 12345) >>> 0; return (s >>> 8) % n; };
}
const CHIPS = ['r0', 'r1', 'r2', 'r3', 'conteo', 'sin_dato', 'atrasado'];
const mezcla = (r, l) => l.map((x) => [r(1e6), x]).sort((a, b) => a[0] - b[0]).map(([, x]) => x);

test('con 3 000 días y vistas al azar no se pierde un tema en alerta, no cambia un dato y se dice todo lo que falta', () => {
  let conAlgoFuera = 0;
  for (let semilla = 1; semilla <= 3000; semilla++) {
    const r = azar(semilla), grupos = r(2) ? ['crisis', 'riesgo', 'calma'] : null;
    const filas = IDS.map((id) => fila(id, CHIPS[r(CHIPS.length)], { falta: r(5) ? '' : 'Tumbes', ...(grupos && { grupo: grupos[r(3)] }) }));
    let pref = P.conOrden(P.DE_SIEMPRE, 'tarjetas', mezcla(r, IDS).slice(r(IDS.length + 1)));
    for (const id of mezcla(r, IDS).slice(r(IDS.length))) pref = P.conOculto(pref, 'tarjetas', id, r(3));
    const original = structuredClone(filas), v = dibujada(filas, pref), vistos = ve(v), fuera = v.quitado.temas.fuera.map((f) => f.id);
    const dice = `semilla ${semilla}`;
    assert.deepEqual(filas, original, `${dice}: la vista completa no se toca`);
    assert.deepEqual([...vistos, ...fuera].sort(), [...IDS].sort(), `${dice}: cada tema está a la vista o dicho como quitado, una sola vez`);
    for (const f of filas.filter((x) => ['r2', 'r3'].includes(x.chip) || x.grupo === 'crisis' || x.id === 'sanitario')) assert.ok(vistos.includes(f.id), `${dice}: falta ${f.id}, ${f.chip}`);
    for (const f of v.temas) assert.deepEqual(f, original.find((x) => x.id === f.id), `${dice}: ${f.id} cambió`);
    assert.ok(fuera.every((id) => id in pref.ocultos.tarjetas), `${dice}: salió uno que nadie quitó`);
    conAlgoFuera += fuera.length > 0;
  }
  assert.ok(conAlgoFuera > 1000, `solo ${conAlgoFuera} casos quitaron algo: la prueba no estaría probando nada`);
});

// --- Con los datos del contrato -------------------------------------------------------------------------------------

const tarjetasDe = (texto) => new Map([...String(texto).matchAll(/<li class="tb-tema"[^]*?data-tema="(\w+)"[^]*?(?=<li class="tb-tema"|<\/ul>)/g)].map(([todo, id]) => [id, todo]));

test('quien quita todo lo que se puede sigue viendo los peligros, con las mismas palabras, y lee qué quitó', () => {
  const v = hoy(), pref = v.temas.reduce((p, f) => P.conOculto(p, 'tarjetas', f.id, gravedad(f)), P.DE_SIEMPRE);
  const dibuja = (suya) => String(pantalla1(personaliza(v, suya, { altos: new Map(), ids: IDS }), AHORA));
  const antes = tarjetasDe(dibuja(P.DE_SIEMPRE)), texto = dibuja(pref), quedan = tarjetasDe(texto);
  assert.deepEqual([...antes.keys()], IDS);
  assert.deepEqual([...quedan.keys()], IDS.filter((id) => id !== 'enfermedades'), 'en el ejemplo, los tres peligros están en alerta o sin dato, y el sistema sanitario se ve siempre');
  for (const [id, suya] of quedan) assert.equal(suya, antes.get(id));
  assert.match(texto, /Fuera de su vista: Enfermedades \(/);
});

test('un tema con fallecidos no se puede quitar aunque no lleve color; con cero o sin dato, sí', () => {
  const t = (numeros) => ({ id: 'enfermedades', chip: 'conteo', dichos: [], lista: [], numeros }), caso = (grande) => ({ id: 'dengue', grande: '20', fallecidos: { grande } });
  for (const [numeros, dice] of [[[caso('470')], 'tiene fallecidos'], [[caso('0')], ''], [[caso('s/d')], ''], [[{ id: 'victimas-huaicos', grande: '3' }], 'tiene fallecidos'], [[{ id: 'victimas-huaicos', grande: '0' }], '']]) {
    assert.equal(porQueSigue(t(numeros), new Map(), 2), dice);
  }
});

test('un tema que se quitó dice en el pie sus números de hoy', () => {
  const v = hoy(), tema = { ...v.temas.find((t) => t.id === 'enfermedades'), chip: 'conteo', palabra: 'Sin escala', texto: '+13,8 % episodios de diarrea' };
  assert.match(texto(quitado({ fuera: [tema], siguen: [] }, 'tarjetas')), /^Fuera de su vista: Enfermedades \(\+13,8 % episodios de diarrea\)\. /);
  const con = cincoTemas(hoy().filas).find((t) => t.numeros.some((x) => x.hay));
  assert.ok(con.texto.startsWith(`${con.numeros.find((x) => x.hay).grande} `), 'cincoTemas arma ese texto');
});

test('el pie dice de cada tema quitado su nivel o su falta, su cifra con lo que cambió, y si lo dice un modelo', () => {
  const pie = (f) => texto(quitado({ fuera: [{ titulo: 'Tema', ...f }], siguen: [] }, 'tarjetas'));
  const modelo = [{ clase: 'modelo' }], medido = [{ clase: 'observado' }];
  for (const [f, dice] of [
    [{ chip: 'conteo', palabra: 'Conteo', texto: 'Dengue', cifra: '358 muertes', cambio: '12 más que ayer', dichos: medido }, '358 muertes, 12 más que ayer'],
    [{ chip: 'atrasado', palabra: 'Atrasado', texto: 'Sin leer desde ayer', cifra: '' }, 'atrasado, Sin leer desde ayer'], [{ grande: '46', vencidos: 2 }, '46, 2 vencidos'],
    [{ chip: 'sin_dato', palabra: 'Sin dato', texto: 'La página no respondió', cifra: '' }, 'sin dato'],
    [{ chip: 'conteo', palabra: 'Conteo', texto: 'Vías con crecida posible', cifra: '634 km', dichos: modelo, modelo: true }, '634 km (modelo)'],
    [{ chip: 'r1', palabra: 'Amarillo', texto: 'Piura', cifra: '7 tramos', dichos: medido, modelo: true }, 'amarillo (modelo), 7 tramos'],
    [{ chip: 'r1', palabra: 'Amarillo', texto: 'Piura', cifra: '', modelo: true }, 'amarillo (modelo), Piura (modelo)'],
    [{ chip: 'conteo', palabra: 'Conteo', texto: 'Lluvia según el modelo', cifra: '', modelo: true }, 'Lluvia según el modelo'],
  ]) assert.ok(pie(f).startsWith(`Fuera de su vista: Tema (${dice}). `), `${dice} ≠ ${pie(f)}`);
});

// --- Lo que dice una tira plegada -------------------------------------------------------------------------------------

const texto = (h) => String(h).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
const tiraDe = (h, id) => [...new RegExp(`data-seccion="${id}"[^]*?</section>`).exec(String(h))[0].matchAll(/<li[^>]*>([^]*?)<\/li>/g)].map(([, li]) => texto(li));
const PLEGADA = { amanecio: [['afuera', 'mapa', 'adentro']], viene: [['previstos', 'mapa-viene', 'medidas']], plegadas: ['mapa', 'adentro', 'mapa-viene', 'medidas'], pliega: true };
const viene = (docs) => deLoQueViene(docs, AHORA, { disposicion: PLEGADA });

test('sin sesión o sin proyección, una tira dice que no hay dato: nunca cero ni vacía', () => {
  const sinInterno = { ...DOCS, interno: null }, p1 = pantalla1({ ...hoy(sinInterno), disposicion: PLEGADA }, AHORA);
  assert.deepEqual(tiraDe(p1, 'adentro'), ['s/d sin datos internos']);
  assert.equal(tiraDe(pantalla2(viene(sinInterno), AHORA), 'medidas')[0], 's/d sin datos internos');
  assert.deepEqual(tiraDe(pantalla2(viene({ ...DOCS, prospectiva: null }), AHORA), 'mapa-viene'), ['s/d lluvia fuerte']);
});

test('la tira del mapa nombra los departamentos donde coinciden más temas, y sin ninguna capa dice que no hay dato', () => {
  const v = hoy(), dice = tiraDe(pantalla1({ ...v, disposicion: PLEGADA }, AHORA), 'mapa');
  assert.ok(dice.length > 0 && dice.length <= 3 && dice.every((x) => /\d temas? en alerta/.test(x)), dice.join(' | '));
  assert.deepEqual(tiraDe(pantalla1({ ...hoy({ externo: null, interno: null, prospectiva: null }), disposicion: PLEGADA }, AHORA), 'mapa'), ['s/d no llegó ninguna capa']);
});

test('la tira de «Medidas» cuenta las vencidas, las que esperan y las abiertas, y dice de qué señales hay dato y de cuáles no', () => {
  const m = (id, estado, vence) => ({ tipo: 'medida', id, titulo: id, estado, plazo: 'corto', area: 'otra', vence });
  const senal = (titulo, hay) => ({ titulo, texto: 'una frase larga', hay }), tres = [senal('Sociales', true), senal('Ambientales', true), senal('Alimentos', false)];
  const v = viene({ ...DOCS, interno: { ...DOCS.interno, registros: [m('a', 'propuesta', '2027-01-02'), m('b', 'propuesta', '2027-01-09'), m('c', 'en_curso', '2027-01-03'), m('d', 'en_curso', null)] } });
  assert.deepEqual(tiraDe(pantalla2({ ...v, senales: tres }, AHORA), 'medidas'), ['2 medidas vencidas', '2 por decidir', '4 medidas abiertas', '2 señales con dato: sociales y ambientales', 's/d alimentos']);
  assert.deepEqual(tiraDe(pantalla2({ ...v, senales: [senal('Sociales', true)] }, AHORA), 'medidas').slice(3), ['1 señal con dato: sociales']);
  assert.match(String(pantalla2({ ...v, senales: tres }, AHORA)), /<li class="tb-ojo"><b>2<\/b> <span>medidas vencidas[^]*<li class="tb-ojo"><b>2<\/b> <span>por decidir/);
});

const pronostico = (peligro, codigo, nombre, rango, mas) => ({ peligro, dia: '2027-01-05', clase: 'modelo_oficial', fuente: `senamhi-${peligro}`, ambito: { nivel: 'departamento', codigo, nombre }, nivel: { rango, texto: '', escala: '', original: '' }, probabilidades: [], ...mas });
const conModelos = (pronosticos, corridas = []) => ({ ...DOCS.prospectiva, corridas, expuestos: [], pronosticos });

test('todo peligro con nivel que la tabla de zonas nombra, su renglón de abajo lo nombra con lo peor, venga del modelo que venga', () => {
  const contrato = JSON.parse(readFileSync(new URL('../../../docs/tablero/contrato/prospectiva.schema.json', import.meta.url), 'utf8'));
  const peligros = JSON.stringify(contrato).match(/"peligro":\{"enum":(\[[^\]]+\])/)[1], r = azar(20270104);
  const NIVEL = { amarillo: 1, naranja: 2, rojo: 3 }, DEPTOS = ['02', '06', '08', '13', '20', '24'];
  let vistos = 0;
  for (let k = 0; k < 400; k += 1) {
    const lista = JSON.parse(peligros).flatMap((p) => DEPTOS.filter(() => r(3) === 0).map((c) => pronostico(p, c, `D${c}`, r(4))));
    const docs = { ...DOCS, prospectiva: conModelos(lista) }, plegada = modelos(docs.prospectiva, AHORA).map((m) => `${m.titulo} ${m.texto}`);
    for (const { viene: frase } of zonas(docs, AHORA)) for (const [, que, nivel] of frase.matchAll(/([a-zíé]+) en (rojo|naranja|amarillo)/g)) {
      const linea = plegada.find((x) => x.toLowerCase().startsWith(`${que} `) && / (Rojo|Naranja|Amarillo) /.test(x)); vistos += 1;
      assert.ok(linea && NIVEL[/ (Rojo|Naranja|Amarillo) /.exec(linea)[1].toLowerCase()] >= NIVEL[nivel], `«${frase}» no está en: ${plegada.join(' | ')}`);
    }
  }
  assert.ok(vistos > 1000, `solo ${vistos}`);
});

test('la tabla de zonas dice qué modelo no llegó entero: en la fila de una zona sin nivel se leería como que no hay peligro', () => {
  const pie = (estado, rango, ...mas) => {
    const p = conModelos([pronostico('movimiento_masa', '20', 'Piura', rango), ...mas], [{ fuente: 'senamhi-movimiento_masa', corrida: '2027-01-04T05:00:00Z', estado }]);
    return [...String(tablaZonas([], modelos(p, AHORA))).matchAll(/<div>([^]*?)<\/div>/g)].map(([, x]) => texto(x)).filter((x) => /Ojo|faltan|Sin dato/.test(x));
  };
  const rios = pronostico('inundacion_fluvial', '16', 'Loreto', 0);
  assert.deepEqual(pie('ok', 0, rios), []);
  assert.deepEqual(pie('error', 0, rios), ['Deslizamientos Sin dato: faltan días del modelo']);
  assert.deepEqual(pie('error', 3, rios), ['Deslizamientos Rojo el mar 5 en Piura (modelo; faltan días)'], 'también si otra zona sí tiene nivel');
  assert.match(pie('atrasado', 0, rios)[0], /Ojo: modelo atrasado, del 4 ene$/, 'una corrida de ayer trae un día menos');
  assert.equal(pie('error', 0)[0], 'Ríos Sin dato: no llegó un pronóstico vigente');
  const helada = [pronostico('helada_fuerte', '21', 'Puno', 0), rios], falla = [{ fuente: 'senamhi-helada_fuerte', corrida: '2027-01-04T05:00:00Z', estado: 'error' }];
  const deHelada = (estado) => modelos(conModelos(helada, [{ ...falla[0], estado }]), AHORA).find((m) => m.titulo === 'Helada fuerte')?.falta;
  assert.deepEqual(['error', 'atrasado', 'ok'].map(deHelada), ['faltan días del modelo', 'modelo atrasado, del 4 ene', undefined], 'uno que la página no conoce tampoco calla');
  assert.equal(modelos(conModelos(helada), AHORA).length, 2, 'uno que llegó entero y sin nivel no ocupa renglón');
  const lluvia = pronostico('lluvia', '20', 'Piura', 0, { fuente: 'ecmwf-ens', nivel: null });
  assert.equal(modelos(conModelos([rios, lluvia], [{ fuente: 'ecmwf-ens', corrida: '2027-01-04T05:00:00Z', estado: 'error' }]), AHORA).length, 2, 'la lluvia no trae niveles y tiene su propia capa');
});

test('sin proyección siguen los agravantes, y las líneas de otros equipos no se van con la sección plegada', () => {
  const agravantes = [{ tema: 'agua', titulo: 'Agua', i: { nombre: 'Embalse', valor: null, datosHasta: '2027-01-04T05:00:00Z' } }], avances = [{ titulo: 'Otro equipo', texto: 'su línea', hay: true }];
  const con = (mas) => String(pantalla2(deLoQueViene({ ...DOCS, prospectiva: null }, AHORA, { agravantes, avances, ...mas }), AHORA));
  assert.match(con({}), /Agravantes: ya venían de antes/);
  for (const h of [con({}), con({ disposicion: PLEGADA })]) assert.equal(h.split('su línea').length - 1, 1);
});

test('si el robot se detiene, una corrida que llegó a su hora deja de estarlo aunque el documento diga que sí', () => {
  const corridas = [{ fuente: 'senamhi-movimiento_masa', corrida: '2027-01-02T05:00:00Z', estado: 'ok' }, { fuente: 'senamhi-inundacion_fluvial', corrida: '2027-01-02T05:00:00Z', estado: 'error' }];
  const p = conModelos([pronostico('movimiento_masa', '20', 'Piura', 0), pronostico('inundacion_fluvial', '16', 'Loreto', 0), pronostico('quebrada', '20', 'Piura', 0, { clase: 'aviso_oficial' })], corridas);
  const dicen = (horas) => modelos({ ...p, generadoEn: new Date(AHORA - horas * 3600e3).toISOString() }, AHORA).map((m) => [m.titulo, m.texto, m.falta]);
  const rios = ['Ríos', 'Sin dato: faltan días del modelo', 'faltan días del modelo'];
  const PASADA = 24 + 1 / 3600;
  assert.deepEqual(dicen(24), [rios, ['Deslizamientos', 'Ninguna zona con nivel (modelo)', '']], 'a las 24 horas justas todavía no');
  assert.deepEqual(dicen(PASADA), [rios, ['Deslizamientos', 'Ninguna zona con nivel (modelo atrasado)', 'modelo atrasado, del 2 ene']], 'lo que falta pesa más que el atraso, y un aviso oficial no es un modelo');
  const lluvia = (horas) => corridaDe({ generadoEn: new Date(AHORA - horas * 3600e3).toISOString(), corridas: [{ fuente: 'ecmwf-ens', corrida: new Date(AHORA - 30 * 3600e3).toISOString(), estado: 'ok' }] }, 'ecmwf-ens', AHORA).vieja;
  assert.deepEqual([lluvia(24), lluvia(PASADA)], [false, true], 'la lluvia lo dice a la misma hora que los otros modelos');
  for (const generadoEn of [undefined, null, 'ayer']) assert.equal(modelos({ ...p, generadoEn }, AHORA)[1].falta, 'modelo atrasado, del 2 ene', 'sin una hora que se lea no se da por nuevo');
  const alto = { ...conModelos([pronostico('movimiento_masa', '20', 'Piura', 3), pronostico('quebrada', '24', 'Tumbes', 3, { clase: 'aviso_oficial' })], corridas), generadoEn: new Date(AHORA - 25 * 3600e3).toISOString() };
  assert.equal(modelos(alto, AHORA).find((m) => m.titulo === 'Quebradas').falta, '');
  assert.deepEqual(zonas({ ...DOCS, prospectiva: alto }, AHORA).filter((z) => ['Piura', 'Tumbes'].includes(z.nombre)).map((z) => z.viene).sort(), ['deslizamientos en rojo el mar 5 (modelo atrasado)', 'quebradas en rojo el mar 5']);
});

test('un aviso oficial no reemplaza al modelo que no llegó', () => {
  const dicen = (rango) => modelos(conModelos([pronostico('movimiento_masa', '20', 'Piura', rango, { clase: 'aviso_oficial' })]), AHORA)[1];
  assert.deepEqual([dicen(2), dicen(0)].map((m) => [m.texto, m.falta]), [['Naranja el mar 5 en Piura', 'no llegó un pronóstico vigente'], ['Sin dato: no llegó un pronóstico vigente', 'no llegó un pronóstico vigente']]);
});

test('un peligro que esta página no conoce se nombra y no la deja en blanco', () => {
  const docs = { ...DOCS, prospectiva: conModelos([pronostico('helada_fuerte', '21', 'Puno', 3)]) };
  assert.ok(texto(tablaZonas([], modelos(docs.prospectiva, AHORA))).includes('Helada fuerte Rojo el mar 5 en Puno (modelo)'), 'un televisor queda abierto semanas y el contrato puede crecer');
  assert.equal(zonas(docs, AHORA)[0].viene, 'helada fuerte en rojo el mar 5 (modelo)');
});

test('un aviso oficial no se llama modelo, ni plegada la sección ni abierta', () => {
  const de = (clase, ...mas) => ({ ...DOCS, prospectiva: conModelos([pronostico('quebrada', '20', 'Piura', 3, { clase }), ...mas]) });
  const dicen = (docs) => [modelos(docs.prospectiva, AHORA).at(-1).texto, zonas(docs, AHORA).find((z) => z.nombre === 'Piura').viene];
  assert.deepEqual(dicen(de('aviso_oficial')), ['Rojo el mar 5 en Piura', 'quebradas en rojo el mar 5']);
  assert.deepEqual(dicen(de('modelo_oficial')), ['Rojo el mar 5 en Piura (modelo)', 'quebradas en rojo el mar 5 (modelo)']);
  assert.equal(dicen(de('aviso_oficial', pronostico('quebrada', '24', 'Tumbes', 3)))[0], 'Rojo el mar 5 en Piura y Tumbes (modelo)', 'si uno es de un modelo, el conjunto no es un aviso oficial');
});

test('con días que el modelo no trajo no se dice que no hay nivel, y lo que sí trajo avisa que faltan', () => {
  const con = (estado, rango) => modelos(conModelos([pronostico('inundacion_fluvial', '16', 'Loreto', rango)], [{ fuente: 'senamhi-inundacion_fluvial', corrida: '2027-01-04T05:00:00Z', estado }]), AHORA)[0];
  assert.deepEqual(['ok', 'error', 'atrasado'].flatMap((e) => [0, 3].map((x) => con(e, x))).map(({ texto: t, rango }) => [t, rango]), [
    ['Ninguna zona con nivel (modelo)', 0], ['Rojo el mar 5 en Loreto (modelo)', 3], ['Sin dato: faltan días del modelo', null], ['Rojo el mar 5 en Loreto (modelo; faltan días)', 3],
    ['Ninguna zona con nivel (modelo atrasado)', 0], ['Rojo el mar 5 en Loreto (modelo atrasado)', 3]]);
  const zona = (estado, rango = 0) => zonas({ ...DOCS, prospectiva: conModelos([pronostico('inundacion_fluvial', '16', 'Loreto', rango, { fuente: 'senamhi-sonics' })], [{ fuente: 'senamhi-sonics', corrida: '2027-01-04T05:00:00Z', estado }]) }, AHORA)[0];
  const nada = 'Nada junto a ríos con crecida prevista';
  assert.deepEqual(['ok', 'error', 'atrasado'].map((e) => zona(e).expuesto), [nada, 'Sin dato: faltan días del modelo de ríos', nada], 'una corrida vieja trae todos sus días');
  assert.deepEqual(['ok', 'error', 'atrasado'].map((e) => zona(e, 3).viene), ['', '; faltan días', ' atrasado'].map((x) => `ríos en rojo el mar 5 (modelo${x})`), 'la sección abierta también lo dice');
});

test('las marcas de color: de siempre no, se guardan, se deshacen y vuelven con la vista original', () => {
  const caja = almacen(null), con = P.conMarcas(P.DE_SIEMPRE, true);
  assert.deepEqual([P.DE_SIEMPRE.marcas, P.seVeDeSiempre(con), P.esDeSiempre(con), P.original(con).marcas], [false, false, false, false]);
  P.guarda(caja.f, con);
  assert.equal(P.lee(caja.f).valor.marcas, true);
  for (const raro of ['sí', 1, null, {}]) assert.equal(P.revisa({ ...con, marcas: raro }).marcas, false, `«${raro}» no las prende`);
  assert.equal(D.deshace(con, [[P.DE_SIEMPRE, con]]).marcas, false);
  assert.equal(D.deshace({ ...con, plegadas: ['mapa'] }, [[P.DE_SIEMPRE, con]]).marcas, false, 'aunque otra pestaña haya cambiado algo más');
});

test('el estilo y el modo: de siempre ninguno, se guardan, se deshacen y vuelven con la vista original', () => {
  const caja = almacen(null), con = P.conModo(P.conEstilo(P.DE_SIEMPRE, 'prensa'), 'dark'), de = ({ estilo, modo }) => [estilo, modo], base = ['actual', ''];
  assert.deepEqual([de(P.DE_SIEMPRE), P.seVeDeSiempre(con), P.esDeSiempre(P.conModo(P.DE_SIEMPRE, 'light')), de(P.original(con))], [base, false, false, base]);
  P.guarda(caja.f, con);
  assert.deepEqual(de(P.lee(caja.f).valor), ['prensa', 'dark']);
  for (const raro of ['no-existe', 1, null, {}]) assert.deepEqual(de(P.revisa({ ...con, estilo: raro, modo: raro })), base, `«${raro}» no deja la vista sin aspecto`);
  assert.deepEqual(de(D.deshace({ ...con, plegadas: ['mapa'] }, [[P.DE_SIEMPRE, con]])), base, 'aunque otra pestaña haya cambiado algo más');
});

test('lo que va en la página según el estilo, el modo, el sitio, el equipo y el papel', () => {
  const van = (estilo, modo, mas) => Object.values(E.atributos({ estilo, modo }, mas));
  assert.deepEqual(van('actual', ''), [null, null], 'sin elegir nada, nada');
  assert.deepEqual(van('actual', '', { sitio: 'dark' }), [null, 'dark'], 'vale lo elegido en el sitio');
  assert.deepEqual(van('actual', 'equipo', { sitio: 'dark' }), [null, null], 'hasta que aquí se elija otra cosa');
  assert.deepEqual(van('prensa', '', { noche: true }), ['prensa', 'dark'], 'con un estilo el modo va siempre escrito');
  assert.deepEqual(van('prensa', 'light', { noche: true, sitio: 'dark' }), ['prensa', 'light']);
  assert.deepEqual(van('prensa', 'dark', { papel: true }), [null, 'light']);
  assert.equal(E.modoDe('', 'raro'), 'equipo');
});
