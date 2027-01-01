// Las vías cerradas junto a las rutas: qué cuenta como cerrado, qué ruta la rodea, y cuándo la propia ruta alterna está cortada.
// node --test python/tests/js/tablero-desvios-cortes.test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { comoEsta, crucesDe, enUso, rutasDe, TODOS } from '../../../public/assets/js/tablero/desvios.js';
import { cerradasDe, cortesDe, rutasDelCierre } from '../../../public/assets/js/tablero/desvios-cortes.js';
import { detalleRuta, dibujaDesvios, listaDesvios, tablaCierres, tablaRutas } from '../../../public/assets/js/tablero/desvios-vista.js';
import { mapaVivo } from '../../../public/assets/js/tablero/mapa-vivo.js';

globalThis.document = { baseURI: 'https://x.pe/tablero/' };
const ASSETS = new URL('../../../public/assets/', import.meta.url), lee = (f) => JSON.parse(readFileSync(new URL(f, ASSETS), 'utf8'));
const PAIS = lee('peru-map.json'), AHORA = Date.parse('2026-12-30T15:00:00Z');
const texto = (h) => h.toString().replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
const cierre = (mas) => ({ codigo: '210808', lugar: 'Punto Inventado', via: 'PE-3S, km 1', estado: 'cerrado', dice: 'Sin paso.', fecha: '2026-12-30', fuentes: ['f'], ...mas });
const ruta = (mas) => ({ id: 'r', tipo: 'alterna', estado: 'limitada', lugar: 'Vía Inventada', codigo: '210309', porque: 'Huaico', sentidos: [{ hacia: 'Al sur', por: ['Pueblo Uno', 'Pueblo Dos'] }], emisor: 'Entidad', fecha: '2026-12-30', fuentes: ['f'], ...mas });
const TRAZOS = { carretera: { r: { d: 'M1 1l2 2', pasa: { 210808: ['PE-3S'], 210801: ['PE-3S', 'PU-100'] } } } };
const FUENTES = { f: { medio: 'Diario de ejemplo', fecha: '2026-12-30', url: 'https://x.pe/n' } };
const doc = (mas) => ({ revisado: '2026-12-30', cobertura: {}, fuentes: FUENTES, rutas: [ruta({})], cierres: [cierre({})], ...mas });
const tramo = (mas) => ({ id: 'tramo:1', familia: 'tramo', ambito: { nivel: 'distrito', codigo: '210801', nombre: 'Ayaviri (Puno)' }, estado: 'vigente', datosHasta: '2026-12-29T05:00:00Z', nombre: 'PE-3S, km 1+000 a 2+000, cerrada por huaico. Tramo: A - B', ...mas });
const filas = (...lista) => [{ id: 'transporte', lista: [{ id: 'vias:PE', familia: 'vias', ambito: { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' }, estado: 'vigente', datosHasta: '2026-12-30T05:00:00Z', enlace: 'https://x.pe/r.xlsx' }, ...lista] }];

test('lo cerrado sale del reporte del MTC, de la lista y de las rutas en uso, sin repetir un lugar', () => {
  const de = (rutas, cierres = [], f = []) => cerradasDe(f, { rutas, cierres }).map((c) => [c.codigo, c.estado]);
  assert.deepEqual(de([ruta({ estado: 'indicada' }), ruta({ id: 'p', codigo: '150101', estado: 'previsto' }), ruta({ id: 'd', codigo: '150102', estado: 'duda' })]), [['210309', 'cerrado']], 'un plan no es un cierre');
  assert.deepEqual(de([ruta({})], [cierre({ codigo: '210309' })]), [['210309', 'cerrado']]);
  assert.deepEqual(de([], [], filas(tramo({}), tramo({ id: 'tramo:2', familia: 'via-limitada', nombre: 'PE-3S, km 9, paso restringido por derrumbe' }))), [['210801', 'cerrado'], ['210801', 'restringido']]);
  const [m] = cerradasDe(filas(tramo({ estado: 'atrasado' })), null);
  assert.deepEqual([m.fecha, m.tarde, m.enlace, m.via], ['2026-12-30', true, 'https://x.pe/r.xlsx', 'PE-3S, km 1+000 a 2+000']);
  for (const datosHasta of ['ayer', undefined, null, '']) {
    const roto = filas(tramo({ nombre: `${tramo({}).nombre}. Ruta alterna: Pueblo A - Pueblo B` })).map((f) => ({ ...f, lista: f.lista.map((i) => ({ ...i, datosHasta })) }));
    const d = rutasDe({ doc: doc(), falla: false }, roto, TODOS), r = d.todas.find((x) => x.delDia);
    assert.equal(comoEsta(r, AHORA).hoy, false, 'sin su día no cuenta como reciente');
    assert.match(texto(detalleRuta(r, d.doc, AHORA)), /La fuente no dice el día/);
    assert.match(texto(tablaCierres(d, '', AHORA)), /Ayaviri/);
  }
  assert.deepEqual([cerradasDe(null, null), cerradasDe([], undefined)], [[], []]);
});

test('una ruta alterna está cortada si el cierre es de su misma vía; si el cierre no dice cuál, puede ser; si dice otra, no', () => {
  const de = (mas, r = ruta({}), t = TRAZOS) => cortesDe(r, t, [cierre(mas)]).map((c) => c.segura);
  assert.deepEqual(de({}), [true]);
  assert.deepEqual(de({ via: 'Vía sin código' }), [false]);
  assert.deepEqual(de({ via: '' }), [false]);
  assert.deepEqual(de({ via: 'PE-34B, km 9' }), []);
  assert.deepEqual(de({ codigo: '210901' }), [], 'otro distrito');
  assert.deepEqual(de({ codigo: '2108' }), [true], 'un cierre que solo dice la provincia');
  const mixta = { carretera: { r: { pasa: { 210808: [], 210801: ['PE-3S'] } } } };
  assert.deepEqual(de({ codigo: '2108', via: 'PE-34B, km 9' }, ruta({}), mixta), [false], 'un distrito de la provincia no trae el código: no se puede descartar');
  assert.deepEqual(de({ codigo: '2108', via: 'Panamericana Norte' }, ruta({}), mixta), [false], 'tampoco si el cierre da el nombre');
  assert.deepEqual(de({ codigo: '210801', via: 'PE-34B, km 9' }, ruta({}), mixta), [], 'en el distrito que sí lo trae, es otra vía');
  assert.deepEqual(de({ codigo: '21' }, ruta({ codigo: '150101' })), [], 'el departamento es muy grande para saberlo');
  assert.deepEqual(de({ codigo: '210801' }, ruta({ codigo: '210801' })), [], 'es el cierre que la ruta rodea');
  assert.deepEqual(de({}, ruta({ id: 'sin-linea' })), [], 'sin línea no se sabe por dónde pasa');
  assert.deepEqual(de({}, ruta({}), null), []);
  const sur = { carretera: { r: { pasa: { 110101: ['PE-1SE'] } } } };
  assert.deepEqual([de({ codigo: '110101', via: 'Panamericana Sur' }, ruta({}), sur), de({ codigo: '110101', via: 'Panamericana Norte' }, ruta({}), sur)], [[true], []]);
});

test('el corte se dice en la ventana, junto al nombre y en la línea del mapa', () => {
  const d = rutasDe({ doc: doc(), falla: false }, [], TODOS, '', TRAZOS), [r] = d.vistas, t = texto(detalleRuta(r, d.doc, AHORA));
  assert.match(t, /Esta ruta también tiene un cierre: Punto Inventado, PE-3S, km 1\. Cerrado\. Sin paso\./);
  assert.ok(t.indexOf('también tiene un cierre') < t.indexOf('Por dónde ir'));
  assert.match(texto(listaDesvios({ desvios: { ...rutasDe({ doc: doc(), falla: false }, [], TODOS, '21', TRAZOS), verCierres: true } }, AHORA)), /Vía Inventada .*Esta ruta también tiene un cierre/);
  assert.match(dibujaDesvios({ puntos: [], donde: '', ancho: 500, lineas: d.lineas }, AHORA).toString(), /tb-carretera tb-cortada/);
  const quiza = rutasDe({ doc: doc({ cierres: [cierre({ via: '' })] }), falla: false }, [], TODOS, '', TRAZOS), [q] = quiza.vistas;
  assert.match(texto(detalleRuta(q, quiza.doc, AHORA)), /Hay un cierre en un distrito por donde pasa esta ruta: .* La fuente no dice si es la misma vía/);
  assert.doesNotMatch(dibujaDesvios({ puntos: [], donde: '', ancho: 500, lineas: quiza.lineas }, AHORA).toString(), /tb-cortada/);
});

test('una ruta vista ayer ya no va como en uso', () => {
  const de = (mas) => enUso(ruta(mas), AHORA);
  assert.deepEqual([de({}), de({ estado: 'indicada' }), de({ fecha: '2026-12-29' }), de({ estado: 'previsto' }), de({ estado: 'duda' }), de({ tarde: true })], [true, true, false, false, false, false]);
});

test('cada cierre lleva a la ruta que lo rodea, y el que no tiene lo dice', () => {
  const d = rutasDe({ doc: doc({ cierres: [cierre({}), cierre({ codigo: '210309', lugar: 'El que se rodea' })] }), falla: false }, filas(tramo({ nombre: 'PE-3S, km 1+000 a 2+000, cerrada por huaico. Tramo: A - B. Ruta alterna: Pueblo A - Pueblo B' })), TODOS);
  const filasDe = tablaCierres(d, '', AHORA).toString().split('<tr>').slice(2);
  assert.match(filasDe[0], /data-ruta="mtc:tramo:1"[^>]*>Ruta alterna: Pueblo A → Pueblo B/);
  assert.match(filasDe[1], /Punto Inventado.*No se encontró/s);
  assert.match(filasDe[2], /El que se rodea.*data-ruta="r"/s);
  assert.deepEqual(rutasDelCierre(cierre({ codigo: '15' }), [ruta({ codigo: '150101' })]), [], 'un cierre de todo un departamento no se empareja');
  assert.equal(rutasDelCierre(cierre({ id: 'r', codigo: '21' }), [ruta({ codigo: '21' })]).length, 1, 'salvo con la ruta que vino en el mismo registro');
  const larga = ruta({ rodea: ['210801', '2107'] });
  assert.deepEqual(['210309', '210801', '210702', '210808', '21'].map((codigo) => rutasDelCierre(cierre({ codigo }), [larga]).length), [1, 1, 1, 0, 0], 'un corte largo toca varios distritos');
  assert.deepEqual([ruta({}), larga].map((r) => cortesDe(r, TRAZOS, [cierre({ codigo: '210801' })]).length), [1, 0], 'el corte que la ruta rodea no es un corte de la ruta');
});

test('cada cierre de la Panamericana entre Atico y Ocoña lleva a la ruta por Cusco', () => {
  const { rutas } = lee('capas/desvios.json');
  for (const codigo of ['040303', '040206']) assert.ok(rutasDelCierre(cierre({ codigo }), rutas).some((r) => r.id === 'aqp-01'), codigo);
});

test('la cruz va en su distrito; si ahí hay una marca de ruta, a su lado, y la capa se prende y apaga sola', () => {
  const d = rutasDe({ doc: doc(), falla: false }, [], TODOS, '21', TRAZOS), cruces = crucesDe(d, PAIS), xy = PAIS.points[210808];
  assert.deepEqual(cruces.map((c) => c.codigo).sort(), ['210309', '210808']);
  const cx = (puntos) => Number(/data-cierres="210808".*?cx="([\d.]+)"/.exec(dibujaDesvios({ puntos, donde: '21', ancho: 100, cruces }, AHORA).toString())[1]);
  assert.equal(cx([]), xy[0]);
  assert.ok(cx([{ codigo: '210808', rutas: [ruta({})], xy }]) > xy[0] + 3);
  const m = mapaVivo({ raiz: () => null, limites: { datos: { pais: PAIS, distritos: {} }, trae() {} }, avisa() {}, rutas: { doc: doc(), falla: false, trae() {} } });
  m.sigue([]);
  m.acciones.desvios();
  assert.deepEqual([m.sigue([]).desvios.verCierres, m.sigue([]).desvios.vistas.length], [true, 1]);
  m.acciones.vercierres();
  assert.deepEqual([m.sigue([]).desvios.verCierres, m.sigue([]).desvios.vistas.length], [false, 1], 'las rutas siguen');
});

test('la cruz va en el punto que da el MTC; sin uno que sirva, en el centro de su distrito y dicho así', () => {
  const en = (punto) => tramo({ ambito: { nivel: 'distrito', codigo: '210801', nombre: 'Ayaviri (Puno)', punto } });
  const de = (...puntos) => crucesDe(rutasDe({ doc: doc({ rutas: [], cierres: [] }), falla: false }, filas(...puntos.map((p, k) => ({ ...en(p), id: `tramo:${k}` }))), TODOS, '21'), PAIS, 2);
  const [una] = de([-14.88, -70.59]), centro = PAIS.points[210801];
  assert.deepEqual([una.exacto, una.xy.map((v) => Math.round(v * 10) / 10)], [true, [428.4, 597.2]], '(-70.59 + 81.45) × 40 × cos 9,5° y (0.05 + 14.88) × 40');
  for (const malo of [undefined, null, [], [-14.88], ['-14.88', '-70.59'], [null, null], [-70.59, -14.88], [40.4, -3.7], 'x']) assert.deepEqual(de(malo).map((c) => [c.exacto, c.xy]), [[false, centro]], JSON.stringify(malo));
  assert.deepEqual(de([-14.88, -70.59], [-14.881, -70.591], [-14.7, -70.5], undefined).map((c) => [c.exacto, c.suyos.length]), [[false, 1], [true, 2], [true, 1]], 'dos pegadas son una cruz; la que no tiene punto no se junta con ellas y va debajo');
  const enElCentro = [PAIS.lonLat.lat1 - centro[1] / PAIS.lonLat.k, PAIS.lonLat.lon0 + centro[0] / PAIS.lonLat.k / PAIS.lonLat.cos];
  assert.deepEqual(de(enElCentro, undefined).map((c) => c.exacto), [false, true], 'aunque caiga en el centro: juntas, una de las dos diría algo falso');
  const dice = (p) => dibujaDesvios({ puntos: [], donde: '21', ancho: 80, cruces: de(p) }, AHORA).toString();
  assert.doesNotMatch(dice([-14.88, -70.59]), /tb-aro|En el centro/);
  assert.match(dice(undefined), /En el centro de su distrito o provincia<\/title><circle class="tb-toca tb-aro"/);
  const tabla = texto(tablaCierres(rutasDe({ doc: doc({ cierres: [] }), falla: false }, filas(en([-14.88, -70.59]), { ...en(), id: 'tramo:2' }), TODOS), '21', AHORA));
  assert.equal(tabla.split('Sin punto exacto').length - 1, 2, 'la de Ayaviri sin punto y la de la ruta, que tampoco lo trae');
});

test('si el MTC corrige el punto, el mapa se dibuja de nuevo', () => {
  let trazo = '', veces = 0;
  const sitio = { childElementCount: 1, set innerHTML(x) { trazo = x; veces += 1; }, get innerHTML() { return trazo; } };
  const m = mapaVivo({ raiz: () => sitio, limites: { datos: { pais: PAIS, distritos: {} }, trae() {} }, avisa() {}, rutas: { doc: doc(), falla: false, trae() {} } });
  const con = (punto) => { m.sigue(filas(tramo({ ambito: { nivel: 'distrito', codigo: '210801', nombre: 'Ayaviri (Puno)', punto } }))); m.pinta(); return veces; };
  m.sigue([]);
  m.acciones.desvios();
  const antes = con([-14.88, -70.59]);
  assert.equal(con([-14.88, -70.59]), antes, 'con lo mismo no se vuelve a dibujar');
  assert.equal(con([-14.7, -70.5]), antes + 1);
});

test('lo publicado: la ruta de camiones a Juliaca se sabe cortada en Santa Rosa, y ninguna otra sin motivo', () => {
  const d = rutasDe({ doc: lee('capas/desvios.json'), falla: false }, [], TODOS, '', lee('capas/desvios/trazos.json'));
  assert.deepEqual(d.todas.filter((r) => r.cortes.length).map((r) => [r.id, r.cortes.map((c) => c.lugar)]), [['pun-02', ['Santa Rosa, Melgar']]]);
});

test('la misma vía escrita de otra manera es la misma, y la que no se puede descartar se avisa', () => {
  const con = (pasa) => ({ carretera: { r: { pasa: { 210808: pasa } } } }), de = (via, pasa) => cortesDe(ruta({}), con(pasa), [cierre({ via })]).map((c) => c.segura);
  for (const via of ['PE-03S, km 1', 'PE 3S', 'pe-3s']) assert.deepEqual(de(via, ['PE-3S']), [true], via);
  for (const v of ['PE-30A', 'PE-30C', 'PE-34B', 'PE-36A']) assert.deepEqual(de('Interoceánica Sur, km 1', [v]), [true], v);
  assert.deepEqual([de('Carretera Central, km 1', ['PE-3N']), de('Carretera Central', ['PE-3S']), de('Carretera Central', ['PE-20A'])], [[true], [true], []]);
  assert.deepEqual(de('PE-3S', ['PE-3SG']), [false], 'PE-3SG es otra carretera que sale de ahí: puede ser, no es seguro');
  assert.deepEqual(de('PE-3S', []), [false], 'la línea no trae el código de su vía');
  assert.deepEqual(de('PE-28A', ['PE-3S']), []);
});

test('con los trazos publicados, un cierre del MTC en la Interoceánica corta las rutas que la usan', () => {
  const t = lee('capas/desvios/trazos.json'), doc_ = lee('capas/desvios.json'), en = (codigo) => rutasDe({ doc: doc_, falla: false }, filas(tramo({ ambito: { nivel: 'distrito', codigo, nombre: 'Punto (Demo)' }, nombre: 'Corredor Vial Interoceánico Sur, km 1+000 a 2+000, cerrada por huaico. Tramo: A - B' })), TODOS, '', t);
  const corta = (codigo, id) => en(codigo).todas.find((r) => r.id === id).cortes.filter((c) => c.delDia).map((c) => c.segura);
  assert.deepEqual([corta('030401', 'aqp-01'), corta('170104', 'pun-02'), corta('170104', 'aqp-01')], [[true], [true], []]);
});

test('una ruta alterna que no se comparó lo dice, y la que está cortada lo dice en las tres listas', () => {
  const de = (t, f, mas) => { const d = rutasDe({ doc: doc({ rutas: [ruta(mas)] }), falla: false }, f, TODOS, '', t); return texto(detalleRuta(d.todas.at(-1), d.doc, AHORA)); };
  assert.match(de(null, filas()), /El recorrido de esta ruta no ha cargado/);
  assert.match(de({ carretera: {} }, filas()), /No tenemos el recorrido exacto/);
  assert.match(de(TRAZOS, []), /El reporte de vías del MTC no llegó/);
  const sucio = filas(); sucio[0].lista[0].estado = 'atrasado';
  assert.match(de(TRAZOS, sucio), /El reporte de vías del MTC no llegó/, 'uno de otro día no es el de hoy');
  assert.doesNotMatch(de(TRAZOS, filas()), /no se comparó|no ha cargado|no llegó/);
  assert.doesNotMatch(de(null, [], { tipo: 'desvio' }), /no ha cargado/, 'un desvío de ciudad no es una carretera');
  const d = rutasDe({ doc: doc({ cierres: [cierre({}), cierre({ codigo: '210309', lugar: 'El que se rodea' })] }), falla: false }, filas(), TODOS, '', TRAZOS);
  assert.match(texto(tablaCierres(d, '', AHORA)), /Ruta alterna: Pueblo Uno → Pueblo Dos Esta ruta también tiene un cierre/);
  assert.match(texto(tablaRutas(d, '', AHORA)), /Esta ruta también tiene un cierre/);
});
