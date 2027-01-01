// «Combustibles», sin navegador: node --test python/tests/js/tablero-combustibles-visor.test.mjs
// Las respuestas esperadas salen de casos escritos a mano, no del cálculo que se prueba.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const PUBLICO = new URL('../../../public/', import.meta.url), JS = new URL('assets/js/tablero/', PUBLICO);
const M = await import(new URL('publico/combustibles-modelo.js', JS));
const { revisa } = await import(new URL('publico/combustibles-documento.js', JS));
const L = await import(new URL('publico/combustibles-linea.js', JS));
const { aporta, cuadros, departamento } = await import(new URL('publico/combustibles-detalle.js', JS));
const { faltan, secciones, titular, tonosDe } = await import(new URL('publico/combustibles-vistas.js', JS));
const { filtradas } = await import(new URL('publico/combustibles-piezas.js', JS));
const { nota } = await import(new URL('publico/combustibles-notas.js', JS));
const { renglones } = await import(new URL('menu.js', JS));
const { SUBPESTANAS } = await import(new URL('subpestanas.js', JS));
const CRUDO = JSON.parse(readFileSync(new URL('assets/tablero/combustibles/visor.json', PUBLICO), 'utf8')), DOC = revisa(structuredClone(CRUDO));
const HOY = Date.parse('2026-12-31T15:00:00Z'), CORTE = '2026-12-30', SEMANA = '2026-12-23';
const plano = (x) => String(x).replace(/<[^>]+>/g, ' ').replace(/\u00a0/g, ' ').replace(/\s+/g, ' ').trim();
const copia = (cambia) => { const d = structuredClone(DOC); cambia(d); return d; };
const llega = (cambia) => { const d = structuredClone(CRUDO); cambia(d); return revisa(d); };
const estado = (doc, mas = {}) => { const pide = { q: 'todos', medida: 'cambio', periodo: 'semana', ...mas.pide }; return { doc, depto: '04', tramo: 'mes', filtros: {}, ahora: HOY, geo: { pais: null, falla: '', distritos: {}, faltan: new Set() }, ...mas, pide, periodo: pide.periodo }; };
const todas = (_, l) => ({ son: l, pie: '' });
/** El GLP de tres lugares, escrito a mano: Arequipa de 10 a 11 con 20 grifos; Tacna de 10 a 13 con 6; Lima baja. */
const TRES = copia((d) => {
  for (const f of [CORTE, SEMANA]) for (const x of Object.values(d.fotos[f])) delete x.glp;
  for (const c of Object.keys(d.serie.glp)) if (c !== 'PE') d.serie.glp[c] = d.fechas.map(() => null);
  const pon = (c, antes, ahora, n) => { d.fotos[SEMANA][c].glp = [antes, n]; d.fotos[CORTE][c].glp = [ahora, n]; };
  pon('PE', 8, 8.04, 900); pon('04', 10, 11, 20); pon('23', 10, 13, 6); pon('15', 10, 9.5, 500);
});

test('el cambio sale de las dos medianas, con un decimal, y del menor de los dos conteos', () => {
  assert.deepEqual(M.cambioDe(TRES, 'glp', '04', 'semana'), { v: 10, de: 10, a: 11, n: 20 });
  assert.equal(M.cambioDe(TRES, 'glp', 'PE', 'semana').v, 0.5);
  assert.equal(M.cambioDe(TRES, 'glp', '08', 'semana'), null, 'sin precio en una fecha no hay cambio, ni cero');
  const menos = copia((d) => { d.fotos[CORTE]['04'].regular = [20, 7]; d.fotos[SEMANA]['04'].regular = [20, 90]; });
  assert.equal(M.cambioDe(menos, 'regular', '04', 'semana').n, 7);
});

test('encabeza la tarjeta la mayor alza entre los que tienen 11 establecimientos o más, y en el mapa están todos', () => {
  assert.equal(M.primero(TRES, 'glp', 'semana').c, '04', 'Tacna sube más, pero con 6 grifos');
  assert.deepEqual(M.cambios(TRES, 'glp', 'semana').map((x) => x.c), ['23', '04', '15']);
  assert.equal(M.capaPais(TRES, { q: 'glp', medida: 'cambio', periodo: 'semana' }, '04').deptos.get('23').tramo, 5);
});

test('los niveles cambian justo en su corte, y lo más oscuro es lo peor', () => {
  const corto = M.CORTES.semana, largo = M.CORTES.mes;
  assert.deepEqual([-3, 0.4, 0.5, 1.9, 2, 4.9, 5].map((v) => M.nivel(v, corto)), [0, 0, 1, 1, 2, 2, 3]);
  assert.deepEqual([4.9, 5, 9.9, 10].map((v) => M.nivel(v, largo)), [1, 2, 2, 3]);
  assert.deepEqual([...M.TONO].sort((a, b) => a - b), M.TONO);
  assert.match(plano(tonosDe({ q: 'todos', medida: 'cambio', periodo: 'semana' }).join('|')), /^Sin alza: menos de 0,5 %\|Leve: 0,5 % a 2 %\|Moderada: 2 % a 5 %\|Severa: 5 % o más$/);
});

test('cada periodo se compara contra su día', () => {
  assert.deepEqual(['hoy', 'semana', 'mes', 'temporada'].map((p) => M.baseDe(DOC, p)), ['2026-12-29', '2026-12-23', '2026-12-02', '2026-11-04']);
  assert.equal(M.lapso(DOC, 'semana'), 'del 23 dic al 30 dic');
});

test('las cifras de la foto: las del registro de OSINERGMIN, leídas a mano', () => {
  const de = (q, c, p) => { const x = M.cambioDe(DOC, q, c, p); return [x.de, x.a, x.v]; };
  assert.deepEqual(de('glp', '04', 'semana'), [9.19, 10.59, 15.2]);
  assert.deepEqual(de('regular', '24', 'semana'), [19, 19.45, 2.4]);
  assert.equal(M.cambioDe(DOC, 'diesel', 'PE', 'mes').v, -10.2);
  assert.deepEqual(M.tarjetas(DOC, 'semana').slice(0, 2).map((x) => [x.q, x.alto.c]), [['glp', '04'], ['regular', '24']]);
});

test('la tarjeta dice producto, lugar, de cuánto a cuánto y el país; si nadie sube, no inventa un alza', () => {
  const t = plano(secciones(estado(TRES), todas)['com-alzas'].cuerpo);
  assert.match(t, /GLP vehicular i ▲ \+10 % vs\. 23 dic Arequipa : de S\/ 10,00 a S\/ 11,00\. País: S\/ 8,04, ▲ \+0,5 % \. Suben 2 de 3 departamentos con dato\./);
  const baja = copia((d) => { for (const [c, x] of Object.entries(d.fotos[SEMANA])) if (c.length === 2 && x.diesel) x.diesel = [40, x.diesel[1]]; });
  assert.match(plano(secciones(estado(baja), todas)['com-alzas'].cuerpo), /Diésel i Sin alza Ningún departamento subió\./);
});

test('el título de cada sección no cambia: lo elegido va en la línea de abajo', () => {
  const linea = SUBPESTANAS.find((s) => s.id === 'combustibles');
  assert.deepEqual(linea.pantalla.secciones.map((s) => s.nombre), ['Mayor alza por combustible', 'Precio por departamento', 'Evolución del precio']);
  const de = (pide) => plano(secciones(estado(DOC, { pide }), todas)['com-mapa'].cuerpo);
  assert.match(de({}), /^El combustible que más subió en cada departamento\. Cambio en %, del 23 dic al 30 dic/);
  assert.match(de({ q: 'glp' }), /^GLP vehicular\. Cambio en %, del 23 dic al 30 dic/);
  assert.match(de({ q: 'glp', medida: 'precio' }), /^GLP vehicular\. Soles por galón, al 30 dic\. El color compara con el país: S\/ 8,79/);
});

test('un departamento sin precio lleva trama, y se dice cuál es y por qué', () => {
  const capa = M.capaPais(DOC, { q: 'glp', medida: 'precio', periodo: 'semana' }, '');
  assert.deepEqual(['03', '16', '17', '21'].map((c) => capa.deptos.has(c)), [false, false, false, false]);
  assert.match(plano(faltan(estado(DOC, { pide: { q: 'glp' } }))), /Sin dato en 4 departamentos.*Apurímac, Loreto, Madre de Dios y Puno\. Lo registran menos de 5 establecimientos/);
  assert.equal(String(faltan(estado(DOC, { pide: { q: 'diesel' } }))), '');
});

test('una fecha sin dato corta la línea y se dice cuántas faltan', () => {
  const puntos = [['2026-12-01', 1], ['2026-12-02', null], ['2026-12-03', 2], ['2026-12-04', 3]];
  assert.equal(L.trazo(puntos, (k) => k, (v) => v), 'M0.0 1.0M2.0 2.0L3.0 3.0');
  assert.match(plano(L.lectura([{ nombre: 'Ica', puntos }], 1)), /^2 dic 2026: Ica sin dato$/);
  const hueco = copia((d) => { d.serie.glp['04'][d.fechas.length - 3] = null; });
  assert.match(plano(secciones(estado(hueco), todas)['com-evolucion'].cuerpo), /Faltan 1 de 30 fechas en Arequipa/);
  assert.match(plano(secciones(estado(DOC, { depto: '21', pide: { q: 'glp' } }), todas)['com-evolucion'].cuerpo), /Sin dato en Puno/);
});

test('el eje cubre los valores con pasos redondos, aunque el precio no se mueva', () => {
  assert.deepEqual(L.eje([8.8, 10.6]), { paso: 0.5, abajo: 8.5, arriba: 11, marcas: [8.5, 9, 9.5, 10, 10.5, 11] });
  const quieto = L.eje([1.79, 1.79]);
  assert.ok(quieto.abajo <= 1.79 && quieto.arriba > quieto.abajo);
  const dias = [{ nombre: 'x', puntos: [['2026-12-01', 1], ['2026-12-11', 2], ['2026-12-21', 3]] }];
  assert.deepEqual([0, 0.54, 1].map((p) => L.cercana(dias, p)), [0, 1, 2]);
});

test('por provincia va el cambio y no el precio, que está en otra página', () => {
  const t = plano(departamento(estado(DOC, { pide: { q: 'glp' } })));
  assert.match(t, /Provincia Cambio en una semana Establecimientos Arequipa ▲ \+17 % 63/);
  assert.doesNotMatch(t.split('Cambio por provincia')[1], /S\/ \d/);
  assert.match(plano(departamento(estado(DOC, { pide: { q: 'glp', periodo: 'temporada' } }))), /Por provincia hay dato desde el 2 de diciembre/);
});

test('los filtros de una tabla se suman, y vacíos no quitan nada', () => {
  const filas = [{ producto: 'glp', departamento: '04' }, { producto: 'glp', departamento: '15' }, { producto: 'gnv', departamento: '15' }];
  assert.equal(filtradas(filas, { producto: 'glp', departamento: '15' }).length, 1);
  assert.equal(filtradas(filas, { producto: '', departamento: '' }).length, 3);
  const solo = plano(cuadros(estado(DOC, { filtros: { planta: { producto: 'glp', departamento: '20' } } })));
  assert.match(solo, /Talara GLP vehicular 3,64/);
  assert.doesNotMatch(solo, /Iquitos/);
});

test('una fuente vencida dice Atrasado; al día, no', () => {
  assert.doesNotMatch(plano(titular(estado(DOC))), /Atrasado/);
  assert.match(plano(titular(estado(DOC, { ahora: Date.parse('2027-01-03T15:00:00Z') }))), /^Atrasado OSINERGMIN/);
});

test('la cotización aporta solo si acierta bastante más que la inercia', () => {
  assert.equal(aporta({ acierta: 79, propio: 57, r2con: 52, r2propio: 17 }), 'Sí');
  assert.equal(aporta({ acierta: 73, propio: 67, r2con: 27, r2propio: 23 }), 'Poco');
  assert.equal(aporta({ acierta: 59, propio: 43, r2con: 3, r2propio: 1 }), 'No');
});

test('la nota explica la cifra de su tarjeta, y una que no existe no rompe el globo', () => {
  const { titulo, lineas } = nota(DOC, 'tipo-glp', 'semana');
  assert.equal(plano(titulo), 'GLP vehicular, del 23 dic al 30 dic');
  assert.match(plano(lineas[0][1]), /En Arequipa, .* S\/ 9,19 o menos el 23 dic, y S\/ 10,59 el 30 dic/);
  assert.match(plano(lineas[1][1]), /en un día, \+1,3 %; en cuatro semanas, \+17,8 %; desde noviembre, \+24,6 %/);
  assert.equal(nota(DOC, 'tipo-kerosene', 'semana'), null);
});

test('la dirección guarda lo elegido y lo mal escrito se ignora', () => {
  assert.equal(M.direccion({ depto: '04', q: 'glp', medida: 'precio' }), '04/glp/precio');
  assert.deepEqual(M.pedido('04/glp/precio'), { depto: '04', q: 'glp', medida: 'precio' });
  assert.deepEqual(M.pedido('constructor/toString/x'), { depto: '', q: 'todos', medida: 'cambio' });
});

test('en el menú va al costado de «Alimentos»', () => {
  assert.deepEqual(renglones([1, 2], SUBPESTANAS).map((r) => r.nombre), ['Cómo amaneció', 'Alimentos', 'Combustibles', 'Camas', 'Lo que viene', 'Datos públicos']);
});

test('un documento a medias no se dibuja: dice qué le falta', () => {
  const falla = (cambia, dice) => assert.throws(() => llega(cambia), dice);
  falla((d) => { d.schema = 'otro/1'; }, /otro formato/);
  falla((d) => { d.fotos[CORTE]['0401'].glp = [9.9, 1]; }, /publica «0401» con 1 establecimientos y el mínimo es 5/);
  falla((d) => { d.serie.glp['04'].pop(); }, /no tiene un valor por fecha/);
  falla((d) => { d.serie.glp['04'][3] = 0; }, /precio imposible/);
  falla((d) => { d.fuentes[0].datosHasta = '2027-01-05'; }, /posterior al de la extracción/);
  falla((d) => { d.fuentes[0].datosHasta = '2026-12-29'; }, /la serie no llega al 2026-12-29/);
  falla((d) => { delete d.serie.gnv.PE; }, /falta la serie del país de «gnv»/);
  falla((d) => { d.planta.filas[0].precio = undefined; }, /precios en planta vino incompleta/);
});

test('«desde noviembre» conserva sus tarjetas y dice que de ese día no hay conteo', () => {
  assert.ok(M.tarjetas(DOC, 'temporada').every((x) => x.alto), 'ninguna tarjeta se queda vacía');
  assert.equal(M.conteoQueFalta(DOC, 'temporada'), 'Conteo de establecimientos: solo del 30 dic; del 4 nov no hay.');
  for (const p of ['hoy', 'semana', 'mes']) assert.equal(M.conteoQueFalta(DOC, p), '', p);
  assert.deepEqual(nota(DOC, 'tipo-glp', 'temporada').lineas.filter(([t]) => t === 'Lo que falta').length, 1);
  assert.deepEqual(nota(DOC, 'tipo-glp', 'semana').lineas.filter(([t]) => t === 'Lo que falta').length, 0);
});

test('sin precio del país queda el del departamento, sin comparación ni color', () => {
  const doc = llega((d) => { delete d.fotos[CORTE].PE.glp; d.serie.glp.PE = d.serie.glp.PE.map(() => null); });
  assert.ok(M.precioDe(doc, 'glp', '04').v > 0);
  assert.equal(M.contraElPais(doc, 'glp', '04'), null);
  assert.equal(M.capaPais(doc, { q: 'glp', medida: 'precio', periodo: 'semana' }, '04').deptos.has('04'), false);
  assert.ok(nota(doc, 'tipo-glp', 'semana'));
});

test('una fecha que no existe, un precio escrito como texto o un conteo con decimales no pasan', () => {
  assert.throws(() => llega((d) => { d.extraido = '2027-02-30'; }));
  assert.throws(() => llega((d) => { d.fotos[CORTE]['04'].glp[0] = '10.59'; }));
  assert.throws(() => llega((d) => { d.fotos[CORTE]['04'].glp[1] = 5.5; }));
});
