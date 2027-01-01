// «En el camino»: cuánto más gasta en diésel un camión que tiene que dar la vuelta. Datos de ejemplo; lo esperado se sacó con lápiz, no corriendo el código.
import test from 'node:test';
import assert from 'node:assert/strict';

const de = (m) => import(new URL(`../../../public/assets/js/tablero/cadenas/${m}.js`, import.meta.url));
const [{ alReabrir, centimos, cualEs, elQueMas, prepara, suma, total }, dice, { causas, escala, kilo, maquina, tabla, traza }, { aLos, alimentos, alTocar, elegido, pagina, QUIETO, salidas, suOrigen }, { cortadas }] = await Promise.all(['viaje-modelo', 'viaje-dice', 'viaje-vistas', 'viaje', 'origen-caminos'].map(de));

/** El camino largo es la mitad más largo y el galón subió de 10 a 16: 50 + 60 + 30 = 140. */
const VIAJE = { km: 800, kmLarga: 1200, antes: { fecha: '2026-02-04', valor: 10 }, hoy: { fecha: '2026-12-30', valor: 16 }, pct: { via: 50, diesel: 60, juntos: 140, extra: 30 }, centimos: { via: [2.4, 8], diesel: [2.9, 9.6], juntos: [6.7, 22.4] } };
/** El galón bajó de 10 a 9: el camino largo sigue sumando la mitad. */
const BARATO = { ...VIAJE, hoy: { fecha: '2026-12-30', valor: 9 }, pct: { via: 50, diesel: -10, juntos: 35, extra: -5 }, centimos: { via: [2.4, 8], diesel: [-1.6, -0.5], juntos: [1.7, 5.6] } };
const CORTE = { via: 'PE-1S', lugar: '0403', km: '709', desde: '2026-12-25', que: 'huaico' };
const origen = (lugar, nombre, parte, mas = {}) => ({ lugar, nombre, parte, cortes: [CORTE], desvio: 'abierto', viaje: VIAJE, ...mas });
const comida = (id, nombre, origenes, mas = {}) => ({ id, nombre, camino: { fecha: '2026-12-31', origenes }, cortes: { parte: 30 }, precio: { reciente: { fecha: '2026-12-31', valor: 4 } }, ...mas });
const CEBOLLA = comida('cebolla', 'Cebolla', [origen('0401', 'Arequipa', 75)]);
const estado = (mas = {}, son = [CEBOLLA]) => ({ caja: { isConnected: true }, alimento: 'cebolla', viaje: prepara(son), llaves: QUIETO, turno: null, fuentes: { diesel: { institucion: 'OSINERGMIN', url: 'https://ejemplo.pe/d' }, vias: { institucion: 'MTC', url: 'https://ejemplo.pe/v' } }, ...mas });
const suyo = (v) => elegido(estado({}, [comida('cebolla', 'Cebolla', [origen('0401', 'Arequipa', 75, { viaje: v })])])).origenes[0];
const M = { alto: 400, aire: 40, ancha: true, quieto: false }, AMBAS = { via: 1, diesel: 1 }, NADA = { via: 0, diesel: 0 };
const sinMarcas = (x) => String(x).replace(/<[^>]+>/g, ' ').replace(/[\s\u00a0]+/g, ' ');
const limpio = (x) => x.replaceAll('\u00a0', ' ');

// --- Qué se cuenta --------------------------------------------------------------------------------------------------------

/** Su vía está cerrada y no tiene otra. */
const SIN_OTRA = { lugar: '2403', nombre: 'Zarumilla', parte: 20, ahora: 23, desvio: 'no-hay', cortes: [{ via: 'PE-1N', lugar: '2006', km: '1111', desde: '2026-12-29', que: 'huaico' }] };
const LIMON = comida('limon', 'Limón', [SIN_OTRA], { cortes: cortadas({ fecha: '2026-12-31', origenes: [SIN_OTRA] }) });
const ZANAHORIA = comida('zanahoria', 'Zanahoria', [{ lugar: '1204', nombre: 'Jauja', parte: 50, cortes: [], desvio: 'no-hay' }], { cortes: null });

test('van los orígenes con la vía cortada hoy y otra por donde ir; sin ninguno, la vista no se ofrece', () => {
  const ids = (son) => prepara(son)?.l.map((f) => [f.id, f.origenes.map((o) => o.nombre)]) ?? null;
  assert.deepEqual(ids([CEBOLLA]), [['cebolla', ['Arequipa']]]);
  assert.equal(ids([{ ...CEBOLLA, cortes: null, vencidos: { parte: 30 } }]), null); // con el reporte vencido no hay «hoy»
  assert.equal(ids([comida('papa', 'Papa', [origen('0401', 'Arequipa', 75, { cortes: [] }), { lugar: 'otros', nombre: 'Otros', parte: 25 }])]), null);
  assert.equal(ids([comida('papa', 'Papa', [origen('0401', 'Arequipa', 75, { viaje: undefined })])]), null); // no hay por dónde dar la vuelta
});

test('un alimento sin vuelta que dar conserva su botón y dice por qué: si faltara, se leería que no le pasa nada', () => {
  const e = estado({ alimento: 'limon' }, [CEBOLLA, LIMON, ZANAHORIA]), dice_ = () => limpio(sinMarcas(pagina(e, M)));
  assert.deepEqual([...String(alimentos(e)).matchAll(/data-alimento="(\w+)"/g)].map((m) => m[1]), ['cebolla', 'limon', 'zanahoria']);
  assert.match(dice_(), /¿Por dónde pueden dar la vuelta los camiones que traen el limón\? El limón de Zarumilla, por ninguna parte: la Panamericana Norte está cerrada y no hay otra ruta conocida\. Zarumilla mandó el 23 % del limón que llegó a Lima en las últimas cuatro semanas\./);
  assert.doesNotMatch(dice_(), /no cruza ese tramo/); // no se sabe de nadie más
  const mas = comida('limon', 'Limón', [SIN_OTRA, { ...SIN_OTRA, lugar: '2006', nombre: 'Sullana', parte: 60, ahora: 68.7, cortes: [] }, { ...SIN_OTRA, lugar: '1401', nombre: 'Chiclayo', parte: 10, ahora: 8.5, cortes: [] }, { lugar: 'otros', nombre: 'Otros', parte: 9, ahora: 5, cortes: [] }], { cortes: LIMON.cortes });
  assert.match(limpio(sinMarcas(pagina(estado({ alimento: 'limon' }, [CEBOLLA, mas]), M))), /últimas cuatro semanas\. El 77 % restante no cruza ese tramo\./);
  assert.match(limpio(sinMarcas(pagina(estado({ alimento: 'limon' }, [CEBOLLA, { ...mas, cortes: { ...LIMON.cortes, deAhora: false } }]), M))), /Otro 70 % no cruza ese tramo\./); // si lo cortado va por la época, lo demás también
  assert.doesNotMatch(String(pagina(e, M)), /via-maquina|data-llave|OSINERGMIN/); assert.match(String(pagina(e, M)), /data-vista="origen"/);
  e.alimento = 'zanahoria'; assert.match(dice_(), /¿Algún camión que trae la zanahoria tiene que dar la vuelta\? Ninguno: sus vías no tienen cortes en el reporte del 31 dic\./);
  const cortada = { ...SIN_OTRA, desvio: 'cortado' }, otra = comida('limon', 'Limón', [cortada], { cortes: cortadas({ fecha: '2026-12-31', origenes: [cortada] }) });
  assert.match(sinMarcas(pagina(estado({ alimento: 'limon' }, [CEBOLLA, otra]), M)), /está cerrada y la otra ruta también tiene cortes\./);
});

test('sin que nadie haya escogido, se abre con el alimento del que más llega por una vía cerrada con vuelta', () => {
  const papa = comida('papa', 'Papa', [origen('0401', 'Arequipa', 4, { ahora: 13 })]);
  assert.equal(elQueMas(prepara([papa, LIMON, CEBOLLA])), 'cebolla'); assert.equal(elQueMas(prepara([LIMON, papa])), 'papa');
});

test('si el galón baja, se dice hasta dónde llegó; si sube, o está cerca de lo más alto, no', () => {
  const cima = (...l) => prepara([CEBOLLA], { serie: [['2026-01-05', 30], ['2026-02-04', 10], ...l, ['2026-12-30', 16], ['2026-12-31', 40]] }).cima;
  assert.deepEqual(cima(['2026-09-20', 20], ['2026-12-02', 17]), { fecha: '2026-09-20', valor: 20 }); // lo de enero es de antes de la comparación
  assert.equal(cima(['2026-09-20', 20], ['2026-12-02', 15]), null); // hace cuatro semanas costaba menos: sube
  assert.equal(cima(['2026-09-20', 16.5], ['2026-12-02', 16.4]), null);
  assert.equal(prepara([CEBOLLA]).cima, null);
  const con = (x) => limpio(sinMarcas(pagina(estado({ viaje: prepara([CEBOLLA], { serie: [['2026-09-20', 20], ['2026-12-02', 17]] }), llaves: { ...QUIETO, ...x, hacia: x } }), M)));
  assert.match(con(AMBAS), /El galón viene bajando: S\/ 20,00 en setiembre, S\/ 16,00 el 30 dic\./); assert.doesNotMatch(con({ via: 1, diesel: 0 }), /viene bajando/);
});

test('de varios orígenes va primero el que más manda, sea de costumbre o ahora', () => {
  const f = comida('papa', 'Papa', [origen('0401', 'Arequipa', 20), origen('1001', 'Huánuco', 30), origen('1201', 'Huancayo', 5, { ahora: 45 })]);
  assert.deepEqual(prepara([f]).l[0].origenes.map((o) => o.nombre), ['Huancayo', 'Huánuco', 'Arequipa']);
});

test('lo de ir juntos existe solo si pasan las dos cosas, y crece con las dos', () => {
  const { viaje: v } = suyo(VIAJE);
  assert.deepEqual([suma(v, AMBAS), total(v, AMBAS)], [{ via: 50, extra: 30, diesel: 60 }, 140]);
  assert.deepEqual([total(v, { via: 1, diesel: 0 }), total(v, { via: 0, diesel: 1 }), total(v, NADA)], [50, 60, 0]);
  assert.deepEqual(suma(v, { via: 1, diesel: 0.5 }), { via: 50, extra: 15, diesel: 30 }); assert.equal(suma(v, { via: 0.5, diesel: 0.5 }).extra, 7.5);
  assert.deepEqual([AMBAS, { via: 1, diesel: 0 }, { via: 0, diesel: 1 }, NADA].map(cualEs), ['juntos', 'via', 'diesel', '']);
  assert.deepEqual([AMBAS, NADA].map((x) => centimos(v, x)), [[6.7, 22.4], [0, 0]]);
});

test('si el diésel bajó, o casi no subió, se mira el camino largo solo, al precio de hoy', () => {
  const { viaje: v } = suyo(BARATO), casi = suyo({ ...VIAJE, pct: { via: 50, diesel: 4, juntos: 56, extra: 2 } }).viaje, subio = suyo({ ...VIAJE, pct: { via: 50, diesel: 5, juntos: 58, extra: 3 } }).viaje;
  assert.deepEqual([v.sola, casi.sola, subio.sola], [true, true, false]);
  assert.deepEqual([v.pct, v.centimos.via.map((c) => c.toFixed(1))], [{ via: 50, diesel: 0, extra: 0, juntos: 50 }, ['2.2', '7.2']]); // 2,4 y 8 con el galón a 9 y no a 10
  assert.deepEqual([causas(v), causas(subio)], [['via'], ['via', 'diesel']]);
});

// --- Lo que se dice -------------------------------------------------------------------------------------------------------

const F = { nombre: 'Cebolla' }, AQP = { nombre: 'Arequipa', parte: 75 }, AHI = ' De ahí suele llegar el 75 % de la cebolla en esta época.';
const frase = (v, x, o = AQP) => limpio(`${dice.titular(v, x).join(': ')}. ${dice.segunda(v, x, F, o)} ${dice.gris(v, x, F, o, null)}`).trim();
test('cada situación dice cuánto más, contra qué día y por qué camino', () => {
  const { viaje: v } = suyo(VIAJE);
  assert.equal(frase(v, AMBAS), 'Más del doble en diésel: 140 % más que el 4 feb, antes de que subiera. Traer de Arequipa un kilo de cebolla lleva de 7 a 22 céntimos más de diésel; con la vía abierta, de 4 a 13 céntimos menos. De ahí suele llegar el 75 % de la cebolla en esta época.');
  assert.deepEqual(alReabrir(v).map((c) => c.toFixed(2)), ['3.84', '12.80']); // 2,4 y 8 céntimos, con el galón a 16 y no a 10
  assert.equal(frase(v, { via: 1, diesel: 0 }), '50 % más en diésel: por el camino largo, al precio del 4 feb. Traer de Arequipa un kilo de cebolla lleva de 2 a 8 céntimos más de diésel.' + AHI);
  assert.equal(frase(v, { via: 0, diesel: 1 }), '60 % más en diésel: por el camino de siempre, al precio de hoy. Traer de Arequipa un kilo de cebolla lleva de 3 a 10 céntimos más de diésel.' + AHI);
  assert.equal(frase(v, NADA), 'Lo mismo que el 4 feb: por el camino de siempre, al precio de ese día. ' + AHI);
  assert.match(frase(v, NADA, { ...AQP, ahora: 85.4 }), /De ahí llegó el 85 % de la cebolla en cuatro semanas\.$/); assert.match(frase(v, NADA, { ...AQP, ahora: 0.3 }), /De ahí llegó menos del 1 % de la cebolla/);
  const poco = suyo({ ...VIAJE, pct: { via: 20, diesel: 30, juntos: 56, extra: 6 } }).viaje;
  assert.match(frase(poco, AMBAS), /^56 % más en diésel: que el 4 feb, por el camino largo y al precio de hoy\./);
});

test('con el diésel más barato no se habla de diésel caro ni de juntos, y se dice a cuánto está', () => {
  const { viaje: v } = suyo(BARATO), con = frase(v, { via: 1, diesel: 0 });
  assert.equal(con, '50 % más en diésel: por el camino largo, al precio de hoy. Traer de Arequipa un kilo de cebolla lleva de 2 a 7 céntimos más de diésel.' + AHI + ' El galón está a S/ 9,00; el 4 feb, a S/ 10,00.');
  assert.match(frase(v, NADA), /^Lo de un viaje sin desvío: por el camino de siempre, al precio de hoy\./);
  const h = sinMarcas(pagina(estado({}, [comida('cebolla', 'Cebolla', [origen('0401', 'Arequipa', 75, { viaje: BARATO })])]), M));
  assert.doesNotMatch(h, /Diésel caro|juntan|al precio nuevo|con la vía abierta/); assert.match(h, /El diésel de un viaje sin desvío, hoy/); assert.match(h, /50 % más en diésel: por el camino largo, al precio de hoy/);
});

test('los céntimos van enteros, y lo que no llega a uno no es cero', () => {
  assert.deepEqual([[6.4, 23], [0.3, 2.2], [0.2, 0.4], [1.1, 1.4], [3.2, 3.4], [0.1, 1.2], [-2.1, -0.6]].map(dice.enCentimos), ['de 6 a 23 céntimos', 'hasta 2 céntimos', 'menos de un céntimo', '1 céntimo', '3 céntimos', 'hasta 1 céntimo', 'de 1 a 2 céntimos']);
});

test('la pregunta nombra la vía si es una, y cuántos cortes hay si son varios', () => {
  const con = (cortes) => ({ nombre: 'Arequipa', cortes }), v = suyo(VIAJE).viaje;
  assert.equal(dice.pregunta(con([CORTE])), '¿Cuánto más gasta en diésel un camión de Arequipa a Lima, con la Panamericana Sur cerrada?');
  assert.match(dice.pregunta(con([CORTE, { ...CORTE, lugar: '1101' }])), /con la Panamericana Sur cerrada\?$/); // dos cortes de la misma
  assert.match(dice.pregunta(con([CORTE, { ...CORTE, via: 'PE-3S' }])), /con vías cerradas\?$/);
  assert.deepEqual(dice.entra.via(v, con([CORTE])).map(limpio), ['Camino largo', '1200 km en vez de 800', ', desde el 25 dic']);
  assert.deepEqual(dice.entra.diesel(v).map(limpio), ['Diésel caro', 'S/ 16,00 el galón', '; antes, 10,00 (30 dic y 4 feb)']); // en un teléfono, lo último no cabe junto al tubo, y ya está en el de arriba
  assert.equal(dice.entra.via(v, { ...con([CORTE]), desvioRestringido: 3 })[2], ', desde el 25 dic; 3 tramos de paso restringido'); assert.match(dice.entra.via(v, { ...con([CORTE]), desvioRestringido: 1 })[2], /; 1 tramo de paso restringido$/);
  assert.equal(dice.pregunta(con([CORTE]), { via: 0, diesel: 1 }), '¿Cuánto más gasta en diésel un camión de Arequipa a Lima?'); // la respuesta es por el camino de siempre
  assert.equal(dice.entra.via(v, con([CORTE, CORTE]))[2], ': 2 cortes en su camino');
});

test('en ninguna situación se dice que por el diésel el alimento cueste más', () => {
  for (const v of [VIAJE, BARATO]) for (const x of [AMBAS, { via: 1, diesel: 0 }, { via: 0, diesel: 1 }, NADA]) {
    const e = estado({ llaves: { ...QUIETO, ...x, hacia: x } }, [comida('cebolla', 'Cebolla', [origen('0401', 'Arequipa', 75, { viaje: v })])]);
    assert.doesNotMatch(sinMarcas(pagina(e, M)), /encarec|sub(e|ió|irá) (el|su) precio|por eso (el|la) |flete|NaN|undefined/);
  }
});

// --- El dibujo ------------------------------------------------------------------------------------------------------------

test('todo mide en la misma escala y cabe en el alto que hay', () => {
  const { viaje: v } = suyo(VIAJE), k = escala(v, M);
  assert.equal(k.toFixed(4), ((400 - 3 * 40) / 210).toFixed(4)); // 100 + 50 + 60, y tres letreros
  const t = traza(v, AMBAS, { k: 2, aire: 40 }), alto = ([a, b]) => b - a;
  assert.deepEqual([t.grueso, Object.fromEntries(Object.entries(t.sale).map(([q, l]) => [q, alto(l)]))], [{ antes: 200, via: 100, diesel: 120 }, { antes: 200, via: 100, extra: 60, diesel: 120 }]);
  assert.deepEqual(t.en, { antes: 40, via: 280, diesel: 420 });
  assert.equal(escala(v, { alto: 10, aire: 40 }), 0.5); // por poco que haya, se ve
});

test('al cerrar una llave su tubo no sale, lo de ir juntos tampoco, y el viaje de antes no se mueve', () => {
  const { viaje: v } = suyo(VIAJE), t = (x) => traza(v, x, { k: 2, aire: 40 }), todo = t(AMBAS), via = t({ via: 1, diesel: 0 });
  assert.deepEqual([via.trazos.diesel, via.trazos.extra], ['', '']); assert.ok(via.trazos.via);
  assert.equal(via.trazos.antes, todo.trazos.antes); assert.equal(via.trazos.via, todo.trazos.via);
  assert.deepEqual([t(NADA).trazos.via, t(NADA).sale.diesel[1] - t(NADA).sale.via[0]], ['', 0]);
  const medio = t({ via: 1, diesel: 0.5 });
  assert.equal(medio.sale.extra[1] - medio.sale.extra[0], 30);
});

test('donde se tocan, la cuña empieza en nada y termina en lo suyo', () => {
  const { viaje: v } = suyo(VIAJE), { trazos, sale } = traza(v, AMBAS, { k: 2, aire: 40 });
  const [b, c] = sale.extra; // la cuña: sale de un punto en 52 % y a 64 % ya está entera
  assert.ok(trazos.extra.startsWith(`M52 ${b}C`) && trazos.extra.endsWith(` 52 ${b}Z`) && trazos.extra.includes(` 64 ${c}`), trazos.extra);
});

test('las cifras de las partes crecen con ellas y suman lo del final; en una parte muy delgada no cabe su letrero', () => {
  const { viaje: v, ...o } = suyo(VIAJE), dibuja = (x, k = 2) => sinMarcas(maquina(v, o, x, { k, aire: 40, ancha: true }));
  for (const n of ['+50 % camino largo', '+30 % los km de más, al precio nuevo', '+60 % diésel caro', '+140 %']) assert.ok(dibuja(AMBAS).includes(n), n);
  const medio = dibuja({ via: 1, diesel: 0.5 }); assert.match(medio, /\+15 % los km de más, al precio nuevo \+30 % diésel caro \+95 %/);
  assert.doesNotMatch(dibuja({ via: 1, diesel: 0.1 }), /al precio nuevo/);
  assert.match(String(maquina(v, o, AMBAS, { k: 2, aire: 40, ancha: true })), /aria-label="El diésel de un viaje: \+140.% contra uno del 4 feb\. camino largo, \+50.%; los km de más, al precio nuevo, \+30.%; diésel caro, \+60.%"/);
});

test('la barra del kilo es su precio, y los céntimos se ven del tamaño que son', () => {
  const ancho = (h, c) => String(h).match(new RegExp(`class="via-${c}"[^>]*width="([\\d.]+)%"`))[1], h = kilo([6.7, 22.4], 4, 'El kilo');
  assert.deepEqual([ancho(h, 'de'), ancho(h, 'hasta')], ['1.7', '5.6']); // 6,7 y 22,4 céntimos de 4 soles
  assert.match(sinMarcas(kilo([0, 0], 4, 'El kilo')), /sin diésel de más/);
  assert.doesNotMatch(String(pagina(estado({}, [{ ...CEBOLLA, precio: {} }]), M)), /via-barra/);
});

test('la tabla trae las cuatro situaciones, también si el diésel bajó', () => {
  const filas = (v) => [...String(tabla(suyo(v).viaje, { nombre: 'Arequipa' })).matchAll(/<tr><th scope="row">.*?<\/tr>/g)].map((m) => sinMarcas(m[0]).trim());
  assert.deepEqual(filas(VIAJE), ['El de siempre, 800 km S/ 10,00, el 4 feb 0 %', 'El largo, 1200 km S/ 10,00, el 4 feb +50 % de 2 a 8 céntimos más', 'El de siempre, 800 km S/ 16,00, el 30 dic +60 % de 3 a 10 céntimos más', 'El largo, 1200 km S/ 16,00, el 30 dic +140 % de 7 a 22 céntimos más']);
  assert.deepEqual(filas(BARATO).slice(2), ['El de siempre, 800 km S/ 9,00, el 30 dic −10 % de 1 a 2 céntimos menos', 'El largo, 1200 km S/ 9,00, el 30 dic +35 % de 2 a 6 céntimos más']);
});

// --- Las llaves -----------------------------------------------------------------------------------------------------------

test('se abre con las dos abiertas, que es lo que pasa hoy, y la perilla de la llave cerrada está a la izquierda', () => {
  const h = (e) => String(pagina(e, M)), e = estado(), giros = (x) => [...x.matchAll(/class="via-(si|no)"\/><circle r="8" cx="(-?\d+)"/g)].map((m) => m.slice(1).join());
  assert.deepEqual([...h(e).matchAll(/<button type="button" data-llave="(\w+)" aria-pressed="(\w+)"/g)].map((m) => m.slice(1)), [['via', 'true'], ['diesel', 'true']]);
  assert.deepEqual(giros(h(e)), ['si,8', 'si,8']);
  assert.match(h(e), /class="visually-hidden via-teclas"><div[^>]*>\s*<button type="button" data-llave="via"/); // a la vista, solo las de los tubos
  alTocar(e, 'diesel', () => {}, { quieto: true });
  assert.deepEqual([e.llaves.via, e.llaves.diesel, giros(h(e))], [1, 0, ['si,8', 'no,-8']]); assert.match(h(e), /data-llave="diesel" aria-pressed="false"/);
  alTocar(e, 'diesel', () => {}, { quieto: true }); assert.deepEqual(e.llaves.hacia, AMBAS);
});

test('al tocar una llave, lo que se lee cambia de una vez y el dibujo la sigue', () => {
  const e = estado(), cola = []; let pintas = 0;
  alTocar(e, 'via', () => { pintas += 1; }, { reloj: (f) => cola.push(f) });
  assert.match(sinMarcas(pagina(e, M)), /60 % más en diésel: por el camino de siempre/); assert.equal(e.llaves.via, 1);
  cola.shift()(0); cola.shift()(350); assert.equal(e.llaves.via, 0.5);
  cola.shift()(700); assert.deepEqual([e.llaves.via, e.llaves.diesel, cola.length, pintas], [0, 1, 0, 4]);
});

test('se cuentan una y después la otra, en menos de tres segundos, y cada frase llega con su llave', () => {
  assert.deepEqual([0, 450, 1150, 1600, 2300].map((ms) => { const x = aLos(ms); return [x.via, x.diesel, x.hacia.via, x.hacia.diesel, x.corre]; }), [[0, 0, 0, 0, true], [0, 0, 0, 0, true], [1, 0, 1, 0, true], [1, 0, 1, 0, true], [1, 1, 1, 1, false]]);
  assert.deepEqual(aLos(800).hacia, NADA); // a medio abrir se lee lo de antes
  const e = estado(), cola = [];
  alTocar(e, 'corre', () => {}, { reloj: (f) => cola.push(f) }); assert.match(sinMarcas(pagina(e, M)), /Parar/);
  alTocar(e, 'corre', () => {}, { reloj: (f) => cola.push(f) }); assert.equal(e.llaves, QUIETO); // al tocarlo de nuevo, para y queda como hoy
  cola.shift()(900); assert.deepEqual([e.llaves, cola.length], [QUIETO, 0]);
});

test('quien no ve la pantalla oye la cuenta entera, y mientras corre no se le habla encima', () => {
  const e = estado(), oye = () => String(pagina(e, M)).match(/role="status"[^>]*>([^<]*)</)[1], hoy = oye();
  assert.match(limpio(hoy), /^Más del doble en diésel: 140 % más que el 4 feb, antes de que subiera\. Traer de Arequipa un kilo/);
  e.llaves = { ...QUIETO, ...aLos(1200) }; assert.equal(oye(), hoy);
  e.llaves = { ...QUIETO, ...NADA, hacia: NADA }; assert.match(oye(), /^Lo mismo que el/);
});

test('quien pidió que nada se mueva no ve un botón que no haría nada', () => {
  assert.doesNotMatch(String(pagina(estado(), { ...M, quieto: true })), /data-junta/); assert.match(String(pagina(estado(), M)), /data-junta/);
});

test('se escoge el alimento y, si hay más de uno, de dónde sale el camión', () => {
  const papa = comida('papa', 'Papa', [origen('1001', 'Huánuco', 30), origen('0401', 'Arequipa', 4)]), e = estado({}, [papa, CEBOLLA]);
  assert.deepEqual([...String(alimentos(e)).matchAll(/data-alimento="(\w+)" aria-pressed="(\w+)"/g)].map((m) => m.slice(1)), [['papa', 'false'], ['cebolla', 'true']]);
  assert.equal(salidas(e), '');
  e.alimento = 'papa'; assert.equal(suOrigen(e).nombre, 'Huánuco'); assert.match(String(salidas(e)), /data-salida="1001" aria-pressed="true"/);
  e.llaves = { ...QUIETO, origen: '0401' }; assert.equal(suOrigen(e).nombre, 'Arequipa'); assert.match(sinMarcas(pagina(e, M)), /un camión de Arequipa a Lima/);
  e.alimento = 'limon'; assert.equal(elegido(e).id, 'papa'); // sin corte en su camino: el primero que sí
});
