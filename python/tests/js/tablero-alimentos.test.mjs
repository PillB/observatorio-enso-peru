// «Alimentos y combustibles», sin navegador: node --test python/tests/js/tablero-alimentos.test.mjs
// Las respuestas esperadas salen de casos escritos a mano, no del cálculo que se prueba.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const PUBLICO = new URL('../../../public/', import.meta.url), JS = new URL('assets/js/tablero/', PUBLICO);
const { capa, panorama, pedido, TEMAS, vigente } = await import(new URL('publico/alimentos-modelo.js', JS));
const { departamento, mapa, ranking, temas } = await import(new URL('publico/alimentos-vistas.js', JS));
const { renglones } = await import(new URL('menu.js', JS));
const DOC = JSON.parse(readFileSync(new URL('assets/tablero/alimentos/panorama.json', PUBLICO), 'utf8'));
const plano = (x) => String(x).replace(/<[^>]+>/g, ' ').replace(/\u00a0/g, ' ').replace(/\s+/g, ' ').trim();
const HOY = Date.parse('2026-12-30T15:00:00Z'), DIA = 864e5;

const via = (estado) => ({ desde: '15', ruta: 'PE-1', tramo: ['A', 'B'], estado });
const AREA = (alto, muyAlto) => ({ cultivo: 'Papa', bajo: 100 - alto - muyAlto, medio: 0, alto, muyAlto });
/** Un departamento sin nada que señalar; cada caso cambia una sola cosa. */
const sano = (codigo, mas = {}) => ({ codigo, acceso: { red: 'conectado', entradas: [via('abierta'), via('abierta'), via('abierta')] }, canasta: { familia: 1000, anual: 5, ciudad: 'X', serie: [900, 1000] }, inseguridad: 20, emergencia: [], produccion: { valor: 1, caidas: [] }, cultivos: [AREA(0, 0)], ...mas });
const doc = (departamentos, mas = {}) => ({ schema: 'tablero-alimentos/1', fuentes: DOC.fuentes.map((f) => ({ ...f, datosHasta: '2026-12-30' })), nacional: { canasta: { familia: 1000, anual: 5 }, meses: ['2026-10', '2026-11'], emergencia: [] }, hechos: [], departamentos, ...mas });
const nivel = (tema, mas, docMas) => panorama(doc([sano('15', mas)], docMas), HOY).filas[0].temas[tema].nivel;
const caida = { producto: 'Papa', variacion: -20, menosToneladas: 900 };

test('las vías se miden por las entradas propias: ninguna, alguna, la mitad, aislado o sin carretera', () => {
  const con = (...e) => nivel('acceso', { acceso: { red: 'conectado', entradas: e.map(via) } });
  assert.deepEqual([con('abierta', 'restringida', 'abierta'), con('cerrada', 'abierta', 'abierta'), con('cerrada', 'abierta'), con('cerrada', 'cerrada', 'abierta')], [0, 1, 2, 2]);
  assert.equal(nivel('acceso', { acceso: { red: 'aislado', entradas: [via('cerrada')] } }), 3);
  assert.equal(nivel('acceso', { acceso: { red: 'sin_via', entradas: [] } }), null);
});

test('el precio sube de nivel justo en 2 y en 4 puntos sobre el país, y la inseguridad agrega uno sin pasar de 2', () => {
  const con = (anual, inseguridad = 20) => nivel('alimentos', { canasta: { familia: 1, anual, ciudad: 'X', serie: [1, 1] }, inseguridad });
  assert.deepEqual([con(6.99), con(7), con(8.99), con(9), con(1, 28.6), con(1, 28.7), con(9, 40)], [0, 1, 1, 2, 0, 1, 2]);
});

test('con la emergencia nacional ningún departamento sale «Sin señal» en combustible', () => {
  const ley = [{ texto: 'x', fecha: '2026-11-13', url: 'https://a.pe' }], pais = { nacional: { ...doc([]).nacional, emergencia: ley } };
  assert.deepEqual([nivel('combustible', {}), nivel('combustible', {}, pais), nivel('combustible', { emergencia: ley }, pais)], [0, 1, 2]);
  assert.ok(panorama(DOC, HOY).filas.every((f) => f.temas.combustible.nivel >= 1));
});

test('la producción cuenta caídas y los cultivos miran su área: el corte está en 30 %', () => {
  assert.deepEqual([0, 1, 2, 3].map((n) => nivel('produccion', { produccion: { valor: 0, caidas: Array(n).fill(caida) } })), [0, 1, 1, 2]);
  assert.deepEqual([[29.9, 0], [20, 10], [70, 29.9], [0, 30]].map((a) => nivel('cultivos', { cultivos: [AREA(...a)] })), [0, 1, 1, 2]);
  assert.deepEqual([nivel('produccion', { produccion: null }), nivel('cultivos', { cultivos: null })], [null, null]);
});

test('un tema sin dato no vale cero: ordena y pinta la parte de lo que se sabe, y se dice qué falta', () => {
  const uno = { produccion: { valor: 0, caidas: [caida, caida, caida] } }; // 2 puntos
  const p = panorama(doc([sano('15', uno), sano('16', { ...uno, acceso: { red: 'sin_via', entradas: [] } })]), HOY);
  assert.deepEqual(p.filas.map((f) => [f.codigo, f.suma, f.de]), [['16', 2, 8], ['15', 2, 11]]);
  const c = capa(p, '');
  assert.deepEqual([c.deptos.get('16').tramo, c.deptos.get('16').valor, c.deptos.get('15').tramo, c.deptos.get('15').valor], [2, '2*', 1, '2']);
  assert.match(c.deptos.get('16').dice, /2 de 8, sin dato de vías de acceso/);
  assert.match(plano(ranking(p, '15')), /Loreto .* 2 de 8\*/);
  assert.match(plano(departamento(p, '16')), /suma 2 de 8, sin dato de vías de acceso/);
});

test('el peor caso posible llega al tono más oscuro, y solo ese', () => {
  const ley = [{ texto: 'x', fecha: '2026-11-13', url: 'https://a.pe' }];
  const todo = { acceso: { red: 'aislado', entradas: [via('cerrada')] }, canasta: { familia: 1, anual: 20, ciudad: 'X', serie: [1, 1] }, emergencia: ley, produccion: { valor: 0, caidas: [caida, caida, caida] }, cultivos: [AREA(0, 90)] };
  const p = panorama(doc([sano('15'), sano('24', todo)]), HOY), c = capa(p, '');
  assert.deepEqual([p.maximo, p.filas[0].suma, c.deptos.get('24').tramo, c.deptos.get('15').tramo], [11, 11, 5, 0]);
});

test('lo aislado va primero aunque otro sume más', () => {
  const p = panorama(doc([sano('15', { produccion: { valor: 0, caidas: [caida, caida, caida] }, cultivos: [AREA(0, 50)] }), sano('24', { acceso: { red: 'aislado', entradas: [via('cerrada')] } })]), HOY);
  assert.deepEqual(p.filas.map((f) => [f.codigo, f.suma]), [['24', 3], ['15', 4]]);
});

test('una fuente vence al terminar su plazo, contado en Lima', () => {
  const f = { datosHasta: '2026-12-29', maxDias: 2 };
  assert.deepEqual([vigente(f, Date.parse('2027-01-01T04:59:00Z')), vigente(f, Date.parse('2027-01-01T05:01:00Z'))], [true, false]);
});

test('con las vías atrasadas el tema se ve, dice «Atrasado», no se suma y el titular no lo afirma de hoy', () => {
  const p = panorama(DOC, HOY + 4 * DIA), t = p.temas.find((x) => x.id === 'acceso'), tumbes = p.filas.find((f) => f.codigo === '24');
  assert.equal(t.atrasado, true);
  assert.deepEqual([p.maximo, tumbes.aislado, tumbes.de], [8, false, 8]);
  assert.match(p.frase, /^Al 29 dic, y sin dato más nuevo: Tumbes/);
  assert.match(plano(temas(p, '')), /Atrasado MTC/);
  assert.match(plano(mapa(p, '', { pais: null, falla: '' })), /No se suma por atrasado: Vías de acceso/);
});

test('con todo atrasado no queda ningún departamento en verde', () => {
  const p = panorama(DOC, HOY + 900 * DIA);
  assert.equal(p.maximo, 0);
  assert.ok([...capa(p, '').deptos.values()].every((v) => v === null));
});

test('la foto publicada cuadra: 25 departamentos, áreas que suman 100 y la serie que termina en la canasta', () => {
  assert.equal(new Set(DOC.departamentos.map((d) => d.codigo)).size, 25);
  for (const d of DOC.departamentos) {
    assert.equal(d.canasta.serie.length, DOC.nacional.meses.length, d.codigo);
    assert.equal(d.canasta.serie.at(-1), d.canasta.familia, d.codigo);
    for (const c of d.cultivos || []) assert.ok(Math.abs(c.bajo + c.medio + c.alto + c.muyAlto - 100) < 0.5, `${d.codigo} ${c.cultivo}`);
    assert.equal(d.acceso.red === 'aislado', d.acceso.entradas.length > 0 && d.acceso.entradas.every((e) => e.estado === 'cerrada'), d.codigo);
  }
  for (const f of DOC.fuentes) assert.match(f.url, /^https:\/\/[\w.]+\.gob\.pe\//);
  assert.deepEqual(TEMAS.flatMap((t) => t.fuentes).sort(), DOC.fuentes.map((f) => f.id).sort());
});

test('la dirección lleva departamento y tema en cualquier orden, y lo que no existe se ignora', () => {
  assert.deepEqual(['20/cultivos', 'cultivos', '20', '99/nada', ''].map((r) => Object.values(pedido(r))), [['20', 'cultivos'], ['', 'cultivos'], ['20', ''], ['', ''], ['', '']]);
});

test('en el menú va entre «Cómo amaneció» y «Lo que viene», también si la cuenta no ve una de las dos', () => {
  const lista = [{ id: 'dengue', nombre: 'Dengue' }, { id: 'ali', nombre: 'Ali', antesDe: 2 }], de = (ve) => renglones(ve, lista).map((r) => r.nombre);
  assert.deepEqual(de([1, 2, 3, 4]), ['Cómo amaneció', 'Ali', 'Lo que viene', 'Detalle', 'Indicadores', 'Datos públicos']);
  assert.deepEqual([de([2]), de([1, 4]), renglones([1], [])].map((x) => x.map((y) => y.nombre ?? y)), [['Ali', 'Lo que viene', 'Datos públicos'], ['Cómo amaneció', 'Ali', 'Indicadores', 'Datos públicos'], ['Cómo amaneció']]);
});
