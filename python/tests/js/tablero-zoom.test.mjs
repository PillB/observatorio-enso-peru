// El mapa que se acerca: qué lugar es cada clave, hasta dónde llega un dato, qué cae en cada sitio y qué dice cada ventana.
// Los lugares salen de los archivos que sirve la página, no de unos inventados aquí.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { almacen } from '../../../public/assets/js/tablero/zoom-datos.js';
import { manzanasEn, sitiosDe, sitiosEn } from '../../../public/assets/js/tablero/zoom-dibujo.js';
import { aleja, alcance, clave, distritoDe, distritosDe, enTrazo, enVista, junta, lee, marcoDe, nivel, PAIS, pasa, porKm, regla, ubica, valorEn } from '../../../public/assets/js/tablero/zoom-niveles.js';
import { conMapa, deLista, deNumero, deVencidos } from '../../../public/assets/js/tablero/zoom-ventana.js';
import { dibujo, ficha, mandos } from '../../../public/assets/js/tablero/zoom-vista.js';

const publico = (ruta) => JSON.parse(readFileSync(new URL(`../../../public/assets/${ruta}`, import.meta.url), 'utf8'));
const pais = publico('peru-map.json'), capitales = publico('capitales.json').districts, distritos = { 20: publico('distritos/20.json').districts };
const GEO = { pais, capitales, distritos, finos: {}, rios: {}, manzanas: null, sitios: {}, faltan: new Set() };
const CASTILLA = '200104', PAITA = '200501';
const capa = (mas = {}) => ({ id: 'x', titulo: 'Una capa', corte: 'departamento', niveles: 'propio', deptos: new Map(), finos: new Map(), ...mas });

test('se acerca paso a paso y «Alejar» deshace los mismos pasos', () => {
  const pasos = ['pais', '20', CASTILLA, `${CASTILLA}+`];
  assert.deepEqual(pasos.map((p) => nivel(lee(p))), ['pais', 'depto', 'distrito', 'ciudad']);
  assert.deepEqual(pasos.map((p) => clave(lee(p))), pasos);
  assert.deepEqual(pasos.slice(1).map((p) => clave(aleja(lee(p)))), pasos.slice(0, -1));
  for (const raro of ['99', '2001', 'atras', undefined, '990101']) assert.equal(lee(raro), PAIS, raro);
});

test('un dato del departamento no se hace pasar por uno del distrito', () => {
  const depto = capa({ deptos: new Map([['20', { rango: 2 }]]) }), provincia = capa({ finos: new Map([['2001', { rango: 1 }]]) }), distrito = capa({ finos: new Map([[CASTILLA, { rango: 3 }]]) });
  assert.deepEqual([depto, provincia, distrito].map(alcance), ['departamento', 'provincia', 'distrito']);
  assert.deepEqual([depto, provincia, distrito].map((c) => valorEn(c, CASTILLA).de), ['departamento', 'provincia', 'distrito']);
  assert.equal(valorEn(depto, '150101'), null);
  const dice = String(ficha(lee(CASTILLA), { capa: depto }, GEO, []));
  assert.match(dice, /Es el dato de todo el departamento: su fuente no lo da por distrito/);
  assert.doesNotMatch(String(ficha(lee(CASTILLA), { capa: distrito }, GEO, [])), /su fuente no lo da por distrito/);
});

test('un punto cae en el distrito cuyo límite lo contiene', () => {
  const xy = capitales[CASTILLA].slice(2, 4);
  assert.deepEqual(Object.keys(distritos[20]).filter((c) => enTrazo(xy, distritos[20][c])), [CASTILLA]);
  const puesto = ubica({ codigo: '20', depto: '20', punto: [-5.2, -80.6] }, GEO);
  assert.equal(puesto.exacto, true);
  assert.ok(enTrazo(puesto.xy, distritos[20][puesto.distrito]));
});

test('lo que solo dice su zona va a su centro y se sabe que es aproximado; una ciudad va en su capital', () => {
  const zona = ubica({ codigo: CASTILLA, depto: '20' }, GEO), depto = ubica({ codigo: '20', depto: '20' }, GEO), ciudad = ubica({ codigo: '20', depto: '20', ciudad: true }, GEO);
  assert.deepEqual([zona.exacto, zona.distrito, depto.exacto, depto.distrito], [false, CASTILLA, false, '']);
  assert.deepEqual([ciudad.distrito, ciudad.xy], ['200101', capitales['200101'].slice(2, 4)]);
  const dudosa = Object.keys(capitales).find((c) => capitales[c][4]);
  assert.deepEqual([ciudad.exacto, ubica({ codigo: dudosa, depto: dudosa.slice(0, 2), ciudad: true }, GEO).exacto], [true, false]);
  assert.equal(ubica({ codigo: '20', depto: '20', punto: [-5.2, -80.6], aprox: true }, GEO).exacto, false);
  assert.equal(ubica({ codigo: 'PE', depto: 'PE' }, GEO), null);
  const ven = enVista([zona, depto, { codigo: PAITA, depto: '20', distrito: PAITA }], lee(CASTILLA));
  assert.deepEqual(ven.map((x) => [x.codigo, Boolean(x.amplio)]), [[CASTILLA, false], ['20', true]]);
});

test('la lista deja lo del lugar y lo que lo abarca', () => {
  const filas = ['20', '2001', CASTILLA, PAITA, '15', `15 ${CASTILLA}`, ''];
  assert.deepEqual(filas.filter((f) => pasa(f, lee(CASTILLA))), ['20', '2001', CASTILLA, `15 ${CASTILLA}`]);
  assert.deepEqual(filas.filter((f) => pasa(f, lee('20'))), ['20', '2001', CASTILLA, PAITA, `15 ${CASTILLA}`]);
  assert.equal(filas.filter((f) => pasa(f, PAIS)).length, filas.length);
});

test('dos en el mismo sitio van juntos; uno exacto y uno aproximado, no', () => {
  const en = (xy, exacto) => ({ xy, exacto });
  assert.deepEqual(junta([en([0, 0], true), en([0, 1], true), en([0, 0], false), en([9, 9], true)], 2).map((g) => g.lugares.length), [2, 1, 1]);
});

test('la ciudad se ve en un cuadro de 9 km y la regla mide lo que dice', () => {
  const m = marcoDe(lee(`${CASTILLA}+`), GEO), { km, largo } = regla(m.ancho, pais);
  assert.ok(Math.abs(m.ancho / porKm(pais) - 9) < 1e-9);
  assert.ok(Math.abs(largo / porKm(pais) - km) < 1e-9 && largo <= m.ancho / 4);
  const d = distritoDe(capitales, CASTILLA);
  assert.deepEqual([m.x + m.ancho / 2, m.y + m.alto / 2].map((v) => v.toFixed(6)), d.xy.map((v) => v.toFixed(6)));
});

test('se puede elegir cada distrito del departamento, y ninguno de otro', () => {
  const son = distritosDe(capitales, '20').map((d) => d.codigo);
  assert.deepEqual([...son].sort(), Object.keys(distritos[20]).sort());
  const html = String(mandos(lee(CASTILLA), capitales));
  assert.equal(son.filter((c) => html.includes(`value="${c}"`)).length, son.length);
  assert.match(html, new RegExp(`data-zoom-ir="${CASTILLA}\\+"`));
});

test('de OpenStreetMap solo salen los sitios que sirven en una emergencia, y dos no se tapan', () => {
  const doc = { schema: 'lugares-osm/1', tipos: ['tienda', 'hospital', 'comisaría'], lugares: ['Bodega\t0\t\t-51900\t-806300', 'Hospital\t1\t\t-51900\t-806300', 'Comisaría\t2\t\t-51900\t-806300'].join('\n') };
  const sitios = sitiosDe(doc);
  assert.deepEqual(sitios.map((s) => s.nombre), ['Hospital', 'Comisaría']);
  const { van, callan } = sitiosEn(sitios, { x: 0, y: 0, ancho: pais.width, alto: pais.height }, pais);
  assert.deepEqual([van.map((s) => s.letra), callan], [['H'], 1]);
  assert.deepEqual(sitiosDe({ schema: 'otro' }), []);
});

test('del CENEPRED se marcan las manzanas de riesgo muy alto y alto, no las demás', () => {
  const doc = publico('capas/manzanas-riesgo.json'), son = manzanasEn(doc, { x: 0, y: 0, ancho: pais.width, alto: pais.height }, pais);
  const nombres = doc.levels.slice(0, 2).map((x) => (Array.isArray(x) ? x[0] : x.label || x));
  assert.match(String(nombres[0]), /muy alto/i);
  assert.equal(son.length, doc.blocks.filter((b) => b[4] < 2).length);
  assert.equal(son.filter((b) => b.alto).length, doc.blocks.filter((b) => b[4] === 0).length);
});

test('una ventana sin lugares lleva su mapa sin colores y dice por qué', () => {
  const nacional = String(conMapa('v:p1', [], 'cuerpo')), falta = String(conMapa('v:p2', [{ capa: capa({ falta: true, motivo: 'No llegó el SENAMHI' }) }], 'cuerpo'));
  for (const x of [nacional, falta]) assert.match(x, /data-zoom-mapa="v:p\d"[\s\S]*cuerpo/);
  assert.match(nacional, /Su fuente no dice en qué departamento/);
  assert.match(falta, /Sin dato por lugar: No llegó el SENAMHI/);
});

test('un punto sin cifra cuenta como uno: nunca «N/D»', () => {
  const lugares = [{ codigo: '21', depto: '21', nombre: 'Puno', que: 'titular' }].map((x) => ubica(x, GEO));
  const svg = String(dibujo(PAIS, { capa: deLista('Dichos', lugares), lugares }, GEO, lugares));
  assert.match(svg, /<title>Puno: 1<\/title>/);
  assert.doesNotMatch(svg, /N\/D/);
});

test('un número sin lugares conserva su capa, y uno sin capa no inventa ninguna', () => {
  const x = { id: 'quebradas', que: 'avisos', grande: 's/d', hay: false }, filas = [{ id: 'quebradas', lista: [], antiguos: [] }];
  const suya = capa({ falta: true });
  assert.equal(deNumero(x, filas, { quebradas: suya })?.capa, suya);
  assert.ok(!deNumero({ ...x, id: 'nada' }, filas, {}));
});

test('sin la cifra de la semana, el mapa pinta la del año de los departamentos que la tienen', () => {
  const i = (codigo, valor) => ({ id: `diarreas-casos:${codigo}`, familia: 'diarreas-casos', estado: 'vigente', valor, rango: null, unidad: 'episodios', ambito: { nivel: 'departamento', codigo, nombre: codigo } });
  const { capa: c } = deNumero({ id: 'diarreas', que: 'episodios', hay: true }, [{ id: 'enfermedades', lista: [i('20', 7000), i('PE', 90000)], antiguos: [] }], { diarreas: capa({ falta: true }) });
  assert.deepEqual([...c.deptos.keys()], ['20']);
  assert.equal(c.deptos.get('20').valor.replace(/\D/g, ''), '7000');
});

test('un reporte vencido va en el punto de su sede; lo de una zona, en su departamento', () => {
  const [{ lugares }] = deVencidos([{ id: 'continuidad', titulo: 'Agencias', quienes: [{ ambito: 's1' }, { ambito: '20:x:dia' }] }], [{ id: 's1', ubigeo: CASTILLA, lat: -5.2, lon: -80.6 }], (_, a) => a);
  assert.deepEqual(lugares.map((x) => [x.codigo, x.punto]), [[CASTILLA, [-5.2, -80.6]], ['20', undefined]]);
});

test('cada archivo se pide una vez y recién en su paso; el que no llegó se vuelve a pedir', async () => {
  const pedidos = [], falla = new Set(['assets/tablero/lugares/20.json']);
  const t = almacen({ avisa() {}, pide: async (ruta) => { pedidos.push(ruta); if (falla.has(ruta)) throw new Error('404'); return publico(ruta.replace('assets/', '')); } });
  const van = async (donde) => { pedidos.length = 0; t.pide(lee(donde)); await new Promise((ok) => { setTimeout(ok, 30); }); return [...pedidos]; };
  assert.ok(!(await van('pais')).some((r) => /capitales|lugares|cerca/.test(r)));
  const conDepto = await van('20');
  assert.ok(conDepto.includes('assets/capitales.json') && !conDepto.some((r) => /tablero\/lugares/.test(r)));
  assert.ok((await van(CASTILLA)).includes('assets/distritos-cerca/20.json'));
  assert.deepEqual(await van(`${CASTILLA}+`), ['assets/tablero/lugares/20.json']);
  assert.ok(t.datos.faltan.has('sitios-20'));
  falla.clear();
  assert.deepEqual(await van(`${CASTILLA}+`), ['assets/tablero/lugares/20.json']);
  assert.ok(!t.datos.faltan.has('sitios-20') && t.datos.sitios[20].length);
});
