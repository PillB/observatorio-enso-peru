// «¿De dónde dejó de llegar?», sin navegador: node --test python/tests/js/tablero-cadenas-origen.test.mjs
// Las cifras están escritas a mano y son inventadas. Lo esperado se sacó con lápiz, no corriendo el código.
import assert from 'node:assert/strict';
import test from 'node:test';

const de = (m) => import(new URL(`../../../public/assets/js/tablero/cadenas/${m}.js`, import.meta.url));
const [{ caso, corte, entre, racha, tomas }, { echados, bajando }, { pasos }, vistas, { prepara }] = await Promise.all(['origen-modelo', 'origen-tubos', 'origen-historia', 'origen-vistas', 'pantalla'].map(de));

const lugar = (codigo, nombre, lat, serie, usual) => ({ lugar: codigo, nombre, lat, lon: -76, serie, usual });
const SEMANAS = ['2026-11-22', '2026-11-29', '2026-12-06', '2026-12-13', '2026-12-20', '2026-12-27'];
/** Lima suele mandar 10 y se seca; Junín suele mandar 5 y sube. En las cuatro últimas: Lima 23 de 40, Junín 27 de 20, y 1 sin lugar. Entraron 51 de 60. */
const origen = (cambia = () => {}) => {
  const o = { nodo: 'abasto-papa', semanas: SEMANAS, sinLugar: [0, 0, 0, 0, 0, 1],
    departamentos: [lugar('15', 'Lima', -12, [10, 10, 10, 10, 2, 1], [10, 10, 10, 10, 10, 10]), lugar('12', 'Junín', -11.5, [5, 5, 5, 5, 8, 9], [5, 5, 5, 5, 5, 5])],
    provincias: [lugar('1505', 'Cañete', -13, [3, 3, 3, 3, 1, 0], [3, 3, 3, 3, 3, 3]), lugar('1502', 'Barranca', -10.7, [6, 6, 6, 6, 1, 1], [6, 6, 6, 6, 6, 6])] };
  cambia(o);
  return o;
};
const total = (o) => o.semanas.map((_, i) => o.departamentos.reduce((s, d) => s + d.serie[i], o.sinLugar[i]));
const nodo = (id, nombre, serie, mas = {}) => ({ id, nombre, serie, hoy: { valor: serie.at(-1)[1], fecha: serie.at(-1)[0] }, normal: null, fuente: { institucion: 'Una', url: 'https://ejemplo.pe' }, ...mas });
const PRECIO = nodo('precio-papa', 'Papa, precio', [['2025-12-07', 2], ...SEMANAS.map((f, i) => [f, 3 + i / 100])], { normal: { valor: 1 }, reciente: { fecha: '2026-12-30', valor: 7.25, variedad: 'Papa blanca', indice: 3.1, antes: { fecha: '2026-12-02', valor: 2.65 } } });
const pronostico = (publicable) => ({ nodo: 'precio-papa', corte: '2026-12-27', clase: 'simple', publicable, acierto: { cobertura80: 80 }, semanas: [{ fecha: '2027-01-03', p10: 2, p25: 2.5, p50: 3, p75: 3.5, p90: 4, base: 3 }] });
const doc = (o, publicable = true) => ({ nodos: [nodo('abasto-papa', 'Papa que llega a Lima', SEMANAS.map((f, i) => [f, total(o)[i]])), PRECIO], origenes: [o], pronosticos: [pronostico(publicable)],
  enlaces: [{ id: 'x', de: 'precio-papa', a: 'abasto-papa', evidencia: 'efecto' }] });
const de4 = (o, abre) => corte(o, tomas(o, abre), 5, 4);

// --- La cuenta ------------------------------------------------------------------------------------------------------------

test('cuatro semanas se suman lugar por lugar, y lo que falta en uno no se tapa con lo que sobra en otro', () => {
  const c = de4(origen()), [junin, lima] = c.tomas;
  assert.deepEqual([junin.nombre, junin.hay, junin.usual, junin.falta, junin.demas], ['Junín', 27, 20, 0, 7]);
  assert.deepEqual([lima.nombre, lima.hay, lima.usual, lima.falta, lima.demas], ['Lima', 23, 40, 17, 0]);
  assert.deepEqual([c.hay, c.usual, c.faltaron, Math.round(c.cambio)], [51, 60, 17, -15]);
  assert.deepEqual([c.bajaron.map((d) => d.lugar), c.subieron.map((d) => d.lugar)], [['15'], ['12']]);
});

test('una semana sin dato deja el total sin saber: ni cero ni una suma corta', () => {
  const c = de4(origen((o) => { for (const d of [...o.departamentos, ...o.provincias]) d.serie[4] = null; o.sinLugar[4] = null; }));
  assert.deepEqual([c.hay, c.cambio, caso(c)], [null, null, 'sin-dato']);
  assert.match(vistas.respuesta(c, 'Papa').join(' '), /No se sabe/);
  assert.match(String(vistas.filas(c, '')), /s\/d/);
  assert.doesNotMatch(String(vistas.filas(c, '')), /cad-hay">0</);
});

test('abierto o cerrado, las tomas suman lo que entró, semana por semana', () => {
  for (const abre of ['', '15', '12']) for (let i = 0; i < 6; i += 1) {
    const o = origen(), c = corte(o, tomas(o, abre), i, 1);
    assert.equal(c.tomas.reduce((s, x) => s + x.hay, 0), total(o)[i], `con «${abre}» abierto, semana ${i}`);
  }
});

test('las tomas van de norte a sur y no cambian de sitio; abierta, Lima muestra sus provincias y lo que la fuente no asignó a ninguna', () => {
  const o = origen();
  assert.deepEqual(tomas(o).map((x) => x.nombre), ['Junín', 'Lima', 'Origen no dicho']);
  const suyas = tomas(o, '15').filter((x) => x.depto === '15');
  assert.deepEqual(suyas.map((x) => [x.nombre, x.serie[0], x.usual[0]]), [['Barranca', 6, 6], ['Cañete', 3, 3], ['Lima', 1, 1]]);
});

test('con más departamentos de los que caben, los chicos van en «Otros», con sus nombres', () => {
  const o = origen((x) => { for (let k = 0; k < 8; k += 1) x.departamentos.push(lugar(`2${k}`, `D${k}`, -k, Array(6).fill(4 - k / 4), Array(6).fill(4 - k / 4))); });
  const l = tomas(o), otros = l.at(-1);
  assert.equal(l.length, 9);
  assert.deepEqual([otros.nombre, otros.son], ['Otros', ['D6', 'D7']]);
  assert.equal(otros.serie[0], 2.5 + 2.25);
});

test('una racha cuenta semanas por debajo de la mitad; la mitad justa no entra', () => {
  const z = origen().departamentos[0];
  assert.equal(racha(z, 5), 2);
  assert.equal(racha({ ...z, serie: [10, 10, 10, 4, 5, 1] }, 5), 1);
  assert.equal(racha({ ...z, serie: [10, 10, 10, 4, null, 1] }, 5), 1);
});

test('qué pasó: 5 % es casi lo usual, y un cambio de origen pide que falte la décima parte', () => {
  const c = (cambio, faltaron) => caso({ cambio, faltaron, usual: 100 });
  assert.deepEqual([c(-5, 0), c(-5.1, 20), c(5, 10), c(5.1, 0), c(-4, 10.1), c(null, 0)], ['igual', 'falta', 'igual', 'sobra', 'otro-origen', 'sin-dato']);
});

// --- Los tubos ------------------------------------------------------------------------------------------------------------

const puntos = (d) => d.replace(/[MZ]/g, '').split('L').map((p) => p.trim().split(' ').map(Number));
/** Entre qué alturas (o anchos) abre una franja al empezar y al terminar. */
const extremos = (d, eje) => { const l = puntos(d), n = l.length / 2, par = (a, b) => [l[a][eje], l[b][eje]].sort((x, y) => x - y); return [par(0, 2 * n - 1), par(n - 1, n)]; };
const MEDIDAS = { ancho: 300, alto: 200, k: 1 };

test('un tubo mide lo usual, está lleno hasta lo que mandó y lo vacío queda arriba', () => {
  const c = de4(origen()), d = echados(c, { ...MEDIDAS, en: [40, 100, 180], boca: 150 }), lima = d.tomas[1];
  assert.deepEqual(extremos(lima.vidrio, 1)[0], [80, 120]);
  assert.deepEqual(extremos(lima.lleno, 1)[0], [97, 120]);
  assert.equal(lima.demas, '');
  const junin = d.tomas[0];
  assert.deepEqual([extremos(junin.vidrio, 1)[0], extremos(junin.lleno, 1)[0], extremos(junin.demas, 1)[0]], [[26.5, 53.5], [33.5, 53.5], [26.5, 33.5]]);
});

test('en la boca los tubos quedan pegados, sin encimarse ni dejar huecos, y el tronco mide el total', () => {
  const c = de4(origen()), d = echados(c, { ...MEDIDAS, en: [40, 100, 180], boca: 150 }), llegan = d.tomas.map((x) => extremos(x.vidrio, 1)[1]);
  for (let i = 1; i < llegan.length; i += 1) assert.ok(Math.abs(llegan[i][0] - llegan[i - 1][1]) < 0.11, `${llegan[i - 1]} y ${llegan[i]}`);
  assert.deepEqual(extremos(d.tronco.vidrio, 1)[0].reduce((a, b) => b - a), 60);
  assert.deepEqual(extremos(d.tronco.lleno, 1)[0].reduce((a, b) => b - a), 51);
  assert.equal(d.entra['tronco-alto'], 51);
});

test('si arriba del tronco hay un texto, el tronco baja lo justo para no taparlo', () => {
  const c = de4(origen()), arriba = (libre) => extremos(echados(c, { ...MEDIDAS, en: [40, 100, 180], boca: 150, libre }).tomas[0].vidrio, 1)[1][0];
  assert.equal(arriba(0), 100 - 68 / 2);
  assert.equal(arriba(110), 110);
});

test('en un teléfono la primera fila baja por fuera y ninguna cruza a otra', () => {
  const c = de4(origen()), d = bajando(c, { ancho: 120, alto: 240, en: [20, 80, 140], k: 1, baja: 30 }), x = d.tomas.map((t) => extremos(t.vidrio, 0)[1]);
  assert.equal(x[0][1], 119);
  for (let i = 1; i < x.length; i += 1) assert.ok(Math.abs(x[i][1] - x[i - 1][0]) < 0.11, `${x[i - 1]} y ${x[i]}`);
  assert.deepEqual(extremos(d.tomas[1].lleno, 1)[0], [77, 100]);
});

test('entre dos semanas se mueve el dibujo y no salta a otro lugar', () => {
  const o = origen(), l = tomas(o), a = corte(o, l, 4, 4), b = corte(o, l, 5, 4), m = entre(a, b, 0.5);
  assert.deepEqual([a.tomas[1].hay, b.tomas[1].hay, m.tomas[1].hay], [32, 23, 27.5]);
  assert.equal(m.hay, (55 + 51) / 2);
});

// --- Las palabras ---------------------------------------------------------------------------------------------------------

test('la respuesta nombra el lugar, su cifra y el total', () => {
  const dice = vistas.respuesta(de4(origen()), 'Papa').join(' ');
  for (const parte of ['De los valles de la región Lima', 'mandaron 23\u00a0t y suelen mandar 40\u00a0t', 'llegaron 51\u00a0t de papa en cuatro semanas: 15\u00a0% menos', 'Todo lo que faltó es de ahí', 'Mandó más que de costumbre Junín']) assert.ok(dice.includes(parte), `falta «${parte}» en: ${dice}`);
});

test('si llegó más de lo usual no se busca a quién le faltó', () => {
  const c = de4(origen((o) => { o.departamentos[1].serie = [5, 5, 20, 20, 20, 20]; }));
  assert.equal(caso(c), 'sobra');
  assert.match(vistas.respuesta(c, 'Limón').join(' '), /^No faltó llegó 73\u00a0% más/);
});

test('un salto de precio de después de la última semana se dice; uno chico, no', () => {
  const con = (indice) => String(vistas.despues({ ...PRECIO, hoy: { valor: 2 }, reciente: { ...PRECIO.reciente, indice } }));
  assert.match(con(2.5), /Después cambió.*S\/\u00a07,25/s);
  assert.match(con(1.5), /Después cambió/);
  assert.equal(con(2.49), '');
});

test('el índice de precios no se escribe en soles: nadie lo pagó', () => {
  const o = origen(), a = prepara(doc(o), o), c = de4(o), junto = String(vistas.llegada(c, a.precio, SEMANAS[5])) + String(vistas.tiempo({ x: a.lista[0], precio: a.precio, fechas: SEMANAS, i: 5, n: 4, desde: 3, botones: '', p: a.pronostico }));
  assert.match(junto, /S\/\u00a07,25/);
  assert.doesNotMatch(junto, /3,05/);
  assert.match(junto, /3,0 veces lo usual/); // 3,05 sobre 1, con un decimal como lo escribe la página
  assert.match(vistas.comparado(a.precio, '2026-12-06'), /^51\u00a0% más que lo de un año antes$/); // 3,02 contra 2
});

test('un pronóstico que no ganó su prueba no llega a la pantalla', () => {
  const o = origen();
  assert.equal(prepara(doc(o, false), o).pronostico, undefined);
  assert.equal(prepara(doc(o, true), o).pronostico.clase, 'simple');
  assert.match(String(vistas.tiempo({ x: o.departamentos[0], precio: PRECIO, fechas: SEMANAS, i: 5, n: 4, desde: 3, botones: '' })), /todavía no hay un pronóstico/);
});

test('fuera de rango se dice fuera de rango', () => {
  const con = (dentro) => String(vistas.tiempo({ x: origen().departamentos[0], precio: PRECIO, fechas: SEMANAS, i: 5, n: 4, desde: 3, botones: '', p: { ...pronostico(true), paso: { fecha: '2026-12-30', valor: 5, dentro } } }));
  assert.match(con(false), /30 dic se salió de este rango/);
  assert.match(con(true), /30 dic quedó dentro de este rango/);
});

// --- La historia ----------------------------------------------------------------------------------------------------------

const contada = (o) => pasos(prepara(doc(o), o), 4);
test('la historia va en orden de semanas y cada paso dice su lugar', () => {
  const l = contada(origen());
  assert.deepEqual(l.map((p) => [p.titulo, p.i, p.puesta]), [['De dónde venía', 3, '15'], ['Desde cuándo manda menos', 4, '15'], ['Quién lo cubrió', 5, '12'], ['Y el precio', 5, '']]);
  assert.match(l[1].texto, /semana del 14 dic, la región Lima .* 2\u00a0t de 10\u00a0t/);
  assert.match(l[2].texto, /^Junín mandó .* 4 de cada 10 toneladas/); // 7 de 17
});

test('si el lugar suele entrar a mitad del año, se cuenta desde cuándo le tocaba', () => {
  const l = contada(origen((o) => { o.departamentos[0].usual = [1, 2, 4, 5, 9, 10]; o.departamentos[1].serie = [5, 5, 5, 5, 5, 5]; }));
  assert.deepEqual(l.filter((p) => p.titulo === 'A quién le tocaba').map((p) => [p.i, /10\u00a0t/.test(p.texto)]), [[3, true]]);
  assert.deepEqual(l.map((p) => p.i), [3, 3, 4, 5, 5]); // la historia no vuelve atrás
});

test('si nadie mandó de más, el hueco queda entero y se dice', () => {
  const l = contada(origen((o) => { o.departamentos[1].serie = [5, 5, 5, 5, 5, 5]; }));
  assert.match(l.at(-2).texto, /^Nadie mandó más/);
});

test('ninguna frase dice por qué', () => {
  const casos = [origen(), origen((o) => { o.departamentos[1].serie = [5, 5, 20, 20, 20, 20]; }), origen((o) => { o.departamentos[1].serie = [5, 5, 5, 9, 9, 9]; })];
  for (const o of casos) for (const t of [...contada(o).map((p) => p.texto), ...vistas.respuesta(de4(o), 'Papa')]) assert.doesNotMatch(t, /debid|porque|por (culpa|eso|ello|el|la)\b|caus|provoc|gracias|afect|hizo|hace que/iu);
});
