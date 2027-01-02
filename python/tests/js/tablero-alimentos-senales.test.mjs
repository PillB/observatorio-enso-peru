// Qué más pasa donde sube un alimento, sin navegador: node --test python/tests/js/tablero-alimentos-senales.test.mjs
// Los casos están escritos a mano; ninguno sale del cálculo que se prueba.
import assert from 'node:assert/strict';
import test from 'node:test';

const JS = new URL('../../../public/assets/js/tablero/publico/', import.meta.url);
const { cosechaDe, enDepto, enMapa, enSuDepto, frenteAlResto, leeSenales, leyendaSenales } = await import(new URL('alimentos-senales.js', JS));
const AHORA = Date.parse('2026-12-31T15:00:00Z'), HACE = (h) => new Date(AHORA - h * 36e5).toISOString();
const plano = (x) => String(x).replace(/<[^>]+>/g, ' ').replace(/\u00a0/g, ' ').replace(/\s+/g, ' ').trim();
const depto = (codigo, nombre) => ({ nivel: 'departamento', codigo, nombre }), PERU = { nivel: 'pais', codigo: 'PE', nombre: 'Perú' };
const ind = (familia, ambito, valor, mas = {}) => ({ id: `${familia}:${ambito.codigo}`, familia, dimension: 'transporte', nombre: familia, valor, unidad: 'tramos', denominador: null, nivel: null, ambito, fuente: 'mtc-vias', datosHasta: HACE(2), estado: 'vigente', motivo: null, anterior: null, enlace: null, ...mas });
const robot = (hace = 1) => ({ schema: 'tablero-publico/1', demo: false, generadoEn: HACE(hace), corte: HACE(hace), fuentes: ['mtc-vias', 'minem-emergencias', 'minem-emergencia'].map((id) => ({ id, institucion: id, clase: 'conteo', estado: 'ok', leidoEn: HACE(hace), datosHasta: HACE(hace), maxAtrasoHoras: 48, url: '' })), indicadores: [
  ind('vias', PERU, 2, { denominador: 5 }), ind('vias', depto('04', 'Arequipa'), 2, { denominador: 3 }), ind('vias', depto('20', 'Piura'), 0, { denominador: 2 }),
  ind('combustible', PERU, 1, { dimension: 'combustible', fuente: 'minem-emergencias' }), ind('emergencia-suministro', { nivel: 'departamento', codigo: '18', nombre: 'Moquegua' }, null, { dimension: 'combustible', nombre: 'Suministro de gas natural en emergencia, hasta el 5 ene', fuente: 'minem-emergencia' }),
] });
const aviso = (codigo, rank, peligro = 'huaico') => ({ id: `a${codigo}`, title: 'Aviso', hazards: [peligro], institution: 'SENAMHI', kind: 'en-curso', date: HACE(3), url: 'https://www.senamhi.gob.pe/', severity: { rank, label: 'x' }, valid: { from: HACE(2), until: HACE(-9) }, geo: { places: [{ code: codigo, name: codigo }] } });
const FUENTES = [{ id: 'senamhi-quebradas', ok: true }, { id: 'senamhi-hidrologicos', ok: true }];
const feed = (items, fuentes = FUENTES, hace = 1) => ({ generatedAt: HACE(hace), groups: [{ id: 'alertas', items, sources: fuentes }] });
const de = (leidas, codigo, cosechas) => enDepto(leidas, cosechas, codigo, null);

test('cada señal sale del dato de su fuente y solo donde pasa', () => {
  const l = leeSenales({ doc: robot(), feed: feed([aviso('20', 3), aviso('14', 2, 'inundacion'), aviso('15', 3, 'calor')]) }, AHORA);
  assert.deepEqual(['04', '20'].map((c) => de(l, c)('via').hay), [true, false], 'en Piura hay paso restringido, no cerrado');
  assert.deepEqual(['18', '04'].map((c) => de(l, c)('combustible').hay), [true, false]);
  assert.deepEqual(['20', '14', '15'].map((c) => de(l, c)('agua').hay), [true, false, false], 'el naranja se dice y no lleva ícono; el calor no es un huaico');
  assert.equal(de(l, '20')('agua').dice, 'aviso de huaicos en rojo');
  assert.equal(de(l, '14')('agua').dice, 'aviso de ríos e inundaciones en naranja');
});

test('una vía cerrada dice por qué, junto a cuántas son', () => {
  const con = robot(), tramo = (n, causa) => ({ ...ind('tramo', { nivel: 'distrito', codigo: '040101', nombre: 'Arequipa (Arequipa)' }, null, { nombre: `Panamericana Sur, km ${n}+000 a ${n}+100, cerrada por ${causa}. Tramo: Atico - Ocoña` }), id: `tramo:${n}` });
  con.indicadores.push(tramo(764, 'erosión de plataforma'), tramo(780, 'derrumbe'));
  assert.equal(de(leeSenales({ doc: con, feed: null }, AHORA), '04')('via').dice, '2 interrumpidos y 1 restringido, por derrumbe y erosión de plataforma');
});

test('lo que no se leyó, o es viejo, no se cuenta como «no pasa nada»', () => {
  assert.deepEqual(leeSenales({ doc: null, feed: null }, AHORA), {});
  assert.equal(de(leeSenales({ doc: robot(25), feed: feed([], FUENTES, 13) }, AHORA), '04')('via'), null, 'el robot lleva un día detenido');
  const sinRios = leeSenales({ doc: null, feed: feed([aviso('20', 3)], [FUENTES[0], { id: 'senamhi-hidrologicos', ok: false }]) }, AHORA);
  assert.equal(de(sinRios, '14')('agua'), null, 'sin la lista de ríos no se puede decir que no hay');
  assert.equal(de(sinRios, '20')('agua').hay, true, 'el rojo que sí llegó se muestra igual');
  assert.match(plano(enSuDepto({ doc: {}, depto: '04', senales: {}, ahora: AHORA })), /Vía nacional cerrada: s\/d MTC .*Huaico o río en rojo: s\/d SENAMHI/);
  assert.match(plano(leyendaSenales({ doc: {}, senales: sinRios }, { tipo: 'conjunto' })), /Sin dato ahora: vía cerrada, emergencia de combustible\./);
});

test('la cosecha se marca desde la mitad del cultivo: en el costo, arroz, papa y maíz; en el mapa de un alimento, solo el suyo', () => {
  const c = { Arroz: { '20': 50 }, Papa: { '03': 49.9 }, Quinua: { '03': 100 } };
  assert.deepEqual([cosechaDe(c, '20').hay, cosechaDe(c, '03').hay, cosechaDe(c, '15')], [true, false, null]);
  assert.equal(enDepto({}, c, '03', { cultivo: 'Quinua' })('cosecha').hay, true);
  assert.equal(enDepto({}, c, '20', { alimento: 'Papa' })('cosecha'), null);
});

test('en el mapa van los íconos de cada departamento, uno al lado del otro, y en el borde de abajo suben', () => {
  const pais = { width: 500, height: 100, departments: [{ code: '04', label: [100, 40] }, { code: '18', label: [200, 90] }, { code: '20', label: [50, 40] }] };
  const svg = String(enMapa(pais, leeSenales({ doc: robot(), feed: null }, AHORA), { Arroz: { '04': 90 } }, { tipo: 'conjunto' }));
  const van = [...svg.matchAll(/translate\(([\d.]+) ([\d.]+)\)"><path class="tb-senal tb-senal-(\w+)"/g)].map((m) => [m[3], +m[1], +m[2]]);
  assert.deepEqual(van, [['via', 88, 64], ['cosecha', 112, 64], ['combustible', 200, 60]]);
});

const NADA = Object.fromEntries(['via', 'combustible', 'agua'].map((id) => [id, { de: () => ({ hay: false }) }]));
test('la comparación usa la mediana de cada grupo y calla con menos de tres departamentos de un lado', () => {
  const conCosto = (l) => ({ cosechas: { Arroz: Object.fromEntries(['01', '02', '03'].map((c) => [c, 80])) }, departamentos: l.map(([codigo, cambio]) => ({ codigo, conjunto: { cambio, costo: 100, mas: 1, empuja: [], kilos: {} } })) });
  const seis = [['01', 10], ['02', 12], ['03', 30], ['04', 1], ['05', 2], ['06', 6]];
  assert.deepEqual(frenteAlResto(conCosto(seis), NADA), { con: 12, sin: 2, cuantos: 3 });
  assert.equal(frenteAlResto(conCosto(seis.slice(1)), NADA), null);
  for (const falta of ['via', 'combustible', 'agua']) {
    const sinLeer = { ...NADA, [falta]: { de: (c) => (c === '06' ? null : { hay: false }) } };
    assert.equal(frenteAlResto(conCosto(seis), sinLeer), null, `sin saber ${falta} en un departamento, no cuenta entre los que no tienen nada`);
    assert.deepEqual(frenteAlResto(conCosto([...seis, ['07', 9]]), sinLeer), { con: 12, sin: 2, cuantos: 3 });
  }
});

test('sin ningún cultivo en riesgo se da el más alto, y se dice que es solo uno', () => {
  const c = { Papa: { '20': 12, '03': 60 }, Arroz: { '20': 31, '03': 55 } };
  assert.match(cosechaDe(c, '20').dice, /^el más alto: arroz, 31/);
  assert.match(cosechaDe(c, '03').dice, /^papa, 60.*; arroz, 55/);
  assert.match(cosechaDe({ Papa: c.Papa }, '20').dice, /^papa, 12/);
});

// --- El reporte que no llega y las vías cerradas de la ficha ------------------------------------------------------------------------

/** El robot siguió leyendo, pero el último reporte del MTC es de hace ``horas``. */
function sinReporteNuevo(horas, mas = []) {
  const doc = robot(), hasta = HACE(horas), tarde = { estado: 'atrasado', motivo: 'El último reporte es el del 29/12', datosHasta: hasta };
  doc.indicadores = doc.indicadores.map((i) => (i.familia === 'vias' ? { ...i, ...tarde } : i));
  const tramo = (codigo, nombre, texto, punto) => ({ ...ind('tramo', { nivel: 'distrito', codigo, nombre, ...(punto && { punto }) }, null, { nombre: texto }), ...tarde, id: `tramo:${codigo}` });
  doc.indicadores.push(tramo('040206', 'Ocoña (Arequipa)', 'Panamericana Sur, km 736+000 a 782+000, cerrada por huaico. Tramo: Atico - Ocoña', [-16.4, -73.1]), ...mas.map((x) => tramo(...x)));
  return doc;
}
test('si el último reporte no traía ninguna vía cerrada, hoy no se sabe, y no se compara el costo con «los demás»', () => {
  const doc = sinReporteNuevo(48);
  doc.indicadores = doc.indicadores.filter((i) => i.familia !== 'tramo').map((i) => (i.familia === 'vias' ? { ...i, valor: 0 } : i));
  const senales = leeSenales({ doc, feed: null }, AHORA);
  assert.match(plano(leyendaSenales({ doc: {}, senales }, { tipo: 'conjunto' })), /Sin dato ahora: vía cerrada/);
  const seis = ['01', '02', '03', '04', '05', '20'].map((codigo) => ({ codigo, conjunto: { cambio: 5, costo: 100, mas: 1, empuja: [], kilos: {} } }));
  assert.equal(frenteAlResto({ cosechas: { Arroz: { '01': 80, '02': 80, '03': 80 } }, departamentos: seis }, { ...NADA, via: { de: () => ({ hay: false, duda: true }) } }), null);
});
const ficha = (depto, doc, rutas = null) => plano(enSuDepto({ doc: {}, depto, senales: { ...leeSenales({ doc, feed: null }, AHORA), rutas }, ahora: AHORA }));

test('sin reporte nuevo del MTC, el mapa muestra las vías del último y dice de qué día es', () => {
  const senales = leeSenales({ doc: sinReporteNuevo(48), feed: null }, AHORA), leyenda = plano(leyendaSenales({ doc: {}, senales }, { tipo: 'conjunto' }));
  assert.match(leyenda, /Vía nacional cerrada: 1, reporte del 29 dic/);
  assert.doesNotMatch(leyenda, /Sin dato ahora: vía cerrada/);
  const pais = { width: 500, height: 740, lonLat: { lon0: -81.45, lat1: 0.05, k: 40, cos: 0.986286 }, departments: [{ code: '04', label: [358, 634] }] }, svg = String(enMapa(pais, senales, {}, { tipo: 'conjunto' }));
  assert.match(svg, /translate\(329\.4 658\.0\).*Panamericana Sur, km 736\+000 a 782\+000, Ocoña: huaico/);
  assert.equal(svg.match(/tb-senal-via/g).length, 1, 'no se repite debajo del número del departamento');
});

test('lo que el último reporte no traía cerrado va «s/d» en la ficha, y no cuenta entre los que no tienen nada', () => {
  assert.match(ficha('20', sinReporteNuevo(48)), /Vía nacional cerrada: s\/d; el reporte del 29 dic no traía ninguna MTC/);
  assert.match(ficha('04', sinReporteNuevo(48)), /Vía nacional cerrada: sí; 2 interrumpidos y 1 restringido, por huaico/);
});

test('cuando el último reporte ya no vale, la leyenda dice cuál fue', () => {
  assert.match(plano(leyendaSenales({ doc: {}, senales: leeSenales({ doc: sinReporteNuevo(121), feed: null }, AHORA) }, { tipo: 'conjunto' })), /Sin dato ahora: vía cerrada \(el último reporte es el del 29\/12\)/);
});

const RUTA = { id: 'r', tipo: 'alterna', estado: 'indicada', codigo: '040303', rodea: ['040206'], sentidos: [{ hacia: 'De Lima a Arequipa', por: ['Lima', 'Cusco', 'Arequipa'] }], emisor: 'MTC', fecha: '2026-12-27', confirmada: '2026-12-30' };
test('la ficha dice qué cerró cada vía, lo cerrado entre Lima y el departamento, y por dónde ir', () => {
  const rutas = { rutas: [RUTA, { ...RUTA, id: 'p', estado: 'abriendo', emisor: 'Plan sin abrir' }, { ...RUTA, id: 'o', codigo: '200101', rodea: undefined, emisor: 'De otro lugar' }] };
  const arequipa = ficha('04', sinReporteNuevo(48), rutas), moquegua = ficha('18', sinReporteNuevo(48), rutas), ica = ficha('11', sinReporteNuevo(48), rutas);
  assert.match(arequipa, /Panamericana Sur, km 736\+000 a 782\+000 , Ocoña\. Huaico, desde/);
  assert.match(moquegua, /Entre Lima y Moquegua: Panamericana Sur cerrada en Ocoña\. Por dónde ir: De Lima a Arequipa: Lima → Cusco → Arequipa\. MTC\. Indicada el 30 dic; falta confirmar hoy/);
  assert.doesNotMatch(arequipa + moquegua, /Plan sin abrir|De otro lugar/);
  assert.doesNotMatch(arequipa, /Entre Lima/);
  const otra = [['040208', 'Otro (Arequipa)', 'PE-34A, km 20+000, cerrada por derrumbe. Tramo: Uno - Dos']];
  assert.doesNotMatch(ficha('18', sinReporteNuevo(48, otra)), /PE-34A|en Ocoña, Otro/, 'una vía que no viene de Lima no está en el camino');
  assert.doesNotMatch(ica, /Panamericana|Por dónde ir/, 'un corte más allá de Ica no está en su camino');
});

test('con muchas vías cerradas, tres a la vista y las demás plegadas', () => {
  const mas = ['040207', '040208', '040209'].map((c, k) => [c, 'Camaná (Arequipa)', `Panamericana Sur, km ${800 + k}+000, cerrada por derrumbe. Tramo: Uno - Dos`]);
  assert.match(ficha('04', sinReporteNuevo(48, mas)), /Ver la otra/);
});
