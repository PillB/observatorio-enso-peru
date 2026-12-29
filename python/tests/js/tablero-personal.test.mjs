// La vista de cada persona: qué se guarda, qué se puede quitar y qué no, y qué se agrega con el ancho que sobra.
// Sin navegador: node --test python/tests/js/tablero-personal.test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { setFlagsFromString } from 'node:v8';
import { runInNewContext } from 'node:vm';

const JS = new URL('../../../public/assets/js/tablero/', import.meta.url);
const P = await import(new URL('preferencias.js', JS));
const { aligera, gravedad, personaliza, recuerda } = await import(new URL('disposicion.js', JS));
const { masDatos } = await import(new URL('masdatos.js', JS));
const { adentro, afuera, corta, DIMENSIONES, lugaresDe } = await import(new URL('modelo1.js', JS));
const { contrastar } = await import(new URL('contraste.js', JS));
const { quitado } = await import(new URL('paneles.js', JS));
const { pantalla1 } = await import(new URL('pantalla1.js', JS));
const { pantalla2 } = await import(new URL('pantalla2.js', JS));
const { personal } = await import(new URL('personalizar.js', JS));
const { corridaDe, diasTabla, lluvia, medidas, modelos, senales, zonas } = await import(new URL('modelo2.js', JS));

const ejemplo = (n) => JSON.parse(readFileSync(new URL(`../../../docs/tablero/contrato/ejemplos/${n}.json`, import.meta.url), 'utf8'));
const AHORA = Date.parse('2027-01-04T12:10:00Z'); // lunes 4, 07:10 en Lima
const IDS = DIMENSIONES.map(([id]) => id);
const CLAVE = 'enso-tablero-preferencias-v1';

const DOCS = { externo: ejemplo('externo'), interno: ejemplo('interno'), prospectiva: ejemplo('prospectiva') };
/** La vista completa de la primera pantalla con los ejemplos del contrato. */
const hoy = () => ({ filas: afuera(DOCS, AHORA), contraste: contrastar(DOCS, AHORA, {}), bloques: adentro(DOCS.interno, AHORA, []), demo: {}, proximo: null });
const fila = (id, chip = 'conteo', mas = {}) => ({ id, titulo: id, chip, palabra: chip, texto: '', cifra: '', hora: null, lista: [], dichos: [], ...mas });
const dibujada = (filas, pref, { altos = new Map(), apilada = false, bloques = null } = {}) => personaliza({ filas, bloques }, pref, { altos, ids: filas.map((f) => f.id), apilada });
const ve = (v) => v.filas.map((f) => f.id);
const sin = (...ids) => ids.reduce((p, id) => P.conOculto(p, 'temas', id, 0), P.DE_SIEMPRE);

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

test('la lluvia ocupa todo el ancho: nunca queda entre las otras dos', () => {
  const de = (viene) => P.renglones({ ...P.DE_SIEMPRE, orden: { viene } }, 'viene');
  assert.deepEqual(de(['lluvia', 'medidas', 'zonas']), [['lluvia'], ['medidas', 'zonas']]);
  assert.deepEqual(de(['zonas', 'lluvia', 'medidas']), [['zonas', 'medidas'], ['lluvia']], 'un orden guardado a mano también se acomoda');
  const siempre = de([]);
  assert.deepEqual(P.movidoEnRenglones(siempre, 'lluvia', 1), ['zonas', 'medidas', 'lluvia']);
  assert.deepEqual(P.movidoEnRenglones(siempre, 'medidas', -1), ['lluvia', 'medidas', 'zonas']);
  assert.deepEqual(P.movidoEnRenglones(siempre, 'zonas', -1), ['zonas', 'medidas', 'lluvia'], 'sube el renglón entero');
  assert.deepEqual(P.movidoEnRenglones(siempre, 'medidas', 1), siempre.flat(), 'en el borde no cambia nada');
});

test('en el teléfono, si la persona no eligió otro orden, lo que hay que verificar va primero', () => {
  assert.deepEqual(P.renglones(P.DE_SIEMPRE, 'amanecio', true), [['nocuadra', 'afuera', 'adentro']]);
  const suyo = P.conOrden(P.DE_SIEMPRE, 'amanecio', ['adentro', 'afuera', 'nocuadra']);
  assert.deepEqual(P.renglones(suyo, 'amanecio', true), [['adentro', 'afuera', 'nocuadra']]);
});

test('una sección nueva sale también en el teléfono, y toda sección tiene nombre', () => {
  P.SECCIONES.amanecio.push('turnos');
  try {
    assert.deepEqual(P.renglones(P.DE_SIEMPRE, 'amanecio', true), [['nocuadra', 'afuera', 'adentro', 'turnos']]);
  } finally { P.SECCIONES.amanecio.pop(); }
  for (const id of Object.values(P.SECCIONES).flat()) assert.ok(P.SECCION[id], `«${id}» no tiene nombre`);
});

test('bajar algo y volver a subirlo deja la vista original, sin nada guardado', () => {
  const original = ['lluvia', 'rios', 'agua'], bajo = P.conOrden(P.DE_SIEMPRE, 'temas', P.movido(original, 'rios', 1), original);
  assert.equal(P.esDeSiempre(bajo), false);
  assert.equal(P.esDeSiempre(P.conOrden(bajo, 'temas', P.movido(bajo.orden.temas, 'rios', -1), original)), true);
});

// --- Guardar y leer ------------------------------------------------------------------------------------------------

test('lo guardado vuelve igual, y la vista de siempre no deja nada escrito', () => {
  const a = almacen();
  const pref = P.conPliegue(P.conOrden(P.conOculto(P.DE_SIEMPRE, 'temas', 'salud', 1), 'temas', ['salud', 'agua']), 'adentro', true);
  assert.equal(P.guarda(a.f, pref), '');
  assert.deepEqual(P.lee(a.f), { valor: pref, aviso: '' });
  assert.equal(P.guarda(a.f, P.conPliegue(P.conOrden(P.conTodos(pref, 'temas'), 'temas', []), 'adentro', false)), '');
  assert.equal(a.texto, null, 'deshacer cada cambio a mano también es volver a la vista de siempre');
});

test('«No cuadra» empieza plegada; quien la abre la encuentra abierta al volver, y volver a plegarla no deja nada escrito', () => {
  const a = almacen();
  assert.deepEqual(P.lee(a.f).valor.plegadas, ['nocuadra']);
  P.guarda(a.f, P.conPliegue(P.lee(a.f).valor, 'nocuadra', false));
  assert.deepEqual(P.lee(a.f).valor.plegadas, []);
  P.guarda(a.f, P.conPliegue(P.lee(a.f).valor, 'nocuadra', true));
  assert.equal(a.texto, null);
});

const BUENA = { v: 1, orden: { temas: ['agua'] }, plegadas: ['nocuadra'], ocultos: { temas: { salud: 0 } } };
/** Lo que podría haber en el navegador: de una versión futura, de la del borrador anterior, a medio escribir o tocado a mano. */
const ILEGIBLES = {
  'no es JSON': '{"v":1,', nulo: 'null', 'una lista': '[]', 'otra versión': { ...BUENA, v: 2 }, 'el formato del borrador anterior': { v: 1, plegado: true, ocultos: ['salud'] },
  'orden que no es lista': { ...BUENA, orden: { temas: 'agua' } }, 'orden repetido': { ...BUENA, orden: { temas: ['agua', 'agua'] } }, 'una lista desconocida': { ...BUENA, orden: { otra: [] } },
  'un peso imposible': { ...BUENA, ocultos: { temas: { salud: 9 } } }, 'código en lugar de un tema': { ...BUENA, ocultos: { temas: { '<img src=x>': 0 } } }, 'secciones ocultas': { ...BUENA, ocultos: { amanecio: { afuera: 0 } } },
};
for (const [caso, valor] of Object.entries(ILEGIBLES)) {
  test(`lo guardado no se entiende (${caso}): se ve todo, se dice y no se borra`, () => {
    const texto = typeof valor === 'string' ? valor : JSON.stringify(valor), a = almacen(texto);
    assert.deepEqual(P.lee(a.f), { valor: P.DE_SIEMPRE, aviso: P.NO_SE_LEE });
    assert.equal(a.texto, texto);
  });
}

test('«Afuera» no se pliega aunque lo diga lo guardado, y un tema desconocido no estorba', () => {
  const a = almacen(JSON.stringify({ ...BUENA, plegadas: ['afuera', 'nocuadra', 'lluvia'], ocultos: { temas: { volcanes: 0 } } }));
  const { valor, aviso } = P.lee(a.f);
  assert.deepEqual([valor.plegadas, aviso], [['nocuadra'], '']);
  assert.deepEqual(ve(dibujada([fila('agua'), fila('salud')], valor)), ['agua', 'salud']);
  assert.deepEqual(P.conPliegue(P.DE_SIEMPRE, 'afuera', true).plegadas, ['nocuadra']);
});

test('un navegador que no deja guardar lo dice, al leer y al escribir', () => {
  const a = almacen(null, true);
  assert.deepEqual(P.lee(a.f), { valor: P.DE_SIEMPRE, aviso: P.NO_SE_LEE });
  assert.equal(P.guarda(a.f, BUENA), P.NO_GUARDA);
});

// --- Lo que no se puede quitar --------------------------------------------------------------------------------------

const alto = { rango: 2, estado: 'atrasado', clase: 'aviso', ambito: { nivel: 'departamento', codigo: '20' } };
const CASOS = [
  ['en rojo', fila('salud', 'r3'), 'en alerta'], ['en naranja', fila('salud', 'r2'), 'en alerta'],
  ['atrasado, y lo último era naranja', fila('salud', 'atrasado', { lista: [alto] }), 'lo último que se supo era una alerta'],
  ['atrasado, y un reporte lo tenía en rojo', fila('salud', 'atrasado', { lista: [{ ...alto, rango: 3, clase: 'reporte' }] }), 'lo último que se supo era una alerta'],
  ['los muertos y desaparecidos, sin nivel oficial', fila('impacto', 'conteo'), 'se ve siempre'], ['el estado de El Niño, sin color oficial', fila('enfen', 'conteo'), 'se ve siempre'],
  ['una crisis en curso, en la versión por grupos', fila('salud', 'conteo', { grupo: 'crisis' }), 'en alerta'],
  ['un grupo que este código no conoce', fila('salud', 'conteo', { grupo: 'emergencia' }), 'en alerta'],
  ['un peligro sin dato', fila('rios', 'sin_dato'), 'falta su dato'], ['un peligro al que le falta un lugar', fila('rios', 'r0', { falta: 'Tumbes' }), 'falta su dato'],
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
  assert.deepEqual(ve(dibujada(filas, P.conOrden(P.DE_SIEMPRE, 'temas', ['social', 'lluvia']))), ['lluvia', 'social'], 'ni pasa por encima de un naranja vigente');
  assert.deepEqual(ve(dibujada([fila('salud', 'conteo', { lista: [vencido] })], sin('salud'))), []);
  assert.deepEqual(ve(dibujada([fila('salud', 'conteo', { lista: [{ ...vencido, motivo: 'No respondió' }] })], sin('salud'))), ['salud']);
});

test('lo quitado cuando ya estaba en amarillo no vuelve por seguir igual, y sí si sube', () => {
  const pref = P.conOculto(P.DE_SIEMPRE, 'temas', 'salud', 2);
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
  const v = dibujada(calla, P.conOrden(P.DE_SIEMPRE, 'temas', ['agua', 'rios', 'lluvia']), { altos: recuerda(calla, antes) });
  assert.deepEqual(ve(v), ['lluvia', 'rios', 'agua']);
});

test('lo quitado en amarillo que baja a verde y vuelve a amarillo es un aviso nuevo: se ve', () => {
  const quitado = P.conOculto(P.DE_SIEMPRE, 'temas', 'salud', 2), dia = (chip) => ({ filas: [fila('salud', chip)], bloques: null });
  const trasVerde = aligera(quitado, dia('r0'), new Map());
  assert.deepEqual(trasVerde.ocultos.temas, { salud: 0 });
  assert.deepEqual(ve(dibujada(dia('r1').filas, trasVerde)), ['salud']);
  assert.equal(aligera(quitado, dia('r1'), new Map()), quitado, 'si sigue igual no se escribe nada');
  assert.equal(aligera(quitado, dia('sin_dato'), new Map()), quitado, 'que la fuente calle no es que haya bajado');
  assert.equal(aligera(quitado, dia('conteo'), new Map([['salud', 3]])), quitado, 'ni un conteo de otra fuente, si lo último fue un rojo');
  const vencido = P.conOculto(P.DE_SIEMPRE, 'bloques', 'equipo', 1), con = (vencidos) => ({ filas: [], bloques: [{ id: 'equipo', titulo: 'Equipo', vencidos }] });
  assert.deepEqual(dibujada([], aligera(vencido, con(0), new Map()), { bloques: con(3).bloques }).bloques.length, 1, 'un bloque que se puso al día y vuelve a vencer');
});

// --- La vista durante la visita, sin navegador -------------------------------------------------------------------------

globalThis.document ??= {}; // lo nombra el pintor, que aquí no pinta nada
const pieza = () => ({ textContent: '', replaceChildren() {}, focus() {} });
/** Un navegador de mentira: sus pestañas comparten lo guardado, y lo que una escribe les llega a las demás como aviso. */
function navegador(guardado) {
  const n = { texto: JSON.stringify(guardado), callado: false, oyen: new Map(), salud: () => JSON.parse(n.texto).ocultos.temas?.salud, pestana: () => pestana(n) };
  return n;
}
function pestana(n) {
  const mia = {}, oye = {}, escribe = (x) => { if (x === n.texto) return; n.texto = x; for (const [otra, f] of n.oyen) if (otra !== mia && !n.callado) f({ key: CLAVE }); };
  const deposito = { getItem: () => n.texto, setItem: (_, x) => escribe(x), removeItem: () => escribe(null) };
  const dialogo = { open: false, querySelector: pieza, querySelectorAll: () => [], addEventListener: (que, f) => { oye[que] = f; }, close() {} };
  let v = null, hora = 0;
  const dibuja = () => { p.sigue(v, hora); return ve(p.vista(v)); };
  const p = personal({ dialogo, redibuja: () => dibuja(), pantalla: () => 1, apilada: () => false, ids: ['lluvia', 'salud'], almacen: () => deposito, reloj: { setTimeout() {}, clearTimeout() {} }, ventanaDe: { addEventListener: (_, f) => n.oyen.set(mia, f) } });
  return Object.assign(mia, {
    p, dibuja, suelta: () => { v = null; }, quita: (id) => oye.change({ target: { dataset: { casilla: `temas:${id}` }, checked: false } }),
    /** Llega un dato con Salud así. Devuelve qué temas se ven. */
    llega(chip, bloques = null) { v = { filas: [fila('lluvia', 'r3'), fila('salud', chip)], bloques }; hora += 1; return dibuja(); },
  });
}
const QUITADA = P.conOculto(P.DE_SIEMPRE, 'temas', 'salud', 2);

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
  assert.deepEqual([n.salud(), JSON.parse(n.texto).plegadas], [2, ['nocuadra', 'adentro']], 'ese verde pudo llegar antes de que la otra lo quitara');
  una.dibuja();
  assert.equal(n.salud(), 2, 'volver a dibujar ese mismo verde no lo hace nuevo');
  una.llega('r0');
  assert.deepEqual([n.salud(), JSON.parse(n.texto).plegadas], [0, ['nocuadra', 'adentro']]);
});

test('si se cambia algo en la pestaña atrasada antes de que le llegue el aviso, tampoco se deshace lo de la otra', () => {
  const n = navegador(P.DE_SIEMPRE), una = n.pestana();
  una.llega('r0');
  n.texto = JSON.stringify(QUITADA); // la otra la quitó en amarillo y el aviso no llegó
  una.quita('lluvia');
  una.dibuja();
  assert.deepEqual([n.salud(), JSON.parse(n.texto).ocultos.temas.lluvia !== undefined], [2, true], 'los dos cambios quedan, y el verde viejo no cuenta');
});

test('al salir no queda en la memoria de la página ningún dato de adentro', async () => {
  setFlagsFromString('--expose-gc');
  const barre = runInNewContext('gc'), pasa = () => new Promise((listo) => { setTimeout(listo); });
  for (const [como, sale] of [['salir', (una) => una.p.cierra()], ['vence en la sala, que no dibuja la vista de nadie', (una) => una.p.sigue({ filas: [], bloques: null }, 9)]]) {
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

test('un bloque de «Adentro» quitado vuelve cuando sus datos vencen', () => {
  const bloque = (vencidos) => ({ id: 'equipo', titulo: 'Equipo', vencidos });
  const pref = P.conOculto(P.DE_SIEMPRE, 'bloques', 'equipo', 0);
  const ids = (vencidos) => dibujada([], pref, { bloques: [bloque(vencidos)] }).bloques.length;
  assert.deepEqual([ids(0), ids(2)], [0, 1]);
});

test('plegada, «Adentro» dice cómo están todos sus bloques, también los quitados; y cuántas agencias atienden no se puede quitar', () => {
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
  const pref = P.conOrden(P.DE_SIEMPRE, 'temas', ['agua', 'rios', 'salud', 'social', 'lluvia']);
  assert.deepEqual(ve(dibujada(filas, pref)), ['salud', 'social', 'lluvia', 'agua', 'rios'], 'también lo que era rojo cuando su fuente calló');
  assert.deepEqual(ve(dibujada(filas, P.DE_SIEMPRE)), ['lluvia', 'rios', 'agua', 'salud', 'social'], 'sin orden propio, el de siempre no cambia');
});

test('una crisis en curso que no lleva nivel cuenta como naranja mientras no se sepa que terminó', () => {
  const visto = recuerda([fila('social', 'conteo', { grupo: 'crisis' })], new Map());
  assert.deepEqual([...visto], [['social', 2]]);
});

test('si «Afuera» viene por grupos, el orden propio no pasa un conteo por encima de un rojo', () => {
  const g = (id, chip, grupo) => fila(id, chip, { grupo });
  const filas = [g('a', 'r3', 'crisis'), g('b', 'r3', 'crisis'), g('c', 'conteo', 'crisis'), g('d', 'r1', 'riesgo'), g('e', 'r1', 'riesgo')];
  const v = dibujada(filas, P.conOrden(P.DE_SIEMPRE, 'temas', ['e', 'd', 'c', 'b', 'a']));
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
    let pref = P.conOrden(P.DE_SIEMPRE, 'temas', mezcla(r, IDS).slice(r(IDS.length + 1)));
    for (const id of mezcla(r, IDS).slice(r(IDS.length))) pref = P.conOculto(pref, 'temas', id, r(3));
    const original = structuredClone(filas), v = dibujada(filas, pref), vistos = ve(v), fuera = v.quitado.temas.fuera.map((f) => f.id);
    const dice = `semilla ${semilla}`;
    assert.deepEqual(filas, original, `${dice}: la vista completa no se toca`);
    assert.deepEqual([...vistos, ...fuera].sort(), [...IDS].sort(), `${dice}: cada tema está a la vista o dicho como quitado, una sola vez`);
    for (const f of filas.filter((x) => ['r2', 'r3'].includes(x.chip) || x.grupo === 'crisis' || ['impacto', 'enfen'].includes(x.id))) assert.ok(vistos.includes(f.id), `${dice}: falta ${f.id}, ${f.chip}`);
    for (const f of v.filas) assert.deepEqual(f, original.find((x) => x.id === f.id), `${dice}: ${f.id} cambió`);
    assert.ok(fuera.every((id) => id in pref.ocultos.temas), `${dice}: salió uno que nadie quitó`);
    conAlgoFuera += fuera.length > 0;
  }
  assert.ok(conAlgoFuera > 1000, `solo ${conAlgoFuera} casos quitaron algo: la prueba no estaría probando nada`);
});

// --- Con los datos del contrato -------------------------------------------------------------------------------------

const filasDe = (texto) => new Map([...String(texto).matchAll(/<li><button type="button" class="tb-(?:fila|corta)" data-dimension="(\w+)"[^]*?<\/li>/g)].map(([todo, id]) => [id, todo]));

test('quien quita todo lo que se puede sigue viendo los peligros, con las mismas palabras, y lee qué quitó', () => {
  const v = hoy(), pref = v.filas.reduce((p, f) => P.conOculto(p, 'temas', f.id, gravedad(f)), P.DE_SIEMPRE);
  const dibuja = (suya) => String(pantalla1(personaliza(v, suya, { altos: new Map(), ids: IDS }), AHORA));
  const antes = filasDe(dibuja(P.DE_SIEMPRE)), texto = dibuja(pref), quedan = filasDe(texto);
  assert.equal(antes.size, IDS.length);
  assert.deepEqual(IDS.filter((id) => quedan.has(id)), ['lluvia', 'rios', 'quebradas', 'agua', 'transporte', 'impacto', 'enfen'], 'en el ejemplo, los cinco peligros están en alerta o sin dato');
  for (const [id, fila1] of quedan) assert.equal(fila1, antes.get(id));
  const pie = /Fuera de su vista: [^<]*/.exec(texto)[0];
  for (const f of v.filas.filter((x) => ['combustible', 'salud', 'medicinas', 'social', 'alimentos'].includes(x.id))) {
    assert.ok(pie.includes(f.titulo) && pie.includes(f.cifra || (f.chip === 'sin_dato' ? 'sin dato' : f.texto)), `de «${f.titulo}» falta cómo está hoy: ${pie}`);
  }
});

test('el pie dice de cada tema quitado su nivel o su falta, su cifra con lo que cambió, y si lo dice un modelo', () => {
  const pie = (f) => texto(quitado({ fuera: [{ titulo: 'Tema', ...f }], siguen: [] }, 'temas'));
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

// --- Lo que se agrega con ancho de sobra -----------------------------------------------------------------------------

const HORA = '2027-01-04T12:00:00Z';
const ind = (familia, codigo, nombre, mas) => ({ id: `${familia}:${codigo}`, familia, dimension: 'lluvia', nombre: familia, ambito: { nivel: codigo === 'PE' ? 'nacional' : codigo.length > 2 ? 'provincia' : 'departamento', codigo, nombre }, valor: null, denominador: null, anterior: null, unidad: '', rango: null, estado: 'vigente', clase: 'reporte', institucion: 'SENAMHI', fuente: 'x', datosHasta: HORA, ...mas });
const aviso = (codigo, nombre, rango, mas) => ind('aviso', codigo, nombre, { rango, clase: 'aviso', ...mas });
const conFila = (id, chip, lista, mas = {}) => { const r = Number(chip[1]); return fila(id, chip, { lista, hora: HORA, ...(r && { peores: lista.filter((i) => i.rango === r && i.estado === 'vigente') }), ...mas }); };
const solo = (l) => l.map(({ rango, donde }) => ({ rango, donde }));

test('dice los otros niveles y sus lugares, cada departamento una vez y en el más alto de los suyos', () => {
  const lista = [aviso('20', 'Piura', 3), aviso('14', 'Lambayeque', 2), aviso('2001', 'Piura', 2), aviso('1401', 'Chiclayo', 1), aviso('24', 'Tumbes', 1),
    aviso('13', 'La Libertad', 2, { clase: 'modelo' }), aviso('06', 'Cajamarca', 3, { estado: 'atrasado' }), aviso('PE', 'Perú', 2)];
  assert.deepEqual(solo(masDatos(conFila('lluvia', 'r3', lista), AHORA).niveles), [{ rango: 2, donde: 'Lambayeque' }, { rango: 1, donde: 'Tumbes' }],
    'ni un modelo, ni lo atrasado, ni el total del país son un lugar con aviso');
  const rojoDeModelo = [aviso('20', 'Piura', 3), aviso('13', 'La Libertad', 3, { clase: 'modelo' }), aviso('13', 'La Libertad', 2)];
  assert.deepEqual(solo(masDatos({ ...conFila('lluvia', 'r3', rojoDeModelo), peores: rojoDeModelo.slice(0, 1) }, AHORA).niveles), [{ rango: 2, donde: 'La Libertad' }], 'el rojo de un modelo no tapa el aviso naranja del mismo lugar');
  const deOtroNivel = [aviso('20', 'Piura', 3), aviso('13', 'La Libertad', 2, { clase: 'modelo' }), aviso('13', 'La Libertad', 1)];
  assert.deepEqual(solo(masDatos(conFila('lluvia', 'r3', deOtroNivel), AHORA).niveles), [{ rango: 1, donde: 'La Libertad' }], 'ni el naranja, el aviso amarillo');
});

test('si hay más lugares de los que la fila nombra, dice los que faltan, y «partes de» cuando no es todo el departamento', () => {
  const enteros = ['20', '14', '24', '13'].map((c) => aviso(c, `D${c}`, 3));
  assert.deepEqual(solo(masDatos(conFila('lluvia', 'r3', enteros), AHORA).niveles), [{ rango: 3, donde: 'además, D24 y D13' }]);
  const enParte = [...enteros, aviso('2401', 'Uno', 3), aviso('2402', 'Dos', 3), aviso('2403', 'Tres', 1)];
  assert.deepEqual(solo(masDatos(conFila('lluvia', 'r3', enParte), AHORA).niveles), [{ rango: 3, donde: 'además, D13 y partes de D24' }], 'D13 está entero en ese nivel: detrás de «partes de» se leería que no');
  const homonima = [aviso('20', 'Piura', 3), aviso('24', 'Tumbes', 2), aviso('2401', 'Tumbes', 2), aviso('14', 'Lambayeque', 2), aviso('1401', 'Chiclayo', 2)];
  assert.deepEqual(solo(masDatos(conFila('lluvia', 'r3', homonima), AHORA).niveles), [{ rango: 2, donde: 'la provincia de Tumbes y Chiclayo (Lambayeque)' }]);
});

test('un río se cuenta por su estación y no otra vez por su departamento', () => {
  const rio = (codigo, nombre, mas) => ind('rio-estacion', codigo, nombre, { dimension: 'rios', rango: 2, ambito: { nivel: 'estacion', codigo, nombre }, ...mas });
  const lista = [ind('rio-umbral', '16', 'Loreto', { dimension: 'rios', rango: 2 }), rio('A1', 'Nanay (Loreto)'), rio('A2', 'Requena (Loreto)'), rio('A3', 'Borja (Loreto)')];
  assert.deepEqual(solo(masDatos(conFila('rios', 'r2', lista), AHORA).niveles), [{ rango: 2, donde: 'además, Borja (Loreto)' }]);
});

test('un desborde escrito a mano no desaparece porque una estación tenga el mismo nivel; el resumen de las estaciones, sí', () => {
  const estacion = ind('rio-estacion', 'A1', 'Nanay (Loreto)', { dimension: 'rios', rango: 3, ambito: { nivel: 'estacion', codigo: 'A1', nombre: 'Nanay (Loreto)' } });
  const resumen = ind('rio-umbral', '16', 'Loreto', { dimension: 'rios', rango: 3 }), mano = ind('hecho', '200104', 'Castilla', { dimension: 'rios', rango: 3, clase: 'manual', ambito: { nivel: 'distrito', codigo: '200104', nombre: 'Castilla' } });
  assert.deepEqual([...lugaresDe([estacion, resumen, mano], [estacion, resumen, mano]).keys()], ['Nanay (Loreto)', 'Castilla (Piura)']);
  const pais = { ...mano, ambito: { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' } };
  assert.deepEqual([...lugaresDe([estacion, pais], [estacion, pais]).keys()], ['Nanay (Loreto)'], '«Nanay y Perú» no son dos lugares');
  const provincia = aviso('2001', 'Piura', 3), dentro = aviso('200104', 'Castilla', 3, { ambito: { nivel: 'distrito', codigo: '200104', nombre: 'Castilla' } });
  assert.deepEqual([...lugaresDe([provincia, dentro], [provincia, dentro, aviso('2006', 'Talara', 0)]).keys()], ['la provincia de Piura'], 'un distrito dentro de una provincia en el mismo nivel no es otro lugar');
});

test('de varias estaciones en el mismo nivel, la fila da la hora de la que se leyó antes', () => {
  const [plantilla] = DOCS.externo.indicadores, rio = (nombre, datosHasta) => ({ ...plantilla, id: `rio-estacion:${nombre}`, dimension: 'rios', nombre: 'Río sobre su umbral', valor: null, estado: 'vigente', nivel: { ...plantilla.nivel, rango: 3 }, datosHasta, ambito: { nivel: 'estacion', codigo: nombre, nombre } });
  const externo = { ...DOCS.externo, indicadores: [rio('Nanay', '2027-01-04T12:10:00Z'), rio('Pte. Simón Rodríguez', '2027-01-04T11:10:00Z')] };
  assert.equal(afuera({ ...DOCS, externo, interno: null }, AHORA).find((f) => f.id === 'rios').hora, '2027-01-04T11:10:00Z', 'con la más nueva, la otra pasaría por recién leída');
});

test('el titular y la columna nombran primero los departamentos enteros, que detrás de «partes de» no se leerían así', () => {
  for (const [dado, dice] of [
    ['Piura (3 de 8 provincias)', 'partes de Piura'], ['Piura (3 de 8 provincias) y Tumbes', 'Tumbes y partes de Piura'],
    ['Cajamarca (4 de 13 provincias), Áncash (2 de 20 provincias), Tumbes y 5 más', 'Tumbes, partes de Cajamarca y Áncash, y 5 más'], ['Piura (3 de 8 provincias), Ica y 5 departamentos más', 'Ica, partes de Piura, y 5 más'], ['Piura (3 de 8 provincias) y 3 más', 'partes de Piura, y 3 más'],
    ['Piura (3 de 8 provincias) y Áncash (13 de 20 provincias)', 'partes de Piura y Áncash'], ['Talara (Piura) y Lima (2 de 10 provincias)', 'Talara (Piura) y partes de Lima'], ['Tumbes y Piura', 'Tumbes y Piura'], ['Cajamarca (4 de 13 provincias), Áncash (2 de 20 provincias) y 12 más', 'partes de Cajamarca y Áncash, y 12 más'], ['Tumbes, Piura y 12 más', 'Tumbes, Piura y 12 más'],
  ]) assert.equal(corta(dado), dice);
});

test('de varios avisos del mismo nivel va la hora del más viejo, y si uno es de otra institución se nombran todas', () => {
  const lista = [aviso('20', 'Piura', 3), aviso('14', 'Lambayeque', 2), aviso('24', 'Tumbes', 2, { datosHasta: '2027-01-02T12:00:00Z', institucion: 'COEN' })];
  const [n] = masDatos(conFila('lluvia', 'r3', lista), AHORA).niveles;
  assert.deepEqual([n.hora, n.quien], ['2027-01-02T12:00:00Z', 'SENAMHI y COEN'], 'solo «COEN» le daría a COEN el aviso de Lambayeque');
  const [pais, ...regiones] = [['PE', 'Perú', 9], ['15', 'Lima', 6], ['20', 'Piura', 3, '2027-01-02T12:00:00Z']].map(([codigo, nombre, valor, datosHasta = HORA]) => ind('cortes', codigo, nombre, { valor, unidad: 'cortes', datosHasta }));
  const [mas] = masDatos(conFila('agua', 'conteo', [pais, ...regiones], { dichos: [pais] }), AHORA).hechos;
  assert.deepEqual([mas.dice, mas.hora], ['Lima 6 y Piura 3', '2027-01-02T12:00:00Z']);
});

test('sin quién cuente los cortes, «Agua» da el embalse más vacío y no el más lleno', () => {
  const embalse = (nombre, valor) => ({ ...DOCS.externo.indicadores[0], id: `embalse:${nombre}`, dimension: 'agua', nombre: 'Llenado del embalse', unidad: '%', valor, nivel: null, estado: 'vigente', datosHasta: HORA, ambito: { nivel: 'punto', codigo: nombre, nombre } });
  const externo = { ...DOCS.externo, indicadores: [embalse('Aricota (Tacna)', 72.5), embalse('Chalhuanca (Arequipa)', 0.4)] };
  const agua = afuera({ ...DOCS, externo, interno: null }, AHORA).find((f) => f.id === 'agua');
  assert.match(`${agua.texto} ${agua.cifra}`, /Chalhuanca \(Arequipa\).*0,4 %/);
  const docs = { ...DOCS, externo, interno: null };
  assert.match(senales(docs, AHORA).find((x) => x.titulo === 'Ambientales').texto, /Chalhuanca \(Arequipa\): lleno al 0,4 %/);
  assert.match(texto(pantalla2({ ...viene(docs), disposicion: undefined }, AHORA)), /lleno al 0,4 % \(SENAMHI, 07:00 \)/, 'una cifra dice quién la da y de cuándo es');
});

test('qué da «Agua» no depende del orden en que llegan los datos', () => {
  const uno = (id, valor, mas) => ({ ...DOCS.externo.indicadores[0], id: `${id}:${valor}`, dimension: 'agua', nombre: id === 'embalse' ? 'Llenado del embalse' : 'Cortes de agua', unidad: id === 'embalse' ? '%' : 'cortes', valor, nivel: null, estado: 'vigente', datosHasta: HORA, ambito: { nivel: 'punto', codigo: String(valor), nombre: `L${valor}` }, ...mas });
  const [a, b, x] = [uno('embalse', 72.5), uno('embalse', 0.4), uno('cortes', 6)];
  const dice = [[a, b, x], [a, x, b], [b, a, x], [b, x, a], [x, a, b], [x, b, a]].map((indicadores) => afuera({ ...DOCS, externo: { ...DOCS.externo, indicadores }, interno: null }, AHORA).find((f) => f.id === 'agua').cifra);
  assert.deepEqual(dice, Array(6).fill('6 cortes'), 'lo que se cuenta va antes que un embalse');
  const mudo = uno('embalse', null), dicho = (...indicadores) => { const d = { ...DOCS, externo: { ...DOCS.externo, indicadores }, interno: null }; return [afuera(d, AHORA).find((f) => f.id === 'agua').texto, senales(d, AHORA)[1].texto]; };
  assert.deepEqual([dicho(mudo, b, a), dicho(a, b, mudo), dicho(b, mudo, a)], Array(3).fill(dicho(b)), 'un embalse sin cifra no es el más vacío');
});

test('un huaico escrito a mano en un distrito se dice de su distrito, no de todo el departamento', () => {
  const [ejemploAMano] = DOCS.interno.registros.filter((r) => r.tipo === 'registro_externo'), ocros = { nivel: 'distrito', codigo: '050108', nombre: 'Ocros' };
  const mano = { ...ejemploAMano, id: 'registro_externo:x', dimension: 'quebradas', rango: 3, ambito: ocros, corte: HORA, vigenteHasta: '2027-01-05T12:00:00Z' };
  const f = afuera({ ...DOCS, interno: { ...DOCS.interno, registros: [...DOCS.interno.registros, mano] } }, AHORA).find((x) => x.id === 'quebradas');
  assert.equal(f.texto, 'Ocros (Ayacucho)');
});

const dengue = (familia, codigo, nombre, valor, mas) => ({ id: `${familia}:${codigo}`, fuente: 'cdc', dimension: 'salud', nombre: familia, ambito: { nivel: codigo === 'PE' ? 'nacional' : 'departamento', codigo, nombre }, valor, denominador: null, anterior: null, unidad: 'personas', nivel: null, estado: 'vigente', motivo: null, enlace: null, datosHasta: HORA, ...mas });
/** Dengue como lo publica el robot: las muertes antes que los casos de la semana, y un total de muertes que también está escrito en la frase. */
function conDengue(muertes) {
  const externo = structuredClone(DOCS.externo);
  externo.fuentes = [...externo.fuentes, { ...externo.fuentes[0], id: 'cdc', institucion: 'MINSA', clase: 'reporte', maxAtrasoHoras: 400 }];
  externo.indicadores = [...externo.indicadores.filter((i) => i.dimension !== 'salud'),
    dengue('dengue-muertes', 'PE', 'Perú', muertes), dengue('dengue-muertes', '20', 'Piura', 7), dengue('dengue-muertes', '25', 'Ucayali', 5),
    dengue('dengue-se', 'PE', 'Perú', 1234, { nombre: 'Casos de dengue de la SE 52, del 12/12 al 27/12' }), dengue('dengue-se', '14', 'Lambayeque', 700), dengue('dengue-se', '20', 'Piura', 400), dengue('dengue-se', '24', 'Tumbes', 0),
    dengue('dengue-cambio', 'PE', 'Perú', 12, { unidad: '%', nombre: 'Dengue: SE 52 frente a la SE 51' }), dengue('iras-casos', 'PE', 'Perú', 1674222, { unidad: 'episodios' })];
  return afuera({ ...DOCS, externo }, AHORA).find((f) => f.id === 'salud');
}
test('«Donde más» es de la misma cifra que da la fila, aunque otro total esté escrito en la frase', () => {
  for (const muertes of [12, 27, 34, 123, 5]) {
    const f = conDengue(muertes), { hechos } = masDatos(f, AHORA);
    assert.match(f.texto, /1234 casos del 12 al 27 dic, 12 % más/);
    assert.deepEqual(hechos.map((h) => [h.que, h.dice]), [['Dengue, donde más', 'Lambayeque 700 y Piura 400'], ['dengue-muertes', `${muertes} personas`], ['iras-casos', '1.674.222 episodios']], 'y las muertes van antes que un millón de episodios');
  }
});

test('las muertes van antes que lo demás, aunque sean pocas y lleguen después', () => {
  const de = ind('conteo', 'PE', 'Perú', { valor: 7, unidad: 'personas' });
  const otras = [ind('iras-casos', 'PE', 'Perú', { valor: 1674222, unidad: 'episodios' }), ind('neumonia-muertes', 'PE', 'Perú', { valor: 358, unidad: 'personas' })];
  assert.deepEqual(masDatos(conFila('salud', 'conteo', [de, ...otras], { dichos: [de] }), AHORA).hechos.map((h) => h.dice), ['358 personas', '1.674.222 episodios']);
});

test('cada cifra agregada dice quién y cuándo si no es lo de la fila', () => {
  const de = ind('vias', 'PE', 'Perú', { valor: 7, denominador: 126, unidad: 'tramos', institucion: 'MTC' });
  const notas = ind('notas', 'PE', 'Perú', { valor: 13, unidad: 'notas', institucion: 'Prensa peruana', fuente: 'titulares' }), km = ind('km', 'PE', 'Perú', { valor: 634, unidad: 'km', clase: 'modelo', nombre: 'Vías con crecida posible' });
  const ayer = ind('cierres', 'PE', 'Perú', { valor: 2, unidad: 'cierres', institucion: 'MTC', datosHasta: '2027-01-02T12:00:00Z' });
  const f = conFila('transporte', 'conteo', [km, notas, de, ayer], { cifra: '7 de 126 tramos', dichos: [de] });
  assert.deepEqual(masDatos(f, AHORA), { niveles: [], fuente: 'MTC', hechos: [
    { que: 'cierres', dice: '2 cierres', quien: '', hora: '2027-01-02T12:00:00Z', boletin: false },
    { que: 'notas', dice: '13 notas', quien: 'Prensa peruana', hora: null, boletin: false },
    { que: 'Vías con crecida posible (modelo)', dice: '634 km', quien: 'SENAMHI', hora: null, boletin: false }] }, 'lo que ya pasó, después la prensa y al final el modelo, que lo dice');
  const dibujo = String(pantalla1({ ...hoy(), filas: [f], disposicion: { amanecio: [['afuera']], viene: [], plegadas: [], holgada: true, pliega: true } }, AHORA));
  assert.match(dibujo, /2 cierres <span class="tb-fuente">\(<time class="tb-hora" datetime="2027-01-02T12:00:00Z">2 ene<\/time>\)/);
  assert.match(dibujo, /13 notas <span class="tb-fuente">\(Prensa peruana\)/);
});

test('de los embalses se dice el más vacío y entre cuántos', () => {
  const embalse = (nombre, valor) => ind('embalse', nombre, nombre, { valor, unidad: '%', nombre: 'Llenado del embalse', ambito: { nivel: 'punto', codigo: nombre, nombre } });
  const cortes = ind('cortes', 'PE', 'Perú', { valor: 18, unidad: 'cortes', institucion: 'SUNASS' });
  const { hechos } = masDatos(conFila('agua', 'conteo', [cortes, embalse('Aricota (Tacna)', 72.5), embalse('Chalhuanca (Arequipa)', 0.4), embalse('Poechos (Piura)', 12.2)], { dichos: [cortes] }), AHORA);
  assert.deepEqual(hechos.map((h) => [h.que, h.dice, h.quien]), [['El más vacío de 3 embalses con dato', 'Chalhuanca (Arequipa), 0,4 %', 'SENAMHI']]);
  const peor = [['20', 'Piura', 4], ['24', 'Tumbes', 9]].map(([codigo, nombre, valor]) => ind('camas', codigo, nombre, { valor, unidad: 'camas' }));
  assert.deepEqual(masDatos(conFila('agua', 'conteo', [cortes, ...peor], { dichos: [cortes] }), AHORA).hechos.map((h) => [h.que, h.dice]), [['camas, Tumbes', '9 camas, el valor más alto de 2']], 'sin «de 2», Tumbes parecería el único');
});

test('las muertes que ya dice la fila de Salud no se repiten al lado, y la fuente nombra a las dos instituciones', () => {
  const uno = (id, valor, mas) => ({ ...DOCS.externo.indicadores[0], id: `${id}:PE`, dimension: 'salud', nombre: id, valor, nivel: null, unidad: 'casos', estado: 'vigente', datosHasta: HORA, ambito: { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' }, ...mas });
  const [base] = DOCS.externo.fuentes, fuentes = [...DOCS.externo.fuentes, { ...base, id: 'minsa', institucion: 'MINSA', clase: 'reporte', maxAtrasoHoras: 72 }];
  const f = (...indicadores) => afuera({ ...DOCS, externo: { ...DOCS.externo, fuentes, indicadores }, interno: null }, AHORA).find((x) => x.id === 'salud');
  const muertes = uno('defunciones-cambio', 20, { fuente: 'minsa', unidad: '%', nombre: 'Muertes por toda causa en noviembre frente a noviembre de 2025' });
  const una = f(uno('dengue-se', 20849), uno('dengue-cambio', 6), muertes, uno('iras-casos', 3, { nombre: 'Infecciones respiratorias' }));
  assert.match(una.texto, /muertes por toda causa/);
  const { hechos, fuente } = masDatos(una, AHORA);
  assert.deepEqual([hechos.map((h) => h.que), fuente.split(' y ').length], [['Infecciones respiratorias'], 2], fuente);
  assert.deepEqual(f(muertes).dichos.map((i) => i.familia), ['defunciones-cambio'], 'sin dengue, la fila sigue diciendo de dónde sale lo que dice');
  const en = (familia, codigo, valor, mas) => uno(familia, valor, { id: `${familia}:${codigo}`, ambito: { nivel: 'departamento', codigo, nombre: `D${codigo}` }, ...mas });
  const que = (...l) => masDatos(f(...l), AHORA).hechos.map((h) => `${h.que}: ${h.dice}`);
  assert.deepEqual(que(uno('dengue-se', 9), muertes, en('dengue-se', '15', 5836), en('dengue-se', '13', 3469)), ['Dengue, donde más: D15 5836 y D13 3469'], 'junto a las muertes, «Donde más» se leería como muertes en Lima');
  const cambio = { fuente: 'minsa', unidad: '%' };
  assert.deepEqual(que(muertes, en('defunciones-cambio', '14', 72, cambio), en('defunciones-cambio', '13', 46, cambio)), [], '72 % más se leería como 72 muertes, y donde mueren pocos el doble es casi nada');
  assert.deepEqual(f(uno('dengue-casos', 9, { nombre: 'Casos de dengue de 2026, hasta la SE 50' })).dichos.map((i) => i.familia), ['dengue-casos']);
});

test('lo del mismo asunto que la fila va antes que lo de otro', () => {
  const de = ind('dengue-se', 'PE', 'Perú', { valor: 7, unidad: 'casos' }), lista = [ind('iras-casos', 'PE', 'Perú', { valor: 3, unidad: 'episodios' }), ind('dengue-camas', 'PE', 'Perú', { valor: 5, unidad: 'camas' })];
  assert.deepEqual(masDatos(conFila('salud', 'conteo', [de, ...lista], { dichos: [de] }), AHORA).hechos.map((h) => h.dice), ['5 camas', '3 episodios']);
});

test('si de la fila hablan tres instituciones y solo se nombran dos, lo de la tercera dice de quién es', () => {
  const de = (institucion, codigo, rango, nombre = `D${codigo}`) => aviso(codigo, nombre, rango, { institucion });
  const { niveles, fuente } = masDatos(conFila('lluvia', 'r3', [de('A', '20', 3), de('B', '14', 3), de('C', '24', 3), de('C', '13', 2)]), AHORA);
  assert.deepEqual([fuente, niveles.map((n) => [n.donde, n.quien])], ['A, B y 1 institución más', [['además, D24', 'C'], ['D13', 'C']]]);
});

test('de los lugares que comparten el nivel de la fila no se nombra uno que solo dice un modelo', () => {
  const lista = [...['20', '14', '24'].map((c) => aviso(c, `D${c}`, 3)), aviso('13', 'D13', 3, { clase: 'modelo' })];
  assert.deepEqual(solo(masDatos(conFila('lluvia', 'r3', lista), AHORA).niveles), [{ rango: 3, donde: 'además, D24' }]);
});

test('lo escrito a mano que ya da la fila no se repite al lado', () => {
  const mano = { ...DOCS.interno.registros.find((r) => r.tipo === 'registro_externo'), id: 'registro_externo:x', dimension: 'agua', hecho: 'Pozos sin luz', valor: 4, unidad: 'pozos', rango: 1, ambito: { nivel: 'departamento', codigo: '20', nombre: 'Piura' }, corte: HORA, vigenteHasta: '2027-01-05T12:00:00Z' };
  const f = afuera({ ...DOCS, externo: { ...DOCS.externo, indicadores: [] }, interno: { ...DOCS.interno, registros: [mano] } }, AHORA).find((x) => x.id === 'agua');
  assert.deepEqual([f.cifra, f.dichos.map((i) => i.id)], ['Pozos sin luz: 4 pozos', [mano.id]]);
});

test('un hecho que no cabe se deja entero para el detalle, y los niveles van siempre', () => {
  const de = ind('vias', 'PE', 'Perú', { valor: 7, unidad: 'tramos' }), corto = ind('corto', 'PE', 'Perú', { valor: 5, unidad: 'cortes' });
  const largo = ind('largo', 'PE', 'Perú', { valor: 9, unidad: 'km', nombre: 'Vía nacional en aviso naranja o rojo de quebradas, del total que está en aviso, contada por tramos de la red vial y no por provincias' });
  assert.deepEqual(masDatos(conFila('quebradas', 'conteo', [de, largo, corto], { dichos: [de] }), AHORA).hechos.map((h) => h.dice), ['5 cortes']);
  const muchos = ['20', '14', '24', '13', '06', '02', '15'].map((x, k) => aviso(x, `Departamento de nombre largo ${x}`, k < 4 ? 3 : k < 6 ? 2 : 1));
  const v = masDatos(conFila('lluvia', 'r3', [...muchos, corto]), AHORA);
  assert.deepEqual([v.niveles.map((n) => n.rango), v.hechos], [[3, 2, 1], []]);
});

test('sin nada que agregar, la fila no rellena con lo que ya dijo', () => {
  const de = ind('conflictos', 'PE', 'Perú', { valor: 142, unidad: 'conflictos', institucion: 'Defensoría' });
  assert.deepEqual(masDatos(conFila('social', 'conteo', [de], { cifra: '142 conflictos', dichos: [de] }), AHORA), { niveles: [], hechos: [], fuente: 'Defensoría' });
});

// --- Lo que dice una tira plegada -------------------------------------------------------------------------------------

const texto = (h) => String(h).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
const tiraDe = (h, id) => [...new RegExp(`data-seccion="${id}"[^]*?</section>`).exec(String(h))[0].matchAll(/<li[^>]*>([^]*?)<\/li>/g)].map(([, li]) => texto(li));
const PLEGADA = { amanecio: [['afuera', 'nocuadra', 'adentro']], viene: [['lluvia'], ['zonas', 'medidas']], plegadas: ['nocuadra', 'adentro', 'zonas', 'medidas'], holgada: true, pliega: true };
const viene = (docs) => ({ tabla: lluvia(docs, AHORA), dias: diasTabla(AHORA), zonas: zonas(docs, AHORA), modelos: modelos(docs.prospectiva, AHORA), medidas: medidas(docs.interno, AHORA), senales: senales(docs, AHORA), avances: [], corrida: null, comprobado: false, demo: {}, hayInterno: Boolean(docs.interno), disposicion: PLEGADA });

test('sin sesión o sin proyección, una tira dice que no hay dato: nunca cero ni vacía', () => {
  const sinInterno = { ...DOCS, interno: null }, p1 = pantalla1({ ...hoy(), bloques: null, contraste: { sinInterno: true, lineas: [] }, disposicion: PLEGADA }, AHORA);
  assert.deepEqual([tiraDe(p1, 'nocuadra'), tiraDe(p1, 'adentro')], [['s/d sin datos internos'], ['s/d sin datos internos']]);
  assert.equal(tiraDe(pantalla2(viene(sinInterno), AHORA), 'medidas')[0], 's/d sin datos internos');
  assert.deepEqual(tiraDe(pantalla2(viene({ ...DOCS, prospectiva: null }), AHORA), 'zonas'), ['s/d proyección de lluvia', 'Ríos Sin dato: no llegó un pronóstico vigente', 'Deslizamientos Sin dato: no llegó un pronóstico vigente']);
});

test('la tira de «No cuadra» no confunde lo que no cuadra, lo que falta y lo que cuadra', () => {
  const contraste = { sinInterno: false, noCuadran: 1, faltan: 5, cuadran: 9, lineas: ['no_cuadra', 'falta'].map((resultado) => ({ resultado, titulo: resultado === 'falta' ? 'Demo Sur' : 'Demo Norte 1', incluye: [1], evidencias: [], accion: '' })) };
  assert.deepEqual(tiraDe(pantalla1({ ...hoy(), contraste, disposicion: PLEGADA }, AHORA), 'nocuadra'), ['1 no cuadra', 'Demo Norte 1 por verificar', '5 sin dato para comparar', '9 cuadran']);
  const sin = (faltan) => tiraDe(pantalla1({ ...hoy(), contraste: { ...contraste, noCuadran: 0, cuadran: 0, faltan, lineas: [] }, disposicion: PLEGADA }, AHORA), 'nocuadra');
  assert.deepEqual([sin(5), sin(0)], [['s/d 5 sin dato para comparar'], ['s/d nada que comparar']], '«0 no cuadran» diría que se comparó y que todo está bien');
});

test('la tira de «Medidas» cuenta las vencidas, las que esperan y las abiertas, y dice de qué señales hay dato y de cuáles no', () => {
  const m = (id, estado, vence) => ({ tipo: 'medida', id, titulo: id, estado, plazo: 'corto', area: 'otra', vence });
  const senal = (titulo, hay) => ({ titulo, texto: 'una frase larga', hay }), tres = [senal('Sociales', true), senal('Ambientales', true), senal('Alimentos', false)];
  const v = viene({ ...DOCS, interno: { ...DOCS.interno, registros: [m('a', 'propuesta', '2027-01-02'), m('b', 'propuesta', '2027-01-09'), m('c', 'en_curso', '2027-01-03'), m('d', 'en_curso', null)] } });
  assert.deepEqual(tiraDe(pantalla2({ ...v, senales: tres }, AHORA), 'medidas'), ['2 medidas vencidas', '2 por decidir', '4 medidas abiertas', '2 señales con dato: sociales y ambientales', 's/d alimentos']);
  assert.deepEqual(tiraDe(pantalla2({ ...v, senales: [senal('Sociales', true)] }, AHORA), 'medidas').slice(3), ['1 señal con dato: sociales']);
  assert.match(String(pantalla2({ ...v, senales: tres }, AHORA)), /<li class="tb-ojo"><b>2<\/b> <span>medidas vencidas[^]*<li class="tb-ojo"><b>2<\/b> <span>por decidir/);
});

test('la tira de «Riesgo» dice qué le viene a la primera zona, cuántas la siguen y que el orden es provisional', () => {
  const zona = (nombre, p, viene1 = `${p} de lluvia`) => ({ codigo: nombre, nombre, viene: viene1, p, rango: 0, expuesto: '', capacidad: '', recuperar: '' });
  const rio = (rango) => ({ titulo: 'Ríos', texto: 'lo que diga', rango }), con = (rango, ...z) => pantalla2({ ...viene(DOCS), modelos: [rio(rango)], zonas: z }, AHORA);
  assert.deepEqual(tiraDe(con(3, zona('Piura', 0.45, '45 % de más de 20 mm mañana'), zona('Tumbes', 0.3), zona('Ica', 0.01)), 'zonas'), ['Piura 45 % de más de 20 mm mañana', 'Tumbes la sigue en el orden provisional', 'Ríos lo que diga']);
  assert.equal(tiraDe(con(3, ...['Piura', 'Tumbes', 'Lima', 'Ica', 'Puno'].map((x) => zona(x, 0.4))), 'zonas')[1], 'Tumbes, Lima y 2 más la siguen en el orden provisional', 'cortar la lista callaría que hay otras dos');
  assert.deepEqual(tiraDe(con(3, zona('Ica', 0.01)), 'zonas'), ['Ninguna con lluvia fuerte probable (modelo)', 'Ríos lo que diga']);
  const resalta = (rango) => /<li class="[^"]*tb-ojo[^"]*"><b>Ríos/.test(String(con(rango, zona('Ica', 0.01))));
  assert.deepEqual([3, 2, 1, 0, null].map(resalta), [true, true, false, false, false], 'desde naranja');
  assert.match(String(con(3, zona('Madre de Dios', 0.4), zona('La Libertad', 0.3), zona('Ica', 0.3))), /<li class="tb-largo"><b>La Libertad e? ?y? ?Ica<\/b>/);
});

/** Los pronósticos de ejemplo con la lluvia y el modelo de ríos como se pidan. */
function prospectiva({ lluvia: hayLluvia, rios }) {
  const cambia = { rojo: (x) => ({ ...x, nivel: { ...x.nivel, rango: 3 } }), 'sin nivel': (x) => ({ ...x, nivel: { ...x.nivel, rango: 0 } }), vencido: (x) => ({ ...x, dia: '2027-01-02' }) };
  const otros = DOCS.prospectiva.pronosticos.filter((x) => x.peligro === 'lluvia').map((x) => ({ ...x, probabilidades: x.probabilidades.map((q) => ({ ...q, p: 0.01 })) }));
  const suyos = DOCS.prospectiva.pronosticos.filter((x) => x.peligro === 'inundacion_fluvial');
  assert.ok(otros.length && suyos.length, 'el ejemplo trae los dos');
  return { ...DOCS.prospectiva, pronosticos: [...(hayLluvia ? otros : []), ...(cambia[rios] ? suyos.map(cambia[rios]) : [])] };
}

test('plegada, «Riesgo» no dice «Ninguna» de algo que no llegó o que venció', () => {
  const SIN = 'Ríos Sin dato: no llegó un pronóstico vigente', NADA = 'Ninguna con lluvia fuerte probable (modelo)', FALTA = 's/d proyección de lluvia';
  for (const [hayLluvia, rios, lleva, noLleva] of [
    [true, 'sin nivel', [NADA, 'Ríos Ninguna zona con nivel (modelo)'], [FALTA, SIN]],
    [true, 'no llegó', [NADA, SIN], [FALTA]], [true, 'vencido', [NADA, SIN], [FALTA]],
    [false, 'sin nivel', [FALTA, 'Ríos Ninguna zona con nivel (modelo)'], [NADA, SIN]], [false, 'no llegó', [FALTA, SIN], [NADA]], [false, 'rojo', [FALTA], [NADA, SIN]],
  ]) {
    const dice = tiraDe(pantalla2(viene({ ...DOCS, prospectiva: prospectiva({ lluvia: hayLluvia, rios }) }), AHORA), 'zonas'), caso = `lluvia ${hayLluvia}, ríos ${rios}: ${dice.join(' | ')}`;
    for (const x of lleva) assert.ok(dice.includes(x), `falta «${x}». ${caso}`);
    for (const x of noLleva) assert.ok(!dice.includes(x), `sobra «${x}». ${caso}`);
    assert.equal(dice.some((x) => x.startsWith('Ríos Rojo')), rios === 'rojo', caso);
  }
});

const pronostico = (peligro, codigo, nombre, rango, mas) => ({ peligro, dia: '2027-01-05', clase: 'modelo_oficial', fuente: `senamhi-${peligro}`, ambito: { nivel: 'departamento', codigo, nombre }, nivel: { rango, texto: '', escala: '', original: '' }, probabilidades: [], ...mas });
const conModelos = (pronosticos, corridas = []) => ({ ...DOCS.prospectiva, corridas, expuestos: [], pronosticos });

test('todo peligro con nivel que «Riesgo» abierta nombra en alguna zona, plegada lo nombra con lo peor, venga del modelo que venga', () => {
  const contrato = JSON.parse(readFileSync(new URL('../../../docs/tablero/contrato/prospectiva.schema.json', import.meta.url), 'utf8'));
  const peligros = JSON.stringify(contrato).match(/"peligro":\{"enum":(\[[^\]]+\])/)[1], r = azar(20270104);
  const NIVEL = { amarillo: 1, naranja: 2, rojo: 3 }, DEPTOS = ['02', '06', '08', '13', '20', '24'];
  let vistos = 0;
  for (let k = 0; k < 400; k += 1) {
    const lista = JSON.parse(peligros).flatMap((p) => DEPTOS.filter(() => r(3) === 0).map((c) => pronostico(p, c, `D${c}`, r(4))));
    const docs = { ...DOCS, prospectiva: conModelos(lista) }, plegada = tiraDe(pantalla2(viene(docs), AHORA), 'zonas');
    for (const { viene: frase } of zonas(docs, AHORA)) for (const [, que, nivel] of frase.matchAll(/([a-zíé]+) en (rojo|naranja|amarillo)/g)) {
      const linea = plegada.find((x) => x.toLowerCase().startsWith(`${que} `) && / (Rojo|Naranja|Amarillo) /.test(x)); vistos += 1;
      assert.ok(linea && NIVEL[/ (Rojo|Naranja|Amarillo) /.exec(linea)[1].toLowerCase()] >= NIVEL[nivel], `«${frase}» no está en: ${plegada.join(' | ')}`);
    }
  }
  assert.ok(vistos > 1000, `solo ${vistos}`);
});

test('abierta, «Riesgo» dice bajo la tabla qué modelo no llegó entero: en la fila de una zona sin nivel se leería como que no hay peligro', () => {
  const abierta = { amanecio: [], viene: [['zonas']], plegadas: [], holgada: false, pliega: true };
  const pie = (estado, rango, ...mas) => {
    const p = conModelos([pronostico('movimiento_masa', '20', 'Piura', rango), ...mas], [{ fuente: 'senamhi-movimiento_masa', corrida: '2027-01-04T05:00:00Z', estado }]);
    return texto(/<p class="tb-pie">([^]*?)<\/p>/.exec(String(pantalla2({ ...viene({ ...DOCS, prospectiva: p }), disposicion: abierta }, AHORA)))?.[1] || '').trim();
  };
  const rios = pronostico('inundacion_fluvial', '16', 'Loreto', 0);
  assert.deepEqual([pie('ok', 0, rios), pie('error', 0, rios), pie('error', 3, rios)], ['', 'Deslizamientos: faltan días del modelo', 'Deslizamientos: faltan días del modelo'], 'también si otra zona sí tiene nivel');
  assert.equal(pie('atrasado', 0, rios), 'Deslizamientos: modelo atrasado, del 4 ene', 'una corrida de ayer trae un día menos');
  const helada = [pronostico('helada_fuerte', '21', 'Puno', 0), rios], falla = [{ fuente: 'senamhi-helada_fuerte', corrida: '2027-01-04T05:00:00Z', estado: 'error' }];
  const deHelada = (estado) => modelos(conModelos(helada, [{ ...falla[0], estado }]), AHORA).find((m) => m.titulo === 'Helada fuerte')?.falta;
  assert.deepEqual(['error', 'atrasado', 'ok'].map(deHelada), ['faltan días del modelo', 'modelo atrasado, del 4 ene', undefined], 'uno que la página no conoce tampoco calla');
  assert.equal(modelos(conModelos(helada), AHORA).length, 2, 'uno que llegó entero y sin nivel no ocupa renglón');
  const lluvia = pronostico('lluvia', '20', 'Piura', 0, { fuente: 'ecmwf-ens', nivel: null });
  assert.equal(modelos(conModelos([rios, lluvia], [{ fuente: 'ecmwf-ens', corrida: '2027-01-04T05:00:00Z', estado: 'error' }]), AHORA).length, 2, 'la lluvia no trae niveles y tiene su propia sección');
  assert.equal(pie('error', 0), 'Ríos: no llegó un pronóstico vigente; Deslizamientos: faltan días del modelo');
  const enOtras = (...codigos) => codigos.map((x) => pronostico('inundacion_fluvial', x, `Zona ${x}`, 1));
  assert.equal(pie('error', 0, ...enOtras('16', '24')), 'Deslizamientos: faltan días del modelo', 'con las tres zonas a la vista no hay más que ver');
  assert.equal(pie('error', 0, ...enOtras('16', '24', '06')), 'Deslizamientos: faltan días del modelo. Ver las 4 zonas');
  const sola = (p) => texto(/<p class="tb-vacio">Sin zonas([^]*?)<\/p>/.exec(String(pantalla2({ ...viene({ ...DOCS, prospectiva: p }), disposicion: abierta }, AHORA)))[1]);
  for (const p of [null, conModelos([])]) assert.equal(sola(p), 'con proyección. Ríos y deslizamientos: no llegó un pronóstico vigente.', 'sin ninguna zona, el motivo va en la misma frase');
  const agravantes = [{ tema: 'agua', titulo: 'Agua', i: { nombre: 'Embalse', valor: null, datosHasta: '2027-01-04T05:00:00Z' } }];
  assert.match(String(pantalla2({ ...viene({ ...DOCS, prospectiva: null }), agravantes, disposicion: abierta }, AHORA)), /Agravantes: ya venían de antes/, 'sin proyección siguen los agravantes');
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
  assert.ok(tiraDe(pantalla2(viene(docs), AHORA), 'zonas').includes('Helada fuerte Rojo el mar 5 en Puno (modelo)'), 'un televisor queda abierto semanas y el contrato puede crecer');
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

// --- Con «Afuera» en grupos y rojos propios ----------------------------------------------------------------------------

const enPantalla = (texto) => [...texto.matchAll(/<button type="button" class="tb-(?:fila|corta)" data-dimension="(\w+)"/g)].map((m) => m[1]);
const dibujo = (filas, pref) => String(pantalla1({ ...hoy(), ...dibujada(filas, pref), bloques: null }, AHORA));

test('dentro de su grupo, a igual gravedad, manda el orden de la persona y no la hora', () => {
  const g = (id, hora, grupo = 'crisis') => fila(id, 'r3', { grupo, hora });
  const filas = [g('agua', '2027-01-04T11:00:00Z'), g('transporte', '2027-01-04T12:00:00Z'), g('combustible', '2027-01-04T10:00:00Z'), g('lluvia', '2027-01-04T12:05:00Z', 'riesgo')];
  assert.deepEqual(enPantalla(dibujo(filas, P.DE_SIEMPRE)), ['transporte', 'agua', 'combustible', 'lluvia'], 'sin orden propio, lo más reciente primero');
  assert.deepEqual(enPantalla(dibujo(filas, P.conOrden(P.DE_SIEMPRE, 'temas', ['lluvia', 'combustible', 'agua', 'transporte']))), ['combustible', 'agua', 'transporte', 'lluvia']);
});

test('una fila sin grupo se ve igual', () => {
  assert.deepEqual(enPantalla(dibujo([fila('nuevo', 'r1')], P.DE_SIEMPRE)), ['nuevo']);
});

test('junto a un rojo del tablero van los avisos que la fila no nombra, y ningún corte suelto pasa por una cifra', () => {
  const lista = [aviso('20', 'Piura', 2), aviso('24', 'Tumbes', 2), aviso('14', 'Lambayeque', 2), ind('agua-imprevistos', 'PE', 'Perú', { valor: 4, unidad: 'cortes', institucion: 'SUNASS' }),
    ind('agua-imprevistos', '15', 'Lima', { valor: 3, unidad: 'cortes', institucion: 'SUNASS' }), ind('agua-imprevistos', '23', 'Tacna', { valor: 1, unidad: 'cortes', institucion: 'SUNASS' }),
    ind('corte-imprevisto', '15', 'Lima', { valor: 1, unidad: 'cortes', institucion: 'SUNASS' })];
  const oficial = conFila('agua', 'r2', lista);
  const f = fila('agua', 'r3', { lista, hora: HORA, propio: true, oficial, dichos: [lista[3]] }), dice = masDatos(f, AHORA);
  assert.deepEqual(solo(dice.niveles), [{ rango: 2, donde: 'además, Lambayeque' }], 'la fila ya dice «naranja en Piura y Tumbes»');
  assert.deepEqual(dice.hechos.map((h) => [h.que, h.dice]), [['Donde más', 'Lima 3 y Tacna 1']]);
});

test('cuántas filas van completas depende de lo que haya abierto y del alto; las demás siguen en una línea con su nivel', () => {
  const filas = IDS.map((id, k) => fila(id, k < 10 ? 'r3' : 'r2', { grupo: k < 3 ? 'crisis' : 'riesgo' }));
  const van = (pref, mas = {}) => {
    const texto = String(pantalla1({ ...hoy(), ...personaliza({ filas, bloques: null }, pref, { altos: new Map(), ids: IDS, ...mas }) }, AHORA));
    assert.deepEqual([...enPantalla(texto)].sort(), [...IDS].sort(), 'ninguna se pierde');
    return [...texto.matchAll(/class="tb-fila"/g)].length;
  };
  const abierta = { ...P.DE_SIEMPRE, plegadas: [] }, plegada = { ...P.DE_SIEMPRE, plegadas: ['nocuadra'] };
  assert.deepEqual([van(plegada), van(abierta), van(plegada, { baja: true }), van(abierta, { baja: true })], [9, 8, 7, 6]);
  assert.equal(van(P.conOculto(plegada, 'temas', 'agua', 2)), 8, 'decir qué se quitó ocupa un renglón');
  assert.equal(van(abierta, { apilada: true, baja: true }), 9, 'apiladas se baja la página');
});

test('una fila en una línea dice si su color es de un modelo o del tablero, y qué dato le falta', () => {
  const filas = [fila('agua', 'r1', { propio: true }), fila('rios', 'r1', { modelo: true, falta: 'Callao' }), fila('lluvia', 'r1')];
  const texto = String(pantalla1({ ...hoy(), filas: filas.map((f) => ({ ...f, grupo: 'riesgo' })), disposicion: { amanecio: [['afuera']], viene: [], plegadas: [], completas: 0 } }, AHORA));
  const dice = Object.fromEntries([...texto.matchAll(/class="tb-corta" data-dimension="(\w+)"[^>]*>(.*?)<\/button>/g)].map(([, id, x]) => [id, x.replace(/<[^>]+>/g, '')]));
  assert.deepEqual(dice, { agua: 'r1 agua criterio del tablero', rios: 'r1 rios (modelo); sin dato: Callao', lluvia: 'r1 lluvia' });
});

test('si el día no entra se quitan filas completas de a una, y vuelven cuando cambia lo que se dibuja', async () => {
  const { encajador, TOPE } = await import(new URL('encaja.js', JS));
  let alto = () => 0, hechas = [];
  const encaja = encajador(() => alto(hechas.at(-1)));
  const corre = (clave, f) => { alto = f; hechas = []; return [encaja(clave, (n) => hechas.push(n)), hechas]; };
  assert.deepEqual(corre('a', () => 0), [0, [0]]);
  assert.deepEqual(corre('a', (n) => 50 - 30 * n), [2, [0, 1, 2]]);
  assert.deepEqual(corre('a', (n) => 50 - 30 * n), [2, [2]], 'al redibujar cada minuto no vuelve a probar');
  assert.deepEqual(corre('b', () => 0), [0, [0]], 'con datos nuevos o en otra ventana vuelven todas');
  assert.deepEqual(corre('c', () => 40), [0, [0, 1, 0]], 'si lo que sobra es de otra sección, la fila vuelve');
  assert.equal(corre('d', (n) => 1000 - n)[0], TOPE);
});

test('en una ventana baja «No cuadra» muestra un caso menos y dice cuántos hay; apiladas, los de siempre', () => {
  const [uno] = hoy().contraste.lineas, contraste = { ...hoy().contraste, sinInterno: false, lineas: Array.from({ length: 5 }, (_, k) => ({ ...uno, id: `caso-${k}`, incluye: [uno] })) };
  const van = (mas) => String(pantalla1({ ...hoy(), ...personaliza({ ...hoy(), contraste }, { ...P.DE_SIEMPRE, plegadas: [] }, { altos: new Map(), ids: IDS, ...mas }) }, AHORA));
  const casos = (texto) => [...texto.matchAll(/class="tb-tarjeta /g)].length;
  assert.deepEqual([{}, { baja: true }, { baja: true, apilada: true }].map((x) => casos(van(x))), [4, 3, 4]);
  assert.match(van({ baja: true }), /Ver todo \(5\)/);
});
