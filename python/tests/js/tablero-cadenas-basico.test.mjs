// «Comer lo básico»: cuánto cambió ya en cada departamento lo que cuesta comer, y entre cuánto y cuánto cambiaría. Datos de ejemplo.
import test from 'node:test';
import assert from 'node:assert/strict';

const de = (m) => import(new URL(`../../../public/assets/js/tablero/cadenas/${m}.js`, import.meta.url));
const [{ alturas, mirado, prepara }, { calla, callaCorto, enSoles, QUE_ES, segunda, titular, yaPaso }, { filas, mapa, tabla, traza, tubo }, { pagina }, { conDocumento }] = await Promise.all(['basico-modelo', 'basico-dice', 'basico-vistas', 'basico', 'pantalla'].map(de));

// --- El ejemplo ---------------------------------------------------------------------------------------------------------------

const ya = (pct, usual = [-4, 4]) => ({ desde: '2026-12-07', hasta: '2027-01-03', pct, usual });
const cambio = (p05, p10, p90, p95) => ({ p05, p10, p25: p10, p50: p10, p75: p90, p90, p95 });
const depto = (departamento, nombre, mas) => ({ departamento, nombre, desde: '2027-01-04', hasta: '2027-01-31', vale: '2027-01-12', cambio: null, publicable: true, ...mas });
const PIURA = depto('20', 'Piura', { yaCambio: ya(20, [-5, 5]), cambio: cambio(-30, -22, 21, 30), publicable: false, motivo: 'su rango mide 43 puntos, y de más de 40 casi no hubo casos con que probarlo' });
const LIMA = depto('15', 'Lima', { yaCambio: ya(6), cambio: cambio(-12, -10, 10, 12) });
const CALLAO = depto('07', 'Callao', { yaCambio: ya(2), cambio: cambio(1, 2, 8, 11) }); // todo sobre cero: va el rango de 9 de cada 10
const HUANUCO = depto('10', 'Huánuco', { publicable: false, motivo: 'su último precio es del 2026-12-18' });
const TODOS = [HUANUCO, CALLAO, LIMA, PIURA], m = prepara({ basicos: TODOS }), sinYa = (l) => l.map(({ yaCambio, ...x }) => x);
const sinMarcas = (x) => String(x).replace(/<[^>]+>/g, ' ').replace(/[\s\u00a0]+/g, ' ').trim();
const M = { alto: 300, letra: 10, quieto: false }, FUENTES = { puesto: { institucion: 'MIDAGRI', url: 'https://ejemplo.pe' } };
const ver = (basicos = TODOS, id) => String(pagina({ basico: prepara({ basicos }), depto: id, fuentes: FUENTES }, M));
const hoja = (x) => m.l.find((y) => y.nombre === x);

// --- Las cuentas ----------------------------------------------------------------------------------------------------------------

test('van de lo que más subió a lo que menos, y al final el que no trae precio; de un rango no sale ningún puesto', () => {
  assert.deepEqual(m.l.map((x) => x.nombre), ['Piura', 'Lima', 'Callao', 'Huánuco']);
  assert.deepEqual(prepara({ basicos: sinYa(TODOS) }).l.map((x) => x.nombre), ['Callao', 'Huánuco', 'Lima', 'Piura']);
  assert.deepEqual(m.l.map((x) => x.rango), [null, [-10, 10], [1, 11], null]); // el que no se publica no enseña su rango, aunque el documento lo traiga
});

test('sin nada que decir de nadie, la vista no está', () => {
  assert.deepEqual([prepara({}), prepara({ basicos: [] }), prepara({ basicos: [HUANUCO] })], [null, null, null]);
});

test('se pinta contra lo que cambia cada uno, y con la cifra que se lee', () => {
  const va = (pct, usual) => prepara({ basicos: [depto('15', 'Lima', { yaCambio: ya(pct, usual), publicable: false })] }).l[0].ya.va;
  assert.deepEqual([va(4), va(4.1), va(9.4), va(9.5), va(12, [-5, 12]), va(-4), va(-4.1)], ['igual', 'algo', 'algo', 'mucho', 'igual', 'igual', 'menos']);
});

test('lo que viene se cuenta desde lo que ya cuesta, no desde antes', () => {
  const a = (x) => Object.entries(alturas(x)).map(([k, v]) => `${k} ${Math.round(v * 10) / 10}`);
  assert.deepEqual([a(hoja('Lima')), a(hoja('Piura')), a(prepara({ basicos: sinYa(TODOS) }).l[2])], [['ahora 106', 'de 95.4', 'hasta 116.6'], ['ahora 120'], ['ahora 100', 'de 90', 'hasta 110']]);
});

test('se abre en Lima; un departamento que no está no deja la vista vacía', () => {
  assert.deepEqual([mirado(m, undefined), mirado(m, '20'), mirado(m, '99')].map((x) => x.nombre), ['Lima', 'Piura', 'Lima']);
  assert.equal(mirado(prepara({ basicos: [PIURA] }), undefined).nombre, 'Piura');
});

// --- El dibujo ------------------------------------------------------------------------------------------------------------------

const barras = (h, nombre) => { const f = String(h).split('<li>').find((x) => x.includes(`<b>${nombre}</b>`)); return [...f.matchAll(/<rect class="([^"]+)" x="([\d.]+)%" width="([\d.]+)%"/g)].map(([, c, x, w]) => [c, Number(x), Number(w)]); };
test('cada barra va de su cero a su cifra, y 1 % mide lo mismo en las dos columnas', () => {
  const h = filas(m, '15'); assert.match(String(h), /data-ya="25" data-va="25"/); // de −5 a 20 y de −10 a 15
  assert.deepEqual(barras(h, 'Piura'), [['bas-suele', 0, 40], ['bas-fue bas-mucho', 20, 80]]);
  assert.deepEqual(barras(h, 'Lima'), [['bas-suele', 4, 32], ['bas-fue bas-algo', 20, 24], ['bas-baja', 0, 40], ['bas-sube', 40, 40]]); // 4 puntos y 4 más son 8 de 25
  assert.deepEqual(barras(h, 'Callao').slice(2), [['bas-baja', 44, 0], ['bas-sube', 44, 40]]); // todo más caro: nada del lado barato
  assert.deepEqual(barras(h, 'Huánuco'), []);
});

test('el que no dice lo que viene lleva el porqué en su renglón; «s/d» queda para lo que no se sabe', () => {
  const f = (x) => sinMarcas(String(filas(m, '15')).split('<li>').find((y) => y.includes(`<b>${x}</b>`)));
  assert.deepEqual([f('Piura'), f('Lima'), f('Huánuco')], ['Piura , ya cambió +20 % , cambiaría sin pronóstico', 'Lima , ya cambió +6 % , cambiaría −10 a +10 %', 'Huánuco , ya cambió s/d , cambiaría último precio, 18 dic']);
});

test('el tubo mide lo que cuesta, con la misma escala en todos', () => {
  const t = traza(hoja('Lima'), M, m.tope), y = (v) => Math.round(t.y(v) * 10) / 10; assert.equal(m.tope, 120);
  assert.deepEqual([y(0), y(100), y(106), y(120)], [300, 72.5, 58.9, 27]); // el más alto de todos llega justo bajo los letreros
  assert.match(t.demas, /^M27 72\.5C.* 37 58\.9C.*64 58\.9/); assert.equal(t.seguroDemas, ''); // lo más barato que puede quedar, 95,4, está bajo lo de antes
  assert.match(t.abre, /74 34\.7.*100 34\.7/); assert.match(t.abre, /100 83/);
  assert.notEqual(traza(hoja('Callao'), M, m.tope).seguroDemas, ''); // desde 103: esa parte ya no se va
  assert.equal(traza(hoja('Piura'), M, m.tope).abre, undefined);
});

test('el tubo del que calla no se abre, y el que se oye dice lo mismo que el que se ve', () => {
  const t = (x) => String(tubo(m, hoja(x), M)); assert.match(sinMarcas(t('Piura')), /antes 9 nov–6 dic \+20 % 7 dic–3 ene sin pronóstico$/);
  const letreros = [LIMA, PIURA].flatMap(({ nombre }) => { const x = prepara({ basicos: [LIMA, PIURA] }); return [...String(tubo(x, x.l.find((y) => y.nombre === nombre), M)).matchAll(/<text class="(bas-letrero[^"]*)" x="([\d.]+)%"/g)]; });
  assert.ok(letreros.some((l) => l[2] === '100')); for (const [, clase, en1] of letreros) assert.equal(clase.includes('bas-al-borde'), en1 === '100'); // pegado al borde, termina ahí: si empieza, se corta
  const conMotivo = (motivo) => { const l = [LIMA, { ...PIURA, motivo }], x = prepara({ basicos: l }); return sinMarcas(String(tubo(x, x.l.find((y) => y.nombre === 'Piura'), M))); };
  assert.match(conMotivo('su último precio es del 2026-12-18'), /7 dic–3 ene último precio 18 dic$/); assert.match(conMotivo('todavía no lo revisa quien valida'), /7 dic–3 ene s\/d 4–31 ene$/); // lo mismo que dice su renglón
  assert.doesNotMatch(t('Piura'), /bas-abre/); assert.match(t('Lima'), /aria-label="Lima\. Antes, 100\. Ya cambió: \+6.%\. Cambiaría: −10 a \+10.%\."/);
  assert.match(t('Lima'), /bas-corre/); assert.doesNotMatch(String(tubo(m, hoja('Lima'), { ...M, quieto: true })), /bas-corre/);
});

test('el mapa pinta lo que ya pasó; de un rango no pinta nada', () => {
  const pais = { width: 10, height: 10, departments: [['15', 'Lima'], ['20', 'Piura'], ['07', 'Callao'], ['10', 'Huánuco'], ['02', 'Áncash']].map(([code, name]) => ({ code, name, d: 'M0 0' })) };
  const van = (x) => Object.fromEntries([...String(mapa(pais, x, '15')).matchAll(/<path class="([^"]+)" (data-depto="\d+")? ?d="[^"]*"><title>([^<]+)/g)].map(([, c, toca, n]) => [n, [c, Boolean(toca)]]));
  assert.deepEqual(van(m), { Piura: ['bas-mucho', true], Callao: ['bas-igual', true], 'Huánuco': ['bas-nada', true], 'Áncash': ['bas-nada', false], Lima: ['bas-algo bas-puesto', true] });
  assert.deepEqual(new Set(Object.values(van(prepara({ basicos: sinYa(TODOS) }))).map(([c]) => c.split(' ')[0])), new Set(['bas-igual', 'bas-nada']));
  assert.match(String(mapa(pais, m, '15')), /Lima<\/title><\/path><\/svg>$/); // el borde del que se mira no queda debajo de otro
});

// --- Las palabras ------------------------------------------------------------------------------------------------------------------

test('el titular dice el que más subió y Lima', () => {
  const t = (...l) => { const x = prepara({ basicos: l }); return sinMarcas(titular(x, mirado(x))); }, con = (x, pct) => ({ ...x, yaCambio: ya(pct) });
  assert.equal(t(...TODOS), 'En las últimas cuatro semanas, lo básico costó 20 % más que en las cuatro anteriores en los mercados de Piura , y 6 % más en los de Lima .');
  assert.equal(t(CALLAO), 'En las últimas cuatro semanas, lo básico costó 2 % más que en las cuatro anteriores en los mercados del Callao .');
  assert.deepEqual([t(PIURA, con(LIMA, 0.4)), t(con(LIMA, 30), PIURA)], ['20 % más que en las cuatro anteriores en los mercados de Piura .', '30 % más que en las cuatro anteriores en los mercados de Lima .'].map((x) => `En las últimas cuatro semanas, lo básico costó ${x}`));
  assert.deepEqual([t(con(LIMA, -3), con(CALLAO, 0.3)), t(con(CALLAO, 0.3)), t(con(PIURA, -1), con(LIMA, -3))], ['En las últimas cuatro semanas, lo básico no costó más que en las cuatro anteriores en los mercados de 1 departamento y el Callao.', 'En las últimas cuatro semanas, lo básico no costó más que en las cuatro anteriores en los mercados del Callao.', 'En las últimas cuatro semanas, lo básico no costó más que en las cuatro anteriores en los mercados de los 2 departamentos.']);
  assert.equal(t(...sinYa(TODOS)), 'En los mercados de Lima, lo básico costaría de 10 % menos a 10 % más en las próximas cuatro semanas que en las cuatro que terminaron.');
});

const FAMILIAS = 'Lo que pagan las familias suele cambiar menos que los precios de los mercados.';
test('lo que ya pasó es de los mercados, y nada dice que sea lo que pagan o sienten las familias: solo, pegado a los soles, que eso suele cambiar menos', () => {
  for (const l of [TODOS, [CALLAO], sinYa(TODOS)]) for (const { id } of prepara({ basicos: l }).l) {
    const h = ver(l, id), todo = sinMarcas(h), t = todo.replace(FAMILIAS, ''), enPlata = h.includes('bas-soles'); assert.equal(todo.includes(FAMILIAS), enPlata, id); assert.equal(todo.includes('INEI, Enaho 2022 a 2024'), enPlata, id); assert.doesNotMatch(t, /famil|pagan|sienten|bolsillo/i);
    if (enPlata) assert.match(h, /class="bas-soles" data-desde="1">[\s\S]*?<\/p><p class="bas-familias" data-desde="1">/);
    assert.doesNotMatch(t, /comer lo básico (subió|no subió|costó|costaría)/); assert.match(t, /¿Cuánto subió lo básico en los mercados/);
  }
});

test('en cuántos subió: los que no tienen precio no cuentan, y nunca «todos» si alguno no subió', () => {
  const s = (...l) => segunda(prepara({ basicos: l })), con = (x, pct) => ({ ...x, yaCambio: ya(pct) });
  assert.deepEqual([s(PIURA, LIMA, CALLAO), s(PIURA, LIMA), s(PIURA, con(LIMA, 0), CALLAO)], ['Subió en 2 departamentos y el Callao, todos los que tienen precio; en 2 de los 3, más de lo ordinario.', 'Subió en 2 departamentos, todos los que tienen precio; en todos, más de lo ordinario.', 'Subió en 2 de los 3 lugares con precio; en 1, más de lo ordinario.']);
  assert.deepEqual([s(CALLAO, con(LIMA, 1)), s(CALLAO), s(con(LIMA, -2)), s(...sinYa(TODOS))], ['Subió en 1 departamento y el Callao, todos los que tienen precio.', 'Subió en el Callao, el único con precio.', '', '']);
});

test('lo que ya pasó va siempre con las fechas de sus cuatro semanas', () => {
  const t = (pct) => sinMarcas(yaPaso(prepara({ basicos: [{ ...CALLAO, yaCambio: ya(pct) }] }).l[0]));
  assert.deepEqual([t(5.5), t(-3), t(0.4)], ['En los mercados del Callao, lo básico costó 6 % más del 7 dic al 3 ene que en las cuatro semanas de antes.', 'En los mercados del Callao, lo básico costó 3 % menos del 7 dic al 3 ene que en las cuatro semanas de antes.', 'En los mercados del Callao, lo básico costó lo mismo, del 7 dic al 3 ene, que en las cuatro semanas de antes.']);
  assert.equal(yaPaso(hoja('Huánuco')), ''); // ya dice de cuándo es su último precio
  const sinPapa = prepara({ basicos: [PIURA, { ...LIMA, yaCambio: undefined }] }), dice = (l, id) => sinMarcas(ver(l, id)), SIN = 'No se sabe cuánto cambió ya: en esas ocho semanas no hay precio de algo que pesa mucho en lo básico.';
  assert.equal(yaPaso(sinPapa.l[1]), SIN);
  assert.deepEqual([dice([PIURA, { ...LIMA, yaCambio: undefined }], '15').includes(SIN), dice(TODOS, '15').includes('No se sabe'), dice(sinYa(TODOS), '15').includes('No se sabe')], [true, false, false]); // si nadie trae lo que pasó, la columna no está
});

test('en soles: de cada 100 que costaba, cuántos ya son y entre cuáles quedaría, con las fechas de las tres partes y redondeando el producto', () => {
  const dice = (x) => sinMarcas(enSoles(x)), uno = (x, mas) => prepara({ basicos: [{ ...x, ...mas }] }).l[0];
  assert.equal(dice(hoja('Lima')), 'De cada S/ 100 que costaba del 9 nov al 6 dic, S/ 106 del 7 dic al 3 ene, y entre S/ 95 y S/ 117 del 4 al 31 ene.');
  assert.match(dice(uno(LIMA, { yaCambio: ya(5.6), cambio: cambio(-9, -5.6, 5.4, 8) })), /S\/ 106 .* entre S\/ 100 y S\/ 111 /); // 105,6 por 0,944 y por 1,054: 99,7 y 111,3
  assert.match(dice(uno(LIMA, { yaCambio: ya(13.6), cambio: cambio(-9, -8.5, 8.5, 9) })), /S\/ 114 .* entre S\/ 104 y S\/ 123 /); // con 14, −9 y +9 ya redondeados saldrían 104 y 124
  assert.match(dice(hoja('Callao')), /S\/ 102 .* entre S\/ 103 y S\/ 113 /); // todo sobre cero: el rango de 9 de cada 10, de 1 a 11
  assert.equal(dice(hoja('Piura')), 'De cada S/ 100 que costaba del 9 nov al 6 dic, S/ 120 del 7 dic al 3 ene.'); // no se publica su rango
  assert.equal(enSoles(hoja('Huánuco')), '');
});

test('con la cuenta en soles a la vista, los porcentajes quedan para el detalle; sin ella, son lo primero', () => {
  const p = (l, id) => [...ver(l, id).match(/class="bas-suyo"[\s\S]*?<div class="bas-todos"/)[0].matchAll(/<p[^>]*data-desde="(\d)">([\s\S]*?)<\/p>/g)].map(([, n, x]) => [n, sinMarcas(x).split(' ').slice(0, 3).join(' ')]).filter(([, x]) => x);
  assert.deepEqual([p(TODOS, '15'), p(TODOS, '20')], [[['1', 'De cada S/'], ['1', 'Lo que pagan'], ['4', 'En los mercados'], ['4', 'En los mercados']], [['1', 'De cada S/'], ['1', 'Lo que pagan'], ['4', 'En los mercados'], ['1', 'Sus precios cambian']]]);
  assert.deepEqual([p([PIURA, { ...LIMA, yaCambio: undefined }], '15'), p(TODOS, '10')], [[['1', 'No se sabe'], ['1', 'En los mercados']], [['1', 'Su último precio']]]);
});

test('el que calla dice por qué si es cosa de sus precios; lo demás no sale en la pantalla', () => {
  assert.deepEqual(['su último precio es del 2026-12-18', PIURA.motivo, 'todavía no lo revisa quien valida', ''].map((motivo) => calla({ motivo })), ['Su último precio es del 18 dic.', 'Sus precios cambian demasiado para decir cuánto costaría.', '', '']);
  assert.deepEqual(['todavía no lo revisa quien valida', ''].map((motivo) => callaCorto({ motivo })), ['s/d', 's/d']);
  assert.match(sinMarcas(ver(TODOS, '20')), /Sus precios cambian demasiado/); assert.doesNotMatch(sinMarcas(ver(TODOS, '20')), /puntos|casos|probar|valida|\b22\b|undefined|NaN/);
});

test('un lunes con muchos callados: cada uno dice por qué, los que hablan siguen primero, y donde el precio se repite tampoco se dice lo que ya pasó', () => {
  const calladoPor = (id, nombre, motivo, mas = {}) => depto(id, nombre, { publicable: false, motivo, ...mas });
  const l = [calladoPor('06', 'Cajamarca', 'su precio se repite: 71 de cada 100 soles de lo básico llevan el precio de la semana anterior', { yaCambio: ya(0), cambio: cambio(-3, -2, 2, 3) }), calladoPor('19', 'Pasco', 'menos de cuatro de cada cinco alimentos básicos tuvieron precio en el último mes'),
    calladoPor('18', 'Moquegua', 'en el último mes no hay precio del pollo, que es 14 de cada 100 soles de lo básico', { yaCambio: ya(9) }), HUANUCO, calladoPor('25', 'Ucayali', 'todavía no lo revisa quien valida'), LIMA, CALLAO];
  const x = prepara({ basicos: l }), dice = (id) => sinMarcas(ver(l, id)).match(/<?\b(Su precio oficial[^.]*\.|En el último mes[^.]*\.|Su último precio[^.]*\.)/)?.[1];
  assert.deepEqual(x.l.map((y) => [y.nombre, callaCorto(y)]), [['Moquegua', 'pocos precios'], ['Lima', 's/d'], ['Callao', 's/d'], ['Cajamarca', 'precio repetido'], ['Huánuco', 'último precio, 18 dic'], ['Pasco', 'pocos precios'], ['Ucayali', 's/d']]);
  assert.deepEqual(['06', '19', '18', '10', '25'].map(dice), ['Su precio oficial se repite de una semana a otra: puede haber subido o bajado sin que se vea ahí.', 'En el último mes, menos de cuatro de cada cinco de sus alimentos básicos tuvieron precio.', 'En el último mes no hay precio del pollo, que es 14 de cada 100 soles de lo básico.', 'Su último precio es del 18 dic.', undefined]);
  assert.equal(x.con.some((y) => y.nombre === 'Cajamarca'), false); assert.equal(segunda(x), 'Subió en 2 departamentos y el Callao, todos los que tienen precio; en 2 de los 3, más de lo ordinario.'); assert.doesNotMatch(sinMarcas(ver(l, '25')), /valida|revisa|undefined/);
});

test('la página nombra los que no tienen renglón y no promete un alza', () => {
  assert.ok(sinMarcas(ver()).includes(QUE_ES)); assert.match(QUE_ES, /al menos la mitad de los hogares de cada departamento, a los precios de sus mercados\.$/);
  assert.match(String(ver()).replace(/<[^>]*>/g, ''), /\. Lo básico:/, 'en una laptop las dos van en el mismo renglón: sin el espacio, se pegan');
  const t = sinMarcas(ver()); assert.match(t, /Sin dato: (.*, )?Áncash, .* y [^.]+\. Fuentes: MIDAGRI/); assert.doesNotMatch(t.match(/Sin dato: [^.]+\. /)[0], /Huánuco|Lima|Piura|Callao/);
  assert.doesNotMatch(t, /subirá|probab|pasará|alerta|crítico|undefined|NaN|null/i);
  assert.match(sinMarcas(tabla(m)), /Piura \+20 % −5 a \+5 % sin pronóstico Lima \+6 % −4 a \+4 % −10 a \+10 %/);
  assert.doesNotMatch(sinMarcas(ver(sinYa(TODOS))), /ya cambió|antes|suele|ordinario,|s\/d %/i);
});

// --- En la pantalla ------------------------------------------------------------------------------------------------------------------

test('sin lo básico en el documento, su dirección lleva a otra vista', () => {
  const fuente = { institucion: 'X', url: 'https://ejemplo.pe' }, semanas = ['2026-12-06', '2026-12-13', '2026-12-20', '2026-12-27'], lugares = [{ lugar: '15', nombre: 'Lima', serie: [1, 1, 1, 1], usual: [1, 1, 1, 1], atras: [] }];
  const nodos = [{ id: 'abasto-papa', nombre: 'Papa', hoy: { valor: 4, fecha: '2026-12-27' }, serie: semanas.map((f) => [f, 4]), maxDias: 14, fuente }, { id: 'precio-papa', nombre: 'Precio', hoy: { valor: 2, fecha: '2026-12-27' }, serie: semanas.map((f) => [f, 2]), maxDias: 14, fuente }];
  const abre = (basicos) => conDocumento({ n: 4, vista: 'basico' }, { nodos, origenes: [{ nodo: 'abasto-papa', semanas, sinLugar: [0, 0, 0, 0], atras: [], departamentos: lugares, provincias: [] }], limites: [], enlaces: [], avisos: [], pronosticos: [], caminos: [], basicos }, Date.parse('2027-01-04T15:00:00Z')).vista;
  assert.deepEqual([abre(TODOS), abre([]), abre(undefined)], ['basico', 'origen', 'origen']);
});
