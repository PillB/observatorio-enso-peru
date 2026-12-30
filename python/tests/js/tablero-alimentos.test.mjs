// «Alimentos y combustibles», sin navegador: node --test python/tests/js/tablero-alimentos.test.mjs
// Las respuestas esperadas salen de casos escritos a mano, no del cálculo que se prueba.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const PUBLICO = new URL('../../../public/', import.meta.url), JS = new URL('assets/js/tablero/', PUBLICO);
const { capa, panorama, pedido, TEMAS, vigente } = await import(new URL('publico/alimentos-modelo.js', JS));
const { revisa, revisaMapa } = await import(new URL('publico/alimentos-documento.js', JS));
const { departamento, secciones } = await import(new URL('publico/alimentos-vistas.js', JS));
/** Las tres secciones con la vista de siempre: nada quitado. ``quita``: temas que la persona quitó. */
const vista = (p, { tema = '', depto = '24', geo = { pais: null, falla: '' }, quita = [] } = {}) => secciones({ p, tema, depto, geo }, (lista, todas) => ({ son: todas.filter((x) => !quita.includes(x.id)), pie: '' }));
const temas = (p, tema) => vista(p, { tema })['ali-temas'].cuerpo;
const mapa = (p, tema, geo) => vista(p, { tema, geo })['ali-mapa'].cuerpo;
const ranking = (p, depto) => vista(p, { depto })['ali-orden'].cuerpo;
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

test('las vías se miden por las entradas propias: ninguna, alguna, la mitad, todas o sin carretera', () => {
  const con = (...e) => nivel('acceso', { acceso: { red: 'conectado', entradas: e.map(via) } });
  assert.deepEqual([con('abierta', 'restringida', 'abierta'), con('cerrada', 'abierta', 'abierta'), con('cerrada', 'abierta'), con('cerrada', 'cerrada', 'abierta')], [0, 1, 2, 2]);
  assert.equal(con('cerrada'), 3);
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
  const todo = { acceso: { red: 'conectado', entradas: [via('cerrada')] }, canasta: { familia: 1, anual: 20, ciudad: 'X', serie: [1, 1] }, emergencia: ley, produccion: { valor: 0, caidas: [caida, caida, caida] }, cultivos: [AREA(0, 90)] };
  const p = panorama(doc([sano('15'), sano('24', todo)]), HOY), c = capa(p, '');
  assert.deepEqual([p.maximo, p.filas[0].suma, c.deptos.get('24').tramo, c.deptos.get('15').tramo], [11, 11, 5, 0]);
});

test('lo aislado va primero aunque otro sume más', () => {
  const p = panorama(doc([sano('15', { produccion: { valor: 0, caidas: [caida, caida, caida] }, cultivos: [AREA(0, 50)] }), sano('24', { acceso: { red: 'conectado', entradas: [via('cerrada')] } })]), HOY);
  assert.deepEqual(p.filas.map((f) => [f.codigo, f.suma]), [['24', 3], ['15', 4]]);
});

test('una fuente vence al terminar su plazo, contado en Lima', () => {
  const f = { datosHasta: '2026-12-29', maxDias: 2 };
  assert.deepEqual([vigente(f, Date.parse('2027-01-01T04:59:00Z')), vigente(f, Date.parse('2027-01-01T05:01:00Z'))], [true, false]);
});

const puesto = (p, codigo) => p.filas.findIndex((f) => f.codigo === codigo) + 1;
test('que las vías venzan no baja a quien se quedó sin entrada: sigue primero, con su fecha y «sin confirmar»', () => {
  for (const dias of [0, 2, 4, 12, 400]) assert.equal(puesto(panorama(DOC, HOY + dias * DIA), '24'), 1, `a los ${dias} días`);
  const p = panorama(DOC, Date.parse('2027-01-03T15:00:00Z')), tumbes = p.filas[0];
  assert.deepEqual([p.temas[0].atrasado, tumbes.aislado, tumbes.temas.acceso.nivel, p.maximo], [true, true, 3, 11]);
  assert.match(p.frase, /al 30 dic y sin confirmar desde entonces: Tumbes tiene muy alta probabilidad/);
  assert.match(plano(departamento(p, '24')), /única entrada nacional está cerrada; al 30 dic, sin confirmar/);
  assert.match(plano(temas(p, '')), /Atrasado MTC/);
  assert.match(plano(ranking(p, '24')), /Vías al 30 dic/);
});

test('un «sin cierre» vencido ya no se afirma: queda sin dato, no en verde', () => {
  const con = (fecha) => panorama(doc([sano('15')], { fuentes: DOC.fuentes.map((f) => ({ ...f, datosHasta: f.id === 'acceso' ? fecha : '2026-12-30' })) }), HOY).filas[0];
  assert.deepEqual([con('2026-12-30').temas.acceso.nivel, con('2026-12-20').temas.acceso.nivel, con('2026-12-20').faltan], [0, null, ['Vías de acceso']]);
});

test('solo un reporte más nuevo quita la alerta de las vías', () => {
  const con = (estado, fecha) => panorama(doc([sano('24', { acceso: { red: 'conectado', entradas: [via(estado)] } })], { fuentes: DOC.fuentes.map((f) => ({ ...f, datosHasta: f.id === 'acceso' ? fecha : '2027-01-05' })) }), Date.parse('2027-01-05T15:00:00Z')).filas[0].temas.acceso.nivel;
  assert.deepEqual([con('cerrada', '2026-12-30'), con('abierta', '2027-01-05')], [3, 0]);
});

test('todas las entradas restringidas no es verde, y se dice cuántas', () => {
  const con = (...e) => panorama(doc([sano('17', { acceso: { red: 'conectado', entradas: e.map(via) } })]), HOY).filas[0].temas.acceso;
  assert.deepEqual(con('restringida', 'restringida', 'restringida'), { nivel: 1, dice: 'sus 3 entradas, restringidas' });
  assert.deepEqual(con('restringida', 'abierta', 'abierta'), { nivel: 0, dice: '1 de 3 entradas restringidas; ninguna cerrada' });
  assert.deepEqual(con('cerrada', 'restringida', 'restringida', 'abierta').dice, '1 de 4 entradas cerradas; 2 restringidas');
  const real = panorama(DOC, HOY).filas.find((f) => f.codigo === '17').temas.acceso; // con el reporte del MTC del 30 de diciembre
  assert.deepEqual([real.nivel, real.dice], [1, 'sus 3 entradas, restringidas']);
});

const IDS = TEMAS.flatMap((t) => t.fuentes), copia = (cambia) => { const d = structuredClone(DOC); cambia(d); return revisa(d, IDS); };
const de = (d, codigo) => d.departamentos.find((x) => x.codigo === codigo);
test('si falta un departamento, un estado o una fecha, la página lo dice y no calcula', () => {
  assert.throws(() => copia((d) => d.departamentos.splice(d.departamentos.findIndex((x) => x.codigo === '24'), 1)), /no trae Tumbes/);
  assert.throws(() => copia((d) => d.departamentos.push(d.departamentos[0])), /repite un departamento/);
  assert.throws(() => copia((d) => { de(d, '20').acceso.entradas[0].estado = 'quizá'; }), /Piura trae un estado desconocido/);
  assert.throws(() => copia((d) => { de(d, '24').acceso.entradas = []; }), /Tumbes no trae sus entradas/);
  assert.throws(() => copia((d) => { d.fuentes[0].datosHasta = '30/12/2026'; }), /«acceso» no trae hasta qué día/);
  assert.throws(() => revisa({}, IDS), /otro formato/);
});

test('un número vacío se lee «sin dato», no «0 %», y una lista de cultivos vacía no detiene la página', () => {
  const p = panorama(copia((d) => { de(d, '17').canasta.anual = null; de(d, '17').cultivos = []; de(d, '20').inseguridad = null; }), HOY), t = p.filas.find((f) => f.codigo === '17');
  assert.deepEqual([t.temas.alimentos.nivel, t.temas.alimentos.dice, t.temas.cultivos.nivel], [null, 'sin dato del alza de precios', null]);
  assert.match(plano(departamento(p, '17')), /Sin dato del alza de precios/);
  assert.match(plano(departamento(p, '20')), /sin dato de inseguridad alimentaria/);
});

test('el mapa que llega con otra forma se rechaza al pedirlo', () => {
  const bueno = JSON.parse(readFileSync(new URL('assets/peru-map.json', PUBLICO), 'utf8'));
  assert.equal(revisaMapa(bueno), bueno);
  for (const malo of [{}, null, { ...bueno, departments: bueno.departments.slice(1) }]) assert.throws(() => revisaMapa(malo), /otra forma/);
});

test('se nombra lo que dio el nivel: el cultivo, su categoría y la inseguridad alimentaria', () => {
  const temasDe = (codigo) => panorama(DOC, HOY).filas.find((f) => f.codigo === codigo).temas;
  assert.match(temasDe('21').cultivos.dice.replace(/\u00a0/g, ' '), /^quinua, 82 % de su área en riesgo muy alto$/);
  assert.match(temasDe('20').alimentos.dice, /alza de precios de todo el consumo.*que sube un nivel$/);
  assert.doesNotMatch(temasDe('24').alimentos.dice, /sube un nivel/); // 28,6 % no pasa del corte
  assert.match(plano(departamento(panorama(DOC, HOY), '23')), /Ningún alimento básico con una caída grave.*El nivel no mira ese total/);
});

test('nada dice «aislado», y de Arequipa ni siquiera la probabilidad', () => {
  const cerrado = { acceso: { red: 'conectado', entradas: [via('cerrada'), via('cerrada')] } }, p = panorama(doc([sano('04', cerrado), sano('24', cerrado)]), HOY);
  const [aqp, tum] = ['04', '24'].map((c) => p.filas.find((f) => f.codigo === c).temas.acceso.dice);
  assert.equal(aqp, 'sus 2 entradas nacionales están cerradas');
  assert.equal(tum, 'muy alta probabilidad de aislamiento: sus 2 entradas nacionales están cerradas');
  assert.match(p.frase, /^Según nuestro cálculo: Tumbes tiene muy alta probabilidad de aislamiento por carretera; Arequipa tiene cerradas/);
  for (const c of ['04', '24']) assert.doesNotMatch(plano(departamento(p, c)) + plano(ranking(p, c)) + plano(mapa(p, '', { pais: null, falla: '' })), /aislad[oa]/i);
});

test('el mapa usa las palabras de su leyenda y marca también «Vigilar»', () => {
  const geo = { pais: JSON.parse(readFileSync(new URL('assets/peru-map.json', PUBLICO), 'utf8')), falla: '' }, dibujo = String(mapa(panorama(DOC, HOY), 'acceso', geo));
  assert.match(dibujo, /<title>Tumbes: muy alto, /);
  assert.doesNotMatch(dibujo, /: (rojo|naranja|amarillo|sin aviso)/);
  assert.match(dibujo, /class="tb-marca tb-en-1">●/);
});

test('un botón sin elegir dice «false», no vacío', () => {
  const p = panorama(DOC, HOY), t = String(temas(p, 'acceso')) + ranking(p, '24');
  assert.doesNotMatch(t, /aria-pressed=""/);
  assert.deepEqual([(t.match(/aria-pressed="true"/g) || []).length, (t.match(/aria-pressed="false"/g) || []).length], [2, 28]);
});

test('con todo atrasado no queda ningún departamento en verde', () => {
  const p = panorama(DOC, HOY + 900 * DIA);
  assert.equal(p.maximo, 3); // solo persisten las vías cerradas
  assert.ok([...capa(p, '').deptos.values()].every((v) => v === null || v.tramo > 0));
});

test('la foto publicada cuadra: 25 departamentos, áreas que suman 100 y la serie que termina en la canasta', () => {
  assert.equal(new Set(DOC.departamentos.map((d) => d.codigo)).size, 25);
  for (const d of DOC.departamentos) {
    assert.equal(d.canasta.serie.length, DOC.nacional.meses.length, d.codigo);
    assert.equal(d.canasta.serie.at(-1), d.canasta.familia, d.codigo);
    for (const c of d.cultivos || []) assert.ok(Math.abs(c.bajo + c.medio + c.alto + c.muyAlto - 100) < 0.5, `${d.codigo} ${c.cultivo}`);
  }
  for (const f of DOC.fuentes) assert.match(f.url, /^https:\/\/[\w.]+\.gob\.pe\//);
  assert.deepEqual(TEMAS.flatMap((t) => t.fuentes).sort(), DOC.fuentes.map((f) => f.id).sort());
  const canasta = (c) => DOC.departamentos.find((d) => d.codigo === c).canasta.familia;
  assert.ok(canasta('15') < canasta('07'), 'Lima lleva sus provincias, más baratas que la capital; Callao, no');
});

test('la dirección lleva departamento y tema en cualquier orden, y lo que no existe se ignora', () => {
  assert.deepEqual(['20/cultivos', 'cultivos', '20', '99/nada', '', 'constructor'].map((r) => Object.values(pedido(r))), [['20', 'cultivos'], ['', 'cultivos'], ['20', ''], ['', ''], ['', ''], ['', '']]);
});

test('en el menú va entre «Cómo amaneció» y «Lo que viene», también si la cuenta no ve una de las dos', () => {
  const lista = [{ id: 'dengue', nombre: 'Dengue' }, { id: 'ali', nombre: 'Ali', antesDe: 2 }], de = (ve) => renglones(ve, lista).map((r) => r.nombre);
  assert.deepEqual(de([1, 2, 3, 4]), ['Cómo amaneció', 'Ali', 'Lo que viene', 'Detalle', 'Indicadores', 'Datos públicos']);
  assert.deepEqual([de([2]), de([1, 4]), renglones([1], [])].map((x) => x.map((y) => y.nombre ?? y)), [['Ali', 'Lo que viene', 'Datos públicos'], ['Cómo amaneció', 'Ali', 'Indicadores', 'Datos públicos'], ['Cómo amaneció']]);
});

test('plegada, cada sección dice lo que no se puede dejar de saber, y su color es el peor', () => {
  const p = panorama(DOC, HOY), son = vista(p), solos = p.filas.filter((f) => f.temas.acceso.nivel === 3).map((f) => f.nombre);
  assert.deepEqual(solos, ['Tumbes']);
  assert.deepEqual(son['ali-mapa'].resumen(), [['1', 'departamento sin entrada nacional abierta', true]]);
  assert.deepEqual([son['ali-temas'].rango, son['ali-mapa'].rango, son['ali-orden'].rango], [3, 3, 3]);
  assert.deepEqual(son['ali-temas'].resumen().filter(([, , alerta]) => alerta).map(([, que]) => que), ['entradas a departamentos cerradas']);
  assert.deepEqual(son['ali-orden'].resumen().map(([quien, , alerta]) => [quien, alerta])[0], ['Tumbes', true]);
  const cultivos = vista(p, { tema: 'cultivos' })['ali-mapa'];
  assert.equal(cultivos.rango, 2, 'el color es el del tema que se mira, no el de la suma');
  assert.deepEqual(cultivos.resumen(), [['Alto', 'lo peor en riesgo de cultivos por clima']]);
});

test('un tema que se quita sale de la lista y sigue en el mapa y en la suma; el que está en rojo se declara rojo', () => {
  const p = panorama(DOC, HOY), pesos = {};
  secciones({ p, tema: '', depto: '24', geo: { pais: null, falla: '' } }, (lista, todas) => { for (const x of todas) pesos[x.id] = x.gravedad; return { son: todas, pie: '' }; });
  assert.deepEqual(pesos, { acceso: 2, alimentos: 1, combustible: 1, produccion: 0, cultivos: 1 });
  const con = vista(p), sin = vista(p, { quita: ['cultivos'] });
  assert.match(plano(con['ali-temas'].cuerpo), /Riesgo de cultivos por clima/);
  assert.doesNotMatch(plano(sin['ali-temas'].cuerpo), /Riesgo de cultivos por clima/);
  assert.equal(String(sin['ali-orden'].cuerpo), String(con['ali-orden'].cuerpo));
  assert.match(plano(sin['ali-temas'].resumen().map(([, que]) => que).join()), /cultivo en riesgo muy alto/, 'plegada, la tira no calla lo que se quitó');
});
