// «Visores», sin navegador: node --test python/tests/js/tablero-visores.test.mjs
// Los números salen de la copia del 31 de diciembre que está en fixtures/: los publicados se renuevan, y aquí solo se revisa que cumplan.
// El reloj está en el 1 de enero de 2027, el día siguiente al de los datos. Lo atrasado va en tablero-visores-tarde.test.mjs: los
// dibujos leen los datos una sola vez, y en un mismo proceso no se pueden cambiar.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test, { mock } from 'node:test';

mock.timers.enable({ apis: ['Date'], now: Date.parse('2027-01-01T17:00:00Z') });
const PUBLICO = new URL('../../../public/', import.meta.url), JS = new URL('assets/js/tablero/', PUBLICO);
const abre = (u) => JSON.parse(readFileSync(u, 'utf8')), FIJOS = new URL('../fixtures/visores/datos-2026-12-31.json', import.meta.url);
const DATOS = abre(FIJOS), GEO = abre(new URL('assets/tablero/visores/geografia.json', PUBLICO));
const { revisa, revisaGeografia } = await import(new URL('publico/visores-documento.js', JS));
const { pon } = await import(new URL('visores/puesto.js', JS));
pon(revisa(structuredClone(DATOS)), revisaGeografia(GEO, DATOS));
const { lugar } = await import(new URL('publico/visores-pantalla.js', JS));
const { lugarGlobo } = await import(new URL('publico/visores-escenario.js', JS));
const { bajo, cede, libre, medida } = await import(new URL('publico/visores-cabe.js', JS));
const { dibujaTablas, tablas } = await import(new URL('publico/visores-tabla.js', JS));
const X = await import(new URL('publico/visores-textos.js', JS));
const { SUBPESTANAS } = await import(new URL('subpestanas.js', JS));
const con = (cambia) => () => { const d = structuredClone(DATOS); cambia(d); return revisa(d); };
const visor = (id) => X.VISORES.find((v) => v.id === id);
const fila = (id, k, nombre) => tablas(id)[k].filas.find((f) => f[0] === nombre);

test('son diez, con su número, y todos tienen con qué abrir', () => {
  assert.deepEqual(X.VISORES.map((v) => v.id), ['motor', 'rios', 'capas', 'bloques', 'red', 'tablero', 'cascada', 'quiebre', 'loma', 'bifurca']);
  assert.deepEqual(X.VISORES.map((v) => v.n), [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]);
  assert.deepEqual(X.VISORES.filter((v) => !v.listo).map((v) => v.id), []);
});

test('van justo después de Alimentos en el menú', () => {
  const menu = SUBPESTANAS.filter((s) => s.antesDe === 2).map((s) => s.enMenu ?? s.nombre);
  assert.deepEqual(menu, ['Alimentos', 'Visores', 'Combustibles', 'Camas']);
});

test('lo publicado cumple, y no es más viejo que la copia de la prueba', () => {
  const d = abre(new URL('assets/tablero/visores/datos.json', PUBLICO));
  revisaGeografia(GEO, revisa(d));
  assert.ok(d.hoy >= DATOS.hoy, d.hoy);
});

test('un archivo que no cumple no se dibuja, y dice qué le pasa', () => {
  const casos = [
    [(d) => { d.esquema = 3; }, /otra forma/], [(d) => { delete d.hoy; }, /no traen su fecha/], [(d) => { d.pruebas = null; }, /les falta «pruebas»/],
    [(d) => { d.bloques.precio.fuente = ''; }, /«precio» no dice qué es o de dónde sale/], [(d) => { d.bloques.precio.estado = 'quizá'; }, /estado que no se conoce: quizá/],
    [(d) => { d.bloques.precio.hasta = 'ayer'; }, /no dice hasta qué día llega/], [(d) => { d.bloques.precio.hasta = '2027-01-01'; }, /después del 2026-12-31/],
    [(d) => { d.bloques.precio.tope = 0; }, /cuántos días aguanta/],
  ];
  for (const [cambia, dice] of casos) assert.throws(con(cambia), dice);
});

test('ninguna fecha del futuro, tampoco la de una regla de compra', () => {
  assert.throws(con((d) => { d.periodo.precio[2] = '2027-01-10'; }), /datos\.periodo\.precio\.2 trae una fecha del futuro: 2027-01-10/);
  assert.doesNotThrow(con((d) => { d.periodo.precio[2] = '2027-01-01'; }), 'el día siguiente sí: la semana cierra ese día');
  assert.throws(con((d) => { d.historia.parecidas.gatillo = { dia: '2027-01-24' }; }), /gatillo\.dia trae una fecha del futuro: 2027-01-24/);
});

test('«La bifurcación» cuenta lo que pasó otras veces y no dice qué comprar', () => {
  const v = X.VISORES.find((x) => x.id === 'bifurca'), dicho = (t) => (typeof t === 'function' ? t() : t ?? '');
  const todo = v.escenas.flatMap((e) => [e.l, e.s, e.d]).map(dicho).join(' ');
  assert.equal(v.escenas.filter((e) => e.si !== false).length, 3);
  assert.match(todo, /Ocho semanas después/);
  assert.doesNotMatch(todo, /compre|conviene|decida|otro origen|regla propuesta/i);
});

test('el mapa tiene que traer el camino de cada provincia que manda', () => {
  const falta = structuredClone(GEO), u = DATOS.rios.r[0].u;
  delete falta.rutas[u];
  assert.throws(() => revisaGeografia(falta, DATOS), new RegExp(`la ruta de ${DATOS.rios.r[0].n}`));
});

test('la dirección abre el visor y la escena, y lo que no existe abre el primero', () => {
  const de = (r) => { const { visor: v, escena } = lugar(r); return [v.id, escena]; };
  assert.deepEqual([de('motor/3'), de('bifurca'), de('rios/1')], [['motor', 2], ['bifurca', 0], ['rios', 0]]);
  assert.deepEqual([de(''), de('nada/2'), de('motor/99'), de('motor/0'), de('motor/x')], Array(5).fill(['motor', 0]));
});

test('las escenas sin datos se quitan, y un visor sin escenas no está listo', () => {
  const [a, b, c] = X.quedan([{ listo: 1, escenas: [{ si: 0 }, { si: 5 }, {}] }, { listo: true, escenas: [{ si: false }] }, { listo: false, escenas: [{}] }]);
  assert.deepEqual([a.escenas.length, a.listo, b.listo, c.listo], [2, true, false, false]);
});

test('cada visor tiene su tabla, con los números de los datos', () => {
  for (const v of X.VISORES) assert.ok(tablas(v.id).length && tablas(v.id).every((t) => t.filas.every((f) => f.length === t.columnas.length)), v.id);
  assert.deepEqual(fila('motor', 0, 'Las dos a la vez'), ['Las dos a la vez', '43', '146']);
  assert.deepEqual(fila('bloques', 0, 'Jaén').slice(3, 4), ['+127 %']);
  assert.deepEqual(fila('bifurca', 0, 'Más de 10 % abajo'), ['Más de 10 % abajo', '68', 'de 55 a 82', '35']);
  const lima = DATOS.regiones.find((r) => r.n === 'Lima');
  assert.equal(fila('cascada', 0, 'Lima')[3].replace(/\D/g, ''), String(Math.round(lima.t[0] - lima.t[1])));
});

test('en las tablas, un dato que falta es «s/d», y nunca un cero', () => {
  const sin = tablas('capas')[0].filas.filter((f) => f[5] === 's/d').length, con_ = Object.keys(DATOS.capas.alimento).length;
  assert.equal(sin, tablas('capas')[0].filas.length - con_);
  assert.doesNotMatch(X.VISORES.map((v) => String(dibujaTablas(v.id))).join(''), /undefined|NaN|null|\[object/);
});

test('cada visor dice de cuándo es: el más viejo de los datos que usa', () => {
  assert.deepEqual(X.sello(visor('motor'), visor('motor').escenas[0]), { texto: 'Medido · datos al 31 oct 2026', clase: 'medido' });
  assert.deepEqual(X.sello(visor('red')), { texto: 'Pruebas propias · revisadas el 1 ene 2027', clase: 'prueba' });
  const supuesto = visor('rios').escenas.find((s) => s.marca === 'supuesto');
  assert.match(X.sello(visor('rios'), supuesto).texto, /^Supuesto, no medido/);
  assert.deepEqual(X.encabezado(), { texto: 'Papa en Lima. Precio de semanas completas, hasta el 27 dic 2026.', tarde: false,
    mas: ' Aparte, semana incompleta: S/ 4,67, 4 días al 31 dic 2026. Se muestra la papa porque, entre lo que más entra a Lima, es el alza que más pesa.' });
});

test('los tres números de alza que no son el mismo lo dicen en los tres visores, y ninguno se llama pronóstico', () => {
  for (const id of ['motor', 'quiebre', 'bifurca']) assert.match(X.T(visor(id), visor(id).debajo, {}), /\(17, 23 y 20 de cada 100\) son tres cuentas distintas.*Ninguna es un pronóstico/s);
});

test('«El motor» y «El punto de quiebre» dicen qué semanas cuenta cada uno: 17 y 23 no son las mismas', () => {
  const hoy = (id, h = {}) => visor(id).escenas.at(-1).s(h);
  assert.match(hoy('motor'), /De cada 100 semanas sin ninguna de las dos señales, 17 /);
  assert.match(hoy('quiebre'), /Con precio y llegada parecidos, 23 de cada 100 /);
  const con = (barato, bajan) => hoy('motor', { otras: { barato, bajan } });
  assert.match(con(true, false), /semanas con precio barato para su año, 38 /);
  assert.match(con(false, true), /semanas en que llegaba menos, 15 /);
  assert.match(con(true, true), /semanas con las dos señales a la vez, 43 /);
});

test('el globo no se sale por los lados ni por arriba', () => {
  assert.deepEqual(lugarGlobo({ x: 200, y: 300, w: 100, h: 40, ancho: 400 }), { left: 150, top: 242 });
  assert.deepEqual(lugarGlobo({ x: 5, y: 20, w: 100, h: 40, ancho: 400 }), { left: 8, top: 42 });
  assert.equal(lugarGlobo({ x: 395, y: 300, w: 100, h: 40, ancho: 400 }).left, 292);
});

test('el dibujo toma el alto que queda hasta el borde de la ventana, y nunca menos de lo que se lee', () => {
  assert.equal(libre({ alto: 768, tope: 180 }), 578);
  assert.equal(libre({ alto: 390, tope: 350 }), 260); // un teléfono echado: se ve entero al bajar
  assert.equal(libre({ alto: 240, tope: 350 }), 230); // y nunca es más alto que la ventana
});

test('en el teléfono el dibujo se achata hasta 400 antes de angostarse; en una laptop guarda su forma', () => {
  const tel = (queda) => medida({ tel: true, ancho: 366, queda }).H;
  assert.deepEqual([tel(Infinity), tel(470), tel(430), tel(400), tel(300)], [470, 470, 430, 400, 400]);
  assert.equal(medida({ tel: true, ancho: 732, queda: 860 }).H, 430, 'cuenta con el ancho de la pantalla');
  assert.deepEqual(medida({ tel: false, ancho: 800, queda: 200 }), { W: 850, H: 490 });
  assert.deepEqual([bajo({ tel: true, ancho: 366 }), bajo({ tel: false, ancho: 850 })], [400, 490]);
});

test('la sección de abajo entra entera si se ve más del 80 %; si se ve menos, no le quita nada al dibujo', () => {
  assert.equal(cede({ alto: 900, desde: 710, mide: 200 }), 10);
  assert.equal(cede({ alto: 900, desde: 690, mide: 200 }), 0, 'ya entra');
  assert.equal(cede({ alto: 900, desde: 750, mide: 200 }), 0, 'se ve el 75 %');
});
