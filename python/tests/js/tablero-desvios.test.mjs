// Los desvíos del mapa de «Cómo amaneció»: qué rutas se muestran, qué tan al día están y qué se dice cuando faltan.
// node --test python/tests/js/tablero-desvios.test.mjs
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import test from 'node:test';
import { comoEsta, conTipo, deptosDe, delMtc, desvios, puntosDe, rutasDe, TODOS } from '../../../public/assets/js/tablero/desvios.js';
import { detalleRuta, dibujaDesvios, listaDesvios, tablaCierres, tablaRutas } from '../../../public/assets/js/tablero/desvios-vista.js';
import { INICIAL, mapaVivo } from '../../../public/assets/js/tablero/mapa-vivo.js';

globalThis.document = { baseURI: 'https://x.pe/tablero/' };

const RAIZ = new URL('../../../', import.meta.url);
const lee = (ruta) => JSON.parse(readFileSync(new URL(ruta, RAIZ), 'utf8'));
const PAIS = lee('public/assets/peru-map.json');
const AHORA = Date.parse('2026-12-30T15:00:00Z');
// Lugares que no existen: esta lista no puede pasar por una de verdad.
const inventada = (mas) => ({ id: 'x', tipo: 'desvio', estado: 'previsto', lugar: 'Puente Inventado', codigo: '150101', porque: 'Si se inunda', sentidos: [{ hacia: 'Ambos sentidos', por: ['Calle Falsa Uno', 'Calle Falsa Dos'] }], vehiculos: 'Buses de ejemplo', emisor: 'Entidad de ejemplo', fecha: '2026-12-28', fuentes: ['f'], ...mas });
const DOC = {
  demo: true, mapaOficial: 'https://x.pe/mapa', cobertura: { 15: '2026-12-29', 20: '2026-12-29' }, faltan: { 20: 'Falta un plano inventado.' }, fuentes: { f: { medio: 'Diario de ejemplo', fecha: '2026-12-28', url: 'https://x.pe/nota' } },
  rutas: [inventada({}), inventada({ id: 'y', codigo: '1501', lugar: 'Óvalo Inventado' }), inventada({ id: 'z', codigo: '1501', tipo: 'contingencia', lugar: 'Línea inventada' }), inventada({ id: 'c', codigo: '0701', lugar: 'Túnel Inventado' })],
  cierres: [{ codigo: '200701', pasa: ['24'], lugar: 'Puente Caído Inventado', via: 'Vía Falsa, km 1', estado: 'cerrado', dice: 'Sin paso.', fecha: '2026-12-29', fuentes: ['f'] }],
};
const LISTO = { doc: DOC, falla: false };
const tramo = (mas) => ({ id: 'tramo:1', familia: 'tramo', ambito: { nivel: 'distrito', codigo: '210307', nombre: 'Ollachea (Puno)' }, estado: 'vigente', datosHasta: '2026-12-21T05:00:00Z', nombre: 'Corredor Vial Interoceánico Sur, km 251+520 a 253+700, cerrada por huaico. Tramo: San Gabán - Ollachea. Ruta alterna: Puerto Maldonado - Puente Inambari - Urcos', ...mas });
const PE = { id: 'vias:PE', familia: 'vias', ambito: { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' }, estado: 'vigente', datosHasta: '2026-12-30T05:00:00Z', enlace: 'https://x.pe/r.xlsx' };
const filas = (...lista) => [{ id: 'transporte', lista: [PE, ...lista] }];
const texto = (h) => h.toString().replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();

test('las rutas alternas del reporte del MTC salen solas, con la fecha del reporte y no la del daño', () => {
  const [r, ...mas] = delMtc(filas(tramo({}), tramo({ id: 'tramo:2', nombre: 'PE-08, km 1+000, cerrada por derrumbe. Tramo: A - B' })));
  assert.equal(mas.length, 0, 'sin ruta alterna escrita no se propone una');
  assert.deepEqual([r.tipo, r.codigo, r.fecha, r.enlace], ['alterna', '210307', '2026-12-30', 'https://x.pe/r.xlsx']);
  assert.deepEqual(r.sentidos, [{ hacia: 'Tramo San Gabán - Ollachea', por: ['Puerto Maldonado', 'Puente Inambari', 'Urcos'] }]);
  assert.deepEqual([delMtc([]), delMtc(null), delMtc(filas(tramo({ estado: 'sin_dato' })))], [[], [], []]);
});

test('una indicación envejece en tres días y un plan de temporada, en 45; un reporte atrasado, en el acto', () => {
  const como = (mas) => comoEsta(inventada(mas), AHORA).clave;
  assert.deepEqual(['2026-12-27', '2026-12-26'].map((fecha) => como({ estado: 'indicada', fecha })), ['indicada', 'vieja']);
  assert.deepEqual(['2026-11-15', '2026-11-14'].map((fecha) => como({ fecha })), ['previsto', 'vieja']);
  assert.deepEqual(['2026-12-30', '2026-12-01'].map((confirmada) => como({ estado: 'indicada', fecha: '2026-12-01', confirmada })), ['indicada', 'vieja'], 'cuenta desde la última confirmación');
  assert.equal(comoEsta(inventada({ estado: 'duda', fecha: '2026-01-01' }), AHORA).palabra, 'Sin confirmar', 'los días no confirman nada');
  assert.equal(comoEsta(delMtc(filas(tramo({ estado: 'atrasado' })))[0], AHORA).palabra, 'Puede haber cambiado');
  assert.equal(comoEsta(delMtc(filas(tramo({})))[0], AHORA).palabra, 'Indicada');
});

test('el último tipo encendido no se apaga y todos vuelven en su orden', () => {
  assert.deepEqual(conTipo(TODOS, 'desvio'), ['alterna', 'contingencia']);
  assert.deepEqual(conTipo(['alterna'], 'alterna'), ['alterna']);
  assert.deepEqual(conTipo(['contingencia'], 'desvio'), ['desvio', 'contingencia']);
});

test('cada tipo cuenta las suyas aunque esté apagado, y el departamento solo cuenta las de adentro', () => {
  const pais = rutasDe(LISTO, filas(tramo({})), ['desvio']);
  assert.deepEqual([pais.cuantas, pais.vistas.length], [{ desvio: 3, alterna: 1, contingencia: 1 }, 3]);
  assert.deepEqual(pais.deptos.map((d) => [d.nombre, d.cuantas]), [['Lima', 2], ['Callao', 1]]);
  assert.deepEqual(rutasDe(LISTO, [], TODOS, '07').cuantas, { desvio: 1, alterna: 0, contingencia: 0 });
});

test('en el país va una marca por departamento; de cerca, una por lugar, y las que comparten punto abren su lista', () => {
  const pais = puntosDe(rutasDe(LISTO, [], TODOS), PAIS), lima = puntosDe(rutasDe(LISTO, [], TODOS, '15'), PAIS);
  assert.deepEqual(pais.map((p) => [p.codigo, p.rutas.length]), [['15', 3], ['07', 1]]);
  assert.deepEqual(lima.map((p) => [p.codigo, p.xy]), [['150101', PAIS.points['150101']], ['1501', PAIS.points['1501']]]);
  assert.match(dibujaDesvios({ puntos: pais, donde: '', ancho: 500 }).toString(), /<g data-depto="15"><title>Lima: 3 rutas/);
  assert.match(dibujaDesvios({ puntos: lima, donde: '15', ancho: 60 }).toString(), /<g data-ruta="x">[\s\S]*<g data-rutas="1501"><title>Óvalo Inventado; Línea inventada/);
});

test('sin rutas se dice por qué: no se buscó, se buscó y no hay, no cargó o está cargando', () => {
  const dice = (almacen, donde, tipos = TODOS) => texto(listaDesvios({ desvios: rutasDe(almacen, [], tipos, donde) }, AHORA));
  assert.match(dice(LISTO, '21'), /Todavía no se revisan los planes de este departamento\. Puede haber desvíos/);
  assert.match(dice(LISTO, '15', ['alterna']), /No se encontró ninguna de los tipos elegidos\. Última búsqueda: 29 dic\./);
  assert.match(dice({ doc: null, falla: true }, ''), /no cargó; se vuelve a pedir/);
  assert.match(dice({ doc: null, falla: false }, ''), /Cargando las rutas/);
});

test('si se buscó y no hay, se dice qué quedó sin leer y se ofrecen las vías cerradas', () => {
  const d = rutasDe(LISTO, [], TODOS, '20'), h = listaDesvios({ desvios: d }, AHORA);
  assert.match(texto(h), /Última búsqueda: 29 dic\. Falta un plano inventado\. Ver 1 vía cerrada/);
  assert.match(h.toString(), /data-cierres="20"/);
  assert.deepEqual(['24', '15'].map((x) => rutasDe(LISTO, [], TODOS, x).cierres.length), [1, 0], 'el que deja aislado a otro departamento también sale ahí');
  const t = texto(tablaCierres(d, '20', AHORA));
  for (const trozo of ['Puente Caído Inventado', 'Vía Falsa, km 1', 'Cerrado', 'No se encontró', 'Eso no prueba que no exista']) assert.ok(t.includes(trozo), trozo);
  assert.match(tablaCierres(d, '20', AHORA + 5 * 864e5).toString(), /tb-atrasado">Puede haber cambiado/, 'con el color de lo atrasado, no el de siempre');
});

test('una ruta que cruza departamentos sale en todos, pero su marca va solo donde está el cierre', () => {
  const larga = inventada({ id: 'l', codigo: '040304', tipo: 'alterna', pasa: ['08', '11'] }), doc = { ...DOC, rutas: [larga] }, en = (x) => rutasDe({ doc, falla: false }, [], TODOS, x);
  assert.deepEqual(deptosDe(larga), ['04', '08', '11']);
  assert.deepEqual(en('').deptos.map((d) => d.codigo).sort(), ['04', '08', '11']);
  assert.deepEqual([en('').vistas.length, en('').cuantas.alterna], [1, 1], 'es una ruta, no tres');
  assert.deepEqual(['04', '08', '15'].map((x) => [en(x).vistas.length, puntosDe(en(x), PAIS).length]), [[1, 1], [1, 0], [0, 0]]);
  assert.equal(tablaRutas(en('08'), '08', AHORA).toString().split('data-ruta=').length - 1, 1);
});

test('una advertencia sale antes que el recorrido, y lo que no viene de una autoridad se dice', () => {
  const r = inventada({ aviso: 'Corte inventado', ojo: 'Un tramo inventado se corta.', oficial: false }), t = texto(detalleRuta(r, DOC, AHORA));
  assert.ok(t.indexOf('Antes de ir: Un tramo inventado se corta.') > 0 && t.indexOf('Antes de ir') < t.indexOf('Por dónde ir'));
  assert.match(t, /Entidad de ejemplo \(no oficial\)/);
  assert.match(texto(tablaRutas(rutasDe({ doc: { ...DOC, rutas: [r] }, falla: false }, [], TODOS, '15'), '15', AHORA)), /Antes de ir: Un tramo inventado se corta\. .*Calle Falsa Uno → Calle Falsa Dos/, 'en la tabla también, junto al recorrido');
  assert.match(texto(detalleRuta(inventada({ sentidos: [{ hacia: 'Pase', por: ['8:00', '10:00'], lista: true }] }), DOC, AHORA)), /Pase: 8:00, 10:00/, 'unas horas no son un camino');
  const lista = texto(listaDesvios({ desvios: rutasDe({ doc: { ...DOC, rutas: [r, inventada({ id: 'y' })] }, falla: false }, [], TODOS, '15') }, AHORA));
  assert.match(lista, /Puente Inventado Desvío, Entidad de ejemplo \(no oficial\)\. Solo si se cierra Corte inventado/, 'junto a su nombre, sin abrir nada');
  assert.equal(lista.split('Corte inventado').length, 2, 'solo la que la tiene');
  assert.match(dibujaDesvios({ puntos: puntosDe({ vistas: [r], donde: '15' }, PAIS), donde: '15', ancho: 60 }).toString(), /<title>Puente Inventado \(Corte inventado\)/);
  assert.match(texto(detalleRuta(inventada({ tipo: 'contingencia' }), DOC, AHORA)), /Qué cambia/);
});

test('si la lista no cargó, las del MTC se ven igual y se avisa que faltan las demás', () => {
  const t = texto(listaDesvios({ desvios: rutasDe({ doc: null, falla: true }, filas(tramo({})), TODOS) }, AHORA));
  assert.match(t, /1 Puno/);
  assert.match(t, /no cargó/);
});

test('la ventana de una ruta dice todo lo que se sabe y lo que falta, con el sitio de su plano', () => {
  const r = inventada({ vehiculos: '', sentidos: [{ hacia: 'Al sur', por: ['Calle Falsa Uno'], parcial: true }] }), t = texto(detalleRuta(r, DOC, AHORA));
  for (const trozo of ['Puente Inventado', 'Al sur: Calle Falsa Uno y otras que la fuente no nombra', 'La fuente no dice qué vehículos', 'Entidad de ejemplo', '28 dic', 'Diario de ejemplo, 28/12/2026', 'Solo si se cierra']) assert.ok(t.includes(trozo), trozo);
  assert.match(detalleRuta(r, DOC, AHORA).toString(), /data-plano="x"/);
  assert.match(texto(detalleRuta(delMtc(filas(tramo({})))[0], null, AHORA)), /Reporte del MTC .*No se revisó si en esa ruta hay otro cierre/);
});

test('lo que viene de un documento no entra como HTML ni como un enlace raro', () => {
  const malo = { ...DOC, fuentes: { f: { medio: '<b>x', fecha: '2026-12-28', url: 'javascript:alert(1)' } } }, h = detalleRuta(inventada({ lugar: '<img src=x>' }), malo, AHORA).toString();
  assert.doesNotMatch(h, /<img|<b>x|javascript:/);
});

test('la tabla de una marca trae solo las de su punto, y la de un departamento, todas', () => {
  const d = rutasDe(LISTO, [], TODOS), cuantas = (codigo) => tablaRutas(d, codigo, AHORA).toString().split('data-ruta=').length - 1;
  assert.deepEqual([cuantas('1501'), cuantas('150101'), cuantas('15'), cuantas('')], [2, 1, 3, 4]);
});

test('la lista se pide una sola vez, y otra si falló', async () => {
  let veces = 0, falla = true;
  const a = desvios({ avisa() {}, pide: async () => { veces += 1; if (falla) throw new Error('x'); return DOC; } });
  await a.trae();
  assert.deepEqual([a.doc, a.falla, veces], [null, true, 1]);
  falla = false;
  await a.trae(); await a.trae();
  assert.deepEqual([a.doc, a.falla, veces], [DOC, false, 2]);
});

test('una lista a la que le falta una parte cuenta como que no cargó, y el mapa sigue', async () => {
  for (const mala of [null, [], { rutas: [] }, { ...DOC, cierres: undefined }, { ...DOC, cobertura: undefined }, { ...DOC, fuentes: undefined }]) {
    const a = desvios({ avisa() {}, pide: async () => mala });
    await a.trae();
    assert.deepEqual([a.doc, a.falla], [null, true]);
  }
});

test('la capa viene apagada, no pide nada hasta encenderla, y un número elegido toma su lugar', () => {
  let pedidos = 0;
  const m = mapaVivo({ raiz: () => null, limites: { datos: { pais: PAIS, distritos: {} }, trae() {} }, avisa() {}, rutas: { ...LISTO, trae() { pedidos += 1; } } });
  const ve = () => m.sigue([]);
  ve();
  m.pide(); // la pantalla vuelve a pedir lo que falta cada minuto
  assert.deepEqual([INICIAL.desvios, ve().desvios, pedidos], [false, null, 0]);
  m.acciones.desvios();
  assert.deepEqual([ve().desvios.vistas.length, pedidos], [4, 1]);
  m.acciones.tiporuta('desvio');
  m.acciones.depto('15');
  assert.deepEqual(ve().desvios.vistas.map((r) => r.id), ['z']);
  m.acciones.kpi('agua');
  assert.deepEqual([ve().desvios, ve().kpi], [null, 'agua']);
  m.acciones.desvios();
  assert.deepEqual([ve().kpi, ve().desvios.vistas.map((r) => r.id)], ['', ['z']], 'el número eligió todo el país; los tipos siguen como la persona los dejó');
});

const publicada = () => lee('public/assets/capas/desvios.json');
test('lo publicado: ninguna ruta repetida ni de ejemplo, los 25 lugares con su fecha y ninguna fuente de sobra', () => {
  const doc = publicada(), todo = [...doc.rutas, ...doc.cierres];
  assert.equal(new Set(doc.rutas.map((r) => r.id)).size, doc.rutas.length);
  assert.ok(!('demo' in doc));
  assert.doesNotMatch(JSON.stringify(doc), /inventad|ejemplo/i);
  assert.deepEqual(Object.keys(doc.cobertura).sort(), Array.from({ length: 25 }, (_, i) => String(i + 1).padStart(2, '0')));
  assert.deepEqual(Object.keys(doc.fuentes).filter((f) => !todo.some((r) => r.fuentes.includes(f))), []);
  assert.ok(existsSync(new URL('docs/tablero/desvios.md', RAIZ)));
});

test('lo publicado: cada ruta y cada cierre con todo lo que la página dice de ellos, en un lugar que el mapa conoce', () => {
  const doc = publicada(), dice = (x, campos) => assert.deepEqual(campos.filter((c) => !x[c]), [], x.id || x.lugar);
  for (const r of doc.rutas) {
    dice(r, ['lugar', 'porque', 'vehiculos', 'emisor']);
    assert.ok(TODOS.includes(r.tipo), r.id);
    assert.ok(['previsto', 'indicada', 'limitada', 'abriendo', 'pasada', 'duda'].includes(r.estado), r.id);
    assert.ok(PAIS.points[r.codigo], `${r.id}: el mapa no conoce ${r.codigo}`);
    assert.ok(r.sentidos.length, r.id);
    r.sentidos.forEach((s) => { dice(s, ['hacia']); assert.ok(s.por.length, r.id); });
  }
  for (const c of doc.cierres) { dice(c, ['lugar', 'dice']); assert.ok(['cerrado', 'restringido', 'duda'].includes(c.estado), c.lugar); }
});

test('lo publicado: cada advertencia va en la ventana y, corta, junto al nombre', () => {
  for (const r of publicada().rutas) {
    assert.equal(Boolean(r.ojo), Boolean(r.aviso), r.id);
    assert.ok(String(r.aviso).length <= 60, `${r.id}: aviso largo`);
  }
});

test('lo publicado: fechas que existen y no pasan de la última revisión, y fuentes que se pueden abrir', () => {
  const doc = publicada();
  for (const x of [...doc.rutas, ...doc.cierres]) {
    const vista = x.confirmada || x.fecha;
    for (const f of [x.fecha, vista]) assert.match(f, /^\d{4}-\d\d-\d\d$/);
    assert.ok(x.fecha <= vista, x.lugar);
    assert.ok(vista <= doc.revisado, x.lugar);
    assert.ok(x.fuentes.length, x.lugar);
    for (const f of x.fuentes) assert.match(doc.fuentes[f].url, /^https:\/\//);
    for (const d of deptosDe(x)) assert.ok(doc.cobertura[d], `${x.lugar}: ${d}`);
  }
});

test('lo publicado no presenta como abierto lo que nadie confirmó', () => {
  const doc = publicada(), de = (id) => doc.rutas.find((r) => r.id === id);
  assert.deepEqual([de('piu-01').estado, de('aqp-02').estado, de('uca-01').estado], ['duda', 'abriendo', 'pasada']);
  for (const id of ['pun-01', 'pun-02', 'tac-02', 'lam-01']) assert.equal(de(id).estado, 'limitada', `${id}: no es un paso libre`);
  for (const id of ['caj-01', 'caj-02', 'huc-01', 'sma-01', 'lam-02', 'lib-01']) assert.equal(de(id).estado, 'duda', `${id}: nadie lo confirmó estos días`);
  assert.match(de('pun-02').aviso, /Cortada/);
  for (const id of ['moq-01', 'tac-01']) assert.match(de(id).ojo, /deducción nuestra/, id);
  for (const id of ['piu-01', 'aqp-01', 'aqp-02', 'pun-02', 'moq-01', 'tac-01', 'cen-01', 'cen-02', 'atu-gambetta-panamericana']) assert.ok(de(id).ojo, `${id}: sin su advertencia`);
  for (const id of ['cen-01', 'cen-02', 'cen-03', 'cen-04', 'cen-05']) assert.equal(de(id).estado, 'previsto', `${id}: la vía principal reabrió`);
  for (const id of ['pun-02', 'caj-01', 'tac-01', 'lam-02']) assert.equal(de(id).oficial, false, id);
});

test('lo publicado: los 20 puntos que la ATU dibujó están, cada uno con su mapa como fuente', () => {
  const doc = publicada(), atu = doc.rutas.filter((r) => r.fuentes.includes('atu-mapas')), de = (id) => atu.find((r) => r.id === id);
  assert.match(doc.fuentes['atu-mapas'].url, /^https:\/\/x\.com\/ATU_GobPeru\//);
  assert.equal(atu.length, 19, 'Castilla y Dos de Mayo van juntas: 19 rutas, 20 puntos');
  assert.deepEqual(de('atu-pesquero').sentidos, [{ hacia: 'De sur a norte', por: ['Av. Pachacútec', 'Av. Unión', 'Av. Salvador Allende'] }]);
  assert.match(doc.faltan['15'], /21 puntos.*20/);
});
