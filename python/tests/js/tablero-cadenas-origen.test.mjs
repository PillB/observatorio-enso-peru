// «¿De dónde dejó de llegar?», sin navegador: node --test python/tests/js/tablero-cadenas-origen.test.mjs
// Las cifras están escritas a mano y son inventadas. Lo esperado se sacó con lápiz, no corriendo el código.
import { readdirSync, readFileSync } from 'node:fs';
import assert from 'node:assert/strict';
import test, { mock } from 'node:test';

const de = (m) => import(new URL(`../../../public/assets/js/tablero/cadenas/${m}.js`, import.meta.url));
const [{ caso, corte, entre, racha, salto, tomas, usualDe }, { bajando, cifraEn, echados }, { pasos }, dice, vistas, { tiempo }, { arriba, conDocumento, mirado, noticia, pagina, prepara }, caminos, { mapa }, { CADA, COPIA, elMasNuevo, ROBOT, trae, vigila }, { anos, porAno }, { pagina: delPuesto }, { pagina: deLaChacra }, { pagina: delViaje }, { prepara: preparaViaje }, { pagina: deTodo }] = await Promise.all(['origen-modelo', 'origen-tubos', 'origen-historia', 'origen-dice', 'origen-vistas', 'origen-semanas', 'pantalla', 'origen-caminos', 'origen-mapa', 'datos', 'origen-anos', 'puesto', 'chacra', 'viaje', 'viaje-modelo', 'todo'].map(de));

const lugar = (codigo, nombre, lat, serie, usual) => ({ lugar: codigo, nombre, lat, lon: -76, serie, usual });
const AHORA = Date.parse('2027-01-01T12:00:00Z');
const SEMANAS = ['2026-11-22', '2026-11-29', '2026-12-06', '2026-12-13', '2026-12-20', '2026-12-27'], DOMINGO = SEMANAS[5];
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
const PRECIO = nodo('precio-papa', 'Papa, precio', [['2025-12-07', 2], ...SEMANAS.map((f, i) => [f, 3 + i / 100])], { maxDias: 14, normal: { valor: 1 }, reciente: { fecha: '2026-12-30', valor: 7.25, variedad: 'Papa blanca', indice: 3.1, antes: { fecha: '2026-12-02', valor: 2.65 }, normal: { valor: 2.5 } } });
const pronostico = (publicable) => ({ nodo: 'precio-papa', corte: '2026-12-27', clase: 'simple', publicable, motivo: publicable ? undefined : 'lo del 2026-12-30 se salió', acierto: { cobertura80: 80 }, semanas: [{ fecha: '2027-01-03', p10: 2, p25: 2.5, p50: 3, p75: 3.5, p90: 4, base: 3 }] });
const doc = (o, publicable = true) => ({ nodos: [nodo('abasto-papa', 'Papa que llega a Lima', SEMANAS.map((f, i) => [f, total(o)[i]])), { ...PRECIO }], origenes: [o], caminos: [], pronosticos: [pronostico(publicable)],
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

test('si la última semana viene sin dato, lo de después sigue diciendo después de cuándo', () => {
  const o = origen(), d = doc(o); d.nodos[0].hoy = { valor: null, fecha: DOMINGO, motivo: 'faltan días' }; d.nodos[0].sueltos = SUELTOS; d.nodos[1].reciente = { ...PRECIO.reciente, indice: 6 };
  const a = prepara(d, o, AHORA);
  assert.deepEqual([a.nodo.hoy.fecha, a.hace], [DOMINGO, 5]);
  assert.match(String(vistas.despues(a)), /Después del 27 dic\./);
});

test('una semana sin dato deja el total sin saber: ni cero ni una suma corta', () => {
  const c = de4(origen((o) => { for (const d of [...o.departamentos, ...o.provincias]) d.serie[4] = null; o.sinLugar[4] = null; }));
  assert.deepEqual([c.hay, c.cambio, caso(c)], [null, null, 'sin-dato']);
  assert.match(dice.respuesta(c, DOMINGO).join(' '), /^Faltan días el mercado no los reportó todos en cuatro semanas/);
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
  const c = (cambio, faltaron, suele = null) => caso({ cambio, faltaron, usual: 100, suele });
  assert.deepEqual([c(-5, 0), c(-5.1, 20), c(5, 10), c(5.1, 0), c(-4, 10.1), c(null, 0)], ['igual', 'falta', 'igual', 'sobra', 'otro-origen', 'sin-dato']);
  // La cebolla se mueve de −9 a 10 % casi siempre: −5,1 no es que falte. Y a una que solo suele subir no se le dice que faltó por llegar lo usual.
  assert.deepEqual([c(-5.1, 0, [-9, 10]), c(-9.1, 0, [-9, 10]), c(9.9, 0, [-9, 10]), c(-2, 0, [3, 14]), c(-5.1, 0, [3, 14]), c(4, 0, [-9, 3])], ['igual', 'falta', 'igual', 'igual', 'falta', 'igual']);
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

test('la cifra de Lima no se sale de lo lleno: se acorta y, si tampoco cabe, baja', () => {
  assert.deepEqual([80, 79.9, 56, 55.9, 0].map(cifraEn), ['', 'corta', 'corta', 'fuera', 'fuera']);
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

test('el nombre de un botón es lo que dice: nada se lee distinto de lo que se ve', () => {
  const c = de4(origen()), con = { ...c, tomas: c.tomas.map((x) => ({ ...x, cerrada: x.lugar === '15' ? 1 : 0 })) }, todo = String(vistas.filas(con, '15')) + String(vistas.llegada(con, PRECIO, DOMINGO));
  assert.doesNotMatch(todo, /<button[^>]*aria-label/);
  const fila = [...todo.matchAll(/<button.*?<\/button>/gs)].map(([b]) => b.replace(/<svg.*?<\/svg>/gs, '').replace(/<i>.*?<\/i>/g, '').replace(/<[^>]+>/g, '')).find((b) => b.includes('Región Lima'));
  assert.equal(fila, 'Región Lima: mandó 23t, suele mandar 40t, diferencia −17, con una vía cortada en su camino');
});

// --- Las palabras ---------------------------------------------------------------------------------------------------------

const todo = (c, fecha = DOMINGO) => dice.respuesta(c, fecha).join(' ');
test('la respuesta nombra el lugar y cierra la cuenta en toneladas: lo que faltó, lo que bajó uno y lo que pusieron otros', () => {
  const texto = todo(de4(origen())); // Lima −17, Junín +7, sin lugar +1: faltan 9 de 60
  for (const parte of ['De los valles de la región Lima', 'mandaron 23\u00a0t y suelen mandar 40\u00a0t', 'Faltaron 9\u00a0t. La región Lima mandó 17\u00a0t menos; Junín puso 7\u00a0t de más.']) assert.ok(texto.includes(parte), `falta «${parte}» en: ${texto}`);
  assert.doesNotMatch(texto, /de cada 10/); // 17 es más que 9: como parte de «lo que faltó» no se puede leer
});

test('si ninguno explica la mitad de lo que bajó, el titular no nombra a uno', () => {
  const con = (ica) => de4(origen((o) => { o.departamentos.push(lugar('11', 'Ica', -14, [9, 9, 9, 9, 9, 9 - ica[0]], [9, 9, 9, 9, 9, 9]), lugar('04', 'Arequipa', -16, [9, 9, 9, 9, 9, 9 - ica[1]], [9, 9, 9, 9, 9, 9])); }));
  assert.match(todo(con([9, 8])), /^De los valles de la región Lima/); // 17 de 34: la mitad justa todavía es de uno
  const varios = con([9, 9]);
  assert.match(todo(varios), /^De varios lugares la región Lima, Ica y Arequipa mandaron 35\u00a0t menos/);
  // Uno manda en el titular y otros también bajaron: se cuentan, para que no parezca el único. 17 y 8; con otro más, 17, 8 y 3.
  assert.match(todo(con([0, 8])), / La región Lima mandó 17\u00a0t menos; Arequipa, 8\u00a0t menos; Junín puso/);
  assert.match(todo(con([3, 8])), / La región Lima mandó 17\u00a0t menos; otros 2 lugares, 11\u00a0t menos; Junín puso/);
  assert.doesNotMatch(todo(con([0, 8])) + todo(varios), /[Ss]olo/);
  const cuatro = de4(origen((o) => { for (const k of [1, 2, 3]) o.departamentos.push(lugar(`0${k}`, `D${k}`, -k, [9, 9, 9, 9, 9, k], [9, 9, 9, 9, 9, 9])); }));
  assert.match(todo(cuatro), /^De varios lugares la región Lima, D1 y otros 2 mandaron 38\u00a0t menos/); // 17, 8, 7 y 6
});

test('si llegó más de lo usual no se busca a quién le faltó', () => {
  const c = de4(origen((o) => { o.departamentos[1].serie = [5, 5, 20, 20, 20, 20]; }));
  assert.equal(caso(c), 'sobra');
  assert.match(todo(c), /^Llegó de más 104\u00a0t, y suelen ser 60\u00a0t/);
  assert.match(todo(de4(origen((o) => { o.departamentos[0].serie = [10, 10, 40, 40, 40, 40]; }))), / La región Lima y Junín mandaron [\d.]+\u00a0t más que de costumbre\./); // empieza frase
});

test('una sola semana con feriado avisa; cuatro, o una sin feriado, no', () => {
  const o = origen(), una = corte(o, tomas(o), 5, 1);
  assert.match(todo(una, '2026-12-27'), /semana de Navidad/);
  assert.match(todo(una, '2027-01-03'), /semana de Año Nuevo/);
  assert.match(todo(una, '2026-12-31'), /semana de Navidad/); // del 25 al 31
  for (const fecha of ['2026-12-20', '2027-01-10', '2026-04-12', '2027-04-04', '2049-04-25']) assert.doesNotMatch(todo(una, fecha), /feriado/);
  // Pascua cae el 5 de abril de 2026, el 28 de marzo de 2027, el 31 de marzo de 2024 y el 18 de abril de 2049; el 28 de julio de 2026 es martes.
  for (const [fecha, cual] of [['2026-04-05', 'Semana Santa'], ['2027-03-28', 'Semana Santa'], ['2024-03-31', 'Semana Santa'], ['2049-04-18', 'Semana Santa'], ['2026-08-02', 'Fiestas Patrias']]) assert.match(todo(una, fecha), new RegExp(`Es la semana de ${cual}: un feriado`));
  assert.doesNotMatch(todo(de4(o), '2026-12-27'), /feriado/);
});

const segunda = (o, precio = PRECIO, i = 5) => dice.segunda(corte(o, tomas(o), i, 4), precio, SEMANAS[i], i === 5);
test('el segundo renglón pone lo que llega al lado de lo que cuesta, con una sola vara', () => {
  assert.equal(segunda(origen()), 'Llega 15\u00a0% menos y cuesta unas 3 veces lo usual en esta época.'); // el 30 dic, 7,25 sobre 2,5; la semana, 3,05 sobre 1
  assert.equal(segunda(origen(), { ...PRECIO, reciente: { ...PRECIO.reciente, normal: { valor: 1.45 } } }), 'Llega 15\u00a0% menos y cuesta unas 5 veces lo usual en esta época.'); // manda el último día, no la semana
  assert.equal(segunda(origen(), { ...PRECIO, usuales: SEMANAS.map((f) => [f, 2]) }, 4), 'Llegó 8\u00a0% menos y costaba 52\u00a0% más que lo usual en esta época.'); // 55 de 60; 3,04 sobre 2
  const sinVara = { ...PRECIO, normal: null, reciente: { ...PRECIO.reciente, normal: null } };
  assert.equal(segunda(origen(), { ...sinVara, usuales: [[DOMINGO, null]], serie: [['2025-12-28', 6.1], ...PRECIO.serie.slice(1)] }), 'Llega 15\u00a0% menos que lo usual en esta época y cuesta 50\u00a0% menos que lo de un año antes.');
  assert.equal(segunda(origen(), { ...sinVara, usuales: [] }), 'Llega 15\u00a0% menos que lo usual en esta época.');
});

test('«lo usual» dice con qué se compara cada cosa, como lo trae el documento: el precio no va contra un promedio', () => {
  const con = (como) => ({ normal: como && { valor: 1, como } });
  const dos = dice.loUsual(con('promedio de 5 años'), con('mediana de 4 años'));
  assert.match(dos, /en toneladas, promedio de 5 años; en el precio, mediana de 4 años\./);
  assert.doesNotMatch(dice.loUsual(con('promedio de 5 años'), con(null)), /precio|soles/); // sin vara no se promete ninguna
  assert.equal(dice.loUsual(con(null), con(null)), '');
});

test('si el precio saltó después de la última semana, esa es la noticia: va en el titular, y lo que llegó va detrás y con su fecha', () => {
  const saltado = { ...PRECIO, reciente: { ...PRECIO.reciente, indice: 6 } }, c = de4(origen()), titulo = (precio, alFinal = true) => dice.titular(c, precio, DOMINGO, alFinal).slice(0, 2).join(': ');
  assert.equal(titulo(saltado), 'El precio subió de golpe: S/\u00a07,25 el kilo el 30 dic; cuatro semanas antes, S/\u00a02,65');
  assert.equal(titulo({ ...saltado, reciente: { ...saltado.reciente, indice: 2 } }), 'El precio bajó de golpe: S/\u00a07,25 el kilo el 30 dic'); // cayó desde el domingo y sigue más caro que hace un mes: las dos cosas juntas se contradicen
  assert.match(titulo(saltado, false), /^De los valles/); // mirando otra semana, la noticia es de esa semana
  assert.match(titulo(PRECIO), /^De los valles/);
  assert.equal(segunda(origen(), saltado), 'El 30 dic costaba unas 3 veces lo usual en esta época. En las cuatro semanas al 27 dic llegó 15\u00a0% menos que lo usual.');
  assert.equal(segunda(origen(), saltado, 4), 'Llegó 8\u00a0% menos que lo usual en esta época.');
  assert.deepEqual([saltado, PRECIO].map((x) => dice.pregunta('Limón', c, x)), ['¿Qué pasó con el limón?', '¿De dónde dejó de llegar el limón?']);
  assert.equal(segunda(Object.assign(origen(), { suele: { 4: [1, 14] } })), 'Llega 15\u00a0% menos y cuesta unas 3 veces lo usual en esta época.'); // −15 no es ordinario
});

test('un salto es de 25 % o más, hacia arriba o hacia abajo, y de un día posterior', () => {
  const con = (indice, fecha = '2026-12-30') => salto({ ...PRECIO, hoy: { valor: 2, fecha: DOMINGO }, reciente: { ...PRECIO.reciente, indice, fecha } });
  assert.deepEqual([con(2.5), con(1.5), con(2.49), con(5, DOMINGO)], [25, -25, 0, 0]);
});

const SUELTOS = [{ fecha: '2026-12-28', valor: 544, desde: 773, hasta: 1358 }, { fecha: '2026-12-29', valor: 130, desde: 98, hasta: 232 }, { fecha: '2026-12-30', valor: 361, desde: 1, hasta: 170 }];
test('los días sueltos salen todos, también el que no encaja; sin salto, van con la tabla', () => {
  const a = { precio: { ...PRECIO, reciente: { ...PRECIO.reciente, indice: 6 } }, nodo: { sueltos: SUELTOS, hoy: { fecha: DOMINGO } } }, sinMarcas = String(vistas.despues(a)).replace(/<[^>]+>/g, ' ');
  for (const parte of [/lun 28\s+544\u00a0t, menos\s+suele traer de 773 a 1358/, /mar 29\s+130\u00a0t, como siempre/, /mié 30\s+361\u00a0t, más\s+suele traer de 1 a 170/, /Después del 27 dic\./]) assert.match(sinMarcas, parte);
  assert.equal(String(vistas.despues({ ...a, precio: PRECIO })), '');
  assert.match(String(vistas.sueltos(a.nodo)), /544/);
  assert.equal(String(vistas.despues({ ...a, nodo: { hoy: { fecha: DOMINGO } } })), ''); // sin días sueltos no hay bloque
  assert.match(dice.enDias([{ fecha: '2026-12-31', valor: null, desde: 1, hasta: 2 }]), /jue 31, s\/d, sin con qué comparar/);
});

const tira = (a, i = 5) => String(tiempo(a.lista[0], a, { i, n: 4, desde: 3, botones: '' }));
const papa = (precio = {}, p = true, ahora = AHORA) => { const o = origen(), d = doc(o, p); Object.assign(d.nodos[1], precio); return prepara(d, o, ahora); };
test('el índice de precios no se escribe en soles: nadie lo pagó', () => {
  const a = papa(), junto = String(vistas.llegada(de4(a.origen), a.precio, SEMANAS[5])) + tira(a);
  assert.match(junto, /S\/\u00a07,25/);
  assert.doesNotMatch(junto, /3,05/);
  assert.match(junto, /<strong>Semana al 27 dic: unas 3 veces lo usual<\/strong>/); // 3,05 sobre 1, entero como lo escribe la página
  assert.match(dice.comparado(a.precio, '2026-12-06'), /^51\u00a0% más que lo de un año antes$/); // 3,02 contra 2
});

test('si el precio saltó después, la semana de antes lo dice: «4 veces lo usual» arriba y «1 % menos» abajo se contradecían', () => {
  const con = (indice, i) => tira(papa({ reciente: { ...PRECIO.reciente, indice } }), i).replace(/<[^>]+>/g, '');
  assert.match(con(6), /Lima\s*Semana al 27 dic: unas 3 veces lo usual, antes del alza, todas/); assert.match(con(1), /Semana al 27 dic: unas 3 veces lo usual, antes de la baja, todas/);
  assert.match(con(6, 4), /Lima\s*Semana al 20 dic: [^,]*, todas/); // mirando otra semana no se habla del alza
  assert.match(con(3.1), /Lima\s*Semana al 27 dic: [^,]*, todas/);
});

test('en las columnas lo usual es el gris de atrás, y lo que pasa de ahí va más oscuro', () => {
  const partes = (serie, usual) => { const g = tira({ ...papa(), lista: [lugar('1', 'X', -9, serie, usual)] }).match(/<g class="cad-col.*?<\/g>/gs); return g.map((x) => [...x.matchAll(/class="cad-col-(\w)"[^>]* y="([\d.]+)" height="([\d.]+)"/g)].map((m) => [m[1], +m[2], +m[3]])); };
  // Tope 10 en 44 de alto: 5 son 22 y 2 son 8,8.
  const [menos, mas, justo, sinDato, sinUsual, nada] = partes([2, 10, 5, null, 5, 0], [5, 5, 5, 5, null, 5]);
  assert.deepEqual(mas, [['u', 22, 22], ['h', 22, 22], ['m', 0, 22]]);
  assert.deepEqual(menos.map(([k, , alto]) => [k, Math.round(alto * 10) / 10]), [['u', 22], ['h', 8.8]]);
  assert.deepEqual([justo, sinDato, sinUsual, nada].map((x) => x.map(([k]) => k).join('')), ['uh', 'u', 'h', 'u']);
});

test('lo que cuesta de costumbre el mes que viene va con el gris, en soles; sin pronóstico, «lo que viene» no sale', () => {
  const con = (l, r = {}, p = false) => tira(papa({ normal: { valor: 1, anos: [2021, 2025] }, reciente: { ...PRECIO.reciente, usualesQueVienen: l, ...r } }, p)).replace(/<[^>]+>/g, ' ');
  const l = [['2026-12-31', 9], ['2027-01-03', 1.5], ['2027-01-10', null], ['2027-01-24', 1.7]]; // solo cuentan las del último mes
  assert.match(con(l, { valor: 2, indice: 2 }), /En gris, lo usual de 2021 a 2025: en enero, cerca de S\/\u00a01,60 el kilo[;.]/);
  assert.match(con(l, { valor: 2, indice: 3, variedad: 'Papa blanca' }), /cerca de S\/\u00a01,60 el kilo de papa blanca[;.]/); // el gris es de todas juntas; el precio, de una
  for (const nada of [undefined, [], [['2027-01-24', null]]]) assert.match(con(nada), /lo usual de 2021 a 2025[;.]/);
  assert.doesNotMatch(con(l), /Lo que viene|[Pp]ronóstico/);
  assert.match(con(l, {}, true), /Lo que viene\. +Lo más probable el /);
});

test('lo usual sigue en las semanas que vienen, y dice de qué años es', () => {
  const con = (mas) => tira(papa({ usuales: SEMANAS.map((f) => [f, 2]), ...mas })), linea = (h) => h.match(/class="cad-usual" d="([^"]+)"/)[1];
  assert.match(linea(con({ usualesQueVienen: [['2027-01-03', 2], ['2027-01-10', 2], ['2027-01-17', 2], ['2027-01-24', 2], ['2027-01-31', 2]] })), /L95 [\d.]+$/); // la 10.ª de diez: cuatro más, aunque vengan cinco
  assert.match(linea(con({})), /L55 [\d.]+$/);
  assert.match(con({ normal: { valor: 1, anos: [2021, 2025] } }), /En gris, lo usual de 2021 a 2025/);
  assert.match(con({}), /En gris, lo usual de otros años/);
});

test('las mismas semanas de cada año: de cuánto a cuánto mandó, sin inventar los años que faltan', () => {
  const x = { serie: [1, 1, 1, 1], atras: [[10, 10, 10, 10], [5, 5, 5, 5], [7, null, 7, 7], [8, 8, 8, 8], [null, null, null, null]] }, fechas = ['2026-12-20', '2026-12-27', '2027-01-03', '2027-01-10'];
  assert.deepEqual(porAno(x, fechas, 3, 4), [{ ano: 2023, v: 32 }, { ano: 2024, v: null }, { ano: 2025, v: 20 }, { ano: 2026, v: 40 }, { ano: 2027, v: 4 }]);
  assert.deepEqual(porAno(x, fechas, 1, 1).map((a) => a.ano), [2022, 2023, 2024, 2025, 2026]); // el año es el de la semana que se mira
  const d = String(anos(x, fechas, 3, 4)), barras = [...d.matchAll(/class="(cad-ano(?:-si)?)" x="([\d.]+)"[^>]* height="([\d.]+)"/g)].map((m) => m.slice(1));
  assert.deepEqual(barras, [['cad-ano', '1.5', '48'], ['cad-ano', '21.5', '30'], ['cad-ano', '31.5', '60'], ['cad-ano-si', '41.5', '6']]); // 40 es todo el alto, 60
  assert.match(d, /2027: <strong>4\u00a0t<\/strong>\. De 2023 a 2026, entre 20\u00a0t y 40\u00a0t\./);
  assert.match(d, /2024: s\/d/);
  assert.match(String(anos({ ...x, lugar: '15', nombre: 'Lima' }, fechas, 3, 4)), /<b>Región Lima, 14 dic–10 ene de cada año<\/b>/);
  assert.match(String(anos({ ...x, atras: x.atras.slice(0, 1) }, fechas, 3, 4)), /En 2026, 40\u00a0t\./);
  assert.match(String(anos({ ...x, serie: [1, null, 1, 1] }, fechas, 3, 4)), /2027: <strong>s\/d</);
  assert.deepEqual([{ serie: x.serie }, { ...x, atras: [[null, null, null, null]] }].map((y) => String(anos(y, fechas, 3, 4))), ['', '']);
});

test('el total de Lima también trae sus mismas semanas de otros años', () => {
  const o = origen((x) => { x.atras = [[9, 9, 9, 9, 9, 9]]; }), a = prepara(doc(o), o, AHORA);
  assert.match(tira({ ...a, lista: [mirado(a, { puesta: '' })] }), /Todo lo que entra a Lima, 30 nov–27 dic de cada año.*En 2025, 36\u00a0t\./s);
});

test('la provincia de la vía cortada lleva su departamento, que es el nombre de la fila; si se llaman igual, no', () => {
  const nombres = caminos.cortadas({ ...CAMINO, origenes: [por('2403', 'Zarumilla', 20, [COMUN]), por('0401', 'Arequipa', 10, [COMUN])] }, [{ lugar: '24', nombre: 'Tumbes' }, { lugar: '04', nombre: 'Arequipa' }]).nombres;
  assert.deepEqual(nombres, ['Zarumilla (Tumbes)', 'Arequipa']);
});

test('el rango va en soles si es de un precio que alguien paga, y en por ciento si es de varias variedades juntas', () => {
  const p = { ...pronostico(true), semanas: [{ fecha: '2027-01-24', p10: 1.5, p50: 2.2, p90: 3.28, base: 2.2 }] }, f = (r) => dice.loQueViene(p, r).replaceAll('\u00a0', ' ');
  assert.equal(f({ fecha: '2026-12-30', valor: 2, indice: 2 }), 'Lo más probable el 24 ene: entre S/ 1,50 y S/ 3,28 el kilo.');
  assert.equal(f({ fecha: '2026-12-30', valor: 2.4, indice: 2 }), 'Lo más probable el 24 ene: entre 25 % menos y 64 % más que el 30 dic.');
});

test('lo que viene así desde hace meses se dice, y lo que recién empieza no', () => {
  const cuenta = (o) => dice.respuesta(corte(o, tomas(o), o.semanas.length - 1, 4), '2026-12-27')[2], v = (n, x) => Array(n).fill(x);
  const larga = (serie, sinLugar = 0) => { const fechas = serie.map((_, k) => new Date(Date.UTC(2026, 9, 4 + 7 * k)).toISOString().slice(0, 10)); return cuenta({ nodo: 'abasto-limon', semanas: fechas, sinLugar: serie.map(() => sinLugar), departamentos: [lugar('20', 'Piura', -5, serie, serie.map(() => 10))], provincias: [] }); };
  assert.match(larga([...v(2, 9), ...v(8, 12)]), /Hace 8 semanas que llega más que lo usual\.$/);
  assert.match(larga([...v(1, 12), ...v(9, 8)]), /Hace 9 semanas que llega menos que lo usual\.$/);
  assert.match(larga(v(12, 12)), /Hace 12 semanas o más que llega más/);
  assert.doesNotMatch(larga([...v(3, 9), ...v(7, 12)]), /Hace/);
  assert.doesNotMatch(larga(v(12, 10.4)), /Hace/); // 4 % es lo de siempre
  assert.doesNotMatch(larga([...v(9, 12), null, ...v(4, 12)]), /Hace/); // no se salta una semana sin dato
  assert.match(larga([...v(1, 7), ...v(9, 9)], 2), /Hace 9 semanas que llega más/); // lo que llegó sin lugar también cuenta: 11 de 10
});

test('lo usual va detrás del precio y se corta donde no hay con qué comparar', () => {
  const con = tira(papa({ usuales: [[SEMANAS[0], 2], [SEMANAS[1], 2], [SEMANAS[2], null], [SEMANAS[3], 2], [SEMANAS[4], 2], [SEMANAS[5], 2]] })), d = con.match(/class="cad-usual" d="([^"]+)"/)[1];
  assert.equal(d.match(/M/g).length, 2);
  assert.equal(d.match(/L/g).length, 3);
  const suelo = con.match(/class="cad-suelo" d="([^"]+)"/)[1]; // dos tramos, cada uno cerrado en el cero: de las semanas 1 a 2 y de la 4 a la 6
  assert.deepEqual([suelo.match(/Z/g).length, suelo.match(/\d+ 64(?=[LZ])/g)], [2, ['5 64', '15 64', '35 64', '55 64']]);
  assert.ok(con.indexOf('cad-suelo') < con.indexOf('cad-linea'));
  assert.equal(usualDe({ ...PRECIO, usuales: [[DOMINGO, 2]] }, DOMINGO), 2); // manda la serie, no el valor suelto
});

test('un pronóstico que no ganó su prueba no llega a la pantalla, y su motivo tampoco', () => {
  const no = papa({}, false);
  assert.equal(no.pronostico, null);
  assert.doesNotMatch(tira(no), /cad-viene|pronóstico/); // ni pronóstico ni otros años: no hay renglón
  assert.doesNotMatch(tira(no), /cad-abanico|se salió|\d{4}-\d\d-\d\d(?!")/);
  assert.match(tira(no), /cad-cuadro/); // lo que ya pasó se ve igual
  assert.match(tira(papa()), /cad-abanico-80/);
});

test('un pronóstico con sus semanas ya pasadas no es lo que viene', () => {
  const el = (d) => { const o = origen(), x = doc(o); x.pronosticos[0].semanas.push({ ...x.pronosticos[0].semanas[0], fecha: '2027-01-24' }); return tira(prepara(x, o, Date.parse(`${d}T12:00:00Z`))); };
  assert.match(el('2027-01-08'), /cad-abanico-80/); assert.doesNotMatch(el('2027-01-08'), /Sale de los precios/);
  assert.match(el('2027-01-23'), /cad-abanico-80.*Sale de los precios hasta el 27 dic\./s); // la fuente calló y el último sigue hablando de días que no han pasado
  assert.doesNotMatch(el('2027-01-24'), /cad-abanico|cad-viene/);
});

test('un pronóstico de antes de la última semana va en su fecha: la franja no se corre hacia adelante', () => {
  const de = (corte) => { const a = papa(); a.pronostico = { ...a.pronostico, corte }; return tira(a).match(/cad-abanico-80" d="M([\d.]+) /)[1]; };
  assert.deepEqual([de('2026-12-27'), de('2026-12-13')], ['55', '35']);
  const a = papa(), corrido = { ...a.pronostico, corte: '2026-12-20', semanas: a.pronostico.semanas.map((s, k) => ({ ...s, fecha: ['2026-12-27', '2027-01-03', '2027-01-10', '2027-01-17'][k] })) };
  a.pronostico = corrido;
  assert.deepEqual(tira(a).match(/cad-linea-p" d="([^"]+)"/)[1].match(/[ML][\d.]+/g), ['M45', 'L55']);
});

test('cada semana del pronóstico cae en su fecha: el del lunes sale una semana después de las toneladas, y uno de antes va sobre lo que ya pasó', () => {
  const SEIS = ['2026-12-20', '2026-12-27', '2027-01-03', '2027-01-10', '2027-01-17', '2027-01-24', '2027-01-31'];
  const linea = (desde) => {
    const a = papa(), [corte, ...l] = SEIS.slice(desde, desde + 5);
    a.pronostico = { ...a.pronostico, corte, semanas: l.map((fecha) => ({ ...a.pronostico.semanas[0], fecha })) };
    return tira(a).match(/cad-linea-p" d="([^"]+)"/)[1].match(/\d+(?= )/g).map(Number);
  };
  assert.deepEqual([0, 1, 2].map(linea), [[45, 55, 65, 75, 85], [55, 65, 75, 85, 95], [65, 75, 85, 95]]); // el 27 de diciembre va en 55; la tira acaba en 95
});

test('del último punto al cuadro va un hilo: suelto, el cuadro se leía como lo que viene', () => {
  const r = { ...PRECIO.reciente, indice: 6.1 }, hilo = (h) => h.match(/cad-hilo" d="M([\d.]+) ([\d.]+)L([\d.]+) ([\d.]+)"/)?.slice(1).map(Number);
  const [x0, y0, x1, y1] = hilo(tira(papa({ reciente: r }, false)));
  assert.ok(x0 === 55 && Math.abs(x1 - 59.3) < 0.1 && y1 < y0, `${x0} ${y0} ${x1} ${y1}`); // tres días después del 27, y más arriba
  assert.equal(hilo(tira(papa({ reciente: { ...r, fecha: DOMINGO } }, false))), undefined);
  assert.equal(hilo(tira(papa({ reciente: r, serie: [...PRECIO.serie.slice(0, -1), [DOMINGO, null]] }, false))), undefined); // sin dato de dónde salir
});

test('se dibujan solo los rangos que pasaron su prueba', () => {
  const con = (rangos) => { const a = papa(); a.pronostico = { ...a.pronostico, rangos }; return [...tira(a).matchAll(/cad-abanico-(\d+)/g)].map((m) => m[1]); };
  assert.deepEqual([con([80]), con([50, 80, 90]), con([80, 90])], [['80'], ['80', '50'], ['80']]);
});

test('lo que viene dice entre qué y qué contra el último precio, y qué quiere decir la franja', () => {
  const r = { fecha: '2026-12-30', valor: 7, indice: 4 }, semana = (p10, p90, fecha = '2027-01-03') => ({ fecha, p10, p25: p10, p50: 3, p75: p90, p90, base: 3.2 });
  const con = (mas, dia = r) => dice.loQueViene({ ...pronostico(true), semanas: [semana(2, 5)], ...mas }, dia);
  assert.equal(con({}), 'Lo más probable el 3 ene: entre 50\u00a0% menos y 25\u00a0% más que el 30 dic.');
  assert.match(con({ semanas: [semana(1, 9), semana(5, 6, '2027-01-10')] }), /^Lo más probable el 10 ene: entre 25\u00a0% y 50\u00a0% más que el 30 dic\./);
  assert.match(con({ semanas: [semana(1, 3)] }), / entre 25\u00a0% y 75\u00a0% menos que el 30 dic\./);
  for (const dia of [null, { fecha: '2026-12-26', valor: 7, indice: 9 }]) assert.match(con({ semanas: [semana(1.6, 4.8)] }, dia), / entre 50\u00a0% menos y 50\u00a0% más que el 27 dic\./); // sin un día posterior, contra el precio con que se hizo: 3,2
  assert.match(con({ rangoAncho: true }), /30 dic\. La franja va más ancha: /);
  assert.doesNotMatch(con({}), /ancha/);
});

test('ninguna vista de la página, con el documento de hoy, habla de nuestro trabajo', () => {
  const NUESTRO = /prueba|revisi[oó]n|revisad|validaci|pendiente|no se pudo|todav[ií]a|\bmodelo|pron[oó]stico|acert[oó]|cayeron|aprobad|firmad|hip[oó]tesis|provisional|sin datos|l[ií]mite/i;
  const NUESTRO_EN_LA_CHACRA = new RegExp(NUESTRO.source.replace('l[ií]mite', 'pudo probar|estudio le[ií]do|esta regla|no se sabe'), 'i'); // ahí «límite» es lo que aguanta la planta
  const limpia = (h) => String(h).replace(/ (?:class|data-[\w-]+|href|id)="[^"]*"/g, ''), e = conDocumento({ caja: { isConnected: true }, n: 4, meta: null, vista: 'origen' }, CON_SUELE, Date.parse(`${REAL.datosHasta}T12:00:00Z`) + 5 * 864e5);
  let vistas_ = 0; const mira = (h, donde, no = NUESTRO) => { vistas_ += 1; const x = limpia(h); assert.deepEqual([donde, x.match(no)?.[0], x.match(/NaN|undefined/)?.[0]], [donde, undefined, undefined]); };
  for (const a of e.son) {
    Object.assign(e, { alimento: a.id, i: a.origen.semanas.length - 1, puesta: '', paso: -1, pasos: pasos(a, 4) });
    for (const n of [4, 1]) { e.n = n; mira(pagina(e), `${a.id}, ${n}`); }
    e.n = 4; e.pasos.forEach((p, k) => { Object.assign(e, { paso: k, i: p.i }); mira(pagina(e), `${a.id}, paso ${k + 1}`); });
    e.paso = -1; e.puesto.fechas.forEach((_, k) => { e.va = { k, abre: 0, corre: false }; mira(delPuesto(e, { cabe: 400, fila: 38, grueso: 90, quieto: false }), `${a.id} en el puesto, visita ${k}`); });
    e.chacra?.l.find((f) => f.id === a.id)?.momentos.forEach((_, k) => { e.mes = { k, lugar: '', corre: false }; mira(deLaChacra(e, { quieto: false }), `${a.id} en la chacra, mes ${k}`, NUESTRO_EN_LA_CHACRA); });
  }
  for (let k = 0; k < e.todo.fechas.length; k += 1) { e.paseo = { k, corre: false }; mira(deTodo(e, { alto: 60, quieto: false }), `todo el camino, cuadro ${k}`); }
  // El documento de hoy puede no traer a nadie dando la vuelta: van las cifras de la ronda del 1 de enero de 2027, y las mismas con el galón más barato.
  const DE_ENERO = { km: 992, kmLarga: 1619, antes: { fecha: '2026-02-04', valor: 14.49 }, hoy: { fecha: '2026-12-30', valor: 21.1 }, pct: { via: 63, diesel: 46, juntos: 138, extra: 29 }, centimos: { via: [2.9, 10.6], diesel: [2.1, 7.7], juntos: [6.4, 23] } };
  for (const v of [DE_ENERO, { ...DE_ENERO, hoy: { fecha: '2026-12-30', valor: 13.6 }, pct: { via: 63, diesel: -6, juntos: 53, extra: -4 }, centimos: { via: [2.9, 10.6], diesel: [-1, -0.3], juntos: [2.5, 9] } }]) {
    const a = e.son[0]; e.viaje = preparaViaje([{ ...a, cortes: {}, camino: { ...a.camino, origenes: [{ lugar: '0401', nombre: 'Arequipa', parte: 75, cortes: [{ via: 'PE-1S', lugar: '0403', desde: '2026-12-25' }], viaje: v }] } }]);
    for (const [via, diesel] of [[1, 1], [1, 0], [0, 1], [0, 0]]) { e.llaves = { via, diesel, hacia: { via, diesel }, corre: false, origen: '' }; mira(delViaje(e, { alto: 400, aire: 36, ancha: true, quieto: false }), `el viaje con ${via} y ${diesel}`); }
  }
  assert.ok(vistas_ > 68, `${vistas_}`);
});

/** Lo que se sabe del trabajo (qué falta medir, qué no pasó su prueba, qué creemos) va en docs/tablero/cadenas/lecturas.md. En la pantalla, solo lo medido. */
test('ningún texto de la pantalla habla de cómo se hizo ni de lo que falta hacer', () => {
  const donde = new URL('../../../public/assets/js/tablero/cadenas/', import.meta.url);
  const TRABAJO = /todav[ií]a|\baún\b|aprobad|en prueba|la prueba|sin medir|medido|creemos|con cuidado|nadie anotó|pendiente|validaci|revisad|firmad|provisional|supone|no dice por qué|\.frase\b|\.motivo\b/gi;
  const FIRMADAS = { 'lluvia-dice.js': /secos\.frase|ahora\.antes\??\.frase/g, 'alza.js': 'x.frase', 'casos-dice.js': /paso\?\.(calor\?\.)?frase/g, 'dura-dice.js': /tope\?\.frase|<strong>se sabe poco todavía<\/strong>/g, 'arrastre-dice.js': 'medido: ', 'arrastre.js': /'medido'/g, 'dura-otros.js': 'c.frase).join', 'menos.js': /x\.(vuelve\.)?frase/g, 'origen-vistas.js': /(dias|s)\.frase/g }; // las frases del documento que se escribieron para la pantalla y vienen firmadas, y el nombre de una clase, que no se lee
  for (const f of readdirSync(donde).filter((x) => ['pantalla.js', 'datos.js'].includes(x) || /^(alza|basico|canal|caras|casos|dura|menos|origen|puesto|chacra|viaje|lluvia|reloj|sustitutos|todo|arrastre|vuelta)/.test(x))) {
    const sinNotas = readFileSync(new URL(f, donde), 'utf8').replace(/\/\*[\s\S]*?\*\//g, '').replace(/(^|\s)\/\/.*$/gm, '').replace(FIRMADAS[f] ?? '', '');
    assert.deepEqual([f, sinNotas.match(TRABAJO)], [f, null]);
  }
});

// --- Los caminos de hoy ---------------------------------------------------------------------------------------------------

const cierre = (via, donde, km, desde, mas = {}) => ({ via, lugar: donde, km, desde, que: 'huaico', puntos: 1, ...mas });
const por = (codigo, nombre, parte, cortes = [], desvio = 'abierto') => ({ lugar: codigo, nombre, parte, cortes, desvio });
/** De 100: Arequipa 20 con otra ruta y Cañete 30 sin ella tienen cierres; Barranca 40 no. El mismo cierre de la PE-1S les toca a los dos. «Otros» viene como en el
 *  documento de verdad: sin cortes ni desvío. */
const COMUN = cierre('PE-1S', '1505', '140', '2026-12-28'), LARGO = cierre('PE-1S', '0403', '709', '2026-12-25', { hasta: '780', que: '11 puntos dañados', puntos: 11 });
const CAMINO = { nodo: 'abasto-papa', fecha: '2026-12-31', origenes: [por('0401', 'Arequipa', 20, [COMUN, LARGO]), por('1505', 'Cañete', 30, [COMUN], 'no-hay'), por('1502', 'Barranca', 40), { lugar: 'otros', parte: 10 }] };

test('un cierre que les toca a dos orígenes cuenta una vez, y va primero el origen que más pesa', () => {
  const x = caminos.cortadas(CAMINO);
  assert.deepEqual([x.parte, x.sinOtra, x.cierres.length, x.origenes.map((o) => o.nombre)], [50, 30, 2, ['Cañete', 'Arequipa']]);
  assert.equal(caminos.cortadas({ ...CAMINO, origenes: CAMINO.origenes.map((o) => ({ ...o, cortes: [] })) }), null);
  assert.equal(caminos.cortadas(null), null);
});

const actualDe = (e) => e.son.find((a) => a.id === e.alimento);
test('un reporte de vías vencido deja de alarmar y no desaparece: lo último que dijo, en pasado y con su fecha', () => {
  const o = origen(), d = doc(o);
  d.caminos = [CAMINO];
  const con = (ahora) => { const a = prepara(d, o, Date.parse(ahora)); return [a.cortes?.parte ?? null, a.vencidos?.parte ?? null]; };
  assert.deepEqual([con('2027-01-01T12:00:00Z'), con('2027-01-03T04:59:00Z'), con('2027-01-03T05:01:00Z')], [[50, null], [50, null], [null, 50]]); // dos días enteros en Lima
  const aviso = (ahora) => String(vistas.avisoDe(prepara(d, o, Date.parse(ahora)), true)).replace(/<svg.*?<\/svg>/gs, '▲'), hoy = aviso('2027-01-01T12:00:00Z'), viejo = aviso('2027-02-01T12:00:00Z');
  assert.match(hoy, /cad-aviso-manda.*▲.*y hay vías cerradas en su camino\./s);
  assert.match(viejo, /cad-aviso-viejo.*y al 31 dic había vías cerradas en su camino\..*\(MTC, 31 dic, último reporte\)/s);
  assert.doesNotMatch(viejo, /▲|cad-aviso-manda|últimas/);
  d.caminos = [];
  assert.deepEqual(con('2027-02-01T12:00:00Z'), [null, null]);
});

test('un cambio raro dice contra qué lo es; uno ordinario no, y donde no se sabe no se inventa', () => {
  const o = origen(), con = (suele) => todo(corte({ ...o, suele }, tomas(o), 5, 4)); // 15 % menos
  assert.match(con({ 4: [-14, 20], 1: [-6, 2] }), /En épocas tranquilas llega hasta 14\u00a0% menos\./); // el lado del cambio, aunque el otro sea más largo
  assert.match(con({ 4: [1, 14], 1: [-6, 20] }), /En épocas tranquilas casi nunca llega menos que lo usual\./);
  for (const suele of [{ 4: null, 1: [-6, 20] }, { 4: [-15, 2], 1: [-6, 20] }]) assert.doesNotMatch(con(suele), /tranquilas/);
  const mas = (suele) => todo(de4(Object.assign(origen((x) => { x.departamentos[1].serie = [5, 5, 20, 20, 20, 20]; }), { suele: { 4: suele } })));
  assert.match(mas([-3, 9]), /tranquilas llega hasta 9\u00a0% más\./); assert.match(mas([-20, -1]), /tranquilas casi nunca llega más que lo usual\./);
  const casi = (suele) => todo(de4(Object.assign(origen((x) => { x.departamentos[0].serie = [10, 10, 10, 10, 10, 9]; x.departamentos[1].serie = [5, 5, 5, 5, 5, 5]; }), { suele })));
  assert.match(casi({ 4: [-9, 10] }), /^Llegó lo de siempre/);
  const menos = todo(de4(Object.assign(origen((x) => { x.departamentos[0].serie = [10, 10, 9.5, 9.5, 9.5, 9.5]; x.departamentos[1].serie = [5, 5, 5, 5, 5, 5]; }), { suele: { 4: [0, 9] } })));
  assert.match(menos, /^Llegó lo de siempre/); assert.doesNotMatch(menos, /tranquilas/); // «lo de siempre» y «casi nunca llega menos», juntos, se contradicen
  assert.match(casi(undefined), /^Llegó casi lo usual/);
});

test('se abre mirando el lugar de la vía cortada solo si del alimento no hay otra noticia y el corte pesa', () => {
  const con = (o, parte) => { const d = doc(o); d.caminos = [{ ...CAMINO, origenes: [por('1502', 'Barranca', 100 - parte), por('1204', 'Jauja', parte, [COMUN])] }]; return prepara(d, o, AHORA).primero; };
  const ordinario = Object.assign(origen((o) => { o.departamentos[1].serie = [5, 5, 5, 9, 9, 9]; }), { suele: { 4: [-9, 10] } });
  assert.deepEqual([con(ordinario, 60), con(ordinario, 5), con(origen(), 60)], ['12', '15', '15']);
});

test('la compuerta cierra la parte del tubo que tiene la vía cortada, cerrado o abierto por provincias', () => {
  const o = origen(), con = (abre) => caminos.cierres(CAMINO, tomas(o, abre)).map((v) => Math.round(100 * v));
  // Junín no está en los caminos; Lima: 30 de 70. Arequipa no tiene tubo, y aquí no hay «Otros» con departamentos: cae en la última toma.
  assert.deepEqual(con(''), [0, 43, 100]);
  assert.deepEqual(con('15'), [0, 0, 100, 0, 100]); // Junín, Barranca, Cañete, otras de Lima, origen no dicho
});

test('el aviso dice quién manda y cuánto, qué está cerrado y si hay otra ruta; nunca que dejó de llegar', () => {
  const de = (origenes, alimento = 'Cebolla') => Object.values(caminos.aviso(caminos.cortadas({ ...CAMINO, origenes }), alimento)).join(' ');
  assert.equal(de([por('0401', 'Arequipa', 75.6, [LARGO])]), 'Arequipa suele mandar tres de cada cuatro toneladas de la cebolla que llega a Lima en esta época, y la Panamericana Sur está cerrada. En Caravelí, del km 709 al 780, desde el 25 dic (MTC, 31 dic). Hay otra ruta, sin cortes en ese reporte.');
  assert.match(de([por('2403', 'Zarumilla', 19.5, [COMUN], 'no-hay')], 'Limón'), /^Zarumilla suele mandar una de cada cinco toneladas del limón que llega a Lima en esta época, .*\. En el km 140, en Cañete, desde el 28 dic .* Sin otra ruta conocida\.$/);
  assert.match(de([por('2403', 'Zarumilla', 62, [cierre('PE-3S', '0501', undefined, '2026-12-28')], 'cortado')], 'Limón'), /^Zarumilla suele mandar el 62\u00a0% del limón que llega a Lima en esta época, y la PE-3S está cerrada\. En Huamanga, .* Sin otra ruta conocida que no tenga cortes\.$/);
  assert.match(de([por('2403', 'Zarumilla', 20, [COMUN], 'cortado'), por('2001', 'Piura', 30, [COMUN], 'no-hay')]), / Sin otra ruta conocida que no tenga cortes\.$/); // una no existe y la otra está cortada
  const varios = de(CAMINO.origenes);
  assert.match(varios, /^Cañete y Arequipa suelen mandar una de cada dos .*, y hay vías cerradas en su camino\. La Panamericana Sur, en el km 140.*; la Panamericana Sur, en Caravelí, del km 709 al 780.* El 30\u00a0% no tiene otra ruta conocida sin cortes; el resto, sí\.$/);
  for (const frase of [varios, ...caminos.porOrigen(caminos.cortadas(CAMINO))]) assert.doesNotMatch(frase, /dej(ó|aron) de|falt|por (culpa|eso)|debid|caus|abiert|11 cortes/iu);
  assert.match(caminos.porOrigen(caminos.cortadas(CAMINO))[1], /^Arequipa \(suele mandar el 20\u00a0%; hay otra ruta, sin cortes en ese reporte\): .*km 140.*huaico; PE-1S, en Caravelí, del km 709.*11 puntos dañados\.$/);
});

test('de la otra ruta se dice también cuántos tramos van a medias', () => {
  const con = (...medias) => caminos.aviso(caminos.cortadas({ ...CAMINO, origenes: medias.map((m, k) => ({ ...por(`0${k + 1}01`, `L${k}`, 20, [COMUN]), ...(m ? { desvioRestringido: m } : {}) })) }), 'Papa').otra;
  assert.deepEqual([con(0), con(1), con(3), con(1, 3)], ['Hay otra ruta, sin cortes en ese reporte.', 'Hay otra ruta, sin cortes en ese reporte y con un tramo de paso restringido.', ...Array(2).fill('Hay otra ruta, sin cortes en ese reporte y con 3 tramos de paso restringido.')]);
});

test('cuenta la mayor de las dos partes: quien cubre un hueco pesa más que otros años', () => {
  const con = (...l) => caminos.cortadas({ ...CAMINO, origenes: l.map(([nombre, parte, ahora, desvio = 'abierto'], k) => ({ ...por(`0${k + 1}01`, nombre, parte, [COMUN], desvio), ...(ahora === undefined ? {} : { ahora }) })) });
  const papa = con(['Arequipa', 4.3, 13]);
  assert.deepEqual([papa.parte, papa.suele, papa.manda], [13, 4.3, 13]);
  assert.match(caminos.aviso(papa, 'Papa').titulo, /^Arequipa mandó el 13\u00a0% de la papa que llegó a Lima en las últimas cuatro semanas, y/);
  assert.match(caminos.aviso(papa, 'Papa', '2026-12-27').titulo, /que llegó a Lima en las cuatro semanas al 27 dic, y al 31 dic la Panamericana Sur estaba cerrada\.$/);
  assert.equal(caminos.enLeyenda(papa), 'lugar con una vía cortada en su camino, al 31 dic: mandó el 13\u00a0%; suele mandar el 4\u00a0%');
  // Lo que suele mandar en las cuatro semanas de la tabla, si viene: es la que se escribe. El aviso lo sigue decidiendo la otra.
  const conTabla = (parte, ahora, suele) => caminos.cortadas({ ...CAMINO, origenes: [{ ...por('1201', 'Huancayo', parte, [COMUN]), ahora, suele }, { ...por('0401', 'Arequipa', 2, [COMUN]) }] });
  assert.match(caminos.enLeyenda(conTabla(64, 86, 36)), /mandaron el 86\u00a0%; suelen mandar el 36\u00a0%$/); assert.match(caminos.porOrigen(conTabla(64, 86, 36))[0], /^Huancayo \(mandó el 86\u00a0%; suele mandar el 36\u00a0%;/);
  assert.match(caminos.aviso(conTabla(64, 20, 36), 'Zanahoria').titulo, /suelen mandar el 36\u00a0% de la zanahoria/); assert.deepEqual([conTabla(64, 20, 36).parte, conTabla(64, 20, 0).solia, conTabla(64, 20).solia], [66, 0, 66]);
  const menos = con(['Arequipa', 30, 13]);
  assert.equal(menos.parte, 30);
  assert.match(caminos.aviso(menos, 'Papa').titulo, /^Arequipa suele mandar el 30\u00a0%/);
  // Uno sin «ahora» mandó muy poco para salir aparte: no suma, no se nombra y no esconde al otro.
  const dos = con(['Huaura', 2.5, undefined, 'no-hay'], ['Arequipa', 4.3, 13]);
  assert.deepEqual([dos.parte, dos.sinOtra, dos.nombres], [13, 0, ['Arequipa']]);
  assert.equal(caminos.enLeyenda(con(['Huaura', 0.4])), 'lugar con una vía cortada en su camino, al 31 dic: suele mandar menos del 1\u00a0%');
});

test('un aviso con todo cortado nombra a los que más pesan y dice cuántos quedan; la tabla los lista a todos', () => {
  const lugares = ['Uno', 'Dos', 'Tres', 'Cuatro', 'Cinco', 'Seis'].map((x, k) => por(`0${k + 1}01`, x, 15 - k, [cierre('PE-5N', '0101', `${10 * k + 5}`, '2026-12-28'), cierre('PE-3N', '0601', '9', '2026-12-28')]));
  const x = caminos.cortadas({ ...CAMINO, origenes: lugares }), { titulo, donde } = caminos.aviso(x, 'Papa');
  assert.match(titulo, /^Uno, Dos, Tres y 3 provincias más suelen mandar/);
  assert.match(donde, /; y 5 cierres más \(MTC, 31 dic\)\.$/); // siete cierres distintos, dos dichos
  assert.equal(caminos.porOrigen(x).length, 6);
  assert.match(caminos.aviso(caminos.cortadas({ ...CAMINO, origenes: lugares.slice(0, 4) }), 'Papa').titulo, /^Uno, Dos, Tres y Cuatro suelen/); // «y 1 más» ocupa lo mismo que su nombre
  const tres = caminos.aviso(caminos.cortadas({ ...CAMINO, origenes: lugares.slice(0, 2) }), 'Papa').donde;
  assert.deepEqual([tres.match(/km \d+/g), /cierres más/.test(tres)], [['km 5', 'km 9', 'km 15'], false]); // tres caben
});

test('de una provincia que la página no conoce no se escribe el código', () => {
  const de = (c) => caminos.aviso(caminos.cortadas({ ...CAMINO, origenes: [por('0401', 'Arequipa', 30, [c])] }), 'Papa').donde;
  assert.equal(de(cierre('PE-5N', '9901', '12', '2026-12-30')), 'En el km 12, desde el 30 dic (MTC, 31 dic).');
  assert.equal(de(cierre('PE-5N', '9901', undefined, '2026-12-30')), 'Desde el 30 dic (MTC, 31 dic).');
  assert.equal(de(cierre('PE-1S', '0403', '709', '2026-12-25', { hasta: '780', entre: 'entre Atico y Ocoña' })), 'Entre Atico y Ocoña, del km 709 al 780, desde el 25 dic (MTC, 31 dic).');
});

test('en una semana tranquila la pregunta no anuncia una escasez', () => {
  const calma = de4(origen((o) => { o.departamentos[0].serie = [10, 10, 10, 10, 10, 9]; }));
  assert.deepEqual([de4(origen()), calma].map((c) => dice.pregunta('Papa', c, PRECIO)), ['¿De dónde dejó de llegar la papa?', '¿De dónde llega la papa?']);
});

test('con los datos de hace más de dos semanas, nada va en presente', () => {
  const conPlazo = (dia) => { const d = doc(origen()); d.nodos[0].maxDias = 14; return prepara(d, d.origenes[0], Date.parse(`${dia}T17:00:00Z`)).pasado; };
  assert.deepEqual([conPlazo('2027-01-10'), conPlazo('2027-01-12')], [false, true]); // 27 dic + 14 días + el día que tarda en salir
  const arribaDe = (dia, paso = -1, o = origen()) => { const d = doc(o); d.nodos[0].maxDias = 14; const a = prepara(d, o, Date.parse(`${dia}T17:00:00Z`)); return String(arriba({ i: 5, n: 4, paso, pasos: [{ titulo: 'Uno', texto: 'Dos' }] }, a, de4(o))); };
  assert.match(arribaDe('2027-01-02'), /<strong>Llega 15/);
  assert.match(arribaDe('2027-02-02'), /<strong>Llegó 15/);
  // La pregunta de un paso es la misma que la del final: con falta y sin falta.
  const calma = origen((o) => { o.departamentos[0].serie = [10, 10, 10, 10, 10, 9]; });
  assert.deepEqual([arribaDe('2027-01-02', 0), arribaDe('2027-01-02', 0, calma)].map((x) => /dejó de llegar/.test(x)), [true, false]);
  assert.equal(dice.segunda(de4(origen()), PRECIO, DOMINGO, true, true), 'Llegó 15\u00a0% menos y costaba unas 3 veces lo usual en esta época.');
});

test('«una de cada cinco» solo si cae cerca; si no, en %', () => {
  const de = (parte) => caminos.aviso(caminos.cortadas({ ...CAMINO, origenes: [por('0401', 'Arequipa', parte, [COMUN])] }), 'Papa').titulo.match(/mandar (.*?) (toneladas )?de la papa/)[1];
  assert.deepEqual([de(18.5), de(18.4), de(76.5), de(76.6)], ['una de cada cinco', 'el 18\u00a0%', 'tres de cada cuatro', 'el 77\u00a0%']);
});

test('«siguió llegando» pide que ningún día haya bajado de lo que suele traer', () => {
  const con = (valor) => caminos.sigueLlegando([{ ...SUELTOS[1] }, { ...SUELTOS[2], valor }], 'Cebolla');
  assert.equal(con(361), 'Hasta el 30 dic siguió llegando cebolla, no menos de lo normal para esos días.');
  assert.deepEqual([con(1) !== '', con(0), con(null), caminos.sigueLlegando([], 'Cebolla'), caminos.sigueLlegando(undefined, 'Cebolla')], [true, '', '', '', '']);
});

test('si el día de antes del corte ya había llegado menos, se dice junto al aviso; si no, no se dice nada', () => {
  const con = (l, ...cortes) => caminos.yaVenia({ cierres: cortes.map((desde) => ({ desde })) }, l, 'Limón'), DICE = 'El lunes 28 de diciembre, un día antes del corte, ya llegó menos limón: 544\u00a0t. En los cinco lunes anteriores llegaron de 773 a 1358.';
  assert.equal(con(SUELTOS, '2026-12-30', '2026-12-29'), DICE); // cuenta desde el primero de los cortes
  assert.equal(con(SUELTOS, '2026-12-31'), ''); // el 30 trajo de más, aunque el 28 hubiera traído de menos
  assert.match(con([{ ...SUELTOS[0], fecha: '2026-12-27' }], '2026-12-30'), /^El domingo 27 de diciembre, 3 días antes del corte, .*\. En los cinco domingos anteriores/);
  assert.deepEqual([con(SUELTOS, '2026-12-28'), con([], '2026-12-29'), con(undefined, '2026-12-29'), con([{ ...SUELTOS[0], valor: 773 }], '2026-12-29'), con([{ ...SUELTOS[0], valor: null }], '2026-12-29')], ['', '', '', '', '']);
  const cortes = caminos.cortadas(CAMINO), aviso = (l, mas) => String(vistas.avisoDe({ cortes, nombre: 'Limón', nodo: { sueltos: l, hoy: { fecha: DOMINGO } }, ...mas }, false)), antes = [{ ...SUELTOS[0], fecha: '2026-11-30' }];
  assert.match(aviso(antes), /ya llegó menos limón/);
  assert.doesNotMatch(aviso(antes, { cortes: null, vencidos: cortes }), /ya llegó menos/); // con el reporte vencido no se sabe si ese corte sigue
});

test('si el precio ya había subido antes del corte, el aviso lo dice con las dos fechas; si no es la misma variedad o no llegó a un salto, calla', () => {
  const saltado = { ...PRECIO, reciente: { ...PRECIO.reciente, indice: 6 } }, x = { cierres: [{ desde: '2026-12-29' }, { desde: '2026-12-25' }] };
  const diario = (v, mas = []) => [['2026-12-01', 9], ['2026-12-02', 2.65], ['2026-12-23', 2.7], ['2026-12-24', v], ['2026-12-25', 8], ['2026-12-30', 7.25], ...mas];
  const con = (v, precio = saltado, cortes = x, l = diario(v)) => caminos.yaHabiaSubido(cortes, precio, l), DICE = 'Antes del corte el precio ya había subido: el 24 dic, S/\u00a04,10 el kilo; el 2 dic, S/\u00a02,65.';
  assert.equal(con(4.1), DICE); // el día del corte no cuenta, ni el segundo corte
  assert.deepEqual([con(3.32) !== '', con(3.3)], [true, '']); // 25 % de 2,65 es 3,31
  assert.deepEqual([con(4.1, PRECIO), con(4.1, { ...saltado, reciente: { ...saltado.reciente, indice: 2 } })], ['', '']); // sin salto, o si bajó, el titular no cuenta un alza
  assert.deepEqual([con(4.1, { ...saltado, reciente: { ...saltado.reciente, valor: 7.5 } }), con(4.1, { ...saltado, reciente: { ...saltado.reciente, antes: { fecha: '2026-12-02', valor: 2.5 } } })], ['', '']); // otra variedad
  assert.equal(con(0, saltado, { cierres: [{ desde: '2026-12-02' }] }), ''); // el corte es de antes de esas cuatro semanas: el 9 del 1 dic no dice nada
  assert.deepEqual([con(0, saltado, x, undefined), con(0, saltado, x, []), caminos.yaHabiaSubido(x, undefined, diario(4.1)), con(0, { ...saltado, reciente: { ...saltado.reciente, antes: undefined } })], ['', '', '', '']);
  const d = doc(origen()); Object.assign(d.nodos[1], saltado); d.nodos.push({ id: 'consumo-papa', grupo: 'consumo', visitas: { mayor: diario(4.1), puesto: [] } });
  d.caminos = [{ ...CAMINO, origenes: CAMINO.origenes.map((o) => ({ ...o, cortes: (o.cortes ?? []).map((c) => ({ ...c, desde: '2026-12-25' })) })) }];
  const a = prepara(d, d.origenes[0], Date.parse('2027-01-01T12:00:00Z')), aviso = (y) => String(vistas.avisoDe(y, false));
  assert.ok(aviso(a).includes(DICE)); assert.ok(!aviso({ ...a, cortes: null, vencidos: a.cortes }).includes('ya había subido'));
  assert.ok(pasos(a, 4).at(-1).texto.includes(DICE)); // y al ver cómo pasó
});

test('la placa tapa su parte del tubo desde abajo, echado o en un teléfono, y el letrero le deja sitio', () => {
  const c = de4(origen()), con = (cerrada) => ({ ...c, tomas: c.tomas.map((x) => ({ ...x, cerrada })) }), dos = { ...MEDIDAS, en: [40, 100, 180], boca: 150 };
  const alto = (x, eje) => { const l = puntos(x.compuerta.placa).map((p) => p[eje]); return Math.max(...l) - Math.min(...l); };
  assert.equal(echados(c, dos).tomas[1].compuerta, null);
  const plana = dos, toda = echados(con(1), plana).tomas[1], media = echados(con(0.5), plana).tomas[1];
  assert.ok(Math.abs(alto(toda, 1) - 46) < 1.5, `${alto(toda, 1)}`); // 40 de tubo y 3 por lado
  assert.ok(Math.abs(alto(media, 1) - 26) < 1.5, `${alto(media, 1)}`);
  assert.ok(media.compuerta.senal[1] > toda.compuerta.senal[1]); // media cierra la mitad de abajo
  const baja = bajando(con(1), { ancho: 200, alto: 240, en: [20, 80, 140], k: 1, baja: 30 }).tomas[1];
  const hueco = (cerrada) => echados({ ...con(cerrada), tomas: con(cerrada).tomas.map((x) => ({ ...x, falta: 2 * x.falta })) }, { ...plana, k: 1.3 }).tomas[1].letrero;
  assert.ok(hueco(1).desde > hueco(0).desde + 20 && hueco(0).desde > 0);
  assert.equal(alto(baja, 1), 46);
  assert.ok(Math.abs(baja.compuerta.senal[0] - 24) < 0.11 && Math.abs(baja.compuerta.senal[1] - 80) < 0.11);
});

test('el letrero de lo que falta va por el medio de lo vacío y dobla con el tubo; donde no cabe, no va', () => {
  const c = de4(origen()), lima = (k) => echados(c, { ...MEDIDAS, k, en: [40, 100, 180], boca: 150 }).tomas[1];
  const [x, y] = puntos(lima(2).letrero.linea)[0];
  assert.deepEqual([x, y], [0, 100 - 23]); // vacío de 60 a 94: su medio es 77
  assert.ok(puntos(lima(2).letrero.linea).at(-1)[1] !== y);
  assert.deepEqual([lima(1.29).letrero, lima(1.3).letrero === null], [null, false]); // 17 t: 21,9 y 22,1 píxeles
});

test('un cambio de origen abre con que llegó lo de siempre, y después dice quién mandó menos', () => {
  const c = de4(Object.assign(origen((o) => { o.departamentos[1].serie = [5, 5, 5, 9, 9, 9]; }), { suele: { 4: [-9, 10] } })); // Lima 23 de 40, Junín 32 de 20, 1 sin lugar: 56 de 60
  assert.equal(caso(c), 'otro-origen');
  assert.match(todo(c), /^Llegó lo ordinario, de otros lugares la región Lima mandó 23\u00a0t y suele mandar 40\u00a0t La región Lima mandó 17\u00a0t menos; Junín puso 12\u00a0t de más\.$/);
  assert.doesNotMatch(todo(c), /Faltaron/);
  assert.equal(dice.segunda(c, PRECIO, DOMINGO, true), 'Llega 7\u00a0% menos, dentro de lo ordinario, y cuesta unas 3 veces lo usual en esta época.');
  // Con 60 de 60 no hay un cambio que llamar ordinario; «lo de siempre» llega hasta 5 %, para arriba o para abajo.
  const conJunin = (...serie) => de4(Object.assign(origen((o) => { o.departamentos[1].serie = [5, 5, ...serie]; }), { suele: { 4: [-9, 10] } }));
  assert.equal(dice.segunda(conJunin(9, 9, 9, 9), PRECIO, DOMINGO, true), 'Llega lo usual y cuesta unas 3 veces lo usual en esta época.');
  const abre = (x) => { const c5 = { ...c, cambio: x }; return todo(c5).split(',')[0]; };
  assert.deepEqual([-6, -5.4, 5, 5.6].map(abre), ['Llegó lo ordinario', 'Llegó lo de siempre', 'Llegó lo de siempre', 'Llegó lo ordinario']);
});

test('con cifras de siete dígitos las columnas se ensanchan; con las de siempre, no', () => {
  const con = (v) => String(vistas.filas(de4(origen((o) => { o.departamentos[1].serie = [0, 0, 0, 0, 0, v]; })), ''));
  assert.deepEqual([con(999_999), con(1_000_000)].map((x) => x.includes('cad-largas')), [false, true]);
});

test('«Origen no dicho» guarda su sitio y no se ve si esa semana no trajo nada', () => {
  const con = (v) => String(vistas.filas(de4(origen((o) => { o.sinLugar = [7, 0, 0, 0, 0, v]; })), ''));
  assert.deepEqual([con(0), con(1)].map((x) => x.includes('cad-vacia')), [true, false]);
  assert.doesNotMatch(String(vistas.filas({ ...de4(origen()), tomas: [{ ...de4(origen()).tomas[2], hay: 0, usual: 5 }] }, '')), /cad-vacia/); // si suele traer algo, que no haya traído nada es noticia
  assert.equal(con(0).match(/<li class="cad-toma/g).length, 3); // sigue ahí: nada salta al pasar las semanas
});

test('la tira promete una tabla con sus semanas, y la trae: lo que mandó, lo usual y el precio', () => {
  const a = papa(), t = String(vistas.semanas(a.lista[1], a)).replace(/<\/t[hd]>/g, ' | ').replace(/<[^>]+>/g, '');
  assert.match(tira(a), /Está en la tabla de semanas, más abajo\./);
  assert.match(t, /Región Lima, semana por semana/);
  assert.match(t, /27 dic \| 1 \| 10 \| unas 3 veces lo usual/);
  assert.equal(t.match(/ (nov|dic) \|/g).length, SEMANAS.length);
});

test('quien no ve la pantalla oye primero la noticia: la vía cerrada y el salto del precio', () => {
  const o = origen(), d = doc(o);
  d.caminos = [CAMINO];
  const a = (ahora, indice = 3.1) => { const x = prepara(d, o, Date.parse(ahora)); return { ...x, precio: { ...x.precio, reciente: { ...x.precio.reciente, indice } } }; }, oye = (x) => noticia(x, de4(o), DOMINGO);
  assert.match(oye(a('2027-01-01T12:00:00Z')), /^Cañete \(región Lima\) y Arequipa suelen mandar .*, y hay vías cerradas en su camino\. $/);
  assert.match(oye(a('2027-01-09T12:00:00Z', 6)), / y al 31 dic había vías cerradas en su camino\. El precio subió de golpe: S\/\u00a07,25 el kilo.*\. $/);
  for (const origenes of [[], [por('0401', 'Arequipa', 9, [COMUN])]]) {
    d.caminos = [{ ...CAMINO, origenes }];
    assert.equal(oye(a('2027-01-01T12:00:00Z')), ''); // lo que no pesa no es la noticia
  }
  assert.match(dice.enFrase(de4(o), PRECIO, DOMINGO, true), /^a Lima llegaron 51\u00a0t, 15\u00a0% menos que lo usual\. Precio al por mayor: el 30 dic, S\/\u00a07,25 el kilo de papa blanca, unas 3 veces lo usual\.$/);
  assert.match(dice.enFrase(de4(o), PRECIO, DOMINGO, false), /El precio, unas 3 veces lo usual\.$/);
});

const alLado = (x, fecha) => String(vistas.mientras([{ de: x.id, frase: 'Creemos que', nodo: { nombre: 'N', hoy: { valor: 22, fecha: '2026-12-31' }, normal: null, fuente: { institucion: 'MTC' }, ...x } }], fecha)).replace(/<[^>]+>/g, '');
test('un dato lleva su unidad: los cortes no son grados ni una estimación', () => {
  assert.match(alLado({ nombre: 'Cortes totales', unidad: 'cortes', normal: { valor: 2 } }), /Cortes totales: 22, al 31 dic; lo usual, 2$/);
  assert.match(alLado({ unidad: 'cortes', serie: [['2026-12-30', 14], ['2026-12-31', 22]] }), /N: 22, al 31 dic$/);
  assert.match(alLado({ unidad: 'soles por galón' }), /N: S\/\u00a022,00 el galón, al 31 dic$/);
  assert.match(alLado({ unidad: '°C de mínima', serie: [['2026-12-24', 21], ['2026-12-31', 22]], fuente: { institucion: 'Estimación propia' } }), /N: 22\u00a0°C, estimado, semana al 31 dic$/);
});

test('lo que no mueve el dibujo va al lado, sin medir o con su cuenta del costo; lo que se probó, no', () => {
  const o = origen(), d = doc(o);
  d.nodos.push(nodo('diesel', 'Diésel', [['2026-12-30', 21.1]]));
  d.enlaces = ['sin-dato', 'cuenta', 'efecto', 'estudio'].map((evidencia) => ({ id: evidencia, de: 'diesel', a: 'precio-papa', evidencia }));
  assert.deepEqual(prepara(d, o, AHORA).enlaces.map((e) => [e.evidencia, e.nodo.nombre]), [['sin-dato', 'Diésel'], ['cuenta', 'Diésel']]);
});

test('lo que nunca trajo un dato no ocupa lugar, y sin nada que poner no queda el título solo', () => {
  assert.equal(alLado({ unidad: 'mm', hoy: { valor: null } }), '');
});

test('lo que pasa a la vez va sin pregunta, sin flecha y sin la hipótesis del documento', () => {
  const todo = String(vistas.mientras([{ de: 'calor', frase: 'Creemos que el calor daña el cultivo', nodo: { id: 'calor', nombre: 'Noches', unidad: '°C de mínima', hoy: { valor: 22, fecha: '2026-12-31' }, normal: null, fuente: { institucion: 'MTC' } } }]));
  assert.doesNotMatch(todo, /Creemos|¿|→|title=/);
});

test('al mirar setiembre no se lee lo de diciembre: cada cosa va como estaba esa semana, y la que no se contaba no sale', () => {
  const calor = { unidad: '°C de mínima', serie: [['2026-12-13', 20], ['2026-12-20', 21], ['2026-12-27', 23]], usuales: [['2026-12-13', 16], ['2026-12-20', 17]], hoy: { valor: 23, fecha: '2026-12-27' }, normal: { valor: 18 } };
  const vias = { unidad: 'cortes', serie: [['2026-12-20', 4], ['2026-12-21', 5], ['2026-12-31', 22]], normal: { valor: 2 } };
  assert.match(alLado(calor, '2026-12-20'), /N: 21\u00a0°C, semana al 20 dic; lo usual, 17\u00a0°C$/);
  assert.match(alLado(vias, '2026-12-20'), /N: 4, al 20 dic$/); // ni el 5 del lunes siguiente, ni lo usual, que es de ahora
  assert.equal(alLado(vias, '2026-12-13'), '');
  assert.equal(alLado({ ...vias, serie: [['2026-12-13', 3], ['2026-12-31', 22]] }, '2026-12-20'), ''); // el domingo anterior es otra semana
  assert.match(alLado(vias), /N: 22, al 31 dic; lo usual, 2$/);
});

test('en el mapa, un triángulo por provincia con corte; una que el mapa no conoce no lo rompe', () => {
  const pais = { width: 10, height: 10, lonLat: { lon0: -80, lat1: 0, k: 1, cos: 1 }, departments: [], points: { '0403': [3, 4] } };
  assert.equal(String(mapa(pais, [], 1, '', ['0403', '9999'])).match(/cad-triangulo/g).length, 1);
  assert.doesNotMatch(String(mapa(pais, [], 1, '')), /cad-triangulo/);
});

// --- De dónde sale el documento --------------------------------------------------------------------------------------------

const REAL = JSON.parse(readFileSync(new URL('../../../public/assets/tablero/cadenas/cadenas.json', import.meta.url), 'utf8'));
/** El mismo, con hasta dónde es ordinario cada precio si no lo trae: sin eso «Todo el camino» no se ofrece. */
const CON_SUELE = { ...REAL, nodos: REAL.nodos.map((n) => (/^(precio|consumo)-/.test(n.id) ? { suele: [0.7, 1.5], ...n } : n)) };
const pedido = async (respuestas) => {
  const pidio = [], dijo = [], r = await trae(async (ruta) => { pidio.push(ruta); if (respuestas[ruta] instanceof Error) throw respuestas[ruta]; return structuredClone(respuestas[ruta]); }, (x) => dijo.push(x)).catch((e) => e);
  return { generado: r.generado, falla: r.message, pidio, dijo: dijo.join() };
};
test('primero lo último del robot, y entonces la copia del sitio ni se pide', async () => {
  const x = await pedido({ [ROBOT]: { ...REAL, generado: '2027-01-01T09:00:00Z' }, [COPIA]: REAL });
  assert.deepEqual([x.generado, x.pidio, x.dijo], ['2027-01-01T09:00:00Z', [ROBOT], '']);
});
test('si lo del robot no llega o no pasa la revisión, va la copia, y la consola dice por qué', async () => {
  const sinRed = await pedido({ [ROBOT]: new Error('no respondió en 20 segundos'), [COPIA]: REAL }), malo = await pedido({ [ROBOT]: { ...REAL, caminos: [{}] }, [COPIA]: REAL });
  assert.deepEqual([sinRed.generado, malo.generado], [REAL.generado, REAL.generado]);
  assert.match(sinRed.dijo, /se usa assets\/.* data\/.* no sirvió: no respondió en 20 segundos/);
  assert.match(malo.dijo, /data\/.* no sirvió: .*K11/);
});
test('si ninguna sirve, la página no se dibuja a medias y el error nombra las dos', async () => {
  const x = await pedido({ [ROBOT]: new Error('sin conexión'), [COPIA]: new Error('HTTP 404') });
  assert.match(x.falla, /data\/.*sin conexión.*assets\/.*HTTP 404/);
});

test('con la página abierta entra lo nuevo y nunca se retrocede', () => {
  const de = (generado) => ({ generado }), va = de('2027-01-01T09:00:00Z');
  assert.deepEqual([de('2027-01-01T12:00:00Z'), de('2027-01-01T09:00:00Z'), de('2026-12-31T09:00:00Z'), null].map((x) => elMasNuevo(va, x) !== va), [true, false, false, false]);
});
test('abierta, pregunta cada media hora; no interrumpe a quien mira la historia, y al cerrarse deja de preguntar', async (t) => {
  mock.timers.enable({ apis: ['setInterval', 'Date'], now: AHORA });
  const antes = globalThis.document, oye = {}; t.after(() => { mock.timers.reset(); globalThis.document = antes; });
  globalThis.document = { hidden: false, addEventListener: (k, f) => { oye[k] = f; }, removeEventListener: (k, f) => { if (oye[k] === f) delete oye[k]; } };
  let sigue = true, mirado = 0; const caja = { get isConnected() { mirado += 1; return sigue; } }, visto = [], llegan = [{ generado: '2027-01-01T12:00:00Z' }, null, { generado: '2026-01-01T00:00:00Z' }, { generado: '2027-01-02T12:00:00Z' }, { generado: '2027-01-03T12:00:00Z' }]; let libre = true, pedidos = 0;
  const pasa = async (ms) => { mock.timers.tick(ms); await new Promise((r) => { setImmediate(r); }); };
  vigila({ caja, doc: { generado: '2027-01-01T09:00:00Z' }, mira: (d) => visto.push(d.generado.slice(0, 13)), libre: () => libre, traeOtra: async () => { pedidos += 1; const d = llegan.shift(); if (!d) throw new Error('sin red'); return d; } });
  await pasa(CADA - 1); assert.equal(pedidos, 0);
  await pasa(1); await pasa(CADA); await pasa(CADA);
  assert.deepEqual(visto, Array(3).fill('2027-01-01T12')); // entra lo nuevo; sin red o con algo más viejo, sigue lo que había, y se vuelve a escribir
  libre = false; await pasa(CADA); assert.equal(visto.length, 3);
  libre = true; document.hidden = true; await pasa(CADA); assert.equal(pedidos, 4);
  document.hidden = false; oye.visibilitychange(); await pasa(0);
  assert.deepEqual([pedidos, visto.at(-1)], [5, '2027-01-03T12']);
  sigue = false; mirado = 0; for (let k = 0; k < 3; k += 1) await pasa(CADA);
  assert.deepEqual([pedidos, mirado, Object.keys(oye)], [5, 1, []]); // la primera vez ve que ya no está, y no hay segunda
});
test('una vista que el documento nuevo ya no trae lleva a la de los orígenes, y las otras se quedan; la del camino dice de dónde salen sus dos datos', () => {
  const de = (vista, mas = {}) => conDocumento({ n: 4, vista }, { ...doc(origen()), ...mas }, AHORA);
  assert.deepEqual(['viaje', 'chacra', 'origen', undefined].map((v) => de(v).vista), ['origen', 'origen', 'origen', 'origen']);
  const MTC = { institucion: 'MTC', url: 'https://ejemplo.pe/vias' }, VIAJE = { km: 400, kmLarga: 800, antes: { fecha: '2026-02-04', valor: 10 }, hoy: { fecha: '2026-12-30', valor: 15 }, pct: { via: 100, diesel: 50, juntos: 200, extra: 50 }, centimos: { via: [2, 6], diesel: [1, 3], juntos: [4, 12] } };
  const conVia = { caminos: [{ nodo: 'abasto-papa', fecha: '2026-12-31', origenes: [{ lugar: '12', nombre: 'Junín', parte: 40, desvio: 'abierto', viaje: VIAJE, cortes: [{ via: 'PE-22', lugar: '1201', km: '100', desde: '2026-12-30', que: 'Huaico' }] }] }] };
  const d = doc(origen()), con = de('viaje', { ...conVia, nodos: [...d.nodos, nodo('diesel', 'Diésel', [['2026-12-30', 15]], { fuente: { institucion: 'OSINERGMIN', url: 'https://ejemplo.pe/d' } }), nodo('vias', 'Vías', [['2026-12-31', 1]], { fuente: MTC })] });
  assert.deepEqual([con.vista, con.fuentes.diesel?.institucion, con.fuentes.vias], ['viaje', 'OSINERGMIN', con.son[0].vias]); assert.ok(con.son[0].vias);
  const aviso = (viaje) => /Ver cuánto más gasta un camión/.test(String(pagina(Object.assign(con, { vista: 'origen', viaje }))));
  assert.deepEqual([aviso(con.viaje), aviso({ l: [{ id: 'papa', origenes: [] }] }), aviso(null)], [true, false, false]); // el botón no lleva a donde no hay vuelta que contar
});
test('al entrar datos nuevos, la última semana pasa a ser la nueva, y quien miraba otra sigue en la suya', () => {
  const otra = () => origen((o) => { o.semanas = [...SEMANAS.slice(1), '2027-01-03']; }), con = (mas) => conDocumento({ n: 4, ...mas }, doc(origen()), AHORA);
  const e = con({});
  assert.deepEqual([e.alimento, e.i, e.puesta, e.paso], ['papa', 5, '15', -1]);
  conDocumento(e, doc(otra()), AHORA);
  assert.deepEqual([e.i, actualDe(e).origen.semanas[e.i]], [5, '2027-01-03']);
  const mira = (i, puesta, abierta = '') => { const x = Object.assign(con({}), { i, puesta }); x.son[0].abierta = abierta; return conDocumento(x, doc(otra()), AHORA); };
  const cuarta = mira(4, '12');
  assert.deepEqual([cuarta.i, actualDe(cuarta).origen.semanas[cuarta.i], cuarta.puesta], [3, '2026-12-20', '12']);
  assert.equal(mira(3, '12').i, 5); // esa semana ya no junta cuatro: va la última
  assert.deepEqual([mira(5, '').puesta, mira(5, '', '15').puesta, mira(5, '99').puesta], ['', '', '15']); // «todo» es una elección; un lugar que ya no está, no
  const abierta = mira(5, '1505', '15');
  assert.deepEqual([abierta.puesta, actualDe(abierta).lista.some((x) => x.lugar === '1505')], ['1505', true]);
});

// --- La historia ----------------------------------------------------------------------------------------------------------

const contada = (o) => pasos(prepara(doc(o), o), 4);
test('la historia va en orden de semanas y cada paso dice su lugar', () => {
  const l = contada(origen());
  assert.deepEqual(l.map((p) => [p.titulo, p.i, p.puesta]), [['De dónde venía', 3, '15'], ['Desde cuándo manda menos', 4, '15'], ['Quién lo cubrió', 5, '12'], ['Y el precio', 5, '']]);
  assert.match(l[1].texto, /semana del 14 dic, la región Lima .* 2\u00a0t de 10\u00a0t/);
  assert.match(l[2].texto, /^Unos dejaron de mandar 17\u00a0t\. Junín puso 7\u00a0t más que de costumbre: 4 de cada 10\.$/); // 7 de 17
});

test('si el lugar suele entrar a mitad del año, se cuenta desde cuándo le tocaba', () => {
  const l = contada(origen((o) => { o.departamentos[0].usual = [1, 2, 4, 5, 9, 10]; o.departamentos[1].serie = [5, 5, 5, 5, 5, 5]; }));
  assert.deepEqual(l.filter((p) => p.titulo === 'A quién le tocaba').map((p) => [p.i, /10\u00a0t/.test(p.texto)]), [[3, true]]);
  assert.deepEqual(l.map((p) => p.i), [3, 3, 4, 5, 5]); // la historia no vuelve atrás
});

test('un salto después de la última semana tiene su paso, con todos los días; sin salto no', () => {
  const o = origen(), con = (indice) => { const a = prepara(doc(o), o); return pasos({ ...a, nodo: { ...a.nodo, sueltos: SUELTOS }, precio: { ...a.precio, reciente: { ...a.precio.reciente, indice, variedad: 'Limón sutil, en bolsa' } } }, 4); };
  const l = con(6);
  assert.deepEqual(l.slice(-2).map((p) => p.titulo), ['Los días siguientes', 'Y el precio']);
  assert.equal(l.at(-2).dias.length, 3);
  assert.match(l.at(-1).texto, /^El kilo de limón sutil, en bolsa, pasó de/);
  assert.ok(con(3).every((p) => p.titulo !== 'Los días siguientes'));
});

test('la historia termina en hoy solo si pesa: desde la décima parte', () => {
  const o = origen(), con = (parte) => { const d = doc(o); d.caminos = [{ ...CAMINO, origenes: [por('1505', 'Cañete', parte, [COMUN], 'no-hay'), por('1502', 'Barranca', 100 - parte)] }]; return pasos(prepara(d, o, AHORA), 4).at(-1); };
  assert.deepEqual([con(10).titulo, con(10).hoy, con(9.9).titulo], ['Y las vías, al 31 dic', true, 'Y el precio']);
});

test('si nadie mandó de más, el hueco queda entero y se dice', () => {
  const l = contada(origen((o) => { o.departamentos[1].serie = [5, 5, 5, 5, 5, 5]; }));
  assert.match(l.at(-2).texto, /^Nadie mandó más/);
});

test('ninguna frase dice por qué', () => {
  const casos = [origen(), origen((o) => { o.departamentos[1].serie = [5, 5, 20, 20, 20, 20]; }), origen((o) => { o.departamentos[1].serie = [5, 5, 5, 9, 9, 9]; })];
  for (const o of casos) for (const t of [...contada(o).map((p) => p.texto), ...dice.respuesta(de4(o), DOMINGO), dice.segunda(de4(o), PRECIO, DOMINGO, true), dice.enDias(SUELTOS)]) assert.doesNotMatch(t, /debid|porque|por (culpa|eso|ello|el|la)\b|caus|provoc|gracias|afect|hizo|hace que/iu);
});
