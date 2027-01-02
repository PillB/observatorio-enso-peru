// Los íconos del mapa de «Cómo amaneció» y qué cerró cada vía. Los casos están escritos a mano.
import assert from 'node:assert/strict';
import test from 'node:test';
import { leyendaCierres, leyendaIconos, ponCierres, ponIconos, porQueCerradas, senalesDe } from '../../../public/assets/js/tablero/senales.js';
import { leeCapas } from '../../../public/assets/js/tablero/capas.js';
import { mapaVivo } from '../../../public/assets/js/tablero/mapa-vivo.js';
import { afuera } from '../../../public/assets/js/tablero/modelo1.js';
import { panelVias } from '../../../public/assets/js/tablero/vias-panel.js';
import { detalleLugar, panelMapa, tablaLugares } from '../../../public/assets/js/tablero/temas-vista.js';

const AHORA = Date.parse('2026-12-31T15:00:00Z'), HORA = '2026-12-31T13:00:00Z';
const i = (id, dimension, codigo, mas = {}) => ({ id, dimension, nombre: id, unidad: 'u', fuente: 'f', ambito: { nivel: codigo.length === 6 ? 'distrito' : 'departamento', codigo, nombre: 'X (Y)' }, valor: null, denominador: null, nivel: null, datosHasta: HORA, estado: 'vigente', motivo: null, anterior: null, enlace: null, ...mas });
const via = (n, codigo, causa) => i(`tramo:${n}`, 'transporte', codigo, { nombre: `PE-3N, km ${n}+100 a ${n}+200, cerrada por ${causa}. Tramo: Uno - Dos` });
const filasDe = (...indicadores) => afuera({ interno: null, prospectiva: null, externo: { generadoEn: HORA, fuentes: [{ id: 'f', clase: 'reporte', institucion: 'Una', producto: 'x', url: 'https://x.pe/', maxAtrasoHoras: 48 }], indicadores } }, AHORA);
const FILAS = filasDe(via(1, '200304', 'derrumbe'), via(2, '200304', 'Huaico'), via(3, '200101', 'huaico'), via(4, '040101', 'erosión de plataforma'),
  i('rio-umbral:20', 'rios', '20', { valor: 1, nivel: { original: 'rojo', rango: 3, escala: 'x' } }), i('rio-umbral:15', 'rios', '15', { valor: 1, nivel: { original: 'naranja', rango: 2, escala: 'x' } }));
const CAPAS = leeCapas(FILAS);
const texto = (h) => String(h).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();

test('qué cerró las vías de un departamento: una vez cada causa, la que más se repite primero', () => {
  assert.equal(porQueCerradas(CAPAS.transporte.cerradas, '20'), 'por huaico y derrumbe');
  assert.equal(porQueCerradas(CAPAS.transporte.cerradas, '04'), 'por erosión de plataforma');
  assert.equal(porQueCerradas(CAPAS.transporte.cerradas, '15'), '');
});

test('cada departamento lleva un ícono por cada rojo, y la leyenda dice en cuántos; lo que no llegó dice «s/d», no cero', () => {
  assert.deepEqual(['20', '04', '15'].map((c) => senalesDe(CAPAS, c)), [['agua'], [], []], 'un río en naranja no lleva ícono, y la vía cerrada va en su lugar');
  assert.equal(texto(leyendaIconos(CAPAS)), 'vía cerrada: 2 combustible: s/d huaico o río: 1');
});

const PAIS = { width: 500, height: 100, lonLat: { lon0: -80, lat1: 0, k: 10, cos: 1 }, points: { '040101': [300, 60] }, departments: [{ code: '20', d: 'M0 0', label: [100, 40] }, { code: '23', d: 'M0 0', label: [200, 90] }] };
test('van debajo del número, uno al lado del otro, y en el borde de abajo suben', () => {
  const van = [...String(ponIconos(PAIS, () => ['via', 'agua'])).matchAll(/translate\(([\d.]+) ([\d.]+)\)/g)].map((m) => [+m[1], +m[2]]);
  assert.deepEqual(van, [[88, 64], [112, 64], [188, 60], [212, 60]]);
});

test('se quitan con su botón, y no salen con un número encima', () => {
  const sitio = { innerHTML: '', childElementCount: 1 };
  const limites = { trae() {}, datos: { pais: PAIS, distritos: {} } }, vivo = mapaVivo({ raiz: () => sitio, limites, avisa() {} });
  const hay = () => { const v = vivo.sigue(FILAS); vivo.pinta(); return [/tb-senal-via/.test(sitio.innerHTML), /data-iconos/.test(panelMapa(v, '', AHORA)), /tb-leyenda-i/.test(panelMapa(v, '', AHORA))]; };
  assert.deepEqual(hay(), [true, true, true]);
  assert.equal(sitio.innerHTML.match(/tb-senal-via/g).length, 2, 'una marca donde hay vías cerradas, y ninguna más por departamento');
  vivo.acciones.iconos();
  assert.deepEqual(hay(), [false, true, false], 'el botón queda para volver a ponerlos');
  vivo.acciones.iconos(); vivo.acciones.kpi('rios');
  assert.deepEqual(hay(), [false, false, false]);
  vivo.acciones.capa('coinciden');
  assert.deepEqual(hay(), [true, true, true]);
});

// --- Cada vía cerrada en su lugar, y el reporte que no llega ----------------------------------------------------------------------

const cierre = (id, codigo, mas = {}) => ({ id, codigo, depto: codigo.slice(0, 2), via: 'PE-1S', km: `km ${id}`, lugar: 'Atico (Arequipa)', que: 'huaico', ...mas });
const marcas = (h) => [...String(h).matchAll(/translate\(([\d.-]+) ([\d.-]+)\) scale\(([\d.]+)\).*?<title>(.*?)<\/title><\/polygon>/g)].map((m) => [+m[1], +m[2], +m[3], m[4]]);

test('la marca va en el punto que da el MTC; sin él, en el centro del distrito, y lo dice', () => {
  const van = marcas(ponCierres(PAIS, [cierre('1', '040101'), cierre('2', '040102', { punto: [-5, -70] }), cierre('3', '990101')]));
  assert.deepEqual(van.map((m) => m.slice(0, 3)), [[100, 50, 1], [300, 60, 1]], 'lo que no tiene dónde ir no se dibuja en cualquier parte');
  assert.match(van[0][3], /^Vía cerrada\. PE-1S, km 2, Atico \(Arequipa\): huaico$/);
  assert.match(van[1][3], /Lugar aproximado: el centro del distrito$/);
});

test('las que se taparían van en una sola marca con cuántas son, y de cerca se separan', () => {
  const dos = [cierre('1', '040101', { punto: [-5, -70] }), cierre('2', '040102', { punto: [-5, -69] })];
  assert.match(marcas(ponCierres(PAIS, dos)).map((m) => m[3]).join('|'), /^2 vías cerradas\. PE-1S, km 1,.*PE-1S, km 2, [^|]*$/);
  const cerca = marcas(ponCierres(PAIS, dos, 100));
  assert.deepEqual(cerca.map((m) => m[2]), [0.2, 0.2]);
});

const DIA = 24 * 36e5, conteo = (codigo, valor, denominador) => i(`vias:${codigo}`, 'transporte', codigo, { ambito: { nivel: codigo === 'PE' ? 'nacional' : 'departamento', codigo, nombre: codigo }, valor, denominador, estado: 'atrasado', motivo: 'El último reporte es el del 31/12' });
const tardia = (n, codigo, causa) => ({ ...via(n, codigo, causa), estado: 'atrasado', motivo: 'El último reporte es el del 31/12' });
const conReporteViejo = (dias) => {
  const cuando = Date.parse(HORA) + dias * DIA;
  return leeCapas(afuera({ interno: null, prospectiva: null, externo: { generadoEn: new Date(cuando).toISOString(), fuentes: [{ id: 'f', clase: 'reporte', institucion: 'MTC', producto: 'x', url: 'https://x.pe/', maxAtrasoHoras: 36 }],
    indicadores: [conteo('PE', 1, 3), conteo('04', 1, 1), conteo('20', 0, 0), conteo('15', 0, 2), tardia(7, '040101', 'huaico')] } }, cuando));
};
test('si el MTC no publica, su último reporte sigue en el mapa con su fecha; lo que no traía no se da por abierto', () => {
  const { transporte, coinciden } = conReporteViejo(2);
  assert.deepEqual([transporte.falta, transporte.atrasada, transporte.tarde, transporte.cerradas.length], [false, true, '31 dic', 1]);
  assert.deepEqual([transporte.deptos.get('04').rango, transporte.deptos.get('15').rango], [3, 1]);
  assert.deepEqual([transporte.deptos.get('20').aMedias, transporte.deptos.get('20').dice], [true, 'ninguna en el reporte del 31 dic']);
  assert.deepEqual([coinciden.deptos.get('04').rojos, coinciden.deptos.has('20')], [1, false], 'un cero de otro día no suma como calma');
  assert.deepEqual([coinciden.finos.has('0401'), coinciden.finos.has('0402')], [true, false], 'tampoco en las provincias sin cierres');
  const capas = conReporteViejo(2), conRio = { ...capas, coinciden: { ...capas.coinciden, deptos: new Map([['20', { ...capas.coinciden.deptos.get('04') }]]) } };
  assert.equal(String(tablaLugares(conRio)).match(/<tr[^>]*><th scope="row">.*?<\/tr>/s)[0].match(/sin dato/g).length, 5, 'la tabla por tema no lo escribe como calma');
  assert.match(texto(detalleLugar('20', capas)), /Sin dato Vías ninguna en el reporte del 31 dic/);
  assert.match(texto(leyendaIconos(capas)), /^vía cerrada: 1, reporte del 31 dic/);
  assert.equal(texto(leyendaCierres(capas, '04')), 'vías cerradas: 1, reporte del 31 dic');
  assert.match(texto(panelVias({ capa: transporte, depto: '' }, AHORA + 2 * DIA, '')), /Vías cerradas en el reporte del 31 dic 1/);
});

test('pasados cinco días el último reporte ya no vale, y el mapa dice cuál fue', () => {
  const { transporte } = conReporteViejo(5.1);
  assert.deepEqual([transporte.falta, transporte.motivo], [true, 'El último reporte es el del 31/12']);
});

test('con el reporte de hoy, un departamento sin vías cerradas sí se dice sin alerta', () => {
  const hoy = (x) => ({ ...x, estado: 'vigente', motivo: null }), { transporte } = leeCapas(filasDe(hoy(conteo('PE', 0, 0)), hoy(conteo('20', 0, 0))));
  assert.deepEqual([transporte.tarde, transporte.deptos.get('20').rango, transporte.deptos.get('20').aMedias], ['', 0, undefined]);
});
