// «Todo el camino»: los cinco alimentos de la chacra al puesto, la pantalla que abre la ruta. Sin navegador. Las cifras son inventadas; lo esperado se sacó con lápiz, no corriendo el código.
import test from 'node:test';
import assert from 'node:assert/strict';

const de = (m) => import(new URL(`../../../public/assets/js/tablero/cadenas/${m}.js`, import.meta.url));
const [{ entre, noticia, prepara, relevo }, dice, { cabeza, filas, clave, tabla, tiempo }, { aLos, alCuadro, alTocar, aQuieto, pagina, QUIETO }, { conDocumento }, { losQueDestacan, losQueSuben }] = await Promise.all(['todo-modelo', 'todo-dice', 'todo-vistas', 'todo', 'pantalla', 'todo-alzas'].map(de));

const AHORA = Date.parse('2027-01-01T12:00:00Z');
const SEMANAS = ['2026-11-22', '2026-11-29', '2026-12-06', '2026-12-13', '2026-12-20', '2026-12-27'], FUENTE = { institucion: 'Una', url: 'https://ejemplo.pe' };
/** Un alimento que cada semana manda ``llega`` de 10, y que cuesta ``mayor`` y ``puesto`` veces lo usual: las seis semanas y, al final, el último día. */
const nodos = (id, nombre, llega, mayor, puesto, mas = {}) => {
  const precio = (que, l, usual, variedad) => ({ id: `${que}-${id}`, nombre: `${nombre}, precio`, maxDias: 14, fuente: FUENTE, serie: SEMANAS.map((f, i) => [f, 2 * l[i]]), usuales: SEMANAS.map((f) => [f, 2]), hoy: { fecha: SEMANAS[5], valor: 2 * l[5] }, normal: { valor: 2 },
    suele: [0.7, 1.5], reciente: { fecha: que === 'precio' ? '2026-12-31' : '2026-12-30', valor: usual * l[6], indice: 99, variedad, antes: { fecha: '2026-12-03', valor: 1 }, normal: { valor: usual } }, ...mas });
  return [{ id: `abasto-${id}`, nombre: `${nombre} que llega a Lima`, maxDias: 14, fuente: FUENTE, serie: SEMANAS.map((f, i) => [f, llega[i]]), hoy: { fecha: SEMANAS[5], valor: llega[5] }, normal: null }, precio('precio', mayor, 1.5, `${nombre} grande`), precio('consumo', puesto, 4, `${nombre} chica`)];
};
const origen = (id, llega) => ({ nodo: `abasto-${id}`, semanas: SEMANAS, sinLugar: Array(6).fill(0), suele: { 4: [-10, 10], 1: [-20, 20] }, departamentos: [{ lugar: '04', nombre: 'Arequipa', lat: -16, lon: -72, serie: llega, usual: Array(6).fill(10) }], provincias: [{ lugar: '0401', nombre: 'Camaná', lat: -16, lon: -72, serie: llega.map((v) => 0.6 * v), usual: Array(6).fill(6) }, { lugar: '0403', nombre: 'Islay', lat: -17, lon: -72, serie: llega.map((v) => 0.3 * v), usual: Array(6).fill(3) }] });
const PAREJO = Array(6).fill(10), UNO = Array(7).fill(1);
/** La papa se encarece al final y llega bien; del limón falta la mitad en las últimas dos semanas, y estuvo caro al comienzo. */
const PAPA = { llega: PAREJO, mayor: [1, 1, 1, 1, 1, 2, 4], puesto: [1, 1, 1, 1, 1, 1.2, 1.4] }, LIMON = { llega: [10, 10, 10, 10, 5, 5], mayor: [1, 1, 1, 3, 2, 1, 1], puesto: [1, 1, 1, 1.6, 1, 1, 0.5] };
const doc = ({ papa = PAPA, limon = LIMON, mas = {}, ...otro } = {}) => ({ nodos: [...nodos('papa', 'Papa', papa.llega, papa.mayor, papa.puesto, mas), ...nodos('limon', 'Limón', limon.llega, limon.mayor, limon.puesto), { id: 'vias', maxDias: 3, fuente: { institucion: 'Otra', url: 'https://otra.pe' } }, { id: 'calor', fuente: FUENTE }],
  origenes: [origen('papa', papa.llega), origen('limon', limon.llega)], caminos: [], pronosticos: [], enlaces: [], ...otro });
const CAMINO = (parte, fecha = '2026-12-31') => ({ nodo: 'abasto-papa', fecha, origenes: [{ lugar: '0401', nombre: 'Arequipa', parte, cortes: [{ via: 'PE-1S', lugar: '0403', km: 700, desde: '2026-12-29', que: 'huaico', puntos: 1 }] }] });
const LIMITE = (mas = {}) => ({ regla: 'papa-flor', alimento: 'papa', etapa: 'flor', variable: 'media', limite: 20, hasta: '2026-12-27', cosechas: [], fuente: FUENTE, lugares: [{ lugar: '0401', nombre: 'Camaná', enEtapa: 40, cuenta: true, estado: 'pasa', valor: 23.4, usual: 19, sobre: 3.4, usualPasa: false, ...mas }] });
const con = (x) => conDocumento({ caja: { isConnected: true }, n: 4, vista: 'todo', alimento: '' }, doc(x), AHORA);
const suyo = (e, id) => e.todo.l.find((a) => a.id === id), ultimo = (e) => e.todo.fechas.length - 1;
const sinMarcas = (x) => String(x).replace(/<[^>]+>/g, ' ').replace(/[\s\u00a0]+/g, ' ').trim();
const M = { alto: 60, quieto: false }, dos = (v) => Math.round(v * 100) / 100;

// --- Qué se cuenta --------------------------------------------------------------------------------------------------------

test('sin saber hasta dónde es ordinario cada precio, la pantalla no se ofrece y se abre por los orígenes', () => {
  assert.equal(con().vista, 'todo');
  const e = con({ mas: { suele: undefined } });
  assert.deepEqual([e.todo, e.vista], [null, 'origen']);
  assert.equal(prepara(doc(), [], {}, { ahora: AHORA }), null);
  const sin = doc(); delete sin.nodos.find((n) => n.id === 'consumo-limon').suele;
  assert.equal(prepara(sin, con().son, {}, { ahora: AHORA }), null); // uno solo sin su vara basta
});

test('hay un cuadro por cada cuatro semanas enteras, y el último es el de hoy', () => {
  const e = con();
  assert.deepEqual(e.todo.fechas, ['2026-12-13', '2026-12-20', '2026-12-27', null]);
  assert.deepEqual(suyo(e, 'papa').cuadros.map((c) => c.mayor.v), [1, 1, 2, 4]);
  assert.deepEqual(suyo(e, 'papa').cuadros.map((c) => c.mayor.hasta), ['2026-12-13', '2026-12-20', '2026-12-27', '2026-12-31']);
  assert.deepEqual(suyo(e, 'limon').cuadros.map((c) => c.llego.v), [0, -12.5, -25, -25]); // 35 y 30 de 40; lo de hoy es lo de la última semana
});

test('el precio de hoy es el de la variedad que se nombra, y no el índice; y solo el de hoy va en soles', () => {
  const { mayor, puesto } = suyo(con(), 'papa').cuadros.at(-1);
  assert.deepEqual([mayor.v, mayor.soles, mayor.variedad], [4, 6, 'Papa grande']);
  assert.deepEqual([dos(puesto.v), dos(puesto.soles)], [1.4, 5.6]);
  assert.equal(suyo(con(), 'papa').cuadros[2].mayor.soles, undefined);
});

test('cada precio se enciende al salirse de lo suyo, por arriba o por abajo, y en el borde no', () => {
  const luz = (v, suele) => suyo(con({ papa: { ...PAPA, mayor: [1, 1, 1, 1, 1, 1, v] }, mas: { suele } }), 'papa').cuadros.at(-1).mayor.luz;
  assert.deepEqual([luz(1.5, [0.7, 1.5]), luz(1.51, [0.7, 1.5]), luz(0.7, [0.7, 1.5]), luz(0.69, [0.7, 1.5])], ['', 'mas', '', 'menos']);
  assert.equal(luz(9, null), ''); // sin cien semanas con qué decirlo, nada se enciende
});

test('lo que llegó se enciende con la misma vara de «De dónde llega»', () => {
  assert.deepEqual(suyo(con(), 'limon').cuadros.map((c) => c.llego.luz), ['', 'menos', 'menos', 'menos']);
  assert.equal(suyo(con({ papa: { ...PAPA, llega: [10, 10, 10, 20, 20, 20] } }), 'papa').cuadros.at(-1).llego.luz, 'mas');
});

test('la vía cerrada se enciende desde 10 de cada 100 kilos; un reporte vencido, no; y de antes no se sabe', () => {
  const camino = (parte, fecha) => suyo(con({ caminos: [CAMINO(parte, fecha)] }), 'papa').cuadros.map((c) => c.camino && [c.camino.v, c.camino.luz]);
  assert.deepEqual(camino(10), [null, null, null, [10, 'mas']]);
  assert.deepEqual(camino(9).at(-1), [9, '']);
  assert.deepEqual(camino(60, '2026-12-20').at(-1), [60, '']);
  assert.equal(suyo(con(), 'papa').cuadros.at(-1).camino, null);
});

/** Un lugar donde se mide el calor: 3,4 °C sobre su límite, salvo que se diga otra cosa. Camaná manda 60 de cada 100 kg; Islay, 30; de los otros 10 no se sabe. */
const sitio = (lugar, nombre, mas) => LIMITE({ lugar, nombre, ...mas }).lugares[0], CAMANA = (mas) => sitio('0401', 'Camaná', mas), ISLAY = (mas) => sitio('0403', 'Islay', mas), FRESCO = { estado: 'dentro', sobre: -3 };
const chacraCon = (lugares, cambia = (d) => d) => suyo(conDocumento({ caja: { isConnected: true }, n: 4, vista: 'todo', alimento: '' }, cambia(doc({ limites: [{ ...LIMITE(), lugares }] })), AHORA), 'papa').cuadros.at(-1).chacra;
/** Huancayo manda los otros 10 y se mide: 14,6 °C, lejos de su límite. */
const conFrescas = (...l) => (d) => { d.limites[0].frescas = l.map((lugar) => ({ lugar, nombre: 'Otra', valor: 14.6 })); d.origenes[0].provincias.push({ lugar: '1201', nombre: 'Huancayo', serie: PAREJO.map(() => 1), usual: PAREJO }); return d; };
test('en la chacra va qué parte de lo que llega viene de donde hace calor de más, y qué parte no se sabe', () => {
  const de = (...l) => { const x = chacraCon(l, conFrescas()); return x && [Math.round(x.v), Math.round(x.nose), x.luz, x.de?.nombre]; };
  assert.deepEqual(de(CAMANA(), ISLAY(FRESCO)), [60, 10, 'mas', 'Camaná']);
  assert.deepEqual(de(ISLAY({ sobre: 7 }), CAMANA({ sobre: 2 })), [90, 10, 'mas', 'Camaná']); // se nombra al que más manda, y no al más caliente
  assert.deepEqual(de(CAMANA({ enEtapa: 0 }), ISLAY()), [30, 10, 'mas', 'Islay']); // sin cultivo en esa etapa, el calor no cuenta
  assert.deepEqual(de(CAMANA(FRESCO)), [0, 40, '', undefined]);
  assert.equal(de(ISLAY(FRESCO)), null); // de 70 de cada 100 no se sabe: «sin calor de más» sería una calma falsa
  assert.deepEqual(de(ISLAY()), [30, 70, 'mas', 'Islay']);
});
test('de la provincia que junta valle y sierra no hay dato, aunque su promedio pase o no', () => {
  const x = chacraCon([CAMANA({ altura: 'costa y sierra' }), ISLAY()], conFrescas()); assert.deepEqual([Math.round(x.v), Math.round(x.nose)], [30, 70]);
  assert.equal(chacraCon([CAMANA({ altura: 'costa y sierra', ...FRESCO }), ISLAY(FRESCO)]), null);
});
test('de la provincia que se mide y está fresca sí hay dato; sin la lista, solo se pinta sin dato lo que junta valle y sierra', () => {
  const nose = (l, cambia) => { const x = chacraCon(l, cambia); return x && Math.round(x.nose); }, MIXTA = CAMANA({ altura: 'costa y sierra' });
  assert.deepEqual([nose([CAMANA()], conFrescas('1201', '0403')), nose([CAMANA()], conFrescas('1201')), nose([CAMANA(), ISLAY()], conFrescas('1201', '0403'))], [0, 30, 0]); // Islay en las dos listas no se cuenta dos veces
  assert.deepEqual([nose([MIXTA, ISLAY()]), nose([ISLAY()]), nose([CAMANA(), ISLAY()])], [60, 0, 0]);
  assert.equal(chacraCon([ISLAY(FRESCO)]), null); // ni una que pase, y del 70 % no dice nada el documento: «sin calor de más» sería una calma falsa
  assert.deepEqual([nose([ISLAY(FRESCO)], conFrescas('1201')), nose([ISLAY(FRESCO)], conFrescas('1201', '0401'))], [null, 0]);
});
test('el calor se enciende desde 10 de cada 100 kg, como la vía, y el que hace todos los años no cuenta', () => {
  const manda = (v) => (d) => { Object.assign(d.origenes[0].provincias[1], { serie: PAREJO.map(() => v / 10) }); return d; }, luz = (l, v) => chacraCon(l, manda(v)).luz;
  assert.deepEqual([luz([ISLAY()], 10), luz([ISLAY()], 9)], ['mas', '']);
  const cada = chacraCon([CAMANA({ usualPasa: true }), ISLAY()], manda(9)); assert.deepEqual([Math.round(cada.v), cada.luz], [69, '']); // los 69 salen de ahí; 60, como todos los años
});
test('la tabla nombra de quién no hay dato: y si son muchas, tres y cuántas más', () => {
  const dice_ = (sinDecir, ...l) => dice.entera('chacra', chacraCon(l, (d) => { conFrescas()(d); d.limites[0].sinDecir = sinDecir; return d; })).match(/del \d+ %, sin dato([^;]*)/)?.[1].replace(', fuera de lo ordinario', '');
  const MIXTA = CAMANA({ altura: 'costa y sierra' });
  assert.deepEqual([dice_([], MIXTA, ISLAY(), sitio('1401', 'Chiclayo', { altura: 'costa y sierra' })), dice_(['Huánuco'], MIXTA, ISLAY()), dice_(['Huánuco', 'Ambo'], CAMANA()), dice_(['A', 'B', 'C', 'D', 'E'], CAMANA()), dice_(['A', 'B', 'C', 'D'], CAMANA()), dice_(undefined, CAMANA())], [': Camaná', ': Camaná, Huánuco', ': Huánuco, Ambo', ': A, B, C y otras 2', ': A, B, C, D', '']);
});
test('si de una de cada cinco o más no hay dato se dice en el cuadro: con «8 %» solo, se leía «está bien»', () => {
  const MIXTA = CAMANA({ altura: 'costa y sierra' }), bajo = (...l) => sinMarcas(dice.bajo('chacra', chacraCon(l, conFrescas())));
  assert.equal(bajo(MIXTA, ISLAY()), 'Ahora hace calor de más donde se cosecha el 30 %; del 70 %, sin dato'); assert.equal(bajo(CAMANA(), ISLAY()), 'Ahora hace calor de más donde se cosecha el 90 %'); // de 10 de cada 100 tampoco hay, y va en la tabla
  const de = { siembra: '' }, con_ = (nose) => sinMarcas(dice.bajo('chacra', { v: 8, es: 'calor', de, nose })); assert.deepEqual([con_(19.4), con_(19.5)].map((t) => / sin dato/.test(t)), [false, true]);
});
test('el mismo «9 % menos» se enciende en un alimento y en otro no: el cuadro dice cuál es cuál', () => {
  const bajo = (v, luz) => dice.bajo('llego', { v, luz }); assert.deepEqual([bajo(-9, 'menos'), bajo(-9, ''), bajo(9, ''), bajo(0.2, '')], ['que lo usual', 'dentro de lo ordinario', 'dentro de lo ordinario', '']);
  assert.match(String(clave()), /tod-c-hueco.*falta más de lo ordinario/);
});
test('cuánto manda cada una es de las últimas cuatro semanas, y una que el documento no nombra no suma', () => {
  const antes = (d) => { d.origenes[0].provincias[1].serie = [10, 10, 1, 1, 1, 1]; return d; };
  assert.equal(Math.round(chacraCon([ISLAY()], antes).v), 10);
  assert.equal(chacraCon([sitio('1401', 'Chiclayo', { sobre: 7 })]), null);
});
test('la papa va con las noches de la que se cosechó en esas semanas, y con sus fechas', () => {
  const cosecha = (mes, desde, hasta, sobre) => ({ lugar: '0401', nombre: 'Camaná', siembra: '2026-07', cosecha: mes, desde, hasta, parte: 30, valor: 15 + sobre, usual: 13, sobre, completa: true, menos: -8, mas: -26 });
  const e = con({ limites: [{ ...LIMITE(), cosechas: [cosecha('2026-11', '2026-07-10', '2026-08-10', 1), cosecha('2026-12', '2026-08-10', '2026-09-13', 3.7), cosecha('2027-01', '2026-09-07', '2026-10-11', 4.5)] }] }), x = suyo(e, 'papa').cuadros.at(-1).chacra;
  assert.deepEqual([x.k, x.de.sobre], [1, 3.7]); assert.equal(sinMarcas(dice.bajo('chacra', x)), 'Calor de más en ago y set donde se cosecha el 60 %');
  assert.equal(dice.entera('chacra', x).replaceAll('\u00a0', ' '), 'el 60 % sale de donde hubo más calor del que le conviene; de ahí, la que más manda es Camaná, con noches del 10 ago al 13 set 3,7 °C sobre lo que le conviene, fuera de lo ordinario');
});

test('la lluvia que ya pasó su raya manda sobre el calor: qué parte de lo que llega sale de ahí, y cuánto llovió', () => {
  const e = con(), lluvia = (suma, lugar = '0403') => ({ l: [{ id: 'limon', ahora: { suma }, r: { umbral: 400, lugar, nombre: 'Sullana' } }] }), de = (...x) => prepara(doc(), e.son, { chacra: null, lluvia: lluvia(...x) }, { ahora: AHORA }).l[1].cuadros.at(-1).chacra;
  assert.deepEqual([de(399), de(null), de(520, '2006')], [null, null, null]); // y si de ahí no llega nada, no es noticia
  const x = de(1520); assert.deepEqual([x.luz, sinMarcas(dice.cifra('chacra', x)), sinMarcas(dice.bajo('chacra', x)), sinMarcas(dice.entera('chacra', x))], ['mas', '30 %', 'Ya llovió 1520 mm donde se cosecha el 30 %', 'el 30 % sale de Sullana, donde ya llovió 1520 mm; del 70 %, sin dato, fuera de lo ordinario']);
});

// --- Dónde está el problema -----------------------------------------------------------------------------------------------

const titular = (e, k = ultimo(e)) => dice.titular(noticia(e.todo, k), k === ultimo(e)).join('');
test('el titular nombra el alimento y la estación del precio más alto contra lo usual, y de segundo lo que falta', () => {
  const e = con();
  assert.equal(titular(e), 'La papa cuesta al por mayor 4\u00a0veces lo usual.');
  assert.equal(dice.segunda(noticia(e.todo, 3)), 'En cuatro semanas llegó a Lima 25\u00a0% menos limón que lo usual.');
  assert.equal(titular(e, 0), 'El limón costó al por mayor 3\u00a0veces lo usual.');
  assert.equal(titular(con({ papa: { ...PAPA, puesto: [...PAPA.puesto.slice(0, 6), 4.5] } })), 'La papa cuesta en los puestos de Lima 4,5\u00a0veces lo usual.');
});

test('entre lo que falta y lo que viene de una vía cerrada, va lo más grande; lo que sobra no es un problema', () => {
  const llegada = (parte) => noticia(con({ caminos: [CAMINO(parte)] }).todo, 3).llegada;
  assert.deepEqual([llegada(26), llegada(24)].map((z) => [z.a.id, z.e]), [['papa', 'camino'], ['limon', 'llego']]);
  assert.match(dice.segunda({ caro: {}, llegada: llegada(85) }), /^Arequipa suele mandar el 85\u00a0% de la papa .* está cerrada\.$/);
  assert.equal(noticia(con({ limon: { ...LIMON, llega: [10, 10, 30, 30, 30, 30] } }).todo, 3).llegada, null);
});

const TRANQUILO = { llega: PAREJO, mayor: UNO, puesto: UNO };
test('si nada cuesta de más, manda lo que no llega; después, lo más barato; y una semana tranquila se dice', () => {
  const falta = { ...TRANQUILO, llega: LIMON.llega }, barato = (v) => ({ ...TRANQUILO, mayor: [1, 1, 1, 1, 1, 1, v] });
  assert.equal(titular(con({ papa: barato(0.5), limon: falta })), 'En cuatro semanas llegó a Lima 25\u00a0% menos limón que lo usual.');
  assert.equal(titular(con({ papa: barato(0.5), limon: barato(0.6) })), 'La papa cuesta al por mayor 50\u00a0% menos que lo usual.');
  const e = con({ papa: TRANQUILO, limon: TRANQUILO });
  assert.equal(titular(e), 'Los cinco, dentro de lo ordinario.');
  assert.doesNotMatch(String(pagina(e, M)), /class="[^"]*tod-(?:luz|manda)/);
  assert.equal(dice.segunda(noticia(con({ papa: TRANQUILO, limon: falta }).todo, 3)), ''); // ya está arriba
  assert.equal(titular(con({ papa: TRANQUILO, limon: TRANQUILO, limites: [LIMITE()] })), 'Los cinco precios, dentro de lo ordinario.');
  const sobra = con({ papa: { ...TRANQUILO, llega: [10, 10, 15, 15, 15, 15] }, limon: TRANQUILO }); // con algo encendido, «los cinco, dentro de lo ordinario» no es cierto
  assert.equal(titular(sobra), 'Los cinco precios, dentro de lo ordinario.'); assert.equal(dice.segunda(noticia(sobra.todo, 3)), 'En cuatro semanas llegó a Lima 50\u00a0% más papa que lo usual.');
  assert.equal(dice.segunda(noticia(con({ papa: { ...barato(0.5), llega: [10, 10, 15, 15, 15, 15] }, limon: TRANQUILO }).todo, 3)), ''); // arriba va un precio: lo de más no es un problema
});

test('lo que nombra el titular lleva su marco en el dibujo, y nada más', () => {
  const s = String(pagina(con(), M));
  assert.deepEqual([...s.matchAll(/tod-manda" data-estacion="([^"]+)"/g)].map((m) => m[1]), ['papa:mayor', 'limon:llego']);
});

test('si el mercado calla más de lo que tarda en publicar, nada se dice de hoy', () => {
  const e = conDocumento({ caja: { isConnected: true }, n: 4, vista: 'todo', alimento: '' }, doc(), Date.parse('2027-01-21T12:00:00Z')), s = sinMarcas(pagina(e, M));
  assert.match(s, /Al 31 dic hace 21 días ¿Dónde estaba el problema/); assert.match(s, /La papa costó al por mayor/);
  assert.match(sinMarcas(pagina(con(), M)), /Al 31 dic ¿Dónde está el problema hoy/);
  const el = (dia) => sinMarcas(pagina(conDocumento({ caja: { isConnected: true }, n: 4, vista: 'todo', alimento: '' }, doc(), Date.parse(`2027-01-${dia}T12:00:00Z`)), M));
  assert.match(el('04'), /el problema hoy.* dic hoy La tabla/); assert.match(el('05'), /hace 5 días ¿Dónde estaba el problema.* dic 31 dic La tabla/); // con un feriado largo, cuatro días; desde cinco no se dice «hoy» en ningún lado
});

// --- Las 26 semanas -------------------------------------------------------------------------------------------------------

test('el relevo dice quién estuvo más caro cada semana, con su pico, y deja en blanco las que no tuvieron a nadie', () => {
  const e = con({ papa: { ...PAPA, mayor: [1, 1, 1, 1, 1, 1, 4] } });
  assert.deepEqual(relevo(e.todo).map((r) => [r.id, r.desde, r.hasta, r.pico, r.v, r.alturas]), [['limon', 0, 1, 0, 3, [3, 2]], ['papa', 3, 3, 3, 4, [4]]]);
  const corta = con({ papa: { ...PAPA, mayor: [1, 1, 1, 2, 1, 2.5, 4] }, limon: TRANQUILO });
  assert.deepEqual(relevo(corta.todo).map((r) => [r.desde, r.hasta, r.pico]), [[0, 0, 0], [2, 3, 3]]); // una semana en blanco lo parte en dos
});

test('tocar un tramo del relevo lleva a su semana más alta, y la barra dice cuál es', () => {
  const e = con(), s = String(tiempo(e.todo, relevo(e.todo), { en: 1, corre: false }, false));
  assert.deepEqual(nombres(s), { 0: 'Limón, hasta 3 veces lo usual. Semana al 13 dic', 3: 'Papa, hasta 4 veces lo usual. Al 31 dic' });
  const sola = con({ papa: { ...PAPA, mayor: [1, 1, 1, 1, 1, 1, 4] } });
  assert.doesNotMatch(String(tiempo(sola.todo, relevo(sola.todo), { en: 1, corre: false }, false)), /data-pico="3"/); // una sola semana es más angosta que un dedo: a esa se llega con la barra
  assert.match(s, /max="3" value="1" aria-valuetext="Semana al 20 dic"/);
  alCuadro(e, 1, () => {}); assert.deepEqual(e.paseo, { k: 1, corre: false });
  alCuadro(e, 3, () => {}); assert.equal(e.paseo.k, null); // la última es hoy
});

test('en el relevo resalta una barra por tramo, la más alta, que es de la que habla la cifra', () => {
  const e = con({ papa: { ...PAPA, mayor: [1, 1, 1, 2, 4, 3, 2] }, limon: TRANQUILO }), barras = [...String(tiempo(e.todo, relevo(e.todo), { en: 0, corre: false }, true)).matchAll(/<rect( class="tod-pico")? x/g)].map((m) => Boolean(m[1]));
  assert.deepEqual(barras, [false, true, false, false]);
});

test('el nombre y su cifra van bajo la barra más alta del tramo, y el de hoy se lee siempre', () => {
  const de = (mayor) => { const e = con({ papa: { ...PAPA, mayor }, limon: TRANQUILO }); return [...String(tiempo(e.todo, relevo(e.todo), { en: 0, corre: false }, true)).matchAll(/class="tod-quien( tod-corto)?" data-lado="(\w+)" data-en="(\d+)"/g)].map((m) => [m[2], Number(m[3]), Boolean(m[1])]); };
  assert.deepEqual(de([1, 1, 1, 2, 4, 3, 2]), [['izq', 25, false]]); // la segunda de cuatro
  assert.deepEqual(de([1, 1, 1, 2, 3, 4, 2]), [['der', 25, false]]); // la tercera de cuatro: termina donde termina su barra
  assert.deepEqual(de([1, 1, 1, 1, 1, 4, 2]), [['der', 0, false]]); // en dos semanas no cabe: termina con la raya
  assert.deepEqual(de([1, 1, 1, 2, 1, 1, 4]), [['der', 0, true], ['der', 0, false]]); // las dos duran una semana, y la última es la de hoy
});

test('bajo la barra va cada mes donde empieza, y el que dura una sola semana no se monta en el que sigue', () => {
  const de = (fechas) => [...String(tiempo({ ...con().todo, fechas }, [], { en: 0, corre: false }, true)).matchAll(/<span( class="via-largo")? data-sitio-de="(\d+)">(\w+)</g)].map((m) => [m[3], Number(m[2]), Boolean(m[1])]);
  assert.deepEqual(de(['2026-07-26', '2026-08-02', '2026-08-09', '2026-09-06', null]), [['jul', 1, true], ['ago', 2, false], ['set', 4, true], ['hoy', 5, false]]);
});

test('la historia pasa por todas las semanas, termina en hoy y dura menos de cinco segundos', () => {
  const { todo: m } = con(), ms = Array.from({ length: 500 }, (_, i) => i * 10), va = ms.map((t) => aLos(t, m));
  assert.deepEqual([...new Set(va.filter((x) => x.corre).map((x) => Math.round(x.k)))], [0, 1, 2, 3]);
  assert.ok(va.every((x, i) => !i || !x.corre || x.k >= va[i - 1].k));
  assert.equal(va.at(-1), QUIETO);
});

test('el mismo botón la pone a andar y la para; sin movimiento no hay botón, y quedan la barra y el relevo', () => {
  const e = con(), cola = []; let pintadas = 0;
  const avanza = (h) => cola.shift()(h);
  alTocar(e, () => { pintadas += 1; }, (f) => cola.push(f));
  avanza(0); avanza(2000);
  assert.ok(e.paseo.corre && e.paseo.k > 0.9 && e.paseo.k < 1.1, JSON.stringify(e.paseo));
  assert.match(String(pagina(e, M)), />Parar</);
  alTocar(e, () => { pintadas += 1; }, (f) => cola.push(f));
  assert.deepEqual([e.paseo, cola.length], [QUIETO, 1]); avanza(3000); assert.deepEqual([e.paseo, cola.length], [QUIETO, 0]);
  const quieta = String(pagina(con(), { ...M, quieto: true }));
  assert.doesNotMatch(quieta, /data-paseo/); assert.match(quieta, /data-pico=/); assert.match(quieta, /type="range"/);
});

test('mientras se cuenta no hay nada nuevo que oír; al parar, sí', () => {
  const e = con(), oye = () => String(pagina(e, M)).match(/role="status"[^>]*>([^<]*)</)[1];
  const hoy = oye(); assert.match(hoy, /^Al 31 dic\. La papa cuesta/);
  e.paseo = { k: 0.6, corre: true }; assert.equal(oye(), hoy);
  alCuadro(e, 0, () => {}); assert.match(oye(), /^Semana al 13 dic\. El limón costó/);
  aQuieto(e); assert.equal(oye(), hoy);
});

test('entre dos semanas se mueve el dibujo, y las cifras son las de una', () => {
  const e = con({ caminos: [CAMINO(80)] }), a = suyo(e, 'papa'), x = entre(a, 2.5);
  assert.deepEqual([x.mayor.v, x.camino.v, x.llego.v], [3, 40, 0]);
  assert.equal(entre(a, 2).camino, null);
  assert.deepEqual([entre(a, 2.4).camino.luz, entre(a, 2.6).camino.luz], ['', 'mas']); // se enciende al pasar la mitad, con su cifra
  e.paseo = { k: 2.4, corre: true };
  assert.match(sinMarcas(pagina(e, M)), /La papa costó al por mayor 2 veces lo usual/);
});

test('junto a la vía cerrada va si hay otra ruta, y solo al final, que es cuando se sabe', () => {
  const e = con({ caminos: [CAMINO(85)] }), s = () => sinMarcas(pagina(e, M)), otra = dice.gris(noticia(e.todo, 3));
  assert.ok(otra.length > 10, otra); assert.ok(s().includes(otra.replaceAll('\u00a0', ' ')));
  alCuadro(e, 2, () => {}); assert.ok(!s().includes(otra));
});

// --- El dibujo ------------------------------------------------------------------------------------------------------------

const dibujo = (e, k = ultimo(e), en = Math.round(k)) => String(filas(e.todo, { k, en }, { alto: 104, noticia: noticia(e.todo, en) }));
const fila = (s, nombre) => s.split('<div class="tod-fila"').find((x) => x.includes(`aria-label="${nombre}"`));
const altos = (d) => { const y = [...d.matchAll(/[ML ]?(-?[\d.]+) (-?[\d.]+)(?=[CLZM]|$)/g)].map((m) => Number(m[2])); return Math.max(...y) - Math.min(...y); };
const tubo = (s, clase) => [...s.matchAll(new RegExp(`class="${clase}[^"]*" d="([^"]+)"`, 'g'))].map((m) => m[1]);

test('el precio se dibuja a la misma escala en todas las filas y todas las semanas, y el más alto cabe justo', () => {
  const e = con(), k = (104 - 4) / e.todo.tope; // lo usual, en píxeles
  assert.equal(e.todo.tope, 4);
  assert.equal(dos(altos(tubo(fila(dibujo(e), 'Papa'), 'tod-sube')[0])), 4 * k);
  assert.equal(dos(altos(tubo(fila(dibujo(e, 0), 'Limón'), 'tod-sube')[0])), 3 * k);
  assert.match(dibujo(e), new RegExp(`class="tod-usual" x="0" y="${52 - k / 2}" width="200" height="${k}"`));
});

test('va en naranja solo el tramo del precio que se sale de lo ordinario', () => {
  const clases = (k) => [...fila(dibujo(con(), k), 'Papa').matchAll(/class="(tod-sube[^"]*|tod-filo)"/g)].map((m) => m[1]);
  assert.deepEqual(clases(3), ['tod-sube tod-luz', 'tod-filo', 'tod-sube']); // al por mayor, 4; en el puesto, 1,4
  assert.deepEqual(clases(0), ['tod-sube', 'tod-sube']);
});

test('un precio más bajo que lo usual se dibuja por dentro del tubo, y uno más alto no lo ahueca', () => {
  const e = con(), limon = fila(dibujo(e), 'Limón');
  assert.equal(tubo(limon, 'tod-baja').length, 2); // arriba y abajo
  assert.equal(tubo(fila(dibujo(e), 'Papa'), 'tod-baja').length, 0);
});

test('en un tubo angosto la cifra va sobre fondo liso, y solo en los precios', () => {
  const finos = [...dibujo(con({ papa: { ...PAPA, puesto: [1, 1, 1, 1, 1, 1, 1.5] } })).matchAll(/class="[^"]*tod-fino" data-estacion="([^"]+)"/g)].map((m) => m[1]);
  assert.deepEqual(finos, ['limon:mayor', 'limon:puesto']); // 1 y 0,5; con 1,5 y 4 la cifra cabe dentro
});

test('lo que falta es un hueco y lo de más desborda, cada uno con su tamaño', () => {
  const g = 104 * 0.56, alto = (llega, clase) => altos(tubo(fila(dibujo(con({ papa: { ...PAPA, llega } })), 'Papa'), clase)[0]);
  assert.ok(Math.abs(alto([10, 10, 5, 5, 5, 5], 'tod-hueco') - g / 2) < 0.2);
  assert.ok(Math.abs(alto([10, 10, 12, 12, 12, 12], 'tod-demas') - g / 5) < 0.2);
  assert.doesNotMatch(fila(dibujo(con()), 'Papa'), /tod-(?:hueco|demas)/);
});

test('la vía cerrada tapa su parte del tubo; y de las semanas de antes, que no se sabe, el tubo va desteñido', () => {
  const e = con({ caminos: [CAMINO(50)] }), alto = (s) => Number(s.match(/class="tod-cerrado"[^>]* height="([\d.]+)"/)?.[1]);
  assert.ok(Math.abs(alto(fila(dibujo(e), 'Papa')) - (104 * 0.56) / 2) < 0.1);
  assert.match(fila(dibujo(e, 1), 'Papa'), /tod-nose/); assert.doesNotMatch(fila(dibujo(e, 1), 'Papa'), /tod-cerrado/);
  const anchos = [...fila(dibujo(e), 'Papa').matchAll(/class="tod-hay tod-nose" x="(\d+)"[^>]* width="(\d+)"/g)].map((m) => [m[1], m[2]]); assert.deepEqual(anchos, [['0', '100']]); // de la chacra no hay dato; del camino, sí
});

test('en la chacra el alto teñido es la parte con calor de más, y lo que no se sabe queda desteñido abajo', () => {
  const g = 104 * 0.56, alto = (s, clase) => Number(s.match(new RegExp(`class="${clase}" x="[02]" y="[\\d.]+" width="[\\d.]+" height="([\\d.]+)"`))?.[1]), s = fila(dibujo(con({ limites: [{ ...LIMITE(), lugares: [CAMANA(FRESCO), ISLAY()], frescas: [] }] })), 'Papa');
  assert.ok(Math.abs(alto(s, 'tod-calido') - 0.3 * g) < 0.1); assert.ok(Math.abs(alto(s, 'tod-hay') - 0.9 * g) < 0.1); assert.ok(Math.abs(alto(s, 'tod-calor') - 0.3 * g - 5) < 0.1);
});

// --- En palabras ----------------------------------------------------------------------------------------------------------

/** Lo que oye quien no ve la pantalla: todo el botón, menos lo que va aparte para teléfonos. */
const nombres = (s) => Object.fromEntries([...s.matchAll(/data-(?:estacion|pico)="([^"]+)"[^>]*>(.*?)<\/button>/gs)].map((m) => [m[1], m[2].replace(/<(\w+)[^>]*aria-hidden="true"[^>]*>.*?<\/\1>/gs, '').replace(/<[^>]+>/g, '').replaceAll('\u00a0', ' ')]));
test('cada estación dice en voz alta su alimento, su lugar y su cifra; sin dato, eso', () => {
  assert.deepEqual(nombres(dibujo(con({ caminos: [CAMINO(13)], limites: [LIMITE()] }))), {
    'papa:chacra': 'Papa, en la chacra:  Ahora hace calor de más donde se cosecha el 60 %; de ahí, la que más manda es Camaná, 3,4 °C sobre lo que le conviene en las cuatro semanas al 27 dic; cuenta para lo que se coseche después, fuera de lo ordinario', 'papa:camino': 'Papa, en el camino: 13 % sale de donde la vía está cerrada, fuera de lo ordinario',
    'papa:llego': 'Papa, llegó a Lima: lo usual ', 'papa:mayor': 'Papa, al por mayor: 4 veces lo usual, S/ 6,00 el kilo, papa grande, fuera de lo ordinario', 'papa:puesto': 'Papa, en el puesto: 1,4 veces lo usual, S/ 5,60 el kilo, papa chica',
    'limon:chacra': 'Limón, en la chacra: sin dato', 'limon:camino': 'Limón, en el camino: sin dato', 'limon:llego': 'Limón, llegó a Lima: 25 % menos que lo usual, fuera de lo ordinario',
    'limon:mayor': 'Limón, al por mayor: lo usual, S/ 1,50 el kilo, limón grande', 'limon:puesto': 'Limón, en el puesto: 50 % menos que lo usual, S/ 2,00 el kilo, limón chica, fuera de lo ordinario' });
});

test('un precio de una variedad dice de cuál; el que es del alimento entero no repite su nombre, y «en bolsa» no va', () => {
  const ve = (variedad, nombre) => [dice.bajo('mayor', { soles: 5.38, variedad }, nombre), dice.enCorto({ soles: 5.38, variedad }, nombre)].map((x) => String(x).replace(/<(span)[^>]*visually-hidden[^>]*>.*?<\/\1>/g, '').replaceAll('\u00a0', ' '));
  assert.deepEqual([ve('Papa blanca', 'Papa'), ve('Limón sutil, en bolsa', 'Limón'), ve('Cebolla', 'Cebolla'), ve('Camote', 'Papa')], [['S/ 5,38, papa blanca', 'S/ 5,38, blanca'], ['S/ 5,38, limón sutil', 'S/ 5,38, sutil'], ['S/ 5,38 el kilo', 'S/ 5,38'], ['S/ 5,38, camote', 'S/ 5,38, camote']]);
  assert.match(dibujo(con({})), /class="tod-soles">mayorista S\/\u00a06,00, grande; puesto S\/\u00a05,60, chica</);
});

test('la cifra se lee sola: veces, o cuánto menos; lo que no se sabe va como s/d, y lo que solo se sabe hoy, en blanco', () => {
  const ve = (e, x, luego) => sinMarcas(dice.cifra(e, x, luego));
  assert.deepEqual([ve('mayor', { v: 4.27 }), ve('mayor', { v: 0.61 }), ve('mayor', { v: 1.02 })], ['4,3 veces 4,3×', '39 % menos −39 %', 'lo usual usual']);
  assert.deepEqual([ve('llego', { v: -18 }), ve('llego', { v: 0.2 }), ve('camino', { v: 0 }), ve('chacra', { v: 0, es: 'calor' })], ['18 % menos −18 %', 'lo usual usual', 'vía abierta abierta', 'sin calor de más sin calor']);
  assert.deepEqual([ve('camino', null), ve('camino', null, true)], ['s/d', '']);
  const en = (nombre) => fila(dibujo(con({ caminos: [CAMINO(13)] }), 0), nombre).match(/:camino"[^>]*>.*?<\/button>/s)[0];
  assert.match(en('Limón'), /s\/d/); assert.doesNotMatch(en('Papa'), /s\/d/); // de la papa hay, pero es de hoy
});

test('arriba va de cuándo es cada estación, y la tabla trae lo mismo que el dibujo', () => {
  const e = con({ caminos: [CAMINO(13)] });
  assert.match(sinMarcas(cabeza(e.todo, 3)), /Llegó a Lima Llegó 4 semanas al 27 dic .* Al por mayor Mayorista al 31 dic En el puesto Puesto al 30 dic/);
  assert.match(sinMarcas(cabeza(e.todo, 1)), /En la chacra Chacra de donde hay calor de más En el camino Camino sin dato sin dato Llegó a Lima Llegó 4 semanas al 20 dic contra lo usual .* semana al 20 dic/);
  assert.match(sinMarcas(tabla(e.todo, 3)), /Papa sin dato el 13 % sale de donde la vía está cerrada, fuera de lo ordinario lo usual en cuatro semanas 4 veces lo usual, S\/ 6,00/);
});

test('cada fuente va una vez', () => assert.match(sinMarcas(pagina(con(), M)), /Fuentes: Una \(se abre en otra pestaña\) ; Otra \(se abre en otra pestaña\) \.$/));

// --- Los que tienen más probabilidad de subir ----------------------------------------------------------------------------

const SON = [{ id: 'papa', nombre: 'Papa' }, { id: 'limon', nombre: 'Limón' }, { id: 'tomate', nombre: 'Tomate' }], LUNES = Date.parse('2027-01-04T15:00:00Z');
const alza = (id, pasa, usual, destaca, mas = {}) => ({ nodo: `consumo-${id}`, corte: '2027-01-03', publicable: true, semanas: [{ fecha: '2027-01-10', pasa: { 5: pasa, 10: 0.01 } }], alza: { corte: 5, usual, destaca, vale: '2027-01-12' }, ...mas });
const limpio = (x) => String(x).replace(/<[^>]+>/g, ' ').replace(/[\s\u00a0]+/g, ' ').trim(), dicen = (l, ahora = LUNES) => limpio(losQueSuben(losQueDestacan({ pronosticos: l }, SON, ahora)));

test('se nombra solo a los que destacan, del más probable al menos, y siempre con lo de una semana cualquiera al lado', () => {
  const l = [alza('papa', 0.3, 0.16, true), alza('limon', 0.25, 0.2, false), alza('tomate', 0.34, 0.2, true)];
  assert.equal(dicen(l), 'Probabilidad de costar en el puesto 5 % más que en la última visita, en la semana del 4 al 10 de enero: El tomate 34 de 100 ; en una semana cualquiera, 20 La papa 30 de 100 ; en una semana cualquiera, 16');
  assert.match(dicen([alza('papa', 0.3, 0.16, true, { corte: '2026-12-27', semanas: [{ fecha: '2027-01-03', pasa: { 5: 0.3 } }] })]), /en la semana del 28 de diciembre al 3 de enero:/);
  const h = String(losQueSuben(losQueDestacan({ pronosticos: l }, SON, LUNES))); assert.deepEqual([...h.matchAll(/tod-suyas" width="(\d+)%"[\s\S]*?x1="(\d+)%"/g)].map(([, a, b]) => [Number(a), Number(b)]), [[34, 20], [30, 16]]); assert.doesNotMatch(limpio(h), /va a subir|subirá|pronóstico/);
});

test('más arriba de 40 no se da la cifra, que en su examen exageró', () => {
  assert.deepEqual([0.4, 0.41, 0.63].map((v) => dicen([alza('papa', v, 0.2, true)]).match(/La papa (.*?) ;/)[1]), ['40 de 100', 'unas 40 de cada 100', 'unas 40 de cada 100']);
  assert.match(String(losQueSuben(losQueDestacan({ pronosticos: [alza('papa', 0.63, 0.2, true)] }, SON, LUNES))), /tod-suyas" width="40%"/);
});

test('si ninguno destaca se dice; si nadie trae la cuenta, o ya pasó su día, no se dice nada', () => {
  const NINGUNO = 'Esta semana ningún alimento tiene más probabilidad de subir que lo usual.', uno = alza('papa', 0.2, 0.2, false), { alza: _, ...sin } = uno;
  assert.deepEqual([dicen([uno]), dicen([uno], Date.parse('2027-01-13T04:00:00Z')), dicen([uno], Date.parse('2027-01-13T06:00:00Z')), dicen([sin]), dicen([]), dicen([{ ...uno, publicable: false }]), dicen([{ ...uno, nodo: 'precio-papa' }])], [NINGUNO, NINGUNO, '', '', '', '', '']); // vale hasta la medianoche de Lima
});

test('la lista de los que pueden subir va con lo de hoy, y no con las semanas que ya pasaron', () => {
  const e = conDocumento({}, { ...doc(), pronosticos: [alza('papa', 0.3, 0.16, true, { corte: '2026-12-27', semanas: [{ fecha: '2027-01-03', pasa: { 5: 0.3 } }], alza: { corte: 5, usual: 0.16, destaca: true, vale: '2027-01-05' } })] }, AHORA), ver = (k) => String(pagina({ ...e, paseo: { k, corre: false } }, { alto: 40, quieto: true }));
  assert.match(ver(null), /tod-suben/); assert.doesNotMatch(ver(1), /tod-suben/);
});
