// «En la chacra», la lluvia: los años en que llovió fuerte y la cosecha que vino después. Datos de ejemplo; lo esperado se sacó con lápiz, no corriendo el código.
import test from 'node:test';
import assert from 'node:assert/strict';

const de = (m) => import(new URL(`../../../public/assets/js/tablero/cadenas/${m}.js`, import.meta.url));
const [{ aEstaAltura, pasoLaRaya, prepara }, dice, { filas, tabla }, { aLos, alTocar, elegido, pagina, pestana, QUIETO }, { conDocumento, enElCampo }] = await Promise.all(['lluvia-modelo', 'lluvia-dice', 'lluvia-vistas', 'lluvia', 'pantalla'].map(de));

const doce = (v, mas = {}) => Array.from({ length: 12 }, (_, m) => mas[m + 1] ?? v), NADA = Array(12).fill(null);
/** Cuesta 20 cada mes; en agosto hubo ``ago`` y en setiembre ``set``. */
const anio = (ano, semanas, ago, set, mas = {}) => ({ ano, lluvia: [5, 10, 100, 200, 100, 0, 30, 0, 0, 0, 0, 0, 0, 0], semanas, cosecha: doce(20, { 8: ago, 9: set }), usual: doce(20), ...mas });
const AHORA = { ano: 2027, lluvia: [200, 390, ...NADA], semanas: [], suma: 0, completa: false, cosecha: NADA, usual: doce(20), hasta: '2026-12-27', apuesta: null };
const R = { id: 'limon-lluvia', alimento: 'limon', evidencia: 'asociacion', frase: 'Cuando de enero a abril llueven 400 mm o más en Sullana, la cosecha de limón de agosto y setiembre suele ser menor. Pasó las cuatro veces desde 2007: 2008, 2012, 2017 y 2023.',
  lugar: '2006', nombre: 'Sullana', zona: 'Piura', umbral: 400, desde: 2007, mesesDeLluvia: [1, 4], secos: { anos: 16, semanas: [16, 58, 60, 300] }, ahora: AHORA,
  anos: [anio(2008, [7, 20, 500], 12, 10), anio(2012, [30, 40, 600], 15, 15, { lluvia: [0, 2, 100, 300, 100, 100, 0, 0, 0, 0, 0, 0, 0, 0] }), anio(2017, [10, 11, 800], 5, 5), anio(2023, [2, 3, 450], 18, 12)],
  fuenteLluvia: { institucion: 'NASA', url: 'https://ejemplo.pe/l' }, fuenteCosecha: { institucion: 'BCRP', url: 'https://ejemplo.pe/c' } };
const SON = [{ id: 'papa', nombre: 'Papa' }, { id: 'limon', nombre: 'Limón' }];
const con = (ahora = {}, mas = {}) => prepara({ repeticiones: [{ ...R, ahora: { ...AHORA, ...ahora }, ...mas }] }, SON).l[0];
const estado = (ahora = {}, anos = QUIETO) => ({ caja: { isConnected: true }, alimento: 'limon', vista: 'lluvia', lluvia: { l: [con(ahora)] }, anos, turno: null });
const M = { alto: 80, letra: 12, quieto: false, ahora: Date.parse('2027-01-01T12:00:00Z') };
const sinMarcas = (x) => String(x).replace(/<[^>]+>/g, ' ').replace(/[\s\u00a0]+/g, ' ').trim();

// --- Qué se cuenta --------------------------------------------------------------------------------------------------------

test('sin nada que se haya repetido, o de un alimento que no está, la vista no se ofrece', () => {
  assert.equal(prepara({}, SON), null); assert.equal(prepara({ repeticiones: [] }, SON), null);
  assert.equal(prepara({ repeticiones: [{ ...R, alimento: 'mango' }] }, SON), null);
  assert.deepEqual(prepara({ repeticiones: [R] }, SON).l.map((f) => [f.id, f.nombre, f.filas.map((x) => x.ano)]), [['limon', 'Limón', [2008, 2012, 2017, 2023, 2027]]]);
});

test('la lluvia que se suma es la de enero a abril, y la cosecha, la de agosto y setiembre juntos', () => {
  const [a] = con().anos;
  assert.deepEqual([a.suma, a.antes, a.cosecha], [500, 15, { hay: 22, usual: 40 }]);
  assert.deepEqual(a.lluvia.map((x) => x.cuenta), [false, false, true, true, true, true, ...Array(8).fill(false)]);
  assert.deepEqual(con({}, { mesesDeLluvia: [2, 3] }).anos[0].lluvia.flatMap((x, i) => (x.cuenta ? [i] : [])), [3, 4]);
  assert.deepEqual(a.llena.slice(6, 10), [1, 0.6, 0.5, 1]);
  assert.equal(con({ cosecha: doce(20), usual: doce(20, { 8: 40 }) }).ahora.llena[7], 0.5); // cada mes contra lo usual de ese mes
});

test('un mes sin dato es un hueco: ni la suma ni la cosecha de este año salen en cero', () => {
  const { ahora } = con();
  assert.deepEqual([ahora.suma, ahora.antes, ahora.cosecha, ahora.llena], [null, 590, null, NADA]);
  assert.equal(con({ semanas: [0] }).ahora.suma, 0); // no llovió: eso sí es un cero
  assert.equal(con({ cosecha: [...Array(8).fill(20), ...Array(4).fill(null)] }).ahora.cosecha, null); // con agosto solo no se dice nada de los dos
  assert.equal(con({ lluvia: [200, null, ...NADA] }).ahora.antes, null);
});

test('a la misma altura del año: los que pasaron la raya, del que menos llevaba al que más, y el más lluvioso de los demás', () => {
  assert.deepEqual(aEstaAltura(con({ semanas: [1, 9] })), { de: 3, a: 40, otros: 58 });
  assert.deepEqual(aEstaAltura(con({ semanas: [1, null, 9, 10, 11] })), { de: 450, a: 800, otros: 300 }); // ya no hay más semanas: la última
  assert.deepEqual(aEstaAltura(con({ semanas: [1, 9, null] })), { de: 3, a: 40, otros: 58 }); // la última no ha llegado
  assert.equal(aEstaAltura(con()), null);
});

// --- Lo que se dice -------------------------------------------------------------------------------------------------------

test('el titular cuenta lo que ya pasó, con las veces que dice la frase firmada, y la regla va tal cual', () => {
  const f = con();
  assert.equal(dice.pregunta(f), '¿Qué pasó con el limón cuando llovió fuerte en Piura?');
  assert.deepEqual(dice.titular(f), ['Meses después hubo menos limón', 'pasó las cuatro veces desde 2007']);
  assert.equal(dice.regla(f), 'Cuando de enero a abril llueven 400 mm o más en Sullana, la cosecha de limón de agosto y setiembre suele ser menor.');
  assert.equal(dice.titular(con({}, { frase: `${R.frase.split('. ')[0]}. Pasó cuatro de las cinco veces desde 2007: 2008, 2012, 2017, 2023 y 2027.` }))[1], 'pasó cuatro de las cinco veces desde 2007');
});

test('antes de enero se dice lo que cayó y que la suma no ha empezado, sin que 590 mm se lean como que pasó los 400', () => {
  const SOLO = 'En noviembre y diciembre de 2026 cayeron 590 mm en Sullana. No entran en los 400, que se cuentan de enero a abril.', frase = 'Desde 1998, esos dos meses no habían pasado de 30 mm.';
  assert.equal(dice.esteAnio(con()), SOLO);
  assert.equal(dice.esteAnio(con({ antes: { desde: 1998, mayor: 27, frase } })), `${SOLO} ${frase}`);
  assert.equal(dice.esteAnio(con({ antes: { desde: 1998, mayor: 593, frase: null } })), SOLO); // ya no es cierta
  assert.equal(pasoLaRaya(con()), false);
  assert.match(sinMarcas(pagina(estado(), M)), /2027 se cuenta desde enero/);
  const alPie = (x) => sinMarcas(String(pagina(estado(x), M)).match(/<p class="cad-viene".*?<\/p>/s)[0]);
  assert.ok(alPie({}).startsWith('En noviembre y diciembre de 2026')); assert.ok(alPie({ semanas: [1, 9], hasta: '2027-01-17' }).startsWith('2027. Desde enero'));
  assert.equal(dice.esteAnio(con({ lluvia: [200, null, ...NADA] })), '');
});

test('lo que pasó en los otros años va como viene firmado, a la vista y en voz; si no viene, no se dice nada', () => {
  const frase = 'En los otros 16 años faltó tanto una sola vez, en 2013.', cuantas = (secos) => String(pagina({ ...estado(), lluvia: { l: [con({}, { secos: { ...R.secos, ...secos } })] } }, M)).split(frase).length - 1;
  assert.deepEqual([cuantas({ frase }), cuantas({ frase: null }), cuantas({})], [2, 0, 0]);
  assert.doesNotMatch(sinMarcas(pagina(estado(), M)), /null|undefined|En los otros/);
});

test('mientras se suma va cuánto llevaban los otros a la misma fecha; al terminar abril, si pasó la raya o no', () => {
  assert.equal(dice.esteAnio(con({ semanas: [1, 9], hasta: '2027-01-17' })), 'Desde enero, hasta el 17 ene, cayeron 9 mm en Sullana. A esa fecha esos cuatro años llevaban de 3 a 40, y ninguno de los otros 16 pasaba de 58.');
  assert.equal(dice.esteAnio(con({ semanas: [1, 9, 250], hasta: '2027-05-09', completa: true })), 'De enero a abril cayeron 250 mm en Sullana, menos de 400.');
  assert.equal(dice.esteAnio(con({ semanas: [1, 9, 410], hasta: '2027-03-14' })), 'Desde enero, hasta el 14 mar, cayeron 410 mm en Sullana: pasó de 400.');
  assert.equal(pasoLaRaya(con({ semanas: [1, 400] })), true); // 400 o más
});

test('cómo salió lo que se escribió antes se dice igual si no salió', () => {
  const PASO = { semanas: [1, 9, 410], completa: true, hasta: '2027-11-07' }, sale = (apuesta) => dice.esteAnio(con({ ...PASO, apuesta })).replace('De enero a abril cayeron 410 mm en Sullana: pasó de 400.', '').trim();
  const si = { pide: -20, sale: -31.4, cumple: true }, no = { pide: -20, sale: -5.2, cumple: false }, antes = { pide: -25, sale: -33, cumple: true, meses: [5, 6] };
  assert.equal(sale({ primera: null, segunda: null }), '');
  assert.equal(sale({ primera: si, segunda: antes }), 'En agosto y setiembre llegó a Lima 31 % menos limón por día que de mayo a julio; se esperaba 20 % menos.');
  assert.equal(sale({ primera: no, segunda: null }), 'En agosto y setiembre llegó a Lima 5 % menos limón por día que de mayo a julio; se esperaba 20 % menos.');
  assert.match(sale({ primera: { ...no, sale: 7 }, segunda: null }), /llegó a Lima 7 % más limón/);
  assert.equal(sale({ primera: no, segunda: antes }), sale({ primera: no, segunda: null })); // la segunda medida no cuenta como otra vez
  const ventana = (apuesta) => String(pagina(estado({ ...PASO, apuesta }), M)).split('<details')[1];
  assert.doesNotMatch(ventana({ primera: si, segunda: antes }), /33 %|mayo y junio/); // ni en la tabla
});

test('si la cosecha ya venía baja antes de la lluvia, se dice al lado de lo que hubo de menos', () => {
  const pobre = (de, mas = {}) => con({}, { anos: [anio(2017, [800], 7, 6, { cosecha: doce(de, { 8: 7, 9: 6, ...mas }) }), ...R.anos.slice(1)] }), bajo = (f) => delAno(fila(f), 2017).includes('venía bajo desde enero');
  const fila = (f) => String(filas(f, QUIETO, { alto: 100, letra: 10 }));
  assert.equal(bajo(pobre(14)), true); // 14 de 20, los siete meses
  assert.equal(bajo(pobre(18)), false); // 18 de 20 es casi lo usual
  assert.equal(bajo(pobre(14, { 1: 20 })), false); // en enero había lo usual: bajó después
  assert.equal(bajo(pobre(14, { 7: 20 })), false); // y en julio ya se había repuesto
  assert.match(dice.enVoz(pobre(14).anos[0], pobre(14)), /lo usual son 40; venía bajo desde enero\.$/);
  assert.doesNotMatch(fila(con({ cosecha: doce(10) })), /venía bajo/); // de este año no: la lluvia de noviembre y diciembre ya había caído
});

test('ninguna frase promete qué va a pasar este año, ni le pone causa', () => {
  for (const x of [{}, { semanas: [1, 9], hasta: '2027-01-17' }, { semanas: [1, 410] }, { semanas: [250], completa: true }]) {
    const t = sinMarcas(pagina(estado(x), M));
    assert.doesNotMatch(t, /habrá|faltará|bajará|subirá|va a |puede faltar|debido|a causa|por la lluvia|provoc|todav[ií]a|\baún\b|pronóstico|NaN|undefined/i);
  }
});

// --- El dibujo ------------------------------------------------------------------------------------------------------------

const fila = (x, k = 14, m = {}) => String(filas(con(x), { k, corre: k < 14 }, { alto: 100, letra: 10, ...m }));
const delAno = (h, ano) => h.split('class="llu-fila').find((x) => x.includes(`llu-ano">${ano}<`));

test('la lluvia va aparte del tubo: las barras terminan en su suelo, arriba del vidrio', () => {
  const h = delAno(fila(), 2008), suelo = Number(h.match(/class="llu-suelo" d="M0 ([\d.]+)H/)[1]), [, y] = h.match(/class="llu-vidrio" x="200" y="([\d.]+)"/).map(Number);
  const barras = [...h.matchAll(/class="llu-gota[^"]*" x="(\d+)" y="([\d.]+)" width="64" height="([\d.]+)"/g)].map(([, x, y0, alto]) => [Number(x), Math.round(Number(y0) + Number(alto)), Number(alto)]);
  assert.deepEqual([suelo, y > suelo, barras.every((b) => b[1] === suelo)], [46, true, true]);
  assert.deepEqual(barras.map((b) => (b[0] - 18) / 100), [0, 1, 2, 3, 4, 6]); // los meses con lluvia, cada uno en el suyo
  assert.ok(Math.abs(barras[3][2] / barras[2][2] - 2) < 0.02); // 200 mm es el doble de 100
  assert.ok(Math.abs(barras[3][2] - 36 * (200 / 390)) < 0.1); // una sola escala para todos los años: la del mes más lluvioso, diciembre de 2026
});

test('el tubo lleno es lo usual; lo que hubo de menos se pinta solo en agosto y setiembre, y a un año sin cosecha no se le pinta nada', () => {
  const h = delAno(fila(), 2017), vidrio = Number(h.match(/class="llu-vidrio"[^>]* height="([\d.]+)"/)[1]), medio = Number(h.match(/class="llu-vidrio"[^>]* y="([\d.]+)"/)[1]) + vidrio / 2;
  const d = h.match(/class="llu-hay" d="([^"]+)"/)[1];
  assert.ok(d.startsWith(`M200 ${Math.round((medio - vidrio / 2) * 10) / 10}`)); // enero, lo usual: toca el vidrio
  const [, arriba] = d.match(/950 ([\d.]+)/); assert.ok(Math.abs(medio - Number(arriba) - vidrio / 8) < 0.1); // 5 de 20: un cuarto del tubo, mitad arriba y mitad abajo
  assert.match(h, /class="llu-falta" x="900" y="[\d.]+" width="200"/);
  const este = delAno(fila(), 2027); assert.doesNotMatch(este, /llu-falta|llu-hay/); assert.match(este, /class="llu-gota llu-fuera" x="118"/);
  const medias = delAno(fila({ cosecha: [20, 20, null, 20, ...Array(8).fill(null)] }), 2027);
  assert.equal(medias.match(/class="llu-hay"/g).length, 2); // un hueco corta el tubo lleno
});

test('un año que dio más de lo usual se sale del vidrio y cabe en la fila', () => {
  const mucho = con({}, { anos: [anio(2008, [500], 12, 10, { cosecha: doce(30, { 8: 12, 9: 10 }) }), ...R.anos.slice(1)] }), h = delAno(String(filas(mucho, QUIETO, { alto: 100, letra: 10 })), 2008);
  const ys = h.match(/class="llu-hay" d="([^"]+)"/)[1].match(/[\d.]+/g).map(Number).filter((_, i) => i % 2), y = Number(h.match(/class="llu-vidrio"[^>]* y="([\d.]+)"/)[1]);
  assert.ok(Math.min(...ys) < y - 1 && Math.min(...ys) >= 46 && Math.max(...ys) <= 100);
});

test('cada fila dice su lluvia, cuánto hubo de menos y de cuánto; lo mismo en voz y en la tabla', () => {
  assert.match(sinMarcas(delAno(fila(), 2008)), /500 mm de enero a abril/); assert.match(sinMarcas(delAno(fila(), 2008)), /18 mil t menos 22; lo usual, 40/);
  assert.match(String(pagina(estado(), M)), /<b class="llu-v-antes">año anterior<\/b>/); // una vez, sobre noviembre y diciembre: en cada fila se creía que el tubo también era de ese año
  assert.match(delAno(fila(), 2012), /aria-label="2012: 600 mm de enero a abril; en agosto y setiembre, 30 mil toneladas de limón, y lo usual son 40\."/);
  assert.match(delAno(fila(), 2027), /aria-label="2027: 590 mm en noviembre y diciembre\."/);
  assert.match(sinMarcas(tabla(con())), /2017 15 800 10 40 2023 15 450 30 40 2027 590 se cuenta desde enero$/);
  assert.equal(dice.deMenos({ hay: 41.4, usual: 30.2 }), '11,2 mil t más');
  assert.equal(dice.deMenos({ hay: 30.64, usual: 41.36 }), '10,8 mil t menos'); // 41,4 menos 30,6, que es lo que va escrito al lado; sin redondear antes daba 10,7
});

// --- Mes a mes ------------------------------------------------------------------------------------------------------------

test('al contarse, los catorce meses pasan en menos de cinco segundos, y cada cifra sale cuando pasó su mes', () => {
  assert.deepEqual(aLos(0), { k: 0, corre: true }); assert.deepEqual(aLos(2300), { k: 7, corre: true }); assert.equal(aLos(4600), QUIETO); assert.ok(4600 < 5000);
  const espera = (k) => { const h = delAno(fila({}, k), 2008); return [/llu-espera"><b>500/.test(h), /llu-espera"><b>18/.test(h), h.match(/<clipPath[^>]*><rect x="0" y="0" width="([\d.]+)"/)[1]]; };
  assert.deepEqual([espera(5.9), espera(6), espera(10.9), espera(11.1), espera(14)], [[true, true, '590'], [false, true, '600'], [false, true, '1090'], [false, false, '1110'], [false, false, '1400']]);
  assert.match(fila({}, 9.5), /class="llu-va">a<i>go</); assert.doesNotMatch(fila(), /llu-va/);
});

test('el mismo botón cuenta y para; al parar queda entero, y quien no ve la pantalla oye una sola vez', () => {
  const e = estado(), pinta = () => { vistas.push(String(pagina(e, M))); }, vistas = []; let sigue; const reloj = (f) => { sigue = f; };
  pinta(); alTocar(e, pinta, reloj); sigue(1000); sigue(2000);
  assert.deepEqual([e.anos.corre, Math.round(e.anos.k * 100) / 100], [true, 3.04]); assert.match(vistas.at(-1), />Parar</);
  const oye = (h) => h.match(/role="status"[^>]*>([^<]*)</)?.[1]; assert.match(oye(vistas[0]), /^Meses después hubo menos limón: pasó las cuatro veces.*2008: 500 mm.*No entran en los 400, .*de enero a abril\.$/); assert.equal(new Set(vistas.map(oye)).size, 1);
  alTocar(e, pinta, reloj); assert.equal(e.anos, QUIETO); const antes = vistas.length; sigue(3000); assert.equal(vistas.length, antes); // el cuadro que quedó pedido no pinta
  alTocar(e, pinta, reloj); sigue(5000); sigue(9700); assert.equal(e.anos, QUIETO); assert.match(vistas.at(-1), /Ver los años mes a mes/);
  assert.doesNotMatch(String(pagina(estado(), { ...M, quieto: true })), /data-anos/);
});

// --- Entre el calor y la lluvia -------------------------------------------------------------------------------------------

const LIMITE = (valor) => ({ regla: 'limon', alimento: 'limon', etapa: 'cuando crece el fruto', variable: 'maxima', unidad: '°C', limite: 35, quePasa: 'Ejemplo.', enElPeru: null, pierde: null, hasta: '2026-12-27', cosechas: [], estudio: { cita: 'x', url: 'https://ejemplo.pe' }, fuente: { institucion: 'x', url: 'https://ejemplo.pe' },
  lugares: [{ lugar: '2001', nombre: 'Piura', zona: 'Piura', valor, usual: 30, sobre: valor - 35, estado: valor > 35 ? 'pasa' : 'dentro', usualPasa: false, seguidas: 1, enEtapa: 9, cuenta: valor > 35 }] });
const SEMANAS = ['2026-12-06', '2026-12-13', '2026-12-20', '2026-12-27'], serie = (v) => SEMANAS.map((f) => [f, v]);
const nodo = (id, nombre) => ({ id, nombre, serie: serie(10), hoy: { valor: 10, fecha: '2026-12-27' }, normal: null, fuente: { institucion: 'x', url: 'https://ejemplo.pe' } });
const origen = (id) => ({ nodo: `abasto-${id}`, semanas: SEMANAS, sinLugar: [0, 0, 0, 0], departamentos: [{ lugar: '20', nombre: 'Piura', lat: -5, lon: -80, serie: [10, 10, 10, 10], usual: [10, 10, 10, 10] }], provincias: [] });
const doc = (mas) => ({ nodos: ['limon', 'papa'].flatMap((i) => [nodo(`abasto-${i}`, i === 'papa' ? 'Papa que llega' : 'Limón que llega'), nodo(`precio-${i}`, 'Precio')]), origenes: [origen('papa'), origen('limon')], caminos: [], pronosticos: [], enlaces: [], ...mas });
const abre = (vista, alimento, mas) => conDocumento({ n: 4, vista, alimento }, doc(mas), M.ahora).vista;

test('un enlace a la lluvia abre la lluvia si ese alimento la trae; si no, lo que haya', () => {
  const AGUA = { repeticiones: [R] }, CALOR = { limites: [LIMITE(33)] };
  assert.deepEqual([abre('lluvia', 'limon', { ...AGUA, ...CALOR }), abre('chacra', 'limon', { ...AGUA, ...CALOR })], ['lluvia', 'chacra']);
  assert.deepEqual([abre('chacra', 'limon', AGUA), abre('lluvia', 'limon', CALOR), abre('lluvia', 'papa', AGUA), abre('lluvia', 'limon', {})], ['lluvia', 'chacra', 'origen', 'origen']);
});

test('un alimento con las dos se abre en la lluvia, salvo que hoy tenga más calor del que le conviene', () => {
  const las = (valor) => conDocumento({ n: 4, alimento: 'limon' }, doc({ repeticiones: [R], limites: [LIMITE(valor)] }), M.ahora), HOY = '2027-01-01';
  assert.deepEqual([enElCampo(las(33), 'limon', HOY), enElCampo(las(38), 'limon', HOY), enElCampo(las(33), 'papa', HOY)], ['lluvia', 'chacra', 'chacra']);
});

test('la gota en el botón sale solo si este año pasó la raya: entonces es noticia', () => {
  const b = (x) => String(pestana({ alimento: 'limon' })(con(x)));
  assert.doesNotMatch(b(), /svg|visually-hidden/); assert.match(b({ semanas: [1, 410] }), /llu-gota-i.*Con lluvia fuerte este año/s);
  assert.equal(elegido({ alimento: 'papa', lluvia: { l: [con()] } }).id, 'limon');
});

test('el canal del riego va aparte, entre el dibujo de los años y la tabla; sin él no queda nada', () => {
  const con_ = String(pagina(estado(), { ...M, canal: 'AQUI VA' })), sin = String(pagina(estado(), M));
  assert.match(con_, /<\/section>AQUI VA\s*<details/); assert.equal(con_.replace('AQUI VA', ''), sin);
});
