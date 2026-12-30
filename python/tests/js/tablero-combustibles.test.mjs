// Los precios de combustible por provincia. El documento es el del contrato: la lectura real del 30 de diciembre de 2026.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const RAIZ = new URL('../../../', import.meta.url), JS = new URL('public/assets/js/tablero/', RAIZ);
const { alElegir, dePrecios, grupos, viejo, vistaPrecios } = await import(new URL('combustibles.js', JS));
const { detalleDimension, susPrecios } = await import(new URL('pantalla1.js', JS));
const { pagina } = await import(new URL('publico/temas.js', JS));
const lee = (ruta) => JSON.parse(readFileSync(new URL(ruta, RAIZ), 'utf8'));
const DOC = lee('docs/tablero/contrato/ejemplos/combustibles-precios.json');
const AHORA = Date.parse('2026-12-30T15:10:00Z'), H = 3600e3;
const TODO = { producto: 'diesel', depto: '' };
const texto = (x) => String(x).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');
const vista = (doc = DOC, elegido = TODO, ahora = AHORA) => String(vistaPrecios(doc, ahora, elegido));
const filas = (h) => [...h.matchAll(/<th scope="row">([^<]+)/g)].map((m) => m[1]);
/** Un documento chico: provincias de Tumbes (tiene tres) con sus cifras de diésel. */
const chico = (precios) => ({ ...DOC, provincias: precios.map((diesel, k) => ({ ubigeo: `240${k + 1}`, precios: { diesel } })) });

test('las ocho más caras a la vista, con coma decimal, y la diferencia contra la mediana del país', () => {
  const h = vista(), alaVista = h.slice(0, h.indexOf('<details'));
  assert.deepEqual(filas(alaVista).slice(0, 3), ['Angaraes', 'Chumbivilcas', 'Tumbes']);
  assert.equal(filas(alaVista).length, 8);
  assert.match(texto(alaVista), /Angaraes , Huancavelica S\/ 25,05 S\/ 3,70 más que el país Sin rango 8 grifos/); // 25,05 − 21,35
  assert.doesNotMatch(texto(h), /S\/ \d+\.\d/);
});

test('las cuentas de provincias salen del documento', () => {
  assert.match(texto(vista()), /en 187 provincias|registro de 187 provincias/);
  assert.match(texto(vista({ ...DOC, provincias: DOC.provincias.slice(1) })), /registro de 186 provincias/);
  const g = grupos(DOC, TODO);
  assert.deepEqual([g.firmes.length, g.pocos.length, g.solos.length], [154, 24, 9]);
});

test('una provincia con un solo grifo no da su precio ni con su lugar en la lista, aunque el documento lo traiga', () => {
  const h = vista(chico([[27.77, 1], [21, 6], [28.88, 1]]));
  assert.doesNotMatch(h, /27,77|28,88|6,42|7,53/);
  assert.deepEqual(filas(h), ['Contralmirante Villar']);
  assert.match(texto(h), /2 provincias con un solo grifo: no se muestra su precio Tumbes \(Tumbes\), Zarumilla \(Tumbes\)/, 'por su nombre, no por su precio');
});

test('con cuatro grifos va aparte; con cinco, en la lista', () => {
  const h = vista(chico([[20, 4], [21, 5]])), corte = h.indexOf('<details');
  assert.deepEqual(filas(h.slice(0, corte)), ['Contralmirante Villar']);
  assert.match(texto(h.slice(corte)), /1 provincia con 2 a 4 grifos/);
  assert.doesNotMatch(h.slice(corte), /La mayoría cobra<\/th>|undefined|NaN/);
});

test('con diez grifos no hay rango, que sería el precio del más barato; con once, sí', () => {
  const h = texto(vista(chico([[20, 10], [21, 11, 20.5, 22.5]])));
  assert.match(h, /Contralmirante Villar , Tumbes S\/ 21,00 .*? S\/ 20,50 a S\/ 22,50 11 grifos/);
  assert.match(h, /Tumbes , Tumbes S\/ 20,00 .*? Sin rango 10 grifos/);
  for (const p of DOC.provincias) for (const [, n, ...rango] of Object.values(p.precios)) assert.equal(rango.length, n > 10 ? 2 : 0);
});

test('dice las dos horas, y se atrasa a las 48 horas de la más vieja', () => {
  assert.match(texto(vista()), /Son precios, no dicen si hay combustible\. Registros hasta: 29 dic, 22:58\. Archivo leído: 29 dic, 23:22/);
  const justo = Date.parse(DOC.registrosHasta) + 48 * H;
  assert.equal(viejo(DOC, justo), false);
  assert.equal(viejo(DOC, justo + 1), true, 'el archivo se leyó hace menos, pero no trae nada nuevo');
  assert.equal(viejo({ ...DOC, leidoEn: 'x' }, AHORA), true, 'una hora ilegible no es «al día»');
  assert.match(vista(DOC, TODO, justo + H), /tb-atrasado">Atrasado/);
  assert.doesNotMatch(vista(), /Atrasado/);
});

test('sin documento dice «Sin dato», nunca un cero; mientras se lee, que se lee', () => {
  assert.match(texto(vista(null)), /Sin dato de precios/);
  assert.match(texto(String(vistaPrecios(undefined, AHORA))), /Leyendo los precios/);
  assert.doesNotMatch(vista(null), /S\/|<select/);
  assert.deepEqual([dePrecios(null, AHORA)[0].chip[1], dePrecios(DOC, AHORA)[0].chip[1]], ['Sin dato', 'Precio']);
});

test('un combustible que nadie registró en el departamento no dice que no haya', () => {
  const h = texto(vista(DOC, { producto: 'gnv', depto: '24' }));
  assert.match(h, /0 provincias de Tumbes/);
  assert.match(h, /Ningún grifo registró un precio de Gas natural \(GNV\).*No quiere decir que no haya/);
});

test('ningún color de nivel, ni con el precio más alto', () => {
  for (const producto of ['regular', 'premium', 'diesel', 'glp', 'gnv']) assert.doesNotMatch(vista(DOC, { producto, depto: '' }), /tb-r\d|tb-luz/);
});

test('va entre la tabla de emergencias y «Para mirar», también sin emergencias; en otro tema, no', () => {
  const base = lee('docs/tablero/contrato/ejemplos/externo.json'), ficha = { ...base.fuentes[0], id: 'minem-emergencias', institucion: 'MINEM' };
  const doc = { ...base, fuentes: [ficha], indicadores: [{ id: 'combustible:PE', dimension: 'combustible', nombre: 'Emergencias abiertas de suministro', valor: 1, unidad: 'declaratorias', denominador: null, nivel: null, ambito: { nivel: 'nacional', codigo: 'PE', nombre: 'Perú' }, fuente: ficha.id, datosHasta: base.corte, estado: 'vigente', motivo: null, anterior: null, enlace: null }] };
  const h = String(pagina('combustible', doc, Date.parse(doc.generadoEn), { precios: DOC }));
  const lugar = ['tb-lugares-t', 'tb-precios"', 'tb-mirar'].map((c) => h.indexOf(c));
  assert.ok(lugar[0] >= 0 && lugar[0] < lugar[1] && lugar[1] < lugar[2], String(lugar));
  assert.match(texto(h.slice(h.indexOf('te-fuentes'))), /OSINERGMIN .*Precios que declaran los grifos/);
  const sinMinem = String(pagina('combustible', base, Date.parse(base.generadoEn), { precios: DOC }));
  assert.match(sinMinem, /todavía no llegó la lectura.*tb-precios"/s, 'que falte el MINEM no esconde los precios');
  const nada = String(detalleDimension({ id: 'combustible', lista: [], antiguos: [], texto: 'Sin emergencias' }, AHORA, { precios: DOC }));
  assert.ok(nada.indexOf('tb-precios"') > 0 && nada.indexOf('tb-precios"') < nada.indexOf('tb-mirar'));
  assert.doesNotMatch(String(detalleDimension({ id: 'medicinas', lista: [], antiguos: [], texto: 'x' }, AHORA, { precios: DOC })), /tb-precios/);
  assert.equal(susPrecios('medicinas', AHORA, { precios: DOC }), '', 'tampoco si ese tema solo tiene lo que anotó el equipo');
});

test('elegir cambia solo lo de abajo, y solo atiende a sus dos listas', () => {
  const abajo = { innerHTML: '' }, lista = (precio, value) => ({ target: { dataset: { precio }, value, closest: () => ({ querySelector: () => abajo }) } });
  alElegir({ target: { dataset: {}, value: 'x' } }, DOC);
  assert.equal(abajo.innerHTML, '');
  alElegir(lista('producto', 'glp'), DOC);
  alElegir(lista('depto', '20'), DOC);
  assert.match(texto(abajo.innerHTML), /registro de 6 provincias de Piura/);
  assert.doesNotMatch(abajo.innerHTML, /<select/);
  assert.match(String(vistaPrecios(DOC, AHORA)), /value="glp" selected/, 'y vale la próxima vez que se dibuja');
});
