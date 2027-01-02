// Los desvíos del mapa de «Cómo amaneció»: qué rutas se muestran, qué tan al día están y qué se dice cuando faltan.
// node --test python/tests/js/tablero-desvios.test.mjs
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import test from 'node:test';
import { comoEsta, conTipo, deptosDe, delMtc, desvios, crucesDe, puntosDe, RELEE, rutasDe, sinRevisar, TODOS } from '../../../public/assets/js/tablero/desvios.js';
import { detalleRuta, dibujaDesvios, listaDesvios, pieDesvios, tablaCierres, tablaRutas } from '../../../public/assets/js/tablero/desvios-vista.js';
import { INICIAL, mapaVivo } from '../../../public/assets/js/tablero/mapa-vivo.js';

globalThis.document = { baseURI: 'https://x.pe/tablero/' };

const RAIZ = new URL('../../../', import.meta.url);
const lee = (ruta) => JSON.parse(readFileSync(new URL(ruta, RAIZ), 'utf8'));
const PAIS = lee('public/assets/peru-map.json');
const AHORA = Date.parse('2026-12-30T15:00:00Z');
// Lugares que no existen: esta lista no puede pasar por una de verdad.
const inventada = (mas) => ({ id: 'x', tipo: 'desvio', estado: 'previsto', lugar: 'Puente Inventado', codigo: '150101', porque: 'Si se inunda', sentidos: [{ hacia: 'Ambos sentidos', por: ['Calle Falsa Uno', 'Calle Falsa Dos'] }], vehiculos: 'Buses de ejemplo', emisor: 'Entidad de ejemplo', fecha: '2026-12-28', fuentes: ['f'], ...mas });
const DOC = {
  demo: true, revisado: '2026-12-29', leida: AHORA, mapaOficial: 'https://x.pe/mapa', cobertura: { 15: '2026-12-29', 20: '2026-12-29' }, faltan: { 20: 'Falta un plano inventado.' }, fuentes: { f: { medio: 'Diario de ejemplo', fecha: '2026-12-28', url: 'https://x.pe/nota' } },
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
  assert.match(dice(LISTO, '21'), /Sin datos de desvíos en este departamento\./);
  assert.match(dice(LISTO, '15', ['alterna']), /Ninguna ruta de los tipos elegidos al 29 dic\. Puede haber otras: pregunte antes de viajar/);
  assert.match(dice({ doc: null, falla: true }, ''), /no cargó; se vuelve a pedir/);
  assert.match(dice({ doc: null, falla: false }, ''), /Cargando las rutas/);
});

test('si se buscó y no hay, se dice qué quedó sin leer y se ofrecen las vías cerradas', () => {
  const d = rutasDe(LISTO, [], TODOS, '20'), h = listaDesvios({ desvios: d }, AHORA);
  assert.match(texto(h), /al 29 dic\. Puede haber otras: pregunte antes de viajar\. Falta un plano inventado\. Ver 1 vía cerrada/);
  assert.match(h.toString(), /data-cierres="20"/);
  assert.deepEqual(['24', '15'].map((x) => rutasDe(LISTO, [], TODOS, x).cierres.length), [1, 0], 'el que deja aislado a otro departamento también sale ahí');
  const t = texto(tablaCierres(d, '20', AHORA));
  for (const trozo of ['Puente Caído Inventado', 'Vía Falsa, km 1', 'Cerrado', 'No se encontró', 'Pregunte antes de viajar']) assert.ok(t.includes(trozo), trozo);
  assert.match(tablaCierres(d, '20', AHORA + 5 * 864e5).toString(), /tb-atrasado">Cerrado el 29 dic; puede haber cambiado/, 'con el color de lo atrasado, y sin que parezca abierto');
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
  for (const trozo of ['Puente Inventado', 'Al sur: Calle Falsa Uno y otras', 'Pregunte si su vehículo puede pasar', 'Entidad de ejemplo', '28 dic', 'Diario de ejemplo, 28/12/2026', 'Solo si se cierra']) assert.ok(t.includes(trozo), trozo);
  assert.match(detalleRuta(r, DOC, AHORA).toString(), /data-plano="x"/);
  assert.match(texto(detalleRuta(delMtc(filas(tramo({})))[0], null, AHORA)), /Reporte del MTC .*Puede haber otro cierre en esta ruta: pregunte antes de ir/);
});

test('lo que viene de un documento no entra como HTML ni como un enlace raro', () => {
  const malo = { ...DOC, fuentes: { f: { medio: '<b>x', fecha: '2026-12-28', url: 'javascript:alert(1)' } } }, h = detalleRuta(inventada({ lugar: '<img src=x>' }), malo, AHORA).toString();
  assert.doesNotMatch(h, /<img|<b>x|javascript:/);
});

test('la tabla de una marca trae solo las de su punto, y la de un departamento, todas', () => {
  const d = rutasDe(LISTO, [], TODOS), cuantas = (codigo) => tablaRutas(d, codigo, AHORA).toString().split('data-ruta=').length - 1;
  assert.deepEqual([cuantas('1501'), cuantas('150101'), cuantas('15'), cuantas('')], [2, 1, 3, 4]);
});

/** La lista como la recibe la página, con el reloj y la red de mentira. ``dicho``: lo que quedó en la consola. */
function recibe(responde) {
  const caso = { hora: AHORA, veces: 0, dicho: [] };
  caso.a = desvios({ avisa() {}, pide: async () => { caso.veces += 1; return responde(caso.veces); }, hora: () => caso.hora, registra: (x) => caso.dicho.push(x) });
  return caso;
}
const falla = (motivo) => { throw new Error(motivo); };

test('la lista se pide al encender, otra vez si falló y otra a la media hora: un televisor pasa días sin recargar', async () => {
  const c = recibe((n) => (n === 1 ? falla('HTTP 503') : DOC));
  await c.a.trae();
  assert.deepEqual([c.a.doc, c.a.falla, c.veces], [null, true, 1]);
  await c.a.trae(); await c.a.trae();
  assert.deepEqual([c.a.doc.rutas.length, c.a.falla, c.veces], [4, false, 2]);
  c.hora += RELEE - 1;
  await c.a.trae();
  assert.equal(c.veces, 2);
  c.hora += 1;
  await c.a.trae();
  assert.deepEqual([c.veces, c.a.doc.leida], [3, AHORA + RELEE]);
});

test('si la lista nueva no llega queda la última, se dice de qué hora es y la consola guarda el motivo una sola vez', async () => {
  const c = recibe((n) => (n === 1 ? DOC : falla('HTTP 503')));
  await c.a.trae();
  c.hora += RELEE;
  await c.a.trae(); await c.a.trae();
  assert.deepEqual([c.a.doc.rutas.length, c.a.falla, c.veces], [4, true, 3], 'no espera otra media hora');
  assert.deepEqual(c.dicho, ['Desvíos: HTTP 503']);
  assert.match(texto(listaDesvios({ desvios: rutasDe(c.a, [], TODOS) }, c.hora)), /No se pudo volver a leer: es la copia de 10:00\./);
});

test('una red que no contesta se corta y se vuelve a pedir, y no se queda en «Cargando» para siempre', async () => {
  const antes = globalThis.fetch;
  let senal;
  globalThis.fetch = (url, { signal } = {}) => { senal = signal; return Promise.reject(new DOMException('se acabó el plazo', 'TimeoutError')); };
  try {
    const a = desvios({ avisa() {}, registra() {} });
    await a.trae();
    assert.ok(senal instanceof AbortSignal);
    assert.equal(a.falla, true);
  } finally { globalThis.fetch = antes; }
});

test('una lista a la que le falta una parte cuenta como que no cargó, y la consola nombra todas las que faltan', async () => {
  for (const [mala, dice] of [[null, /no es un documento/], [[], /no es un documento/], [{ rutas: [null] }, /cierres: .*cobertura: .*fuentes: .*revisado: /], [{ ...DOC, rutas: [] }, /rutas: tiene que ser una lista con al menos una/], [{ ...DOC, cierres: undefined }, /cierres: /], [{ ...DOC, cobertura: [] }, /cobertura: /],
    [{ ...DOC, fuentes: undefined }, /fuentes: /], [{ ...DOC, revisado: '30/12/2026' }, /revisado: .*30\/12\/2026/], [{ ...DOC, rutas: [inventada({ tipo: 'otro' })] }, /Ninguna de sus 1 rutas .*tipo: .*"otro"/]]) {
    const c = recibe(() => mala);
    await c.a.trae();
    assert.deepEqual([c.a.doc, c.a.falla, c.dicho.length], [null, true, 1]);
    assert.match(c.dicho[0], dice);
  }
});

test('una ruta que no se entiende se aparta con su nombre y su motivo, y las demás siguen', async () => {
  const c = recibe(() => ({ ...DOC, rutas: [...DOC.rutas, inventada({ id: 'm', lugar: 'Puente Mal Escrito', estado: 'Indicada', fecha: '2027-12-28' }), null], cierres: [{ ...DOC.cierres[0], estado: 'abierto' }] }));
  await c.a.trae();
  assert.deepEqual([c.a.doc.rutas.length, c.a.doc.cierres.length, c.a.doc.malas.map((m) => m.nombre)], [4, 0, ['Puente Mal Escrito', 'ruta número 6', 'Puente Caído Inventado']]);
  assert.match(c.dicho[0], /Puente Mal Escrito \(ruta\)\. estado: tiene que ser un estado conocido y trae "Indicada"\. fecha: .*"2027-12-28"/, 'todos sus motivos de una vez');
  const dice = (donde) => texto(listaDesvios({ desvios: rutasDe(c.a, [], TODOS, donde) }, AHORA));
  assert.match(dice(''), /3 registros no se pudieron leer y no salen: Puente Mal Escrito; ruta número 6; Puente Caído Inventado\./);
  assert.match(dice('15'), /2 registros no se pudieron leer y no salen: Puente Mal Escrito; ruta número 6\./, 'el que no dice su lugar sale en todos');
});

/** Cada campo de una ruta y de un cierre, cambiado por cada cosa que podría llegar en su sitio. Ninguna debe detener el Tablero ni salir como buena sin que se diga. */
const RAROS = [undefined, null, '', ' ', 0, 7, true, 'otra cosa', '2099-01-01', '2026-02-30', [], [null], [[]], {}, { por: 'x' }];
/** Lo único de esa lista que cada campo admite. Lo demás aparta el registro. */
const FRASES = ['otra cosa', '2099-01-01', '2026-02-30'], VACIAS = [undefined, null, '', ' '];
const ADMITE = {
  id: FRASES, lugar: FRASES, porque: FRASES, emisor: FRASES, dice: FRASES, aviso: FRASES, ojo: FRASES, vehiculos: [...VACIAS, ...FRASES], nota: [...VACIAS, ...FRASES], via: [...VACIAS, ...FRASES],
  pasa: [undefined, null, []], oficial: [undefined, null, true], confirmada: [undefined, null], algoNuevo: RAROS, tipo: [], estado: [], codigo: [], fecha: [], fuentes: [], sentidos: [],
};
test('ningún campo cambiado por cualquier cosa detiene la página, y si no se entiende se dice', async () => {
  const entera = inventada({ id: 'e', confirmada: '2026-12-29', pasa: ['12'], oficial: true, aviso: 'Corte', ojo: 'Un corte.', nota: 'Nota.', algoNuevo: 1 });
  let probados = 0;
  for (const [parte, base] of [['rutas', entera], ['cierres', DOC.cierres[0]]]) for (const campo of Object.keys(base)) for (const raro of RAROS) {
    const x = { ...base, [campo]: raro }, c = recibe(() => ({ ...DOC, [parte]: [...DOC[parte], x] })), que = `${parte}.${campo} = ${JSON.stringify(raro)}`;
    await c.a.trae();
    const ve = (donde) => { const d = { ...rutasDe(c.a, [], TODOS, donde), verCierres: true }; return [listaDesvios({ desvios: d }, AHORA), dibujaDesvios({ puntos: puntosDe(d, PAIS), donde, ancho: 60, lineas: d.lineas, cruces: crucesDe(d, PAIS) }, AHORA), tablaRutas(d, donde, AHORA), tablaCierres(d, donde, AHORA), ...d.vistas.map((r) => detalleRuta(r, c.a.doc, AHORA))].join(''); };
    let sale;
    assert.doesNotThrow(() => { sale = ve('') + ve('15') + ve('20'); }, que);
    const buena = c.a.doc[parte].includes(x);
    assert.doesNotMatch(sale, /undefined|NaN|\[object/, que);
    assert.equal(buena, !c.a.doc.malas.length, `${que}: se fue sin que se diga`);
    assert.equal(buena, ADMITE[campo].some((v) => JSON.stringify(v) === JSON.stringify(raro)), que);
    probados += 1;
  }
  assert.ok(probados > 300, String(probados));
});

test('lo que casi está bien tampoco pasa: el motivo nombra el campo', async () => {
  const paso = (mas) => ({ sentidos: [{ hacia: 'Ambos sentidos', por: ['Calle Falsa Uno'], ...mas }] });
  const CASI = [['id', { id: 'x' }], ['codigo', { codigo: '990101' }], ['codigo', { codigo: '15010' }], ['pasa', { pasa: ['12', '99'] }], ['rodea', { rodea: ['04'] }], ['rodea', { rodea: [] }], ['rodea', { rodea: '040206' }], ['confirmada', { confirmada: '2026-12-27' }], ['confirmada', { confirmada: '2026-12-30' }],
    ['fecha', { fecha: '2026-12-30' }], ['sentidos', paso({ hacia: '' })], ['sentidos', paso({ por: ['Calle Falsa Uno', ''] })], ['sentidos', paso({ por: [] })], ['fuentes', { fuentes: ['f', 'nadie'] }], ['fuentes', { fuentes: ['http'] }], ['fuentes', { fuentes: ['sindia'] }], ['aviso', { ojo: 'Un corte.' }]];
  const fuentes = { ...DOC.fuentes, http: { ...DOC.fuentes.f, url: 'http://x.pe/nota' }, sindia: { ...DOC.fuentes.f, fecha: '28/12/2026' } };
  for (const [campo, mas] of CASI) {
    const c = recibe(() => ({ ...DOC, fuentes, rutas: [...DOC.rutas, inventada({ id: 'casi', ...mas })] }));
    await c.a.trae();
    assert.deepEqual(c.a.doc.malas.map((m) => m.motivos.map((x) => x.split(':')[0])), [[campo]], JSON.stringify(mas));
  }
});

test('«Indicada» a secas solo lo dice lo que se vio hoy; ayer lleva su día, y un cierre viejo nunca parece abierto', () => {
  const dice = (mas) => comoEsta(inventada(mas), AHORA).palabra;
  assert.deepEqual(['2026-12-30', '2026-12-29', '2026-12-26'].map((fecha) => dice({ estado: 'indicada', fecha })), ['Indicada', 'Indicada el 29 dic; falta confirmar hoy', 'Puede haber cambiado']);
  assert.deepEqual(['2026-12-30', '2026-12-29', '2026-12-26'].map((fecha) => dice({ estado: 'cerrado', fecha })), ['Cerrado', 'Cerrado el 29 dic; falta confirmar hoy', 'Cerrado el 26 dic; puede haber cambiado']);
  assert.equal(dice({ fecha: '2026-12-20' }), 'Solo si se cierra', 'un plan no se confirma cada día');
  assert.match(detalleRuta(inventada({ estado: 'indicada', fecha: '2026-12-29' }), DOC, AHORA).toString(), /tb-atrasado">Indicada el 29 dic; falta confirmar hoy/);
  const medianoche = Date.parse('2026-12-31T05:00:00Z');
  assert.deepEqual([medianoche - 1, medianoche].map((t) => comoEsta(inventada({ estado: 'indicada', fecha: '2026-12-30' }), t).hoy), [true, false], 'cambia a la medianoche de Lima');
});

test('un día que no llegó o no se entiende, o un estado nuevo, no cuentan como recientes', () => {
  for (const mas of [{ fecha: '2027-12-30' }, { fecha: '' }, { fecha: '30/12/2026' }, { fecha: '2026-12-30', estado: 'habilitada' }]) assert.deepEqual(comoEsta(inventada({ estado: 'indicada', ...mas }), AHORA), { clave: 'vieja', palabra: 'Puede haber cambiado', hoy: false });
});

test('la lista dice cuándo se revisó, y a los cuatro días sin nadie que la revise pide preguntar antes', () => {
  const dice = (revisado) => texto(listaDesvios({ desvios: rutasDe({ doc: { ...DOC, revisado }, falla: false }, [], TODOS) }, AHORA));
  assert.match(dice('2026-12-27'), /Rutas inventadas, de ejemplo\. Lista revisada el 27 dic\./);
  assert.match(dice('2026-12-26'), /Esta lista es del 26 dic y puede haber cambiado\. Pregunte antes de salir\./);
  assert.equal(sinRevisar({ revisado: '2027-06-01' }, AHORA), true, 'una revisión del futuro no se cree');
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
test('lo publicado se lee entero: si algo falla, aquí salen todos los motivos', async () => {
  const c = recibe(() => publicada());
  await c.a.trae();
  assert.equal(c.dicho.join('\n'), '');
  assert.deepEqual(c.a.doc.malas, []);
});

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

test('lo publicado: ningún texto cuenta qué no pudo leer el proyecto', () => {
  const { faltan, rutas, cierres } = publicada(), notas = Object.values(lee('public/assets/capas/desvios/trazos.json').carretera).map((t) => t.nota);
  const textos = [...Object.values(faltan), ...notas, ...[...rutas, ...cierres].flatMap((x) => [x.lugar, x.porque, x.vehiculos, x.emisor, x.aviso, x.ojo, x.nota, x.dice])].filter(Boolean);
  assert.ok(textos.length > 100);
  assert.deepEqual(textos.filter((x) => /no se (pud[oi]|encontr|ubic|sabe|public)|no encontramos|deducción|deduj|(fuente|nota|prensa) no |no lo dice|nadie confirm|listas? de Sutran|según Sutran|pendiente|por revisar/i.test(x)), []);
});

test('lo publicado no presenta como abierto lo que nadie confirmó', () => {
  const doc = publicada(), de = (id) => doc.rutas.find((r) => r.id === id);
  assert.deepEqual([de('piu-01').estado, de('aqp-02').estado, de('uca-01').estado], ['duda', 'abriendo', 'pasada']);
  for (const id of ['pun-01', 'pun-02', 'tac-02', 'lam-01']) assert.equal(de(id).estado, 'limitada', `${id}: no es un paso libre`);
  for (const id of ['caj-01', 'caj-02', 'huc-01', 'sma-01', 'lam-02', 'lib-01']) assert.equal(de(id).estado, 'duda', `${id}: nadie lo confirmó estos días`);
  assert.match(de('pun-02').aviso, /Cortada/);
  for (const id of ['moq-01', 'tac-01', 'pun-02']) assert.match(de(id).ojo, /puede (estar|pasar)/, `${id}: que el punto está en la ruta es probable, no seguro`);
  assert.match(de('aqp-01').ojo, /km 440\+600.*Nasca.*Toraya.*Lucanas.*pueden seguir: pregunte antes de ir/);
  assert.match(de('aqp-01').aviso, /^Puede tener/, 'nadie dijo que se levantaron');
  for (const id of ['cen-01', 'cen-02']) assert.match(de(id).ojo, /Huayllay.*Puede seguir así: pregunte antes de ir/, id);
  for (const id of ['piu-01', 'piu-02']) assert.match(de(id).ojo, /pueden? estar cerrados?\. Confirme antes de ir/, id);
  for (const id of ['piu-01', 'aqp-01', 'aqp-02', 'pun-02', 'moq-01', 'tac-01', 'cen-01', 'cen-02', 'cen-05', 'atu-gambetta-panamericana']) assert.ok(de(id).ojo, `${id}: sin su advertencia`);
  for (const id of ['cen-01', 'cen-02', 'cen-03', 'cen-04', 'cen-05']) assert.equal(de(id).estado, 'previsto', `${id}: la vía principal reabrió`);
  assert.match(de('cen-05').ojo, /PE-28A.*emergencia.*paso restringido.*antes de ir/, 'la vía de la que depende, y qué hacer');
  assert.match(de('cen-05').aviso, /restringido/, 'también para quien solo mira la lista');
  for (const f of ['infobae-1230_l', 'provias-emergencias']) assert.ok(de('cen-05').fuentes.includes(f), `cen-05: sin ${f}, su advertencia no se puede comprobar`);
  for (const id of ['pun-02', 'caj-01', 'tac-01', 'lam-02']) assert.equal(de(id).oficial, false, id);
});

test('lo publicado: los 20 puntos que la ATU dibujó están, cada uno con su mapa como fuente', () => {
  const doc = publicada(), atu = doc.rutas.filter((r) => r.fuentes.includes('atu-mapas')), de = (id) => atu.find((r) => r.id === id);
  assert.match(doc.fuentes['atu-mapas'].url, /^https:\/\/x\.com\/ATU_GobPeru\//);
  assert.equal(atu.length, 19, 'Castilla y Dos de Mayo van juntas: 19 rutas, 20 puntos');
  assert.deepEqual(de('atu-pesquero').sentidos, [{ hacia: 'De sur a norte', por: ['Av. Pachacútec', 'Av. Unión', 'Av. Salvador Allende'] }]);
});

test('si la lista nueva corrige una ruta, el mapa se vuelve a dibujar aunque sean las mismas rutas', () => {
  const sitio = { innerHTML: '', childElementCount: 1 }, rutas = { ...LISTO, trae() {} };
  const m = mapaVivo({ raiz: () => sitio, limites: { datos: { pais: PAIS, distritos: {} }, trae() {} }, avisa() {}, rutas });
  const pinta = () => { m.sigue([]); m.pinta(); return /<title>([^<]* rutas?)<\/title>/.exec(sitio.innerHTML)?.[1]; };
  m.acciones.desvios();
  assert.equal(pinta(), 'Lima: 3 rutas');
  rutas.doc = { ...DOC, leida: AHORA + RELEE, rutas: DOC.rutas.map((r) => ({ ...r, codigo: '200101', pasa: [] })) };
  assert.equal(pinta(), 'Piura: 4 rutas');
});

test('sin dato para el color, el mapa sigue ahí con los desvíos y lo dice: vienen de otra fuente', () => {
  const sitio = { innerHTML: '', childElementCount: 0 }, limites = { datos: { pais: PAIS, distritos: { 15: lee('public/assets/distritos/15.json').districts } }, trae() {} };
  const m = mapaVivo({ raiz: () => sitio, limites, avisa() {}, rutas: { ...LISTO, trae() {} } });
  const pinta = () => { const v = m.sigue([]); m.pinta(); return [sitio.innerHTML, texto(pieDesvios(v))]; };
  assert.match(pinta()[0], /Sin dato para esta capa/);
  m.acciones.desvios();
  const [pais, pie] = pinta();
  assert.match(pais, /Piura: sin dato/, 'sin color no es sin novedad');
  assert.match(pais, /<title>Lima: 3 rutas/);
  assert.match(pie, /^El mapa va sin color: No hay un dato por lugar/);
  m.acciones.depto('15');
  assert.match(pinta()[0], /data-rutas="1501"/);
});
